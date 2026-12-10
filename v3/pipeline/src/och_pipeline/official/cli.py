"""``python -m och_pipeline official probe | fetch | check | coverage | keys``."""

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
    if args.action == "jumps":
        from . import jumps

        return jumps.main()
    if args.action == "stale":
        from . import stale

        return stale.main()
    if args.action == "names":
        from . import names
        from .context import Ctx

        ctx = Ctx.load()
        from .check import DATA

        done = {p.parent.name for p in (DATA / "official").glob("*/*.json")}
        n, missing = names.fetch([c for c in ctx.cities if c.id in done])
        print(f"named {n} cities; no Wikidata match: {missing}")
        return 0
    if args.action == "keys":
        from . import keys

        return keys.main()
    if args.action == "fetch":
        from . import fetch

        return fetch.main(args.adapter)
    from . import check

    return check.main(args.adapter, n=args.n, seed=args.seed)
