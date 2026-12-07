"""Ask each candidate source one question and record how it answered.

Run from GitHub Actions (``python -m och_pipeline official probe``). Writes
``runs/official/probe.json``: status, content type, size, time and the first characters of each
answer. The feasibility reports quote it.
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import yaml

from . import http

PIPELINE = Path(__file__).resolve().parents[3]


def run(name: str = "probe", out: Path | None = None) -> Path:
    """Run the probes in ``config/official/{name}.yml``; write ``runs/official/{name}.json``.

    A probe may set ``keep`` (characters of the answer to store; default 2500), for searches whose
    whole answer is the evidence.
    """
    cfg = yaml.safe_load((PIPELINE / "config" / "official" / f"{name}.yml").read_text())
    rows = []
    for p in cfg["probes"]:
        r = http.get(p["url"], tries=2, timeout=45)
        head = r.body[: int(p.get("keep", 2500))]
        try:
            text = head.decode("utf-8")
        except UnicodeDecodeError:
            text = f"<binary, starts {head[:8].hex()}>"
        rows.append(
            {
                "family": p["family"],
                "id": p["id"],
                "url": p["url"],
                "status": r.status,
                "error": r.error,
                "content_type": r.content_type,
                "bytes": len(r.body),
                "seconds": round(r.elapsed_s, 2),
                "head": text,
            }
        )
        print(f"{r.status:>3} {len(r.body):>10} {p['family']:>6} {p['id']}")
    out = out or PIPELINE / "runs" / "official" / f"{name}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    doc = {
        "run_utc": dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "runner": "GitHub Actions" if _in_actions() else "local",
        "probes": rows,
    }
    out.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return out


def _in_actions() -> bool:
    import os

    return os.environ.get("GITHUB_ACTIONS") == "true"
