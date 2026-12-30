"""Other countries: Eurostat city statistics (the Urban Audit), annual, by city.

One adapter for every city Eurostat covers: unemployment, air pollution, road deaths, early
school leavers, rents and violent deaths, as each city reports them. Values are sparse: cities
report in different years, so many series are short or stop years ago, and the gate says so.
"""

from __future__ import annotations

import json
from functools import cache

from ... import config
from ...gazetteer import slug
from .. import indicator as I
from .. import snapshot
from ..context import Ctx
from . import number

ID = "eurostat"
NAME = "Eurostat city statistics"


@cache
def cfg() -> dict:
    return config.load("official/eurostat")


def url(dataset: str) -> str:
    return f"{cfg()['api']}/{dataset}?format=JSON&lang=EN"


def fetch() -> int:
    fails = 0
    for ds in cfg()["datasets"]:
        fails += not snapshot.fetch(ID, f"{ds}.json", url(ds), timeout=300)
    return fails


@cache
def dataset(ds: str) -> dict:
    return json.loads(snapshot.read(ID, f"{ds}.json"))


@cache
def city_labels() -> dict[str, str]:
    lab = dataset("urb_clma")["dimension"]["cities"]["category"]["label"]
    return {k: v for k, v in lab.items() if len(k) == 6 and k.endswith("C")}


def match(city) -> tuple[str, str] | None:
    """(Eurostat city code, label) or None."""
    c = cfg()
    if city.id in c["skip"]:
        return None
    labels = city_labels()
    if city.id in c["aliases"]:
        code = c["aliases"][city.id]
        return code, labels[code]
    pre = c["country_codes"].get(city.country_code, city.country_code)
    s = slug(city.name)
    hits = [
        (k, v)
        for k, v in labels.items()
        if k[:2] == pre and (slug(v) == s or slug(v).startswith(s + "-"))
    ]
    return hits[0] if len(hits) == 1 else None


def series(ds: str, indic: str, city_code: str) -> list[tuple[str, float, str]]:
    """[(year, value, status flag)] for one indicator and city, in year order."""
    d = dataset(ds)
    ids, size = d["id"], d["size"]
    pos = {k: d["dimension"][k]["category"]["index"] for k in ids}
    if indic not in pos["indic_ur"] or city_code not in pos["cities"]:
        return []
    years = sorted(pos["time"], key=pos["time"].get)
    out = []
    for y in years:
        idx = 0
        for k, n in zip(ids, size, strict=True):
            code = {"freq": next(iter(pos["freq"])), "indic_ur": indic}.get(k)
            code = {"cities": city_code, "time": y}.get(k, code)
            idx = idx * n + pos[k][code]
        v = d["value"].get(str(idx))
        if v is None:
            continue
        out.append((y, float(v), (d.get("status") or {}).get(str(idx), "")))
    return out


def _label(ds: str, code: str) -> str:
    return dataset(ds)["dimension"]["indic_ur"]["category"]["label"][code]


def build(ctx: Ctx) -> dict:
    c = cfg()
    cities: dict[str, dict] = {}
    areas: dict[str, dict] = {}
    for city in ctx.cities:
        if city.id in ctx.study_ids:
            continue
        pre = c["country_codes"].get(city.country_code, city.country_code)
        if not any(k[:2] == pre for k in city_labels()):
            continue
        m = match(city)
        areas[city.id] = {"match": m}
        if m is None:
            continue
        code, label = m
        greater = "(greater city)" in label
        place = label.replace(" (greater city)", "")
        out: dict[str, dict] = {}
        for spec in c["indicators"]:
            rows = series(spec["dataset"], spec["code"], code)
            if not rows:
                continue
            found = {
                b["start"]: b["note"]
                for b in c.get("breaks") or []
                if b["city"] == city.id and b["code"] == spec["code"]
            }
            obs = [
                I.Obs(
                    period=y,
                    period_end=f"{y}-12-31",
                    value=v,
                    provisional="p" in flag,
                    brk="b" in flag or y in found,
                )
                for y, v, flag in rows
            ]
            breaks = [
                {"start": y, "end": None, "kind": "series", "note": "Eurostat flags a break here."}
                for y, _, flag in rows
                if "b" in flag
            ] + [
                {"start": y, "end": None, "kind": "definition", "note": " ".join(note.split())}
                for y, note in sorted(found.items())
            ]
            s = I.Spec(
                id=f"eu_{spec['code'].lower()}_{code.lower()}",
                role=spec["role"],
                name=f"{_label(spec['dataset'], spec['code'])}, {label}",
                short_title=spec["short_title"],
                unit=spec["unit"],
                unit_short=spec["unit_short"],
                worse_when=spec["worse_when"],
                change_rule=spec["change_rule"],
                frequency="A",
                window_months=12,
                area_name=f"{place} ({'greater city' if greater else 'city'}, Eurostat {code})",
                area_scope="wider" if greater else "city",
                publisher="Eurostat (city statistics, reported by national statistical offices)",
                links=[
                    url(spec["dataset"]),
                    f"https://ec.europa.eu/eurostat/databrowser/view/{spec['dataset']}/default/table",
                ],
                license_id="eurostat-reuse",
                license_note="Eurostat data may be reused with Eurostat named as the source.",
                construction=(
                    f"Eurostat dataset {spec['dataset']}, indicator {spec['code']}, city "
                    f"{code}, used as published."
                ),
                caveats=(
                    "Cities report in different years and some years are missing. "
                    + (
                        "Eurostat's 'greater city' is wider than the city itself. "
                        if greater
                        else ""
                    )
                    + "Definitions are harmonized across countries but collection differs."
                ),
                release_lag_months=float(c["release_lag_months"]),
                breaks=breaks,
                breaks_reviewed=True,
            )
            body = I.build(
                s,
                {"value": obs},
                retrieved_between=snapshot.retrieved_dates(ID, [f"{spec['dataset']}.json"]),
                as_of=ctx.as_of,
                gates_cfg=ctx.gates,
            )
            slot = out.setdefault(spec["issue"], {})
            slot[spec["role"]] = body
        for issue, slot in list(out.items()):
            if "main" not in slot:  # a backup alone becomes the main series
                b = slot.pop("backup")
                b["indicator"]["role"] = "main"
                slot["main"] = b
            if "backup" in slot:
                slot["backup"] = slot["backup"]
            out[issue] = {"main": slot["main"], "backup": slot.get("backup")}
        if out:
            cities[city.id] = out
    return {"cities": cities, "areas": areas}


# ------------------------------------------------------------------ source check
def check_targets(docs: dict[str, dict]) -> list[dict]:
    """One indicator for one city through Eurostat's filtered query."""
    out = []
    for rel, doc in sorted(docs.items()):
        for block, where in ((doc, ""), (doc.get("backup") or {}, "/backup")):
            if not block or not block["indicator"]["id"].startswith("eu_"):
                continue
            _, indic, city = block["indicator"]["id"].split("_")
            ds = block["indicator"]["construction"].split("dataset ")[1].split(",")[0]
            for ci, comp in enumerate(block["components"]):
                for vi, v in enumerate(comp["values"]):
                    out.append(
                        {
                            "file": rel,
                            "pointer": f"{where}/components/{ci}/values/{vi}/value",
                            "value": v["value"],
                            "label": f"{indic.upper()} {city.upper()} {v['period']}",
                            "url": (
                                f"{cfg()['api']}/{ds}?format=JSON&lang=EN"
                                f"&indic_ur={indic.upper()}&cities={city.upper()}&time={v['period']}"
                            ),
                            "extract": "eurostat_single",
                        }
                    )
    return out


def extract(kind: str, body: bytes, target: dict) -> float | None:
    d = json.loads(body)
    vals = list((d.get("value") or {}).values())
    return number(vals[0]) if len(vals) == 1 else None
