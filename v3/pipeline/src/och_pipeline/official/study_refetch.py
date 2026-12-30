"""Study series fetched again from an open publisher (Thread 4, licenses follow-up).

Some study series came from a page whose reuse terms do not let this site show them. Where an
open publisher has the same figures, ``config/official/study_refetch.yml`` names it. ``fetch()``
stores the answers under ``inputs/official/study_refetch/``; ``rows()`` hands the study build the
refetched values in the study's own row shape. The series definition (name, unit, window, change
rule, breaks) stays the study's. Kinds:

- ``bls``: a BLS series through the BLS API.
- ``hkpf_figures``: a count from the Hong Kong Police Force's "Police in Figures / Crimes" JSON,
  found through its DATA.GOV.HK catalogue entry.
- ``hkdse``: a row of HKEAA's HKDSE results statistics table, one DATA.GOV.HK dataset a year.
- the kinds in ``study_live`` (live sources the monthly refresh asks, so a study series keeps
  extending after the study froze it).

``from`` (optional) keeps the study's own values before that period and takes the open copy's
from it on, for a series the study joined from an older file and the live file. A copy is
used only where it ``matches()`` the study's values (see ``comparison``).
"""

from __future__ import annotations

import csv
import io
import json
import os
from functools import cache

from .. import config
from . import licenses, snapshot, study_live

ID = "study_refetch"


@cache
def cfg() -> dict:
    return config.load("official/study_refetch")


def _windows(first: int, last: int, width: int = 10) -> list[tuple[int, int]]:
    out, y = [], first
    while y <= last:
        out.append((y, min(y + width - 1, last)))
        y += width
    return out


def _resource(catalogue_key: str, suffix: str) -> str | None:
    """The URL of the catalogue entry's resource whose URL ends with ``suffix``."""
    if not snapshot.has(ID, catalogue_key):
        return None
    doc = json.loads(snapshot.read(ID, catalogue_key))
    if not doc.get("success"):
        return None
    for r in doc["result"]["resources"]:
        if r["url"].endswith(suffix):
            return r["url"].replace("http://", "https://", 1)
    return None


def fetch() -> int:
    from .context import Ctx

    last = int(Ctx.load().as_of[:4])
    c = cfg()
    fails = 0
    done: set[str] = set()
    for series_id, spec in c["series"].items():
        kind = spec["kind"]
        if kind == "bls":
            for y0, y1 in _windows(int(spec["first_year"]), last):
                body = {"seriesid": [spec["bls_series"]], "startyear": str(y0), "endyear": str(y1)}
                fails += not snapshot.fetch(
                    ID,
                    f"{series_id}_{y0}-{y1}.json",
                    c["bls_api"],
                    data=json.dumps(body).encode(),
                    headers={"Content-Type": "application/json"},
                    secret_json={"registrationkey": os.environ.get("BLS_API_KEY", "")},
                    accept=bls_succeeded,
                )
        elif kind == "hkpf_figures":
            if spec["dataset"] in done:
                continue
            done.add(spec["dataset"])
            cat = f"{spec['dataset']}.catalogue.json"
            fails += not snapshot.fetch(ID, cat, c["ckan_api"] + spec["dataset"])
            url = _resource(cat, ".json")
            fails += url is None or not snapshot.fetch(ID, f"{spec['dataset']}.json", url)
        elif kind == "hkdse":
            for year in range(int(spec["first_year"]), last + 1):
                ds = spec["dataset"].format(year=year)
                cat = f"{ds}.catalogue.json"
                snapshot.fetch(ID, cat, c["ckan_api"] + ds)  # a year not yet published fails
                url = _resource(cat, spec["resource_suffix"])
                if url is not None:
                    fails += not snapshot.fetch(ID, f"{ds}.{spec['resource_suffix']}", url)
        elif kind in study_live.KINDS:
            fails += study_live.KINDS[kind]["fetch"](series_id, spec)
        else:
            raise ValueError(f"unknown refetch kind {kind}")
    return fails


def bls_succeeded(body: bytes) -> bool:
    """BLS answers 200 with REQUEST_NOT_PROCESSED when its daily limit is reached."""
    try:
        return json.loads(body).get("status") == "REQUEST_SUCCEEDED"
    except ValueError:
        return False


def keys(series_id: str) -> list[str]:
    spec = cfg()["series"][series_id]
    idx = snapshot.index(ID)
    if spec["kind"] == "bls":
        return sorted(k for k in idx if k.startswith(f"{series_id}_"))
    if spec["kind"] == "hkpf_figures":
        return sorted(k for k in idx if k.startswith(spec["dataset"]))
    if spec["kind"] in study_live.KINDS:
        return [k for k in study_live.KINDS[spec["kind"]]["keys"](series_id, spec) if k in idx]
    stem = spec["dataset"].split("{year}")[0]
    return sorted(k for k in idx if k.startswith(stem))


def _bls(series_id: str, spec: dict) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for key in keys(series_id):
        if not snapshot.has(ID, key):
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
                prov = any(f.get("code") == "P" for f in d.get("footnotes") or [] if f)
                month = f"{d['year']}-{d['period'][1:]}"
                out[month] = {"value": float(d["value"]), "provisional": prov}
    return out


def _hkpf(spec: dict) -> dict[str, dict]:
    key = f"{spec['dataset']}.json"
    if not snapshot.has(ID, key):
        return {}
    doc = json.loads(snapshot.read(ID, key).decode("utf-8-sig"))
    out = {}
    for year, items in doc.items():
        for item in items.values():
            if item.get("Sub-cat EN") == spec["sub_category"] and not item.get("Item EN"):
                out[year] = {"value": float(item["Count"].replace(" ", "")), "provisional": False}
    return out


def _hkdse(spec: dict) -> dict[str, dict]:
    out = {}
    stem = spec["dataset"].split("{year}")[0]
    for key in snapshot.index(ID):
        if not (key.startswith(stem) and key.endswith(spec["resource_suffix"])):
            continue
        if not snapshot.has(ID, key):
            continue
        year = key[len(stem) : len(stem) + 4]
        text = snapshot.read(ID, key).decode("utf-8-sig")
        for row in csv.DictReader(io.StringIO(text)):
            desc = (row.get("Description") or "").strip()
            if desc in spec["rows"] and (row.get("Type") or "").strip() == "Percentage":
                value = float(row[spec["column"]].strip().rstrip("%"))
                out[year] = {"value": value, "provisional": False}
                break
        else:
            raise ValueError(f"{key}: no {spec['rows']} percentage row")
    return out


@cache
def values(series_id: str) -> dict[str, dict]:
    """Period -> {value, provisional} from the stored answers, or {} when none are stored."""
    spec = cfg()["series"][series_id]
    kind = spec["kind"]
    if kind in study_live.KINDS:
        return dict(sorted(study_live.KINDS[kind]["values"](series_id, spec).items()))
    got = (
        _bls(series_id, spec)
        if kind == "bls"
        else _hkpf(spec)
        if kind == "hkpf_figures"
        else _hkdse(spec)
    )
    return dict(sorted(got.items()))


@cache
def active(series_id: str) -> bool:
    """The open copy is stored and matches the study where both hold a settled value."""
    if series_id not in cfg()["series"] or not values(series_id):
        return False
    from ..study import load

    return matches(series_id, load.series_rows(series_id))


def matches(series_id: str, study_rows: list[dict]) -> bool:
    c = comparison(series_id, study_rows)
    return bool(c["compared"]) and not c["different"]


def _end(template: dict, period: str) -> tuple[int, str]:
    """(month index the value is matched on, period end date), by the study's own rules."""
    from ..periods import month_end_date, month_index

    if template["frequency"] == "M":
        end = month_index(period)
        return end, month_end_date(end)
    if template["frequency"] == "Q":
        end = month_index(f"{period[:4]}-{int(period[-1]) * 3:02d}")
        return end, month_end_date(end)
    year_end = month_index(f"{period[:4]}-12")
    if template["category"] == "education":  # matched to the school year (study Appendix C)
        end = month_index(f"{period[:4]}-08")
        return end, month_end_date(end)
    return year_end, month_end_date(year_end)


def _study_shown(series_id: str) -> bool:
    """The study's own source for this series lets its values be republished."""
    rec = config.load("official/study_licenses")["series"].get(series_id) or {}
    lic, _ = licenses.block(rec.get("license"))
    return licenses.allows_republishing(lic)


def rows(series_id: str, study_rows: list[dict]) -> list[dict]:
    """The refetched values as study rows. Break flags are kept for periods the study flagged."""
    template = study_rows[0]
    flags = {r["period"]: (r["break_flag"], r["break_note"]) for r in study_rows}
    start = cfg()["series"][series_id].get("from")
    live = {p: v for p, v in values(series_id).items() if not (start and p < start)}
    # The study's own values where the open copy has none (before ``from``, and months a
    # rolling file such as the Met's last 24 months no longer holds), but only where the
    # study's own source lets them be shown. Where the copy replaced a source whose terms do
    # not (the Hong Kong police and HKEAA pages), the years the copy lacks stay out.
    out = [r for r in study_rows if r["period"] not in live] if _study_shown(series_id) else []
    for period, v in live.items():
        end, end_date = _end(template, period)
        flag, note = flags.get(period, (0, ""))
        out.append(
            {
                **template,
                "period": period,
                "period_end_date": end_date,
                "end": end,
                "value": v["value"],
                "break_flag": flag,
                "break_note": note,
                "provisional": int(v["provisional"]),
            }
        )
    return sorted(out, key=lambda r: (r["component"], r["end"]))


def comparison(series_id: str, study_rows: list[dict]) -> dict:
    """How the refetched values compare with the study's, period by period.

    Periods before ``from`` are the study's own and are not compared. A publisher that revises
    its newest figures (provisional death counts, amended crash reports) names how many of the
    study's newest periods it may still revise in ``revises_months``: a change there is a
    revision (``revised``), not a difference. So is a change to a period the study marked
    provisional. A publisher that amends old records one by one
    (police crash reports) names the largest share a settled value may move in ``tolerance``;
    a change within it is also a revision. Any other change is ``different``, and the copy is
    not used."""
    spec = cfg()["series"][series_id]
    start = spec.get("from")
    new = {p: v for p, v in values(series_id).items() if not (start and p < start)}
    old = {r["period"]: r["value"] for r in study_rows if not (start and r["period"] < start)}
    both = sorted(set(new) & set(old))
    recent = (
        set(sorted(old)[-int(spec.get("revises_months", 0)) :])
        if spec.get("revises_months")
        else set()
    )
    # A period the study itself marked provisional is still the publisher's to revise.
    recent |= {
        r["period"]
        for r in study_rows
        if int(r.get("provisional") or 0) and not (start and r["period"] < start)
    }
    tol = float(spec.get("tolerance", 0))
    changed = [p for p in both if abs(new[p]["value"] - old[p]) > 1e-9]
    revised = [
        p for p in changed if p in recent or abs(new[p]["value"] - old[p]) <= tol * abs(old[p])
    ]
    differ = [p for p in changed if p not in revised]
    return {
        "compared": len(both),
        "equal": len(both) - len(changed),
        "revised": revised,
        "different": differ,
        "only_in_refetch": sorted(set(new) - set(old)),
        "only_in_study": sorted(set(old) - set(new)),
    }


def _links(series_id: str, spec: dict) -> list[str]:
    c = cfg()
    if spec["kind"] == "bls":
        sid = spec["bls_series"]
        return [f"https://data.bls.gov/timeseries/{sid}", c["bls_api"] + sid]
    if spec["kind"] == "hkpf_figures":
        ds = spec["dataset"]
        return [
            f"https://data.gov.hk/en-data/dataset/{ds}",
            _resource(f"{ds}.catalogue.json", ".json"),
        ]
    if spec["kind"] in study_live.KINDS:
        return study_live.KINDS[spec["kind"]]["links"](spec)
    years = sorted(values(series_id))
    ds = [spec["dataset"].format(year=y) for y in years]
    return [f"https://data.gov.hk/en-data/dataset/{d}" for d in ds]


def _plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def source(series_id: str, study_rows: list[dict]) -> dict:
    """License, attribution, publisher, links, note and revision record for a refetched series."""
    spec = cfg()["series"][series_id]
    lic, attribution = licenses.block(spec["license"])
    c = comparison(series_id, study_rows)
    first, last = snapshot.retrieved_dates(ID, keys(series_id))
    unit = "month" if study_rows[0]["frequency"] == "M" else "year"
    parts = [
        f"Refetched from an open copy. {c['equal']} of {_plural(c['compared'], unit, unit + 's')} "
        f"equal the study's values"
    ]
    if c["different"]:
        parts.append(f"{len(c['different'])} differ ({', '.join(c['different'][:6])})")
    if c.get("revised"):
        parts.append(
            f"{_plural(len(c['revised']), unit, unit + 's')} the publisher has since revised "
            f"({', '.join(c['revised'][:6])})"
        )
    if c["only_in_refetch"]:
        parts.append(f"{_plural(len(c['only_in_refetch']), unit, unit + 's')} added")
    if c["only_in_study"]:
        parts.append(
            f"{_plural(len(c['only_in_study']), unit, unit + 's')} the open copy lacks are left out"
        )
    return {
        "license": lic,
        "attribution": spec.get("attribution") or attribution,
        "publisher": spec["publisher"],
        "links": [x for x in _links(series_id, spec) if x],
        "retrieved_between": [first, last],
        "note": f"Fetched again from {spec['why']}.",
        "revision": {"retrieved_between": [first, last], "note": "; ".join(parts) + "."},
        "comparison": c,
    }
