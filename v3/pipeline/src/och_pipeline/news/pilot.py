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

from collections import Counter
from collections.abc import Mapping, Sequence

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
    out: dict = {
        "n_items": len(rows),
        "n_kept": int(k.sum()),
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
    return out


def count_check(row: Mapping[str, str], rule: str, kind: str = "rerun") -> bool:
    """The news gate's two count checks (3 outlets every month, median 300 items) on the
    estimate in ``docs/news/pilot_d_counts.csv`` for one rule: ``rerun`` is a draw refilled from
    the kept articles, ``sample`` is today's sample with dropped items removed."""
    o = int(row[f"outlets_min_{rule}_{kind}"])
    m = int(row[f"median_items_{rule}_{kind}"])
    return o >= 3 and m >= 300


def report(results: Mapping[str, Mapping], counts: Mapping[str, Mapping[str, str]]) -> str:
    """The pilot's summary as Markdown: per rule, how many coded cities pass each check."""
    lines = [
        "| Of the coded cities | No filter | D1 | D2 |",
        "| :-- | --: | --: | --: |",
    ]
    cities = sorted(results)
    n = len(cities)

    def cnt(f) -> list[int]:
        return [sum(1 for c in cities if f(c, rule)) for rule in ("none", "d1", "d2")]

    def first(c, r):
        return results[c][r]["passes_first"]

    def second(c, r):
        return r == "none" or results[c][r]["passes_second"]

    def counted(c, r):
        row = counts.get(c)
        if row is None:
            return False
        if r == "none":
            return int(row["outlets_min_now"]) >= 3 and int(row["median_items_now"]) >= 300
        return count_check(row, r)

    rows = [
        ("Cities scored", [n, n, n]),
        ("First check: 85% or more of kept items about the city", cnt(first)),
        (
            "Second check: topic mix kept (distance 0.10 or less, no issue over 5 points)",
            cnt(second),
        ),
        ("Count checks on a rerun's draw (estimate)", cnt(counted)),
        (
            "All three",
            cnt(lambda c, r: first(c, r) and second(c, r) and counted(c, r)),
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
    return "\n".join(lines) + "\n"
