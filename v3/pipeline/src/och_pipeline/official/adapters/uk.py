"""United Kingdom: Nomis (ONS labour market statistics) and OHID Fingertips (health).

- Economy: Annual Population Survey unemployment rate, aged 16 to 64, local authority.
  Backup: claimant count as a share of residents aged 16 to 64, monthly.
- Health: life expectancy at birth (England only), three-year averages, men and women.
"""

from __future__ import annotations

import csv
import io
import json
from functools import cache

from ... import config
from ...gazetteer import slug
from ...periods import month_end_date, month_index
from .. import indicator as I
from .. import snapshot
from ..context import Ctx
from . import columns, number

ID = "uk"
NAME = "United Kingdom: ONS via Nomis, OHID Fingertips"
MONTHS = {m: i + 1 for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}


@cache
def cfg() -> dict:
    return config.load("official/uk")


def la_list_url() -> str:
    return f"{cfg()['nomis']}/{cfg()['claimant_dataset']}/geography/TYPE424.def.sdmx.json"


@cache
def local_authorities() -> list[dict]:
    doc = json.loads(snapshot.read(ID, "nomis_la_list.json"))
    out = []
    for code in doc["structure"]["codelists"]["codelist"][0]["code"]:
        ann = {a["annotationtitle"]: a["annotationtext"] for a in code["annotations"]["annotation"]}
        out.append(
            {
                "nomis_id": code["value"],
                "name": code["description"]["value"],
                "gss": ann["GeogCode"],
            }
        )
    return out


def match(city) -> dict | None:
    s = slug(city.name)
    hits = [
        la
        for la in local_authorities()
        if slug(la["name"]) == s or slug(la["name"]) in (f"{s}-city", f"city-of-{s}")
    ]
    if len(hits) != 1:
        return None
    return hits[0]


def uk_cities(ctx: Ctx) -> list:
    return [c for c in ctx.cities if c.country_code == "GB" and c.id not in ctx.study_ids]


def aps_url(ids: list[int]) -> str:
    c = cfg()
    return (
        f"{c['nomis']}/{c['aps_dataset']}.data.csv?geography={','.join(map(str, ids))}"
        f"&date=latestMINUS120-latest&variable={c['aps_variable']}&measures=20599"
        "&select=date,date_name,geography_code,geography_name,obs_value,obs_status"
    )


def claimant_url(ids: list[int]) -> str:
    c = cfg()
    return (
        f"{c['nomis']}/{c['claimant_dataset']}.data.csv?geography={','.join(map(str, ids))}"
        "&date=latestMINUS200-latest&gender=0&age=0&measure=2&measures=20100"
        "&select=date,date_name,geography_code,geography_name,obs_value,obs_status"
    )


def fingertips_url() -> str:
    c = cfg()
    return (
        f"{c['fingertips']}/all_data/csv/by_indicator_id?indicator_ids="
        f"{c['fingertips_life_expectancy']}&child_area_type_id={c['fingertips_area_type']}"
    )


def fetch() -> int:
    fails = 0
    fails += not snapshot.fetch(ID, "nomis_la_list.json", la_list_url())
    local_authorities.cache_clear()
    ctx = Ctx.load()
    ids = []
    for city in uk_cities(ctx):
        la = match(city)
        print(f"  {city.id}: {la['name'] + ' ' + la['gss'] if la else 'no match'}")
        if la:
            ids.append(la["nomis_id"])
    if ids:
        fails += not snapshot.fetch(ID, "nomis_aps.csv", aps_url(sorted(ids)))
        fails += not snapshot.fetch(ID, "nomis_claimant.csv", claimant_url(sorted(ids)))
    fails += not snapshot.fetch(ID, "fingertips_life_expectancy.csv", fingertips_url(), timeout=180)
    return fails


def _csv(key: str) -> list[dict]:
    text = snapshot.read(ID, key).decode("utf-8-sig")
    return list(csv.DictReader(io.StringIO(text)))


def _nomis_obs(key: str, gss: str) -> list[I.Obs]:
    out = []
    for r in _csv(key):
        if r["GEOGRAPHY_CODE"] != gss or r["OBS_VALUE"] in ("", None):
            continue
        end = r["DATE"]  # YYYY-MM, the last month the value covers
        out.append(
            I.Obs(
                period=r["DATE_NAME"] if "-" in r["DATE_NAME"] else end,
                period_end=month_end_date(month_index(end)),
                value=float(r["OBS_VALUE"]),
            )
        )
    return out


def _fingertips_obs(gss: str) -> dict[str, list[I.Obs]]:
    comps: dict[str, list[I.Obs]] = {}
    for r in _csv("fingertips_life_expectancy.csv"):
        if r["Area Code"] != gss or r["Category"] or r["Time period range"] != "1y":
            continue
        if r["Value"] in ("", None) or r["Sex"] not in ("Male", "Female"):
            continue
        y = r["Time period"].strip()
        comps.setdefault(r["Sex"].lower(), []).append(
            I.Obs(
                period=y,
                period_end=f"{y}-12-31",
                value=float(r["Value"]),
                provisional="provisional" in (r["Value note"] or "").lower(),
            )
        )
    return comps


def _retrieved(*keys: str) -> list[str]:
    return snapshot.retrieved_dates(ID, list(keys) + ["nomis_la_list.json"])


def build(ctx: Ctx) -> dict:
    c = cfg()
    cities: dict[str, dict] = {}
    areas: dict[str, dict] = {}
    for city in uk_cities(ctx):
        la = match(city)
        areas[city.id] = {"match": la}
        if la is None:
            continue
        gss, area = la["gss"], f"{la['name']} (local authority)"
        out: dict[str, dict] = {}
        aps = _nomis_obs("nomis_aps.csv", gss)
        cc = _nomis_obs("nomis_claimant.csv", gss)
        if aps:
            main = I.Spec(
                id=f"uk_aps_unemployment_{gss.lower()}",
                role="main",
                name=f"Unemployment rate, aged 16 to 64, {la['name']}",
                short_title="Unemployment rate",
                unit="percent of the economically active, aged 16 to 64",
                unit_short="%",
                worse_when="higher",
                change_rule="points",
                frequency="Q",
                window_months=12,
                area_name=area,
                area_scope="city",
                publisher="Office for National Statistics (Annual Population Survey, via Nomis)",
                links=[
                    aps_url([la["nomis_id"]]),
                    f"https://www.nomisweb.co.uk/reports/lmp/la/{la['nomis_id']}/report.aspx",
                ],
                license_id="ogl-v3",
                license_note="ONS statistics on Nomis are published under OGL v3.",
                construction=(
                    f"Nomis dataset {c['aps_dataset']}, variable {c['aps_variable']}, used as "
                    "published. Each value averages the 12 months up to the month shown."
                ),
                caveats=(
                    "A survey estimate with a wide margin of error for one local authority. "
                    "Response to the Labour Force Survey fell sharply from 2020, and ONS "
                    "advises caution with recent estimates."
                ),
                release_lag_months=4,
                breaks=[
                    {
                        "start": "2020-03",
                        "end": None,
                        "kind": "survey",
                        "note": (
                            "Labour Force Survey response fell from 2020 and ONS reweighted the "
                            "survey; estimates since are less reliable."
                        ),
                    }
                ],
                breaks_reviewed=True,
            )
            pair = {
                "main": I.build(
                    main,
                    {"value": aps},
                    retrieved_between=_retrieved("nomis_aps.csv"),
                    as_of=ctx.as_of,
                    gates_cfg=ctx.gates,
                )
            }
            if cc:
                backup = I.Spec(
                    id=f"uk_claimant_rate_{gss.lower()}",
                    role="backup",
                    name=f"Claimant count as a share of residents aged 16 to 64, {la['name']}",
                    short_title="Claimant count rate",
                    unit="percent of residents aged 16 to 64",
                    unit_short="%",
                    worse_when="higher",
                    change_rule="points",
                    frequency="M",
                    window_months=1,
                    area_name=area,
                    area_scope="city",
                    publisher="Office for National Statistics (Claimant Count, via Nomis)",
                    links=[claimant_url([la["nomis_id"]])],
                    license_id="ogl-v3",
                    license_note="ONS statistics on Nomis are published under OGL v3.",
                    construction=(
                        f"Nomis dataset {c['claimant_dataset']}, measure 2 (rate), all people, "
                        "used as published."
                    ),
                    caveats=(
                        "Counts people claiming benefits for being out of work, which is not the "
                        "same as unemployment. Universal Credit widened who is counted, so the "
                        "level rose for reasons other than joblessness."
                    ),
                    release_lag_months=1,
                    breaks=[
                        {
                            "start": "2013-04",
                            "end": "2018-12",
                            "kind": "definition",
                            "note": (
                                "Universal Credit was rolled out over these years and brings "
                                "more people into the count than Jobseeker's Allowance did."
                            ),
                        }
                    ],
                    breaks_reviewed=True,
                )
                pair["backup"] = I.build(
                    backup,
                    {"value": cc},
                    retrieved_between=_retrieved("nomis_claimant.csv"),
                    as_of=ctx.as_of,
                    gates_cfg=ctx.gates,
                )
            out["economy"] = pair
        le = _fingertips_obs(gss)
        if le:
            spec = I.Spec(
                id=f"uk_life_expectancy_{gss.lower()}",
                role="main",
                name=f"Life expectancy at birth, men and women, {la['name']}",
                short_title="Life expectancy at birth",
                unit="years",
                unit_short="years",
                worse_when="lower",
                change_rule="points",
                frequency="A",
                window_months=12,
                area_name=area,
                area_scope="city",
                publisher="Office for Health Improvement and Disparities (Fingertips)",
                links=[
                    fingertips_url(),
                    "https://fingertips.phe.org.uk/search/life%20expectancy#page/4/ati/502",
                ],
                license_id="ogl-v3",
                license_note=(
                    "OHID's Public Health Outcomes Framework data are listed on data.gov.uk "
                    "under the Open Government Licence."
                ),
                construction=(
                    f"Fingertips indicator {c['fingertips_life_expectancy']}, single-year "
                    "values, men and women as two components; the yearly change is their mean."
                ),
                caveats=(
                    "Single-year values for one area move with chance as well as with health. "
                    "The newest year rests on provisional deaths and population figures."
                ),
                release_lag_months=12,
                breaks_reviewed=True,
            )
            out["health"] = {
                "main": I.build(
                    spec,
                    le,
                    retrieved_between=_retrieved("fingertips_life_expectancy.csv"),
                    as_of=ctx.as_of,
                    gates_cfg=ctx.gates,
                )
            }
        if out:
            cities[city.id] = out
    return {"cities": cities, "areas": areas}


def check_targets(docs: dict[str, dict]) -> list[dict]:
    """Nomis: one area, one date; Fingertips: the single-indicator download for the area."""
    out = []
    for rel, doc in sorted(docs.items()):
        for block, where in ((doc, ""), (doc.get("backup") or {}, "/backup")):
            if not block or not block["indicator"]["id"].startswith("uk_"):
                continue
            iid = block["indicator"]["id"]
            gss = iid.rsplit("_", 1)[1].upper()
            for ci, comp in enumerate(block["components"]):
                for vi, v in enumerate(comp["values"]):
                    t = {
                        "file": rel,
                        "pointer": f"{where}/components/{ci}/values/{vi}/value",
                        "value": v["value"],
                        "label": f"{iid} {comp['id']} {v['period']}",
                        "gss": gss,
                        "period_end": v["period_end"],
                        "component": comp["id"],
                    }
                    if "_aps_" in iid or "_claimant_" in iid:
                        ds = cfg()["aps_dataset"] if "_aps_" in iid else cfg()["claimant_dataset"]
                        extra = (
                            f"&variable={cfg()['aps_variable']}&measures=20599"
                            if "_aps_" in iid
                            else "&gender=0&age=0&measure=2&measures=20100"
                        )
                        t |= {
                            "url": (
                                f"{cfg()['nomis']}/{ds}.data.csv?geography={gss}"
                                f"&date={v['period_end'][:7]}{extra}"
                                "&select=date,geography_code,obs_value"
                            ),
                            "extract": "nomis_single",
                        }
                    else:
                        t |= {
                            "url": (
                                f"{cfg()['fingertips']}/all_data/csv/by_indicator_id?indicator_ids="
                                f"{cfg()['fingertips_life_expectancy']}"
                                f"&child_area_type_id={cfg()['fingertips_area_type']}"
                            ),
                            "extract": "fingertips",
                        }
                    out.append(t)
    return out


def extract(kind: str, body: bytes, target: dict) -> float | None:
    reader = csv.DictReader(io.StringIO(body.decode("utf-8-sig")))
    if kind == "nomis_single":
        columns(reader, ("GEOGRAPHY_CODE", "DATE", "OBS_VALUE"), "a Nomis table")
        for r in reader:
            if r["GEOGRAPHY_CODE"] == target["gss"] and r["DATE"] == target["period_end"][:7]:
                return number(r["OBS_VALUE"])
        return None
    year = target["period_end"][:4]
    needed = ("Area Code", "Category", "Time period range", "Time period", "Sex", "Value")
    columns(reader, needed, "a Fingertips table")
    for r in reader:
        if (
            r["Area Code"] == target["gss"]
            and not r["Category"]
            and r["Time period range"] == "1y"
            and r["Time period"].strip() == year
            and r["Sex"].lower() == target["component"]
        ):
            return number(r["Value"])
    return None
