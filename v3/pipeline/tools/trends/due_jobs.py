"""Print the ids of jobs due for a pull, most needed first. Used by run_round.sh.

    python3 due_jobs.py <v3/pipeline> <limit>

Only pulls of the plan's window count (the month its date range ends in, read from the last
month row of each download), because the build never averages pulls of different windows.
With OCH_PULLS_MIN_ONLY=1 (the monthly job) a job is done at pulls_min, not pulls_target.

Standard library only, so it runs with the Mac's system Python.
"""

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


def window(rel: str) -> str | None:
    """The last month a download covers, or None if it cannot be read."""
    try:
        text = (raw / rel).read_text(encoding="utf-8")
    except OSError:
        return None
    months = [m.group(1) for line in text.splitlines() if (m := month_row.match(line.strip()))]
    return max(months) if months else None


pulls: dict[str, list[datetime]] = {}
no_data: dict[str, int] = {}  # Trends said "not enough data"; asking a third time won't help
if mf.exists():
    with mf.open(encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            if r["status"] == "no_data":
                no_data[r["job_id"]] = no_data.get(r["job_id"], 0) + 1
            if r["status"] == "ok" and window(r["path"]) == want:
                t = datetime.strptime(r["retrieved_utc"], "%Y-%m-%dT%H:%M:%SZ")
                pulls.setdefault(r["job_id"], []).append(t.replace(tzinfo=timezone.utc))  # noqa: UP017 (Mac system Python)
now = datetime.now(timezone.utc)  # noqa: UP017
gap = float(plan["min_hours_between_pulls"])
target = plan["pulls_min"] if os.environ.get("OCH_PULLS_MIN_ONLY") == "1" else plan["pulls_target"]
due = []
for job in plan["jobs"]:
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
