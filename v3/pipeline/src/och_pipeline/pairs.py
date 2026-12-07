"""Matched yearly changes for one city, issue and attention source.

Ported from ``src/pairs.py`` in CaydenAuyang/measuring-what-matters. The official series is
turned into a yearly change signed so that positive means worse. The attention series is
averaged over the same window the official value covers, and its change from a year earlier is
taken. Both changes are divided by their own standard deviation over periods outside marked
breaks.

Nothing here reads a file. Callers pass the series in, so the same code serves the study's
three cities and every later city.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field

import numpy as np

from . import stats
from .periods import month_text, year_of

# Fewest matched periods a pair needs, by the frequency of its official series.
MIN_OBS = {"M": 24, "Q": 8, "A": 5}

Series = dict[int, float]


@dataclass
class OfficialSeries:
    """One official indicator: one or more components measured on the same schedule."""

    series_id: str
    name: str
    frequency: str  # M, Q or A
    window_months: int
    change_rule: str  # pct_log, points or inflation_points
    worse_when: str  # higher, lower or faster
    components: dict[str, Series]  # component id -> level by end month
    break_flags: dict[str, dict[int, int]] = field(default_factory=dict)  # same keys
    release_lag_months: int = 0
    breaks: list[dict] = field(default_factory=list)
    status: str = "ok"


def official_change(series: OfficialSeries) -> tuple[Series, dict[int, int]]:
    """Yearly change (worse is positive) and break flags by end month.

    With more than one component the changes are averaged, and a month needs every component.
    A change in a 12-month rate straddles a break for two years, so its flags are carried
    forward 12 months.
    """
    changes: list[Series] = []
    flags: list[dict[int, int]] = []
    for comp in sorted(series.components):
        changes.append(
            stats.yearly_change(series.components[comp], series.change_rule, series.worse_when)
        )
        fl = dict(series.break_flags.get(comp, {}))
        if series.change_rule == "inflation_points":
            fl = {t: int(fl.get(t, 0) == 1 or fl.get(t - 12, 0) == 1) for t in fl}
        flags.append(fl)
    if len(changes) > 1:
        months = sorted(set().union(*changes))
        ch = {
            t: float(np.mean(np.array([c[t] for c in changes], dtype=float)))
            for t in months
            if all(t in c for c in changes)
        }
    else:
        ch = changes[0]
    all_flag_months = sorted(set().union(*flags)) if flags else []
    fl = {t: max(f.get(t, 0) for f in flags) for t in all_flag_months}
    return ch, fl


def matched_panel_change(
    outlet_levels: Mapping[str, Mapping[int, float]], ends: Sequence[int], window: int
) -> Series:
    """Yearly change in a city's news share using only outlets present in both periods.

    outlet_levels: outlet -> monthly share in percent. Each outlet's share is averaged over the
    window, its own change from a year earlier is taken, and the changes are averaged across
    outlets with equal weights. When every outlet is present in both periods this equals the
    change in the city average. When the panel differs between the two periods it keeps the
    comparison like for like.
    """
    diffs: list[Series] = []
    for outlet in sorted(outlet_levels):
        lvl = stats.window_mean(
            outlet_levels[outlet], list(ends) + [e - 12 for e in ends], window
        )
        diffs.append({e: lvl[e] - lvl[e - 12] for e in ends if e in lvl and (e - 12) in lvl})
    out: Series = {}
    for e in ends:
        vals = [d[e] for d in diffs if e in d]
        if vals:
            out[e] = float(np.mean(np.array(vals, dtype=float)))
    return out


def level_change(att: Mapping[int, float], ends: Sequence[int], window: int) -> Series:
    """Yearly change in one attention series, averaged over the official value's window."""
    lvl = stats.window_mean(att, list(ends) + [e - 12 for e in ends], window)
    return {e: lvl[e] - lvl[e - 12] for e in ends if e in lvl and (e - 12) in lvl}


def _std(values: Iterable[float]) -> float:
    arr = np.array(list(values), dtype=float)
    return float(arr.std(ddof=1)) if len(arr) > 1 else math.nan


def make_pair(
    *,
    pair: str,
    city: str,
    category: str,
    source: str,
    official: OfficialSeries,
    attention_change: Callable[[Sequence[int], int], Series],
    attention_break: Callable[[int], bool],
    align: str = "period",
) -> tuple[list[dict] | None, dict]:
    """Matched yearly changes for one pair.

    attention_change(ends, window) returns the attention change in percentage points at each
    end month. attention_break(month) says whether the attention series has a marked break in
    that month. Returns (rows, info); rows is None when the pair cannot be used, and
    info["excluded"] says why.
    """
    info: dict = {
        "series_id": official.series_id,
        "freq": official.frequency,
        "window": official.window_months,
        "rule": official.change_rule,
        "worse_when": official.worse_when,
        "status": official.status,
        "name": official.name,
        "release_lag_months": official.release_lag_months,
        "n_components": len(official.components),
        "breaks": official.breaks,
        "city": city,
        "category": category,
        "source": source,
        "pair": pair,
    }
    ch, fl = official_change(official)
    lag = official.release_lag_months if align == "release" else 0
    months = sorted(ch)
    ends = [t + lag for t in months]  # month the attention window ends
    a_change = attention_change(ends, official.window_months)
    rows = []
    for t, e in zip(months, ends, strict=True):
        if e in a_change and not math.isnan(a_change[e]) and not math.isnan(ch[t]):
            covid = 2020 <= year_of(t) <= 2022
            brk_o = bool(fl.get(t, 0))
            brk_a = bool(attention_break(t + lag))
            rows.append(
                {
                    "t": t,
                    "o_raw": ch[t],
                    "a_raw": a_change[e],
                    "covid": covid,
                    "brk_official": brk_o,
                    "brk_attention": brk_a,
                    "brk_any": covid or brk_o or brk_a,
                }
            )
    freq = official.frequency
    if len(rows) < MIN_OBS[freq]:
        info["excluded"] = f"too few matched periods ({len(rows)})"
        return None, info
    # Standard deviations come from periods outside the marked breaks, so that the pandemic
    # years do not set the scale.
    clear = [r for r in rows if not r["brk_any"]]
    base = clear if len(clear) >= max(3, MIN_OBS[freq] // 2) else rows
    sd_o = _std(r["o_raw"] for r in base)
    sd_a = _std(r["a_raw"] for r in base)
    if not (sd_o > 0 and sd_a > 0):
        info["excluded"] = "no variation"
        return None, info
    for r in rows:
        r["o"] = r["o_raw"] / sd_o
        r["a"] = r["a_raw"] / sd_a
        r.update({"pair": pair, "freq": freq, "city": city, "category": category})
    info.update(
        {
            "n": len(rows),
            "first": month_text(min(r["t"] for r in rows)),
            "last": month_text(max(r["t"] for r in rows)),
            "sd_official": sd_o,
            "sd_attention": sd_a,
            "n_break": sum(1 for r in rows if r["brk_any"]),
        }
    )
    return rows, info
