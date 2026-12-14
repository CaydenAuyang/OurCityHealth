"""Break pass on the news method spec code (PR 71): one test per bug found, each written to
fail before its fix. Made-up data only; no model call, no file outside tmp."""

from __future__ import annotations

import math
from collections import Counter

import numpy as np
import pytest

from och_pipeline import config
from och_pipeline.news import reference as RF
from och_pipeline.news import run_spec as RS
from och_pipeline.news.coding import LABELS

SPEC = config.load("news_spec")
ROLES = ["ref_a", "ref_b", "ref_c"]


# -- B1: the lines in news_spec.yml are weighted to the city's pool -------------------------------
def test_pair_kappa_can_be_weighted_to_the_pool():
    """news_spec.yml reference.min_pair_kappa: kappa "weighted to the city's pool like the
    sample". Two models agree on the items that carry most of the pool and disagree on the
    rest; weighted, their kappa is near 1, unweighted near 0."""
    a = ["x", "y"] * 10 + ["x"] * 10 + ["y"] * 10
    b = ["x", "y"] * 10 + ["y"] * 10 + ["x"] * 10
    w = [9.0] * 20 + [0.1] * 20
    k_plain, n = RF.cohen_kappa(a, b)
    k_w, n_w = RF.cohen_kappa(a, b, weights=w)
    assert n == n_w == 40
    assert k_plain == pytest.approx(0.0)
    po = (9.0 * 20) / (9.0 * 20 + 0.1 * 20)
    assert k_w == pytest.approx((po - 0.5) / 0.5)
    panel = {i: {"ref_a": {"f": a[i]}, "ref_b": {"f": b[i]}} for i in range(40)}
    agree = RF.panel_agreement(panel, ["ref_a", "ref_b"], "f", weights=dict(enumerate(w)))
    assert agree["pairs"]["ref_a|ref_b"]["kappa"] == pytest.approx(k_w)
    assert agree["pairs"]["ref_a|ref_b"]["items"] == 40  # the item count stays a count


def test_about_city_precision_recall_and_dropped_share_can_be_weighted():
    """news_spec.yml checks.about_city: precision and recall "weighted to the city's pool"."""
    ref = {1: "mainly", 2: "mainly", 3: "not", 4: "not"}
    jev = {1: "mainly", 2: "not", 3: "mainly", 4: "not"}
    w = {1: 3.0, 2: 1.0, 3: 1.0, 4: 5.0}
    s = RF.about_city_scores(jev, ref, weights=w)
    assert (s["tp"], s["fp"], s["fn"], s["tn"]) == (1, 1, 1, 1)  # counts stay counts
    assert s["precision"] == pytest.approx(3 / 4)
    assert s["recall"] == pytest.approx(3 / 4)
    assert RF.about_city_scores(jev, ref)["precision"] == pytest.approx(0.5)
    d = RF.dropped_share(jev, ref, weights=w)
    assert d["dropped"] == 2 and d["share"] == pytest.approx(1 / 6)


def test_category_kappa_can_be_weighted_like_the_news_gate():
    """The category line is "as in the news gate", whose kappa is weighted to the pool."""
    rule = SPEC["checks"]["category"]
    ref = {i: ("safety" if i < 20 else "health") for i in range(40)}
    pred = dict(ref)
    for i in range(30, 40):
        pred[i] = "safety"  # half of health called safety
    w = {i: (1.0 if i < 30 else 0.01) for i in range(40)}
    plain = RF.category_scores(pred, ref, LABELS, rule)
    weighted = RF.category_scores(pred, ref, LABELS, rule, weights=w)
    assert weighted["by_category"]["health"]["reference_items"] == 20  # a count, not a weight
    assert plain["kappa"] < 0.61 <= weighted["kappa"]
    assert weighted["by_category"]["health"]["kappa"] > plain["by_category"]["health"]["kappa"]


# -- B2, B3: answers that are not answers ----------------------------------------------------------
def test_a_nan_answer_is_no_answer():
    """Answers read through numpy or pandas arrive as NaN when missing. Two of them must not
    become the reference."""
    assert RF.majority(["mainly", np.nan, np.nan]) == RF.UNCLEAR
    assert RF.majority([np.nan, "not", "not"]) == "not"
    k, n = RF.cohen_kappa([np.nan, "x", "y"], ["x", "x", "y"])
    assert n == 2


def test_an_answer_outside_the_allowed_labels_is_no_answer():
    """Spec D1: an unreadable reply counts as no answer. "maybe" twice is not a reference, and
    a misspelt label cannot outvote two real ones."""
    allowed = {"about_city": SPEC["reference"]["about_city_levels"]}
    panel = {
        "i1": {
            r: {"about_city": v} for r, v in zip(ROLES, ["maybe", "maybe", "mainly"], strict=True)
        },
        "i2": {r: {"about_city": v} for r, v in zip(ROLES, ["Mainly", "not", "not"], strict=True)},
        "i3": {
            r: {"about_city": v} for r, v in zip(ROLES, ["mainly", "mainly ", "not"], strict=True)
        },
    }
    ref = RF.reference(panel, ROLES, ["about_city"], allowed=allowed)
    assert ref["i1"]["about_city"] == RF.UNCLEAR
    assert ref["i2"]["about_city"] == "not"
    assert ref["i3"]["about_city"] == RF.UNCLEAR  # "mainly " is not "mainly"
    assert RF.majority(["maybe", "maybe", "mainly"], allowed=["mainly", "partly", "not"]) == (
        RF.UNCLEAR
    )


def test_a_labeler_answer_of_unclear_is_counted_as_missing():
    s = RF.about_city_scores({1: RF.UNCLEAR, 2: "mainly"}, {1: "mainly", 2: "mainly"})
    assert s["missing_answer"] == 1 and s["fn"] == 1


# -- B4: a p-value that is not a number must not hide a rejection ----------------------------------
def test_holm_refuses_a_nan_p_value():
    """A NaN sorted among the p-values stopped the step-down, so an issue whose error drifts
    (p = 0.001) was not rejected and its line would be drawn."""
    with pytest.raises(ValueError, match="not a number"):
        RF.holm({"economy": float("nan"), "safety": 0.001}, 0.05)


def test_stable_error_refuses_values_that_are_not_numbers():
    with pytest.raises(ValueError, match="not a number"):
        RF.stable_error({"2024": [0.1, float("nan")], "2025": [0.0, 0.1]})


# -- B5: corrected shares from bad input -----------------------------------------------------------
def test_ppi_refuses_a_missing_or_nan_reference_value():
    """A None reference value (an unclear item passed through) became NaN and the share came
    out NaN with no error; the NCHS check then failed with "a and b must be positive"."""
    f = np.array([1, 0, 1, 1, 0, 0, 1, 0], float)
    d = np.ones(8)
    with pytest.raises(ValueError, match="not a number"):
        RF.ppi_ratio(f, d, [1, None, 0, 1], [1, 1, 1, 1], f[:4], d[:4])
    with pytest.raises(ValueError, match="not a number"):
        RF.ppi_ratio(f, d, [1, float("nan"), 0, 1], [1, 1, 1, 1], f[:4], d[:4])


def test_dsl_refuses_nan_reference_and_impossible_sampling_chances():
    f = np.ones(4)
    with pytest.raises(ValueError, match="not a number"):
        RF.dsl_ratio(f, f, [float("nan"), 1, 1, 1], [1] * 4, [True, False, False, False], [0.5] * 4)
    with pytest.raises(ValueError, match="sampling chance"):
        RF.dsl_ratio(f, f, [1] * 4, [1] * 4, [True] * 4, [2.0] * 4)


def test_weights_must_be_finite_and_not_negative():
    f = np.array([1, 0, 1, 1], float)
    d = np.ones(4)
    with pytest.raises(ValueError, match="weight"):
        RF.ppi_ratio(f, d, f, d, f, d, w_labeled=[2, -1, 1, 1])
    with pytest.raises(ValueError, match="weight"):
        RF.ppi_ratio(f, d, f, d, f, d, w_unlabeled=[1, float("nan"), 1, 1])


def test_shown_interval_refuses_a_nan_share():
    with pytest.raises(ValueError, match="not a number"):
        RF.shown_interval(float("nan"), 0.001, 100, SPEC["interval"])
    # an infinite variance (one labeled item) is a real case: not drawn, no error
    assert not RF.shown_interval(0.2, math.inf, 100, SPEC["interval"])["shown"]


# -- B6: "unclear" is not a disagreement with the publisher's section ------------------------------
def test_section_agreement_leaves_out_unclear_answers_and_counts_them():
    items = [
        {"item_id": i, "url": f"https://x.com/crime/s-{i}", "city": "lviv", "language": "uk"}
        for i in range(4)
    ]
    panel_ref = {
        0: {"category": "safety"},
        1: {"category": "safety"},
        2: {"category": RF.UNCLEAR},
        3: {"category": RF.UNCLEAR},
    }
    out = RF.section_agreement(
        items, {"panel": panel_ref}, category_sections={"safety": ["crime"]}, local=[]
    )
    src = out["lviv|uk"]["sources"]["panel"]
    assert src["category_agrees"] == 1.0
    assert src["category_unclear"] == 2


# -- B7: an item listed twice counts once ----------------------------------------------------------
def test_panel_agreement_counts_a_repeated_item_once():
    panel = {
        i: {"a": {"f": "x" if i % 2 else "y"}, "b": {"f": "x" if i % 3 else "y"}} for i in range(60)
    }
    once = RF.panel_agreement(panel, ["a", "b"], "f")
    twice = RF.panel_agreement(panel, ["a", "b"], "f", items=list(range(60)) + list(range(30)))
    assert twice["items"] == 60 and twice["pairs"] == once["pairs"]


# -- B8: impossible counts are refused -------------------------------------------------------------
def test_unreadable_shift_refuses_more_readable_pages_than_drawn():
    rule = SPEC["checks"]["unreadable_shift"]
    all_c = {("o", "m1"): Counter(safety=1, health=9)}
    with pytest.raises(ValueError, match="more readable"):
        RF.unreadable_shift(all_c, {("o", "m1"): Counter(safety=5, health=9)}, rule)
    with pytest.raises(ValueError, match="not in the draw"):
        RF.unreadable_shift(all_c, {("p", "m1"): Counter(safety=1)}, rule)


def test_mix_shift_refuses_negative_counts():
    with pytest.raises(ValueError, match="negative"):
        RF.mix_shift({"a": 5, "b": -3}, {"a": 1, "b": 1}, SPEC["checks"]["topic_mix"])


# -- the draw-size report: every figure in DRAW_SIZE.md comes from the step ------------------------
def test_every_article_count_is_the_panel_outlets_pile():
    """DRAW_SIZE.md's "Every article" row (54,025,227) was not written by the step. It is the
    sum of the piles of current panel outlets in every city of the pull."""
    pile = {("c1", "o1", "m1"): 50, ("c1", "o2", "m1"): 7, ("c1", "gone", "m1"): 100}
    pile[("c2", "o9", "m1")] = 3
    panels = {"c1": [{"id": "o1"}, {"id": "o2"}], "c2": [{"id": "o9"}]}
    assert RS.pile_items(pile, panels) == 60
    assert RS.pile_items(pile, panels, {"c1"}) == 57
    assert RS.jev_items(pile, panels, 10**9) == RS.pile_items(pile, panels)
