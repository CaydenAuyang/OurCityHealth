"""A small client for language models, configured by role in ``config/models.yml``.

The code knows three HTTP API shapes for text models (``messages``, ``generate_content``,
``chat_completions``) and one for typed decision models (``decisions``: a ``state`` and a
map of typed ``questions`` in, one typed answer per question out). It names no provider
(BRIEF.md rule 5): which model, which endpoint and which key are all config. Every reply
records the model version the API reported, so the methods data can say exactly what
labeled what.

The HTTP call is a function passed in (``transport``), so tests run with a fake and no
network. The default uses the standard library.
"""

from __future__ import annotations

import json
import math
import os
import re
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass

from .. import config

Transport = Callable[[str, dict, dict, float], tuple[int, dict, dict]]


def messages_body(c: Mapping, system: str, user: str) -> dict:
    """The messages-shape request body. ``temperature`` is sent only when the role sets it:
    the study sent none to the labeler, and current models of that family refuse it."""
    body = {
        "model": c["model"],
        "max_tokens": int(c.get("max_output_tokens") or 8000),
        "system": system,
        "messages": [{"role": "user", "content": user}],
    }
    if c.get("temperature") is not None:
        body["temperature"] = c["temperature"]
    return body


class ModelError(RuntimeError):
    pass


class OutOfCredit(ModelError):
    """The account cannot pay for the request: no balance left, billing not set up, or a
    spend limit reached. Retrying cannot help."""


class Refused(ModelError):
    """The key, its permissions or the model name is wrong (401, 403, 404). Every request
    would be refused the same way, so retrying cannot help."""


class DailyLimit(ModelError):
    """A quota that resets only after a long wait (a per-day request limit). Retrying within
    the run cannot help: stop it and start again after the reset."""

    def __init__(self, retry_after: float):
        super().__init__(f"daily limit reached, resets in {retry_after:.0f}s")
        self.retry_after = retry_after


# A 429 whose own retry delay is longer than this is a daily limit, not a per-minute one.
DAILY_LIMIT_AFTER_S = 900.0
# No single wait inside a run is longer than this, whatever a reply asks for.
MAX_WAIT_S = 900.0

# Words in an error reply that mean the account cannot pay: an empty balance, billing that is
# not set up, or a spend limit the account holder set. Matched in lower case.
NO_FUNDS = (
    "insufficient_quota",
    "credit_balance",
    "credit balance",
    "spend_limit",
    "spend limit",
    "usage limits",
    "prepay",
    "failed_precondition",
    "billing_disabled",
    "billing not",
)

_UNIT_S = {"h": 3600.0, "m": 60.0, "s": 1.0, "ms": 0.001}
_DURATION = re.compile(r"(\d+(?:\.\d+)?)(ms|h|m|s)")


def _duration(text: str) -> float | None:
    """Seconds in "58089s", "18h1m45.5s" or "500ms". None for anything else."""
    text = text.rstrip(".")
    if not re.fullmatch(r"(?:\d+(?:\.\d+)?(?:ms|h|m|s))+", text):
        return None
    return sum(float(num) * _UNIT_S[unit] for num, unit in _DURATION.findall(text))


def _seconds(value: object) -> float | None:
    """A wait in seconds from a header. None unless it is a finite number, zero or more (a
    date, a negative number, "inf" and "nan" are not waits a run can sleep through)."""
    try:
        s = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return s if math.isfinite(s) and s >= 0 else None


def retry_delay(payload: object) -> float | None:
    """The wait a rate-limit reply asks for in its body, in seconds: a ``retryDelay`` field
    ("58089s") or a "retry in 18h1m45.5s" sentence. None when it gives none it can read."""
    text = json.dumps(payload)
    m = re.search(r'"retryDelay":\s*"([^"]*)"', text)
    if m and _duration(m.group(1)) is not None:
        return _duration(m.group(1))
    m = re.search(r"retry in ([\d.hms]+)", text)
    return _duration(m.group(1)) if m else None


class RateLimited(ModelError):
    """A reply that asks the run to wait and try again. ``status`` is the reply's HTTP status
    (None when not known): a gateway timeout (504, 524) means the model behind the gateway may
    still have answered, and billed, the request."""

    def __init__(self, retry_after: float, status: int | None = None):
        super().__init__(f"rate limited, retry after {retry_after}s")
        self.retry_after = retry_after
        self.status = status


# Statuses where a gateway stopped waiting while the model behind it may have finished the
# request: the provider can have billed it although no answer came back.
GATEWAY_TIMEOUTS = (504, 524)


@dataclass
class Decision:
    """A decision model's typed answers, keyed by question id, as the API returned them.
    ``metered`` is False when the reply carried no token count the client could use; its
    ``input_tokens`` is then the most the request can have been (the bytes sent)."""

    answers: dict
    input_tokens: int
    output_tokens: int
    model_version: str
    metered: bool = True


def _token_count(usage: object, key: str) -> int | None:
    """A token count from a reply's ``usage``. None unless it is a whole, finite number, zero
    or more: a reply is the provider's text, and a count that is missing, negative or not a
    number must not lower what a run thinks it has spent."""
    v = usage.get(key) if isinstance(usage, dict) else None
    if isinstance(v, bool) or not isinstance(v, int | float) or not math.isfinite(v) or v < 0:
        return None
    return int(v)


def _metered(usage: object, keys: tuple[str, ...]) -> bool:
    """Whether every one of ``keys`` is a token count a run can price a request with."""
    return all(_token_count(usage, k) is not None for k in keys)


@dataclass
class Reply:
    """A text model's reply. ``metered`` is False when the reply's token counts are missing or
    are not whole numbers, zero or more: a caller that holds a spending line must then count
    the request at the most it can have cost, not at the numbers here."""

    text: str
    input_tokens: int
    output_tokens: int
    model_version: str
    stop: str
    metered: bool = True
    # Input tokens the provider says it billed as a cache write (they are part of
    # ``input_tokens``). None when the reply does not say: ``cost_usd`` then takes the
    # dearer reading for a role that prices cache writes.
    cache_write_tokens: int | None = None


_KEY_CHARS = re.compile(r"[\x21-\x7e]+")


def checked_key(key: str, where: str) -> str:
    """A key as it goes into a request header: spaces and line ends around it (a pasted key
    often ends in a newline) are dropped, and a key with any other character outside printable
    ASCII is refused. The HTTP library would refuse it too, but its error prints the whole
    header, key and all; this error names only where the key came from."""
    key = (key or "").strip()
    if key and not _KEY_CHARS.fullmatch(key):
        raise ModelError(
            f"the key in {where} has a space, line break or other character no key has; "
            "store it again"
        )
    return key


def key_from_env(key_env: object) -> str:
    """The key in the first of the named environment variables that is set. ``key_env`` is
    one name or a list of names, so a key can be stored under a second name where the
    usual one is not passed to the shell that runs the pipeline."""
    names = [key_env] if isinstance(key_env, str) or key_env is None else list(key_env)
    for name in names:
        value = os.environ.get(str(name or ""), "")
        if value.strip():
            return checked_key(value, str(name))
    return ""


EFFORTS = ("low", "medium", "high", "xhigh", "max")


def role(name: str) -> dict:
    roles = config.load("models")["roles"]
    if name not in roles:
        raise KeyError(f"no model role {name!r} in config/models.yml")
    r = dict(roles[name])
    r["role"] = name
    return r


API_SHAPES = ("messages", "generate_content", "chat_completions")


def auth_headers(cfg: Mapping, key: str) -> dict:
    """The headers a request to the role's API carries, key included. The same for a single
    request and for a batch."""
    api = cfg["api"]
    if api == "messages":
        return {
            "content-type": "application/json",
            "x-api-key": key,
            "anthropic-version": cfg.get("api_version", "2023-06-01"),
        }
    if api == "generate_content":
        return {"content-type": "application/json", "x-goog-api-key": key}
    return {"content-type": "application/json", "authorization": f"Bearer {key}"}


def request_body(
    cfg: Mapping,
    system: str,
    user: str,
    *,
    effort: str | None = None,
    no_temperature: bool = False,
) -> dict:
    """The body of one request to a text model: the same bytes whether it is sent by itself
    (``Client``) or inside a batch (``batches``). ``effort`` is the setting to send, already
    resolved (None sends none). A role's ``request_extra`` (models.yml) is added as it stands
    and may not replace a field this code sets."""
    c = cfg
    api, model, max_out = c["api"], c["model"], int(c.get("max_output_tokens") or 8000)
    if api == "messages":
        body = messages_body(c, system, user)
        if no_temperature:
            body.pop("temperature", None)
        if effort:
            body["output_config"] = {"effort": effort}
    elif api == "generate_content":
        # Temperature 0 unless the role says ``temperature: null`` (reasoning models). The
        # keys keep the order they had before effort existed, so a role without effort
        # sends the same bytes as before.
        gen: dict = {}
        if "temperature" not in c:
            gen["temperature"] = 0
        elif c["temperature"] is not None:
            gen["temperature"] = c["temperature"]
        gen["maxOutputTokens"] = max_out
        gen["responseMimeType"] = "application/json"
        if effort:
            gen["thinkingConfig"] = {"thinkingLevel": effort}
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": gen,
        }
    elif api == "chat_completions":
        body = {
            "model": model,
            c.get("max_tokens_field", "max_completion_tokens"): max_out,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        if c.get("temperature") is not None and not no_temperature:
            body["temperature"] = c["temperature"]
        if effort:
            body["reasoning_effort"] = effort
    else:
        raise ModelError(f"role {c.get('role')!r}: no text request for api shape {api!r}")
    extra = c.get("request_extra") or {}
    if not isinstance(extra, Mapping):
        raise ModelError(f"role {c.get('role')!r}: request_extra in models.yml must be a map")
    for k, v in extra.items():
        if k in body:
            raise ModelError(
                f"role {c.get('role')!r}: request_extra may not replace the request's own "
                f"field {k!r}"
            )
        body[k] = v
    return body


def parse_reply(api: str, payload: Mapping) -> Reply:
    """One text reply, from a single request or from a batch's results. The token fields read
    as before (``int``); ``metered`` says whether they can be trusted to price the request
    (see ``Reply``). A reply that is not the shape its API gives raises ``AttributeError``,
    ``TypeError``, ``ValueError``, ``KeyError`` or ``IndexError``, as before."""
    try:
        return _parse_reply(api, payload)
    except OverflowError as e:
        # Python's JSON reader takes 1e999 and Infinity as numbers, and neither is a whole
        # number of tokens.
        raise ValueError("a token count in the reply is not a number") from e


def _parse_reply(api: str, payload: Mapping) -> Reply:
    if api == "messages":
        text = "".join(b.get("text", "") for b in payload.get("content", []))
        u = payload.get("usage", {})
        return Reply(
            text,
            int(u.get("input_tokens", 0)),
            int(u.get("output_tokens", 0)),
            payload.get("model", ""),
            payload.get("stop_reason", ""),
            _metered(u, ("input_tokens", "output_tokens")),
        )
    if api == "generate_content":
        cand = (payload.get("candidates") or [{}])[0]
        parts = cand.get("content", {}).get("parts", [])
        u = payload.get("usageMetadata", {})
        out_tokens = int(u.get("candidatesTokenCount", 0)) + int(u.get("thoughtsTokenCount", 0))
        # Either output count can be left out (no visible text, or no thinking), not both.
        outs = [k for k in ("candidatesTokenCount", "thoughtsTokenCount") if k in u]
        # The total is the prompt, the visible reply and the thinking. Where it says more
        # was produced than the two output counts add up to (the thinking count left out of
        # a reply that did think), the larger figure is the one billed.
        total, prompt = _token_count(u, "totalTokenCount"), _token_count(u, "promptTokenCount")
        if total is not None and prompt is not None:
            out_tokens = max(out_tokens, total - prompt)
        return Reply(
            "".join(p.get("text", "") for p in parts),
            int(u.get("promptTokenCount", 0)),
            out_tokens,
            payload.get("modelVersion", ""),
            cand.get("finishReason", ""),
            bool(outs) and _metered(u, ("promptTokenCount", *outs)),
        )
    choice = (payload.get("choices") or [{}])[0]
    u = payload.get("usage", {})
    details = u.get("prompt_tokens_details") if isinstance(u, dict) else None
    return Reply(
        choice.get("message", {}).get("content", "") or "",
        int(u.get("prompt_tokens", 0)),
        int(u.get("completion_tokens", 0)),
        payload.get("model", ""),
        choice.get("finish_reason", ""),
        _metered(u, ("prompt_tokens", "completion_tokens")),
        _token_count(details, "cache_write_tokens"),
    )


def cost_usd(
    cfg: Mapping,
    input_tokens: int,
    output_tokens: int,
    *,
    batch: bool = False,
    cache_write_tokens: int | None = 0,
) -> float:
    """List price of one request; ``batch`` applies the role's batch discount.

    A role whose ``price_per_mtok`` has a ``cache_write`` price is billed at that price for
    the input tokens its API stored in a prompt cache (they are part of ``input_tokens``).
    ``cache_write_tokens`` is the reply's own count of them. None means the reply gave no
    count: for such a role every input token is then priced at the dearer of the two prices,
    because a missing number must not lower what a run thinks it has spent."""
    p = cfg.get("price_per_mtok") or {}
    pin, pout = float(p.get("input", 0)), float(p.get("output", 0))
    if p.get("cache_write") is None:
        usd = input_tokens / 1e6 * pin + output_tokens / 1e6 * pout
    else:
        pw = float(p["cache_write"])
        if cache_write_tokens is None:
            written, pw = input_tokens, max(pin, pw)
        else:
            written = min(max(int(cache_write_tokens), 0), input_tokens)
        usd = (input_tokens - written) / 1e6 * pin + written / 1e6 * pw + output_tokens / 1e6 * pout
    return usd * float(cfg.get("batch_discount") or 1.0) if batch else usd


def input_price(cfg: Mapping) -> float:
    """The most an input token can cost at the role's list price: the cache-write price where
    the role has one and it is the dearer."""
    p = cfg.get("price_per_mtok") or {}
    return max(float(p.get("input", 0)), float(p.get("cache_write") or 0))


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A model endpoint does not redirect. Following one would send the request again, key
    and all, to whatever address the reply names, so a redirect is returned as the error it
    is."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def http_transport(url: str, headers: dict, body: dict, timeout: float) -> tuple[int, dict, dict]:
    req = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST"
    )
    try:
        with _OPENER.open(req, timeout=timeout) as resp:
            try:
                payload = json.loads(resp.read().decode("utf-8"))
            except ValueError:  # a 200 whose body is not JSON (an error page, a cut-off reply)
                payload = None
            return resp.status, payload, dict(resp.headers)
    except urllib.error.HTTPError as e:
        try:
            payload = json.loads(e.read().decode("utf-8"))
        except Exception:
            payload = {}
        return e.code, payload, dict(e.headers or {})


class Client:
    """One role's model. ``complete(system, user)`` returns a ``Reply``."""

    def __init__(
        self,
        cfg: Mapping,
        *,
        transport: Transport = http_transport,
        key: str | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        effort: str | None = None,
    ):
        if not cfg.get("model") or not cfg.get("endpoint"):
            raise ModelError(f"role {cfg.get('role')!r} has no model or endpoint in models.yml")
        if cfg["api"] not in ("messages", "generate_content", "chat_completions", "decisions"):
            raise ModelError(f"unknown api shape {cfg['api']!r}")
        if not str(cfg["endpoint"]).lower().startswith("https://"):
            # The key travels in the request's headers.
            raise ModelError(f"role {cfg.get('role')!r}: the endpoint in models.yml must be https")
        self.cfg = dict(cfg)
        # How hard a reasoning model thinks: the call's own setting, else the role's.
        self.effort = effort if effort is not None else cfg.get("effort")
        if self.effort is not None and self.effort not in EFFORTS:
            raise ModelError(f"role {cfg.get('role')!r}: unknown effort {self.effort!r}")
        self.transport = transport
        if key is not None:
            self.key = checked_key(key, "the key passed in")
        else:
            self.key = key_from_env(cfg.get("key_env"))
        if not self.key:
            names = cfg.get("key_env")
            names = " or ".join(map(str, names)) if isinstance(names, list | tuple) else names
            raise ModelError(f"no key: set {names} in the environment")
        self.sleep = sleep
        self.clock = clock
        self._lock = threading.Lock()
        self._next = 0.0
        self.usage = {"requests": 0, "input_tokens": 0, "output_tokens": 0}
        # Decision replies that carried no usable token count (see ``decide``).
        self.unmetered = 0
        self._no_temperature = False

    # -- pacing -------------------------------------------------------------------------------
    def _wait(self) -> None:
        gap = 60.0 / float(self.cfg.get("requests_per_minute") or 60)
        with self._lock:
            now = self.clock()
            slot = max(now, self._next)
            self._next = slot + gap
        delay = slot - self.clock()
        if delay > 0:
            self.sleep(delay)

    # -- request shapes -----------------------------------------------------------------------
    def _request(self, system: str, user: str) -> tuple[str, dict, dict]:
        c = self.cfg
        body = request_body(
            c, system, user, effort=self.effort, no_temperature=self._no_temperature
        )
        url = c["endpoint"]
        if c["api"] == "generate_content":
            url = url.format(model=c["model"])
        return url, auth_headers(c, self.key), body

    def _parse(self, payload: dict) -> Reply:
        return parse_reply(self.cfg["api"], payload)

    def _raise_for_status(self, status: int, payload: dict, resp_headers: dict) -> str:
        """Raise the error a non-200 reply means for a run. Returns the reply's text (lower
        case) for the caller's own checks; empty for a 200."""
        text = json.dumps(payload).lower() if status != 200 else ""
        # An account that cannot pay stops a run: an empty balance, billing that is not set
        # up, a spend limit. Depending on the API that arrives as a 400, 402, 403 or 429.
        # Per-minute and daily quota messages (which can also say "exhausted" or mention
        # billing) are not that: they are waited out like any rate limit.
        if (
            status == 402
            or (status in (400, 403, 429) and any(w in text for w in NO_FUNDS))
            or (status == 403 and "billing" in text)
        ):
            raise OutOfCredit(f"HTTP {status}: {text[:300]}")
        if status in (401, 403, 404):
            # A wrong key, a missing permission or an unknown model: the same for every item.
            raise Refused(f"HTTP {status}: {text[:300]}")
        if status in (408, 429, 500, 502, 503, 504, 524, 529):
            # The wait can come in the body or in a header. A 429 that asks for a long one
            # is a daily limit; anything else is a rate limit or a "high demand" overload
            # that passes, so wait (never longer than MAX_WAIT_S at a time) and try again.
            lower = {str(k).lower(): v for k, v in dict(resp_headers or {}).items()}
            in_header = _seconds(lower.get("retry-after"))
            if status == 429:
                asked = [x for x in (retry_delay(payload), in_header) if x is not None]
                if asked and max(asked) > DAILY_LIMIT_AFTER_S:
                    raise DailyLimit(max(asked))
            wait = in_header if in_header is not None else (20.0 if status == 429 else 30.0)
            raise RateLimited(min(wait, MAX_WAIT_S), status=status)
        return text

    def decide(self, state: object, questions: Mapping, *, timeout: float = 120) -> Decision:
        """Ask a decision model typed questions about ``state`` in one request."""
        c = self.cfg
        if c["api"] != "decisions":
            raise ModelError(f"role {c.get('role')!r} is not a decision model")
        body = {"model": c["model"], "state": state, "questions": dict(questions)}
        headers = {"content-type": "application/json", "authorization": f"Bearer {self.key}"}
        self._wait()
        status, payload, resp_headers = self.transport(c["endpoint"], headers, body, timeout)
        self._raise_for_status(status, payload, resp_headers)
        if status != 200:
            raise ModelError(f"HTTP {status}: {json.dumps(payload)[:300]}")
        # A 200 is a request the provider answered, so it is counted before anything else in
        # the reply is trusted: a run's spend must not depend on the answers being usable.
        # With no usable token count the request is counted at the bytes sent, which is the
        # most it can have been (a token is at least one byte), and ``unmetered`` says so.
        usage = payload.get("usage") if isinstance(payload, dict) else None
        tok_in, tok_out = _token_count(usage, "input_tokens"), _token_count(usage, "output_tokens")
        metered = bool(tok_in)
        if not metered:
            tok_in = len(json.dumps(body).encode("utf-8"))
        with self._lock:
            self.usage["requests"] += 1
            self.usage["input_tokens"] += tok_in
            self.usage["output_tokens"] += tok_out or 0
            self.unmetered += 0 if metered else 1
        try:
            answers = payload["answers"]
            if not isinstance(answers, dict) or set(answers) != set(questions):
                raise ValueError(f"answers for {sorted(answers or {})}, asked {sorted(questions)}")
            version = str(payload.get("model", ""))[:100]
        except (AttributeError, TypeError, ValueError, KeyError) as e:
            raise ModelError(f"HTTP 200 with a reply that cannot be read: {e!r}"[:300]) from e
        return Decision(answers, tok_in, tok_out or 0, version, metered)

    def complete(self, system: str, user: str, *, timeout: float = 180) -> Reply:
        if self.cfg["api"] == "decisions":
            raise ModelError("a decision model answers typed questions: use decide()")
        url, headers, body = self._request(system, user)
        self._wait()
        status, payload, resp_headers = self.transport(url, headers, body, timeout)
        text = self._raise_for_status(status, payload, resp_headers)
        if (
            status == 400
            and "temperature" in text
            and "temperature" in body
            and not self._no_temperature
        ):
            # The model refuses a temperature setting: send without it from now on.
            self._no_temperature = True
            return self.complete(system, user, timeout=timeout)
        if status != 200:
            msg = json.dumps(payload)[:300]
            raise ModelError(f"HTTP {status}: {msg}")
        try:
            reply = self._parse(payload)
        except (AttributeError, TypeError, ValueError, KeyError, IndexError) as e:
            # A 200 whose body is not the shape this API gives (a list, a null field).
            raise ModelError(f"HTTP 200 with a reply that cannot be read: {e!r}"[:300]) from e
        with self._lock:
            self.usage["requests"] += 1
            self.usage["input_tokens"] += reply.input_tokens
            self.usage["output_tokens"] += reply.output_tokens
        return reply

    def cost_usd(self) -> float:
        p = self.cfg.get("price_per_mtok") or {}
        return round(
            self.usage["input_tokens"] / 1e6 * float(p.get("input", 0))
            + self.usage["output_tokens"] / 1e6 * float(p.get("output", 0)),
            4,
        )
