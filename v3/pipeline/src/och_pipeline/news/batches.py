"""Labeling through a batch API: submit many requests at once, collect the results later.

Cheaper than one request at a time (the price is ``batch_discount`` times the normal price,
set in ``config/models.yml``) and not subject to per-minute limits. Only the ``messages`` API
shape has a batch endpoint configured. As everywhere in this package, the endpoint, model
and key come from config; the code names no provider.

State lives in the work folder: one ``batch_<id>.json`` per submitted batch, holding which
items each request carries, so collecting can be resumed and nothing is labeled twice.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from .coding import parse_array
from .models import ModelError, key_from_env, messages_body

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


def http(method: str, url: str, headers: dict, body: dict | None = None) -> tuple[int, bytes]:
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


Http = Callable[[str, str, dict, dict | None], tuple[int, bytes]]


def requests_for(
    items: Sequence[Mapping],
    *,
    cfg: Mapping,
    system: str,
    fmt: Callable[[int, Mapping], str],
    per_request: int,
) -> tuple[list[dict], dict[str, list[str]]]:
    """Batch requests of ``per_request`` items each, and custom_id -> item ids."""
    reqs, owners = [], {}
    for start in range(0, len(items), per_request):
        chunk = items[start : start + per_request]
        cid = f"r{start:08d}-{chunk[0]['item_id']}"
        owners[cid] = [it["item_id"] for it in chunk]
        reqs.append(
            {
                "custom_id": cid,
                "params": messages_body(
                    cfg,
                    system,
                    "ITEMS\n" + "\n".join(fmt(i + 1, r) for i, r in enumerate(chunk)),
                ),
            }
        )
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
) -> list[str]:
    """Submit the items. Returns the batch ids. Items already in a pending or collected
    batch must be left out by the caller (``pending_item_ids``)."""
    if not cfg.get("batch_endpoint"):
        raise ModelError(f"role {cfg.get('role')!r} has no batch_endpoint in models.yml")
    # ``key_env`` can name several variables (models.yml ref_a); the first one set is used.
    key = key if key is not None else key_from_env(cfg.get("key_env"))
    if not key:
        raise ModelError(f"no key: set {cfg.get('key_env')} in the environment")
    reqs, owners = requests_for(items, cfg=cfg, system=system, fmt=fmt, per_request=per_request)
    ids = []
    for part in split(reqs, max_requests=MAX_REQUESTS_PER_BATCH, max_bytes=MAX_BATCH_BYTES):
        # Each accepted batch is saved before the next is sent, so a failure partway keeps
        # the earlier ones and a rerun leaves their items out.
        for attempt in range(3):
            try:
                status, body = http_fn(
                    "POST", cfg["batch_endpoint"], _headers(cfg, key), {"requests": part}
                )
                break
            except (urllib.error.URLError, OSError) as e:
                if attempt == 2:
                    raise ModelError(f"batch submit failed after {len(ids)} batches: {e}") from e
        if status != 200:
            raise ModelError(f"batch submit HTTP {status}: {body[:300]!r}")
        b = json.loads(body)
        state = {
            "id": b["id"],
            "status": b.get("processing_status"),
            "owners": {r["custom_id"]: owners[r["custom_id"]] for r in part},
            "tag": dict(tag),
            "collected": False,
        }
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
        status, body = http_fn("GET", f"{cfg['batch_endpoint']}/{s['id']}", h, None)
        if status != 200:
            raise ModelError(f"batch status HTTP {status}: {body[:300]!r}")
        b = json.loads(body)
        if b.get("processing_status") != "ended":
            summary["in_progress"] += 1
            continue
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
