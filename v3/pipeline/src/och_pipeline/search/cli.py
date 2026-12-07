"""``python -m och_pipeline search areas | plan | build | status``."""

from __future__ import annotations

from pathlib import Path

from . import areas as A
from . import build as B
from . import config
from . import plan as P

REPORT = config.PIPELINE_DIR.parent / "docs" / "SEARCH_AREAS.md"
PLAN = config.INPUTS_DIR / "plan.json"


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    print(f"wrote {path}")


def run(action: str) -> int:
    if action == "areas":
        _write(REPORT, A.report_markdown())
    elif action == "plan":
        _write(PLAN, P.plan_text())
        print(f"{len(P.build_plan()['jobs'])} jobs")
    elif action == "build":
        texts = B.build_all()
        for old in config.STAGED_DIR.glob("*.json"):
            if old.stem not in texts:
                old.unlink()
        for city, text in sorted(texts.items()):
            _write(config.STAGED_DIR / f"{city}.json", text)
        print(f"{len(texts)} of {len(A.matched())} matched cities have enough pulls")
    else:
        rows = B.status_rows()
        target = config.pulls()["pulls_target"]
        done = sum(r["pulls"] >= target for r in rows)
        print(f"{done} of {len(rows)} jobs have {target} pulls")
        for r in rows:
            print(f"{r['pulls']}  {r['job']}  {' '.join(r['cities'])}")
    return 0
