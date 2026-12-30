"""Violent crime reported by a US city's police (part of the United States adapter).

The FBI Crime Data Explorer's summarized endpoint gives each agency's monthly count of violent
offenses (murder and non-negligent manslaughter, rape, robbery, aggravated assault). Requests
carry ``DATA_GOV_API_KEY``, which is sent but never stored in the snapshots.
"""

from __future__ import annotations

import json
import os
import re

from .. import snapshot

ID = "us"


def _key() -> dict[str, str]:
    return {"API_KEY": os.environ.get("DATA_GOV_API_KEY", "")}


def short_name(census_name: str) -> str:
    """ "San Francisco city, CA" -> "San Francisco"."""
    name = census_name.split(",")[0]
    name = re.sub(r" (city|town|municipality)( \(balance\))?$", "", name)
    return name


def agencies(state: str) -> list[dict]:
    key = f"fbi_agencies_{state}.json"
    if not snapshot.has(ID, key):
        return []
    return [a for v in json.loads(snapshot.read(ID, key)).values() for a in v]


def agency_for(cfg: dict, city_id: str, m: dict) -> dict | None:
    """{"ori", "name", "scope", "how"} or None."""
    if m["kind"] != "place":
        return None
    ags = agencies(m["state"])
    ov = cfg["fbi_agency_overrides"].get(city_id)
    if ov:
        a = next((a for a in ags if a["ori"] == ov["ori"]), None)
        if a is None:
            return None
        return {
            "ori": a["ori"],
            "name": a["agency_name"],
            "scope": ov["scope"],
            "how": ov["why"],
            "nibrs_start": a.get("nibrs_start_date"),
        }
    want = f"{short_name(m['name'])} Police Department"
    hits = [a for a in ags if a["agency_type_name"] == "City" and a["agency_name"] == want]
    if len(hits) != 1:
        return None
    a = hits[0]
    return {
        "ori": a["ori"],
        "name": a["agency_name"],
        "scope": "city",
        "how": f"The FBI's City agency named {want}.",
        "nibrs_start": a.get("nibrs_start_date"),
    }


def fetch(cfg: dict, matches: list[dict], as_of: str) -> int:
    if not os.environ.get("DATA_GOV_API_KEY"):
        print("  DATA_GOV_API_KEY not set: FBI Crime Data Explorer skipped")
        return 0
    fails = 0
    for st in sorted({m["state"] for m in matches if m["kind"] == "place"}):
        fails += not snapshot.fetch(
            ID,
            f"fbi_agencies_{st}.json",
            f"{cfg['fbi_api']}/agency/byStateAbbr/{st}",
            secret_query=_key(),
        )
    # Up to the month before the run: the API answers 400 to an end month that has not begun.
    y, m = int(as_of[:4]), int(as_of[5:7]) - 1
    y, m = (y - 1, 12) if m == 0 else (y, m)
    to = f"{m:02d}-{y}"
    for m in matches:
        a = agency_for(cfg, m["city"], m)
        if a is None:
            continue
        fails += not snapshot.fetch(
            ID,
            f"fbi_violent_{a['ori']}.json",
            f"{cfg['fbi_api']}/summarized/agency/{a['ori']}/V?from={cfg['fbi_first_month']}&to={to}",
            secret_query=_key(),
        )
    return fails


def violent(ori: str) -> list[tuple[str, float]]:
    """[(YYYY-MM, offenses)], months with no report left out."""
    key = f"fbi_violent_{ori}.json"
    if not snapshot.has(ID, key):
        return []
    actuals = json.loads(snapshot.read(ID, key))["offenses"]["actuals"]
    name = next(k for k in actuals if k.endswith(" Offenses") and "United States" not in k)
    out = []
    for mmyyyy, v in actuals[name].items():
        if not v:  # None, or 0 from a city police force: a month it did not report
            continue
        out.append((f"{mmyyyy[3:]}-{mmyyyy[:2]}", float(v)))
    return sorted(out)


# An incomplete report. In 2021, as agencies moved to NIBRS, Chicago sent 3 offenses for June
# and Washington 1 for March; in late 2026 several agencies' newest months hold a fifth of a
# usual month. Real violent crime in a large city does not fall by more than half in one month
# and come back the next. A month is taken as reported in part when it is below PARTIAL_SHARE
# of the agency's usual month (the median of its previous 12 kept months), or below DIP_SHARE
# of the usual month and of the months either side of it (the newest month has only the one
# before it).
PARTIAL_SHARE = 0.4
DIP_SHARE = 0.7


def complete_months(
    months: list[tuple[str, float]], as_of: str, lag_months: float
) -> list[tuple[str, float]]:
    """Leave out months still inside the release lag (the FBI's newest months are still filling
    in) and months reported in part (see PARTIAL_SHARE and DIP_SHARE)."""
    import statistics

    y, m = int(as_of[:4]), int(as_of[5:7]) - int(lag_months)
    while m <= 0:
        y, m = y - 1, m + 12
    last = f"{y:04d}-{m:02d}"
    months = [(mo, v) for mo, v in months if mo <= last]
    out: list[tuple[str, float]] = []
    for i, (mo, v) in enumerate(months):
        prev = [x for _, x in out[-12:]]
        if len(prev) >= 6:
            usual = statistics.median(prev)
            nxt = months[i + 1][1] if i + 1 < len(months) else None
            dip = v < DIP_SHARE * usual and v < DIP_SHARE * prev[-1]
            if nxt is not None:
                dip = dip and v < DIP_SHARE * nxt
            if v < PARTIAL_SHARE * usual or dip:
                continue
        out.append((mo, v))
    return out
