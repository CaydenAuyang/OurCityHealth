"""Labeling through a batch API: submit many requests at once, collect the results later.

Cheaper than one request at a time (the price is ``batch_discount`` times the normal price,
set in ``config/models.yml``) and not subject to per-minute limits. As everywhere in this
package, the endpoint, model and key come from config; the code names no provider.

Two ways in. ``submit`` and ``collect`` send many items in one request and read an array back
(the headline labeler; ``messages`` shape only). ``submit_items`` and ``collect_items`` send
one request per item, the same bytes ``models.Client`` would send, on any of the three text
API shapes (the reference panel's reads). The second half of this file holds them.

State lives in the work folder: one ``batch_<id>.json`` per submitted batch, holding which
items each request carries, so collecting can be resumed and nothing is labeled twice.

A role's ``effort`` (models.yml), or the one a run passes, goes into every request, as in a
single request (``models.Client``), and is stored with the batch and on every row collected
from it. A redirect is followed only to the same host: following one elsewhere would send the
key in the request's headers to whatever address the reply names.
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from .coding import parse_array
from .models import (
    EFFORTS,
    ModelError,
    auth_headers,
    cost_usd,
    key_from_env,
    messages_body,
    parse_reply,
    request_body,
)

MAX_REQUESTS_PER_BATCH = 50_000  # below the API's limit of 100,000 requests
# The API refuses a batch body over 256 MB; stay well under it. The all-cities run's first
# submit sent 50,000 requests of about 30 KB each in one body and the server cut it off.
MAX_BATCH_BYTES = 200 * 1024**2


def split(reqs: Sequence[dict], *, max_requests: int, max_bytes: int) -> list[list[dict]]:
    """Consecutive groups of requests, each under both limits."""
    parts: list[list[dict]] = []
    cur: list[dict] = []
    size = 2  # the braces around {"requests": [...]}
    for r in reqs:
        n = len(json.dumps(r).encode("utf-8")) + 1
        if cur and (len(cur) >= max_requests or size + n > max_bytes):
            parts.append(cur)
            cur, size = [], 2
        cur.append(r)
        size += n
    if cur:
        parts.append(cur)
    return parts


def _headers(cfg: Mapping, key: str) -> dict:
    return {
        "content-type": "application/json",
        "x-api-key": key,
        "anthropic-version": cfg.get("api_version", "2023-06-01"),
    }


class _SameHostRedirect(urllib.request.HTTPRedirectHandler):
    """Follows a redirect only to the same scheme and host. The request carries the key in
    its headers, and the standard handler copies them to wherever the reply points."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old, new = urllib.parse.urlsplit(req.full_url), urllib.parse.urlsplit(newurl)
        if (new.scheme, new.hostname, new.port) != (old.scheme, old.hostname, old.port):
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPENER = urllib.request.build_opener(_SameHostRedirect)


def http_bytes(
    method: str, url: str, headers: dict, data: bytes | None = None, timeout: float = 900
) -> tuple[int, bytes]:
    """One request with the body as it goes on the wire. A reply with an error status is
    returned, not raised; a request that got no reply raises (``URLError``, ``OSError``)."""
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with _OPENER.open(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def http(method: str, url: str, headers: dict, body: dict | None = None) -> tuple[int, bytes]:
    data = None if body is None else json.dumps(body).encode("utf-8")
    return http_bytes(method, url, headers, data, timeout=300)


Http = Callable[[str, str, dict, dict | None], tuple[int, bytes]]
# A batch id names a file in the work folder and a path on the API: letters, digits, '_', '-'.
_BATCH_ID = re.compile(r"[A-Za-z0-9_-]{1,200}")


def _endpoint(cfg: Mapping) -> str:
    """The role's batch endpoint, which must be https: every request carries the key."""
    url = str(cfg.get("batch_endpoint") or "")
    if not url:
        raise ModelError(f"role {cfg.get('role')!r} has no batch_endpoint in models.yml")
    if urllib.parse.urlsplit(url).scheme != "https" or not urllib.parse.urlsplit(url).hostname:
        raise ModelError(f"role {cfg.get('role')!r}: the batch_endpoint must be an https address")
    return url


def _same_origin(url: str, endpoint: str) -> bool:
    """Whether ``url`` is on the endpoint's own scheme, host and port: the only place the
    key may go. A results address in a batch's status reply is the API's word, not ours."""
    a, b = urllib.parse.urlsplit(str(url)), urllib.parse.urlsplit(endpoint)
    try:
        return (a.scheme, a.hostname, a.port) == (b.scheme, b.hostname, b.port)
    except ValueError:  # a port that is not a number
        return False


def batch_effort(cfg: Mapping, effort: str | None = None) -> str | None:
    """The effort a batch sends: the run's own setting, else the role's (models.yml), else
    none. An unknown name stops before anything is sent."""
    e = effort if effort is not None else cfg.get("effort")
    if e is not None and e not in EFFORTS:
        raise ModelError(f"role {cfg.get('role')!r}: unknown effort {e!r}")
    return e


def requests_for(
    items: Sequence[Mapping],
    *,
    cfg: Mapping,
    system: str,
    fmt: Callable[[int, Mapping], str],
    per_request: int,
    effort: str | None = None,
) -> tuple[list[dict], dict[str, list[str]]]:
    """Batch requests of ``per_request`` items each, and custom_id -> item ids. Each request
    carries the effort ``batch_effort`` picks, in the same field a single request uses."""
    eff = batch_effort(cfg, effort)
    reqs, owners = [], {}
    for start in range(0, len(items), per_request):
        chunk = items[start : start + per_request]
        cid = f"r{start:08d}-{chunk[0]['item_id']}"
        owners[cid] = [it["item_id"] for it in chunk]
        params = messages_body(
            cfg,
            system,
            "ITEMS\n" + "\n".join(fmt(i + 1, r) for i, r in enumerate(chunk)),
        )
        if eff:
            params["output_config"] = {"effort": eff}
        reqs.append({"custom_id": cid, "params": params})
    return reqs, owners


def submit(
    items: Sequence[Mapping],
    *,
    cfg: Mapping,
    system: str,
    fmt: Callable[[int, Mapping], str],
    per_request: int,
    work: Path,
    tag: Mapping[str, str],
    http_fn: Http = http,
    key: str | None = None,
    effort: str | None = None,
) -> list[str]:
    """Submit the items. Returns the batch ids. Items already in a pending or collected
    batch must be left out by the caller (``pending_item_ids``). ``effort`` as in
    ``requests_for``."""
    endpoint = _endpoint(cfg)
    # ``key_env`` can name several variables (models.yml ref_a); the first one set is used.
    key = key if key is not None else key_from_env(cfg.get("key_env"))
    if not key:
        raise ModelError(f"no key: set {cfg.get('key_env')} in the environment")
    eff = batch_effort(cfg, effort)
    reqs, owners = requests_for(
        items, cfg=cfg, system=system, fmt=fmt, per_request=per_request, effort=eff
    )
    ids = []
    for part in split(reqs, max_requests=MAX_REQUESTS_PER_BATCH, max_bytes=MAX_BATCH_BYTES):
        # Each accepted batch is saved before the next is sent, so a failure partway keeps
        # the earlier ones and a rerun leaves their items out.
        for attempt in range(3):
            try:
                status, body = http_fn("POST", endpoint, _headers(cfg, key), {"requests": part})
                break
            except (urllib.error.URLError, OSError) as e:
                if attempt == 2:
                    raise ModelError(f"batch submit failed after {len(ids)} batches: {e}") from e
        if status != 200:
            raise ModelError(f"batch submit HTTP {status}: {body[:300]!r}")
        b = json.loads(body)
        if not isinstance(b.get("id"), str) or not _BATCH_ID.fullmatch(b["id"]):
            # It names a file here: an id like "../x" would write outside the work folder.
            raise ModelError(
                f"batch submit: the API returned a batch id that is not letters, digits, '_' "
                f"or '-' ({str(b.get('id'))[:40]!r}); {len(ids)} batches saved before it"
            )
        state = {
            "id": b["id"],
            "status": b.get("processing_status"),
            "owners": {r["custom_id"]: owners[r["custom_id"]] for r in part},
            "tag": dict(tag),
            "collected": False,
        }
        if eff:
            state["effort"] = eff
        work.mkdir(parents=True, exist_ok=True)
        (work / f"batch_{b['id']}.json").write_text(json.dumps(state), encoding="utf-8")
        ids.append(b["id"])
    return ids


def states(work: Path) -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(work.glob("batch_*.json"))]


def pending_item_ids(work: Path) -> set[str]:
    """Items in a batch that is not collected yet."""
    out: set[str] = set()
    for s in states(work):
        if not s["collected"]:
            for ids in s["owners"].values():
                out.update(ids)
    return out


def collect(
    *,
    cfg: Mapping,
    parse: Callable[[str], tuple[int, dict]],
    work: Path,
    out: Path,
    http_fn: Http = http,
    key: str | None = None,
) -> dict:
    """Collect every ended batch into ``out`` (jsonl). Returns counts and token use.

    A request whose reply is missing items or failed leaves those items unlabeled; the next
    ``label`` run submits them again.
    """
    endpoint = _endpoint(cfg)
    key = key if key is not None else key_from_env(cfg.get("key_env"))
    h = _headers(cfg, key)
    summary = {
        "ended": 0,
        "in_progress": 0,
        "labeled": 0,
        "failed_requests": 0,
        "input_tokens": 0,
        "output_tokens": 0,
        "first_error": None,
    }
    for s in states(work):
        if s["collected"]:
            continue
        if not _BATCH_ID.fullmatch(str(s.get("id"))):
            raise ModelError(f"batch state file with an unusable id: {str(s.get('id'))[:40]!r}")
        status, body = http_fn("GET", f"{endpoint}/{s['id']}", h, None)
        if status != 200:
            raise ModelError(f"batch status HTTP {status}: {body[:300]!r}")
        b = json.loads(body)
        if b.get("processing_status") != "ended":
            summary["in_progress"] += 1
            continue
        if not _same_origin(b.get("results_url", ""), endpoint):
            # The key goes with this request: only to the API's own https host.
            raise ModelError(
                f"batch {s['id']}: the results address is not on {endpoint}'s https host; "
                "not fetched"
            )
        status, body = http_fn("GET", b["results_url"], h, None)
        if status != 200:
            raise ModelError(f"batch results HTTP {status}: {body[:300]!r}")
        rows = []
        for line in body.decode("utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            owners = s["owners"].get(r["custom_id"], [])
            res = r.get("result", {})
            if res.get("type") != "succeeded":
                summary["failed_requests"] += 1
                if summary["first_error"] is None:  # shown so a refused request is not silent
                    summary["first_error"] = json.dumps(res)[:300]
                continue
            msg = res["message"]
            u = msg.get("usage", {})
            summary["input_tokens"] += int(u.get("input_tokens", 0))
            summary["output_tokens"] += int(u.get("output_tokens", 0))
            text = "".join(c.get("text", "") for c in msg.get("content", []))
            try:
                arr = parse_array(text)
            except (ValueError, json.JSONDecodeError):
                summary["failed_requests"] += 1
                continue
            got = {}
            for x in arr:
                try:
                    n, fields = parse(x)
                except (ValueError, TypeError):
                    continue
                if 1 <= n <= len(owners) and n not in got:
                    got[n] = fields
            for n, fields in sorted(got.items()):
                rows.append(
                    {
                        "item_id": owners[n - 1],
                        **fields,
                        "model_version": msg.get("model", ""),
                        **s["tag"],
                        **({"effort": s["effort"]} if s.get("effort") else {}),
                        "batch": s["id"],
                    }
                )
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("a", encoding="utf-8") as fh:
            for row in rows:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        s["collected"] = True
        s["status"] = "ended"
        (work / f"batch_{s['id']}.json").write_text(json.dumps(s), encoding="utf-8")
        summary["ended"] += 1
        summary["labeled"] += len(rows)
    p = cfg.get("price_per_mtok") or {}
    disc = float(cfg.get("batch_discount", 1.0))
    summary["usd"] = round(
        disc
        * (
            summary["input_tokens"] / 1e6 * float(p.get("input", 0))
            + summary["output_tokens"] / 1e6 * float(p.get("output", 0))
        ),
        4,
    )
    return summary


def plan_by_city(
    items: Sequence[Mapping],
    usd_per_item: float,
    budget_usd: float,
    population: Mapping[str, int] | None = None,
) -> tuple[list[Mapping], list[str], list[str]]:
    """Whole cities, largest first, while the estimate stays within the budget.

    Returns (items to submit, cities included, cities left for later). Cayden's rule: label
    the largest cities first, stop at the limit, continue after the credits reset. Largest
    means most people (``population``); without it, most items to label.
    """
    by_city: dict[str, list[Mapping]] = {}
    for it in items:
        by_city.setdefault(it["city"], []).append(it)
    if population is not None:
        order = sorted(by_city, key=lambda c: (-population.get(c, 0), c))
    else:
        order = sorted(by_city, key=lambda c: (-len(by_city[c]), c))
    take, used, left = [], 0.0, []
    for c in order:
        cost = len(by_city[c]) * usd_per_item
        if used + cost <= budget_usd and not left:
            take.append(c)
            used += cost
        else:
            left.append(c)
    return [it for c in take for it in by_city[c]], take, left


# ==============================================================================================
# One request per item, on any of the three text API shapes (the reference panel's reads)
# ==============================================================================================
#
# What each shape's batch API looks like, from the three providers' own pages (read
# 2026-12-14; built against stand-ins, see DECISIONS.md, "Batch paths for all three panel
# models"):
#
# messages          POST batch_endpoint {"requests": [{"custom_id", "params": body}]};
#                   GET batch_endpoint/<id> -> processing_status, results_url (lines of
#                   {"custom_id", "result": {"type", "message"}}).
# chat_completions  the requests go up as a file of lines {"custom_id", "method": "POST",
#                   "url": <path>, "body": body} (POST batch_files_endpoint, multipart,
#                   purpose=batch); POST batch_endpoint {"input_file_id", "endpoint": <path>,
#                   "completion_window", "metadata"}; GET batch_endpoint/<id> -> status,
#                   output_file_id, error_file_id; GET batch_files_endpoint/<file>/content.
# generate_content  POST batch_endpoint (with the model in it) {"batch": {"display_name",
#                   "input_config": {"requests": {"requests": [{"request": body, "metadata":
#                   {"key"}}]}}}} -> {"name": "batches/<id>"}; GET batch_status_endpoint ->
#                   state, and the replies inline in the same order as the requests.
#
# Money rules of this half:
# - A batch is created at most once for a set of items. Before the create request is sent an
#   intent file is written; it is replaced by the batch's state file only once the batch id
#   is stored. A create whose reply was lost is never sent again blindly: where the API lets
#   a batch carry our own reference it is looked up by that reference, and otherwise the
#   intent stays and ``submit_items`` refuses until someone settles it (``adopt_intent`` or
#   ``drop_intent``).
# - An item that is in an intent or in a batch not collected yet cannot be submitted again.
# - Collected replies are written to ``results_<id>.jsonl`` in one step, then the batch is
#   marked collected, so collecting twice writes the same file and adds nothing.
# - The key goes only to the configured batch addresses, all of which must be https and on
#   the batch endpoint's own host. Ids and addresses in a reply are the API's word, not
#   ours: an id must be letters, digits, '_' or '-', and a results address must be on that
#   host.

Send = Callable[[str, str, dict, bytes | None], tuple[int, bytes]]

# Requests and bytes in one batch, under each API's own limit: 100,000 requests and 256 MB
# (messages), 50,000 requests and a 200 MB file (chat_completions), 20 MB for a body with
# the requests inline (generate_content).
ITEM_LIMITS = {
    "messages": (50_000, 200 * 1024**2),
    "chat_completions": (40_000, 180 * 1024**2),
    "generate_content": (5_000, 15 * 1024**2),
}
# States after which a batch does not change any more. generate_content states come with a
# prefix (BATCH_STATE_ or JOB_STATE_ depending on the page), dropped before the lookup.
_DONE = {
    "messages": ("ended",),
    "chat_completions": ("completed", "failed", "expired", "cancelled"),
    "generate_content": ("SUCCEEDED", "FAILED", "CANCELLED", "EXPIRED"),
}
# An intent this young may belong to a create request the API is still working on.
INTENT_WAIT_S = 600.0
_LIST_PAGES = 10
_REF = re.compile(r"[0-9a-f]{32}")
_NETWORK = (urllib.error.URLError, OSError)


class Unsettled(ModelError):
    """A submit that stopped before its batch id was stored, and whose batch cannot be shown
    to exist or not. Nothing more is submitted from the folder until it is settled."""


def _json(body: bytes, what: str):
    try:
        return json.loads(body)
    except ValueError as e:
        raise ModelError(f"{what}: the reply is not JSON") from e


def _address(cfg: Mapping, name: str, default: str | None = None, **parts: str) -> str:
    """A configured batch address with ``{model}`` and ``{id}`` filled in. It must be https
    and on the batch endpoint's own host: the key travels with every request to it."""
    base = _endpoint(cfg)
    raw = str(cfg.get(name) or default or "")
    if not raw:
        raise ModelError(f"role {cfg.get('role')!r} has no {name} in models.yml")
    try:
        url = raw.format(model=cfg.get("model", ""), **parts)
    except (KeyError, IndexError, ValueError) as e:
        raise ModelError(f"role {cfg.get('role')!r}: {name} in models.yml cannot be filled") from e
    if not _same_origin(url, base.format(model=cfg.get("model", ""))):
        raise ModelError(
            f"role {cfg.get('role')!r}: {name} must be on the batch_endpoint's own https host"
        )
    return url


def _create_url(cfg: Mapping) -> str:
    return _address(cfg, "batch_endpoint")


def _by_id(cfg: Mapping, name: str, tail: str, batch_id: str) -> str:
    """A batch's own address: the configured one, or for the two shapes whose create address
    is plain, that address with ``tail`` added."""
    default = None if cfg.get("api") == "generate_content" else _endpoint(cfg) + tail
    return _address(cfg, name, default, id=batch_id)


def _status_url(cfg: Mapping, batch_id: str) -> str:
    return _by_id(cfg, "batch_status_endpoint", "/{id}", batch_id)


def _cancel_url(cfg: Mapping, batch_id: str) -> str:
    return _by_id(cfg, "batch_cancel_endpoint", "/{id}/cancel", batch_id)


def _list_url(cfg: Mapping) -> str:
    return _address(cfg, "batch_list_endpoint", _endpoint(cfg))


def _file_url(cfg: Mapping, file_id: str | None = None) -> str:
    url = _address(cfg, "batch_files_endpoint")
    return url if file_id is None else f"{url}/{file_id}/content"


def _request_path(cfg: Mapping) -> str:
    """The path a batched request names: the role's own single-request address, on that API."""
    return str(cfg.get("batch_request_path") or urllib.parse.urlsplit(cfg["endpoint"]).path)


def _checked_id(value: object, what: str) -> str:
    if not isinstance(value, str) or not _BATCH_ID.fullmatch(value):
        raise ModelError(
            f"{what}: the API returned an id that is not letters, digits, '_' or '-' "
            f"({str(value)[:40]!r})"
        )
    return value


def _key(cfg: Mapping, key: str | None) -> str:
    key = key if key is not None else key_from_env(cfg.get("key_env"))
    if not key:
        raise ModelError(f"no key: set {cfg.get('key_env')} in the environment")
    return key


def _shape(cfg: Mapping) -> str:
    api = cfg.get("api")
    if api not in ITEM_LIMITS:
        raise ModelError(f"role {cfg.get('role')!r}: no batch path for api shape {api!r}")
    return api


def _write(path: Path, text: str) -> None:
    """Write a file in one step: a reader sees the old file or the new one, never half."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _multipart(fields: Mapping[str, str], filename: str, content: bytes) -> tuple[str, bytes]:
    """A multipart/form-data body with plain fields and one file part named ``file``."""
    boundary = uuid.uuid4().hex
    while boundary.encode() in content:
        boundary = uuid.uuid4().hex
    out = []
    for name, value in fields.items():
        out.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n'
            f"{value}\r\n".encode()
        )
    out.append(
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; '
        f'filename="{filename}"\r\nContent-Type: application/jsonl\r\n\r\n'.encode()
    )
    out += [content, f"\r\n--{boundary}--\r\n".encode()]
    return f"multipart/form-data; boundary={boundary}", b"".join(out)


# -- what goes on the wire ----------
def _wire(api: str, cid: str, body: dict, path: str) -> dict:
    """One item's request as the shape's batch API takes it."""
    if api == "messages":
        return {"custom_id": cid, "params": body}
    if api == "chat_completions":
        return {"custom_id": cid, "method": "POST", "url": path, "body": body}
    return {"request": body, "metadata": {"key": cid}}


def item_requests(
    items: Sequence[Mapping], *, cfg: Mapping, effort: str | None = None
) -> list[tuple[str, str, dict]]:
    """(custom id, item id, body) for each item. ``items`` are {"item_id", "system", "user"};
    the body is the one ``models.Client`` would send for the same role and effort. An item id
    may appear once."""
    _shape(cfg)
    eff = batch_effort(cfg, effort)
    seen: set[str] = set()
    out = []
    for n, it in enumerate(items):
        iid = it["item_id"]
        if not isinstance(iid, str) or not iid or iid in seen:
            raise ModelError(f"batch items: item id {str(iid)[:40]!r} is empty, not text or twice")
        seen.add(iid)
        out.append((f"q{n:07d}", iid, request_body(cfg, it["system"], it["user"], effort=eff)))
    return out


# -- intents ----------
def intents(work: Path) -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(work.glob("intent_*.json"))]


def _intent_path(work: Path, ref: str) -> Path:
    if not _REF.fullmatch(str(ref)):
        raise ModelError(f"not an intent reference: {str(ref)[:40]!r}")
    return work / f"intent_{ref}.json"


def _state_path(work: Path, batch_id: str) -> Path:
    return work / f"batch_{batch_id}.json"


def waiting_item_ids(work: Path) -> set[str]:
    """Items that may not be submitted again: in a batch not collected yet, or in an intent
    whose batch may exist."""
    out = pending_item_ids(work)
    for it in intents(work):
        for ids in it["owners"].values():
            out.update(ids)
    return out


def _to_state(work: Path, intent: Mapping, batch_id: str, status: object) -> None:
    """The intent becomes the batch's state file. State first, then the intent goes: a stop in
    between leaves both, and ``settle_intents`` drops an intent whose batch has a state."""
    state = {k: v for k, v in intent.items() if k != "written"}
    state.update({"id": batch_id, "status": status, "collected": False})
    _write(_state_path(work, batch_id), json.dumps(state))
    _intent_path(work, intent["ref"]).unlink(missing_ok=True)


def adopt_intent(work: Path, ref: str, batch_id: str) -> None:
    """Settle an intent by hand: the batch it was written for exists under ``batch_id``."""
    path = _intent_path(work, ref)
    intent = json.loads(path.read_text(encoding="utf-8"))
    _to_state(work, intent, _batch_id(str(intent.get("api")), batch_id, "adopt"), None)


def drop_intent(work: Path, ref: str) -> None:
    """Settle an intent by hand: no batch was created for it, so its items are free again."""
    _intent_path(work, ref).unlink()


def _listed(cfg: Mapping, api: str, send: Send, headers: dict) -> list[tuple[str, str]]:
    """(our reference, batch id) for the account's recent batches, newest pages first. Only
    the two shapes whose batches can carry a reference of ours."""
    out: list[tuple[str, str]] = []
    cursor = None
    for _ in range(_LIST_PAGES):
        if api == "chat_completions":
            q = {"limit": "100", **({"after": cursor} if cursor else {})}
        else:
            q = {"pageSize": "100", **({"pageToken": cursor} if cursor else {})}
        status, body = send("GET", _list_url(cfg) + "?" + urllib.parse.urlencode(q), headers, None)
        if status != 200:
            raise ModelError(f"batch list HTTP {status}: {body[:300]!r}")
        b = _json(body, "batch list")
        if api == "chat_completions":
            for x in b.get("data") or []:
                out.append((str((x.get("metadata") or {}).get("ref") or ""), str(x.get("id"))))
            cursor = b.get("last_id") if b.get("has_more") else None
        else:
            for x in b.get("operations") or b.get("batches") or []:
                meta = x.get("metadata") if isinstance(x.get("metadata"), dict) else x
                ref = meta.get("displayName") or meta.get("display_name") or ""
                out.append((str(ref), str(x.get("name") or meta.get("name") or "")))
            cursor = b.get("nextPageToken")
        if not cursor:
            break
    return out


def _batch_id(api: str, value: object, what: str) -> str:
    """The id a batch is stored and asked for under. generate_content names a batch
    ``batches/<id>``."""
    if api == "generate_content" and isinstance(value, str) and value.startswith("batches/"):
        value = value[len("batches/") :]
    return _checked_id(value, what)


def settle_intents(
    work: Path,
    *,
    cfg: Mapping,
    send: Send = http_bytes,
    key: str | None = None,
    now: Callable[[], float] = time.time,
) -> dict:
    """Settle every intent in the folder, or stop. An intent whose batch has a state file is
    dropped. Otherwise the batch is looked up at the API by the intent's reference: found, it
    is adopted; not found and older than ``INTENT_WAIT_S``, the intent is dropped (no batch
    was created). An intent too young to tell, or on a shape whose batches carry no reference
    (``messages``), raises ``Unsettled``."""
    api = _shape(cfg)
    summary = {"adopted": [], "dropped": []}
    listed: list[tuple[str, str]] | None = None
    have = {s.get("ref") for s in states(work)}
    for it in intents(work):
        ref = it["ref"]
        if it.get("role") != cfg.get("role"):
            raise ModelError(
                f"intent {ref[:8]} in {work.name} belongs to role {it.get('role')!r}, not "
                f"{cfg.get('role')!r}: one folder per role"
            )
        if ref in have:
            _intent_path(work, ref).unlink(missing_ok=True)
            continue
        n = sum(len(v) for v in it["owners"].values())
        if api == "messages":
            raise Unsettled(
                f"a submit of {n} items stopped before its batch id was stored (intent {ref}, "
                f"written {it.get('written')}). This API's batches carry no reference of ours, "
                "so look at the account's batch list: if a batch was created then, call "
                "adopt_intent(work, ref, batch_id); if not, drop_intent(work, ref)."
            )
        if listed is None:
            listed = _listed(cfg, api, send, auth_headers(cfg, _key(cfg, key)))
        found = [bid for r, bid in listed if r == ref]
        if found:
            _to_state(work, it, _batch_id(api, found[0], "batch list"), None)
            summary["adopted"].append(ref)
        elif now() - float(it.get("written_s") or 0) < INTENT_WAIT_S:
            raise Unsettled(
                f"a submit of {n} items stopped before its batch id was stored (intent {ref}) "
                f"and no batch with that reference is listed yet. Try again in "
                f"{INTENT_WAIT_S / 60:.0f} minutes."
            )
        else:
            _intent_path(work, ref).unlink(missing_ok=True)
            summary["dropped"].append(ref)
    return summary


# -- submit ----------
# Statuses of a create request after which the batch may exist all the same: the server or a
# gateway in front of it gave up on the reply, not necessarily on the work.
_MAYBE_CREATED = (408, 500, 502, 503, 504, 524, 529)


def _created(status: int, body: bytes) -> dict:
    """The reply to a create request. A refusal raises ``ModelError`` (no batch exists).
    Anything that leaves it open whether the batch exists raises ``Unsettled``."""
    if status in _MAYBE_CREATED:
        raise Unsettled(f"batch submit HTTP {status}: the batch may have been created")
    if not 200 <= status < 300:
        raise ModelError(f"batch submit HTTP {status}: {body[:300]!r}")
    try:
        b = json.loads(body)
    except ValueError:
        b = None
    if not isinstance(b, dict):
        raise Unsettled("batch submit: accepted, but the reply cannot be read")
    return b


def _create(
    api: str, cfg: Mapping, part: Sequence[tuple[str, str, dict]], ref: str, send: Send, h: dict
) -> tuple[object, object]:
    """Create one batch at the API. Returns (id as the API gave it, status). Raises
    ``ModelError`` when the API refused it (nothing was created) and ``Unsettled`` when the
    batch may exist; a create request that got no reply raises the network error itself."""
    path = _request_path(cfg)
    wire = [_wire(api, cid, body, path) for cid, _iid, body in part]
    if api == "messages":
        b = _created(*send("POST", _create_url(cfg), h, json.dumps({"requests": wire}).encode()))
        return b.get("id"), b.get("processing_status")
    if api == "chat_completions":
        lines = "\n".join(json.dumps(w) for w in wire).encode("utf-8")
        ctype, data = _multipart({"purpose": "batch"}, f"{ref}.jsonl", lines)
        up = {k: v for k, v in h.items() if k != "content-type"} | {"content-type": ctype}
        # An upload is not a batch: nothing runs or is billed until the create below, so a
        # lost upload is simply sent again.
        for attempt in range(3):
            try:
                status, body = send("POST", _file_url(cfg), up, data)
                break
            except _NETWORK as e:
                if attempt == 2:
                    raise ModelError(f"batch file upload failed: {type(e).__name__}") from e
        if status != 200:
            raise ModelError(f"batch file upload HTTP {status}: {body[:300]!r}")
        file_id = _checked_id(_json(body, "batch file upload").get("id"), "batch file upload")
        req = {
            "input_file_id": file_id,
            "endpoint": path,
            "completion_window": str(cfg.get("batch_window") or "24h"),
            "metadata": {"ref": ref},
        }
        b = _created(*send("POST", _create_url(cfg), h, json.dumps(req).encode()))
        return b.get("id"), b.get("status")
    req = {"batch": {"display_name": ref, "input_config": {"requests": {"requests": wire}}}}
    b = _created(*send("POST", _create_url(cfg), h, json.dumps(req).encode()))
    return b.get("name"), _state_of(api, b)


def submit_items(
    items: Sequence[Mapping],
    *,
    cfg: Mapping,
    work: Path,
    tag: Mapping[str, str],
    send: Send = http_bytes,
    key: str | None = None,
    effort: str | None = None,
    now: Callable[[], float] = time.time,
) -> list[str]:
    """Submit one request per item ({"item_id", "system", "user"}). Returns the batch ids.

    ``work`` holds one role's batches and nothing else. Open intents are settled first
    (``settle_intents``), and an item already waiting in the folder is refused, so nothing is
    sent, and billed, twice. The spending line is the caller's: it books each request at its
    worst case (``panel.worst_case_usd(..., batch=True)``) before calling this."""
    api = _shape(cfg)
    key = _key(cfg, key)
    h = auth_headers(cfg, key)
    # A config that cannot create a batch, or ask for its state afterwards, stops here, unsent.
    _create_url(cfg)
    _status_url(cfg, "x")
    if api == "chat_completions":
        _file_url(cfg)
    settle_intents(work, cfg=cfg, send=send, key=key, now=now)
    eff = batch_effort(cfg, effort)
    reqs = item_requests(items, cfg=cfg, effort=eff)
    again = waiting_item_ids(work) & {iid for _cid, iid, _body in reqs}
    if again:
        raise ModelError(
            f"{len(again)} of the items are already in a batch of this folder that is not "
            f"collected (first {sorted(again)[0]!r}); nothing submitted"
        )
    max_requests, max_bytes = ITEM_LIMITS[api]
    path = _request_path(cfg)
    sized = [_wire(api, cid, body, path) for cid, _iid, body in reqs]
    ids: list[str] = []
    at = 0
    for group in split(sized, max_requests=max_requests, max_bytes=max_bytes):
        part = reqs[at : at + len(group)]
        at += len(group)
        ref = uuid.uuid4().hex
        t = now()
        intent = {
            "ref": ref,
            "kind": "items",
            "role": cfg.get("role"),
            "api": api,
            "model": cfg.get("model"),
            "owners": {cid: [iid] for cid, iid, _body in part},
            "tag": dict(tag),
            **({"effort": eff} if eff else {}),
            "written": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t)),
            "written_s": t,
        }
        _write(_intent_path(work, ref), json.dumps(intent))
        kept = f"intent {ref} is kept and settled by the next submit ({len(ids)} batches saved)"
        try:
            raw_id, status = _create(api, cfg, part, ref, send, h)
        except Unsettled as e:
            raise Unsettled(f"{e}; {kept}") from e
        except ModelError:
            # Refused, or stopped before the create request went out: no batch exists.
            _intent_path(work, ref).unlink(missing_ok=True)
            raise
        except _NETWORK as e:
            # The create request got no reply. The batch may exist; the intent stays and the
            # next submit looks it up before anything else is sent.
            raise Unsettled(f"batch submit got no reply ({type(e).__name__}); {kept}") from e
        try:
            batch_id = _batch_id(api, raw_id, "batch submit")
        except ModelError as e:
            # Created, but under an id that cannot be stored: the intent stays.
            raise Unsettled(f"{e}; {kept}") from e
        _to_state(work, intent, batch_id, status)
        ids.append(batch_id)
    return ids


# -- collect ----------
def _state_of(api: str, b: Mapping) -> str:
    """A batch's state in the shape's own words (generate_content without its prefix)."""
    if api == "messages":
        return str(b.get("processing_status") or "")
    if api == "chat_completions":
        return str(b.get("status") or "")
    meta = b.get("metadata") if isinstance(b.get("metadata"), dict) else {}
    raw = str(meta.get("state") or b.get("state") or "")
    return re.sub(r"^(BATCH|JOB)_STATE_", "", raw)


def _lines(body: bytes, what: str) -> list[dict]:
    out = []
    for line in body.decode("utf-8", "replace").splitlines():
        if line.strip():
            row = _json(line.encode("utf-8"), what)
            if isinstance(row, dict):
                out.append(row)
    return out


def _error_kind(err: object) -> str:
    """A short name for a request's error, from the API's own code where it gives one. Never
    the message: it can repeat the request."""
    if isinstance(err, dict):
        inner = err.get("error") if isinstance(err.get("error"), dict) else err
        for k in ("type", "status", "code"):
            v = inner.get(k)
            if isinstance(v, str | int) and re.fullmatch(r"[A-Za-z0-9_.-]{1,60}", str(v)):
                return str(v)
    return "error"


def _inline_responses(b: Mapping) -> list | None:
    """The replies of a generate_content batch sent inline, wherever this API version puts
    them. None when the reply holds no such list."""
    spots = (
        ("response", "inlinedResponses", "inlinedResponses"),
        ("response", "inlinedResponses"),
        ("response", "output", "inlinedResponses", "inlinedResponses"),
        ("metadata", "output", "inlinedResponses", "inlinedResponses"),
        ("dest", "inlinedResponses"),
    )
    for spot in spots:
        cur: object = b
        for k in spot:
            cur = cur.get(k) if isinstance(cur, dict) else None
        if isinstance(cur, list):
            return cur
    return None


def _gather(
    api: str, cfg: Mapping, s: Mapping, b: Mapping, state: str, send: Send, h: dict
) -> tuple[dict[str, tuple[bool, object]], str]:
    """custom id -> (answered, the reply's payload or a failure reason), and how the replies
    were matched to requests ("id" or "position")."""
    got: dict[str, tuple[bool, object]] = {}
    owners = s["owners"]
    if api == "messages":
        if not _same_origin(b.get("results_url", ""), _create_url(cfg)):
            raise ModelError(f"batch {s['id']}: the results address is not on the API's host")
        status, body = send("GET", b["results_url"], h, None)
        if status != 200:
            raise ModelError(f"batch results HTTP {status}: {body[:300]!r}")
        for r in _lines(body, "batch results"):
            res = r.get("result") if isinstance(r.get("result"), dict) else {}
            if res.get("type") == "succeeded":
                got[str(r.get("custom_id"))] = (True, res.get("message"))
            else:
                kind = str(res.get("type") or "error")
                if kind == "errored":
                    kind = _error_kind(res.get("error"))
                got[str(r.get("custom_id"))] = (False, f"not answered: {kind[:60]}")
        return got, "id"
    if api == "chat_completions":
        if state == "failed":
            kind = _error_kind(((b.get("errors") or {}).get("data") or [{}])[0])
            return {cid: (False, f"batch refused: {kind}") for cid in owners}, "id"
        for field in ("output_file_id", "error_file_id"):
            if not b.get(field):
                continue
            fid = _checked_id(b[field], f"batch {s['id']} {field}")
            status, body = send("GET", _file_url(cfg, fid), h, None)
            if status != 200:
                raise ModelError(f"batch results HTTP {status}: {body[:300]!r}")
            for r in _lines(body, "batch results"):
                resp = r.get("response") if isinstance(r.get("response"), dict) else {}
                cid = str(r.get("custom_id"))
                if resp.get("status_code") == 200 and not r.get("error"):
                    got[cid] = (True, resp.get("body"))
                elif cid not in got:
                    kind = _error_kind(r.get("error") or resp.get("body"))
                    got[cid] = (False, f"not answered: {kind} (HTTP {resp.get('status_code')})")
        return got, "id"
    if state == "FAILED":
        kind = _error_kind(b.get("error"))
        return {cid: (False, f"batch refused: {kind}") for cid in owners}, "id"
    responses = _inline_responses(b)
    if responses is None:
        if state == "SUCCEEDED":
            raise ModelError(
                f"batch {s['id']}: finished, but its replies are not inline in the reply "
                "(this code sends requests inline and reads them back the same way)"
            )
        return got, "id"
    keyed = []
    for r in responses:
        meta = r.get("metadata") if isinstance(r, dict) else None
        k = meta.get("key") if isinstance(meta, dict) else None
        keyed.append(k if isinstance(k, str) else None)
    order = list(owners)
    if all(k in owners for k in keyed) and len(set(keyed)) == len(keyed):
        pairs, how = list(zip(keyed, responses, strict=True)), "id"
    elif not any(keyed) and len(responses) == len(order):
        # No keys came back: the API documents the replies as being in the requests' order.
        pairs, how = list(zip(order, responses, strict=True)), "position"
    else:
        raise ModelError(
            f"batch {s['id']}: {len(responses)} replies for {len(order)} requests and they "
            "cannot be matched to the requests; nothing collected"
        )
    for cid, r in pairs:
        r = r if isinstance(r, dict) else {}
        if isinstance(r.get("response"), dict) and not r.get("error"):
            got[cid] = (True, r["response"])
        else:
            got[cid] = (False, f"not answered: {_error_kind(r.get('error'))}")
    return got, how


def results_path(work: Path, batch_id: str) -> Path:
    return work / f"results_{batch_id}.jsonl"


def collect_items(
    *, cfg: Mapping, work: Path, send: Send = http_bytes, key: str | None = None
) -> dict:
    """Collect every finished item batch of the folder into ``results_<id>.jsonl``: one row
    per item, an answered one with the reply's text, token counts and cost at the batch price,
    a failed one with a short reason and whether the API answered it (an answered request is
    billed even when its reply cannot be used). Returns counts and the batch-price total.

    An item whose row is not ``ok`` is the caller's to submit again. A reply without usable
    token counts has ``metered`` false and no ``cost_usd``: the caller keeps its worst case."""
    api = _shape(cfg)
    h = auth_headers(cfg, _key(cfg, key))
    summary = {
        "ended": 0,
        "in_progress": 0,
        "answered": 0,
        "failed": 0,
        "unmetered": 0,
        "input_tokens": 0,
        "output_tokens": 0,
        "usd": 0.0,
        "matched_by_position": 0,
    }
    for s in states(work):
        if s["collected"]:
            continue
        if s.get("kind") != "items" or s.get("role") != cfg.get("role"):
            raise ModelError(
                f"batch {str(s.get('id'))[:40]!r} in {work.name} is not an item batch of role "
                f"{cfg.get('role')!r}: one folder per role"
            )
        batch_id = _checked_id(s.get("id"), "batch state file")
        status, body = send("GET", _status_url(cfg, batch_id), h, None)
        if status != 200:
            raise ModelError(f"batch status HTTP {status}: {body[:300]!r}")
        b = _json(body, "batch status")
        if not isinstance(b, dict):
            raise ModelError("batch status: the reply is not an object")
        state = _state_of(api, b)
        if state not in _DONE[api]:
            summary["in_progress"] += 1
            continue
        got, how = _gather(api, cfg, s, b, state, send, h)
        rows = []
        for cid, item_ids in s["owners"].items():
            base = {
                "item_id": item_ids[0],
                "role": s.get("role"),
                **({"effort": s["effort"]} if s.get("effort") else {}),
                **s.get("tag", {}),
                "batch": batch_id,
            }
            answered, payload = got.get(cid, (False, f"no reply: batch {state.lower()}"))
            if not answered:
                rows.append({**base, "ok": False, "answered": False, "reason": str(payload)[:200]})
                continue
            try:
                reply = parse_reply(api, payload)
                usable = bool(reply.metered and reply.input_tokens > 0 and reply.output_tokens > 0)
            except (AttributeError, TypeError, ValueError, KeyError, IndexError):
                rows.append(
                    {**base, "ok": False, "answered": True, "reason": "reply could not be read"}
                )
                continue
            row = {
                **base,
                "ok": True,
                "answered": True,
                "text": reply.text,
                "model_version": str(reply.model_version)[:100],
                "input_tokens": reply.input_tokens,
                "output_tokens": reply.output_tokens,
                "stop": str(reply.stop)[:40],
                "metered": usable,
            }
            if reply.cache_write_tokens is not None:
                row["cache_write_tokens"] = reply.cache_write_tokens
            if usable:
                row["cost_usd"] = round(
                    cost_usd(
                        cfg,
                        reply.input_tokens,
                        reply.output_tokens,
                        batch=True,
                        cache_write_tokens=reply.cache_write_tokens,
                    ),
                    6,
                )
            rows.append(row)
        _write(
            results_path(work, batch_id),
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
        )
        s.update({"collected": True, "status": state, "matched_by": how})
        _write(_state_path(work, batch_id), json.dumps(s))
        summary["ended"] += 1
        summary["matched_by_position"] += int(how == "position")
        for r in rows:
            summary["answered" if r["ok"] else "failed"] += 1
            if r["ok"]:
                summary["unmetered"] += int(not r["metered"])
                summary["input_tokens"] += r["input_tokens"]
                summary["output_tokens"] += r["output_tokens"]
                summary["usd"] += r.get("cost_usd", 0.0)
    summary["usd"] = round(summary["usd"], 4)
    return summary


def cancel_items(
    *, cfg: Mapping, work: Path, send: Send = http_bytes, key: str | None = None
) -> list[str]:
    """Ask the API to stop every item batch of the folder that is not collected. Requests
    already answered stay answered, and billed; ``collect_items`` reads them once the batch
    has stopped. Returns the ids asked."""
    _shape(cfg)
    h = auth_headers(cfg, _key(cfg, key))
    asked = []
    for s in states(work):
        if s["collected"] or s.get("kind") != "items" or s.get("role") != cfg.get("role"):
            continue
        batch_id = _checked_id(s.get("id"), "batch state file")
        status, body = send("POST", _cancel_url(cfg, batch_id), h, b"{}")
        if status not in (200, 409):  # 409: it had already finished
            raise ModelError(f"batch cancel HTTP {status}: {body[:300]!r}")
        asked.append(batch_id)
    return asked
