"""Average the Trends pulls of each matched city and write its search file.

The math is the study's (``search_shares.py``): a cell shown as "<1" is 0.5; inside each
download every set is divided by the reference set in the same month; each ratio is averaged
across the downloads (pulls) of the same job; a month's share is the ratio over the sum of all
nine ratios. A set that reads zero in more than the gate's share of months is sparse.

Files go to ``v3/pipeline/staged/search/{city}.json`` in the contract's ``search`` shape. They
move into ``v3/data/`` when the city gets its other files and a row in cities.json (Thread 8):
the contract requires news, validation and gaps files for every city it lists.

Pulls are grouped by their window, the last month a download covers. Each month the plan's range
moves forward one month (``search roll``) and every request is pulled again. Pulls of different
windows are never averaged together: a city is built from the newest window in which every one
of its shared requests has enough pulls, and a set's own index request counts only when it has
enough pulls in that same window. Until a new window is complete the city keeps the last one,
and the stale rule hides it once that is past its expected update.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from .. import config as base_config
from .. import contract, facts, gates
from ..jsonio import dumps, num
from ..periods import month_index
from ..search_shares import (
    index_across_pulls,
    index_fine_enough,
    ratios_to_reference,
    shares,
    zero_month_share,
)
from . import areas as A
from . import config
from . import plan as P
from . import terms as T
from .trends_csv import Download, parse

MANIFEST_FIELDS = ["job_id", "path", "retrieved_utc", "sha256", "area_shown", "status", "note"]


@dataclass(frozen=True)
class Pull:
    job_id: str
    path: str
    retrieved_utc: str
    download: Download


def read_manifest(raw_dir: Path) -> list[dict]:
    path = raw_dir / "manifest.csv"
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as fh:
        return [r for r in csv.DictReader(fh) if r["status"] == "ok"]


def load_pulls(job: dict, raw_dir: Path) -> list[Pull]:
    out = []
    for row in read_manifest(raw_dir):
        if row["job_id"] != job["id"]:
            continue
        text = (raw_dir / row["path"]).read_text(encoding="utf-8")
        out.append(
            Pull(
                job["id"],
                row["path"],
                row["retrieved_utc"],
                parse(text, job["items"], job["categories"]),
            )
        )
    return sorted(out, key=lambda p: p.retrieved_utc)


def _hours_apart(a: str, b: str) -> float:
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    return abs((datetime.strptime(b, fmt) - datetime.strptime(a, fmt)).total_seconds()) / 3600


def window(pull: Pull) -> str:
    """The last month a pull covers ("2026-11"): pulls are averaged only within one window."""
    return max(pull.download.values)


def in_window(pulls: list[Pull], w: str) -> list[Pull]:
    return [x for x in pulls if window(x) == w]


def newest_window(per_request: dict[str, list[Pull]]) -> str | None:
    """The newest window in which every request has enough pulls, or None."""
    windows = {window(x) for pulls in per_request.values() for x in pulls}
    for w in sorted(windows, reverse=True):
        if all(enough_pulls(in_window(v, w)) for v in per_request.values()):
            return w
    return None


def plan_window() -> str:
    """The window the current plan asks for: the month its date range ends in."""
    return config.pulls()["date_range"].split()[1][:7]


def _month_end(month: str) -> str:
    y, m = (int(x) for x in month.split("-"))
    nxt = date(y + (m == 12), m % 12 + 1, 1)
    return (nxt - timedelta(days=1)).isoformat()


def enough_pulls(pulls: list[Pull]) -> bool:
    p = config.pulls()
    if len(pulls) < int(p["pulls_min"]):
        return False
    return _hours_apart(pulls[0].retrieved_utc, pulls[-1].retrieved_utc) >= float(
        p["min_hours_between_pulls"]
    )


def index_pulls(
    geo: str, issue: str, item: str, raw_dir: Path, w: str | None = None
) -> list[Pull] | None:
    """The pulls of a set's own one-set request in window ``w`` (its newest window when not
    given), or None until it has enough of them there."""
    jid = P.job_id(geo, P.index_request(issue), [item])
    job = {"id": jid, "items": [item], "categories": [issue]}
    pulls = load_pulls(job, raw_dir)
    if not pulls:
        return None
    pulls = in_window(pulls, w or max(window(x) for x in pulls))
    return pulls if pulls and enough_pulls(pulls) else None


def own_index(
    shared: list[dict[str, dict[str, float]]],
    shared_request: str,
    solo: list[Pull] | None,
    issue: str,
) -> tuple[str, tuple[dict[str, float | None], dict[str, float | None]]]:
    """(request the index comes from, (mean, sd) by month): the set's own request when it has
    enough pulls, else the shared request."""
    if solo:
        return P.index_request(issue), index_across_pulls([x.download.values for x in solo], issue)
    return shared_request, index_across_pulls(shared, issue)


def _rank(values: dict[str, float | None]) -> dict[str, int | None]:
    order = sorted((k for k, v in values.items() if v is not None), key=lambda k: -values[k])
    return {k: (order.index(k) + 1 if k in order else None) for k in values}


def build_city(
    area: A.Area,
    jobs: dict[str, dict],
    pulls: dict[str, list[Pull]],
    solo: dict[str, list[Pull] | None] | None = None,
) -> dict:
    """The search file for one city from its pulls, one list of pulls per request, and the
    pulls of each set's own request where it has enough (``solo``)."""
    solo = solo or {}
    p = config.pulls()
    ref = p["reference_set"]
    issues = T.search_issues()
    gate_cfg = base_config.load("gates")
    contract_version = str(base_config.load("release")["contract_version"])
    ratios: dict[str, dict[str, float | None]] = {}
    zero: dict[str, float] = {}
    request_of: dict[str, str] = {}
    index: dict[str, tuple[str, tuple[dict[str, float | None], dict[str, float | None]]]] = {}
    months: list[str] | None = None
    labels = set()
    for req, cats in p["requests"].items():
        downloads = [x.download for x in pulls[req]]
        for d in downloads:
            labels.add(d.label)
            if months is None:
                months = sorted(d.values)
            elif sorted(d.values) != months:
                raise ValueError(f"{area.city} request {req}: pulls cover different months")
        r = ratios_to_reference([d.values for d in downloads], ref)
        for c in cats:
            if c == ref and ref in ratios:
                continue
            ratios[c] = r[c]
            zero[c] = zero_month_share([d.values for d in downloads], c)
            request_of[c] = req
            index[c] = own_index([d.values for d in downloads], req, solo.get(c), c)
    if len(labels) != 1:
        raise ValueError(f"{area.city}: pulls name different areas {sorted(labels)}")
    assert months is not None
    sh = shares({c: ratios[c] for c in issues})
    area_check = gates.search_area_check(area.scope, gate_cfg)
    series = {c: {month_index(m): v for m, v in sh[c].items() if v is not None} for c in issues}
    fct = {c: facts.share_facts(series[c]) for c in issues}
    ranks = _rank({c: (fct[c] or {}).get("mean_latest_12m") for c in issues})
    sets = T.city_sets(area)
    categories = {}
    for c in issues:
        zshare = num(zero[c], 6)
        sparse = gates.search_sparse_check(zshare, gate_cfg)
        g = gates.gate([area_check, sparse])
        f = fct[c]
        if f is not None:
            f["rank_latest_12m"] = ranks[c]
        categories[c] = {
            "name": next(i["name"] for i in base_config.issues() if i["id"] == c),
            "published": g["passes"],
            "gate": g,
            "terms": sets[c],
            "sparse": not sparse["passes"],
            "zero_month_share": zshare,
            "request": request_of[c],
            "share": [num(sh[c][m], 9) for m in months],
            "ratio_to_reference": [num(ratios[c].get(m), 9) for m in months],
            "facts": f,
        }
        source, (mean, sd) = index[c]
        if index_fine_enough(mean, float(p["index_min_median"])):
            categories[c]["index"] = [num(mean.get(m), 6) for m in months]
            categories[c]["index_pull_sd"] = [num(sd.get(m), 6) for m in months]
            categories[c]["index_request"] = source
    every = [x for req in p["requests"] for x in pulls[req]]
    every += [x for c in issues for x in (solo.get(c) or [])]
    dates = sorted(x.retrieved_utc[:10] for x in every)
    n_pulls = min(len(pulls[req]) for req in p["requests"])
    ref_name = next(i["name"] for i in base_config.issues() if i["id"] == ref)
    return {
        "contract_version": contract_version,
        "city": area.city,
        "voice": "search",
        "published": any(c["published"] for c in categories.values()),
        "gate": gates.gate([area_check]),
        "area": {
            "name": area.area,
            "scope": area.scope,
            "trends_geo": area.geo,
            "trends_label": labels.pop(),
            "must_be_named": area.scope != "city",
        },
        "method": {
            "source": p["source"],
            "retrieved_between": [dates[0], dates[-1]],
            "date_range": f"{months[0]}-01 {_month_end(months[-1])}",
            "pulls_averaged": n_pulls,
            "reference_set": ref,
            "share": (
                f"Each term set's Trends value is divided by the {ref_name} set's value in the "
                "same request and averaged across pulls. A share is that ratio over the sum of "
                f"the ratios of all {len(issues)} term sets."
            ),
            "term_sets_in_denominator": len(issues),
            "breaks": [dict(b) for b in p.get("breaks_all") or []] + [dict(b) for b in area.breaks],
        },
        "months": months,
        "categories": categories,
        "not_shown": {
            "labels": [],
            "note": "Every term set pulled is shown, so the shares sum to one.",
            "share": [0.0 if all(sh[c][m] is not None for c in issues) else None for m in months],
        },
        "provenance": {
            "basis": "pipeline",
            "note": (
                "Built from Google Trends CSV files downloaded on the dates in "
                "method.retrieved_between. Term sets were drafted with a language model and "
                "have not yet been checked by a speaker of each language."
            ),
            "inputs": sorted(f"pipeline/inputs/search/raw/{x.path}" for x in every),
        },
    }


def build_all(raw_dir: Path | None = None) -> dict[str, str]:
    """city id -> file text, for every matched city whose jobs have enough pulls."""
    raw_dir = raw_dir or config.RAW_DIR
    plan = P.build_plan()
    jobs = {j["id"]: j for j in plan["jobs"]}
    out = {}
    for area in A.matched():
        sets = T.city_sets(area)
        per_req: dict[str, list[Pull]] = {}
        for req, cats in config.pulls()["requests"].items():
            jid = P.job_id(area.geo, req, [T.item(sets[c]) for c in cats])
            per_req[req] = load_pulls(jobs[jid], raw_dir)
        w = newest_window(per_req)
        if w is None:
            continue
        per_req = {req: in_window(v, w) for req, v in per_req.items()}
        solo = {c: index_pulls(area.geo, c, T.item(sets[c]), raw_dir, w) for c in T.search_issues()}
        doc = build_city(area, jobs, per_req, solo)
        problems = contract._schema_problems(f"search/{area.city}.json", doc, "search")
        problems = problems or contract.validate_doc(f"search/{area.city}.json", doc)
        if problems:
            raise ValueError("; ".join(problems))
        out[area.city] = dumps(doc)
    return out


def status_rows(raw_dir: Path | None = None) -> list[dict]:
    """Pull progress per job in the plan's window, for the PR and the Mac job."""
    raw_dir = raw_dir or config.RAW_DIR
    w = plan_window()
    rows = []
    for job in P.build_plan()["jobs"]:
        pulls = in_window(load_pulls(job, raw_dir), w)
        rows.append(
            {
                "job": job["id"],
                "phase": job["phase"],
                "cities": job["cities"],
                "pulls": len(pulls),
                "enough": bool(pulls) and enough_pulls(pulls),
            }
        )
    return rows


def progress(raw_dir: Path | None = None) -> dict:
    """How far the plan's window has come: what the Mac job reads to decide its next step."""
    rows = status_rows(raw_dir)
    out: dict = {"window": plan_window()}
    for phase in ("share", "index"):
        mine = [r for r in rows if r["phase"] == phase]
        out[phase] = {"jobs": len(mine), "enough": sum(r["enough"] for r in mine)}
    return out
