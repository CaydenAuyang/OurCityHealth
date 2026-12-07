"""The pull jobs for Google Trends: one per area, request and set of terms.

Two cities that share a metro and a language (Dallas and Fort Worth) share a job. The plan is
written to inputs/search/plan.json and read by the browser step on Cayden's Mac
(v3/pipeline/tools/trends/). A job id changes when its terms change, so pulls made with old terms
are never averaged with new ones.
"""

from __future__ import annotations

import hashlib
from urllib.parse import quote

from ..jsonio import dumps
from . import areas as A
from . import config
from . import terms as T


def job_id(geo: str, request: str, items: list[str]) -> str:
    digest = hashlib.sha256("\n".join(items).encode("utf-8")).hexdigest()[:8]
    return f"{geo}_{request}_{digest}"


def trends_url(geo: str, items: list[str]) -> str:
    p = config.pulls()
    return (
        "https://trends.google.com/trends/explore?date="
        + quote(p["date_range"], safe="")
        + "&geo="
        + geo
        + "&q="
        + ",".join(quote(s, safe="") for s in items)
        + "&hl="
        + p["hl"]
    )


def build_plan() -> dict:
    p = config.pulls()
    requests = p["requests"]
    jobs: dict[str, dict] = {}
    for area in A.matched():
        sets = T.city_sets(area)
        for req, cats in requests.items():
            items = [T.item(sets[c]) for c in cats]
            jid = job_id(area.geo, req, items)
            job = jobs.setdefault(
                jid,
                {
                    "id": jid,
                    "geo": area.geo,
                    "area": area.area,
                    "request": req,
                    "categories": list(cats),
                    "items": items,
                    "url": trends_url(area.geo, items),
                    "cities": [],
                },
            )
            job["cities"].append(area.city)
    return {
        "date_range": p["date_range"],
        "hl": p["hl"],
        "pulls_target": p["pulls_target"],
        "pulls_min": p["pulls_min"],
        "min_hours_between_pulls": p["min_hours_between_pulls"],
        "wait_seconds": list(p["wait_seconds"]),
        "jobs": sorted(jobs.values(), key=lambda j: j["id"]),
    }


def plan_text() -> str:
    return dumps(build_plan())
