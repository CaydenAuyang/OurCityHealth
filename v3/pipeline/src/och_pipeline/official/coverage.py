"""The coverage table: for every city, which issues have an official series and whether it is
shown. Written from ``v3/data/`` to ``v3/docs/feasibility/coverage.md``; a test checks that the
committed table matches the data.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from .. import config, gazetteer

V3 = Path(__file__).resolve().parents[4]
DATA = V3 / "data"
OUT = V3 / "docs" / "feasibility" / "coverage.md"

SOURCE = {
    "us": "BLS/EPA/Census",
    "uk": "ONS/OHID",
    "eu": "Eurostat",
}
SHORT = {"fresh": "stale", "history": "short", "license": "license", "has_values": "empty"}


def _cell(doc: dict) -> str:
    iid = doc["indicator"]["id"]
    src = "study" if doc["provenance"]["basis"] == "study" else SOURCE[iid.split("_")[0]]
    if doc["published"]:
        return f"shown ({src})"
    failed = [SHORT.get(c["id"], c["id"]) for c in doc["gate"]["checks"] if not c["passes"]]
    return f"hidden: {', '.join(failed)} ({src})"


def render() -> str:
    issues = [i for i in config.issues() if "official" in i["voices"]]
    cities = json.loads((DATA / "cities.json").read_text(encoding="utf-8"))["cities"]
    baseline = json.loads((DATA / "baseline.json").read_text(encoding="utf-8"))
    as_of = json.loads((DATA / "status.json").read_text(encoding="utf-8"))["as_of"]
    lines = [
        "# Official data coverage by city",
        "",
        f"Written by `python -m och_pipeline official coverage` from `v3/data/` (as of {as_of}). "
        "Do not edit by hand.",
        "",
        "Each cell is one issue's official series for the city. **shown** means it passes the "
        "official gate. **hidden** names the checks it fails: *stale* (past its expected update), "
        "*short* (under five years of history), *license* (the publisher's terms do not let us "
        "show it). The source is in brackets. An empty cell means no city-level series yet.",
        "",
    ]
    # A city that has a page for its news alone has no official file and takes no row here.
    cities = [c for c in cities if (DATA / "official" / c["id"]).is_dir()]
    rows = sorted(cities, key=lambda c: (c["basis"] != "study", c["country"]["code"], c["id"]))
    head = "| City | Country | " + " | ".join(i["name"] for i in issues) + " |"
    lines += [head, "| :-- | :-- | " + " | ".join(":--" for _ in issues) + " |"]
    shown = Counter()
    with_data = Counter()
    for c in rows:
        cells = []
        for i in issues:
            path = DATA / "official" / c["id"] / f"{i['id']}.json"
            if not path.exists():
                cells.append("")
                continue
            doc = json.loads(path.read_text(encoding="utf-8"))
            if not doc["components"]:
                cells.append("not built (study)")
                continue
            cells.append(_cell(doc))
            with_data[i["id"]] += 1
            shown[i["id"]] += doc["published"]
        lines.append(f"| {c['name']} | {c['country']['code']} | " + " | ".join(cells) + " |")
    lines += [
        "",
        "## Totals",
        "",
        "| Issue | Cities with a series | Shown |",
        "| :-- | --: | --: |",
    ]
    for i in issues:
        lines.append(f"| {i['name']} | {with_data[i['id']]} | {shown[i['id']]} |")
    listed = {c["id"] for c in cities}
    from .context import city_parts

    candidates = [c for c in gazetteer.load() if c.id not in city_parts()]
    rest = [c for c in candidates if c.id not in listed]
    by_cc = Counter(c.country_code for c in rest)
    lines += [
        "",
        "## Cities with no city-level series yet",
        "",
        f"{len(rest)} of the {len(candidates)} candidate cities have no city-level "
        "official series from any adapter. Each still holds country-level values in "
        "`baseline.json`. By country:",
        "",
        ", ".join(f"{cc} {n}" for cc, n in sorted(by_cc.items(), key=lambda x: (-x[1], x[0]))),
        "",
        "## Baseline (country level)",
        "",
        "| Indicator | Issue | Countries with values | Shown |",
        "| :-- | :-- | --: | --: |",
    ]
    for ind in baseline["indicators"]:
        n = len(ind["countries"])
        s = sum(c["published"] for c in ind["countries"].values())
        lines.append(f"| {ind['short_title']} ({ind['id']}) | {ind['issue']} | {n} | {s} |")
    return "\n".join(lines) + "\n"


def write() -> Path:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(render(), encoding="utf-8")
    return OUT
