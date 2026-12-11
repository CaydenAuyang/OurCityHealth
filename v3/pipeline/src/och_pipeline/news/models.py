"""A small client for language models, configured by role in ``config/models.yml``.

The code knows three HTTP API shapes (``messages``, ``generate_content``,
``chat_completions``) and names no provider (BRIEF.md rule 5): which model, which endpoint
and which key are all config. Every reply records the model version the API reported, so
the methods data can say exactly what labeled what.

The HTTP call is a function passed in (``transport``), so tests run with a fake and no
network. The default uses the standard library.
"""

from __future__ import annotations

import json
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
    """The account has no balance left (a 429 that says so). Retrying cannot help."""


class DailyLimit(ModelError):
    """A quota that resets only after a long wait (a per-day request limit). Retrying within
    the run cannot help: stop it and start again after the reset."""

    def __init__(self, retry_after: float):
        super().__init__(f"daily limit reached, resets in {retry_after:.0f}s")
        self.retry_after = retry_after


# A 429 whose own retry delay is longer than this is a daily limit, not a per-minute one.
DAILY_LIMIT_AFTER_S = 900.0


def retry_delay(payload: object) -> float | None:
    """The wait a rate-limit reply asks for in its body, in seconds: a ``retryDelay`` field
    ("58089s") or a "retry in 18h1m45.5s" sentence. None when it gives none."""
    text = json.dumps(payload)
    m = re.search(r'"retryDelay":\s*"([\d.]+)s"', text)
    if m:
        return float(m.group(1))
    m = re.search(r"retry in ((?:\d+h)?(?:\d+m)?(?:[\d.]+s)?)", text)
    if m and m.group(1):
        parts = {unit: num for num, unit in re.findall(r"([\d.]+)([hms])", m.group(1))}
        return (
            float(parts.get("h", 0)) * 3600
            + float(parts.get("m", 0)) * 60
            + float(parts.get("s", 0))
        )
    return None


class RateLimited(ModelError):
    def __init__(self, retry_after: float):
        super().__init__(f"rate limited, retry after {retry_after}s")
        self.retry_after = retry_after


@dataclass
class Reply:
    text: str
    input_tokens: int
    output_tokens: int
    model_version: str
    stop: str


def role(name: str) -> dict:
    roles = config.load("models")["roles"]
    if name not in roles:
        raise KeyError(f"no model role {name!r} in config/models.yml")
    r = dict(roles[name])
    r["role"] = name
    return r


def http_transport(url: str, headers: dict, body: dict, timeout: float) -> tuple[int, dict, dict]:
    req = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8")), dict(resp.headers)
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
    ):
        if not cfg.get("model") or not cfg.get("endpoint"):
            raise ModelError(f"role {cfg.get('role')!r} has no model or endpoint in models.yml")
        if cfg["api"] not in ("messages", "generate_content", "chat_completions"):
            raise ModelError(f"unknown api shape {cfg['api']!r}")
        self.cfg = dict(cfg)
        self.transport = transport
        self.key = key if key is not None else os.environ.get(cfg.get("key_env") or "", "")
        if not self.key:
            raise ModelError(f"no key: set {cfg.get('key_env')} in the environment")
        self.sleep = sleep
        self.clock = clock
        self._lock = threading.Lock()
        self._next = 0.0
        self.usage = {"requests": 0, "input_tokens": 0, "output_tokens": 0}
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
        api, model, max_out = c["api"], c["model"], int(c.get("max_output_tokens") or 8000)
        if api == "messages":
            return (
                c["endpoint"],
                {
                    "content-type": "application/json",
                    "x-api-key": self.key,
                    "anthropic-version": c.get("api_version", "2023-06-01"),
                },
                messages_body(c, system, user),
            )
        if api == "generate_content":
            return (
                c["endpoint"].format(model=model),
                {"content-type": "application/json", "x-goog-api-key": self.key},
                {
                    "systemInstruction": {"parts": [{"text": system}]},
                    "contents": [{"role": "user", "parts": [{"text": user}]}],
                    "generationConfig": {
                        "temperature": 0,
                        "maxOutputTokens": max_out,
                        "responseMimeType": "application/json",
                    },
                },
            )
        body = {
            "model": model,
            c.get("max_tokens_field", "max_completion_tokens"): max_out,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        if c.get("temperature") is not None and not self._no_temperature:
            body["temperature"] = c["temperature"]
        return (
            c["endpoint"],
            {"content-type": "application/json", "authorization": f"Bearer {self.key}"},
            body,
        )

    def _parse(self, payload: dict) -> Reply:
        api = self.cfg["api"]
        if api == "messages":
            text = "".join(b.get("text", "") for b in payload.get("content", []))
            u = payload.get("usage", {})
            return Reply(
                text,
                int(u.get("input_tokens", 0)),
                int(u.get("output_tokens", 0)),
                payload.get("model", ""),
                payload.get("stop_reason", ""),
            )
        if api == "generate_content":
            cand = (payload.get("candidates") or [{}])[0]
            parts = cand.get("content", {}).get("parts", [])
            u = payload.get("usageMetadata", {})
            out_tokens = int(u.get("candidatesTokenCount", 0)) + int(u.get("thoughtsTokenCount", 0))
            return Reply(
                "".join(p.get("text", "") for p in parts),
                int(u.get("promptTokenCount", 0)),
                out_tokens,
                payload.get("modelVersion", ""),
                cand.get("finishReason", ""),
            )
        choice = (payload.get("choices") or [{}])[0]
        u = payload.get("usage", {})
        return Reply(
            choice.get("message", {}).get("content", "") or "",
            int(u.get("prompt_tokens", 0)),
            int(u.get("completion_tokens", 0)),
            payload.get("model", ""),
            choice.get("finish_reason", ""),
        )

    def complete(self, system: str, user: str, *, timeout: float = 180) -> Reply:
        url, headers, body = self._request(system, user)
        self._wait()
        status, payload, resp_headers = self.transport(url, headers, body, timeout)
        text = json.dumps(payload).lower() if status != 200 else ""
        # Only an empty balance stops a run. Per-minute and daily quota messages (which can
        # also say "exhausted" or mention billing) are waited out like any rate limit.
        if status in (402, 429) and any(
            w in text for w in ("insufficient_quota", "credit_balance")
        ):
            raise OutOfCredit(f"HTTP {status}: {text[:200]}")
        if status in (400, 402, 403, 429) and any(
            w in text for w in ("prepay", "failed_precondition", "billing_disabled", "billing not")
        ):
            # Billing is not set up or a prepaid balance is empty: retrying cannot help.
            raise OutOfCredit(f"HTTP {status}: {text[:300]}")
        if status in (402, 403) and "billing" in text:
            raise OutOfCredit(f"HTTP {status}: {text[:300]}")
        if status == 429:
            asked = retry_delay(payload)
            if asked is not None and asked > DAILY_LIMIT_AFTER_S:
                raise DailyLimit(asked)
        if status in (429, 500, 502, 503, 529):
            # Rate limits and "high demand" overloads pass; wait and try again.
            ra = resp_headers.get("retry-after") or resp_headers.get("Retry-After")
            ra = ra or ("20" if status == 429 else "30")
            try:
                wait = float(ra)
            except ValueError:
                wait = 20.0 if status == 429 else 30.0
            raise RateLimited(wait)
        if status == 400 and "temperature" in json.dumps(payload) and "temperature" in body:
            # The model refuses a temperature setting: send without it from now on.
            self._no_temperature = True
            return self.complete(system, user, timeout=timeout)
        if status != 200:
            msg = json.dumps(payload)[:300]
            raise ModelError(f"HTTP {status}: {msg}")
        reply = self._parse(payload)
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
