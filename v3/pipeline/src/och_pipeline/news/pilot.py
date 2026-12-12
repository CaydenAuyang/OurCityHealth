"""The location-rule pilot (DECISIONS.md, News, 2026-12-12): rules D1 and D2 measured on the
coded validation samples, with both checks fixed before any result.

First check (the news gate, unchanged): at least ``min_share`` of kept items are about the city.
Second check: what the filter throws away. Per city, over the coded validation sample weighted
back to the full labeled sample (the same rake weights ``validation.score`` uses, languages
weighted by their labeled items as in ``validation.share_about_city``):

- the share of dropped items that are about the city, and the share of about-city items kept;
- the category mix (coders' majority category) of kept about-city items against all about-city
  items: the total variation distance, and each issue's difference.

A city passes the second check when the distance is at most ``max_tvd`` and no issue's share
moves by more than ``max_issue_diff``. Counts only; no article text.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence

import numpy as np

from ..agreement import rake_weights
from .validation import majority

# The mix compared: the eight issues, governance, and everything else as one group.
ISSUES = [
    "safety",
    "economy",
    "housing",
    "transport",
    "environment",
    "health",
    "education",
    "cost_of_living",
    "governance",
]
OTHER = "other"
MIX = [*ISSUES, OTHER]
# A category with fewer about-city items than this in a city's sample moves by chance. It is
# flagged in the results. The flag changes no pass or fail (DECISIONS.md, News, 2026-12-12).
SMALL_CATEGORY = 10


def mix_label(category: str) -> str:
    return category if category in ISSUES else OTHER


def tvd(p: Mapping[str, float], q: Mapping[str, float]) -> float:
    keys = set(p) | set(q)
    return 0.5 * sum(abs(p.get(k, 0.0) - q.get(k, 0.0)) for k in keys)


def _mix(cats: Sequence[str], w: np.ndarray) -> dict[str, float]:
    tot = float(w.sum())
    out = dict.fromkeys(MIX, 0.0)
    if tot <= 0:
        return out
    for c, wi in zip(cats, w, strict=True):
        out[mix_label(c)] += float(wi) / tot
    return out


def city_rows(
    sample: Sequence[Mapping],
    pool: Sequence[Mapping],
    groups: Mapping[str, str],
    coders: Sequence[str],
) -> tuple[list[dict], np.ndarray]:
    """The city's coded rows with a reference category, and their weights.

    Within a language group the weights are ``validation.score``'s rake weights; across groups
    each group counts in proportion to its labeled items."""
    rows_out: list[dict] = []
    weights: list[np.ndarray] = []
    lang_n = Counter(groups[x["lang"]] for x in pool)
    for lang in sorted({x["lang_group"] for x in sample}):
        lp = [x for x in pool if groups[x["lang"]] == lang]
        rows = [
            r
            for r in sample
            if r["lang_group"] == lang and all(r.get(f"{c}_category") for c in coders)
        ]
        refs = [majority([r[f"{c}_category"] for c in coders]) for r in rows]
        rows_k = [{**r, "ref": ref} for r, ref in zip(rows, refs, strict=True) if ref is not None]
        if not rows_k:
            continue
        w = rake_weights(
            [r["category"] for r in rows_k],
            Counter(x["category"] for x in lp),
            [r["outlet"] for r in rows_k],
            Counter(x["outlet"] for x in lp),
        )
        w = w / w.sum() * lang_n[lang]
        rows_out.extend(rows_k)
        weights.append(w)
    return rows_out, (np.concatenate(weights) if weights else np.zeros(0))


def evaluate(
    rows: Sequence[Mapping],
    w: np.ndarray,
    kept: Sequence[bool],
    coders: Sequence[str],
    *,
    min_share: float,
    max_tvd: float,
    max_issue_diff: float,
) -> dict:
    """Both checks for one city and one rule. ``kept`` lines up with ``rows``."""
    k = np.asarray(kept, dtype=bool)
    about = np.array(
        [majority([r.get(f"{c}_about_city") for c in coders]) != "no" for r in rows], dtype=bool
    )
    cats = [r["ref"] for r in rows]
    W = float(w.sum())
    wk, wd = float(w[k].sum()), float(w[~k].sum())
    wa = float(w[about].sum())
    wka = float(w[k & about].sum())
    out: dict = {
        "n_items": len(rows),
        "n_kept": int(k.sum()),
        # The weights behind the shares, so cities can be pooled (point 4 of the second check).
        "weight": round(W, 6),
        "weight_kept": round(wk, 6),
        "weight_about": round(wa, 6),
        "weight_kept_about": round(wka, 6),
        "share_kept": round(wk / W, 6) if W else None,
        "share_about_all": round(wa / W, 6) if W else None,
        "share_about_kept": round(float(w[k & about].sum()) / wk, 6) if wk else None,
        "share_about_dropped": round(float(w[~k & about].sum()) / wd, 6) if wd else None,
        "recall_about": round(float(w[k & about].sum()) / wa, 6) if wa else None,
    }
    all_mix = _mix([c for c, a in zip(cats, about, strict=True) if a], w[about])
    kept_mix = _mix([c for c, a, x in zip(cats, about, k, strict=True) if a and x], w[about & k])
    diffs = {c: round(kept_mix[c] - all_mix[c], 6) for c in MIX}
    out["mix_all"] = {c: round(v, 6) for c, v in all_mix.items()}
    out["mix_kept"] = {c: round(v, 6) for c, v in kept_mix.items()}
    out["mix_diff"] = diffs
    has_kept_about = bool((about & k).any())
    out["tvd"] = round(tvd(kept_mix, all_mix), 6) if has_kept_about else None
    out["max_issue_diff"] = round(max(abs(diffs[c]) for c in ISSUES), 6) if has_kept_about else None
    s1 = out["share_about_kept"]
    out["passes_first"] = s1 is not None and s1 >= min_share
    out["passes_second"] = (
        out["tvd"] is not None and out["tvd"] <= max_tvd and out["max_issue_diff"] <= max_issue_diff
    )
    # What the second check rests on: how many about-city items each category has in the
    # sample, which issues moved past the limit, and whether those are all small categories.
    n_about = Counter(mix_label(c) for c, a in zip(cats, about, strict=True) if a)
    out["n_about"] = {c: int(n_about.get(c, 0)) for c in MIX}
    out["small_categories"] = [c for c in ISSUES if 0 < n_about.get(c, 0) < SMALL_CATEGORY]
    over = [c for c in ISSUES if abs(diffs[c]) > max_issue_diff] if has_kept_about else []
    out["issues_over_limit"] = over
    out["fails_only_on_small_categories"] = (
        not out["passes_second"]
        and out["tvd"] is not None
        and out["tvd"] <= max_tvd
        and bool(over)
        and all(c in out["small_categories"] for c in over)
    )
    return out


def pooled(results: Mapping[str, Mapping], rule: str) -> dict | None:
    """One rule's figures over every city's items together, each city counting by its labeled
    items. None when the results were written before the weights were kept."""
    rs = [results[c][rule] for c in sorted(results)]
    if not rs or any("weight_about" not in r for r in rs):
        return None
    W = sum(r["weight"] for r in rs)
    wk = sum(r["weight_kept"] for r in rs)
    wa = sum(r["weight_about"] for r in rs)
    wka = sum(r["weight_kept_about"] for r in rs)
    mix_all = {
        c: sum(r["weight_about"] * r["mix_all"][c] for r in rs) / wa if wa else 0.0 for c in MIX
    }
    mix_kept = {
        c: sum(r["weight_kept_about"] * r["mix_kept"][c] for r in rs) / wka if wka else 0.0
        for c in MIX
    }
    diffs = {c: mix_kept[c] - mix_all[c] for c in MIX}
    largest = max(ISSUES, key=lambda c: abs(diffs[c]))
    return {
        "share_kept": round(wk / W, 6) if W else None,
        "share_about_kept": round(wka / wk, 6) if wk else None,
        "share_about_dropped": round((wa - wka) / (W - wk), 6) if W - wk > 0 else None,
        "recall_about": round(wka / wa, 6) if wa else None,
        "mix_all": mix_all,
        "mix_kept": mix_kept,
        "tvd": round(tvd(mix_kept, mix_all), 6) if wka else None,
        "largest_issue": largest,
        "max_issue_diff": round(abs(diffs[largest]), 6) if wka else None,
    }


def count_check(
    row: Mapping[str, str],
    rule: str,
    kind: str = "rerun",
    *,
    min_outlets: int = 3,
    min_median_items: int = 300,
) -> bool:
    """The news gate's two count checks (outlets every month, median items; the values are the
    gate's, passed in from ``gates.yml``) on the estimate in ``docs/news/pilot_d_counts.csv``
    for one rule: ``rerun`` is a draw refilled from the kept articles, ``sample`` is today's
    sample with dropped items removed."""
    o = float(row[f"outlets_min_{rule}_{kind}"])
    m = float(row[f"median_items_{rule}_{kind}"])
    return o >= min_outlets and m >= min_median_items


COUNT_KINDS = ("now", "d1_sample", "d2_sample", "d1_rerun", "d2_rerun")
COUNT_FIELDS = [
    "city",
    *(f"{m}_{k}" for k in COUNT_KINDS for m in ("outlets_min", "median_items")),
    *(f"items_{k}" for k in COUNT_KINDS),
]


def refill(available: int, sampled: int, kept: int, cap: int) -> int:
    """Items an outlet-month would hold in a rerun whose draw takes only what a rule keeps.

    ``available`` articles passed today's filter, ``sampled`` of them were drawn (the smaller of
    the cap and what was available) and ``kept`` of those pass the rule. When every article was
    sampled the answer is known: ``kept``. Otherwise the kept share of the sample is applied to
    all the articles and the cap is applied again, so the result is never below ``kept``."""
    if sampled <= 0:
        return 0
    if available <= sampled:
        return kept
    return max(kept, min(cap, math.floor(available * kept / sampled + 0.5)))


def count_checks(
    items: Iterable[Mapping],
    flags: Mapping[tuple[str, str], tuple[bool, bool]],
    available: Mapping[tuple[str, str, str], int],
    caps: Mapping[str, int],
    months: Sequence[str],
    since: str,
) -> dict[str, dict]:
    """The news gate's two count measures per city (fewest outlets in any month, median items a
    month, from ``since``) five ways: today's labeled items, those items with each rule's drops
    removed, and each rule on a rerun's draw (``refill`` per outlet-month). ``flags`` gives D1
    and D2 per (city, item id); ``available`` the articles per (city, outlet, month) after
    today's filter. Measured with the gate's own functions."""
    from . import build as B  # noqa: PLC0415

    per: dict[str, dict] = defaultdict(lambda: defaultdict(lambda: [0, 0, 0]))
    for it in items:
        d1, d2 = flags[(it["city"], it["item_id"])]
        k = per[it["city"]][(it["outlet"], it["month"])]
        k[0] += 1
        k[1] += bool(d1)
        k[2] += bool(d2)
    out = {}
    for city in sorted(per):
        series: dict[str, dict] = {kind: {} for kind in COUNT_KINDS}
        for (outlet, month), (n0, n1, n2) in per[city].items():
            a = available[(city, outlet, month)]
            key = (outlet, month)
            series["now"][key] = n0
            series["d1_sample"][key] = n1
            series["d2_sample"][key] = n2
            series["d1_rerun"][key] = refill(a, n0, n1, caps[city])
            series["d2_rerun"][key] = refill(a, n0, n2, caps[city])
        row: dict = {"city": city}
        for kind, s in series.items():
            per_month = B.monthly_panel({k: {"n": v} for k, v in s.items()}, [], months)
            m = B.gate_measures(per_month, since, 0)
            median = m["median_items"] or 0.0
            row[f"outlets_min_{kind}"] = m["min_outlets"] or 0
            row[f"median_items_{kind}"] = int(median) if float(median).is_integer() else median
            row[f"items_{kind}"] = sum(v["n_items"] for mo, v in per_month.items() if mo >= since)
        out[city] = {f: row[f] for f in COUNT_FIELDS}
    return out


def tally_flags(rows: Iterable[tuple[int, int, bool, bool, bool]]) -> dict[str, int]:
    """What a flag table holds, from (city-level mentions, in-city mentions, D1, D2, no record
    matched) per item, and how many rows break the rules as written: D2 is exactly "at least
    two in-city mentions and at least half of the city-level mentions", and D1 needs an in-city
    mention."""
    t = dict.fromkeys(
        ("rows", "no_match", "no_in_city", "d1", "d2", "d1_without_in_city", "d2_not_as_written"),
        0,
    )
    for n_level, n_in, d1, d2, no_match in rows:
        t["rows"] += 1
        t["no_match"] += bool(no_match)
        t["no_in_city"] += n_in == 0
        t["d1"] += bool(d1)
        t["d2"] += bool(d2)
        t["d1_without_in_city"] += bool(d1) and n_in == 0
        t["d2_not_as_written"] += bool(d2) != (n_in >= 2 and n_in * 2 >= n_level)
    return t


LIMITS_TEXT = "\n".join(
    [
        "## How to read this",
        "",
        "- These are not counts of cities that would publish. A category also needs kappa of "
        "0.61 or more in every deciding language, and the stable-panel check. A rerun would "
        "measure both again on its own draw.",
        "- The first and second checks use the coded validation sample: the items whose pages "
        "could be read, a few hundred a city. Small categories move by chance. A category with "
        "fewer than {small} about-city items in a city's sample is listed in the results file "
        "as a small category, and the thresholds are not loosened for it.",
        "- The count checks for D1 and D2 are an estimate of a rerun's draw, not a draw. Where "
        "an outlet's month was sampled whole the count is exact. Where it was capped, the kept "
        "share of the sample is applied to all its articles and the cap is applied again. With "
        "no filter every coded city passes them, because only cities that pass were sampled "
        "for coding.",
        "- The three test cities' count rows come from the test run, like their kept results.",
        "- The pilot reads one GDELT record per address, the earliest. Today's filter keeps an "
        "address on its earliest record that names the city. Where the two differ the record "
        "read has no in-city mention, and both rules drop the item.",
    ]
)


def report(
    results: Mapping[str, Mapping],
    counts: Mapping[str, Mapping[str, str]],
    *,
    flags: Mapping[str, Mapping[str, int]] | None = None,
    min_outlets: int = 3,
    min_median_items: int = 300,
) -> str:
    """The pilot's summary as Markdown: per rule, how many coded cities pass each check, the
    medians over cities, the figures pooled over cities, what the flag tables hold (``flags``,
    one tally per run), and the limits of all of it."""
    lines = [
        "| Of the coded cities | No filter | D1 | D2 |",
        "| :-- | --: | --: | --: |",
    ]
    cities = sorted(results)
    n = len(cities)

    def cnt(f) -> list:
        return [sum(1 for c in cities if f(c, rule)) for rule in ("none", "d1", "d2")]

    def cnt_counts(f) -> list:
        # Without the counts file these rows cannot be filled; zeros would read as failures.
        return cnt(f) if counts else ["n/a"] * 3

    def first(c, r):
        return results[c][r]["passes_first"]

    def second(c, r):
        return r == "none" or results[c][r]["passes_second"]

    def counted(c, r):
        row = counts.get(c)
        if row is None:
            return False
        if r == "none":
            return (
                float(row["outlets_min_now"]) >= min_outlets
                and float(row["median_items_now"]) >= min_median_items
            )
        return count_check(row, r, min_outlets=min_outlets, min_median_items=min_median_items)

    has_small = all("fails_only_on_small_categories" in results[c]["d1"] for c in cities)

    def small_only(c, r):
        return r != "none" and bool(results[c][r].get("fails_only_on_small_categories"))

    rows = [
        ("Cities scored", [n, n, n]),
        ("First check: 85% or more of kept items about the city", cnt(first)),
        (
            "Second check: topic mix kept (distance 0.10 or less, no issue over 5 points)",
            cnt(second),
        ),
        (
            f"Second check failed only on small categories (under {SMALL_CATEGORY} items)",
            # Results written before the categories were counted cannot say.
            cnt(small_only) if has_small else ["n/a"] * 3,
        ),
        ("Count checks on a rerun's draw (estimate)", cnt_counts(counted)),
        (
            "All three",
            cnt_counts(lambda c, r: first(c, r) and second(c, r) and counted(c, r)),
        ),
    ]
    for label, v in rows:
        lines.append(f"| {label} | {v[0]} | {v[1]} | {v[2]} |")

    def med(rule, key):
        vals = [results[c][rule][key] for c in cities if results[c][rule].get(key) is not None]
        return round(float(np.median(vals)), 3) if vals else None

    lines += [
        "",
        "| Median over cities | No filter | D1 | D2 |",
        "| :-- | --: | --: | --: |",
    ]
    for key, label in (
        ("share_kept", "Share of items kept"),
        ("share_about_kept", "Kept items about the city"),
        ("share_about_dropped", "Dropped items about the city"),
        ("recall_about", "About-city items kept"),
        ("tvd", "Topic-mix distance"),
        ("max_issue_diff", "Largest issue shift"),
    ):
        lines.append(f"| {label} | {med('none', key)} | {med('d1', key)} | {med('d2', key)} |")

    # Point 4 of the second check: the same figures with every city's items pooled, so a
    # filter that skews every city the same small way shows.
    pools = {rule: pooled(results, rule) for rule in ("none", "d1", "d2")}
    lines += [
        "",
        "| Pooled over the coded cities | No filter | D1 | D2 |",
        "| :-- | --: | --: | --: |",
    ]
    if any(p is None for p in pools.values()):
        lines.append(
            "| Not available: these results were written before the weights were kept; "
            "run the pilot step again | n/a | n/a | n/a |"
        )
    else:

        def cell(rule, key):
            v = pools[rule][key]
            return None if v is None else round(v, 3)

        for key, label in (
            ("share_kept", "Share of items kept"),
            ("share_about_kept", "Kept items about the city"),
            ("share_about_dropped", "Dropped items about the city"),
            ("recall_about", "About-city items kept"),
            ("tvd", "Topic-mix distance"),
            ("max_issue_diff", "Largest issue shift"),
        ):
            lines.append(
                f"| {label} | {cell('none', key)} | {cell('d1', key)} | {cell('d2', key)} |"
            )
        lines.append(
            "| Issue that shifts most | "
            + " | ".join(
                "none" if not pools[r]["max_issue_diff"] else pools[r]["largest_issue"]
                for r in ("none", "d1", "d2")
            )
            + " |"
        )
    if flags:
        tags = sorted(flags)
        lines += [
            "",
            "| Flag table | " + " | ".join(tags) + " |",
            "| :-- | " + " | ".join("--:" for _ in tags) + " |",
        ]
        for key, label in (
            ("rows", "Items with a flag row"),
            ("d1", "Kept by D1"),
            ("d2", "Kept by D2"),
            ("no_match", "No GDELT record matched the address"),
            ("no_in_city", "The record read has no in-city mention (both rules drop the item)"),
        ):
            lines.append(f"| {label} | " + " | ".join(str(flags[t][key]) for t in tags) + " |")
    lines += ["", LIMITS_TEXT.format(small=SMALL_CATEGORY).rstrip()]
    return "\n".join(lines) + "\n"
