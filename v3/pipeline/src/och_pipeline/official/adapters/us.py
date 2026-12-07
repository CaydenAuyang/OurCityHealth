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
import zipfile
from functools import cache

from ... import config
from ...gazetteer import slug
from .. import indicator as I
from .. import snapshot, study_refetch
from ..context import Ctx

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
                        "files, used as published."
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
                    if link.startswith("https://data.bls.gov/timeseries/"):
                        sid = link.rsplit("/", 1)[1]
                        y = v["period"][:4]
                        t |= {
                            "url": cfg()["bls_api"],
                            "post": json.dumps({"seriesid": [sid], "startyear": y, "endyear": y}),
                            "extract": "bls_single",
                            "series": sid,
                            "period": v["period"],
                        }
                    else:
                        code = block["indicator"]["id"].rsplit("_", 1)[1]
                        t |= {
                            "url": cfg()["epa_aqi"].format(year=v["period"]),
                            "extract": "epa_aqi",
                            "series": code,
                            "period": v["period"],
                        }
                    out.append(t)
    return out


def extract(kind: str, body: bytes, target: dict) -> float | None:
    if kind == "bls_single":
        doc = json.loads(body)
        y, mth = target["period"].split("-")
        for s in doc["Results"]["series"]:
            for d in s["data"]:
                if d["year"] == y and d["period"] == f"M{mth}":
                    return float(d["value"])
        return None
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        name = next(n for n in z.namelist() if n.endswith(".csv"))
        text = z.read(name).decode("utf-8", errors="replace")
    for r in csv.DictReader(io.StringIO(text)):
        if r["CBSA Code"] == target["series"]:
            return float(r["Median AQI"])
    return None
