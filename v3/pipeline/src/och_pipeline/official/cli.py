"""``python -m och_pipeline official probe | fetch | check | coverage``."""

from __future__ import annotations


def run(args) -> int:
    if args.action == "probe":
        from . import probe

        print(f"wrote {probe.run(args.name)}")
        return 0
    if args.action == "coverage":
        from . import coverage

        print(f"wrote {coverage.write()}")
        return 0
    if args.action == "fetch":
        from . import fetch

        return fetch.main(args.adapter)
    from . import check

    return check.main(args.adapter, n=args.n, seed=args.seed)
