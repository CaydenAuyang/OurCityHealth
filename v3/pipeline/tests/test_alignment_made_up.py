"""Alignment and gaps on made-up series where the answer is known (BRIEF.md section 5).

Every series here is made up. The rates below were measured before any figure was computed
on v3 data; v3/docs/ALIGNMENT.md has the full table.
"""

import math

import numpy as np
import pytest

from och_pipeline.alignment import calibrate, core, rules
from och_pipeline.alignment import made_up as MU


# ------------------------------------------------------------------ matching
def test_yearly_change_and_window_mean_by_hand():
    lv = np.arange(30, dtype=float) ** 2
    d = core.yearly_change(lv)
    assert np.isnan(d[:12]).all() and d[12] == 144 and d[29] == 29**2 - 17**2
    w = core.window_mean(np.array([1.0, np.nan, 3.0, 5.0, 7.0]), 4, 0.75)
    assert np.isnan(w[:3]).all() and w[3] == 3.0 and w[4] == 5.0  # three of four is enough
    assert np.isnan(core.window_mean(np.array([1.0, np.nan, np.nan, 5.0]), 4, 0.75)).all()


def test_attention_is_averaged_over_the_months_an_official_value_covers():
    rng = np.random.default_rng(3)
    lv = rng.normal(size=60).cumsum()
    att = core.Attention(first=MU.FIRST, forms={"share": lv})
    # A quarterly official value ending in month 26 covers months 24, 25 and 26.
    off = core.Official(
        ends=np.array([MU.FIRST + 26, MU.FIRST + 29]),
        change=np.array([1.0, -1.0]),
        step=3,
        window=3,
    )
    m = core.match(off, att)
    want = np.mean([lv[t] - lv[t - 12] for t in (24, 25, 26)])
    assert m.n == 2 and m.months_covered == 6
    assert abs(m.a["share"][0] - want) < 1e-12
    # A yearly value covers twelve months, and is dropped where attention does not reach.
    yearly = core.Official(
        ends=np.array([MU.FIRST + 11, MU.FIRST + 35]),
        change=np.array([1.0, 2.0]),
        step=12,
        window=12,
    )
    m = core.match(yearly, att)
    assert m.n == 1 and abs(m.a["share"][0] - np.mean(lv[24:36] - lv[12:24])) < 1e-12


# ------------------------------------------------------------------ surrogates
def test_surrogates_keep_the_rhythm_and_the_relation_between_forms():
    rng = np.random.default_rng(1)
    x = MU.ar1(240, 0.9, rng)
    x = x - x.mean()
    two = np.stack([x, 0.5 * x + 0.1 * rng.normal(size=240)])
    sur = core.phase_randomize(two, 400, np.random.default_rng(2))
    assert sur.shape == (400, 2, 240)

    def lag1(v):
        return float(np.corrcoef(v[:-1], v[1:])[0, 1])

    assert abs(np.mean([lag1(s[0]) for s in sur]) - lag1(x)) < 0.05  # as sluggish as the data
    assert abs(sur[:, 0].std(axis=-1).mean() / x.std() - 1) < 0.1  # as large as the data
    between = np.mean([np.corrcoef(s[0], s[1])[0, 1] for s in sur])
    assert between > 0.9  # the two forms still move together
    timing = np.mean([abs(np.corrcoef(s[0], x)[0, 1]) for s in sur])
    assert timing < 0.3  # but not with the original's timing


def test_surrogates_keep_the_mean_with_a_coin_toss_for_its_sign():
    x = np.linspace(2.0, 3.0, 60)[None, :]
    sur = core.phase_randomize(x, 2000, np.random.default_rng(0))
    means = sur.mean(axis=-1).ravel()
    assert 0.45 < (means > 0).mean() < 0.55
    assert abs(np.abs(means).mean() - 2.5) < 0.2


# ------------------------------------------------------------------ the interval
@pytest.mark.slow
@pytest.mark.parametrize(
    ("kind", "freq", "months"),
    [("walk", "M", 83), ("spiky", "M", 83), ("walk", "Q", 132), ("spiky", "A", 274)],
)
def test_unrelated_series_are_rarely_called_related(kind, freq, months):
    """The study's block bootstrap excluded zero in 7 of 40 such trials (tests/test_stats.py).
    A 95% interval should do so about one time in twenty."""
    r = MU.null_rates(kind, freq, months, trials=300, seed=11)
    assert r["interval_excludes_zero"] <= 0.09  # 5% plus three standard errors
    assert r["gap_p_below_05"] <= 0.09


@pytest.mark.slow
def test_a_real_link_is_found_and_the_interval_holds_the_truth():
    r = MU.coverage("ar9", "M", 142, rho=0.6, trials=300, seed=5)
    assert r["covers_truth"] >= 0.88
    assert r["clears_zero"] >= 0.9
    assert abs(r["mean_r"] - 0.6) < 0.08


def test_the_interval_is_never_narrower_than_independent_points_allow():
    # Surrogates that happen to agree closely must not give a narrow interval.
    tight = core.interval(0.5, np.full(200, 0.01) + np.linspace(-0.01, 0.01, 200), n=12)
    half_width = (math.atanh(tight["ci_high"]) - math.atanh(tight["ci_low"])) / 2
    assert abs(half_width - core.Z95 / math.sqrt(12 - 3)) < 1e-9
    assert tight["n_eff"] == 12
    # Sluggish surrogates widen it.
    wide = core.interval(0.5, np.tanh(np.random.default_rng(0).normal(0, 0.6, 2000)), n=60)
    assert wide["ci_low"] < 0 < wide["ci_high"] and wide["n_eff"] < 10
    assert core.interval(0.5, np.array([]), n=3)["ci_low"] is None


# ------------------------------------------------------------------ reliability
def test_reliability_reads_how_much_of_the_movement_is_noise():
    rng = np.random.default_rng(4)
    clean = np.mean([core.reliability(MU.level("walk", 400, rng), 1) for _ in range(40)])
    noisy = np.mean([core.reliability(MU.level("walk+noise", 400, rng), 1) for _ in range(40)])
    white = np.mean([core.reliability(MU.level("white", 400, rng), 1) for _ in range(40)])
    # A walk's yearly change keeps 11 of its 12 monthly steps from one month to the next.
    assert abs(clean - 11 / 12) < 0.05
    # Add noise of variance 9 to each month: 11 parts signal carried over in 12 + 2 * 9.
    assert abs(noisy - 11 / 30) < 0.07
    assert white < 0.1
    cfg = {"moderate": 0.6, "high": 0.8}
    assert rules.reliability_class(clean, cfg) == "high"
    assert rules.reliability_class(noisy, cfg) == "low"
    assert rules.reliability_class(None, cfg) is None


# ------------------------------------------------------------------ gaps
RULE = core.GapRule(min_months=6, min_size=0.5)


def test_gap_runs_by_hand():
    ends = np.arange(100, 112)
    o = np.array([1, 1, 1, 1, 1, 1, 1, -1, 1, 1, 1, 1], dtype=float)
    share = np.array([-1, -1, -1, -1, -1, -1, -2, -1, -1, -1, -1, 1], dtype=float)
    rate = share.copy()
    runs = core.gap_runs(o, [share, rate], ends, 1, RULE)
    # Months 0 to 6 are opposite (7 months). Month 7 moves the same way and ends the run.
    # Months 8 to 10 are opposite again but only 3 months.
    assert [(r["first"], r["last"], r["months"]) for r in runs] == [(0, 6, 7)]
    assert runs[0]["size"] == 1.0 and runs[0]["score"] == 7.0
    # Too small on average: not a gap.
    assert core.gap_runs(o * 0.4, [share, rate], ends, 1, RULE) == []
    # The second form does not agree in month 3: two short runs, neither long enough.
    rate2 = rate.copy()
    rate2[3] = 1.0
    assert core.gap_runs(o, [share, rate2], ends, 1, RULE) == []
    # A missing period (a break) ends a run even when both sides are opposite.
    keep = np.arange(12) != 3
    assert core.gap_runs(o[keep], [share[keep], rate[keep]], ends[keep], 1, RULE) == []
    # Two yearly periods in a row are 24 months.
    yr = core.gap_runs(
        np.array([1.0, 1.0, -1.0]),
        [np.array([-1.0, -1.0, -1.0])] * 2,
        np.array([12, 24, 36]),
        12,
        RULE,
    )
    assert [(r["periods"], r["months"]) for r in yr] == [(2, 24)]


def test_the_fast_score_matches_the_run_finder():
    rng = np.random.default_rng(8)
    ends = np.concatenate([np.arange(0, 40), np.arange(43, 80)])  # with a hole
    o = MU.ar1(len(ends), 0.8, rng)
    share = np.stack([MU.ar1(len(ends), 0.8, rng) for _ in range(200)])
    rate = share + 0.3 * rng.normal(size=share.shape)
    fast = core.gap_max_scores(o, [share, rate], ends, 1, RULE)
    slow = [
        max((r["score"] for r in core.gap_runs(o, [s, t], ends, 1, RULE)), default=0.0)
        for s, t in zip(share, rate, strict=True)
    ]
    assert np.allclose(fast, slow) and (fast > 0).sum() > 20


def test_a_planted_gap_is_found_with_its_dates():
    """Twenty-two years of unrelated series with one planted stretch of three years in which
    the official figure worsens while attention falls."""
    rng = np.random.default_rng(21)
    cfg = MU.settings(draws=2000, max_draws=20000)
    found = 0
    for t in range(10):
        off, att = MU.with_planted_gap(months=274, start=130, length=36, rng=rng, size=3.0)
        res = core.analyse(off, att, primary="share", level="rate", settings=cfg, seed_key=t)
        g = res["gaps"]
        best = max(g["runs"], key=lambda r: r["score"], default=None)
        if best is None or g["p"] > 0.01:
            continue
        first = int(res["matched"].ends[best["first"]]) - MU.FIRST
        last = int(res["matched"].ends[best["last"]]) - MU.FIRST
        # The official level climbs over months 130 to 165, so its yearly change is up from
        # 130 until twelve months after the climb ends.
        found += first >= 124 and last <= 184 and best["months"] >= 24 and best["p"] == g["p"]
    assert found >= 8


def test_a_fall_in_share_alone_is_not_a_gap():
    """Another issue surges, so this issue's share falls although its own coverage rises.
    The official figure worsens over the same months. The share alone would call it a gap."""
    rng = np.random.default_rng(13)
    n = 120
    climb = np.zeros(n)
    climb[60:84] = np.arange(1, 25) / 24.0
    climb[84:] = 1.0
    own = 100 + 30 * climb + rng.normal(0, 1, n)
    other = 300 + 600 * climb + rng.normal(0, 3, n)
    share = own / (own + other)
    lo = MU.ar1(n, 0.9, rng)
    off = MU.official_from_level(lo + 4 * climb * np.nanstd(core.yearly_change(lo)), "M")
    att = core.Attention(first=MU.FIRST, forms={"share": share, "rate": own})
    m = core.match(off, att)
    o = core.standardize(m.o)
    s, r = core.standardize(m.a["share"]), core.standardize(m.a["rate"])
    alone = core.gap_runs(o, [s], m.ends, 1, RULE)
    assert alone and max(x["months"] for x in alone) >= 12
    assert core.gap_runs(o, [s, r], m.ends, 1, RULE) == []
    res = core.analyse(
        off, att, primary="share", level="rate", settings=MU.settings(2000), seed_key=1
    )
    assert res["gaps"]["runs"] == [] and res["gaps"]["p"] == 1.0
    # The two forms read opposite ways, so the pair gets no band either.
    f = res["forms"]
    assert f["share"]["r"] < 0 < f["rate"]["r"]
    assert (
        rules.pair_band(f["share"], f["rate"], strong=0.5, min_reliability_for_low=0.6)[0]
        == "unclear"
    )


@pytest.mark.slow
def test_false_discovery_control_across_pairs():
    """Sixty unrelated pairs and six with a planted gap, tested together."""
    rng = np.random.default_rng(34)
    cfg = MU.settings(draws=2000, max_draws=40000)
    p = []
    for t in range(60):
        off, att = MU.pair("spiky" if t % 2 else "walk", "walk", "M", 100, 0.0, rng)
        p.append(
            core.analyse(off, att, primary="share", level="rate", settings=cfg, seed_key=t)["gaps"][
                "p"
            ]
        )
    for t in range(6):
        off, att = MU.with_planted_gap(months=274, start=120, length=36, rng=rng, size=4.0)
        p.append(
            core.analyse(off, att, primary="share", level="rate", settings=cfg, seed_key=100 + t)[
                "gaps"
            ]["p"]
        )
    adj = rules.adjust(p)
    flagged = [i for i, a in enumerate(adj) if a <= 0.05]
    assert sum(i >= 60 for i in flagged) >= 5  # the planted ones are found
    assert sum(i < 60 for i in flagged) <= 1  # and at most one of the sixty unrelated
    assert rules.adjust([0.01, None, 0.04]) == [0.02, None, 0.04]


# ------------------------------------------------------------------ bands and ranks
def test_bands_are_read_off_the_interval():
    b = rules.band_from_interval
    assert b(0.55, 0.9, 0.5) == "high"
    assert b(0.1, 0.9, 0.5) == "middle"
    assert b(-0.2, 0.3, 0.5) == "low"
    assert b(-0.8, -0.1, 0.5) == "opposite"
    assert b(-0.2, 0.7, 0.5) == "unclear"  # could be nothing, could be strong
    assert b(None, None, 0.5) == "unclear"

    def form(lo, hi, rel=0.9):
        return {"ci_low": lo, "ci_high": hi, "reliability": rel}

    kw = {"strong": 0.5, "min_reliability_for_low": 0.6}
    assert rules.pair_band(form(0.55, 0.9), None, **kw) == ("high", None)
    assert rules.pair_band(form(0.55, 0.9), form(0.1, 0.8), **kw) == ("middle", None)
    assert rules.pair_band(form(0.55, 0.9), form(-0.2, 0.3), **kw)[0] == "unclear"
    assert rules.pair_band(form(-0.2, 0.3), form(-0.3, 0.2), **kw) == ("low", None)
    # A weak link in a noisy series is not evidence of no link.
    band, why = rules.pair_band(form(-0.2, 0.3, rel=0.4), None, **kw)
    assert band == "unclear" and "noisy" in why


def test_ranks_only_where_intervals_separate():
    r = rules.rank_ranges([(0.6, 0.9), (0.1, 0.5), (0.2, 0.7), (-0.5, 0.0)])
    assert [x["position"] for x in r] == [None, None, None, 4]
    assert (r[0]["best"], r[0]["worst"]) == (1, 2)  # clear of the second and the fourth
    assert (r[1]["best"], r[1]["worst"]) == (2, 3)
    assert (r[2]["best"], r[2]["worst"]) == (1, 3)
    assert all(x["of"] == 4 for x in r)
    apart = rules.rank_ranges([(0.1, 0.2), (0.5, 0.6), (0.3, 0.4)])
    assert [x["position"] for x in apart] == [3, 1, 2]


# ------------------------------------------------------------------ same in, same out
def test_same_series_same_figures_and_other_pairs_do_not_matter():
    rng = np.random.default_rng(2)
    off, att = MU.pair("ar9", "ar9", "M", 100, 0.5, rng)
    cfg = MU.settings(500, 1000)
    a = core.analyse(off, att, primary="share", level="rate", settings=cfg, seed_key=77)
    b = core.analyse(off, att, primary="share", level="rate", settings=cfg, seed_key=77)
    assert a["forms"] == b["forms"] and a["gaps"]["p"] == b["gaps"]["p"]
    c = core.analyse(off, att, primary="share", level="rate", settings=cfg, seed_key=78)
    assert a["forms"]["share"]["r"] == c["forms"]["share"]["r"]
    assert a["forms"]["share"]["ci_low"] != c["forms"]["share"]["ci_low"]


# ------------------------------------------------------------------ version 2 of the gap rule
def test_the_official_change_averaged_over_twelve_months_by_hand():
    monthly = core.Official(ends=MU.FIRST + np.arange(24), change=np.arange(24.0), step=1, window=1)
    s = core.smoothed_official(monthly, 12)
    assert np.isnan(s[:8]).all()  # nine of twelve months are needed
    assert s[8] == np.mean(np.arange(9.0)) and s[11] == 5.5 and s[23] == 17.5
    quarterly = core.Official(
        ends=MU.FIRST + 2 + 3 * np.arange(6), change=np.arange(6.0), step=3, window=3
    )
    q = core.smoothed_official(quarterly, 12)
    assert np.isnan(q[:2]).all() and q[2] == 1.0 and q[3] == 1.5 and q[5] == 3.5
    yearly = core.Official(
        ends=MU.FIRST + 11 + 12 * np.arange(5), change=np.arange(5.0), step=12, window=12
    )
    assert (core.smoothed_official(yearly, 12) == yearly.change).all()
    # A period taken out for a break counts as missing, and too many missing leave no value.
    holes = core.Official(
        ends=MU.FIRST + np.array([0, 1, 2, 3, 4, 5, 6, 7, 20]),
        change=np.ones(9),
        step=1,
        window=1,
    )
    assert np.isnan(core.smoothed_official(holes, 12)).all()


def test_version_2_is_version_1_for_a_yearly_official_series():
    rng = np.random.default_rng(5)
    off, att = MU.pair("ar9", "ar9", "A", 274, 0.0, rng)
    one = core.analyse(
        off, att, primary="share", level="rate", settings=MU.settings(500), seed_key=1
    )
    two = core.analyse(
        off, att, primary="share", level="rate", settings=MU.settings(500, smooth=12), seed_key=1
    )
    assert one["gaps"]["p"] == two["gaps"]["p"] and one["gaps"]["runs"] == two["gaps"]["runs"]
    assert two["gaps"]["smooth_months"] == 0


def test_version_2_changes_the_gap_rule_and_nothing_else():
    rng = np.random.default_rng(6)
    off, att = MU.pair("walk+noise", "ar9", "M", 142, 0.4, rng)
    one = core.analyse(
        off, att, primary="share", level="rate", settings=MU.settings(500), seed_key=2
    )
    two = core.analyse(
        off, att, primary="share", level="rate", settings=MU.settings(500, smooth=12), seed_key=2
    )
    assert one["forms"] == two["forms"]  # the correlation, its interval and the reliability
    assert two["gaps"]["smooth_months"] == 12
    # Eleven more months go to the averaging, and each needs nine of its twelve.
    assert len(one["gaps"]["ends"]) - len(two["gaps"]["ends"]) == 8
    assert (two["gaps"]["ends"] == one["gaps"]["ends"][8:]).all()


def test_version_2_finds_a_planted_gap_under_month_to_month_jitter():
    """A three-year stretch in which the official figure climbs and attention falls, under
    jitter as large as the series' usual yearly swing. The rule reads the 12-month averages,
    so the largest run it finds is the planted stretch, a year or more long. Telling it from
    chance is harder: sluggish series drift apart for years on their own, so the p-value is
    small in most pairs and not in all."""
    cfg = MU.settings(1000, max_draws=20000, smooth=12)
    start, length = 137, 36
    placed = told = 0
    for seed in range(10):
        rng = np.random.default_rng(700 + seed)
        off, att = MU.with_planted_gap(274, start, length, rng, size=2.0, jitter=1.0)
        res = core.analyse(off, att, primary="share", level="rate", settings=cfg, seed_key=seed)
        g = res["gaps"]
        if not g["runs"]:
            continue
        top = max(g["runs"], key=lambda r: r["score"])
        first = g["ends"][top["first"]] - MU.FIRST
        last = g["ends"][top["last"]] - MU.FIRST
        # A yearly change in a 12-month average trails the level by up to two years.
        inside = first >= start and last <= start + length + 24
        placed += bool(inside and top["months"] >= 12)
        told += bool(inside and g["p"] < 0.05)
    assert placed >= 9 and told >= 6


# ------------------------------------------------------------------ the stored calibration
def test_a_form_with_missing_months_does_not_void_the_redraws():
    """The pair is read on the months its redraws cover, and on no others.

    The redraws cover the months in which every form has a yearly change. Here a third form
    lacks its first four months, as a log-ratio does where a share is zero, and the official
    figure and attention move apart from the very start. Found on the first run of version 2
    on real cities: the pair was read at four periods no redraw had a value for, every redraw
    scored zero, and a six-month run came out with the smallest p there is.
    """
    rng = np.random.default_rng(31)
    off, att = MU.with_planted_gap(83, 12, 18, rng, size=3.0)
    third = att.forms["share"].copy()
    third[:4] = np.nan
    holed = core.Attention(first=att.first, forms={**att.forms, "log_ratio": third})
    cfg = MU.settings(1000, max_draws=20000, smooth=12)
    two = core.analyse(off, att, primary="share", level="rate", settings=cfg, seed_key=3)
    three = core.analyse(off, holed, primary="share", level="rate", settings=cfg, seed_key=3)
    # Without the third form the planted run is read from the first period there is.
    assert two["gaps"]["runs"] and two["gaps"]["runs"][0]["first"] == 0
    # With it, the first four periods have fewer than nine of their twelve months in the
    # redraws, so they are not read.
    assert three["gaps"]["ends"][0] - two["gaps"]["ends"][0] == 4
    assert (three["gaps"]["ends"] == two["gaps"]["ends"][4:]).all()
    for res in (two, three):
        g = res["gaps"]
        assert g["runs"] and g["p"] > 1.5 / (g["draws"] + 1)  # some redraw did as well


def test_a_gap_test_stops_when_a_redraw_has_a_missing_value(monkeypatch):
    """A redraw with a missing value scores zero. Left alone, nothing would beat the pair and
    its p would be as small as p can be, so the test stops instead of answering."""
    rng = np.random.default_rng(32)
    off, att = MU.pair("ar9", "ar9", "M", 83, 0.0, rng)
    real = core.phase_randomize

    def with_a_hole(series, draws, rng):
        out = real(series, draws, rng)
        out[..., 30:36] = np.nan  # wide enough that a 12-month average has no value
        return out

    monkeypatch.setattr(core, "phase_randomize", with_a_hole)
    for smooth in (0, 12):
        with pytest.raises(ValueError, match="redraws have missing values"):
            core.analyse(
                off,
                att,
                primary="share",
                level="rate",
                settings=MU.settings(200, smooth=smooth),
                seed_key=1,
            )


def test_the_stored_calibration_is_current_and_meets_the_bar():
    """`python -m och_pipeline alignment calibrate` scores the method on thousands of made-up
    pairs and stores the result. The page is written from the stored numbers, the numbers
    belong to the thresholds in force, and they have to be good enough."""
    res = calibrate.load()
    assert calibrate.OUT.read_text(encoding="utf-8") == calibrate.markdown(res)
    assert res["thresholds_values_sha256"] == rules.thresholds_values_sha256()
    assert res["draws"] == rules.thresholds()["interval"]["draws"]
    s = res["summary"]
    assert s["unrelated_cases"] == 42 and res["trials"] >= 400
    # Unrelated series: about one in twenty, and never far from it in any case.
    assert 0.035 <= s["interval_excludes_zero"]["mean"] <= 0.065
    assert s["interval_excludes_zero"]["max"] <= 0.09
    assert s["gap_p_below_05"]["mean"] <= 0.06 and s["gap_p_below_05"]["max"] <= 0.09
    # Version 2 of the gap rule is held to the same bar, on the same pairs.
    assert s["gap_v2_p_below_05"]["mean"] <= 0.06 and s["gap_v2_p_below_05"]["max"] <= 0.09
    # The study's method on the same pairs is clearly worse.
    assert s["block_bootstrap_excludes_zero"]["mean"] >= 2 * s["interval_excludes_zero"]["mean"]
    # Related series: the interval holds the truth about as often as it claims.
    assert s["interval_holds_truth"]["min"] >= 0.92
