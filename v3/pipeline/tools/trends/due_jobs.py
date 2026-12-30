"""Print the ids of jobs due for a pull, most needed first. Used by run_round.sh.

    python3 due_jobs.py <v3/pipeline> <limit>

Only pulls of the plan's range count: the downloads whose last month is the month the plan's
date range ends in. The build never averages pulls of different ranges, so last month's pulls
do not make this month's request done. A range is asked for only once its last month is over,
so a download made in or before that month is of an older range and its file is not opened.
A "not enough data" answer has no file; it counts for the plan's range when it came after the
range's last month. Two of them and the request is not asked again until the plan moves on.

With OCH_PULLS_MIN_ONLY=1 (the monthly job) a job is done at pulls_min, not pulls_target.

A job the plan marks `asked: false` is never due (plan.py: a set's own request that no page
reads). A plan written before that mark existed asks for every job. The pipeline writes the
mark as true or false and nothing else; the plan file is data, and one that holds any other
mark (the word "false" in quotes, a 0, an empty value) is not a plan the pipeline wrote. No
request of such a plan is listed: this stops with an error, and the monthly job says so in an
issue. Read as "asked for", a slip there would be hundreds of requests nobody asked for.

Standard library only, and nothing newer than Python 3.9 (macOS's own python3), so it runs
with whatever python3 the Mac has.
"""

from __future__ import annotations  # `str | None` below is not evaluated: 3.9 cannot

import csv
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

root, limit = Path(sys.argv[1]), int(sys.argv[2])
plan = json.loads((root / "inputs/search/plan.json").read_text(encoding="utf-8"))
raw = root / "inputs/search/raw"
mf = raw / "manifest.csv"
want = plan["date_range"].split()[1][:7]
month_row = re.compile(r"^(\d{4}-\d{2}),")
for job in plan["jobs"]:
    mark = job.get("asked", True)
    if mark is not True and mark is not False:
        sys.exit(
            f"plan.json: the `asked` mark of {job.get('id')!r} is {mark!r}, which is neither "
            "true nor false. This is not a plan the pipeline wrote; no request is listed."
        )


def last_month(rel: str) -> str | None:
    """The last month a download covers, or None if it cannot be read.

    Only a plain file inside the raw folder is opened. The manifest is data, and a row could
    name a pipe or a device (the job would wait on it for ever) or a file elsewhere on the
    Mac. A download is a few kilobytes; nothing a thousand times that is read.
    """
    try:
        root = raw.resolve()
        target = (raw / rel).resolve()
        if root not in target.parents or (raw / rel).is_symlink() or not target.is_file():
            return None
        if target.stat().st_size > 10_000_000:
            return None
        text = target.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError, ValueError):
        return None
    months = [m.group(1) for line in text.splitlines() if (m := month_row.match(line.strip()))]
    return max(months) if months else None


pulls: dict[str, list[datetime]] = {}
no_data: dict[str, int] = {}  # Trends said "not enough data"; asking a third time won't help
if mf.exists():
    with mf.open(encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            when = r.get("retrieved_utc") or ""
            if when[:7] <= want:
                continue  # made before the plan's range could be asked for
            if r.get("status") == "no_data":
                no_data[r["job_id"]] = no_data.get(r["job_id"], 0) + 1
            if r.get("status") == "ok" and last_month(r.get("path") or "") == want:
                t = datetime.strptime(when, "%Y-%m-%dT%H:%M:%SZ")
                pulls.setdefault(r["job_id"], []).append(t.replace(tzinfo=timezone.utc))  # noqa: UP017 (Mac system Python)
now = datetime.now(timezone.utc)  # noqa: UP017
gap = float(plan["min_hours_between_pulls"])
target = plan["pulls_min"] if os.environ.get("OCH_PULLS_MIN_ONLY") == "1" else plan["pulls_target"]
due = []
for job in plan["jobs"]:
    if job.get("asked") is False:
        continue
    done = sorted(pulls.get(job["id"], []))
    if no_data.get(job["id"], 0) >= 2:
        continue
    if len(done) >= target:
        continue
    if done and (now - done[-1]).total_seconds() / 3600 < gap:
        continue
    # Shared requests first until each has pulls_min pulls, then the one-set index requests to
    # pulls_min, then extra pulls toward pulls_target. Inside each: fewest pulls, then priority.
    short = len(done) < plan["pulls_min"]
    stage = (0 if job.get("phase", "share") == "share" else 1) if short else 2
    due.append((stage, len(done), job.get("priority", 0), job["id"]))
for *_, jid in sorted(due)[: limit or None]:
    print(jid)
