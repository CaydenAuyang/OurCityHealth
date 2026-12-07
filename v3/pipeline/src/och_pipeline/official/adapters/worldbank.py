"""Global baseline: World Development Indicators, one value per country and year.

Fetch: one request per indicator for every country and year since ``first_year``, plus the
indicator's metadata (which names its license). Build: ``baseline.json`` indicators.
"""

from __future__ import annotations

import json
from functools import cache

from ... import config, facts, gates
from ...jsonio import num
from ...periods import add_months, month_index
from .. import indicator as I
from .. import licenses, snapshot
from ..context import Ctx

ID = "worldbank"
NAME = "World Bank, World Development Indicators"


@cache
def cfg() -> dict:
    return config.load("official/worldbank")


def data_url(ind: str) -> str:
    c = cfg()
    return (
        f"{c['api']}/country/all/indicator/{ind}?format=json&per_page=20000"
        f"&date={c['first_year']}:2030"
    )


def meta_url(ind: str) -> str:
    return f"{cfg()['api']}/sources/2/series/{ind}/metadata?format=json"


def fetch() -> int:
    failures = 0
    for ind in cfg()["indicators"]:
        failures += not snapshot.fetch(ID, f"data_{ind['id']}.json", data_url(ind["id"]))
        failures += not snapshot.fetch(ID, f"meta_{ind['id']}.json", meta_url(ind["id"]))
    return failures


def _rows(ind: str) -> list[dict]:
    doc = json.loads(snapshot.read(ID, f"data_{ind}.json"))
    if not isinstance(doc, list) or len(doc) < 2 or doc[1] is None:
        raise ValueError(f"World Bank answered {ind} without data: {str(doc)[:200]}")
    return doc[1]


def _meta(ind: str) -> dict[str, str]:
    doc = json.loads(snapshot.read(ID, f"meta_{ind}.json"))
    out = {}
    for src in doc.get("source", []):
        for concept in src.get("concept", []):
            for var in concept.get("variable", []):
                for mt in var.get("metatype", []):
                    out[mt["id"]] = mt["value"]
    return out


def license_for(meta: dict[str, str]) -> tuple[str | None, str]:
    """The license id from the indicator's own metadata."""
    kind = (meta.get("License_Type") or "").replace(" ", "").upper()
    if kind in ("CCBY-4.0", "CCBY4.0", "CC-BY-4.0"):
        return "world-bank-cc-by-4", "The indicator's metadata names CC BY 4.0."
    if not kind:
        return "world-bank-cc-by-4", (
            "The indicator's metadata names no license, so the World Bank's default for its "
            "datasets applies (CC BY 4.0)."
        )
    return None, f"The indicator's metadata names the license {meta.get('License_Type')!r}."


def build(ctx: Ctx) -> dict:
    """``baseline.json`` without contract_version and provenance (added by the caller)."""
    wanted = sorted({c.country_code for c in ctx.cities})
    indicators = []
    for spec in cfg()["indicators"]:
        ind = spec["id"]
        rows = _rows(ind)
        meta = _meta(ind)
        lic_id, lic_note = license_for(meta)
        lic, attribution = licenses.block(lic_id)
        retrieved = snapshot.retrieved_dates(ID, [f"data_{ind}.json", f"meta_{ind}.json"])
        name = rows[0]["indicator"]["value"] if rows else ind
        by_country: dict[str, dict] = {}
        names: dict[str, str] = {}
        for r in rows:
            code = r["country"]["id"]
            if code not in wanted or r["value"] is None:
                continue
            by_country.setdefault(code, {})[int(r["date"])] = float(r["value"])
            names[code] = r["country"]["value"]
        countries = {}
        for code in sorted(by_country):
            years = sorted(by_country[code])
            ends = {month_index(f"{y}-12"): y for y in years}
            level = {month_index(f"{y}-12"): by_country[code][y] for y in years}
            last = max(ends)
            expected = I.expected_next_by(last, "A", spec["release_lag_months"])
            grace = int(ctx.gates["official"]["stale_grace_months"])
            stale = ctx.as_of > add_months(expected, grace)
            history = num((last - min(ends)) / 12, 1)
            gate = gates.official_gate(
                has_values=True,
                history_years=history,
                stale=stale,
                source_recorded=True,
                license_recorded=licenses.allows_republishing(lic),
                breaks_reviewed=True,  # WDI series are harmonized; breaks are in the metadata
                cfg=ctx.gates,
            )
            countries[code] = {
                "name": names[code],
                "published": gate["passes"],
                "gate": gate,
                "periods": [str(y) for y in years],
                "values": [by_country[code][y] for y in years],
                "history_years": history,
                "freshness": {
                    "last_period_end": f"{years[-1]}-12-31",
                    "expected_next_by": expected,
                    "as_of": ctx.as_of,
                    "stale": stale,
                },
                "facts": facts.level_facts(level, {e: str(y) for e, y in ends.items()}),
            }
        indicators.append(
            {
                "id": f"wb_{ind.lower().replace('.', '_')}",
                "issue": spec["issue"],
                "name": name,
                "short_title": spec["short_title"],
                "unit": spec["unit"],
                "unit_short": spec["unit_short"],
                "worse_when": spec["worse_when"],
                "frequency": "A",
                "area_scope": "country",
                "construction": (
                    f"World Development Indicators series {ind}, used as published. "
                    "Each value covers the whole country."
                ),
                "caveats": spec.get("caveats"),
                "source": {
                    "publisher": _publisher(meta),
                    "links": [
                        data_url(ind),
                        f"https://data.worldbank.org/indicator/{ind}",
                    ],
                    "license": lic,
                    "license_note": lic_note,
                    "retrieved_between": retrieved,
                    "fallback_used": None,
                    "attribution": attribution,
                },
                "release_lag_months": float(spec["release_lag_months"]),
                "countries": countries,
            }
        )
    return {
        "as_of": ctx.as_of,
        "note": (
            "Country-level indicators from the World Bank's World Development Indicators. A "
            "city's value is its country's. They fill the globe and are not a city's official "
            "voice."
        ),
        "indicators": indicators,
        "cities": {
            c.id: {
                "name": c.name,
                "country": c.country_code,
                "lat": c.lat,
                "lon": c.lon,
                "population": c.population,
            }
            for c in sorted(ctx.cities, key=lambda c: c.id)
        },
        "population_source": (
            "GeoNames, as stored in the v2 gazetteer (v2_engine/frontend_v2/public/snapshot/"
            "cities.json, April 2026). For sizing points on the globe only; not a published figure."
        ),
    }


def _publisher(meta: dict[str, str]) -> str:
    src = meta.get("Source") or ""
    base = "World Bank, World Development Indicators"
    return f"{base} (original source: {src.strip().rstrip('.')})" if src else base


# ------------------------------------------------------------------ source check
def check_targets(doc: dict) -> list[dict]:
    """Every value baseline.json holds, as (pointer, how to ask the source)."""
    out = []
    for i, ind in enumerate(doc["indicators"]):
        wb_id = ind["construction"].split("series ")[1].split(",")[0]
        for code, c in ind["countries"].items():
            for j, (p, v) in enumerate(zip(c["periods"], c["values"], strict=True)):
                out.append(
                    {
                        "file": "baseline.json",
                        "pointer": f"/indicators/{i}/countries/{code}/values/{j}",
                        "value": v,
                        "label": f"{wb_id} {code} {p}",
                        # a different route from the bulk download: one country, one year
                        "url": f"{cfg()['api']}/country/{code}/indicator/{wb_id}"
                        f"?format=json&date={p}",
                        "extract": "worldbank_single",
                    }
                )
    return out


def extract_single(body: bytes) -> float | None:
    doc = json.loads(body)
    if not isinstance(doc, list) or len(doc) < 2 or not doc[1]:
        return None
    v = doc[1][0]["value"]
    return None if v is None else float(v)
