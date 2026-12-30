"""The pull jobs for Google Trends: one per area, request and set of terms.

Two cities that share a metro and a language (Dallas and Fort Worth) share a job. The plan is
written to inputs/search/plan.json and read by the browser step on Cayden's Mac
(v3/pipeline/tools/trends/). A job id changes when its terms change, so pulls made with old terms
are never averaged with new ones.

Hong Kong and New York, the study cities that are pulled monthly, get the study's own three
requests (A, B and C, twelve term sets) in place of the two shared ones.

Every job is in the plan, and each says whether it is asked for (``asked``). A shared request
always is. A set's own request is when a page reads its index, which is where the set has a
published official figure to stand beside (``index_requests_for`` in pulls.yml). A job that is
not asked for keeps its id and its downloads; it is only never due.
"""

from __future__ import annotations

import hashlib
import json
from urllib.parse import quote

from .. import gazetteer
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


def index_request(issue: str) -> str:
    """The name of the request that holds one term set alone."""
    return f"S-{issue}"


def study_index_sets() -> dict[str, tuple[str, str, dict[str, str]]]:
    """city id -> (Trends geo, area name, issue -> item) for the study cities that get index
    requests, with the study's own term sets."""
    from ..study import load as study_load  # the study package imports search config

    p = config.pulls()
    terms = study_load.search_term_sets()
    out = {}
    for code, city in (p.get("index_study_cities") or {}).items():
        out[city] = (
            terms["geos"][code],
            terms["geo_labels"][code],
            {c: terms["sets"][code][c] for c in T.search_issues()},
        )
    return out


DATA_DIR = config.SEARCH_DIR.parents[2] / "data"


def study_share_requests() -> dict[str, dict]:
    """city id -> the study's own requests for a study city that is pulled monthly
    (``study_monthly`` in pulls.yml): its Trends geo, area name and, for each request, the sets
    it holds and their items."""
    from ..study import trends_monthly  # the study package imports search config

    return trends_monthly.cities()


INDEX_REQUESTS_FOR = ("paired", "all")


def index_requests_for() -> str:
    """Which one-set requests the plan asks for: ``paired`` (only a set with a published
    official figure to stand beside) or ``all``. Anything else in pulls.yml is a fault, not
    a quiet ``all``: that would be hundreds of downloads a month that no page reads."""
    value = config.pulls().get("index_requests_for")
    if value not in INDEX_REQUESTS_FOR:
        raise ValueError(
            f"index_requests_for in config/search/pulls.yml must be one of "
            f"{', '.join(INDEX_REQUESTS_FOR)}, not {value!r}"
        )
    return value


def official_pairs() -> set[tuple[str, str]]:
    """(city, issue) pairs with a published official figure in v3/data."""
    out = set()
    for f in sorted((DATA_DIR / "official").glob("*/*.json")):
        doc = json.loads(f.read_text(encoding="utf-8"))
        if doc.get("published"):
            out.add((doc["city"], doc["issue"]))
    return out


def build_plan() -> dict:
    p = config.pulls()
    requests = p["requests"]
    jobs: dict[str, dict] = {}
    population = {c.id: c.population for c in gazetteer.load()}

    def add(geo: str, area_name: str, req: str, cats: list[str], items: list[str], city: str):
        jid = job_id(geo, req, items)
        job = jobs.setdefault(
            jid,
            {
                "id": jid,
                "geo": geo,
                "area": area_name,
                "request": req,
                "phase": "index" if req.startswith("S-") else "share",
                "categories": list(cats),
                "items": items,
                "url": trends_url(geo, items),
                "cities": [],
            },
        )
        job["cities"].append(city)

    study = study_index_sets() if p.get("index_requests") else {}
    for city, (geo, label, sets) in study.items():
        for c, item in sets.items():
            add(geo, label, index_request(c), [c], [item], city)
    # The study cities that are pulled monthly get the study's own three requests, with its
    # term sets, as shared requests: their shares are computed from them by the study's
    # arithmetic (study/trends_monthly.py).
    for city, spec in study_share_requests().items():
        for req, (cats, items) in spec["requests"].items():
            add(spec["geo"], spec["label"], req, cats, items, city)
    for area in A.matched():
        sets = T.city_sets(area)
        for req, cats in requests.items():
            add(area.geo, area.area, req, list(cats), [T.item(sets[c]) for c in cats], area.city)
        if p.get("index_requests"):
            for c in T.search_issues():
                add(area.geo, area.area, index_request(c), [c], [T.item(sets[c])], area.city)

    # Order of need: an index job whose set has a published official figure to pair with goes
    # first, because only those can enter alignment's gap test; then study cities; then by the
    # largest city a job serves.
    paired = official_pairs()

    def pairs(job: dict) -> bool:
        return job["phase"] == "index" and any(
            (c, job["categories"][0]) in paired for c in job["cities"]
        )

    def size(job: dict) -> float:
        if any(c in study for c in job["cities"]):
            return float("inf")
        return max(population.get(c, 0) for c in job["cities"])

    ranked = sorted(jobs.values(), key=lambda j: (not pairs(j), -size(j), j["id"]))
    asked_for = index_requests_for()
    for i, job in enumerate(ranked, 1):
        job["priority"] = i
        # A shared request is always asked for: a city's shares come from it. A set's own
        # request is asked for when a page reads its index, or when the plan asks for all.
        job["asked"] = job["phase"] == "share" or asked_for == "all" or pairs(job)
    return {
        "date_range": p["date_range"],
        "hl": p["hl"],
        "index_requests_for": asked_for,
        "pulls_target": p["pulls_target"],
        "pulls_min": p["pulls_min"],
        "min_hours_between_pulls": p["min_hours_between_pulls"],
        "wait_seconds": list(p["wait_seconds"]),
        "jobs": sorted(jobs.values(), key=lambda j: j["id"]),
    }


def plan_text() -> str:
    return dumps(build_plan())
