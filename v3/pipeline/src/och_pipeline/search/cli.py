"""``python -m och_pipeline search areas | plan | build | stage | status``."""

from __future__ import annotations

import os
import re
from pathlib import Path

import yaml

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


_POINT = re.compile(r'^staged_through: "([^"\n]*)"[ \t]*$', re.M)


def _write_staged(texts: dict[str, str]) -> None:
    for old in config.STAGED_DIR.glob("*.json"):
        if old.stem not in texts:
            old.unlink()
    for city, text in sorted(texts.items()):
        _write(config.STAGED_DIR / f"{city}.json", text)
    through = B.staged_through()
    upto = f" in the downloads up to {through}" if through else ""
    print(f"{len(texts)} of {len(A.matched())} matched cities have enough pulls{upto}")


def stage() -> str:
    """Move the staging point to the newest download and rebuild ``staged/search/``.

    The raw folder is checked first and the new files are built before anything is written, so
    a fault in a download leaves the point and the staged files as they were. The point never
    moves back: one that is later than every download in the folder is a fault (the line is
    wrong, or staged downloads are missing), and nothing is rebuilt from it. The rewritten
    pulls.yml is read back before it replaces the old one, so the line that moved is the line
    the build reads. Returns the staging point.

    The point is written before the staged files. If a write fails after it, run the step
    again (or ``search build``): both finish the folder from the point as written.
    """
    problems = B.raw_problems()
    if problems:
        shown = "; ".join(problems[:5]) + (
            f"; and {len(problems) - 5} more" if problems[5:] else ""
        )
        raise ValueError(f"the raw folder has {len(problems)} problem(s), nothing staged: {shown}")
    newest = B.newest_download()
    if newest is None:
        raise ValueError("no download in the manifest is marked ok, nothing to stage")
    pulls_file = config.SEARCH_DIR / "pulls.yml"
    text = pulls_file.read_text(encoding="utf-8")
    found = _POINT.findall(text)
    if len(found) != 1:
        raise ValueError(
            f"{pulls_file.name} must hold exactly one staged_through line, in double quotes; "
            f"it holds {len(found)}"
        )
    current = B.staged_through()
    if found[0] != current:
        raise ValueError(
            f"{pulls_file.name}: the staged_through line says {found[0]!r} but the build reads "
            f"{current!r}; keep one staged_through line"
        )
    point = B.moment(max(newest, current), "the staging point")
    new_text = _POINT.sub(f'staged_through: "{point}"', text)
    if yaml.safe_load(new_text).get("staged_through") != point:
        raise ValueError(f"{pulls_file.name}: rewriting the staged_through line would not move it")
    texts = B.build_all(through=point)
    if pulls_file.read_text(encoding="utf-8") != text:
        # another stage finished during the build; writing now could move its point back
        raise ValueError(f"{pulls_file.name} changed while staging, nothing staged: run it again")
    fresh = pulls_file.with_name(f"{pulls_file.name}.{os.getpid()}.part")
    try:
        fresh.write_text(new_text, encoding="utf-8")
        os.replace(fresh, pulls_file)
    finally:
        fresh.unlink(missing_ok=True)
    config.pulls.cache_clear()
    _write_staged(texts)
    return point


def run(action: str) -> int:
    if action == "areas":
        _write(REPORT, A.report_markdown())
    elif action == "plan":
        _write(PLAN, P.plan_text())
        print(f"{len(P.build_plan()['jobs'])} jobs")
    elif action == "build":
        _write_staged(B.build_all())
    elif action == "stage":
        before = B.staged_through()
        point = stage()
        print(f"staged through {point}" + ("" if point != before else " (no newer download)"))
        print("now run `python -m och_pipeline build` to rebuild v3/data")
    else:
        rows = B.status_rows()
        target = config.pulls()["pulls_target"]
        done = sum(r["pulls"] >= target for r in rows)
        print(f"{done} of {len(rows)} jobs have {target} pulls")
        through, newest = B.staged_through(), B.newest_download()
        if through and newest and newest > through:
            later = sum(r["retrieved_utc"] > through for r in B.read_manifest(config.RAW_DIR))
            print(f"{later} downloads are newer than the staging point {through}: not staged")
        for r in rows:
            print(f"{r['pulls']}  {r['job']}  {' '.join(r['cities'])}")
    return 0
