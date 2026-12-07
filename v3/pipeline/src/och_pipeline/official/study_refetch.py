"""Study series fetched again from an open publisher (Thread 4, licenses follow-up).

Some study series came from a page whose reuse terms could not be read. Where an open publisher
publishes the same estimate, ``config/official/study_refetch.yml`` names it; ``fetch()`` stores
the answers under ``inputs/official/study_refetch/`` and ``rows()`` hands the study build the
refetched values in the study's own row shape. The series definition (name, unit, window, change
rule, breaks) stays the study's.
"""

from __future__ import annotations

import json
from functools import cache

from .. import config
from . import licenses, snapshot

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


def fetch() -> int:
    from .context import Ctx

    last = int(Ctx.load().as_of[:4])
    fails = 0
    for series_id, spec in cfg()["series"].items():
        for y0, y1 in _windows(int(spec["first_year"]), last):
            body = {"seriesid": [spec["bls_series"]], "startyear": str(y0), "endyear": str(y1)}
            fails += not snapshot.fetch(
                ID,
                f"{series_id}_{y0}-{y1}.json",
                cfg()["bls_api"],
                data=json.dumps(body).encode(),
                headers={"Content-Type": "application/json"},
            )
    return fails


def keys(series_id: str) -> list[str]:
    return sorted(k for k in snapshot.index(ID) if k.startswith(f"{series_id}_"))


@cache
def bls_months(series_id: str) -> dict[str, dict]:
    """Month -> {value, provisional} from the stored BLS answers, or {} when none are stored."""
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
                out[f"{d['year']}-{d['period'][1:]}"] = {
                    "value": float(d["value"]),
                    "provisional": prov,
                }
    return dict(sorted(out.items()))


def active(series_id: str) -> bool:
    return series_id in cfg()["series"] and bool(bls_months(series_id))


def rows(series_id: str, study_rows: list[dict]) -> list[dict]:
    """The refetched values as study rows. Break flags are kept for months the study flagged."""
    from ..periods import month_end_date, month_index

    template = study_rows[0]
    flags = {r["period"]: (r["break_flag"], r["break_note"]) for r in study_rows}
    out = []
    for month, v in bls_months(series_id).items():
        end = month_index(month)
        flag, note = flags.get(month, (0, ""))
        out.append(
            {
                **template,
                "period": month,
                "period_end_date": month_end_date(end),
                "end": end,
                "value": v["value"],
                "break_flag": flag,
                "break_note": note,
                "provisional": int(v["provisional"]),
            }
        )
    return out


def comparison(series_id: str, study_rows: list[dict]) -> dict:
    """How the refetched values compare with the study's, month by month."""
    new = bls_months(series_id)
    old = {r["period"]: r["value"] for r in study_rows}
    both = sorted(set(new) & set(old))
    differ = [m for m in both if abs(new[m]["value"] - old[m]) > 1e-9]
    return {
        "months_compared": len(both),
        "months_equal": len(both) - len(differ),
        "months_different": differ,
        "only_in_refetch": sorted(set(new) - set(old)),
        "only_in_study": sorted(set(old) - set(new)),
    }


def source(series_id: str, study_rows: list[dict]) -> dict:
    """License, attribution, publisher, links, note and revision record for a refetched series."""
    spec = cfg()["series"][series_id]
    lic, attribution = licenses.block(spec["license"])
    sid = spec["bls_series"]
    c = comparison(series_id, study_rows)
    first, last = snapshot.retrieved_dates(ID, keys(series_id))
    n_new = len(c["only_in_refetch"])
    new = f" {n_new} {'month is' if n_new == 1 else 'months are'} new." if n_new else ""
    return {
        "license": lic,
        "attribution": attribution,
        "publisher": spec["publisher"],
        "links": [f"https://data.bls.gov/timeseries/{sid}", cfg()["bls_api"] + sid],
        "retrieved_between": [first, last],
        "note": (
            f"Fetched again from BLS (series {sid}, public domain), the original publisher of the "
            "LAUS estimate the study took from data.ny.gov."
        ),
        "revision": {
            "retrieved_between": [first, last],
            "note": (
                f"Refetched from BLS. {c['months_equal']} of {c['months_compared']} months equal "
                f"the study's values; {len(c['months_different'])} differ (BLS revisions).{new}"
            ),
        },
    }
