"""Matching an official series with an attention series."""

import math

import numpy as np

from och_pipeline import pairs as P
from och_pipeline.periods import month_index

START = month_index("2015-01")


def official(n=60, rule="points", worse="higher", lag=0, comps=None):
    rng = np.random.default_rng(3)
    comps = comps or {"": {START + i: 5 + float(v) for i, v in enumerate(rng.normal(size=n))}}
    return P.OfficialSeries(
        series_id="x_main",
        name="Made-up rate",
        frequency="M",
        window_months=1,
        change_rule=rule,
        worse_when=worse,
        components=comps,
        release_lag_months=lag,
    )


def test_matched_panel_equals_city_average_when_every_outlet_is_present():
    rng = np.random.default_rng(1)
    months = [START + i for i in range(36)]
    outlets = {o: {m: float(rng.uniform(5, 30)) for m in months} for o in ("a", "b", "c")}
    city = {m: float(np.mean([outlets[o][m] for o in outlets])) for m in months}
    ends = months[12:]
    panel = P.matched_panel_change(outlets, ends, 3)
    plain = P.level_change(city, ends, 3)
    assert set(panel) == set(plain) and len(panel) == 22
    assert all(math.isclose(panel[e], plain[e], abs_tol=1e-9) for e in panel)


def test_matched_panel_compares_like_with_like_when_an_outlet_drops_out():
    months = [START + i for i in range(24)]
    # outlet a covers the issue a lot, b a little; neither changes over the year
    a = {m: 40.0 for m in months}
    b = {m: 10.0 for m in months[:12]}  # b disappears in year two
    ends = months[12:]
    panel = P.matched_panel_change({"a": a, "b": b}, ends, 1)
    assert all(v == 0 for v in panel.values())  # a did not change, so the city did not either
    city = {m: (a[m] + b[m]) / 2 if m in b else a[m] for m in months}
    assert all(v == 15 for v in P.level_change(city, ends, 1).values())  # the average jumps


def test_components_are_averaged_and_need_every_component():
    one = {START + i: 10.0 + i for i in range(30)}
    two = {START + i: 20.0 + 2 * i for i in range(30) if i != 20}
    s = official(rule="points", comps={"no2": one, "pm10": two})
    ch, _ = P.official_change(s)
    assert ch[START + 15] == (12 + 24) / 2
    assert START + 20 not in ch  # pm10 is missing that month


def test_inflation_break_flags_carry_forward_a_year():
    level = {START + i: 100 * 1.01**i for i in range(48)}
    s = official(rule="inflation_points", worse="faster", comps={"": level})
    s.break_flags = {"": {m: int(m == START + 30) for m in level}}
    _, flags = P.official_change(s)
    assert flags[START + 30] == 1 and flags[START + 42] == 1 and flags[START + 31] == 0


def test_make_pair_standardizes_outside_breaks_and_marks_2020_to_2022():
    s = official(n=120)
    rng = np.random.default_rng(5)
    att = {START + i: 20 + float(v) for i, v in enumerate(rng.normal(size=120))}
    rows, info = P.make_pair(
        pair="x|safety|news",
        city="x",
        category="safety",
        source="news",
        official=s,
        attention_change=lambda ends, window: P.level_change(att, ends, window),
        attention_break=lambda t: False,
    )
    assert info["n"] == len(rows) == 108
    clear = [r for r in rows if not r["brk_any"]]
    assert {r["covid"] for r in rows if 2020 <= r["t"] // 12 <= 2022} == {True}
    assert math.isclose(np.std([r["o"] for r in clear], ddof=1), 1.0)
    assert math.isclose(np.std([r["a"] for r in clear], ddof=1), 1.0)


def test_make_pair_refuses_short_pairs_and_flat_series():
    att = {START + i: 20.0 + i % 3 for i in range(120)}
    change = lambda ends, window: P.level_change(att, ends, window)  # noqa: E731
    kw = dict(pair="p", city="x", category="c", source="news", attention_break=lambda t: False)
    rows, info = P.make_pair(official=official(n=30), attention_change=change, **kw)
    assert rows is None and info["excluded"] == "too few matched periods (18)"
    flat = official(comps={"": {START + i: 5.0 for i in range(120)}})
    rows, info = P.make_pair(official=flat, attention_change=change, **kw)
    assert rows is None and info["excluded"] == "no variation"


def test_release_alignment_shifts_the_attention_window():
    s = official(n=60, lag=2)
    seen = {}

    def change(ends, window):
        seen["ends"] = list(ends)
        return {}

    P.make_pair(
        pair="p",
        city="x",
        category="c",
        source="news",
        official=s,
        attention_change=change,
        attention_break=lambda t: False,
        align="release",
    )
    assert seen["ends"][0] == START + 12 + 2
