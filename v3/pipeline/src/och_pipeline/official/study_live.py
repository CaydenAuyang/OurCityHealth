"""Live sources for the study cities' series, so the monthly refresh extends them (Thread 4).

The study froze its series at its run (October 2026 for most). Without a live source each one
goes past its expected update and hides. ``config/official/study_refetch.yml`` names, for each
series that has one, an open publisher that the refresh can ask every month. This module holds
the kinds that read those publishers; ``study_refetch`` stores the answers and hands the study
build the values. The study's series definition (name, unit, window, change rule, breaks) is
kept, and its construction is followed: the same file, field, filter and arithmetic.

A live copy is used only where it matches the study's own values over the months both hold,
apart from the newest months a publisher revises (``revises_months``). Where it does not
match, the series keeps the study's values and hides when they go stale: a different measure
is never spliced on.

Kinds:

- ``socrata``: a query to an open-data portal that runs Socrata (NYC Open Data, data.ny.gov,
  data.cdc.gov). ``reader`` names the study's arithmetic for that file.
"""

from __future__ import annotations

import calendar
import json
import urllib.parse

from . import snapshot

ID = "study_refetch"


# ------------------------------------------------------------------ socrata
def socrata_url(spec: dict, query: dict) -> str:
    return f"https://{spec['domain']}/resource/{query['dataset']}.json?" + urllib.parse.urlencode(
        query["params"]
    )


def socrata_fetch(series_id: str, spec: dict) -> int:
    fails = 0
    for i, q in enumerate(spec["queries"]):
        fails += not snapshot.fetch(ID, f"{series_id}.q{i}.json", socrata_url(spec, q), timeout=180)
    return fails


def socrata_keys(series_id: str, spec: dict) -> list[str]:
    return [f"{series_id}.q{i}.json" for i in range(len(spec["queries"]))]


def socrata_links(spec: dict) -> list[str]:
    ds = [q["dataset"] for q in spec["queries"]]
    return [f"https://{spec['domain']}/d/{d}" for d in ds] + [
        socrata_url(spec, q) for q in spec["queries"]
    ]


def _rows(series_id: str, i: int) -> list[dict] | None:
    key = f"{series_id}.q{i}.json"
    if not snapshot.has(ID, key):
        return None
    return json.loads(snapshot.read(ID, key))


def _retrieved_month(series_id: str, i: int) -> str:
    """The month the answer was fetched in: that month, and any later, is not complete."""
    return snapshot.index(ID)[f"{series_id}.q{i}.json"]["retrieved_utc"][:7]


def _days(month: str) -> int:
    return calendar.monthrange(int(month[:4]), int(month[5:7]))[1]


def _month_end(month: str) -> str:
    return f"{month}-{_days(month):02d}"


def _v(x: float) -> float:
    """The study stores values to six decimals."""
    return round(float(x), 6)


def read_dhs(series_id: str, spec: dict) -> dict[str, dict]:
    """DHS Daily Report: the mean of the daily shelter census in each month, used when more than
    half the month's days have a figure (the study's rule)."""
    rows = _rows(series_id, 0)
    if rows is None:
        return {}
    cut = _retrieved_month(series_id, 0)
    out = {}
    for r in rows:
        m = r["month"][:7]
        if m >= cut or float(r["n_days"]) <= 0.5 * _days(m):
            continue
        out[m] = {"value": _v(r["avg_individuals"]), "provisional": False}
    return out


def read_mta_otp(series_id: str, spec: dict) -> dict[str, dict]:
    """MTA subway terminal on-time performance: 100 times weekday on-time trips over weekday
    scheduled trips, summed over every line (day_type 1 is weekdays)."""
    rows = _rows(series_id, 0)
    if rows is None:
        return {}
    out = {}
    for r in rows:
        if r["day_type"] != "1":
            continue
        out[r["month"][:7]] = {
            "value": _v(100 * float(r["on_time_trips"]) / float(r["sched_trips"])),
            "provisional": False,
        }
    return out


def read_collisions(series_id: str, spec: dict) -> dict[str, dict]:
    """People injured plus people killed in police-reported crashes, by crash month. The month
    of the fetch is incomplete and left out; the two before it are provisional (the portal
    says reports are amended)."""
    rows = _rows(series_id, 0)
    if rows is None:
        return {}
    cut = _retrieved_month(series_id, 0)
    months = sorted(r["month"][:7] for r in rows if r["month"][:7] < cut)
    recent = set(months[-2:])
    out = {}
    for r in rows:
        m = r["month"][:7]
        if m >= cut:
            continue
        out[m] = {
            "value": _v(float(r["injured"]) + float(r["killed"])),
            "provisional": m in recent,
        }
    return out


def read_nypd_felony(series_id: str, spec: dict) -> dict[str, dict]:
    """Felony complaints by report month: the historic file through the end of its last year,
    then the current-year file (provisional) for months the historic file lacks."""
    hist, cur = _rows(series_id, 0), _rows(series_id, 1)
    if hist is None or cur is None:
        return {}
    out = {}
    for r in hist:
        if r.get("month") and r["month"][:7] >= spec.get("first", "0000"):
            out[r["month"][:7]] = {"value": _v(r["n"]), "provisional": False}
    for r in cur:
        m = r["month"][:7]
        if m not in out:
            out[m] = {"value": _v(r["n"]), "provisional": True}
    return out


def read_shootings(series_id: str, spec: dict) -> dict[str, dict]:
    """Distinct shooting incidents by occurrence month, from the 2006-present file; months of the
    current year are provisional."""
    rows = _rows(series_id, 0)
    if rows is None:
        return {}
    year = _retrieved_month(series_id, 0)[:4]
    return {
        r["month"][:7]: {"value": _v(r["incidents"]), "provisional": r["month"][:4] >= year}
        for r in rows
        if r.get("month")
    }


def read_cdc_deaths(series_id: str, spec: dict) -> dict[str, dict]:
    """CDC NCHS all-cause deaths for New York City, By Month rows, full months only. A month
    ending less than 180 days before the file's data date is provisional."""
    import datetime as dt

    rows = _rows(series_id, 0)
    if rows is None:
        return {}
    as_of = max(r["data_as_of"][:10] for r in rows)
    out = {}
    for r in rows:
        m = f"{int(r['year']):04d}-{int(r['month']):02d}"
        if r["end_date"][:10] != _month_end(m) or r.get("total_deaths") in (None, ""):
            continue
        lag = (dt.date.fromisoformat(as_of) - dt.date.fromisoformat(_month_end(m))).days
        out[m] = {"value": _v(r["total_deaths"]), "provisional": lag < 180}
    return out


def read_cdc_overdose(series_id: str, spec: dict) -> dict[str, dict]:
    """CDC VSRR drug overdose deaths, 12 months ending in each month, the reported count. Months
    CDC footnotes as underreported or less than 100% complete are provisional."""
    rows = _rows(series_id, 0)
    if rows is None:
        return {}
    num = {m: i for i, m in enumerate(calendar.month_name) if m}
    out = {}
    for r in rows:
        if r.get("indicator") != "Number of Drug Overdose Deaths" or r.get("data_value") in (
            None,
            "",
        ):
            continue
        m = f"{int(r['year']):04d}-{num[r['month']]:02d}"
        prov = (
            "Underreported" in (r.get("footnote") or "")
            or float(r.get("percent_complete") or 100) < 100
        )
        out[m] = {"value": _v(r["data_value"]), "provisional": prov}
    return out


READERS = {
    "dhs": read_dhs,
    "mta_otp": read_mta_otp,
    "collisions": read_collisions,
    "nypd_felony": read_nypd_felony,
    "shootings": read_shootings,
    "cdc_deaths": read_cdc_deaths,
    "cdc_overdose": read_cdc_overdose,
}


def socrata_values(series_id: str, spec: dict) -> dict[str, dict]:
    return READERS[spec["reader"]](series_id, spec)


KINDS = {
    "socrata": {
        "fetch": socrata_fetch,
        "keys": socrata_keys,
        "values": socrata_values,
        "links": socrata_links,
    },
}
