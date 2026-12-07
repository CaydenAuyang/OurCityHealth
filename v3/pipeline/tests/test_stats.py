"""The statistics on made-up series where the answer is known (from the study's test file)."""

import numpy as np
import pytest

from och_pipeline import stats as S
from och_pipeline.periods import month_end_date, month_index, month_text
from tests.synthetic import make_pair, many, run


def test_months():
    assert month_index("2015-02") == 2015 * 12 + 1
    assert month_text(month_index("2026-10")) == "2026-10"
    assert month_text(month_index("2020-01") - 12) == "2019-01"
    assert month_end_date(month_index("2024-02")) == "2024-02-29"
    with pytest.raises(ValueError):
        month_index("2024-13")


def test_yearly_change_rules():
    start = month_index("2010-01")
    s = {start + i: 100 * 1.02 ** (i / 12) for i in range(48)}  # grows 2% a year
    last = start + 47
    ch = S.yearly_change(s, "pct_log", "higher")
    assert abs(ch[last] - 100 * np.log(1.02)) < 1e-9
    pts = S.yearly_change(s, "points", "lower")
    assert abs(pts[last] + (s[last] - s[last - 12])) < 1e-9  # lower is worse: sign flips
    infl = S.yearly_change(s, "inflation_points", "faster")
    assert abs(infl[last]) < 1e-9 and len(infl) == 24  # steady inflation: no change
    assert len(ch) == 36
    with pytest.raises(ValueError):
        S.yearly_change(s, "nonsense", "higher")


def test_yearly_change_skips_missing_and_non_positive_values():
    start = month_index("2020-01")
    s = {start: 10.0, start + 12: 0.0, start + 24: 5.0, start + 36: float("nan")}
    assert S.yearly_change(s, "pct_log", "higher") == {}
    assert S.yearly_change(s, "points", "higher") == {start + 12: -10.0, start + 24: 5.0}


def test_window_mean_needs_three_quarters_of_the_window():
    att = {m: 1.0 for m in range(100, 112)}
    del att[105], att[106], att[107]
    assert S.window_mean(att, [111], 12) == {111: 1.0}  # 9 of 12 months
    del att[108]
    assert S.window_mean(att, [111], 12) == {}  # 8 of 12 months


def test_equal_weight_per_pair():
    rng = np.random.default_rng(0)
    mix = make_pair("long", 240, 0.9, rng) + many("s", 9, 10, 0.0, rng, freq="A")
    assert S.pooled_fit(mix)["beta"] < 0.4  # the long pair alone would give about 0.7


def test_made_up_series_give_the_known_answers():
    out = run()
    assert out["series_that_move_together"]["interval_excludes_zero"]
    assert 0.2 < out["series_that_move_together"]["slope"] < 0.8
    assert out["series_that_do_not"]["interval_includes_zero"]
    assert out["asymmetry_built_in"]["diff_ci_low"] > 0
    lo, hi = out["symmetric_diff_interval"]
    assert lo < 0 < hi
    assert out["equal_weight_beta"] < 0.4
    assert out["lead_lag_built_in_3_months"]["best_lag"] == 3
    assert out["lead_lag_built_in_3_months"]["p_perm"] < 0.05
    # The interval is too narrow on persistent series: 7 of 40, not 2 of 40. Known and stated.
    assert out["false_positive_check"]["intervals_that_wrongly_excluded_zero"] == 7


def test_opposite_share_and_runs():
    a = [1, 1, -1, -1, -1, -1, -1, -1, 1, 1.0]
    o = [1.0] * 10
    share, n = S.opposite_share(a, o)
    assert abs(share - 0.6) < 1e-9 and n == 10
    start = month_index("2020-01")
    rows = [{"t": start + i, "a": a[i], "o": o[i]} for i in range(10)]
    runs = S.opposite_runs(rows)
    assert len(runs) == 1
    assert (runs[0]["months"], runs[0]["start"], runs[0]["end"]) == (6, "2020-03", "2020-08")
    assert runs[0]["official_direction"] == "worsening"
    assert runs[0]["attention_direction"] == "falling"
    # a gap in the months ends a run
    gapped = [r for r in rows if r["t"] != start + 5]
    assert S.opposite_runs(gapped) == []
    assert S.opposite_runs(rows, min_len=7) == []


def test_benjamini_hochberg_hand_worked():
    adj = S.benjamini_hochberg([0.01, 0.04, 0.03, 0.5])
    assert np.allclose(adj, [0.04, 0.0533333, 0.0533333, 0.5], atol=1e-5)
    with_missing = S.benjamini_hochberg([0.01, float("nan")])
    assert with_missing[0] == 0.01 and np.isnan(with_missing[1])


def test_block_resample_keeps_blocks_together():
    rng = np.random.default_rng(1)
    idx = S.block_resample_index(36, 12, rng)
    assert len(idx) == 36
    for start in (0, 12, 24):
        block = idx[start : start + 12]
        assert list(block) == list(range(block[0], block[0] + 12))
