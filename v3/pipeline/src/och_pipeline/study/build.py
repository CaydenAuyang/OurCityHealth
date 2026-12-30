"""Build ``v3/data/`` for Hong Kong, New York and London from the study's published data.

No API is called and no model is called. Every figure is either copied from a study file or
computed here from one. The same inputs and config always give the same bytes.

Run it with ``python -m och_pipeline build``.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path

import numpy as np

from .. import __version__, config, facts, freshness, gates
from .. import pairs as P
from ..alignment import build as alignment_build
from ..alignment import calibrate as alignment_calibrate
from ..alignment import rules as alignment_rules
from ..jsonio import dumps, num
from ..news import assemble as news_assemble
from ..news import publish as news_publish
from ..official import build as official_build
from ..official import jumps, licenses, study_refetch
from ..periods import add_months, month_index, month_text
from ..search import assemble as search_assemble
from ..search import build as search_build
from ..search import config as search_config
from ..search import plan as search_plan
from ..search_shares import index_fine_enough, start_month
from . import CITY_NAMES, LABELS, load, trends_monthly
from . import reproduce as RP

BASIS = "study"
BASIS_NOTE = (
    "Built from the published data of the fall 2026 study Measuring What Matters. "
    "No new data were pulled and no model was called."
)
# A study series whose values were fetched again from the publisher's open copy (Thread 4) is
# no longer the study's data alone (number audit F12).
REFETCH_NOTE = (
    "Built from the published data of the fall 2026 study Measuring What Matters, except the "
    "values of {which}, which were fetched again from the publisher (each series' "
    "source.retrieved_between says when). No model was called."
)
# cities.json, methods.json and status.json hold every city and voice, so they carry the
# pipeline's own pulls as well as the study's data (number audit F12).
COMBINED_NOTE = (
    "Built by the pipeline from the published data of the fall 2026 study Measuring What "
    "Matters and from its own work since: official series downloaded from their publishers, "
    "news labeled by a language model, and Google Trends downloads. Each voice's own file "
    "says which of these it rests on."
)
STEP_MONTHS = {"M": 1, "Q": 3, "A": 12}


class Context:
    """Config the builders share."""

    def __init__(self) -> None:
        self.release = config.load("release")
        self.contract = str(self.release["contract_version"])
        self.as_of = str(self.release["as_of"])
        self.gates = config.load("gates")
        self.cities = config.load("cities")["cities"]
        self.issues = config.issues()
        self.official_cfg = config.load("study_official")
        self.attention_cfg = config.load("study_attention")
        self.study_licenses = config.load("official/study_licenses")["series"]
        self.by_code = {c["study_code"]: c for c in self.cities}

    def issue_ids(self, voice: str) -> list[str]:
        return [i["id"] for i in self.issues if voice in i["voices"]]

    def issue_name(self, issue: str) -> str:
        return next(i["name"] for i in self.issues if i["id"] == issue)

    def provenance(self, *files: str) -> dict:
        return {"basis": BASIS, "note": BASIS_NOTE, "inputs": list(files)}

    def combined_provenance(self, *files: str) -> dict:
        """For the files that hold every city: the study's data and the pipeline's pulls."""
        return {"basis": "pipeline", "note": COMBINED_NOTE, "inputs": list(files)}


# ------------------------------------------------------------------ official
def _expected_next_by(last_end: int, frequency: str, lag_months: float) -> str:
    """The day the next value is expected: one period after the latest, plus the release lag."""
    months = STEP_MONTHS[frequency] + int(math.ceil(lag_months))
    return add_months(month_text(last_end) + "-01", months)


def _indicator(ctx: Context, series_id: str) -> dict | None:
    """One official indicator (main or backup) in contract shape, without gate or backup."""
    meta = load.official_meta().get(series_id)
    if meta is None:
        return None
    disp = ctx.official_cfg["series"][series_id]
    rows = load.series_rows(series_id)
    if study_refetch.active(series_id):  # an open copy replaces the study's values (Thread 4)
        rows = study_refetch.rows(series_id, rows)
    screened = jumps.review(
        series_id,
        meta["unit"],
        meta["change_rule"],
        meta["frequency"],
        {
            c: [
                (r["period"], r["value"])
                for r in sorted(rows, key=lambda r: r["end"])
                if r["component"] == c
            ]
            for c in {r["component"] for r in rows}
        },
        marked={b.get("start") for b in meta.get("breaks") or []},
    )
    new_breaks = [
        b
        for b in screened.breaks
        if b["start"] not in {x.get("start") for x in meta.get("breaks") or []}
    ]
    starts = {b["start"] for b in new_breaks}
    rows = [
        {**r, "break_flag": r["break_flag"] or (r["period"] in starts)}
        for r in rows
        if (r["component"], r["period"]) not in screened.drop
    ]
    series = load.official_series(series_id, rows)
    comp_names = sorted({r["component"] for r in rows})
    components = []
    last_end = None
    first_end = None
    for comp in comp_names:
        crow = sorted((r for r in rows if r["component"] == comp), key=lambda r: r["end"])
        level = {r["end"]: r["value"] for r in crow}
        labels = {r["end"]: r["period"] for r in crow}
        last_end = max(last_end or 0, crow[-1]["end"])
        first_end = min(first_end or 10**9, crow[0]["end"])
        components.append(
            {
                "id": comp or "value",
                "name": comp.upper() if comp in ("no2", "pm10") else (comp or None),
                "values": [
                    {
                        "period": r["period"],
                        "period_end": r["period_end_date"],
                        "value": r["value"],
                        "provisional": bool(r["provisional"]),
                        "break": bool(r["break_flag"]),
                    }
                    for r in crow
                ],
                "facts": facts.level_facts(level, labels),
            }
        )
    yearly = []
    latest_change = None
    if series is not None:
        ch, fl = P.official_change(series)
        yearly = [
            {"month": month_text(t), "value": num(ch[t]), "break": bool(fl.get(t, 0))}
            for t in sorted(ch)
        ]
        if yearly:
            v = yearly[-1]["value"]
            direction = "worse" if v > 0 else ("better" if v < 0 else "same")
            latest_change = {**yearly[-1], "direction": direction}
    lag = float(meta.get("release_lag_months") or 0)
    freshness = None
    if last_end is not None:
        expected = _expected_next_by(last_end, meta["frequency"], lag)
        grace = int(ctx.gates["official"]["stale_grace_months"])
        deadline = add_months(expected, grace)
        freshness = {
            "last_period_end": max(r["period_end_date"] for r in rows),
            "expected_next_by": expected,
            "as_of": ctx.as_of,
            "stale": ctx.as_of > deadline,
        }
    years = None if last_end is None else num((last_end - first_end) / 12, 1)
    return {
        "indicator": {
            "id": series_id,
            "role": meta["role"],
            "name": meta["indicator_name"],
            "short_title": disp["short_title"],
            "unit": meta["unit"],
            "unit_short": disp["unit_short"],
            "worse_when": meta["worse_when"],
            "change_rule": meta["change_rule"],
            "frequency": meta["frequency"],
            "window_months": int(meta["window_months"]),
            "status": meta["status"],
            "construction": meta.get("construction"),
            "caveats": " ".join(x for x in (meta.get("caveats"), screened.caveat()) if x) or None,
        },
        "area": {"name": disp["area"], "scope": disp["area_scope"]},
        "source": _source(ctx, series_id, disp, meta),
        "revisions": (
            [
                {
                    "retrieved_between": list(ctx.official_cfg["retrieved_between"]),
                    "note": "First retrieval, by the study. No later revision has been compared.",
                }
            ]
            + ([_refetch(series_id)["revision"]] if study_refetch.active(series_id) else [])
        )
        if rows
        else [],
        "breaks": [
            {"start": b.get("start"), "end": b.get("end"), "kind": b.get("kind"), "note": b["note"]}
            for b in (meta.get("breaks") or [])
        ]
        + new_breaks,
        "breaks_reviewed": not screened.unreviewed,
        "release_lag_months": lag,
        "history_years": years,
        "freshness": freshness,
        "components": components,
        "yearly_change": yearly,
        "latest_yearly_change": latest_change,
    }


def _refetch(series_id: str) -> dict:
    return study_refetch.source(series_id, load.series_rows(series_id))


def _source(ctx: Context, series_id: str, disp: dict, meta: dict) -> dict:
    """Publisher, links and the license read from the publisher's terms (Thread 4)."""
    if study_refetch.active(series_id):
        r = _refetch(series_id)
        return {
            "publisher": r["publisher"],
            "links": r["links"],
            "license": r["license"],
            "license_note": r["note"],
            "retrieved_between": r["retrieved_between"],
            "fallback_used": meta.get("fallback_used"),
            "attribution": r["attribution"],
        }
    rec = ctx.study_licenses[series_id]
    lic, attribution = licenses.block(rec["license"])
    if lic is None:
        note = rec["note"]
    elif licenses.allows_republishing(lic):
        note = rec["note"]
    else:
        note = f"{rec['note']} Not shown until permission is on file."
    return {
        "publisher": disp["publisher"],
        "links": list(meta.get("source_urls") or []),
        "license": lic,
        "license_note": note,
        "retrieved_between": list(ctx.official_cfg["retrieved_between"]),
        "fallback_used": meta.get("fallback_used"),
        "attribution": attribution,
    }


def _official_gate(ctx: Context, ind: dict) -> dict:
    fresh = ind["freshness"]
    return gates.official_gate(
        has_values=bool(ind["components"]),
        history_years=ind["history_years"],
        stale=None if fresh is None else fresh["stale"],
        source_recorded=bool(ind["source"]["links"]),
        license_recorded=licenses.allows_republishing(ind["source"]["license"]),
        # the study kept a breaks table for every series it built; the jump screen adds to it
        breaks_reviewed=ind.pop("breaks_reviewed", True),
        cfg=ctx.gates,
    )


def build_official(ctx: Context, code: str, issue: str) -> dict:
    city = ctx.by_code[code]
    main = _indicator(ctx, f"{code}_{issue}_main")
    backup = _indicator(ctx, f"{code}_{issue}_backup")
    if main is None:
        raise KeyError(f"the study planned no main indicator for {code} {issue}")
    gate = _official_gate(ctx, main)
    if backup is not None:
        backup["gate"] = _official_gate(ctx, backup)
    return {
        "contract_version": ctx.contract,
        "city": city["id"],
        "issue": issue,
        "issue_name": ctx.issue_name(issue),
        "voice": "official",
        "published": gate["passes"],
        "gate": gate,
        **main,
        "backup": backup,
        "provenance": _official_provenance(ctx, code, issue),
    }


def _official_provenance(ctx: Context, code: str, issue: str) -> dict:
    out = ctx.provenance("official_series.csv", "official_series_meta.json")
    again = [
        sid
        for sid in (f"{code}_{issue}_main", f"{code}_{issue}_backup")
        if study_refetch.active(sid)
    ]
    if again:
        which = " and ".join(
            "the backup series" if sid.endswith("_backup") else "the main series" for sid in again
        )
        out["note"] = REFETCH_NOTE.format(which=which)
        out["inputs"].append("pipeline/inputs/official/study_refetch/")
    return out


# ------------------------------------------------------------------ news
def _log_ratio(share: float | None) -> float | None:
    """Natural log of the share over the rest: ln(share / (1 - share))."""
    if share is None or not 0 < share < 1:
        return None
    return num(math.log(share / (1 - share)), 9)


def _rank(values: dict[str, float | None]) -> dict[str, int | None]:
    order = sorted((k for k, v in values.items() if v is not None), key=lambda k: -values[k])
    return {k: (order.index(k) + 1 if k in order else None) for k in values}


def _category_validation(ctx: Context, code: str, issue: str) -> dict:
    v = load.validation_summary()["cities"][code]
    cat = v["categories"][issue]
    revised = (v.get("revised") or {}).get(issue)
    fresh = (v.get("fresh_sample_kappa_revised_codebook") or {}).get(issue)
    kept = issue in v["kept"]
    return {
        "passes": kept,
        "decision": "kept" if kept else "dropped",
        "kappa": cat["kappa"],
        "kappa_ci_low": cat["ci_low"],
        "kappa_ci_high": cat["ci_high"],
        "passed_first_test": bool(cat["pass"]),
        "kappa_retest": revised["kappa_after_revision"] if revised else None,
        "kappa_fresh_sample": fresh,
        "caution": issue in (v.get("kept_but_under_threshold_on_fresh_sample") or {}),
        "threshold": ctx.gates["news"]["min_kappa"],
    }


def build_news(ctx: Context, code: str) -> dict:
    city = ctx.by_code[code]
    cfg = ctx.attention_cfg["news"]
    rows = [r for r in load.news_rows("main") if r["city"] == code]
    months = sorted({r["month"] for r in rows})
    pos = {m: i for i, m in enumerate(months)}
    per_month = {r["month"]: r for r in rows}
    share: dict[str, list] = {k: [None] * len(months) for k in LABELS}
    for r in rows:
        share[r["category"]][pos[r["month"]]] = r["share"]
    issues = ctx.issue_ids("news")
    panel = [o for o in load.outlets() if o["city"] == code and o["panel"] == "main"]
    names = [o["name"] for o in panel]
    kind = cfg["panel_kind"][code]
    if len(names) <= 4:
        area = f"{len(names)} {kind}: {', '.join(names[:-1])} and {names[-1]}"
    else:
        area = f"{len(names)} {kind}"
    since = ctx.gates["news"]["outlets_since"]
    recent = [per_month[m] for m in months if m >= since]
    need = ctx.gates["news"]["min_outlets_every_month"]
    val = load.validation_summary()["cities"][code]
    about = num(1 - val["not_about_city_share"], 6)
    gate = gates.news_gate(
        min_outlets=min(r["n_outlets"] for r in recent),
        months_below=sum(1 for r in recent if r["n_outlets"] < need),
        median_items=float(np.median([r["n_items"] for r in recent])),
        share_about_city=about,
        cfg=ctx.gates,
    )
    series = {
        k: {month_index(m): v for m, v in zip(months, share[k], strict=True) if v is not None}
        for k in issues
    }
    fct = {k: facts.share_facts(series[k]) for k in issues}
    ranks = _rank({k: (fct[k] or {}).get("mean_latest_12m") for k in issues})
    categories = {}
    for k in issues:
        validation = _category_validation(ctx, code, k)
        f = fct[k]
        if f is not None:
            f["rank_latest_12m"] = ranks[k]
        categories[k] = {
            "name": ctx.issue_name(k),
            "published": gate["passes"] and validation["passes"],
            "validation": validation,
            "share": share[k],
            "rate_per_outlet": None,
            "log_ratio": [_log_ratio(v) for v in share[k]],
            "facts": f,
        }
    rest = [k for k in LABELS if k not in issues]
    sizes = [r for r in load.sample_sizes() if r["city"] == code and r["panel"] == "main"]
    return {
        "contract_version": ctx.contract,
        "city": city["id"],
        "voice": "news",
        "published": gate["passes"] and any(c["published"] for c in categories.values()),
        "gate": gate,
        "area": {"name": area, "scope": "panel"},
        "panel": {
            "outlets": [
                {
                    "id": o["key"],
                    "name": o["name"],
                    "domain": o["domain"],
                    "number_only_addresses": o["number_only"],
                }
                for o in panel
            ],
            "city_filter": cfg["city_filter"][code],
            "note": " ".join(cfg["panel_notes"][code].split())
            if cfg["panel_notes"][code]
            else None,
        },
        "method": {
            "source": cfg["source"],
            "retrieved_between": list(cfg["retrieved_between"]),
            "share": (
                "Each category's share of labeled items, computed per outlet per month and "
                "averaged across outlets with equal weights. The denominator is every labeled "
                "item, including items that describe no civic problem."
            ),
            "rate_per_outlet": (
                "Estimated items about the category per outlet per month. Not available for "
                "this city: it needs outlet-level counts, and the study published city averages."
            ),
            "log_ratio": "The natural log of the share over one minus the share.",
            "labeling": {
                "model": cfg["labeling"]["first_coder_model"],
                "model_details": _model_details(cfg["labeling"]["first_coder_model"]),
                "prompt_version": cfg["labeling"]["prompt_version"],
                "labels": cfg["labeling"]["labels"],
                "reads": cfg["labeling"]["reads"],
                "items_labeled": sum(r["n_labeled_main"] for r in sizes),
            },
            "breaks": _attention_breaks(ctx, code, "news"),
        },
        "months": months,
        "n_items": [per_month[m]["n_items"] for m in months],
        "n_outlets": [per_month[m]["n_outlets"] for m in months],
        "outlets_missing": {
            m: per_month[m]["missing_main_outlets"]
            for m in months
            if per_month[m]["missing_main_outlets"]
        },
        "categories": categories,
        "not_shown": {
            "labels": rest,
            "note": (
                "Labels the study used that v3 does not show. Their shares are part of the "
                "denominator, so the shares above do not sum to one."
            ),
            "share": [num(sum(share[k][i] or 0.0 for k in rest), 9) for i in range(len(months))],
        },
        "provenance": ctx.provenance(
            "news_attention_monthly.csv",
            "outlets.csv",
            "sample_sizes.csv",
            "validation_summary.json",
            "model_versions.json",
        ),
    }


def _model_details(model_id: str) -> dict | None:
    """What the provider's API listed for the model when the study ran."""
    mv = load.model_versions()
    for block in mv.values():
        if not isinstance(block, dict):
            continue
        for m in block.get("models", []):
            ident = m.get("id") or str(m.get("name", "")).removeprefix("models/")
            if ident == model_id:
                return {
                    "listed_name": m.get("display_name") or m.get("displayName"),
                    "version": m.get("version") or m.get("created"),
                    "listed_on": block.get("retrieved") or block.get("retrieved_utc"),
                }
    return None


def _attention_breaks(ctx: Context, code: str, source: str) -> list[dict]:
    out = []
    for b in ctx.attention_cfg["news"]["breaks"]:
        if b["city"] in (code, "*") and source in b["sources"]:
            out.append({"years": list(b["years"]), "note": b["note"]})
    return out


# ------------------------------------------------------------------ search
def _names(names: list[str]) -> str:
    """ "Safety", "Safety and Housing", "Safety, Housing and Transport"."""
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _days(pulls: list[search_build.Pull]) -> tuple[str, str]:
    days = sorted(x.retrieved_utc[:10] for x in pulls)
    return days[0], days[-1]


def _monthly_provenance(
    ctx: Context,
    monthly: trends_monthly.Monthly,
    agreement: dict,
    own: list[search_build.Pull],
    indexed: dict,
) -> dict:
    """Where a study city's search file comes from once its shares are computed from the
    monthly downloads of the study's three requests."""
    out = ctx.provenance(
        "search_term_sets.json",
        "search_attention_monthly.csv",
        "study_trends/trends_raw_long.csv",
    )
    out["basis"] = "pipeline"
    out["inputs"] += sorted(f"pipeline/inputs/search/raw/{x.path}" for x in monthly.every + own)
    averaged = [x for v in monthly.pulls.values() for x in v]
    first, last = _days(averaged)
    a = agreement
    note = (
        "The shares are computed from Google Trends CSV files downloaded for v3 between "
        f"{first} and {last} (listed in inputs): the three requests of the fall 2026 study "
        "Measuring What Matters for this area, with the study's term sets and the study's "
        "arithmetic. Before they were used they were set against the study's published shares "
        f"over {a['months'][0]} to {a['months'][1]} (method.study_agreement): for every term "
        f"set compared, the {a['average_months']}-month averages correlate at "
        f"{min(s['correlation'] for s in a['sets'].values())} or more and the mean share is "
        f"within {a['max_mean_difference']:.0%} of the study's. "
    )
    if indexed:
        days = sorted(x.retrieved_utc[:10] for pulls in indexed.values() for x in pulls)
        one = len(indexed) == 1
        note += (
            f"The index {'field' if one else 'fields'} of {_names(list(indexed))} "
            f"{'comes' if one else 'come'} from one request for each term set, downloaded "
            f"between {days[0]} and {days[-1]}; any other index field comes from the three "
            "requests. "
        )
    else:
        note += "The index fields come from the three requests. "
    note += (
        "Every download listed, and the study's own raw downloads, were read for the start "
        "month. No model was called."
    )
    out["note"] = note
    return out


def _search_provenance(
    ctx: Context,
    own: list[search_build.Pull] | None = None,
    indexed: dict | None = None,
    monthly: trends_monthly.Monthly | None = None,
    agreement: dict | None = None,
) -> dict:
    """Where a study city's search file comes from.

    ``own`` is every download of the city's one-set requests that the build read (pulled for
    v3, not by the study), and ``indexed`` maps the name of each term set whose index comes
    from such a request to the downloads it is averaged over. With none of either, the file is
    the study's data alone and says so. With any, it holds or rests on downloads the study
    did not have: it names the sets, gives the days and lists every such download (break pass
    on the staging of 2026-12-15; the same fault as number audit F12 in the official files).

    ``monthly`` is the city's downloads of the study's three requests, when it is pulled
    monthly and its shares are still the study's: those downloads gave no figure, and were
    read for the start month all the same. ``agreement`` says how they compared with the
    study's shares, when there were enough of them to compare.
    """
    out = ctx.provenance(
        "search_attention_monthly.csv",
        "search_term_sets.json",
        "study_trends/trends_raw_long.csv",
    )
    own = own or []
    indexed = indexed or {}
    study = "the study's raw Trends downloads, which it kept but did not publish"
    read_monthly = monthly is not None and bool(monthly.every)
    if own:
        out["inputs"] += sorted(f"pipeline/inputs/search/raw/{x.path}" for x in own)
    if not own:
        out["note"] = (
            "Built from the published data of the fall 2026 study Measuring What Matters. The "
            f"index fields come from {study}. "
            + ("" if read_monthly else "No new data were pulled and ")
            + ("No model was called." if read_monthly else "no model was called.")
        )
    elif indexed:
        days = sorted(x.retrieved_utc[:10] for pulls in indexed.values() for x in pulls)
        one = len(indexed) == 1
        out["note"] = (
            "Built from the published data of the fall 2026 study Measuring What Matters, "
            f"except the index {'field' if one else 'fields'} of {_names(list(indexed))}, which "
            f"{'comes' if one else 'come'} from Google Trends CSV files downloaded for v3 "
            f"between {days[0]} and {days[-1]}, one request for each term set (listed in "
            f"inputs). The shares are the study's, and any other index field comes from {study}. "
            "Every download listed was also read for the start month. No model was called."
        )
    else:
        out["note"] = (
            "Built from the published data of the fall 2026 study Measuring What Matters. "
            "Google Trends CSV files downloaded for v3 (listed in inputs) were read for the "
            "start month and give no figure in this file. The index fields come from "
            f"{study}. No model was called."
        )
    if read_monthly:
        out["inputs"] += sorted(f"pipeline/inputs/search/raw/{x.path}" for x in monthly.every)
        first, last = _days(monthly.every)
        if agreement is None:
            why = (
                "there are not yet two downloads of one range, at least 20 hours apart, for "
                "each of the three"
            )
        else:
            names = {k: ctx.issue_name(k) for k in agreement["sets"]}
            why = (
                "they did not agree closely enough with the study's published shares "
                f"(method.study_agreement: {'; '.join(trends_monthly.missed(agreement, names))})"
            )
        out["note"] += (
            " Google Trends CSV files of the study's three requests for this area, downloaded "
            f"for v3 between {first} and {last} (listed in inputs), give no figure in this "
            f"file: {why}. They were read for the start month."
        )
    return out


def _monthly_downloads(
    ctx: Context, city: str, rows: list[dict], issues: list[str], area_check: dict
) -> tuple[trends_monthly.Monthly | None, dict | None]:
    """A study city's staged downloads of the study's three requests, and how the table
    computed from them compares with the study's (``rows``). The first is None for a city
    that is not pulled monthly; the second until all three requests have enough downloads of
    one range."""
    monthly = trends_monthly.read(city)
    if monthly is None or monthly.rows is None:
        return monthly, None
    agreement = trends_monthly.agreement(
        rows, monthly.rows, _sets_passing(ctx, rows, issues, area_check), trends_monthly.lines()
    )
    return monthly, agreement


def monthly_report(kept: bool = False, ctx: Context | None = None) -> list[str]:
    """One line for each study city that is pulled monthly, its id first: whether its search
    file is built from v3's downloads of the study's three requests or keeps the study's
    table, and why. With ``kept``, only the cities that keep the study's table. The Mac job
    puts the lines in its pull request and opens an issue for a city that is kept
    (DECISIONS.md, 2026-12-30)."""
    ctx = ctx or Context()
    cfg = ctx.attention_cfg["search"]
    issues = ctx.issue_ids("search")
    grace = int(ctx.gates["official"]["stale_grace_months"])
    lag = int(ctx.gates["search"]["release_lag_months"])
    need = int(search_config.pulls()["pulls_min"])
    apart = search_config.pulls()["min_hours_between_pulls"]
    out = []
    for city, spec in sorted(trends_monthly.cities().items()):
        code = spec["code"]
        rows = [r for r in load.search_rows() if r["city"] == code]
        area_check = gates.search_area_check(cfg["area"][code]["scope"], ctx.gates)
        monthly, agreement = _monthly_downloads(ctx, city, rows, issues, area_check)
        if agreement is not None and agreement["passes"]:
            if not kept:
                first, last = _days([x for v in monthly.pulls.values() for x in v])
                sets = agreement["sets"].values()
                # Only the months both tables have shares for are compared (the rule of
                # 2026-12-30). Where the downloads give no shares for some of the study's
                # months, the lines were met on the rest, and the report says how many.
                in_study = len({r["month"] for r in rows if not math.isnan(r["share"])})
                compared = min(s["months_compared"] for s in sets)
                few = (
                    f"Only {compared} of the study's {in_study} months could be compared: the "
                    f"downloads give no shares for the other {in_study - compared}. "
                    if compared < in_study
                    else ""
                )
                out.append(
                    f"{city}: built from the downloads of {first} to {last}, which cover "
                    f"{min(r['month'] for r in monthly.rows)} to {monthly.window}. They agree "
                    f"with the study's shares in the {len(agreement['sets'])} term sets compared "
                    f"(lowest correlation {min(s['correlation'] for s in sets):.4f}, mean "
                    f"shares {min(s['mean_ratio'] for s in sets):.4f} to "
                    f"{max(s['mean_ratio'] for s in sets):.4f} of the study's). "
                    + few
                    + _sets_shown(ctx, rows, monthly.rows, issues, area_check)
                )
            continue
        ends = max(r["month"] for r in rows)
        stale = freshness.deadline(ends, lag, grace)
        tail = (
            f": keeps the study's data, which end in {ends} and count as stale at a "
            f"refresh after {stale}. "
        )
        # The words before the colon name the city and the reason: the job says each once.
        if agreement is not None:
            first, last = _days([x for v in monthly.pulls.values() for x in v])
            names = {k: ctx.issue_name(k) for k in agreement["sets"]}
            out.append(
                f"{city}, downloads do not agree{tail}"
                f"The downloads of {first} to {last}, which cover the months to "
                f"{monthly.window}, do not agree with the study's shares: "
                + "; ".join(trends_monthly.missed(agreement, names))
            )
        elif not monthly.every:
            out.append(
                f"{city}, nothing staged{tail}No download of the study's three requests is staged"
            )
        else:
            window = search_build.plan_window()
            have = ", ".join(
                f"{req} {len(search_build.in_window(v, window))}"
                for req, v in sorted(monthly.per.items())
            )
            out.append(
                f"{city}, requests not complete{tail}"
                f"The study's three requests do not each have {need} staged downloads of one "
                f"range at least {apart} hours apart (staged downloads of the range to "
                f"{window}: {have})"
            )
    return out


def _sets_shown(
    ctx: Context, study: list[dict], new: list[dict], issues: list[str], area_check: dict
) -> str:
    """What a file built from the month's downloads shows that the study's table does not,
    and the other way round, in a sentence or two for the job's pull request.

    The comparison with the study's shares says the downloads ask what the study asked. Which
    term sets are shown is then decided on the new downloads by the gates every city has, and
    a new pair of downloads reads zero in other months than the study's pair did. So a set
    can go (Hong Kong's Health reads zero in 25 of the study's 274 months, and the check
    allows a tenth) or come in (one the study's table did not show, which was therefore not
    compared). For every other city `search compare` names a set gained or lost; it reads
    staged/search/, where these two cities have no file, so it is said here (break pass,
    2026-12-30).
    """
    was = _sets_passing(ctx, study, issues, area_check)
    now = _sets_passing(ctx, new, issues, area_check)

    def count(n: int) -> str:
        return f"{n} term set is" if n == 1 else f"{n} term sets are"

    if was == now:
        return f"The same {len(now)} term sets are shown as on the study's table."
    months = len({r["month"] for r in new})
    limit = float(ctx.gates["search"]["max_zero_month_share"])
    out = f"{count(len(now))} shown, {len(was)} on the study's table."
    lost = [k for k in was if k not in now]
    if lost:

        def why(k: str) -> str:
            zero = sum(r["zero_month_flag"] for r in new if r["category"] == k)
            if gates.search_sparse_check(num(zero / months, 6), ctx.gates)["passes"]:
                return f"{ctx.issue_name(k)} (it no longer passes its checks)"
            return (
                f"{ctx.issue_name(k)} (it reads zero in {zero} of {months} months; the check "
                f"allows {limit:.0%})"
            )

        out += " No longer shown: " + "; ".join(why(k) for k in lost) + "."
    gained = [ctx.issue_name(k) for k in now if k not in was]
    if gained:
        out += " Shown now, and not compared with the study's: " + ", ".join(gained) + "."
    return out


def _sets_passing(ctx: Context, rows: list[dict], issues: list[str], area_check: dict) -> list:
    """The term sets v3 shows that pass the search gates on a table: the area, the months of
    history and the share of zero months. These are the sets a new table is compared on."""
    months = sorted({r["month"] for r in rows})
    history = gates.search_history_check(len(months), ctx.gates)
    out = []
    for k in issues:
        zero = sum(r["zero_month_flag"] for r in rows if r["category"] == k)
        sparse = gates.search_sparse_check(num(zero / len(months), 6), ctx.gates)
        if gates.gate([area_check, history, sparse])["passes"]:
            out.append(k)
    return out


def build_search(ctx: Context, code: str) -> dict:
    city = ctx.by_code[code]
    cfg = ctx.attention_cfg["search"]
    terms = load.search_term_sets()
    rows = [r for r in load.search_rows() if r["city"] == code]
    area = cfg["area"][code]
    area_check = gates.search_area_check(area["scope"], ctx.gates)
    issues = ctx.issue_ids("search")
    # A study city that is pulled monthly (Hong Kong, New York): once its three requests have
    # enough downloads of one range, the study's table is computed again from them, by the
    # study's arithmetic, and takes the place of the published one if it agrees with it. The
    # pass lines are in pulls.yml and were written before any such download existed
    # (DECISIONS.md, 2026-12-30). Until then, and whenever a line is missed, the file is the
    # study's table.
    monthly, agreement = _monthly_downloads(ctx, city["id"], rows, issues, area_check)
    from_monthly = bool(agreement and agreement["passes"])
    if from_monthly:
        rows = monthly.rows
    months = sorted({r["month"] for r in rows})
    pos = {m: i for i, m in enumerate(months)}
    cats = sorted({r["category"] for r in rows})
    share: dict[str, list] = {k: [None] * len(months) for k in cats}
    ratio: dict[str, list] = {k: [None] * len(months) for k in cats}
    zero: dict[str, int] = {k: 0 for k in cats}
    request: dict[str, str] = {}
    for r in rows:
        i = pos[r["month"]]
        share[r["category"]][i] = None if math.isnan(r["share"]) else r["share"]
        ratio[r["category"]][i] = (
            None if math.isnan(r["ratio_to_economy"]) else r["ratio_to_economy"]
        )
        zero[r["category"]] += r["zero_month_flag"]
        request[r["category"]] = r["source_request"]
    # The start month, by the same function as every pipeline-built city (gates.yml,
    # search.start_month_rule): the first month in which any of the nine term sets reads above
    # zero in any download of the area. Here that is every download the study made of it (its
    # requests A, B and C; only the nine sets' columns are read), every one-set download
    # staged for it, and every staged download of the three requests made for v3, whether or
    # not its figures are used. The study's downloads are fixed and read above zero from
    # their first month, so nothing is left out here; if that were ever not so, the table
    # would need the same trimming, and the build stops.
    gates.search_start_rule(ctx.gates)
    downloads_raw = load.trends_downloads()
    own = search_plan.study_index_sets().get(city["id"])
    every_own = {
        k: search_build.staged_every_index_pull(own[0], k, own[2][k]) if own else [] for k in issues
    }
    area_downloads = [
        dl for (c, _req), dls in sorted(downloads_raw.items()) if c == code for dl in dls
    ]
    # A set's own download is read as this city's, for its start month and its index, so it has
    # to be a download of the area the study pulled (the pipeline's build holds its cities to
    # the same in ``search_build.build_city``).
    elsewhere = sorted(
        {x.download.label for v in every_own.values() for x in v} - {terms["geo_labels"][code]}
    )
    if elsewhere:
        raise ValueError(
            f"{city['id']}: a set's own download names another area {elsewhere}, "
            f"not {terms['geo_labels'][code]!r}, the area the study pulled"
        )
    area_downloads += [x.download.values for v in every_own.values() for x in v]
    if monthly is not None:
        area_downloads += [x.download.values for x in monthly.every]
    start = start_month(area_downloads, issues)
    if start != months[0]:
        raise ValueError(
            f"{city['id']}: the search data start in {months[0]} but the first month "
            f"with a reading is {start}; the table is not trimmed"
        )
    begin = search_build.start_block(start, months)
    history = gates.search_history_check(begin["months_from_start"], ctx.gates)
    series = {
        k: {month_index(m): v for m, v in zip(months, share[k], strict=True) if v is not None}
        for k in issues
    }
    fct = {k: facts.share_facts(series[k]) for k in issues}
    ranks = _rank({k: (fct[k] or {}).get("mean_latest_12m") for k in issues})
    # The set's own index from the raw downloads of its request. Economy, the reference, is in
    # every request; its index comes from the first (A), as in the pipeline's search build.
    min_median = float(search_config.pulls()["index_min_median"])
    index = {}
    solo_of: dict[str, list[search_build.Pull]] = {}
    for k in issues:
        first = request[k].split("+")[0]
        # The set's own request, in its newest range with enough pulls (the pipeline's rule:
        # pulls of different ranges are never averaged).
        solo = search_build.complete_pulls(every_own[k])
        shared = (
            [x.download.values for x in monthly.pulls[first]]
            if from_monthly
            else downloads_raw[(code, first)]
        )
        index[k] = search_build.own_index(shared, first, solo, k, start)
        if solo:
            solo_of[k] = solo
    categories = {}
    for k in issues:
        zshare = num(zero[k] / len(months), 6)
        sparse = gates.search_sparse_check(zshare, ctx.gates)
        g = gates.gate([area_check, history, sparse])
        f = fct[k]
        if f is not None:
            f["rank_latest_12m"] = ranks[k]
        raw = terms["sets"][code][k]
        categories[k] = {
            "name": ctx.issue_name(k),
            "published": g["passes"],
            "gate": g,
            "terms": [t.strip() for t in raw.split(" + ")],
            "sparse": not sparse["passes"],
            "zero_month_share": zshare,
            "request": request[k],
            "share": share[k],
            "ratio_to_reference": ratio[k],
            "facts": f,
        }
        source, (mean, sd) = index[k]
        if index_fine_enough(mean, min_median):
            categories[k]["index"] = [num(mean.get(m), 6) for m in months]
            categories[k]["index_pull_sd"] = [num(sd.get(m), 6) for m in months]
            categories[k]["index_request"] = source
    rest = [k for k in cats if k not in issues]
    downloads = max(r["n_downloads"] for r in rows)
    own_read = [x for k in issues for x in every_own[k]]
    # Only the sets that keep the index their own request gives (its median clears the floor):
    # a set whose own index is too coarse has no index field in the file.
    own_indexed = {
        categories[k]["name"]: solo_of[k]
        for k in issues
        if k in solo_of and categories[k].get("index_request") == f"S-{k}"
    }
    if from_monthly:
        averaged = [x for v in monthly.pulls.values() for x in v]
        retrieved = list(_days(averaged))
        date_range = f"{months[0]}-01 {search_build.month_end(monthly.window)}"
    else:
        retrieved, date_range = list(cfg["retrieved_between"]), terms["date"]
    return {
        "contract_version": ctx.contract,
        "city": city["id"],
        "voice": "search",
        "published": any(c["published"] for c in categories.values()),
        "gate": gates.gate([area_check, history]),
        "area": {
            "name": area["name"],
            "scope": area["scope"],
            "must_be_named": area["scope"] != "city",
            "trends_geo": terms["geos"][code],
            "trends_label": terms["geo_labels"][code],
        },
        "method": {
            "source": cfg["source"],
            "retrieved_between": retrieved,
            "date_range": date_range,
            "start": begin,
            "pulls_averaged": downloads,
            "reference_set": cfg["reference_set"],
            "share": (
                "Each term set's Trends value is divided by the Economy set's value in the same "
                "request and averaged across downloads. A share is that ratio over the sum of "
                "the ratios of all the study's term sets."
            ),
            "term_sets_in_denominator": len(cats),
            "breaks": _attention_breaks(ctx, code, "search"),
            # (1.9) How the monthly downloads of the study's requests compare with the
            # study's published shares, once there are enough of them to compare.
            **({"study_agreement": agreement} if agreement is not None else {}),
        },
        "months": months,
        "categories": categories,
        "not_shown": {
            "labels": rest,
            "note": (
                "Term sets the study pulled that v3 does not show. They are part of the "
                "denominator, so the shares above do not sum to one."
            ),
            "share": [
                None
                if any(share[k][i] is None for k in rest)
                else num(sum(share[k][i] for k in rest), 9)
                for i in range(len(months))
            ],
        },
        "provenance": (
            _monthly_provenance(ctx, monthly, agreement, own_read, own_indexed)
            if from_monthly
            else _search_provenance(ctx, own_read, own_indexed, monthly, agreement)
        ),
    }


# ------------------------------------------------------------------ validation
def build_validation(ctx: Context, code: str) -> dict:
    city = ctx.by_code[code]
    vs = load.validation_summary()
    v = vs["cities"][code]
    lab = ctx.attention_cfg["news"]["labeling"]
    issues = ctx.issue_ids("news")
    cons = vs["consistency"]
    return {
        "contract_version": ctx.contract,
        "city": city["id"],
        "basis": BASIS,
        "status": vs["status"],
        "what_this_measures": vs["what_this_measures"],
        "note": (
            "The study checked labels with a second AI coder and a third pass. v3 asks for "
            "three coders from different model families and for publishers' own sections as a "
            "reference. Neither is in this file yet."
        ),
        "threshold": vs["threshold"],
        "coders": [
            {
                "role": "first",
                "model": lab["first_coder_model"],
                "model_details": _model_details(lab["first_coder_model"]),
                "reads": vs["first_coder"],
            },
            {
                "role": "second",
                "model": lab["second_coder_model"],
                "model_details": _model_details(lab["second_coder_model"]),
                "reads": vs["second_coder"],
            },
            {
                "role": "third pass",
                "model": lab["third_pass_model"],
                "model_details": _model_details(lab["third_pass_model"]),
                "reads": cons["third_pass"]["model_note"],
            },
        ],
        "sample": {
            "n_items": v["n_items"],
            "effective_n": num(v["effective_n"], 3),
            "by_language": v["spread"].get("by_language"),
            "by_period": v["spread"].get("by_period"),
            "by_outlet": v["spread"].get("by_outlet"),
        },
        "overall": {
            "kappa": v["overall_kappa"],
            "kappa_ci_low": v["overall_ci_low"],
            "kappa_ci_high": v["overall_ci_high"],
            "agreement": v["overall_agreement"],
        },
        "about_city": {
            "share_about_city": num(1 - v["not_about_city_share"], 6),
            "share_not_about_city": v["not_about_city_share"],
            "by_outlet": v["not_about_city_by_outlet"],
        },
        "categories": {
            k: {
                **_category_validation(ctx, code, k),
                "n_first": v["categories"][k]["n_first"],
                "n_second": v["categories"][k]["n_second"],
            }
            for k in issues
        },
        "consistency": {
            "first_coder_vs_larger_model": cons["first_coder_vs_larger_model"],
            "third_pass_kappa_vs_first": cons["third_pass"]["kappa_vs_first_all"],
            "third_pass_kappa_vs_second": cons["third_pass"]["kappa_vs_second_all"],
            "third_pass_n": cons["third_pass"]["n_all"],
        },
        "reference_sections": None,
        "audit_sample": None,
        "provenance": ctx.provenance("validation_summary.json", "model_versions.json"),
    }


# ------------------------------------------------------------------ whole build
def _monthly_freshness(ctx: Context, last_month: str, lag: int) -> dict:
    return freshness.monthly(
        ctx.as_of, last_month, lag, int(ctx.gates["official"]["stale_grace_months"])
    )


def _refresh_block() -> dict | None:
    """The monthly refresh's last run, from ``state/refresh.json`` (Thread 9)."""
    path = config.CONFIG_DIR.parent / "state" / "refresh.json"
    if not path.exists():
        return None
    import json  # noqa: PLC0415

    st = json.loads(path.read_text(encoding="utf-8"))
    return {
        "last_run": st.get("last_run"),
        "voices": {
            v: {"last_updated": x.get("last_updated"), "this_run": x.get("this_run")}
            for v, x in sorted(st.get("voices", {}).items())
        },
    }


def build_all() -> dict[str, str]:
    """Every data file as canonical text, keyed by its path under ``v3/data/``."""
    ctx = Context()
    news_publish.clear_cache()  # the kept news pull is read once per build
    docs: dict[str, dict] = {}
    published: dict[tuple[str, str, str], bool] = {}
    status_cities: dict = {}
    city_rows = []
    for city in ctx.cities:
        code, cid = city["study_code"], city["id"]
        official = {k: build_official(ctx, code, k) for k in ctx.issue_ids("official")}
        # The v3 news pull replaces the study's news and validation for a city once it has
        # been labeled and scored (inputs under v3/pipeline/inputs/news/); until then the
        # study's own published figures stand.
        pulled = news_publish.load_city(cid, ctx.contract)
        news = pulled["news"] if pulled else build_news(ctx, code)
        search = build_search(ctx, code)
        for k, doc in official.items():
            docs[f"official/{cid}/{k}.json"] = doc
            published[(cid, k, "official")] = doc["published"]
        docs[f"news/{cid}.json"] = news
        docs[f"search/{cid}.json"] = search
        docs[f"validation/{cid}.json"] = (
            pulled["validation"] if pulled else build_validation(ctx, code)
        )
        news_fresh = _monthly_freshness(
            ctx, news["months"][-1], ctx.gates["news"]["release_lag_months"]
        )
        search_fresh = _monthly_freshness(
            ctx, search["months"][-1], ctx.gates["search"]["release_lag_months"]
        )
        # The stale-data rule: a voice past its expected update hides itself (Thread 9).
        freshness.apply(news, news_fresh)
        freshness.apply(search, search_fresh)
        for k, c in news["categories"].items():
            published[(cid, k, "news")] = c["published"]
        for k, c in search["categories"].items():
            published[(cid, k, "search")] = c["published"]
        status_cities[cid] = {
            "official": {
                k: {
                    "indicator": doc["indicator"]["id"],
                    "published": doc["published"],
                    "failed_checks": [c["id"] for c in doc["gate"]["checks"] if not c["passes"]],
                    "freshness": doc["freshness"],
                }
                for k, doc in official.items()
            },
            "news": {
                "published": news["published"],
                "failed_checks": [c["id"] for c in news["gate"]["checks"] if not c["passes"]],
                "freshness": news_fresh,
            },
            "search": {
                "published": search["published"],
                "failed_checks": [c["id"] for c in search["gate"]["checks"] if not c["passes"]],
                "freshness": search_fresh,
            },
        }
        city_rows.append(
            {
                "id": cid,
                "name": city["name"],
                "name_long": city["name_long"],
                "name_local": city["name_local"],
                "country": city["country"],
                "coordinates": {
                    **city["coordinates"],
                    "source": "GeoNames, as held in the v2 gazetteer",
                },
                "boundary_source": None,
                "basis": BASIS,
                "study_name": CITY_NAMES[code],
                "voices": {
                    "official": {
                        "published": any(d["published"] for d in official.values()),
                        "issues_published": [k for k, d in official.items() if d["published"]],
                        "issues_with_data": [k for k, d in official.items() if d["components"]],
                        "area": (
                            f"Official statistics for {city['name_long']}. "
                            "Each indicator states the exact area it covers."
                        ),
                    },
                    "news": {
                        "published": news["published"],
                        "issues_published": [
                            k for k, c in news["categories"].items() if c["published"]
                        ],
                        "issues_with_data": list(news["categories"]),
                        "area": news["area"]["name"],
                        "gate": news["gate"],
                    },
                    "search": {
                        "published": search["published"],
                        "issues_published": [
                            k for k, c in search["categories"].items() if c["published"]
                        ],
                        "issues_with_data": list(search["categories"]),
                        "area": "Google searches in "
                        + ("the " if search["area"]["scope"] == "metro" else "")
                        + search["area"]["name"],
                    },
                },
            }
        )
    # Official data at scale (Thread 4): the global baseline and cities beyond the study's.
    extra = official_build.build_all(ctx.contract)
    docs.update(extra["docs"])
    city_rows.extend(extra["rows"])
    status_cities.update(extra["status"])
    # News and search beyond the study's cities (news/assemble.py, search/assemble.py): the
    # files of every city whose news or search passes its gate, a row for a passing city that
    # has no row yet, and the gate as measured for a city with a row whose voice did not pass.
    # A row can come from either voice, so each step is told about the rows of the other
    # before the voices and status entries are filled in: a city with a row for its searches
    # alone still says what its news came to, and the other way round.
    official_ids = {row["id"] for row in extra["rows"]}
    beyond = {
        "contract_version": ctx.contract,
        "gates_cfg": ctx.gates,
        "as_of": ctx.as_of,
        "study_ids": {c["id"] for c in ctx.cities},
    }
    pulled_news = news_assemble.build_all(
        with_rows=official_ids | search_assemble.published_ids(**beyond), **beyond
    )
    pulled_search = search_assemble.build_all(
        with_rows=official_ids | {city.id for city in pulled_news["new_cities"]}, **beyond
    )
    docs.update(pulled_news["docs"])
    docs.update(pulled_search["docs"])
    country_names = official_build.country_names()
    for city in [*pulled_news["new_cities"], *pulled_search["new_cities"]]:
        city_rows.append(official_build.city_row(city, country_names, {}))
        status_cities[city.id] = {"official": {}}
    for row in city_rows:
        if row["id"] in pulled_news["voices"]:
            row["voices"]["news"] = pulled_news["voices"][row["id"]]
        if row["id"] in pulled_search["voices"]:
            row["voices"]["search"] = pulled_search["voices"][row["id"]]
    for cid, entry in pulled_news["status"].items():
        status_cities[cid]["news"] = entry
    for cid, entry in pulled_search["status"].items():
        status_cities[cid]["search"] = entry
    # Alignment and gaps (Thread 7) are computed from the voice files built above, whatever
    # their basis, for every city that has a news or a search file.
    aligned = alignment_build.build(
        docs, [row["id"] for row in city_rows], ctx.issues, ctx.gates, ctx.contract
    )
    docs.update(aligned)
    alignment = aligned["alignment.json"]
    for row in city_rows:
        pairs = alignment["cities"].get(row["id"], {})
        row["voices"]["alignment"] = {
            "published": any(e["published"] for v in pairs.values() for e in v.values()),
        }
    docs["cities.json"] = {
        "contract_version": ctx.contract,
        "gates_frozen": bool(ctx.gates["frozen"]),
        "cities": city_rows,
        "provenance": ctx.combined_provenance("outlets.csv", "search_term_sets.json"),
    }
    docs["status.json"] = {
        "contract_version": ctx.contract,
        "data_version": str(ctx.release["data_version"]),
        "as_of": ctx.as_of,
        "gates_frozen": bool(ctx.gates["frozen"]),
        "note": (
            "A series is stale when as_of is past the day its next value was expected. "
            + (
                "The gates are frozen, so `published` here is final until the next data version."
                if ctx.gates["frozen"]
                else "The gates are the brief's starting values and are not frozen, so "
                "`published` here is provisional."
            )
        ),
        "cities": status_cities,
        "provenance": ctx.combined_provenance(),
    }
    refresh = _refresh_block()
    if refresh is not None:
        # Search is pulled on the Mac, not by the refresh run, so the run's state cannot know
        # when it was last brought up to date: that is the newest download in the search files.
        pulled = [
            d["method"]["retrieved_between"][1] for p, d in docs.items() if p.startswith("search/")
        ]
        if pulled and "search" in refresh["voices"]:
            refresh["voices"]["search"]["last_updated"] = max(pulled)
        docs["status.json"]["refresh"] = refresh
    docs["methods.json"] = build_methods(ctx)
    if pulled_news["summary"] is not None:
        docs["methods.json"]["news_pull"] = pulled_news["summary"]
    if pulled_search["summary"] is not None:
        docs["methods.json"]["search_pull"] = pulled_search["summary"]
    texts = {name: dumps(doc) for name, doc in sorted(docs.items())}
    m = load.manifest()
    manifest = {
        "contract_version": ctx.contract,
        "data_version": str(ctx.release["data_version"]),
        "as_of": ctx.as_of,
        "pipeline_version": __version__,
        "basis": BASIS,
        "inputs": {
            "repository": m["source_repository"],
            "commit": m["commit"],
            "path": m["source_path"],
            "results_generated_utc": m["results_generated_utc"],
            "files": {k: v["sha256"] for k, v in m["files"].items()},
            "official_snapshots": official_build.snapshot_hashes(),
        },
        "files": {
            name: {
                "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                "bytes": len(text.encode("utf-8")),
            }
            for name, text in texts.items()
        },
    }
    texts["manifest.json"] = dumps(manifest)
    return texts


def build_methods(ctx: Context) -> dict:
    """Thresholds and study results that Methods and About pages quote."""
    m = load.manifest()
    lab = ctx.attention_cfg["news"]["labeling"]
    return {
        "contract_version": ctx.contract,
        "gates": {k: v for k, v in ctx.gates.items() if k != "frozen"},
        "gates_frozen": bool(ctx.gates["frozen"]),
        "issues": [
            {"id": i["id"], "name": i["name"], "voices": list(i["voices"])} for i in ctx.issues
        ],
        "study": {
            "title": "Measuring What Matters",
            "repository": m["source_repository"],
            "commit": m["commit"],
            "results_generated_utc": m["results_generated_utc"],
            "note": (
                "Slopes are in standard deviations of attention change per standard deviation "
                "of official worsening. Recomputed here from the study's published yearly "
                "changes; tests check them against the study's results file."
            ),
            "bootstrap_reps": RP.REPS,
            "pooled": RP.main_block(),
            "pooled_without_2020_to_2022": RP.checks_block_subset("without_covid"),
            "counts": RP.counts_block(),
            "false_positive_check": load.results()["synthetic_tests"]["false_positive_check"],
        },
        "labeling": {
            "first_coder": {
                "model": lab["first_coder_model"],
                "model_details": _model_details(lab["first_coder_model"]),
                "prompt_version": lab["prompt_version"],
            },
            "second_coder": {
                "model": lab["second_coder_model"],
                "model_details": _model_details(lab["second_coder_model"]),
            },
            "third_pass": {
                "model": lab["third_pass_model"],
                "model_details": _model_details(lab["third_pass_model"]),
            },
        },
        "alignment": {
            "thresholds_file": "v3/pipeline/config/thresholds.yml",
            "thresholds_sha256": alignment_rules.thresholds_sha256(),
            "thresholds": alignment_rules.thresholds(),
            # What the method scored on made-up series, for pages that quote it.
            "calibration": {
                k: v
                for k, v in alignment_calibrate.load().items()
                if k in ("thresholds_values_sha256", "draws", "block_reps", "trials", "summary")
            },
        },
        "provenance": ctx.combined_provenance(
            "yearly_changes.csv", "results.json", "model_versions.json"
        ),
    }


def written_before(out_dir: Path) -> list[str]:
    """The files the last build wrote to ``out_dir`` and that are still there.

    Read from the folder's own manifest, which lists every file a build wrote. A path the
    contract does not know is left out, so a damaged or hand-edited manifest cannot name a
    file anywhere else. No manifest, or one that cannot be read, means nothing is known to
    be the build's.
    """
    from .. import contract

    try:
        listed = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))["files"]
    except (OSError, ValueError, KeyError, TypeError):
        return []
    if not isinstance(listed, dict):
        return []
    known = (rel for rel in listed if isinstance(rel, str) and contract.kind_of(rel))
    return sorted(rel for rel in known if (out_dir / rel).is_file())


def write_all(out_dir: Path) -> list[str]:
    """Build and write every file. Returns the paths written, relative to out_dir.

    A build goes over the folder the last one left. A file the last build wrote and this
    one no longer makes (the news of a city that stopped passing its gate, or went past
    its update) is removed: left in place it would be a series kept past its gate, and the
    folder would not match its own manifest. Nothing else is removed. A file no build
    wrote is not the build's to delete, whatever its name, and the validator names it.

    The manifest is the record of what a build wrote, so it is replaced last and in one
    step. A run that stops anywhere before that leaves the old record for the next run.
    """
    from .. import contract

    texts = build_all()
    stale = [rel for rel in written_before(out_dir) if rel not in texts]
    for name, text in texts.items():
        if name == "manifest.json":
            continue
        path = out_dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    schemas = [f"schemas/{n}" for n in contract.write_schemas(out_dir)]
    for rel in stale:
        path = out_dir / rel
        path.unlink(missing_ok=True)  # another build over the same folder may have been first
        # A city's folder of official files goes with its last file.
        if path.parent != out_dir:
            try:
                path.parent.rmdir()
            except OSError:
                pass  # not empty, or already gone
    if "manifest.json" in texts:
        out_dir.mkdir(parents=True, exist_ok=True)
        # Its own name for each run, so two builds over one folder do not take each other's.
        fresh = out_dir / f"manifest.json.{os.getpid()}.part"
        try:
            fresh.write_text(texts["manifest.json"], encoding="utf-8")
            os.replace(fresh, out_dir / "manifest.json")
        finally:
            fresh.unlink(missing_ok=True)
    return sorted(texts) + schemas
