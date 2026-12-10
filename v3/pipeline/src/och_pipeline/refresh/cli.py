"""``python -m och_pipeline refresh run | check | publish``."""

from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path

from . import runner as RN


def add_parser(sub) -> None:
    p = sub.add_parser("refresh", help="the monthly refresh (Thread 9)")
    p.add_argument("action", choices=["run", "check", "publish"])
    p.add_argument("--today", help="run date, YYYY-MM-DD (default: today, UTC)")
    p.add_argument("--name", help="check: the check's name (tests, site)")
    p.add_argument("--outcome", help="check: the GitHub step outcome (success, failure, ...)")
    p.add_argument("--log", type=Path, help="check: the check's log file")
    p.add_argument("--repo", help="publish: owner/name")
    p.add_argument("--head", help="publish: the branch with the refreshed data")
    p.add_argument("--base", help="publish: the branch the run started from")
    p.add_argument("--run-url", default="", help="publish: link to the workflow run")


def main(args) -> int:
    if args.action == "run":
        today = dt.date.fromisoformat(args.today) if args.today else dt.datetime.now(dt.UTC).date()
        rec = RN.run(today)
        for s in rec["steps"]:
            print(f"{s['step']:>15}  {s['outcome']:<9}  {s['summary']}")
        return 0  # failures are in the record; the workflow turns them into issues
    rec = RN.latest_record()
    if args.action == "check":
        ok = args.outcome == "success"
        log = (
            args.log.read_text(encoding="utf-8", errors="replace")
            if args.log and args.log.exists()
            else ""
        )
        rec["checks"][args.name] = {
            "outcome": "passed" if ok else "failed",
            "summary": "passed" if ok else f"failed ({args.outcome})",
            "log": "" if ok else RN.tail(log),
        }
        RN.write_record(rec)
        return 0
    from . import github  # noqa: PLC0415

    out = github.publish(args.repo, args.head, args.base, rec, args.run_url)
    print(json.dumps(out, indent=1))
    # Tells the workflow whether to deploy: a merge made with GITHUB_TOKEN starts no push run.
    gh_out = os.environ.get("GITHUB_OUTPUT")
    if gh_out:
        with open(gh_out, "a", encoding="utf-8") as fh:
            fh.write(f"merged={'true' if out.get('merged') else 'false'}\n")
    return 0
