"""Command line: ``python -m och_pipeline build | validate | trace | official | alignment``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[3] / "data"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="och_pipeline", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="write v3/data/ from the study's published data")
    b.add_argument("--out", type=Path, default=DATA_DIR)
    v = sub.add_parser("validate", help="check v3/data/ against the data contract")
    v.add_argument("--data", type=Path, default=DATA_DIR)
    t = sub.add_parser("trace", help="check that every number in the built site traces to data")
    t.add_argument("--site", type=Path, required=True, help="the built site, e.g. v3/site/dist")
    t.add_argument("--data", type=Path, default=DATA_DIR)
    t.add_argument("--report", type=Path, help="write the full report as JSON")
    s = sub.add_parser("search", help="search areas, pull plan and search files (Thread 6)")
    s.add_argument(
        "action",
        choices=[
            "areas",
            "plan",
            "build",
            "stage",
            "status",
            "roll",
            "progress",
            "compare",
            "study",
        ],
    )
    s.add_argument("--through", help="roll: the last month the new range covers, YYYY-MM")
    s.add_argument("--against", help="compare: a folder holding another staged/search/")
    s.add_argument(
        "--lost",
        action="store_true",
        help="compare: print only the cities whose search is no longer shown, and nothing "
        "when there is none",
    )
    s.add_argument(
        "--kept",
        action="store_true",
        help="study: print only the study cities pulled monthly that keep the study's table, "
        "and nothing when none does",
    )
    o = sub.add_parser(
        "official",
        help="official statistics: probe, fetch, check, coverage, keys, names, stale, jumps",
    )
    o.add_argument(
        "action", choices=["probe", "fetch", "check", "coverage", "keys", "names", "stale", "jumps"]
    )
    o.add_argument("--adapter", action="append", help="limit to these adapters")
    o.add_argument("--n", type=int, default=10, help="values to check per adapter")
    o.add_argument("--seed", type=int, help="random seed for check (default: from the date)")
    o.add_argument("--name", default="probe", help="probe list in config/official/ (probe only)")
    al = sub.add_parser("alignment", help="score alignment and gaps on made-up series (Thread 7)")
    al.add_argument("action", choices=["calibrate", "detect"])
    al.add_argument("--trials", type=int, default=400, help="made-up pairs per row")
    from .news import run as news_run

    news_run.add_parser(sub)
    from .refresh import cli as refresh_cli

    refresh_cli.add_parser(sub)
    args = ap.parse_args(argv)

    if args.cmd == "refresh":
        return refresh_cli.main(args)

    if args.cmd == "search":
        from .search import cli

        return cli.run(
            args.action,
            through=args.through,
            against=args.against,
            lost=args.lost,
            kept=args.kept,
        )

    if args.cmd == "official":
        from .official import cli

        return cli.run(args)

    if args.cmd == "alignment":
        from .alignment import calibrate, detect

        if args.action == "detect":
            return detect.main(trials=args.trials)
        return calibrate.main(trials=args.trials)

    if args.cmd == "build":
        from .study import build

        before = build.written_before(args.out)
        written = build.write_all(args.out)
        print(f"wrote {len(written)} files to {args.out}")
        # Named in the log, so a refresh says what a build took away.
        gone = sorted(set(before) - set(written))
        if gone:
            print(f"removed {len(gone)} file(s) this build no longer makes: {', '.join(gone)}")
        return 0
    if args.cmd == "news":
        return news_run.main(args)
    if args.cmd == "validate":
        from . import contract

        problems = contract.validate_dir(args.data)
        for p in problems:
            print(p)
        print(f"{len(problems)} problem(s)" if problems else "data matches the contract")
        return 1 if problems else 0
    from . import trace

    return trace.main_cli(args.site, args.data, args.report)


if __name__ == "__main__":
    sys.exit(main())
