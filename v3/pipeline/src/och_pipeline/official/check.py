"""``python -m och_pipeline official check``: do the built files hold what the sources say?

For each adapter, draw ``n`` values at random from what it wrote to ``v3/data/`` and ask the
source for each one again, by a narrower request than the bulk download where the source allows
it (one series and one year, or one country and one year). A value matches when the source gives
the same number. The draw, every request, and the answers go to
``runs/official/checks/{adapter}.json`` so the result can be read and repeated.
"""

from __future__ import annotations

import datetime as dt
import json
import random
from pathlib import Path

from .. import config
from ..jsonio import resolve
from . import http
from .adapters import ORDER, load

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
    picked = rng.sample(pool, min(n, len(pool)))
    rows = []
    cache: dict[tuple, bytes | None] = {}
    for t in picked:
        stored = resolve(json.loads((DATA / t["file"]).read_text()), t["pointer"])
        key = (t["url"], t.get("post"))
        if key not in cache:
            data = t["post"].encode() if t.get("post") else None
            hdrs = {"Content-Type": "application/json"} if data else None
            r = http.get(t["url"], data=data, headers=hdrs)
            cache[key] = r.body if r.status == 200 else None
        body = cache[key]
        if name == "worldbank":
            source = mod.extract_single(body) if body else None
        else:
            source = mod.extract(t["extract"], body, t) if body else None
        rows.append(
            {
                "label": t["label"],
                "file": t["file"],
                "pointer": t["pointer"],
                "stored": stored,
                "source": source,
                "matches": same(stored, source),
                "request": t["url"] + (f" POST {t['post']}" if t.get("post") else ""),
            }
        )
    return {
        "adapter": name,
        "run_utc": dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seed": seed,
        "pool": len(pool),
        "drawn": len(rows),
        "matched": sum(r["matches"] for r in rows),
        "values": rows,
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
        bad += res["drawn"] - res["matched"]
    return 1 if bad else 0
