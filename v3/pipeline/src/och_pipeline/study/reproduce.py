"""Recompute the study's published results from its published data.

Each function returns one block of the study's ``results.json`` in the same shape, rounded the
same way (six decimals). ``tests/test_study_reproduction.py`` compares every number.

What can be recomputed from the public files: the four pooled models, the by-city and
by-category slopes, the pair table, opposite-direction shares and runs, lead and lag, the
ranking and attention-only summaries, the counts, and the checks that only subset or resample
the same pairs. What cannot: checks that rebuild the news series from other outlets or labels
(they need article-level data the study did not publish).

Ported from ``src/analysis.py`` in CaydenAuyang/measuring-what-matters.
"""

from __future__ import annotations

import math
from collections.abc import Callable

import numpy as np

from .. import pairs as P
from .. import stats as S
from ..periods import month_index, month_text, year_of
from . import CATEGORIES, CITIES, COMPARED, SIGNAL_ONLY, load
from . import pairs as SP

SOURCES = ["news", "search"]
REPS = 2000  # the study's bootstrap repetitions for the four main tests
CHECK_REPS = max(200, REPS // 2)
LAG_REPS = 1000


def clean(o):
    """Round and convert the way the study did before writing its results file."""
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, list | tuple):
        return [clean(v) for v in o]
    if isinstance(o, bool | np.bool_):
        return bool(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, float | np.floating):
        return None if o != o else round(float(o), 6)
    return o


def p_text(p: float | None) -> str:
    if p is None or p != p:
        return "p not available"
    return "p < 0.001" if p < 0.001 else f"p = {p:.3f}"


# ------------------------------------------------------------------ pooled models
def pooled(rows: list[dict], reps: int, seed: int = 1, block_months: int = 12) -> dict | None:
    """The H1 slope and the H2 worse and better slopes for one set of pairs."""
    if not rows or len({r["pair"] for r in rows}) < 2:
        return None
    h1 = S.pooled_bootstrap(rows, split=False, reps=reps, seed=seed, block_months=block_months)
    h2 = S.pooled_bootstrap(rows, split=True, reps=reps, seed=seed + 1, block_months=block_months)
    return {
        "h1": {**h1["beta"], **h1["_n"], "p_text": p_text(h1["beta"]["p_boot"])},
        "h2": {
            "worse": h2["beta_worse"],
            "better": h2["beta_better"],
            "diff": {**h2["diff"], "p_text": p_text(h2["diff"]["p_boot"])},
            **h2["_n"],
        },
    }


def subset(rows: list[dict], mode: str) -> list[dict]:
    if mode == "all":
        return rows
    if mode == "no_covid":
        return [r for r in rows if not r["covid"]]
    if mode == "no_breaks":
        return [r for r in rows if not r["brk_any"]]
    cut = month_index("2021-01")
    if mode == "hk_before_2021":
        return [r for r in rows if r["city"] == "hk" and r["t"] < cut]
    if mode == "hk_from_2021":
        return [r for r in rows if r["city"] == "hk" and r["t"] >= cut]
    raise ValueError(mode)


def keep_long_enough(rows: list[dict]) -> list[dict]:
    """After a cut, a pair needs at least half the usual minimum number of periods."""
    n: dict[str, int] = {}
    freq: dict[str, str] = {}
    for r in rows:
        n[r["pair"]] = n.get(r["pair"], 0) + 1
        freq[r["pair"]] = r["freq"]
    keep = {p for p in n if n[p] >= P.MIN_OBS[freq[p]] // 2}
    return [r for r in rows if r["pair"] in keep]


def model(rows: list[dict], reps: int, mode: str = "all", block_months: int = 12) -> dict | None:
    return pooled(keep_long_enough(subset(rows, mode)), reps, block_months=block_months)


def main_block() -> dict:
    """The four main tests: pooled H1 and H2, for news and for search."""
    return clean({s: model(SP.published_pairs(s), REPS) for s in SOURCES})


def by_group(rows: list[dict], key: str, reps: int = CHECK_REPS) -> dict:
    out = {}
    for k in sorted({r[key] for r in rows}):
        g = [r for r in rows if r[key] == k]
        if len(g) >= 5:
            r = S.pooled_bootstrap(g, split=False, reps=reps, seed=11)
            out[k] = {**r["beta"], **r["_n"], "pairs": sorted({x["pair"] for x in g})}
    return out


def h1_by(key: str) -> dict:
    return clean({s: by_group(SP.published_pairs(s), key) for s in SOURCES})


# ------------------------------------------------------------------ pair level
def pair_table(reps: int = CHECK_REPS) -> list[dict]:
    """One row per city, category and source: correlation, slope, opposite-direction share."""
    published = load.results()["pairs_used"]
    rows_out = []
    for source in SOURCES:
        rows = SP.published_pairs(source)
        for info in published[source]:
            row = {
                "pair": info["pair"],
                "city": info["city"],
                "category": info["category"],
                "source": source,
                "indicator": info.get("name"),
                "freq": info.get("freq"),
                "excluded": info.get("excluded"),
            }
            g = sorted((r for r in rows if r["pair"] == info["pair"]), key=lambda r: r["t"])
            if not info.get("excluded") and g:
                a = np.array([r["a"] for r in g])
                o = np.array([r["o"] for r in g])
                block = S.BLOCK[info["freq"]]
                c = S.pair_corr_boot(a, o, block, reps=reps)
                opp, m = S.opposite_share(a, o)
                slope = float(np.polyfit(o, a, 1)[0]) if len(g) > 2 else math.nan
                row.update(
                    {
                        "n": c["n"],
                        "n_eff_years": round(len(g) / block, 1),
                        "first": month_text(g[0]["t"]),
                        "last": month_text(g[-1]["t"]),
                        "r": c["r"],
                        "r_ci_low": c["ci_low"],
                        "r_ci_high": c["ci_high"],
                        "slope_sd": slope,
                        "p": c["p"],
                        "opposite_share": opp,
                        "opposite_n": m,
                    }
                )
            rows_out.append(row)
    p = np.array([r.get("p", math.nan) for r in rows_out], dtype=float)
    for r, adj in zip(rows_out, S.benjamini_hochberg(p), strict=True):
        r["p_bh"] = float(adj)
    return clean(rows_out)


# ------------------------------------------------------------------ opposite movement (H3)
def h3_block() -> dict:
    """Opposite-direction shares, where Safety ranks, and runs of six months or more."""
    out: dict = {"opposite_share": {}, "safety_rank": {}, "runs": []}
    for source in SOURCES:
        rows = SP.published_pairs(source)
        tab: dict = {}
        for city in CITIES:
            tab[city] = {}
            for cat in COMPARED:
                g = [r for r in rows if r["city"] == city and r["category"] == cat]
                if not g:
                    continue
                share, m = S.opposite_share([r["a"] for r in g], [r["o"] for r in g])
                tab[city][cat] = {"share": share, "n": m, "freq": g[0]["freq"]}
                if g[0]["freq"] == "M":
                    for run in S.opposite_runs(g):
                        run.update({"city": city, "category": cat, "source": source})
                        out["runs"].append(run)
        out["opposite_share"][source] = tab
        rank = {}
        for city in CITIES:
            cats = {k: v["share"] for k, v in tab[city].items() if v["share"] == v["share"]}
            if "safety" in cats and len(cats) >= 2:
                order = sorted(cats, key=lambda k: -cats[k])
                rank[city] = {
                    "safety_rank": order.index("safety") + 1,
                    "of": len(order),
                    "largest": order[0],
                    "largest_share": cats[order[0]],
                    "safety_share": cats["safety"],
                    "order": order,
                }
            else:
                rank[city] = {
                    "safety_rank": None,
                    "of": len(cats),
                    "note": "Safety not testable in this city",
                }
        n_top = sum(1 for c in rank.values() if c.get("safety_rank") == 1)
        out["safety_rank"][source] = {
            "by_city": rank,
            "cities_where_safety_is_largest": n_top,
            "h3_supported": bool(n_top >= 2),
        }
    out["runs"] = sorted(out["runs"], key=lambda r: -r["months"])
    return clean(out)


# ------------------------------------------------------------------ lead and lag
def _year_diff_standardized(share: dict[int, float]) -> dict[int, float] | None:
    """Yearly change of a share in points, divided by its own standard deviation."""
    pct = {t: v * 100 for t, v in share.items()}
    d = {t: pct[t] - pct[t - 12] for t in sorted(pct) if (t - 12) in pct}
    if len(d) < 36:
        return None
    sd = float(np.array(list(d.values())).std(ddof=1))
    if not sd > 0:
        return None
    return {t: v / sd for t, v in d.items()}


def _best(mean: dict[int, float]) -> int:
    return max(mean, key=lambda k: abs(mean[k]) if mean[k] == mean[k] else -1)


def leadlag_block(reps: int = LAG_REPS) -> dict:
    """Correlation at leads and lags of up to 12 months. Exploratory in the study."""
    out: dict = {"by_pair": [], "by_category": {}}
    for source in SOURCES:
        rows = [r for r in SP.published_pairs(source) if r["freq"] == "M"]
        curves: dict[str, list] = {}
        for pair in sorted({r["pair"] for r in rows}):
            g = [r for r in rows if r["pair"] == pair]
            a = {r["t"]: r["a"] for r in g}
            o = {r["t"]: r["o"] for r in g}
            res = S.lag_perm_test(a, o, reps=reps)
            city, cat, _ = pair.split("|")
            out["by_pair"].append(
                {
                    "pair": pair,
                    "city": city,
                    "category": cat,
                    "source": source,
                    "best_lag_months": res["best_lag"],
                    "best_r": res["best_r"],
                    "p_perm": res["p_perm"],
                    "r_at_lag0": res["by_lag"].get(0),
                }
            )
            curves.setdefault(cat, []).append(res["by_lag"])
        cat_out = {}
        for cat, lst in curves.items():
            mean = {k: float(np.nanmean([c[k] for c in lst])) for k in range(-12, 13)}
            best = _best(mean)
            cat_out[cat] = {
                "mean_r_by_lag": mean,
                "best_lag_months": int(best),
                "best_mean_r": mean[best],
                "n_cities": len(lst),
            }
        out["by_category"][source] = cat_out
    news = load.attention_tables("news")
    search = load.attention_tables("search")
    ns = {}
    for cat in CATEGORIES:
        curves = []
        for city in CITIES:
            a = news.get(city, {}).get(cat)
            b = search.get(city, {}).get(cat)
            if a is None or b is None:
                continue
            da, db = _year_diff_standardized(a), _year_diff_standardized(b)
            if da is not None and db is not None:
                curves.append(S.lag_corr(da, db))  # k above zero: news moves after search
        if curves:
            mean = {k: float(np.nanmean([c[k] for c in curves])) for k in range(-12, 13)}
            best = _best(mean)
            ns[cat] = {
                "mean_r_by_lag": mean,
                "best_lag_months": int(best),
                "best_mean_r": mean[best],
                "r_at_lag0": mean[0],
                "n_cities": len(curves),
            }
    out["news_vs_search"] = ns
    return clean(out)


# ------------------------------------------------------------------ checks
def checks_block() -> dict:
    """The study's checks that can be rerun from its published data."""
    out: dict = {}

    def chk(name: str, sources: list[str], rows_for: Callable[[str], list[dict]], **kw) -> None:
        out[name] = {s: model(rows_for(s), CHECK_REPS, **kw) for s in sources}

    chk("without_covid", SOURCES, SP.published_pairs, mode="no_covid")
    chk("without_all_breaks", SOURCES, SP.published_pairs, mode="no_breaks")
    chk("hk_before_2021", ["news"], SP.published_pairs, mode="hk_before_2021")
    chk("hk_from_2021", ["news"], SP.published_pairs, mode="hk_from_2021")
    chk("exploratory_24_month_blocks", SOURCES, SP.published_pairs, block_months=24)
    # Search pairs can be rebuilt from the level series, so these two checks can be rerun
    # for search. For news they need outlet-level shares.
    chk("backup_indicators", ["search"], lambda s: SP.build_pairs(s, role="backup")[0])
    chk("release_date", ["search"], lambda s: SP.build_pairs(s, align="release")[0])
    return clean(out)


def checks_block_subset(name: str) -> dict:
    """One check that only subsets the published pairs, for both sources."""
    modes = {"without_covid": "no_covid", "without_all_breaks": "no_breaks"}
    return clean({s: model(SP.published_pairs(s), CHECK_REPS, mode=modes[name]) for s in SOURCES})


# ------------------------------------------------------------------ ranking
def _rank_corr(x: list[int], y: list[int]) -> float:
    """Spearman correlation of two orderings without ties (each is ranked again from 1)."""

    def rerank(v: list[int]) -> np.ndarray:
        order = sorted(v)
        return np.array([order.index(i) + 1 for i in v], dtype=float)

    return float(np.corrcoef(rerank(x), rerank(y))[0, 1])


def ranking_block() -> dict:
    """How far each main indicator sits from its 2015 to 2019 average, next to news attention.

    The distance is in standard deviations of the 2015 to 2019 values, signed so that positive
    means worse. Attention is the mean news share over the latest 12 months.
    """
    news = load.attention_tables("news")
    lo, hi = month_index("2015-01"), month_index("2019-12")
    out = {}
    for city in CITIES:
        rows = []
        for cat in COMPARED:
            sub = load.series_rows(f"{city}_{cat}_main")
            z = None
            latest = None
            n_base = 0
            if sub:
                rule, worse, freq = sub[0]["change_rule"], sub[0]["worse_when"], sub[0]["frequency"]
                zs = []
                for comp in sorted({r["component"] for r in sub}):
                    s = {r["end"]: r["value"] for r in sub if r["component"] == comp}
                    if rule == "inflation_points":
                        # the problem is how fast prices rise: use the 12-month rate
                        s = {t: 100 * (s[t] / s[t - 12] - 1) for t in s if (t - 12) in s}
                    months = sorted(s)
                    base = np.array([s[t] for t in months if lo <= t <= hi], dtype=float)
                    if freq == "M":
                        last = np.array([s[t] for t in months if t > months[-1] - 12], dtype=float)
                    else:
                        last = np.array([s[months[-1]]], dtype=float)
                    if len(base) >= 3 and base.std(ddof=1) > 0:
                        zc = (last.mean() - base.mean()) / base.std(ddof=1)
                        zs.append(-zc if worse == "lower" else zc)
                        n_base = len(base)
                        latest = month_text(months[-1])
                z = float(np.mean(zs)) if zs else None
            att = None
            a = news.get(city, {}).get(cat)
            if a:
                top = max(a)
                att = float(np.mean([v for t, v in sorted(a.items()) if t > top - 12]) * 100)
            rows.append(
                {
                    "category": cat,
                    "official_z_vs_2015_2019": z,
                    "official_latest_period": latest,
                    "baseline_points": n_base,
                    "news_share_pct_latest_12m": att,
                }
            )
        zr = sorted(
            (r for r in rows if r["official_z_vs_2015_2019"] is not None),
            key=lambda r: -r["official_z_vs_2015_2019"],
        )
        ar = sorted(
            (r for r in rows if r["news_share_pct_latest_12m"] is not None),
            key=lambda r: -r["news_share_pct_latest_12m"],
        )
        for r in rows:
            r["official_rank"] = next((i + 1 for i, x in enumerate(zr) if x is r), None)
            r["attention_rank"] = next((i + 1 for i, x in enumerate(ar) if x is r), None)
        both = [r for r in rows if r["official_rank"] and r["attention_rank"]]
        rho = (
            _rank_corr([r["official_rank"] for r in both], [r["attention_rank"] for r in both])
            if len(both) >= 4
            else None
        )
        out[city] = {"rows": rows, "spearman_rank_correlation": rho, "n_categories": len(both)}
    return clean(out)


# ------------------------------------------------------------------ attention-only categories
def signal_only_block() -> dict:
    """Yearly mean share, peak month and period means for the attention-only categories."""
    out: dict = {}
    start = month_index("2015-01")
    for source in SOURCES:
        tabs = load.attention_tables(source)
        out[source] = {}
        for city in CITIES:
            out[source][city] = {}
            for cat in SIGNAL_ONLY:
                share = tabs.get(city, {}).get(cat)
                if share is None:
                    continue
                s = {t: v * 100 for t, v in share.items() if t >= start}
                months = sorted(s)
                years = sorted({year_of(t) for t in months})
                yearly = {
                    y: float(np.mean([s[t] for t in months if year_of(t) == y])) for y in years
                }
                peak = max(months, key=lambda t: (s[t], -t))
                early = [s[t] for t in months if year_of(t) <= 2019]
                late = [s[t] for t in months if year_of(t) >= 2023]
                out[source][city][cat] = {
                    "yearly_mean_share_pct": yearly,
                    "peak_month": month_text(peak),
                    "peak_share_pct": float(s[peak]),
                    "mean_2015_2019": float(np.mean(early)),
                    "mean_2023_2026": float(np.mean(late)),
                }
    return clean(out)


# ------------------------------------------------------------------ counts
def counts_block() -> dict:
    """The study's headline counts, recomputed from its published files.

    One published count is left out: ``articles_labeled_all`` (429,081). The public sample-size
    table accounts for 429,065 labeled items, 16 fewer, so that count cannot be recomputed from
    the public files and is not restated by v3.
    """
    outlets = load.outlets()
    sizes = load.sample_sizes()
    news = load.news_rows("main")
    news_months = sorted({r["month"] for r in news})
    search_months = sorted({r["month"] for r in load.search_rows()})
    official = [r for r in load.official_rows() if not math.isnan(r["value"])]
    ids = {r["series_id"] for r in official}
    planned = {f"{c}_{k}_{role}" for c in CITIES for k in COMPARED for role in ("main", "backup")}
    main = {i for i in ids if i in planned and i.endswith("_main")}
    backup = {i for i in ids if i in planned and i.endswith("_backup")}
    labeled_main = {c: sum(r["n_labeled_main"] for r in sizes if r["city"] == c) for c in CITIES}
    return {
        "cities": len(CITIES),
        "city_list": list(CITIES),
        "outlets_main_panel": {
            c: sum(1 for o in outlets if o["city"] == c and o["panel"] == "main") for c in CITIES
        },
        "outlets_main_panel_total": sum(1 for o in outlets if o["panel"] == "main"),
        "outlets_listed": {c: sum(1 for o in outlets if o["city"] == c) for c in CITIES},
        "outlets_listed_total": len(outlets),
        "gdelt_rows_listed_outlets": sum(r["n_gdelt_records"] for r in sizes),
        "articles_after_city_filter": sum(r["n_after_city_filter_and_dedupe"] for r in sizes),
        "articles_labeled_main_panel": labeled_main,
        "articles_labeled_main_panel_total": sum(labeled_main.values()),
        "news_months": len(news_months),
        "news_first_month": news_months[0],
        "news_last_month": news_months[-1],
        "official_series_main": len(main),
        "official_series_backup": len(backup),
        "official_series_extra": len(ids - planned),
        "official_series_total": len(main) + len(backup),
        "official_values": sum(1 for r in official if r["series_id"] in planned),
        "official_values_with_extra_series": len(official),
        "search_months": len(search_months),
        "search_first_month": search_months[0],
        "search_last_month": search_months[-1],
        "search_downloads_per_request": max(r["n_downloads"] for r in load.search_rows()),
        "search_term_sets": sum(len(v) for v in load.search_term_sets()["sets"].values()),
    }
