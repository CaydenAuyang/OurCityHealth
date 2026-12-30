"""American Community Survey series for US cities (part of the United States adapter).

Three series, one value a year for the city itself (Census place, or county for a New York
borough): median gross rent (housing), the share of people without health insurance (health) and
the mean travel time to work (transport). Requests carry ``CENSUS_API_KEY``, which is sent but
never stored in the snapshots.
"""

from __future__ import annotations

import json
import os
from collections import defaultdict

from .. import http, snapshot

ID = "us"


def _key() -> dict[str, str]:
    return {"key": os.environ.get("CENSUS_API_KEY", "")}


def _years(first: int, last: int) -> list[int]:
    return [y for y in range(first, last + 1) if y != 2020]


def geographies(matches: list[dict]) -> dict[str, dict]:
    """{"place:06": {"geo": "place", "state": "06", "codes": [...]}, "county:36": ...}."""
    out: dict[str, dict] = {}
    for m in matches:
        geo, state, code = m["acs_geo"]
        g = out.setdefault(f"{geo}:{state}", {"geo": geo, "state": state, "codes": set()})
        g["codes"].add(code)
    return {k: {**v, "codes": sorted(v["codes"])} for k, v in sorted(out.items())}


def fetch(cfg: dict, matches: list[dict], last_year: int) -> int:
    if not os.environ.get("CENSUS_API_KEY"):
        print("  CENSUS_API_KEY not set: American Community Survey skipped")
        return 0
    fails = 0
    geos = geographies(matches)
    for y in _years(cfg["acs_first_year"], last_year):
        base = cfg["acs_api"].format(year=y)
        group = cfg["acs"]["uninsured"]["group"]
        # The newest year comes out in September of the year after: until then the Census API
        # answers 404 for the whole year, which is not a failed download. Asked once, keyless.
        if y == last_year and http.get(f"{base}/groups/{group}.json", tries=2).status == 404:
            print(f"  ACS {y}: not published yet, skipped")
            continue
        if y >= cfg["acs"]["uninsured"]["first_year"]:
            fails += not snapshot.fetch(
                ID, f"acs_{y}_{group}_labels.json", f"{base}/groups/{group}.json"
            )
        for name, g in geos.items():
            want = []
            for s in ("rent", "commute"):
                if y >= cfg["acs"][s]["first_year"]:
                    want += cfg["acs"][s]["vars"]
            if y >= cfg["acs"]["uninsured"]["first_year"]:
                want += uninsured_vars(y, group) + [f"{group}_001E"]
            url = (
                f"{base}?get=NAME,{','.join(want)}&for={g['geo']}:{','.join(g['codes'])}"
                f"&in=state:{g['state']}"
            )
            fails += not snapshot.fetch(
                ID, f"acs_{y}_{name.replace(':', '_')}.json", url, secret_query=_key()
            )
    return fails


def uninsured_vars(year: int, group: str) -> list[str]:
    key = f"acs_{year}_{group}_labels.json"
    if not snapshot.has(ID, key):
        return []
    v = json.loads(snapshot.read(ID, key))["variables"]
    return sorted(
        k for k, x in v.items() if k.endswith("E") and "No health insurance coverage" in x["label"]
    )


def values(cfg: dict) -> dict[tuple[str, str, str], dict[str, dict]]:
    """(geo, state, code) -> series -> {year: value}."""
    out: dict[tuple[str, str, str], dict[str, dict]] = defaultdict(lambda: defaultdict(dict))
    group = cfg["acs"]["uninsured"]["group"]
    for key in sorted(snapshot.index(ID)):
        if not key.startswith("acs_") or key.endswith("_labels.json") or not snapshot.has(ID, key):
            continue
        _, year, geo, state = key.removesuffix(".json").split("_")
        rows = json.loads(snapshot.read(ID, key))
        head, body = rows[0], rows[1:]
        no_cover = uninsured_vars(int(year), group)
        for r in body:
            d = dict(zip(head, r, strict=True))
            code = d.get(geo)
            series = out[(geo, state, code)]

            def num(name: str, d: dict = d) -> float | None:
                x = d.get(name)
                if x in (None, "", "null"):
                    return None
                x = float(x)
                return None if x < 0 else x  # the API writes missing estimates as negatives

            rent = num("B25064_001E")
            if rent is not None:
                series["rent"][year] = rent
            agg, workers = num("B08013_001E"), num("B08303_001E")
            if agg is not None and workers:
                series["commute"][year] = round(agg / workers, 2)
            total = num(f"{group}_001E")
            if total and no_cover and all(num(v) is not None for v in no_cover):
                series["uninsured"][year] = round(100 * sum(num(v) for v in no_cover) / total, 2)
    return out
