"""The exploratory lead-lag test on made-up series with known answers (fast cases only; the
full check is ``python -m och_pipeline.explore.made_up_leadlag``)."""

from __future__ import annotations

import numpy as np

from och_pipeline.explore import leadlag as L
from och_pipeline.explore import made_up_leadlag as M


def _group(kind: str, lead: int, count: int, seed: int, freq: str = "M"):
    rng = np.random.default_rng(seed)
    pairs = [M.one_pair(kind, M.MONTHS, rng, freq, lead, i) for i in range(count)]
    return L.run_group(pairs, M.FIRST, L.Options(draws=300, seed=seed + 1))


def test_sign_convention_attention_first_is_positive():
    res = _group("attention-first", 6, 6, 11)
    assert np.all(res["observed"]["lead"] > 0)
    res = _group("official-first", -6, 6, 12)
    assert np.all(res["observed"]["lead"] < 0)


def test_planted_lead_is_found_and_same_month_is_not():
    lead = _group("attention-first", 6, 6, 13)
    p = [L.two_sided_p(lead["observed"]["lead"][i], lead["null"]["lead"][:, i]) for i in range(6)]
    assert sum(x < 0.05 for x in p) >= 5
    same = _group("together:quiet-attention", 0, 6, 14)
    p = [L.two_sided_p(same["observed"]["lead"][i], same["null"]["lead"][:, i]) for i in range(6)]
    assert sum(x < 0.05 for x in p) <= 1


def test_same_period_angle_sees_a_relation():
    res = _group("together:quiet-official", 0, 4, 15)
    p = [L.two_sided_p(res["observed"]["level"][i], res["null"]["level"][:, i]) for i in range(4)]
    assert all(x < 0.01 for x in p)


def test_pandemic_mask_removes_both_years_of_a_yearly_change():
    x = np.zeros(60)
    first = 2019 * 12
    out = L.mask_months(x, first, (2020 * 12 + 2, 2021 * 12 + 5))
    t = first + np.arange(60)
    gone = t[np.isnan(out)]
    assert gone.min() == 2020 * 12 + 2 and gone.max() == 2022 * 12 + 5


def test_pooled_redraws_share_phases():
    rng = np.random.default_rng(16)
    pairs = M.family("unrelated", M.MONTHS, rng, 8)
    res = L.run_group(pairs, M.FIRST, L.Options(draws=200, seed=17))
    nul = res["null"]["level"]
    # Attention series that share a national movement stay related across redraws.
    c = np.corrcoef(nul[:, 0], nul[:, 1])[0, 1]
    assert c > 0.2
