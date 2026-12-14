"""Labeling through a batch API: submit many requests at once, collect the results later.

Cheaper than one request at a time (the price is ``batch_discount`` times the normal price,
set in ``config/models.yml``) and not subject to per-minute limits. Only the ``messages`` API
shape has a batch endpoint configured. As everywhere in this package, the endpoint, model
and key come from config; the code names no provider.

State lives in the work folder: one ``batch_<id>.json`` per submitted batch, holding which
items each request carries, so collecting can be resumed and nothing is labeled twice.

A role's ``effort`` (models.yml), or the one a run passes, goes into every request, as in a
single request (``models.Client``), and is stored with the batch and on every row collected
from it. A redirect is followed only to the same host: following one elsewhere would send the
key in the request's headers to whatever address the reply names.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from .coding import parse_array
from .models import EFFORTS, ModelError, key_from_env, messages_body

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


def http(method: str, url: str, headers: dict, body: dict | None = None) -> tuple[int, bytes]:
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with _OPENER.open(req, timeout=300) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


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
