"""News method spec: intervals, the draw-size test and scoring against the reference panel.

Every test uses made-up data with a known answer. No model call, no file outside tmp."""

from __future__ import annotations

import math
from collections import Counter

import numpy as np
import pytest

from och_pipeline import config
from och_pipeline.news import drawsize as DS
from och_pipeline.news import intervals as IV
from och_pipeline.news import reference as RF
from och_pipeline.news.coding import LABELS

SPEC = config.load("news_spec")


# -- intervals ------------------------------------------------------------------------------------
def _binom_cdf_form(a: int, b: int, x: float) -> float:
    n = a + b - 1
    return sum(math.comb(n, j) * x**j * (1 - x) ** (n - j) for j in range(a, n + 1))


@pytest.mark.parametrize("a,b", [(1, 1), (2, 3), (5, 5), (7, 2), (30, 70)])
@pytest.mark.parametrize("x", [0.01, 0.2, 0.5, 0.83])
def test_betainc_matches_binomial_sum(a, b, x):
    assert IV.betainc(a, b, x) == pytest.approx(_binom_cdf_form(a, b, x), abs=1e-10)


def test_clopper_pearson_known_values():
    lo, hi = IV.clopper_pearson(0, 10)
    assert lo == 0.0
    assert hi == pytest.approx(1 - 0.025 ** (1 / 10), abs=1e-8)
    lo, hi = IV.clopper_pearson(5, 10)
    assert lo == pytest.approx(0.187086, abs=1e-5)
    assert hi == pytest.approx(0.812914, abs=1e-5)
    assert IV.clopper_pearson(3, 0) == (0.0, 1.0)


def test_korn_graubard_is_clopper_pearson_under_simple_sampling():
    p, n = 0.3, 200
    assert IV.korn_graubard(p, p * (1 - p) / n, n) == pytest.approx(
        IV.clopper_pearson(p * n, n), abs=1e-9
    )


def test_effective_n_is_capped_at_the_nominal_size():
    assert IV.effective_n(0.2, 0.2 * 0.8 / 500, 100) == 100  # smaller variance than SRS
    assert IV.effective_n(0.2, 0.2 * 0.8 / 50, 100) == pytest.approx(50)
    assert IV.effective_n(0.0, 0.01, 80) == 80
    assert IV.effective_n(0.4, 0.0, 80) == 80  # every item read


def test_nchs_rule():
    rule = SPEC["interval"]

    def shown(p, var, n):
        lo, hi = IV.korn_graubard(p, var, n)
        return IV.nchs_present(p, lo, hi, n, IV.effective_n(p, var, n), rule)

    assert shown(0.2, 0.2 * 0.8 / 29, 29) == (False, "fewer than 30 items")
    assert shown(0.2, 0.2 * 0.8 / 20, 400)[1].startswith("effective sample size")
    assert shown(0.4, 0.4 * 0.6 / 40, 40)[1].startswith("interval 0.3 wide")
    ok, why = shown(0.02, 0.02 * 0.98 / 150, 150)  # narrow in points, wide against 2%
    assert not ok and "times the share" in why
    assert shown(0.2, 0.2 * 0.8 / 2000, 2000) == (True, "")
    assert shown(0.0, 0.0, 2000)[0]  # 0 of 2,000: interval under 0.05 wide
    assert not shown(0.0, 0.0, 40)[0]  # 0 of 40: too wide to say "none"


# -- draw-size test -------------------------------------------------------------------------------
def _counts(per_outlet_month: int, months: list[str], outlets: list[str], share: float, seed=1):
    rng = np.random.default_rng(seed)
    j = LABELS.index("economy")
    out = {}
    for o in outlets:
        for m in months:
            c = np.zeros(len(LABELS), int)
            k = rng.binomial(per_outlet_month, share)
            c[j] = k
            c[LABELS.index("not_civic")] = per_outlet_month - k
            out[(o, m)] = c
    return out


MONTHS = [f"{y}-{m:02d}" for y in (2024, 2025) for m in range(1, 13)]


def test_simulate_is_nested_keeps_about_two_thirds_and_honours_the_cap():
    counts = _counts(200, MONTHS, ["a", "b", "c", "d"], 0.1)
    sims = DS.simulate(counts, [1000, 400], keep=2 / 3, seed="s", city="x")
    for key, c in counts.items():
        big, small = sims[1000][key], sims[400][key]
        assert big.sum() <= c.sum() and np.all(small <= big)
        assert small.sum() <= math.ceil(400 / 4)
    total = sum(v.sum() for v in sims[1000].values())
    stored = sum(v.sum() for v in counts.values())
    assert total / stored == pytest.approx(2 / 3, abs=0.02)
    again = DS.simulate(counts, [1000, 400], keep=2 / 3, seed="s", city="x")
    assert all(np.array_equal(again[400][k], sims[400][k]) for k in counts)
    other = DS.simulate(counts, [1000, 400], keep=2 / 3, seed="t", city="x")
    assert any(not np.array_equal(other[400][k], sims[400][k]) for k in counts)


def test_monthly_share_and_finite_population_variance():
    j = LABELS.index("economy")
    a = np.zeros(len(LABELS), int)
    a[j], a[0] = 10, 30
    b = np.zeros(len(LABELS), int)
    b[j], b[0] = 20, 20
    kept = {("a", "2025-01"): a, ("b", "2025-01"): b}
    pile = {("a", "2025-01"): 600, ("b", "2025-01"): 60}  # b's draw is all of its kept pile
    share, var, items = DS.monthly(kept, pile, ["2025-01", "2025-02"], keep=2 / 3)
    assert share[0, j] == pytest.approx((0.25 + 0.5) / 2)
    k_a = 400
    expect = (0.25 * 0.75 / 40 * (k_a - 40) / (k_a - 1) + 0) / 4
    assert var[0, j] == pytest.approx(expect)
    assert items[0] == 80 and math.isnan(share[1, j])


def test_year_change_needs_nine_prior_months():
    vals = np.full(24, 0.1)
    vals[12:] = 0.12
    v = np.full(24, 1e-5)
    it = np.full(24, 100.0)
    yc = DS.year_change(vals, v, it)
    assert yc["change"] == pytest.approx(0.02)
    assert yc["var_change"] == pytest.approx(1e-5 / 12 * 2)
    vals[:3] = np.nan  # 9 of the 12 prior months
    assert DS.year_change(vals, v, it)["change"] is not None
    vals[:4] = np.nan  # 8 of 12
    assert DS.year_change(vals, v, it)["change"] is None


def test_a_line_is_one_point_at_five_percent():
    assert DS.a_line(0.05) == pytest.approx(0.01)
    assert DS.a_line(0.20) == pytest.approx(0.01 * math.sqrt(0.16 / 0.0475))


def test_compare_flags_a_reading_outside_its_interval():
    base = {
        "reading": 0.10,
        "var_reading": 1e-6,
        "change": 0.0,
        "var_change": 1e-6,
        "stable_agrees": True,
        "interval": [0.098, 0.102],
    }
    near = {
        **base,
        "reading": 0.101,
        "var_reading": 4e-6,
        "interval": [0.097, 0.105],
        "var_change": 4e-6,
    }
    far = {**near, "reading": 0.11, "interval": [0.106, 0.114], "stable_agrees": False}
    c = DS.compare(base, near)
    assert c["c_inside"] and not c["b_flip"] and c["a_pass"]
    c = DS.compare(base, far)
    assert not c["c_inside"] and c["b_flip"]
    assert DS.expected_outside(base, near) < 0.05


def test_draw_size_readings_on_made_up_city():
    """With 4 outlets of 200 items a month, a 400 draw reads the same shares as 1,000 within
    its interval, and its change interval is wider."""
    outlets = ["a", "b", "c", "d"]
    counts = _counts(200, MONTHS, outlets, 0.08, seed=3)
    pile = {k: 2000 for k in counts}
    sims = DS.simulate(counts, [1000, 400], keep=2 / 3, seed="s", city="x")
    rule = config.load("gates")["news"]["stable_panel"]
    res = {
        n: DS.city_readings(
            sims[n], pile, MONTHS, ["economy"], 2 / 3, outlets=outlets, stable_rule=rule
        )["economy"]
        for n in sims
    }
    assert res[1000]["reading"] == pytest.approx(0.08, abs=0.01)
    assert res[400]["var_change"] > res[1000]["var_change"]
    lo, hi = res[400]["interval"]
    assert lo <= res[1000]["reading"] <= hi
    assert 0 <= res[400]["noise_share"] <= 1


# -- reference panel ------------------------------------------------------------------------------
def test_majority_and_unclear():
    assert RF.majority(["mainly", "mainly", "not"]) == "mainly"
    assert RF.majority(["mainly", "partly", "not"]) == RF.UNCLEAR
    assert RF.majority(["mainly", None, "mainly"]) == "mainly"
    assert RF.majority(["mainly", None, "not"]) == RF.UNCLEAR
    assert RF.majority(["mainly", None, None]) == RF.UNCLEAR
    assert RF.majority([]) == RF.UNCLEAR
    assert RF.majority(["unclear", "unclear", "mainly"]) == RF.UNCLEAR


def test_reference_from_panel_rows():
    panel = {
        "i1": {"ref_a": {"category": "safety"}, "ref_b": {"category": "safety"}, "ref_c": None},
        "i2": {
            "ref_a": {"category": "safety"},
            "ref_b": {"category": "health"},
            "ref_c": {"category": "economy"},
        },
    }
    ref = RF.reference(panel, ["ref_a", "ref_b", "ref_c"], ["category"])
    assert ref == {"i1": {"category": "safety"}, "i2": {"category": RF.UNCLEAR}}
    assert RF.unclear_counts(ref, ["category"]) == {"category": {"items": 2, "unclear": 1}}


def test_cohen_kappa_known_value():
    # 2x2 table: 20 yes/yes, 5 yes/no, 10 no/yes, 15 no/no: po 0.7, pe 0.5, kappa 0.4.
    a = ["y"] * 25 + ["n"] * 25
    b = ["y"] * 20 + ["n"] * 5 + ["y"] * 10 + ["n"] * 15
    k, n = RF.cohen_kappa(a, b)
    assert n == 50 and k == pytest.approx(0.4)
    assert RF.cohen_kappa(["y", "y"], ["y", "y"]) == (None, 2)
    assert RF.cohen_kappa([None, "y"], ["y", None]) == (None, 0)
    with pytest.raises(ValueError):
        RF.cohen_kappa(["y"], [])


def test_krippendorff_alpha_textbook_example():
    """Krippendorff (2011), 'Computing Krippendorff's alpha-reliability', nominal example:
    four observers, twelve units, alpha 0.743."""
    obs = [
        [1, 2, 3, 3, 2, 1, 4, 1, 2, None, None, None],
        [1, 2, 3, 3, 2, 2, 4, 1, 2, 5, None, 3],
        [None, 3, 3, 3, 2, 3, 4, 2, 2, 5, 1, None],
        [1, 2, 3, 3, 2, 4, 4, 1, 2, 5, 1, None],
    ]
    units = [[o[u] for o in obs] for u in range(12)]
    assert RF.krippendorff_alpha(units) == pytest.approx(0.743, abs=5e-4)
    assert RF.krippendorff_alpha([["a", "a"], ["b", "b"]]) == pytest.approx(1.0)
    assert RF.krippendorff_alpha([["a", "a"], ["a", "a"]]) is None


def test_field_trust_rule():
    rule = SPEC["reference"]
    roles = ["ref_a", "ref_b", "ref_c"]
    rng = np.random.default_rng(0)
    truth = rng.choice(["safety", "health", "economy", "not_civic"], 200)

    def noisy(p_wrong):
        flip = rng.random(200) < p_wrong
        other = rng.choice(["safety", "health", "economy", "not_civic"], 200)
        return np.where(flip, other, truth)

    good = {r: noisy(0.05) for r in roles}
    panel = {i: {r: {"category": str(good[r][i])} for r in roles} for i in range(200)}
    agree = RF.panel_agreement(panel, roles, "category")
    assert RF.field_trusted(agree, rule)[0]
    bad = {**good, "ref_c": noisy(0.7)}
    panel = {i: {r: {"category": str(bad[r][i])} for r in roles} for i in range(200)}
    ok, why = RF.field_trusted(RF.panel_agreement(panel, roles, "category"), rule)
    assert not ok and "ref_c" in why
    few = {i: panel[i] for i in range(40)}
    ok, why = RF.field_trusted(RF.panel_agreement(few, roles, "category"), rule)
    assert not ok and "under 50" in why


def test_about_city_precision_recall_and_dropped_share():
    ref = {1: "mainly", 2: "mainly", 3: "not", 4: "partly", 5: RF.UNCLEAR, 6: "mainly"}
    jev = {1: "mainly", 2: "not", 3: "mainly", 4: "not", 5: "mainly", 6: None}
    s = RF.about_city_scores(jev, ref)
    assert (s["tp"], s["fp"], s["fn"], s["tn"]) == (1, 1, 2, 1)
    assert s["precision"] == 0.5 and s["recall"] == pytest.approx(1 / 3)
    assert s["unclear_reference"] == 1 and s["missing_answer"] == 1
    assert not RF.about_city_passes(s, SPEC["checks"]["about_city"])
    d = RF.dropped_share(jev, ref)
    assert d == {"dropped": 3, "about_city": 2, "share": pytest.approx(2 / 3)}
    old = {1: "yes", 2: "yes", 3: "no", 4: "no", 6: "yes"}
    s = RF.about_city_scores(old, ref, positive_pred=("yes",))
    assert s["precision"] == 1.0 and s["recall"] == 1.0


def test_category_scores_per_category_line():
    rule = SPEC["checks"]["category"]
    ref = {i: ("safety" if i < 30 else "health" if i < 60 else "transport") for i in range(65)}
    pred = dict(ref)
    for i in range(10):
        pred[i] = "health"  # a third of safety called health
    pred[61] = None
    res = RF.category_scores(pred, ref, LABELS, rule)
    assert set(res["by_category"]) == {"safety", "health"}  # transport has 5 reference items
    assert res["missing_answer"] == 1
    assert res["by_category"]["safety"]["kappa"] < 0.9
    assert res["passes"] == all(v["kappa"] >= 0.61 for v in res["by_category"].values())
    perfect = RF.category_scores(ref, ref, LABELS, rule)
    assert perfect["passes"] and perfect["kappa"] == pytest.approx(1.0)


def test_section_agreement():
    items = [
        {"item_id": 1, "url": "https://x.com/crime/story-1", "city": "lviv", "language": "uk"},
        {"item_id": 2, "url": "https://x.com/lviv/story-2", "city": "lviv", "language": "uk"},
        {"item_id": 3, "url": "https://x.com/Local_News/story-3", "city": "lviv", "language": "uk"},
        {"item_id": 4, "url": "https://x.com/crime", "city": "lviv", "language": "uk"},
    ]
    answers = {
        "jev": {
            1: {"category": "safety", "about_city": "mainly"},
            2: {"about_city": "partly"},
            3: {"about_city": "mainly"},
        },
    }
    out = RF.section_agreement(
        items,
        answers,
        category_sections={"safety": ["crime"]},
        local=SPEC["sections"]["local"],
    )
    row = out["lviv|uk"]
    assert row["in_category_section"] == 1  # item 4's only segment is the article itself
    assert row["in_local_section"] == 2
    src = row["sources"]["jev"]
    assert src["category_agrees"] == 1.0
    assert src["local_mainly"] == 0.5 and src["local_mainly_or_partly"] == 1.0


def test_pool_weights_reproduce_the_site_average():
    keys = [("a", "m1")] * 3 + [("b", "m1")] + [("a", "m2")] * 2
    w = RF.pool_weights(keys)
    assert w.sum() == pytest.approx(1.0)
    y = np.array([1, 0, 0, 1, 1, 0], float)
    # m1: outlet a 1/3, b 1 -> 2/3; m2: a 1/2 -> 1/2; site = (2/3 + 1/2) / 2
    assert w @ y == pytest.approx((2 / 3 + 0.5) / 2)


def _world(rng, n_draw, n_ref, share_true, bias):
    """Made-up draw: true about-city flag and category; Jev keeps fewer real items and calls
    some of them economy when they are not (a known bias)."""
    about = rng.random(n_draw) < 0.7
    econ = rng.random(n_draw) < share_true
    jev_about = about & (rng.random(n_draw) > 0.1) | (~about & (rng.random(n_draw) < 0.05))
    jev_econ = econ | (rng.random(n_draw) < bias)
    ref = rng.choice(n_draw, n_ref, replace=False)
    return about, econ, jev_about, jev_econ, ref


@pytest.mark.parametrize("method", ["ppi", "dsl"])
def test_corrected_share_covers_the_truth(method):
    """Over 300 made-up worlds the 95% interval holds the true share about 95% of the time,
    while Jev's raw share is biased."""
    rng = np.random.default_rng(11)
    truth, cover, raw = 0.10, 0, []
    for _ in range(300):
        about, econ, ja, je, ref = _world(rng, 4000, 300, truth, 0.06)
        f_num, f_den = (ja & je).astype(float), ja.astype(float)
        g_num, g_den = (about & econ).astype(float), about.astype(float)
        if method == "ppi":
            r = RF.ppi_ratio(f_num, f_den, g_num[ref], g_den[ref], f_num[ref], f_den[ref])
        else:
            inr = np.zeros(4000, bool)
            inr[ref] = True
            r = RF.dsl_ratio(f_num, f_den, list(g_num), list(g_den), inr, np.full(4000, 300 / 4000))
        half = 1.96 * math.sqrt(r["variance"])
        target = g_num.sum() / g_den.sum()  # the draw's own true share
        cover += abs(r["share"] - target) <= half
        raw.append(f_num.sum() / f_den.sum())
    assert 0.92 <= cover / 300 <= 0.98
    assert np.mean(raw) > truth + 0.04  # uncorrected share is biased upwards


def test_ppi_with_no_error_equals_the_plain_share_and_rejects_bad_input():
    f = np.array([1, 0, 1, 1, 0, 0, 1, 0], float)
    d = np.ones(8)
    r = RF.ppi_ratio(f, d, f[:4], d[:4], f[:4], d[:4])
    assert r["share"] == pytest.approx(0.5) and r["correction"] == (0.0, 0.0)
    with pytest.raises(ValueError):
        RF.ppi_ratio(f, d[:3], f, d, f, d)
    with pytest.raises(ValueError):
        RF.ppi_ratio(f, d, f[:4], d[:4], f[:4], d[:4], w_labeled=[0, 0, 0, 0])
    zero = RF.ppi_ratio(
        np.zeros(8), np.zeros(8), np.zeros(2), np.zeros(2), np.zeros(2), np.zeros(2)
    )
    assert zero["share"] is None


def test_dsl_refuses_a_sampled_item_with_zero_chance_or_no_reference():
    f = np.ones(3)
    with pytest.raises(ValueError):
        RF.dsl_ratio(f, f, [1, 1, 1], [1, 1, 1], [True, False, False], [0, 0.5, 0.5])
    with pytest.raises(ValueError):
        RF.dsl_ratio(f, f, [None, 1, 1], [1, 1, 1], [True, False, False], [0.5, 0.5, 0.5])


def test_chi2_sf_known_values():
    assert IV.chi2_sf(3.841459, 1) == pytest.approx(0.05, abs=1e-6)
    assert IV.chi2_sf(11.0705, 5) == pytest.approx(0.05, abs=1e-5)
    assert IV.chi2_sf(2.0, 2) == pytest.approx(math.exp(-1), abs=1e-12)
    assert IV.chi2_sf(0.0, 4) == 1.0 and IV.chi2_sf(math.inf, 4) == 0.0


def test_stable_error_flags_an_issue_where_jev_drifts():
    rng = np.random.default_rng(5)
    steady = {str(y): rng.normal(0.02, 0.3, 400) for y in range(2020, 2026)}
    s = RF.stable_error(steady)
    assert s["df"] == 5 and s["p"] > 0.05
    drift = dict(steady)
    drift["2025"] = rng.normal(0.25, 0.3, 400)
    d = RF.stable_error(drift)
    assert d["p"] < 1e-6
    assert RF.holm({"economy": d["p"], "safety": s["p"], "health": None}, 0.05) == ["economy"]
    assert RF.stable_error({"2024": [0.1]})["p"] is None
    assert RF.stable_error({"2024": [0.0, 0.0], "2025": [1.0, 1.0]})["p"] == 0.0
    assert RF.stable_error({"2024": [0.0, 0.0], "2025": [0.0, 0.0]})["p"] == 1.0


def test_holm_step_down():
    p = {"a": 0.01, "b": 0.02, "c": 0.06}
    assert RF.holm(p, 0.05) == ["a", "b"]  # 0.01 <= 0.05/3, 0.02 <= 0.05/2, 0.06 > 0.05
    assert RF.holm({"a": 0.03, "b": 0.001}, 0.05) == ["b", "a"]
    assert RF.holm({}, 0.05) == []


def test_shown_interval_clips_and_applies_nchs():
    rule = SPEC["interval"]
    r = RF.shown_interval(-0.004, 1e-6, 2000, rule)
    assert r["clipped"] and r["share"] == 0.0
    r = RF.shown_interval(0.15, 0.15 * 0.85 / 1500, 1500, rule)
    assert r["shown"] and r["interval"][0] < 0.15 < r["interval"][1]
    assert not RF.shown_interval(0.15, 0.15 * 0.85 / 25, 25, rule)["shown"]
    assert RF.shown_interval(None, None, 10, rule)["reason"] == "no estimate"


def test_mix_shift_and_unreadable_reweighting():
    rule = SPEC["checks"]["unreadable_shift"]
    a = {"safety": 50, "health": 50}
    assert RF.mix_shift(a, {"safety": 52, "health": 48}, rule)["passes"]
    res = RF.mix_shift(a, {"safety": 60, "health": 40}, rule)
    assert not res["passes"] and res["issue"] in ("safety", "health")
    assert res["tvd"] == pytest.approx(0.10)
    assert not RF.mix_shift({}, a, rule)["passes"]
    all_c = {("o", "m1"): Counter(safety=10, health=10), ("o", "m2"): Counter(safety=5, health=15)}
    # readable pages drop at random within each outlet-month: no shift
    read = {("o", "m1"): Counter(safety=5, health=5), ("o", "m2"): Counter(safety=1, health=3)}
    res = RF.unreadable_shift(all_c, read, rule)
    assert res["tvd"] == pytest.approx(0.0) and res["passes"]
    # every safety page unreadable in m1: the mix moves
    read = {("o", "m1"): Counter(health=10), ("o", "m2"): Counter(safety=5, health=15)}
    assert not RF.unreadable_shift(all_c, read, rule)["passes"]
    read = {("o", "m1"): Counter()}
    assert RF.unreadable_shift(all_c, read, rule)["outlet_months_without_readable_page"] == 2
