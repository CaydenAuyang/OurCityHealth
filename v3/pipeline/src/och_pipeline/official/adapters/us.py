"""United States: Bureau of Labor Statistics (unemployment, consumer prices, rents) and the EPA
(air quality), matched to cities through the Census Bureau's gazetteer of places.

- Economy: LAUS unemployment rate for the city (Census place), monthly, not seasonally adjusted.
- Cost of living: CPI-U all items less shelter, for the metro area the city lies in.
- Housing: CPI-U rent of primary residence, same metro area.
- Environment: EPA annual median Air Quality Index for the city's metro area (CBSA).

Only open sources that answer without a key. Safety (FBI Crime Data Explorer) and the Census
Bureau's American Community Survey need an API key, so they are left for when one is set up.
"""

from __future__ import annotations

import csv
import io
import json
import math
import os
import re
import zipfile
from functools import cache

from ... import config
from ...gazetteer import slug
from .. import indicator as I
from .. import snapshot, study_refetch
from ..context import Ctx
from . import NotTheFormat, columns, number, us_census, us_fbi

ID = "us"
NAME = "United States: BLS, EPA, Census Bureau"


@cache
def cfg() -> dict:
    return config.load("official/us")


# ------------------------------------------------------------------ area matching
@cache
def places() -> list[dict]:
    """The Census Bureau's 2023 gazetteer of places: name, state, GEOID and an interior point."""
    body = snapshot.read(ID, "census_places.zip")
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        name = next(n for n in z.namelist() if n.endswith(".txt"))
        text = z.read(name).decode("utf-8", errors="replace")
    rows = list(csv.DictReader(io.StringIO(text), delimiter="\t"))
    out = []
    for r in rows:
        r = {k.strip(): (v or "").strip() for k, v in r.items()}
        out.append(
            {
                "state": r["USPS"],
                "geoid": r["GEOID"],
                "name": r["NAME"],
                "lat": float(r["INTPTLAT"]),
                "lon": float(r["INTPTLONG"]),
            }
        )
    return out


def km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p = math.pi / 180
    a = (
        math.sin((lat2 - lat1) * p / 2) ** 2
        + math.cos(lat1 * p) * math.cos(lat2 * p) * math.sin((lon2 - lon1) * p / 2) ** 2
    )
    return 12742 * math.asin(math.sqrt(a))


def match(city) -> dict | None:
    """The Census place (or borough county) a gazetteer city is, or None."""
    ov = cfg()["county_overrides"].get(city.id)
    if ov:
        return {
            "kind": "county",
            "laus_area": f"CN{ov['county_fips']}00000000",
            "name": ov["name"],
            "state": ov["state"],
            "cbsa": ov["cbsa"],
            "how": "County override in config/official/us.yml (a New York City borough).",
        }
    s = slug(city.name)
    best = None
    for p in places():
        ps = slug(p["name"])
        if ps != s and not ps.startswith(s + "-"):
            continue
        d = km(city.lat, city.lon, p["lat"], p["lon"])
        if d <= cfg()["max_match_km"] and (best is None or d < best[0]):
            best = (d, p)
    if best is None:
        return None
    d, p = best
    return {
        "kind": "place",
        "laus_area": f"CT{p['geoid']}000000",
        "name": f"{p['name']}, {p['state']}",
        "state": p["state"],
        "cbsa": None,
        "how": f"Census place {p['geoid']} ({p['name']}), {d:.1f} km from the gazetteer point.",
    }


@cache
def aqi_rows() -> dict[str, dict[int, dict]]:
    """EPA annual AQI by CBSA: CBSA code -> year -> row."""
    out: dict[str, dict[int, dict]] = {}
    for key in snapshot.index(ID):
        if not key.startswith("epa_aqi_"):
            continue
        if not snapshot.has(ID, key):
            continue
        with zipfile.ZipFile(io.BytesIO(snapshot.read(ID, key))) as z:
            name = next(n for n in z.namelist() if n.endswith(".csv"))
            text = z.read(name).decode("utf-8", errors="replace")
        for r in csv.DictReader(io.StringIO(text)):
            out.setdefault(r["CBSA Code"], {})[int(r["Year"])] = r
    return out


def cbsa_for(city, m: dict) -> tuple[str, str] | None:
    """(CBSA code, CBSA name) of the metro a city lies in, from the EPA file's names."""
    names = {code: next(iter(years.values()))["CBSA"] for code, years in aqi_rows().items()}
    if m.get("cbsa"):
        code = m["cbsa"]
        return (code, names.get(code, cfg()["cpi_areas"].get(code, {}).get("name", code)))
    target = city.name.lower()
    for code, name in sorted(names.items()):
        if "," not in name:
            continue
        cities_part, states_part = name.rsplit(",", 1)
        principal = [c.strip().lower() for c in cities_part.split("-")]
        states = [s.strip() for s in states_part.split("-")]
        if target in principal and m["state"] in states:
            return code, name
    return None


# ------------------------------------------------------------------ fetch
def acs_geo(m: dict) -> tuple[str, str, str]:
    """(Census geography, state FIPS, place or county code) for the ACS, from the LAUS area."""
    area = m["laus_area"]
    if area.startswith("CT"):
        return ("place", area[2:4], area[4:9])
    return ("county", area[2:4], area[4:7])


def matched(ctx: Ctx) -> list[dict]:
    out = []
    for city in ctx.cities:
        if city.country_code != "US" or city.id in ctx.study_ids:
            continue
        m = match(city)
        if m is not None:
            out.append({**m, "city": city.id, "acs_geo": acs_geo(m)})
    return out


def bls_series_for(ctx: Ctx) -> list[str]:
    sids = set()
    for city in ctx.cities:
        if city.country_code != "US" or city.id in ctx.study_ids:
            continue
        m = match(city)
        if m is None:
            continue
        sids.add(f"LAU{m['laus_area']}03")
        cb = cbsa_for(city, m)
        if cb and cb[0] in cfg()["cpi_areas"]:
            area = cfg()["cpi_areas"][cb[0]]["code"]
            sids |= {f"CUUR{area}SA0L2", f"CUUR{area}SEHA", f"CUUR{area}SA0"}
    return sorted(sids)


def year_windows(first: int, last: int, width: int = 10) -> list[tuple[int, int]]:
    out, y = [], first
    while y <= last:
        out.append((y, min(y + width - 1, last)))
        y += width
    return out


def fetch() -> int:
    c = cfg()
    ctx = Ctx.load()
    fails = 0
    fails += not snapshot.fetch(ID, "census_places.zip", c["census_places"])
    last_year = int(ctx.as_of[:4]) - 1
    for y in range(c["epa_first_year"], last_year + 1):
        fails += not snapshot.fetch(ID, f"epa_aqi_{y}.zip", c["epa_aqi"].format(year=y))
    places.cache_clear()
    aqi_rows.cache_clear()
    fails += us_census.fetch(c, matched(ctx), last_year, ctx.as_of)
    fails += us_fbi.fetch(c, matched(ctx), ctx.as_of)
    sids = bls_series_for(ctx)
    print(f"  {len(sids)} BLS series")
    batches = [sids[i : i + 25] for i in range(0, len(sids), 25)]
    for b, batch in enumerate(batches):
        for y0, y1 in year_windows(c["first_year"], int(ctx.as_of[:4])):
            body = json.dumps({"seriesid": batch, "startyear": str(y0), "endyear": str(y1)})
            fails += not snapshot.fetch(
                ID,
                f"bls_b{b:02d}_{y0}-{y1}.json",
                c["bls_api"],
                data=body.encode(),
                headers={"Content-Type": "application/json"},
                secret_json={"registrationkey": os.environ.get("BLS_API_KEY", "")},
                accept=study_refetch.bls_succeeded,
            )
    return fails


# ------------------------------------------------------------------ build
@cache
def bls_data() -> dict[str, list[dict]]:
    """Series id -> monthly observations from every stored BLS answer."""
    out: dict[str, dict[str, dict]] = {}
    for key in sorted(snapshot.index(ID)):
        if not key.startswith("bls_") or not snapshot.has(ID, key):
            continue
        doc = json.loads(snapshot.read(ID, key))
        if doc.get("status") != "REQUEST_SUCCEEDED":
            raise ValueError(f"BLS answer {key} did not succeed: {doc.get('message')}")
        for s in doc["Results"]["series"]:
            for d in s["data"]:
                if not d["period"].startswith("M") or d["period"] == "M13":
                    continue
                if d["value"] in ("-", ""):
                    continue
                month = f"{d['year']}-{d['period'][1:]}"
                prov = any(f.get("code") == "P" for f in d.get("footnotes") or [] if f)
                out.setdefault(s["seriesID"], {})[month] = {
                    "month": month,
                    "value": float(d["value"]),
                    "provisional": prov,
                }
    return {k: [v[m] for m in sorted(v)] for k, v in out.items()}


def _monthly_obs(sid: str) -> list[I.Obs]:
    from ...periods import month_end_date, month_index

    return [
        I.Obs(
            period=o["month"],
            period_end=month_end_date(month_index(o["month"])),
            value=o["value"],
            provisional=o["provisional"],
        )
        for o in bls_data().get(sid, [])
    ]


def _retrieved(prefix: str) -> list[str]:
    keys = [k for k in snapshot.index(ID) if k.startswith(prefix)]
    return snapshot.retrieved_dates(ID, keys)


def bls_link(sid: str) -> list[str]:
    return [f"https://data.bls.gov/timeseries/{sid}", cfg()["bls_api"] + sid]


ACS_SERIES = {
    # series: (issue, name, short title, unit, unit short, worse when, change rule, caveats)
    "rent": (
        "housing",
        "Median gross rent",
        "Median rent",
        "US dollars a month (gross rent, renter-occupied homes)",
        "$ a month",
        "higher",
        "pct_log",
        "Survey estimate with a margin of error; gross rent includes utilities paid by the "
        "renter. Not adjusted for inflation.",
    ),
    "uninsured": (
        "health",
        "People without health insurance",
        "Without health insurance",
        "percent of the civilian non-institutionalized population",
        "%",
        "higher",
        "points",
        "Survey estimate with a margin of error.",
    ),
    "commute": (
        "transport",
        "Mean travel time to work",
        "Commute time",
        "minutes, one way, for workers who do not work at home",
        "min",
        "higher",
        "pct_log",
        "Survey estimate with a margin of error. From 2021 many more people worked at home, "
        "and they are left out of the average, so 2021 on is marked as a break.",
    ),
}


@cache
def _acs_values() -> dict:
    return us_census.values(cfg())


def _acs_series(ctx: Ctx, m: dict, out: dict) -> None:
    geo = acs_geo(m)
    got = _acs_values().get(geo, {})
    for series, (issue, name, short, unit, ushort, worse, rule, cav) in ACS_SERIES.items():
        years = got.get(series, {})
        if not years:
            continue
        obs = [
            I.Obs(period=y, period_end=f"{y}-12-31", value=float(v))
            for y, v in sorted(years.items())
        ]
        table = {"rent": "B25064", "uninsured": "B27001", "commute": "B08013 and B08303"}[series]
        spec = I.Spec(
            id=f"us_acs_{series}_{geo[0]}_{geo[1]}{geo[2]}",
            role="main",
            name=f"{name}, {m['name']}",
            short_title=short,
            unit=unit,
            unit_short=ushort,
            worse_when=worse,
            change_rule=rule,
            frequency="A",
            window_months=12,
            area_name=m["name"],
            area_scope="city",
            publisher="US Census Bureau (American Community Survey, 1-year estimates)",
            links=[
                f"https://data.census.gov/table?q={table.split()[0]}",
                cfg()["acs_api"].format(year=obs[-1].period),
            ],
            license_id="census-public-domain",
            license_note="Census Bureau data are a work of the US federal government.",
            construction=(
                f"ACS 1-year table {table} for {m['name']} through the Census Bureau API. "
                + {
                    "rent": "The median gross rent, used as published.",
                    "uninsured": "The people with no health insurance coverage, summed over "
                    "every sex and age cell, divided by the table total.",
                    "commute": "Aggregate travel time to work divided by the workers who do "
                    "not work at home.",
                }[series]
            ),
            caveats=cav + " There is no 2020 value: the Census Bureau did not release standard "
            "1-year estimates for 2020.",
            release_lag_months=float(cfg()["acs_release_lag_months"]),
            breaks=(
                [
                    {
                        "start": "2021",
                        "end": None,
                        "kind": "behavior",
                        "note": "Working at home rose sharply after 2020; the average covers "
                        "only people who travel to work.",
                    }
                ]
                if series == "commute"
                else []
            ),
            breaks_reviewed=True,
        )
        block = I.build(
            spec,
            {"value": obs},
            retrieved_between=_retrieved("acs_"),
            as_of=ctx.as_of,
            gates_cfg=ctx.gates,
        )
        if issue in out:  # a monthly BLS series is already the main one (housing: CPI rent)
            out[issue].setdefault(
                "backup", {**block, "indicator": {**block["indicator"], "role": "backup"}}
            )
        else:
            out[issue] = {"main": block}


def _fbi_series(ctx: Ctx, city_id: str, m: dict, out: dict) -> None:
    from ...periods import month_end_date, month_index

    a = us_fbi.agency_for(cfg(), city_id, m)
    if a is None:
        return
    months = us_fbi.complete_months(
        us_fbi.violent(a["ori"]), ctx.as_of, cfg()["fbi_release_lag_months"]
    )
    if not months:
        return
    obs = [
        I.Obs(period=mo, period_end=month_end_date(month_index(mo)), value=v) for mo, v in months
    ]
    breaks = []
    nibrs = (a.get("nibrs_start") or "")[:7]
    if nibrs and nibrs >= cfg()["fbi_first_month"][3:] + "-01":
        breaks.append(
            {
                "start": nibrs,
                "end": None,
                "kind": "method",
                "note": f"{a['name']} moved to the FBI's incident-based reporting (NIBRS) "
                f"from {nibrs}; counts before and after are not fully comparable.",
            }
        )
    spec = I.Spec(
        id=f"us_fbi_violent_{a['ori'].lower()}",
        role="main",
        name=f"Violent crimes reported, {a['name']}",
        short_title="Violent crime",
        unit="violent offenses reported to the police in the month",
        unit_short="offenses",
        worse_when="higher",
        change_rule="pct_log",
        frequency="M",
        window_months=1,
        area_name=f"{m['name']} ({a['name']})",
        area_scope=a["scope"],
        publisher="FBI Uniform Crime Reporting Program (Crime Data Explorer)",
        links=[
            "https://cde.ucr.cjis.gov/LATEST/webapp/#/pages/explorer/crime/crime-trend",
            f"{cfg()['fbi_api']}/summarized/agency/{a['ori']}/V",
        ],
        license_id="us-federal-public-domain",
        license_note="FBI crime data are a work of the US federal government.",
        construction=(
            f"Monthly violent offenses (murder and non-negligent manslaughter, rape, robbery, "
            f"aggravated assault) reported by {a['name']} (ORI {a['ori']}), as the Crime Data "
            f"Explorer gives them. {a['how']}"
        ),
        caveats=(
            "Counts crimes reported to and recorded by the police, not all crime. A month the "
            "agency did not report (no value, or zero) is left out, and so is a month it "
            "reported only in part (under 40% of its usual month, or under 70% of it and of "
            "the months either side) and the newest months, which the FBI is still filling "
            "in. Earlier months can be revised as late reports arrive."
        ),
        release_lag_months=float(cfg()["fbi_release_lag_months"]),
        breaks=breaks,
        breaks_reviewed=True,
    )
    out["safety"] = {
        "main": I.build(
            spec,
            {"value": obs},
            retrieved_between=_retrieved("fbi_"),
            as_of=ctx.as_of,
            gates_cfg=ctx.gates,
        )
    }


def build(ctx: Ctx) -> dict:
    cities: dict[str, dict] = {}
    areas: dict[str, dict] = {}
    for city in ctx.cities:
        if city.country_code != "US" or city.id in ctx.study_ids:
            continue
        m = match(city)
        areas[city.id] = {"match": m}
        if m is None:
            continue
        out: dict[str, dict] = {}
        laus = f"LAU{m['laus_area']}03"
        obs = _monthly_obs(laus)
        if obs:
            spec = I.Spec(
                id=f"us_laus_{m['laus_area'].lower()}",
                role="main",
                name=f"Unemployment rate, not seasonally adjusted, {m['name']}",
                short_title="Unemployment rate",
                unit="percent",
                unit_short="%",
                worse_when="higher",
                change_rule="points",
                frequency="M",
                window_months=1,
                area_name=m["name"],
                area_scope="city",
                publisher="US Bureau of Labor Statistics (Local Area Unemployment Statistics)",
                links=bls_link(laus),
                license_id="bls-public-domain",
                license_note="BLS data are in the public domain.",
                construction=(
                    f"BLS LAUS series {laus}, used as published. The yearly change compares the "
                    "same month a year apart, so seasonal swings cancel."
                ),
                caveats=(
                    "Model-based estimate for the city, revised every year when BLS "
                    "re-benchmarks, so older months change between vintages. The newest month "
                    "is preliminary and marked provisional."
                ),
                release_lag_months=2,
                breaks_reviewed=True,
            )
            out["economy"] = {
                "main": I.build(
                    spec,
                    {"value": obs},
                    retrieved_between=_retrieved("bls_"),
                    as_of=ctx.as_of,
                    gates_cfg=ctx.gates,
                )
            }
        cb = cbsa_for(city, m)
        areas[city.id]["cbsa"] = cb
        if cb and cb[0] in cfg()["cpi_areas"]:
            area = cfg()["cpi_areas"][cb[0]]
            lag = 1 if area["schedule"] == "monthly" else 2
            for issue, item, label, short in (
                ("cost_of_living", "SA0L2", "all items less shelter", "Consumer prices"),
                ("housing", "SEHA", "rent of primary residence", "Rents"),
            ):
                sid = f"CUUR{area['code']}{item}"
                fallback = None
                obs = _monthly_obs(sid)
                if not obs and item == "SA0L2":
                    sid, fallback = (
                        f"CUUR{area['code']}SA0",
                        "All items, because BLS publishes no all-items-less-shelter series "
                        "for this area.",
                    )
                    obs = _monthly_obs(sid)
                if not obs:
                    continue
                spec = I.Spec(
                    id=f"us_cpi_{area['code'].lower()}_{item.lower()}",
                    role="main",
                    name=f"Consumer Price Index, {label}, {area['name']}",
                    short_title=short,
                    unit="index (BLS base period for the area)",
                    unit_short="index",
                    worse_when="faster",
                    change_rule="inflation_points",
                    frequency="M",
                    window_months=1,
                    area_name=f"{area['name']} metro area",
                    area_scope="metro",
                    publisher="US Bureau of Labor Statistics (Consumer Price Index)",
                    links=bls_link(sid),
                    license_id="bls-public-domain",
                    license_note="BLS data are in the public domain.",
                    construction=(
                        f"BLS CPI-U series {sid}, not seasonally adjusted, used as published. "
                        "Shown as the percent rise over 12 months."
                    ),
                    caveats=(
                        "Covers the whole metro area, not only the city."
                        + (
                            " BLS prices this area every other month, so half the months "
                            "have no value."
                            if area["schedule"] == "bimonthly"
                            else ""
                        )
                    ),
                    release_lag_months=lag,
                    breaks=[
                        {
                            "start": "2018-01",
                            "end": None,
                            "kind": "geography",
                            "note": (
                                "BLS redrew its CPI areas from January 2018 and continued "
                                "the series under the new area definitions."
                            ),
                        }
                    ],
                    fallback_used=fallback,
                    breaks_reviewed=True,
                )
                out[issue] = {
                    "main": I.build(
                        spec,
                        {"value": obs},
                        retrieved_between=_retrieved("bls_"),
                        as_of=ctx.as_of,
                        gates_cfg=ctx.gates,
                    )
                }
        if cb:
            years = aqi_rows().get(cb[0], {})
            obs = [
                I.Obs(period=str(y), period_end=f"{y}-12-31", value=float(r["Median AQI"]))
                for y, r in sorted(years.items())
                if r.get("Median AQI") not in (None, "")
                # a year with an index on fewer days than this is a part year (San Francisco's
                # 2025 file has 95 days), not a yearly median
                and int(r.get("Days with AQI") or 0) >= cfg()["epa_min_days"]
            ]
            if obs:
                spec = I.Spec(
                    id=f"us_epa_aqi_{cb[0]}",
                    role="main",
                    name=f"Median daily Air Quality Index, {cb[1]} metro area",
                    short_title="Air quality index (median day)",
                    unit="Air Quality Index",
                    unit_short="AQI",
                    worse_when="higher",
                    change_rule="points",
                    frequency="A",
                    window_months=12,
                    area_name=f"{cb[1]} metro area",
                    area_scope="metro",
                    publisher="US Environmental Protection Agency (AirData)",
                    links=[
                        cfg()["epa_aqi"].format(year=obs[-1].period),
                        "https://aqs.epa.gov/aqsweb/airdata/download_files.html",
                    ],
                    license_id="us-federal-public-domain",
                    license_note="EPA data are a work of the US federal government.",
                    construction=(
                        f"The Median AQI column for CBSA {cb[0]} in EPA's annual AQI by CBSA "
                        "files, used as published. A year with an index on fewer than "
                        f"{cfg()['epa_min_days']} days is left out as a part year."
                    ),
                    caveats=(
                        "Covers the metro area. The index combines ozone, fine particles and "
                        "other pollutants, so a change can come from any of them. Monitors "
                        "open and close, and smoke from wildfires can lift single years."
                    ),
                    release_lag_months=5,
                    breaks_reviewed=True,
                )
                out["environment"] = {
                    "main": I.build(
                        spec,
                        {"value": obs},
                        retrieved_between=_retrieved("epa_aqi_"),
                        as_of=ctx.as_of,
                        gates_cfg=ctx.gates,
                    )
                }
        _acs_series(ctx, m, out)
        _fbi_series(ctx, city.id, m, out)
        if out:
            cities[city.id] = out
    return {"cities": cities, "areas": areas}


# ------------------------------------------------------------------ source check
def check_targets(docs: dict[str, dict]) -> list[dict]:
    out = []
    for rel, doc in sorted(docs.items()):
        for block, where in ((doc, ""), (doc.get("backup") or {}, "/backup")):
            if not block or not block["indicator"]["id"].startswith("us_"):
                continue
            link = block["source"]["links"][0]
            for ci, comp in enumerate(block["components"]):
                for vi, v in enumerate(comp["values"]):
                    t = {
                        "file": rel,
                        "pointer": f"{where}/components/{ci}/values/{vi}/value",
                        "value": v["value"],
                        "label": f"{block['indicator']['id']} {v['period']}",
                    }
                    if block["indicator"]["id"].startswith("us_acs_"):
                        _, _, series, geo, code = block["indicator"]["id"].split("_")
                        y = v["period"]
                        need = {
                            "rent": ["B25064_001E"],
                            "commute": ["B08013_001E", "B08303_001E"],
                            "uninsured": [
                                *us_census.uninsured_vars(int(y), "B27001"),
                                "B27001_001E",
                            ],
                        }[series]
                        t |= {
                            "url": (
                                f"{cfg()['acs_api'].format(year=y)}?get={','.join(need)}"
                                f"&for={geo}:{code[2:]}&in=state:{code[:2]}"
                            ),
                            "key_env": "CENSUS_API_KEY",
                            "extract": f"acs_{series}",
                            "family": "acs",
                            "series": series,
                            "period": y,
                            # The stored download the value's numbers are read from, as
                            # the fetch names it: the check sets aside a value that differs
                            # on a download the last fetch could not get again. Not the
                            # labels file: the check picks its columns from the same stored
                            # labels, so old labels cannot make the two differ.
                            "snapshots": [f"acs_{y}_{geo}_{code[:2]}.json"],
                        }
                    elif block["indicator"]["id"].startswith("us_fbi_"):
                        ori = block["source"]["links"][1].split("/agency/")[1].split("/")[0]
                        mm = f"{v['period'][5:]}-{v['period'][:4]}"
                        t |= {
                            "url": (
                                f"{cfg()['fbi_api']}/summarized/agency/{ori}/V?from={mm}&to={mm}"
                            ),
                            "key_env": "DATA_GOV_API_KEY",
                            "key_param": "API_KEY",
                            "extract": "fbi_violent",
                            "family": "fbi",
                            "series": ori,
                            "agency": block["indicator"]["name"].split(", ", 1)[1],
                            "period": v["period"],
                            "snapshots": [f"fbi_violent_{ori}.json"],
                        }
                    elif link.startswith("https://data.bls.gov/timeseries/"):
                        sid = link.rsplit("/", 1)[1]
                        y = v["period"][:4]
                        t |= {
                            "url": cfg()["bls_api"],
                            "post": json.dumps({"seriesid": [sid], "startyear": y, "endyear": y}),
                            "json_key_env": "BLS_API_KEY",
                            "extract": "bls_single",
                            "family": "bls",
                            "series": sid,
                            "period": v["period"],
                        }
                    else:
                        code = block["indicator"]["id"].rsplit("_", 1)[1]
                        t |= {
                            "url": cfg()["epa_aqi"].format(year=v["period"]),
                            "extract": "epa_aqi",
                            "family": "epa",
                            "series": code,
                            "period": v["period"],
                            "snapshots": [f"epa_aqi_{v['period']}.zip"],
                        }
                    out.append(t)
    return out


ACS_ESTIMATE = re.compile(r"[A-Z]\d{5}[A-Z]*_\d{3}E$")  # B25064_001E, not NAME or state


def extract(kind: str, body: bytes, target: dict) -> float | None:
    # A cell that holds no number (a null, a dash, a blank) is the source answering without
    # the value, and so is a figure that cannot be worked out from the cells it gave: None,
    # which the check counts as a mismatch. An answer of another shape raises, and the
    # check counts that as no answer.
    if kind.startswith("acs_"):
        head, row = json.loads(body)[:2]
        if not (isinstance(head, list) and isinstance(row, list)):
            raise NotTheFormat("not a Census table: its rows are not lists")
        d = {h: number(x) for h, x in zip(head, row, strict=True) if ACS_ESTIMATE.match(str(h))}
        want = {"acs_rent": ["B25064_001E"], "acs_commute": ["B08013_001E", "B08303_001E"]}
        for name in want.get(kind, ["B27001_001E"]):
            if name not in d:
                raise NotTheFormat("not the Census table asked for: a variable is missing")
        if any(v is None for v in d.values()):
            return None
        if kind == "acs_rent":
            return d["B25064_001E"]
        if kind == "acs_commute":
            workers = d["B08303_001E"]
            return round(d["B08013_001E"] / workers, 2) if workers else None
        total = d.pop("B27001_001E")
        return round(100 * sum(d.values()) / total, 2) if total else None
    if kind == "fbi_violent":
        actuals = (json.loads(body).get("offenses") or {}).get("actuals") or {}
        mm = f"{target['period'][5:]}-{target['period'][:4]}"
        return number((actuals.get(f"{target['agency']} Offenses") or {}).get(mm))
    if kind == "bls_single":
        doc = json.loads(body)
        if doc.get("status") != "REQUEST_SUCCEEDED":
            # Its daily limit, or a key it does not take. The sentence that comes with it
            # names the key the request was sent with, so none of it is repeated here.
            raise NotTheFormat("the BLS did not process the request")
        y, mth = target["period"].split("-")
        for s in (doc.get("Results") or {}).get("series", []):
            for d in s["data"]:
                if d["year"] == y and d["period"] == f"M{mth}":
                    return number(d["value"])
        return None
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        names = [n for n in z.namelist() if n.endswith(".csv")]
        if not names:
            raise NotTheFormat("not an EPA archive: no table in it")
        text = z.read(names[0]).decode("utf-8", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    columns(reader, ("CBSA Code", "Median AQI"), "an EPA table")
    for r in reader:
        if r["CBSA Code"] == target["series"]:
            return number(r["Median AQI"])
    return None
