"""``python -m och_pipeline search areas | plan | build | stage | status | roll | progress |
compare | study``."""

from __future__ import annotations

import json
import os
import re
from datetime import UTC, date, datetime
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


def _staged_docs(folder: Path | None = None, whole: bool = False) -> dict[str, dict]:
    """city -> its staged file as it reads now (or as it reads in ``folder``). A file that is
    not whole is left out: the rebuild replaces it, and the report then calls the city new.

    With ``whole`` a file that cannot be read stops the reading. That is for a folder handed
    over to compare with (the data branch's copy): a city left out of it would read as a
    city that was never staged, and so as a city that did not lose its search.
    """
    out = {}
    for f in sorted((folder or config.STAGED_DIR).glob("*.json")):
        try:
            doc = json.loads(f.read_text(encoding="utf-8"))
        except (ValueError, OSError, RecursionError) as e:  # not JSON, not UTF-8, not a file
            if whole:
                raise ValueError(f"{f.name} in {f.parent} cannot be read: {e}") from None
            continue
        if isinstance(doc, dict):
            out[f.stem] = doc
        elif whole:
            raise ValueError(f"{f.name} in {f.parent} is not a staged search file")
    return out


def _sets_shown(doc: dict) -> int:
    cats = doc.get("categories")
    if not doc.get("published") or not isinstance(cats, dict):
        return 0
    return sum(1 for c in cats.values() if isinstance(c, dict) and c.get("published"))


def _count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def _loss(city: str, old: dict | None, new: dict | None) -> str | None:
    """The line for a city whose search was shown and is not now, or None for any other."""
    was = _sets_shown(old) if old else 0
    if not was or (new is not None and _sets_shown(new)):
        return None
    sets_before = _count(was, "term set", "term sets")
    if new is None:
        return f"{city}: no longer staged (search was shown, {sets_before})"
    return f"{city}: search is no longer shown ({sets_before} before)"


def lost_search(before: dict[str, dict], after: dict[str, dict]) -> list[str]:
    """The cities whose search was shown before and is not shown now, one line each, in the
    words ``staging_changes`` uses for them. Empty when no city lost its search.

    The Mac job opens an issue from this, so that a city a month's downloads hide is said by
    the repository and not first seen on the site. A city that only lost some of its term
    sets is not in it: its search line is still there.
    """
    lines = (_loss(c, before.get(c), after.get(c)) for c in sorted(set(before) | set(after)))
    return [line for line in lines if line]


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
        if new is None:
            lines.append(_loss(city, old, new) or f"{city}: no longer staged")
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
            lines.append(_loss(city, old, new))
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


# [0-9], not \d: \d also matches the digits of other scripts.
_RANGE = re.compile(
    r'^date_range: "([0-9]{4}-[0-9]{2}-[0-9]{2}) ([0-9]{4}-[0-9]{2}-[0-9]{2})"[ \t]*$', re.M
)
_MONTH = re.compile(r"[0-9]{4}-(0[1-9]|1[0-2])")


def roll(through: str, today: date | None = None) -> str:
    """Move the plan's range to end with the month ``through`` and rewrite plan.json.

    Only a month that has ended can be asked for: Trends shows a month in progress as a part
    month. "Ended" goes by UTC, as every moment in the manifest does, so the answer is the
    same wherever the Mac is. The range never moves back. The downloads of an older range
    stay in the raw folder and are still read; the plan asks only for the newest. Job ids
    hang on the terms alone, so a request keeps its id and its history from month to month.
    Returns the range the plan now asks for.

    The rewritten pulls.yml is read back before it replaces the old one, as ``stage`` does,
    and exactly one ``date_range`` line may be in the file.
    """
    today = today or datetime.now(UTC).date()
    if not isinstance(through, str) or not _MONTH.fullmatch(through):
        raise ValueError(f"--through must be a month, YYYY-MM, not {through!r}")
    if through >= today.strftime("%Y-%m"):
        raise ValueError(f"{through} has not ended yet on {today.isoformat()} (UTC)")
    pulls_file = config.SEARCH_DIR / "pulls.yml"
    text = pulls_file.read_text(encoding="utf-8")
    found = _RANGE.findall(text)
    if len(found) != 1:
        raise ValueError(
            f"{pulls_file.name} must hold exactly one date_range line, in double quotes; "
            f"it holds {len(found)}"
        )
    first, last = found[0]
    if f"{first} {last}" != config.pulls()["date_range"]:
        raise ValueError(
            f"{pulls_file.name}: the date_range line says {first} {last} but the plan reads "
            f"{config.pulls()['date_range']!r}; keep one date_range line"
        )
    if through < last[:7]:
        raise ValueError(f"the range already ends in {last[:7]}; it does not move back")
    new = f"{first} {B.month_end(through)}"
    if new == f"{first} {last}":
        return new
    new_text = _RANGE.sub(f'date_range: "{new}"', text)
    if yaml.safe_load(new_text).get("date_range") != new:
        raise ValueError(f"{pulls_file.name}: rewriting the date_range line would not move it")
    fresh = pulls_file.with_name(f"{pulls_file.name}.{os.getpid()}.part")
    try:
        fresh.write_text(new_text, encoding="utf-8")
        os.replace(fresh, pulls_file)
    finally:
        fresh.unlink(missing_ok=True)
    config.pulls.cache_clear()
    _write(PLAN, P.plan_text())
    return new


def compare(against: str, lost: bool = False) -> list[str]:
    """What the staged files here change against the staged files in another folder (a copy of
    ``staged/search/`` from the branch a pull request goes into), in the words of a stage's
    report. The Mac job puts this in its pull request, so a city that loses search is named
    where the change is merged. With ``lost``, only the cities whose search is no longer
    shown (``lost_search``): the job opens an issue for those."""
    # (Path("") is the folder the command runs in: a folder has to be named.)
    folder = Path(against)
    if not against or not folder.is_dir():
        raise ValueError(f"--against must be a folder of staged search files, not {against!r}")
    if not any(folder.glob("*.json")):
        # An empty folder would read as "every city is staged for the first time", and with
        # --lost as "no city lost its search": no answer, not the answer no.
        raise ValueError(f"--against holds no staged search file: {against!r}")
    # The same goes for a file in it that cannot be read (cut short while it was copied out):
    # its city would read as never staged, and so as not lost. The files here are the job's
    # own to rebuild; one of them that is not whole reads as a city that is no longer staged,
    # which names the city where the other reading would drop it.
    before, after = _staged_docs(folder, whole=True), _staged_docs()
    return lost_search(before, after) if lost else staging_changes(before, after)


def study(kept: bool = False) -> list[str]:
    """Hong Kong and New York, a line each: built from v3's downloads of the study's three
    requests, or keeping the study's table and why. With ``kept``, only a city that keeps the
    study's table, and nothing when neither does: the job opens an issue for those."""
    from ..study import build as study_build  # the study's build imports this package

    return study_build.monthly_report(kept)


def run(
    action: str,
    through: str | None = None,
    against: str | None = None,
    lost: bool = False,
    kept: bool = False,
) -> int:
    if action == "roll":
        print(f"date range {roll(through or '')}")
        return 0
    if action == "study":
        for line in study(kept):
            print(line)
        return 0
    if action == "compare":
        for line in compare(against or "", lost):
            print(line)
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
        asked = [r for r in rows if r["asked"]]
        done = sum(r["pulls"] >= target for r in asked)
        print(
            f"{done} of {len(asked)} jobs asked for have {target} pulls of the range to "
            f"{B.plan_window()}"
        )
        if len(asked) < len(rows):
            print(
                f"{len(rows) - len(asked)} jobs are in the plan and not asked for "
                "(a set's own request that no page reads); marked - below"
            )
        through, newest = B.staged_through(), B.newest_download()
        if through and newest and newest > through:
            later = sum(r["retrieved_utc"] > through for r in B.read_manifest(config.RAW_DIR))
            print(f"{later} downloads are newer than the staging point {through}: not staged")
        for r in rows:
            mark = " " if r["asked"] else "-"
            print(f"{r['pulls']}{mark} {r['job']}  {' '.join(r['cities'])}")
    return 0
