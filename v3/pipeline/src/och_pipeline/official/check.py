"""``python -m och_pipeline official check``: do the built files hold what the sources say?

For each adapter, draw ``n`` values at random from what it wrote to ``v3/data/`` and ask the
source for each one again, by a narrower request than the bulk download where the source allows
it (one series and one year, or one country and one year). A value matches when the source gives
the same number. The draw, every request, and the answers go to
``runs/official/checks/{adapter}.json`` so the result can be read and repeated.

A request the source does not answer says nothing about the value, so it is recorded under
``unreachable`` and the next value in the draw takes its place. That is a network error, a 429
or 5xx after retries, a request refused with 401 or 403 (a key missing or lapsed), an empty
200, and an answer that is not in the source's format: an error page where a table should be,
a table without its columns, the BLS saying its daily limit is reached. A source that answers
too few requests to reach ``n`` is marked ``unreachable`` and fails nothing: the fetch step
reports a source that is down, and the refresh names every source the check could not read.

A mismatch is only a value the source answered differently, or a value the source answered
without: an answer in the source's own format whose cell for the value is blank, a dash or a
null, or which has no row for it, and a 204, 400 or 404 (no content, no such variable, no such
file).

One kind of difference is set aside and fails nothing: a value read from a stored download
that the last fetch asked for again and could not get (its entry in ``SNAPSHOTS.json`` carries
a ``last_failure``), where the adapter names the download a value is read from (the US
adapter does for the FBI, the Census and the EPA). The copy is last month's or older, the
publisher has revised the figure since, and the fetch step has already reported the failed
download. Publishing waits for a person when a new file may be wrong, and this file is the
one already published. Such values are recorded under ``behind`` with both numbers, and the
next value in the draw takes their place. A value that differs on a download made in this run
is a mismatch as before.

What is written down about an unanswered request is short: for an answer that could not be
read, the kind of error and a few words of this pipeline's own, and nothing of the answer's
body; for a request that failed on the way, the HTTP library's error, cut at 200 characters.
A key that was sent is taken out of any error text first. The record is committed to a public
repository.
"""

from __future__ import annotations

import csv
import datetime as dt
import json
import os
import random
import urllib.parse
import zipfile
import zlib
from pathlib import Path

from .. import config
from ..jsonio import resolve
from . import http, snapshot
from .adapters import ORDER, NotTheFormat, load

PIPELINE = Path(__file__).resolve().parents[3]
DATA = PIPELINE.parent / "data"
OUT = PIPELINE / "runs" / "official" / "checks"


def _docs() -> dict[str, dict]:
    out = {}
    for p in sorted((DATA / "official").rglob("*.json")):
        doc = json.loads(p.read_text(encoding="utf-8"))
        if doc["provenance"]["basis"] == "pipeline":
            out[p.relative_to(DATA).as_posix()] = doc
    return out


def targets_for(name: str) -> list[dict]:
    mod = load(name)
    if name == "worldbank":
        path = DATA / "baseline.json"
        if not path.exists():
            return []
        return mod.check_targets(json.loads(path.read_text(encoding="utf-8")))
    return mod.check_targets(_docs())


def same(a: float | None, b: float | None) -> bool:
    if a is None or b is None:
        return False
    return abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))


def run_one(name: str, n: int, seed: int) -> dict:
    mod = load(name)
    pool = targets_for(name)
    rng = random.Random(seed)
    # An adapter that reads several sources (the US one reads BLS, EPA, Census and the FBI)
    # draws n values from each, so a large source cannot crowd the others out of the check.
    families: dict[str, list[dict]] = {}
    for t in pool:
        families.setdefault(t.get("family", name), []).append(t)
    # Each family's draw is a shuffled order; the first n values the source answers are checked.
    # Values after a failed request are drawn the same way, so the run stays repeatable.
    order = {fam: rng.sample(families[fam], len(families[fam])) for fam in sorted(families)}
    rows = []
    skipped = []
    behind = []
    cache: dict[tuple, bytes | None] = {}
    down: dict[tuple, str] = {}
    stored_as = snapshot.index(getattr(mod, "ID", name))
    for fam in sorted(order):
        got = 0
        for t in order[fam][: n * UNREACHABLE_FACTOR]:
            if got >= n:
                break
            row = _check_one(name, mod, t, cache, down)
            if row is None:
                skipped.append({"label": t["label"], "family": fam, "error": down[_key(t)]})
                continue
            late = None if row["matches"] else _not_replaced(t, stored_as)
            if late:
                behind.append({**row, **late})
                continue
            rows.append(row)
            got += 1
    unreachable = {
        fam
        for fam in families
        if sum(1 for r in rows if r["family"] == fam) < min(n, len(families[fam]))
    }
    return {
        "adapter": name,
        "run_utc": dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seed": seed,
        "pool": len(pool),
        "drawn": len(rows),
        "matched": sum(r["matches"] for r in rows),
        "by_source": {
            fam: {
                "pool": len(families[fam]),
                "drawn": sum(1 for r in rows if r["family"] == fam),
                "matched": sum(1 for r in rows if r["family"] == fam and r["matches"]),
                "unreachable": fam in unreachable,
                "behind": sum(1 for r in behind if r["family"] == fam),
            }
            for fam in sorted(families)
        },
        "values": rows,
        "unreachable": skipped,
        "behind": behind,
    }


def _not_replaced(t: dict, stored_as: dict[str, dict]) -> dict | None:
    """For a value that differs from the source: the stored download it was read from, if the
    last fetch asked for that download again and could not get it. None where every download
    behind the value was replaced, or the adapter does not name them."""
    for key in t.get("snapshots") or ():
        entry = stored_as.get(key) or {}
        failed = entry.get("last_failure")
        if failed:
            return {
                "download": key,
                "copy_from": str(entry.get("retrieved_utc") or "")[:10] or None,
                "failed": str(failed.get("retrieved_utc") or "")[:10] or None,
            }
    return None


UNREACHABLE_FACTOR = 3  # try at most 3n values per source before calling it down

# What a reader raises on bytes that are not its source's format. The readers go straight to
# the cells they need, so a page where a table should be, an object of another shape or an
# archive cut short surfaces as any of these. All of them mean the same thing here: the source
# did not answer this request.
NOT_AN_ANSWER = (
    ValueError,  # bad JSON, bad text encoding, a Census row longer than its heading
    LookupError,  # a missing key or position
    TypeError,
    AttributeError,
    ArithmeticError,
    RuntimeError,  # JSON nested too deep, an archive that needs a password
    EOFError,
    csv.Error,
    zipfile.BadZipFile,
    zlib.error,
    NotImplementedError,  # an archive packed in a way this Python cannot read
)
REFUSED = (401, 403)  # a key missing or lapsed, or a wall in front of the source


def _key(t: dict) -> tuple:
    return (t["url"], t.get("post"))


def _check_one(name, mod, t, cache, down) -> dict | None:
    """Check one value. None when the source did not answer the request."""
    stored = resolve(json.loads((DATA / t["file"]).read_text()), t["pointer"])
    key = _key(t)
    if key not in cache:
        post = t.get("post")
        # Sent without the white space a key may have been stored with, and never logged.
        body_key = os.environ.get(t.get("json_key_env") or "", "").strip()
        url_key = os.environ.get(t.get("key_env") or "", "").strip()
        if post and body_key:
            post = json.dumps(json.loads(post) | {"registrationkey": body_key})
        data = post.encode() if post else None
        hdrs = {"Content-Type": "application/json"} if data else None
        url = t["url"]
        if url_key:
            param = t.get("key_param", "key")
            url += ("&" if "?" in url else "?") + f"{param}=" + urllib.parse.quote(url_key, safe="")
        r = http.get(url, data=data, headers=hdrs)
        cache[key] = r.body if r.status == 200 else None
        if r.status == 0 or r.status == 429 or r.status >= 500 or r.status in REFUSED:
            # The library's error can quote the address it was given, key and all.
            sent = [k for k in (body_key, url_key) if k]
            down[key] = http.without_keys(r.error or f"HTTP {r.status}", sent)[:200]
        elif r.status == 200 and not r.body:
            down[key] = "unreadable answer: empty"
    if key in down:
        return None
    body = cache[key]
    try:
        if name == "worldbank":
            source = mod.extract_single(body) if body else None
        else:
            source = mod.extract(t["extract"], body, t) if body else None
    except NOT_AN_ANSWER as e:
        # The kind of error, and its words only where they are this pipeline's own or a
        # position in the text. Other errors can quote the answer.
        own = isinstance(e, NotTheFormat | json.JSONDecodeError)
        down[key] = f"unreadable answer: {type(e).__name__}" + (f": {str(e)[:120]}" if own else "")
        return None
    return {
        "label": t["label"],
        "family": t.get("family", name),
        "file": t["file"],
        "pointer": t["pointer"],
        "stored": stored,
        "source": source,
        "matches": same(stored, source),
        "request": t["url"] + (f" POST {t['post']}" if t.get("post") else ""),
    }


def main(only: list[str] | None, n: int = 10, seed: int | None = None) -> int:
    as_of = str(config.load("release")["as_of"])
    seed = int(as_of.replace("-", "")) if seed is None else seed
    OUT.mkdir(parents=True, exist_ok=True)
    bad = 0
    for name in ORDER:
        if only and name not in only:
            continue
        res = run_one(name, n, seed)
        (OUT / f"{name}.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
        print(f"{name}: {res['matched']} of {res['drawn']} match (pool {res['pool']}, seed {seed})")
        if len(res["by_source"]) > 1:
            for fam, b in res["by_source"].items():
                print(f"  {fam}: {b['matched']} of {b['drawn']} (pool {b['pool']})")
        for fam, b in res["by_source"].items():
            if b["unreachable"]:
                print(f"  {fam}: source did not answer; checked {b['drawn']} values, not failed")
        if res["unreachable"]:
            print(f"  {len(res['unreachable'])} request(s) unanswered, replaced by the next draw")
        for fam, b in res["by_source"].items():
            if b.get("behind"):
                print(
                    f"  {fam}: {b['behind']} value(s) changed at the source on a download the "
                    "last fetch could not get again; set aside, not failed"
                )
        bad += res["drawn"] - res["matched"]
    return 1 if bad else 0
