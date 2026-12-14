"""``python -m och_pipeline search areas | plan | build | stage | status``."""

from __future__ import annotations

import json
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


def _staged_docs() -> dict[str, dict]:
    """city -> its staged file as it reads now. A file that is not whole is left out: the
    rebuild replaces it, and the report then calls the city new."""
    out = {}
    for f in sorted(config.STAGED_DIR.glob("*.json")):
        try:
            doc = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:  # not JSON, or not UTF-8
            continue
        if isinstance(doc, dict):
            out[f.stem] = doc
    return out


def _sets_shown(doc: dict) -> int:
    cats = doc.get("categories")
    if not doc.get("published") or not isinstance(cats, dict):
        return 0
    return sum(1 for c in cats.values() if isinstance(c, dict) and c.get("published"))


def _count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def staging_changes(before: dict[str, dict], after: dict[str, dict]) -> list[str]:
    """What a stage changed that a reader of the site would see, one line per city, then the
    count of cities whose search passes its checks.

    Downloads are samples, and the start month is the first month with a reading in any of
    them. A new download can therefore move a start month earlier (never later); the months
    between then count as zeros, and a city that was shown can be hidden. That is the rule,
    and it must not happen without a word: every moved start month and every city that gains
    or loses search, or term sets, is named here. "Shown" is what the staged file says; the
    main build can still hide a city whose search is stale.
    """
    lines = []
    for city in sorted(set(before) | set(after)):
        old, new = before.get(city), after.get(city)
        was = _sets_shown(old) if old else 0
        now = _sets_shown(new) if new else 0
        sets_now = _count(now, "term set", "term sets")
        sets_before = _count(was, "term set", "term sets")
        if new is None:
            end = f" (search was shown, {sets_before})" if was else ""
            lines.append(f"{city}: no longer staged{end}")
            continue
        if old is None:
            end = f"shown ({sets_now})" if now else "not shown"
            lines.append(f"{city}: staged for the first time, search {end}")
            continue
        old_start = (old.get("method") or {}).get("start")
        first = new["method"]["start"]["month"]
        # A file from before the rule has no start block: nothing to compare with.
        if isinstance(old_start, dict) and old_start.get("month") != first:
            lines.append(
                f"{city}: start month moved from {old_start.get('month') or 'none'} "
                f"to {first or 'none'}"
            )
        if was and not now:
            lines.append(f"{city}: search is no longer shown ({sets_before} before)")
        elif now and not was:
            lines.append(f"{city}: search is now shown ({sets_now})")
        elif now != was:
            lines.append(f"{city}: {sets_now} shown, {was} before")
    if not lines:
        lines.append("no start month moved and no city gained or lost search")
    cities_now = sum(1 for d in after.values() if _sets_shown(d))
    cities_before = sum(1 for d in before.values() if _sets_shown(d))
    lines.append(f"search shown for {_count(cities_now, 'city', 'cities')}, {cities_before} before")
    return lines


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
        was = _staged_docs()
        point = stage()
        print(f"staged through {point}" + ("" if point != before else " (no newer download)"))
        for line in staging_changes(was, _staged_docs()):
            print(line)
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
