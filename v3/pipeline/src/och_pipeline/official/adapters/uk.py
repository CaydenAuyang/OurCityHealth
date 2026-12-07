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
from .. import snapshot
from ..context import Ctx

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


def build(ctx: Ctx) -> dict:
    """Filled in once the first download has been read."""
    return {"cities": {}, "areas": {}}


def check_targets(docs: dict[str, dict]) -> list[dict]:
    return []


def extract(kind: str, body: bytes, target: dict) -> float | None:
    return None
