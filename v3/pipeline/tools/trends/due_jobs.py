"""Print the ids of jobs due for a pull, oldest need first. Used by run_round.sh.

    python3 due_jobs.py <v3/pipeline> <limit>

Standard library only, so it runs with the Mac's system Python.
"""

import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

root, limit = Path(sys.argv[1]), int(sys.argv[2])
plan = json.loads((root / "inputs/search/plan.json").read_text(encoding="utf-8"))
mf = root / "inputs/search/raw/manifest.csv"
pulls: dict[str, list[datetime]] = {}
if mf.exists():
    with mf.open(encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            if r["status"] == "ok":
                t = datetime.strptime(r["retrieved_utc"], "%Y-%m-%dT%H:%M:%SZ")
                pulls.setdefault(r["job_id"], []).append(t.replace(tzinfo=timezone.utc))  # noqa: UP017 (Mac system Python)
now = datetime.now(timezone.utc)  # noqa: UP017
gap = float(plan["min_hours_between_pulls"])
due = []
for job in plan["jobs"]:
    done = sorted(pulls.get(job["id"], []))
    if len(done) >= plan["pulls_target"]:
        continue
    if done and (now - done[-1]).total_seconds() / 3600 < gap:
        continue
    due.append((len(done), job["id"]))
for _, jid in sorted(due)[: limit or None]:
    print(jid)
