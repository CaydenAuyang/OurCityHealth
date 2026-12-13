"""Write ``news/{city}.json`` and ``validation/{city}.json`` from a fresh pull (basis
``pipeline``), in contract 1.0 shape. Every figure is counted from labeled items here.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence

import numpy as np

from .. import facts, gates
from ..jsonio import num
from ..news_shares import log_ratio
from ..periods import month_index
from .coding import LABELS

SOURCE = "GDELT Global Knowledge Graph 2.0"
BASIS_NOTE = (
    "Pulled from GDELT by the v3 pipeline, labeled by the model named in method.labeling, and "
    "checked by three independent models and, where an address names one, against publishers' "
    "own sections."
)


def provenance(*files: str) -> dict:
    return {"basis": "pipeline", "note": BASIS_NOTE, "inputs": list(files)}


Counts = Mapping[tuple[str, str], Mapping[str, int]]  # (outlet, month) -> label -> items


def counts_from_items(items: Sequence[Mapping]) -> dict[tuple[str, str], Counter]:
    out: dict[tuple[str, str], Counter] = defaultdict(Counter)
    for it in items:
        if it.get("category") is not None:
            out[(it["outlet"], it["month"])][it["category"]] += 1
    return out


def city_month_counts(
    counts: Counts, labels: Sequence[str], outlet_volume: Mapping[tuple[str, str], int] | None
) -> dict[str, dict]:
    """``news_shares.city_month`` computed from label counts instead of items. Same result
    (a test checks); used because a city's labeled items are not kept in the repo."""
    by_month: dict[str, list[str]] = defaultdict(list)
    shares: dict[tuple[str, str], dict[str, float]] = {}
    n: dict[tuple[str, str], int] = {}
    for (outlet, month), c in counts.items():
        total = sum(c.values())
        if total == 0:
            continue
        unknown = set(c) - set(labels)
        if unknown:
            raise ValueError(f"unknown label: {sorted(unknown)[0]!r}")
        n[(outlet, month)] = total
        shares[(outlet, month)] = {k: c.get(k, 0) / total for k in labels}
        by_month[month].append(outlet)
    out: dict[str, dict] = {}
    for month in sorted(by_month):
        outlets = sorted(by_month[month])
        share = {k: sum(shares[(o, month)][k] for o in outlets) / len(outlets) for k in labels}
        rate = None
        if outlet_volume is not None and all((o, month) in outlet_volume for o in outlets):
            rate = {
                k: sum(shares[(o, month)][k] * outlet_volume[(o, month)] for o in outlets)
                / len(outlets)
                for k in labels
            }
        out[month] = {
            "n_items": sum(n[(o, month)] for o in outlets),
            "n_outlets": len(outlets),
            "share": share,
            "rate_per_outlet": rate,
        }
    return out


def monthly_panel(counts: Counts, outlets: Sequence[str], months: Sequence[str]) -> dict[str, dict]:
    """Per month: labeled items, outlets with at least one labeled item, and missing outlets."""
    n: Counter = Counter()
    present: dict[str, set] = defaultdict(set)
    for (outlet, month), c in counts.items():
        k = sum(c.values())
        if k:
            n[month] += k
            present[month].add(outlet)
    return {
        m: {
            "n_items": n.get(m, 0),
            "n_outlets": len(present[m]),
            "missing": sorted(set(outlets) - present[m]),
        }
        for m in months
    }


def outlet_set_changes(per_month: Mapping[str, Mapping], outlets: Sequence[str]) -> list[dict]:
    """Months where the set of outlets present differs from the month before.

    One entry per change: the month, outlets that joined and outlets that left."""
    out = []
    prev = None
    for m in sorted(per_month):
        present = set(outlets) - set(per_month[m]["missing"])
        if prev is not None and present != prev:
            out.append(
                {"month": m, "joined": sorted(present - prev), "left": sorted(prev - present)}
            )
        prev = present
    return out


def breaks_from_changes(changes: Sequence[Mapping]) -> list[dict]:
    """The contract's ``method.breaks`` (years and a note), one entry per year with changes."""
    by_year: dict[int, list[str]] = defaultdict(list)
    for c in changes:
        parts = []
        if c["joined"]:
            parts.append("joined: " + ", ".join(c["joined"]))
        if c["left"]:
            parts.append("left: " + ", ".join(c["left"]))
        by_year[int(c["month"][:4])].append(f"{c['month']} ({'; '.join(parts)})")
    return [
        {"years": [y], "note": "Outlet set changed in " + "; ".join(v) + "."}
        for y, v in sorted(by_year.items())
    ]


def _rolling(values: Sequence[float | None], window: int) -> list[float | None]:
    out: list[float | None] = []
    for i in range(len(values)):
        w = [v for v in values[max(0, i - window + 1) : i + 1] if v is not None]
        out.append(float(np.mean(w)) if i >= window - 1 and len(w) >= window * 3 // 4 else None)
    return out


def _year_change(values: Sequence[float | None]) -> tuple[float | None, float | None]:
    """(latest 12 months' mean minus the 12 before, latest 12 months' mean)."""
    idx = [i for i, v in enumerate(values) if v is not None]
    if not idx:
        return None, None
    last = idx[-1]
    recent = [values[i] for i in idx if last - 12 < i <= last]
    prior = [values[i] for i in idx if last - 24 < i <= last - 12]
    mr = float(np.mean(recent))
    if len(prior) < 9:
        return None, mr
    return mr - float(np.mean(prior)), mr


def stable_panel_check(
    counts: Counts,
    *,
    outlets: Sequence[str],
    months: Sequence[str],
    issues: Sequence[str],
    rule: Mapping,
) -> dict:
    """Does the published share (all panel outlets present each month) tell the same story
    as one built only from outlets present in nearly every month?

    The stable series uses outlets with labeled items in at least ``min_months_share`` of
    the months; it needs ``min_outlets`` of them, or nothing can be checked and every issue
    fails. Per issue the two agree when both hold:

    - their 12-month rolling means correlate at ``min_rolling_corr`` or more, and
    - the change shown on the page (latest 12 months' mean minus the 12 before) has the same
      sign in both, unless both changes are smaller than ``small_change_share`` of the
      published series' latest 12-month mean (no change either way).
    """
    present: dict[str, int] = Counter()
    for (o, m), c in counts.items():
        if sum(c.values()) and m in months:
            present[o] += 1
    need = rule["min_months_share"] * len(months)
    stable = sorted(o for o in outlets if present.get(o, 0) >= need)
    base = {
        "stable_outlets": stable,
        "min_months_share": rule["min_months_share"],
        "rule": (
            "Agree when 12-month rolling means correlate at "
            f"{rule['min_rolling_corr']} or more and the latest 12-month change has the same "
            f"sign (changes under {rule['small_change_share']:.0%} of the level count as none)."
        ),
    }
    if len(stable) < rule["min_outlets"]:
        return {
            **base,
            "checkable": False,
            "note": (
                f"{len(stable)} outlets are present in {rule['min_months_share']:.0%} of months; "
                f"{rule['min_outlets']} are needed to check the series, so no issue publishes."
            ),
            "issues": {k: {"agrees": False} for k in issues},
        }
    full = city_month_counts(counts, LABELS, None)
    sub = city_month_counts({k: v for k, v in counts.items() if k[0] in stable}, LABELS, None)
    out = {}
    for k in issues:
        a = [full[m]["share"][k] if m in full else None for m in months]
        b = [sub[m]["share"][k] if m in sub else None for m in months]
        ra, rb = _rolling(a, 12), _rolling(b, 12)
        pairs = [(x, y) for x, y in zip(ra, rb, strict=True) if x is not None and y is not None]
        corr = None
        if len(pairs) >= 12:
            xs, ys = np.array(pairs).T
            if xs.std() > 0 and ys.std() > 0:
                corr = float(np.corrcoef(xs, ys)[0, 1])
        ca, level = _year_change(a)
        cb, _ = _year_change(b)
        small = rule["small_change_share"] * (level or 0)
        if ca is None and cb is None:
            same_direction = True  # under two years: no change is shown, so none to compare
        elif ca is None or cb is None:
            same_direction = False
        elif abs(ca) < small and abs(cb) < small:
            same_direction = True
        else:
            same_direction = (ca > 0) == (cb > 0) and abs(ca) >= small and abs(cb) >= small
        agrees = corr is not None and corr >= rule["min_rolling_corr"] and same_direction
        out[k] = {
            "rolling_corr": num(corr, 4) if corr is not None else None,
            "change_published": num(ca, 6) if ca is not None else None,
            "change_stable": num(cb, 6) if cb is not None else None,
            "same_direction": same_direction,
            "agrees": agrees,
        }
    return {**base, "checkable": True, "issues": out}


def gate_measures(per_month: Mapping[str, Mapping], since: str, need_outlets: int) -> dict:
    recent = [v for m, v in sorted(per_month.items()) if m >= since]
    if not recent:
        return {"min_outlets": None, "months_below": None, "median_items": None}
    return {
        "min_outlets": min(v["n_outlets"] for v in recent),
        "months_below": sum(1 for v in recent if v["n_outlets"] < need_outlets),
        "median_items": float(np.median([v["n_items"] for v in recent])),
    }


def _rank(values: dict[str, float | None]) -> dict[str, int | None]:
    order = sorted((k for k, v in values.items() if v is not None), key=lambda k: -values[k])
    return {k: (order.index(k) + 1 if k in order else None) for k in values}


def category_validation(city_val: Mapping | None, issue: str, threshold: float) -> dict:
    """The contract's per-category validation block from a scored city (all languages)."""
    if not city_val:
        return {
            "passes": False,
            "decision": "dropped",
            "kappa": None,
            "kappa_ci_low": None,
            "kappa_ci_high": None,
            "passed_first_test": False,
            "kappa_retest": None,
            "kappa_fresh_sample": None,
            "caution": False,
            "threshold": threshold,
        }
    langs = city_val["by_language"]
    passes = city_val["decision"][issue]
    # The figure shown is the lowest kappa across the city's languages: the one that decides.
    worst = None
    for v in langs.values():
        if not v.get("decides", True):
            continue  # too small to sample; reported, does not decide
        c = v["categories"].get(issue) or {}
        if c.get("kappa") is None:
            worst = None
            break
        if worst is None or c["kappa"] < worst["kappa"]:
            worst = c
    interval = (worst or {}).get("kappa_interval") or [None, None]
    return {
        "passes": passes,
        "decision": "kept" if passes else "dropped",
        "kappa": None if worst is None else worst["kappa"],
        "kappa_ci_low": interval[0],
        "kappa_ci_high": interval[1],
        "passed_first_test": passes,
        "kappa_retest": None,
        "kappa_fresh_sample": None,
        "caution": False,
        "threshold": threshold,
    }


# An outlet whose labeled stories fall outside the nine issues this often is named in the
# panel's description, so "local outlets" does not oversell a panel that is half music, arts
# or sports media (number audit F3, 2026-12-13). Wording only: no share or gate uses it.
ISSUE_POOR_SHARE = 0.9
# Small counts in words, worked out and never typed, as the site writes its own.
_COUNT_WORDS = "no one two three four five six seven eight nine ten eleven twelve".split()


def panel_area_name(panel: Sequence[Mapping], counts: Counts, issue_ids: Sequence[str]) -> str:
    """How a city page names its outlet panel."""
    names = [o["name"] for o in panel]
    n = len(panel)
    area = (
        f"{n} local outlets: {', '.join(names[:-1])} and {names[-1]}"
        if 1 < n <= 4
        else f"{n} local outlets"
    )
    totals: dict[str, Counter] = defaultdict(Counter)
    for (outlet, _month), c in counts.items():
        totals[outlet].update(c)
    issues = set(issue_ids)
    if not issues:
        return area  # nothing to compare an outlet's stories against
    n_issues = _COUNT_WORDS[len(issues)] if len(issues) < len(_COUNT_WORDS) else str(len(issues))
    poor = 0
    for o in panel:
        c = totals.get(o["id"])
        total = sum(c.values()) if c else 0
        if total and sum(v for k, v in c.items() if k not in issues) / total >= ISSUE_POOR_SHARE:
            poor += 1
    if poor == 1:
        area += f", 1 of which rarely covers any of the {n_issues} issues"
    elif poor > 1:
        area += f", {poor} of which rarely cover any of the {n_issues} issues"
    return area


def build_news(
    *,
    city_id: str,
    contract_version: str,
    issues: Sequence[Mapping],
    gates_cfg: Mapping,
    panel: Sequence[Mapping],
    counts: Counts,
    outlet_volume: Mapping[tuple[str, str], int],
    months: Sequence[str],
    city_val: Mapping | None,
    retrieved_between: Sequence[str],
    labeling: Mapping,
    city_filter: str,
) -> dict:
    ncfg = gates_cfg["news"]
    outlet_ids = [o["id"] for o in panel]
    per_month = monthly_panel(counts, outlet_ids, months)
    meas = gate_measures(per_month, ncfg["outlets_since"], ncfg["min_outlets_every_month"])
    about = None if not city_val else city_val.get("share_about_city")
    gate = gates.news_gate(
        min_outlets=meas["min_outlets"],
        months_below=meas["months_below"],
        median_items=meas["median_items"],
        share_about_city=about,
        cfg=gates_cfg,
    )
    cm = city_month_counts(counts, LABELS, outlet_volume)
    issue_ids = [i["id"] for i in issues if "news" in i["voices"]]
    changes = outlet_set_changes(per_month, outlet_ids)
    stability = stable_panel_check(
        counts, outlets=outlet_ids, months=months, issues=issue_ids, rule=ncfg["stable_panel"]
    )
    share = {k: [num(cm[m]["share"][k], 9) if m in cm else None for m in months] for k in LABELS}
    rate = {
        k: [
            num(cm[m]["rate_per_outlet"][k], 6)
            if m in cm and cm[m]["rate_per_outlet"] is not None
            else None
            for m in months
        ]
        for k in LABELS
    }
    series = {
        k: {month_index(m): v for m, v in zip(months, share[k], strict=True) if v is not None}
        for k in issue_ids
    }
    fct = {k: facts.share_facts(series[k]) for k in issue_ids}
    ranks = _rank({k: (fct[k] or {}).get("mean_latest_12m") for k in issue_ids})
    names = {i["id"]: i["name"] for i in issues}
    categories = {}
    for k in issue_ids:
        v = category_validation(city_val, k, ncfg["min_kappa"])
        f = fct[k]
        if f is not None:
            f["rank_latest_12m"] = ranks[k]
        categories[k] = {
            "name": names[k],
            "published": gate["passes"] and v["passes"] and stability["issues"][k]["agrees"],
            "validation": v,
            "share": share[k],
            "rate_per_outlet": rate[k],
            "log_ratio": [None if s is None else num(log_ratio(s), 9) for s in share[k]],
            "facts": f,
        }
    rest = [k for k in LABELS if k not in issue_ids]
    area = panel_area_name(panel, counts, issue_ids)
    hand = [o["name"] for o in panel if o.get("selected_by") == "hand"]
    note = "Outlets were chosen by rule from GDELT (config/news.yml)." + (
        f" Hand-listed sections: {', '.join(hand)}." if hand else ""
    )
    return {
        "contract_version": contract_version,
        "city": city_id,
        "voice": "news",
        "published": gate["passes"] and any(c["published"] for c in categories.values()),
        "gate": gate,
        "area": {"name": area, "scope": "panel"},
        "panel": {
            "outlets": [
                {
                    "id": o["id"],
                    "name": o["name"],
                    "domain": o["host"],
                    "number_only_addresses": bool(o.get("number_only_addresses")),
                }
                for o in panel
            ],
            "city_filter": city_filter,
            "note": note,
        },
        "method": {
            "source": SOURCE,
            "retrieved_between": list(retrieved_between),
            "share": (
                "Each category's share of labeled items, computed per outlet per month and "
                "averaged across outlets with equal weights. The denominator is every labeled "
                "item, including items that describe no civic problem."
            ),
            "rate_per_outlet": (
                "Estimated items about the category per outlet per month: each outlet's share "
                "times its items that month after the city filter, averaged across outlets."
            ),
            "log_ratio": "The natural log of the share over one minus the share.",
            "labeling": dict(labeling),
            "breaks": breaks_from_changes(changes),
        },
        "months": list(months),
        "n_items": [per_month[m]["n_items"] for m in months],
        "n_outlets": [per_month[m]["n_outlets"] for m in months],
        "outlets_missing": {m: v["missing"] for m, v in per_month.items() if v["missing"]},
        "categories": categories,
        "not_shown": {
            "labels": rest,
            "note": (
                "Labels v3 does not show. Their shares are part of the denominator, so the "
                "shares above do not sum to one."
            ),
            "share": [
                None if share[rest[0]][i] is None else num(sum(share[k][i] for k in rest), 9)
                for i in range(len(months))
            ],
        },
        "provenance": provenance("news_items_labeled", "news_monthly_counts", "news_validation"),
    }


def build_validation(
    *,
    city_id: str,
    contract_version: str,
    threshold: float,
    city_val: Mapping,
    coders: Sequence[Mapping],
    sample_rows: Sequence[Mapping],
    sections: Mapping | None,
    audit: Mapping | None,
    issues: Sequence[str],
    stability: Mapping | None = None,
) -> dict:
    langs = city_val["by_language"]
    # The headline figures are those of the largest sample among the language groups that
    # decide. The small-language group does not decide, and it can hold the most rows once a
    # pruned language's rows are counted in it (DECISIONS.md, News, 2026-12-12).
    main = max(langs, key=lambda k: (bool(langs[k].get("decides", True)), langs[k]["n_items"]))
    m = langs[main]
    main_is_largest = m["n_items"] == max(v["n_items"] for v in langs.values())
    by_outlet: dict[str, list] = defaultdict(list)
    for r in sample_rows:
        by_outlet[r["outlet"]].append(r.get("not_about_city", False))
    cats = {}
    for k in issues:
        v = category_validation(city_val, k, threshold)
        c = m["categories"].get(k, {})
        cats[k] = {**v, "n_first": c.get("n_labeler", 0), "n_second": c.get("n_reference", 0)}
    about = city_val.get("share_about_city")
    return {
        "contract_version": contract_version,
        "city": city_id,
        "basis": "pipeline",
        "status": "final",
        "what_this_measures": (
            "How often the labeler, which saw only the headline words in each web address and "
            "GDELT's topic tags, agrees with three independent models that read the real "
            "headline and opening lines. The reference is the label at least two of the three "
            "gave."
        ),
        # The second check needs an address that names a section. A city where none does
        # must not say the check was made (reference_sections.n_with_section).
        "note": (
            (
                "Checked by three independent models and against publishers' own sections. "
                if (sections or {}).get("n_with_section")
                else "Checked by three independent models. No story here could be matched to "
                "a section of its publisher, so the labels could not be checked against "
                "publishers' own sections. "
            )
            + "Figures above are for the largest language sample"
            + ("" if main_is_largest else " among the languages that decide")
            + f" ({main}); consistency.by_language has every language."
        ),
        "threshold": threshold,
        "coders": list(coders),
        "sample": {
            "n_items": sum(v["n_items"] for v in langs.values()),
            "effective_n": None,
            "by_language": {k: v["n_items"] for k, v in langs.items()},
            "by_period": dict(Counter(r["period"] for r in sample_rows)),
            "by_outlet": {o: len(v) for o, v in by_outlet.items()},
        },
        "overall": {
            "kappa": m["overall_kappa"],
            "kappa_ci_low": (m.get("overall_kappa_interval") or [None, None])[0],
            "kappa_ci_high": (m.get("overall_kappa_interval") or [None, None])[1],
            "agreement": m["overall_agreement"],
        },
        "about_city": {
            "share_about_city": about,
            "share_not_about_city": None if about is None else num(1 - about, 6),
            "by_outlet": {
                o: {"n": len(v), "share_not_about_city": num(sum(v) / len(v), 6)}
                for o, v in sorted(by_outlet.items())
            },
        },
        "categories": cats,
        "consistency": {
            "by_language": {
                k: {
                    "n_items": v["n_items"],
                    "n_no_majority": v["n_no_majority"],
                    "overall_kappa": v["overall_kappa"],
                    "coder_pair_kappa": v.get("coder_pair_kappa"),
                    "share_about_city": v.get("share_about_city"),
                    "decides": v.get("decides", True),
                    "categories": v["categories"],
                }
                for k, v in langs.items()
            },
            "stable_panel": dict(stability) if stability else None,
        },
        "reference_sections": sections,
        "audit_sample": audit,
        "provenance": provenance("news_validation_sample", "news_coder_labels"),
    }
