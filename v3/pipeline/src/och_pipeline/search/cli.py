"""``python -m och_pipeline search areas | plan | build | status | roll | progress``."""

from __future__ import annotations

import json
import re
from datetime import date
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


PULLS = config.SEARCH_DIR / "pulls.yml"
_RANGE = re.compile(r'^date_range: "(\d{4}-\d{2}-\d{2}) (\d{4}-\d{2}-\d{2})"$', re.M)


def roll(through: str, today: date | None = None) -> str:
    """Move the plan's range to end with month ``through`` and rewrite plan.json.

    Only a month that has ended can be asked for (Trends shows a month in progress as partial),
    and the range never moves back: pulls of an older window stay in the raw folder and are
    still read, but the plan asks only for the newest. Returns the new range.
    """
    today = today or date.today()
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", through or ""):
        raise ValueError(f"--through must be a month, YYYY-MM, not {through!r}")
    if through >= today.strftime("%Y-%m"):
        raise ValueError(f"{through} has not ended yet on {today.isoformat()}")
    text = PULLS.read_text(encoding="utf-8")
    m = _RANGE.search(text)
    if not m:
        raise ValueError(f"{PULLS.name} has no date_range line to roll")
    start, end = m.group(1), m.group(2)
    if through < end[:7]:
        raise ValueError(f"the range already ends in {end[:7]}; it does not move back")
    new = f"{start} {B._month_end(through)}"
    PULLS.write_text(text[: m.start()] + f'date_range: "{new}"' + text[m.end() :], "utf-8")
    config.pulls.cache_clear()
    _write(PLAN, P.plan_text())
    return new


def run(action: str, through: str | None = None) -> int:
    if action == "roll":
        print(f"date range {roll(through or '')}")
        return 0
    if action == "progress":
        print(json.dumps(B.progress()))
        return 0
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
        print(f"{done} of {len(rows)} jobs have {target} pulls in {B.plan_window()}")
        for r in rows:
            print(f"{r['pulls']}  {r['job']}  {' '.join(r['cities'])}")
    return 0
