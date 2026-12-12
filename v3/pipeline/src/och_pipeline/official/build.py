"""Official data at scale inside ``och_pipeline build``.

Runs every adapter's build step on the stored snapshots and returns what the main build adds to
``v3/data/``: ``baseline.json``, official files for the cities the study did not cover, their
rows in ``cities.json`` and their entries in ``status.json``. An adapter with no snapshots yet
adds nothing.
"""

from __future__ import annotations

import hashlib

from . import names as city_names
from .adapters import ORDER, load
from .context import Ctx

PROVENANCE_NOTE = (
    "Built by the v3 pipeline from official sources downloaded by its {name} adapter. The raw "
    "downloads are stored unchanged under v3/pipeline/inputs/official/{id}/."
)


def _provenance(mod) -> dict:
    return {
        "basis": "pipeline",
        "note": PROVENANCE_NOTE.format(name=mod.NAME, id=mod.ID),
        "inputs": [f"inputs/official/{mod.ID}/SNAPSHOTS.json"],
    }


def _safe_build(mod, ctx: Ctx):
    try:
        return mod.build(ctx)
    except FileNotFoundError as e:
        print(f"official/{mod.ID}: no snapshots yet ({e})")
        return None


def snapshot_hashes() -> dict[str, str]:
    from . import snapshot

    out = {}
    for name in [*ORDER, "study_refetch"]:
        path = snapshot.folder(name) / "SNAPSHOTS.json"
        if path.exists():
            out[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return out


def country_names() -> dict[str, str]:
    """Country names as the World Bank writes them, for cities.json."""
    from .adapters import worldbank

    names: dict[str, str] = {}
    try:
        for spec in worldbank.cfg()["indicators"]:
            for r in worldbank._rows(spec["id"]):
                names.setdefault(r["country"]["id"], r["country"]["value"])
    except FileNotFoundError:
        pass
    return names


EMPTY_VOICE = {"published": False, "issues_published": [], "issues_with_data": [], "area": None}


def city_row(city, country_names: dict[str, str], official_docs: dict[str, dict]) -> dict:
    """The cities.json row of a city the pipeline built (not the study), from its official
    files. News, search and alignment start empty; the steps that build them fill them in. A
    city with no official files (one that has a page for its news alone) gets the same row."""
    name = city_names.english(city)
    official = dict(EMPTY_VOICE)
    if official_docs:
        official = {
            "published": any(d["published"] for d in official_docs.values()),
            "issues_published": [k for k, d in official_docs.items() if d["published"]],
            "issues_with_data": [k for k, d in official_docs.items() if d["components"]],
            "area": (
                f"Official statistics for {name}. Each indicator states the exact area it covers."
            ),
        }
    return {
        "id": city.id,
        "name": name,
        "name_long": name,
        "name_local": city_names.local(city),
        "country": {
            "code": city.country_code,
            "name": country_names.get(city.country_code, city.country_code),
        },
        "coordinates": {
            "lat": city.lat,
            "lon": city.lon,
            "source": "GeoNames, as held in the v2 gazetteer",
        },
        "boundary_source": None,
        "basis": "pipeline",
        "study_name": None,
        "voices": {
            "official": official,
            "news": dict(EMPTY_VOICE),
            "search": dict(EMPTY_VOICE),
            "alignment": {"published": False},
        },
    }


def build_all(contract_version: str) -> dict:
    ctx = Ctx.load()
    out: dict = {"docs": {}, "rows": [], "status": {}, "areas": {}}
    wb = load("worldbank")
    base = _safe_build(wb, ctx)
    if base is not None:
        out["docs"]["baseline.json"] = {
            "contract_version": contract_version,
            **base,
            "provenance": _provenance(wb),
        }
    # official files: the first adapter (in ORDER) that covers a city and issue wins
    chosen: dict[str, dict[str, tuple]] = {}
    for name in ORDER[1:]:
        mod = load(name)
        res = _safe_build(mod, ctx)
        if res is None:
            continue
        out["areas"][name] = res["areas"]
        for cid, issues in res["cities"].items():
            for issue, pair in issues.items():
                chosen.setdefault(cid, {}).setdefault(issue, (mod, pair))
    names = country_names()
    by_id = {c.id: c for c in ctx.cities}
    for cid in sorted(chosen):
        city = by_id[cid]
        docs = {}
        for issue in ctx.official_issues():
            if issue not in chosen[cid]:
                continue
            mod, pair = chosen[cid][issue]
            main = dict(pair["main"])
            gate = main.pop("gate")
            backup = pair.get("backup")
            docs[issue] = {
                "contract_version": contract_version,
                "city": cid,
                "issue": issue,
                "issue_name": ctx.issue_name(issue),
                "voice": "official",
                "published": gate["passes"],
                "gate": gate,
                **main,
                "backup": backup,
                "provenance": _provenance(mod),
            }
            out["docs"][f"official/{cid}/{issue}.json"] = docs[issue]
        out["status"][cid] = {
            "official": {
                k: {
                    "indicator": d["indicator"]["id"],
                    "published": d["published"],
                    "failed_checks": [c["id"] for c in d["gate"]["checks"] if not c["passes"]],
                    "freshness": d["freshness"],
                }
                for k, d in docs.items()
            }
        }
        out["rows"].append(city_row(city, names, docs))
    return out
