"""The two-stage run of the Jev check and its stop rule (DECISIONS.md, "A two-stage run with a
stop rule"): what stage 1 settles, the best case each of Jev's figures can still reach, and
when the check can no longer pass.

The bound is checked the hard way: on small groups every answer the tie-breaker could give
is tried, the real scoring functions are applied to each, and the bound must never be beaten
and never call a group lost that some set of answers would pass."""

import copy
import itertools
import random

import pytest

from och_pipeline import config
from och_pipeline.news import jev_check as C
from och_pipeline.news import panel as P
from och_pipeline.news import reference as REF
from och_pipeline.news import tiebreak

A, B, T = "ref_a", "ref_c", "ref_b"  # the two that read everything, then the tie-breaker
LEVELS = ["mainly", "partly", "not"]
CATS = ["safety", "economy", "housing", "not_civic"]  # the same after the cut
G = "x|eng"


def _spec(min_items=2, min_pair=4, draws=8, reads=None):
    """The real spec with the counts a small group can reach. No line moves: 0.61, 0.85 and
    the majority of two stay as they are."""
    s = copy.deepcopy(config.load("news_spec"))
    s["checks"]["category"]["min_reference_items"] = min_items
    s["reference"]["min_pair_items"] = min_pair
    s["tie_break"]["audit"]["min_reads_per_group"] = reads or min_pair
    s["tie_break"]["bootstrap"]["draws"] = draws
    s["jev_check"]["pass"]["bootstrap"]["draws"] = draws
    return s


def _group(seed, n=12, differ=0.3, jev_right=0.8):
    """A random small group after stage 1: hits, Jev's answers and the two models' answers."""
    rng = random.Random(seed)
    hits, jev, panel = {}, {}, {}
    for k in range(n):
        i = f"i{k:02d}"
        hits[i] = rng.choice([1, 1, 1, 2, 3])
        about, cat = rng.choice(LEVELS[:2] + ["mainly"]), rng.choice(CATS)
        a = {"about_city": about, "category": cat, "tone": "neutral"}
        b = dict(a)
        if rng.random() < differ:
            b["category"] = rng.choice([c for c in CATS if c != cat])
        if rng.random() < differ:
            b["about_city"] = rng.choice([x for x in LEVELS if x != about])
        if rng.random() < 0.08:
            b = None  # the second model gave no usable reply
        elif rng.random() < 0.05:
            b["category"] = "made_up_label"
        panel[i] = {A: a, B: b}
        right = rng.random() < jev_right
        jev[i] = {
            "category": cat if right else rng.choice([*CATS, "governance", C.NO_ANSWER]),
            "about_city": "yes" if (about == "mainly") == right else "no",
        }
    return hits, jev, panel


def _open(panel, field, ok):
    """The articles whose reference on ``field`` is still open after stage 1."""
    two = C.cut_panel(panel)
    return [
        i
        for i in sorted(panel)
        if C._open_or_settled(two[i].get(A), two[i].get(B), field, ok)[0] is None
    ]


def _scores(hits, jev, panel, third, spec):
    """Jev's figures once the tie-breaker has answered ``third`` (article -> row), by the
    functions the pass line uses. With a low count the issue figures are all there."""
    full = {i: {**panel[i], **({T: third[i]} if i in third else {})} for i in panel}
    allowed = {"about_city": LEVELS, "category": C.CUT_LABELS}
    ref = REF.reference(C.cut_panel(full), [A, B, T], list(allowed), allowed=allowed)
    return C._jev_scores(hits, jev, ref, spec["checks"])


def _issues_pass(scores, spec):
    line = spec["checks"]["category"]["min_kappa"]
    judged = {k: v for k, v in scores["category"]["by_category"].items() if k in C.ISSUES}
    return bool(judged) and all(
        v["kappa"] is not None and v["kappa"] >= line for v in judged.values()
    )


def _every_answer(hits, jev, panel, spec, field, choices):
    """Jev's figures for every answer the tie-breaker could give on the open articles of
    ``field`` (the other field gets no answer, which cannot matter to this one)."""
    ok = LEVELS if field == "about_city" else C.CUT_LABELS
    open_ = _open(panel, field, ok)
    for combo in itertools.product(choices, repeat=len(open_)):
        third = {i: {field: v} for i, v in zip(open_, combo, strict=True)}
        yield _scores(hits, jev, panel, third, spec)


# -- what stage 1 settles ---------------------------------------------------------------------
@pytest.mark.parametrize("third", [*CATS, "governance", None, "", "unclear", "made_up_label"])
def test_two_that_agree_are_the_reference_whatever_the_third_says(third):
    assert REF.majority(["safety", "safety", third], 2, C.CUT_LABELS) == "safety"
    # Where they differ the third can only side with one of them or leave it unclear.
    assert REF.majority(["safety", "housing", third], 2, C.CUT_LABELS) in {
        "safety",
        "housing",
        REF.UNCLEAR,
    }
    assert REF.majority(["safety", None, third], 2, C.CUT_LABELS) in {"safety", REF.UNCLEAR}
    assert REF.majority([None, "made_up_label", third], 2, C.CUT_LABELS) == REF.UNCLEAR


def test_settled_is_judged_field_by_field_and_after_the_cut():
    a = {"about_city": "mainly", "category": "culture", "tone": "negative"}
    b = {"about_city": "partly", "category": "technology", "tone": "neutral"}
    two = C.cut_panel({"i": {A: a, B: b}})["i"]
    # Two codebook labels that are cut to the same site label: the category is settled,
    # though the article goes to the tie-breaker for its labels as given and its tone.
    assert C._open_or_settled(two[A], two[B], "category", C.CUT_LABELS) == (
        "other_civic",
        ("other_civic",),
    )
    assert C._open_or_settled(two[A], two[B], "about_city", LEVELS) == (
        None,
        ("mainly", "partly"),
    )
    assert tiebreak.triggered({"i": a}, {"i": b}, ["about_city", "category", "tone"], P.CHOICES)
    # One usable answer, or none, leaves the field open with that much to choose from.
    assert C._open_or_settled(two[A], None, "category", C.CUT_LABELS) == (None, ("other_civic",))
    assert C._open_or_settled(None, {"category": "nonsense"}, "category", C.CUT_LABELS) == (
        None,
        (),
    )


def test_stage_one_waits_for_every_answer_of_the_first_stage():
    hits, jev, panel = _group(1)
    first = sorted(hits)[0]
    out = C.stage_one(hits=hits, jev={**jev, first: None}, panel=panel, spec=_spec(), group=G)
    assert not out["ready"] and out["jev_not_asked"] == 1 and "can_still_pass" not in out
    less = {**panel, first: {A: panel[first][A]}}
    out = C.stage_one(hits=hits, jev=jev, panel=less, spec=_spec(), group=G)
    assert not out["ready"] and out["panel_not_asked"] == 1
    # A model that was asked and gave nothing usable has been asked.
    none = {**panel, first: {A: panel[first][A], B: None}}
    assert C.stage_one(hits=hits, jev=jev, panel=none, spec=_spec(), group=G)["ready"]
    with pytest.raises(ValueError, match="no sample"):
        C.stage_one(hits={}, jev={}, panel={}, spec=_spec(), group=G)


def test_answers_of_the_tie_breaker_do_not_move_the_bound():
    hits, jev, panel = _group(3)
    spec = _spec()
    base = C.stage_one(hits=hits, jev=jev, panel=panel, spec=spec, group=G)
    read = {i: {**row, T: {"about_city": "not", "category": "health"}} for i, row in panel.items()}
    assert C.stage_one(hits=hits, jev=jev, panel=read, spec=spec, group=G) == base


def test_the_two_models_own_agreement_is_the_figure_the_pass_line_uses():
    hits, jev, panel = _group(7, n=30, differ=0.2)
    spec = _spec()
    ids = sorted(hits)
    tb = tiebreak.check_design(spec)
    trig = tiebreak.triggered(
        {i: panel[i].get(A) for i in ids},
        {i: panel[i].get(B) for i in ids},
        tb["trigger_fields"],
        P.CHOICES,
        items=ids,
    )
    design = tiebreak.audit({G: ids}, trig, rate=0.1, min_reads=4, seed=tb["audit"]["seed"])
    full = {i: {**panel[i], **({T: dict(panel[i][A])} if i in design["read"] else {})} for i in ids}
    whole = C.group_result(
        hits=hits,
        jev=jev,
        panel=full,
        read=design["read"],
        chance=design["chance"],
        spec=spec,
        group=G,
    )
    stage = C.stage_one(hits=hits, jev=jev, panel=panel, spec=spec, group=G)
    for field in ("about_city", "category"):
        pair = whole["panel_trust"][field]["pairs"][f"{A}|{B}"]
        mine = stage["panel_first_pair"][field]
        assert mine["kappa"] == pytest.approx(pair["kappa"]) and mine["items"] == pair["items"]
    assert stage["stage_two_reads"] == len(design["read"])


# -- the bound, against every answer the tie-breaker could give --------------------------------
@pytest.mark.parametrize("seed", range(40))
def test_no_answer_of_the_tie_breaker_beats_the_about_city_best_case(seed):
    hits, jev, panel = _group(seed, differ=0.3)
    spec = _spec()
    if len(_open(panel, "about_city", LEVELS)) > 6:
        pytest.skip("too many open articles to try every answer")
    best = C.stage_one(hits=hits, jev=jev, panel=panel, spec=spec, group=G)["best_case"]
    best = best["about_city"]
    reached = False
    for s in _every_answer(hits, jev, panel, spec, "about_city", [*LEVELS, None]):
        a = s["about_city"]
        for k in ("precision", "recall"):
            if a[k] is not None:
                assert best[k] is not None and a[k] <= best[k] + 1e-12
        reached = reached or (a["precision"], a["recall"]) == (best["precision"], best["recall"])
        if REF.about_city_passes(a, spec["checks"]["about_city"]):
            assert best["passes"]
    assert reached  # one set of answers gives both best figures together


@pytest.mark.parametrize("seed", range(40))
def test_no_answer_of_the_tie_breaker_beats_an_issue_s_best_case(seed):
    hits, jev, panel = _group(seed, differ=0.25)
    if len(_open(panel, "category", C.CUT_LABELS)) > 5:
        pytest.skip("too many open articles to try every answer")
    spec = _spec(min_items=1)  # every issue the reference holds is judged: all kappas show
    stage = C.stage_one(hits=hits, jev=jev, panel=panel, spec=spec, group=G)
    best = stage["best_case"]["issues"]
    top = {lab: None for lab in C.ISSUES}
    for s in _every_answer(hits, jev, panel, spec, "category", [*CATS, "governance", None]):
        for lab, v in s["category"]["by_category"].items():
            if lab not in C.ISSUES or v["kappa"] is None:
                continue
            top[lab] = v["kappa"] if top[lab] is None else max(top[lab], v["kappa"])
            if v["kappa"] > 0:
                # Above zero, nothing beats the best case. (At zero or below a kappa says
                # the labeler is no better than chance, and the best case may be "the issue
                # drops out of the reference", which has no kappa at all.)
                bk = best[lab]["best_kappa"]
                assert bk is not None and v["kappa"] <= bk + 1e-12
    for lab, k in top.items():
        bk = best[lab]["best_kappa"]
        if bk is not None and bk >= 0:
            assert k == pytest.approx(bk)  # and some answers reach it


@pytest.mark.parametrize("min_items", [2, 3])
@pytest.mark.parametrize("seed", range(60))
def test_a_group_called_lost_passes_under_no_answer_of_the_tie_breaker(seed, min_items):
    hits, jev, panel = _group(seed, differ=0.22, jev_right=0.75)
    if len(_open(panel, "category", C.CUT_LABELS)) > 5:
        pytest.skip("too many open articles to try every answer")
    if len(_open(panel, "about_city", LEVELS)) > 6:
        pytest.skip("too many open articles to try every answer")
    spec = _spec(min_items=min_items)
    stage = C.stage_one(hits=hits, jev=jev, panel=panel, spec=spec, group=G)
    about = any(
        REF.about_city_passes(s["about_city"], spec["checks"]["about_city"])
        for s in _every_answer(hits, jev, panel, spec, "about_city", [*LEVELS, None])
    )
    issues = any(
        _issues_pass(s, spec)
        for s in _every_answer(hits, jev, panel, spec, "category", [*CATS, "governance", None])
    )
    lost_on_jev = [w for w in stage["why_not"] if not w.startswith("panel:")]
    if about and issues:
        assert not lost_on_jev  # it could still pass: the bound must not call it lost
    if "about_city" in lost_on_jev:
        assert not about
    if any(w.startswith("issue:") or w.startswith("no_issue") for w in lost_on_jev):
        assert not issues


def test_the_seeds_above_hold_both_kinds_of_group():
    """The test above would prove nothing if every group were lost, or none."""
    lost = can = 0
    for seed in range(60):
        hits, jev, panel = _group(seed, differ=0.22, jev_right=0.75)
        stage = C.stage_one(hits=hits, jev=jev, panel=panel, spec=_spec(), group=G)
        jev_reasons = [w for w in stage["why_not"] if not w.startswith("panel:")]
        lost += bool(jev_reasons)
        can += not jev_reasons
    assert lost >= 10 and can >= 5


def _nine_and_one():
    """Safety has 9 settled reference articles and Jev is poor on them. Three more articles
    are open: Jev and the first model say safety, the second says housing."""
    hits, jev, panel = {}, {}, {}

    def add(i, a_cat, b_cat, jev_cat, about="mainly"):
        hits[i] = 1
        panel[i] = {
            A: {"about_city": about, "category": a_cat, "tone": "neutral"},
            B: {"about_city": about, "category": b_cat, "tone": "neutral"},
        }
        jev[i] = {"category": jev_cat, "about_city": "yes" if about == "mainly" else "no"}

    for k in range(9):  # settled safety: Jev finds 2 of the 9
        add(f"s{k}", "safety", "safety", "safety" if k < 2 else "housing")
    for k in range(40):  # settled housing and economy: Jev right on all
        add(f"h{k}", "housing", "housing", "housing")
        add(f"e{k}", "economy", "economy", "economy", about="mainly" if k < 25 else "not")
    for k in range(3):
        add(f"o{k}", "safety", "housing", "safety")
    return hits, jev, panel


def test_matching_on_every_open_article_is_not_the_best_case_for_a_group():
    """The reading the rule was first given. With every open article counted as a match,
    safety reaches 12 reference articles, is judged, and fails on its settled ones. If the
    tie-breaker sides with the second model instead, safety stays at 9 and is not judged, and
    the group passes. A bound built on "Jev matches everywhere" would have stopped it."""
    hits, jev, panel = _nine_and_one()
    spec = config.load("news_spec")  # the real counts: 10 reference articles to be judged
    line = spec["checks"]["category"]["min_kappa"]
    matched = _scores(hits, jev, panel, {f"o{k}": {"category": "safety"} for k in range(3)}, spec)
    safety = matched["category"]["by_category"]["safety"]
    assert safety["reference_items"] == 12 and safety["kappa"] < line
    assert not _issues_pass(matched, spec)
    other = _scores(hits, jev, panel, {f"o{k}": {"category": "housing"} for k in range(3)}, spec)
    assert "safety" not in other["category"]["by_category"] and _issues_pass(other, spec)

    stage = C.stage_one(hits=hits, jev=jev, panel=panel, spec=spec, group=G)
    safe = stage["best_case"]["issues"]["safety"]
    assert safe["settled_reference_items"] == 9 and safe["most_reference_items"] == 12
    assert not safe["judged_for_certain"] and not safe["out_of_reach"]
    assert safe["best_kappa"] < line  # it cannot pass if judged, but it need not be judged
    assert stage["can_still_pass"] and stage["why_not"] == []
    assert stage["open_articles"] == {"about_city": 0, "category": 3}

    # One more settled safety article that Jev misses: judged for certain, and out of reach.
    hits["s9"] = 1
    panel["s9"] = {A: dict(panel["s8"][A]), B: dict(panel["s8"][B])}
    jev["s9"] = {"category": "housing", "about_city": "yes"}
    stage = C.stage_one(hits=hits, jev=jev, panel=panel, spec=spec, group=G)
    assert stage["best_case"]["issues"]["safety"]["out_of_reach"]
    assert not stage["can_still_pass"] and stage["why_not"] == ["issue:safety"]


def test_a_label_neither_model_gave_cannot_become_the_reference():
    """Jev says health where the two say safety and housing. No answer of the tie-breaker
    makes the reference health, so the best that can happen is that the article drops out."""
    hits, jev, panel = _nine_and_one()
    for k in range(3):
        jev[f"o{k}"]["category"] = "health"
    spec = _spec(min_items=1)
    stage = C.stage_one(hits=hits, jev=jev, panel=panel, spec=spec, group=G)
    health = stage["best_case"]["issues"]["health"]
    assert health["most_reference_items"] == 0 and not health["can_be_judged_and_pass"]
    for combo in itertools.product([*CATS, "health", None], repeat=3):
        third = {f"o{k}": {"category": v} for k, v in enumerate(combo)}
        got = _scores(hits, jev, panel, third, spec)["category"]["by_category"]
        assert "health" not in got  # never a reference article of it


def test_about_city_out_of_reach_says_so():
    hits, jev, panel = _nine_and_one()
    for k in range(30):  # Jev keeps 30 settled articles the two call "partly about the city"
        panel[f"h{k}"][A]["about_city"] = panel[f"h{k}"][B]["about_city"] = "partly"
    stage = C.stage_one(hits=hits, jev=jev, panel=panel, spec=config.load("news_spec"), group=G)
    assert stage["best_case"]["about_city"]["precision"] < 0.85
    assert not stage["can_still_pass"] and "about_city" in stage["why_not"]


def test_two_models_that_do_not_agree_enough_is_a_reason_about_the_panel_not_about_jev():
    hits, jev, panel = _nine_and_one()
    rng = random.Random(4)
    for i in panel:  # the second model's category is as good as random
        panel[i][B]["category"] = rng.choice(CATS)
    stage = C.stage_one(hits=hits, jev=jev, panel=panel, spec=config.load("news_spec"), group=G)
    assert not stage["panel_first_pair"]["category"]["trusted"]
    assert "panel:category" in stage["why_not"] and not stage["can_still_pass"]


def test_the_settled_figures_are_the_easier_articles_and_pass_nothing():
    """Jev is right wherever the two agree and wrong wherever they differ. On the settled
    articles it looks perfect; the group is still not finished and nothing passes on that."""
    hits, jev, panel = _nine_and_one()
    for k in range(9):
        jev[f"s{k}"]["category"] = "safety"
    for k in range(3):
        jev[f"o{k}"]["category"] = "economy"
    stage = C.stage_one(hits=hits, jev=jev, panel=panel, spec=config.load("news_spec"), group=G)
    easy = stage["on_settled_articles"]
    assert easy["category_items"] == len(hits) - 3
    assert all(v["kappa"] == pytest.approx(1.0) for v in easy["issues"].values())
    assert "passes" not in easy and "passes" not in stage
    s2 = _spec(min_pair=50, draws=8)
    s2["checks"]["category"]["min_reference_items"] = 10
    whole = C.group_result(hits=hits, jev=jev, panel=panel, read=[], chance={}, spec=s2, group=G)
    assert not whole["finished"] and not whole["passes"] and whole["tie_breaker_not_asked"] >= 3


# -- end to end: no finished run passes a group the first stage called lost --------------------
@pytest.mark.parametrize("seed", [0, 1, 13, 40, 41, 57, 58, 2, 18, 27, 28, 30, 31, 50])
def test_a_finished_group_never_passes_after_stage_one_called_it_lost(seed):
    """Stage 2 is played out in full, through ``group_result`` itself: every answer the
    tie-breaker could give on the articles the two differ on (it reads the rest as the audit
    and sides with the first model there, which keeps the panel trusted)."""
    hits, jev, panel = _group(seed, n=12, differ=0.12, jev_right=0.85)
    spec = _spec(min_items=2, min_pair=4, draws=6, reads=12)
    ids = sorted(hits)
    tb = tiebreak.check_design(spec)
    trig = tiebreak.triggered(
        {i: panel[i].get(A) for i in ids},
        {i: panel[i].get(B) for i in ids},
        tb["trigger_fields"],
        P.CHOICES,
        items=ids,
    )
    assert len(trig) <= 2  # 13 answers an article: every combination is tried
    design = tiebreak.audit(
        {G: ids},
        trig,
        rate=tb["audit"]["rate"],
        min_reads=tb["audit"]["min_reads_per_group"],
        seed=tb["audit"]["seed"],
    )
    assert design["read"] == set(ids)
    stage = C.stage_one(hits=hits, jev=jev, panel=panel, spec=spec, group=G)
    hard = sorted(trig)
    passed = 0
    choices = [
        {"about_city": a, "category": c, "tone": "neutral"} for a in LEVELS for c in CATS
    ] + [None]
    for combo in itertools.product(choices, repeat=len(hard)):
        full = {i: {**panel[i], T: dict(panel[i][A])} for i in ids}
        for i, row in zip(hard, combo, strict=True):
            full[i][T] = row
        whole = C.group_result(
            hits=hits,
            jev=jev,
            panel=full,
            read=design["read"],
            chance=design["chance"],
            spec=spec,
            group=G,
        )
        assert whole["finished"]
        if whole["passes"]:
            passed += 1
            assert stage["can_still_pass"], stage["why_not"]
    if not stage["can_still_pass"]:
        assert passed == 0
    _PLAYED[seed] = passed


_PLAYED: dict = {}


def test_some_of_the_groups_played_out_above_do_pass():
    """Otherwise the test above could not catch a bound that calls too much lost."""
    if len(_PLAYED) < 14:
        pytest.skip("runs after the groups above")
    assert sum(1 for n in _PLAYED.values() if n) >= 3


# -- the stop rule ----------------------------------------------------------------------------
def _stage(group, can=True, why=()):
    return {"group": group, "ready": True, "can_still_pass": can, "why_not": list(why)}


def _ten():
    """Ten cities; c8 is decided by two language groups."""
    return {f"c{k}": [f"c{k}|x"] for k in range(10)} | {"c8": ["c8|x", "c8|y"]}


def test_the_check_stops_only_when_fewer_than_eight_cities_can_still_pass():
    deciding = _ten()
    stage = {g: _stage(g) for groups in deciding.values() for g in groups}
    out = C.stop_decision(stage, 8, deciding)
    assert not out["stop"] and out["verdict"] is None and len(out["can_still_pass"]) == 10
    stage["c0|x"] = _stage("c0|x", False, ["issue:economy"])
    stage["c8|y"] = _stage("c8|y", False, ["about_city"])  # one of c8's two groups is enough
    out = C.stop_decision(stage, 8, deciding)
    assert not out["stop"] and len(out["can_still_pass"]) == 8
    assert out["cannot_pass"] == {"c0": {"c0|x": ["issue:economy"]}, "c8": {"c8|y": ["about_city"]}}
    stage["c1|x"] = _stage("c1|x", False, ["panel:category"])
    out = C.stop_decision(stage, 8, deciding)
    assert out["stop"] and out["verdict"] is False and len(out["can_still_pass"]) == 7


def test_the_stop_rule_is_not_applied_to_part_of_a_run():
    deciding = _ten()
    stage = {g: _stage(g, False, ["about_city"]) for groups in deciding.values() for g in groups}
    del stage["c3|x"]  # nine cities already lost, but one group has no stage 1 yet
    with pytest.raises(ValueError, match="not complete for c3"):
        C.stop_decision(stage, 8, deciding)
    stage["c3|x"] = {"group": "c3|x", "ready": False, "jev_not_asked": 2}
    with pytest.raises(ValueError, match="not complete for c3"):
        C.stop_decision(stage, 8, deciding)
    stage["c3|x"] = _stage("c3|x")
    stage["zz|x"] = _stage("zz|x")
    with pytest.raises(ValueError, match="not a sampled deciding group"):
        C.stop_decision(stage, 8, deciding)


def test_a_city_with_a_group_set_aside_cannot_pass_and_is_never_unfinished():
    deciding = _ten()
    stage = {g: _stage(g) for groups in deciding.values() for g in groups if g != "c8|y"}
    out = C.stop_decision(stage, 8, deciding, set_aside=["c8|y"])
    assert out["not_sampled"] == ["c8"] and "c8" not in out["can_still_pass"]
    assert not out["stop"] and len(out["can_still_pass"]) == 9
    stage["c0|x"] = _stage("c0|x", False, ["issue:housing"])
    stage["c1|x"] = _stage("c1|x", False, ["issue:housing"])
    assert C.stop_decision(stage, 8, deciding, set_aside=["c8|y"])["stop"]
    with pytest.raises(ValueError, match="not a sampled deciding group"):
        C.stop_decision({**stage, "c8|y": _stage("c8|y")}, 8, deciding, set_aside=["c8|y"])
    with pytest.raises(ValueError, match="not a deciding group"):
        C.stop_decision(stage, 8, deciding, set_aside=["nowhere|x"])

    def good(group):
        return {"group": group, "passes": True, "finished": True, "panel_trusted": True}

    by_city = {c: [good(g) for g in groups if g != "c8|y"] for c, groups in deciding.items()}
    out = C.check_passes(by_city, 8, deciding, set_aside=["c8|y"])
    assert out["not_sampled"] == ["c8"] and "c8" not in out["passing"]
    assert out["verdict"] is True and len(out["passing"]) == 9 and out["unfinished"] == []
    # With nothing in yet the set-aside city is still not "unfinished": it cannot pass.
    empty = C.check_passes({}, 8, deciding, set_aside=["c8|y"])
    assert "c8" not in empty["unfinished"] and empty["verdict"] is None
    # Two more cities fail: 7 can pass at most, so the verdict is a fail, not open.
    by_city["c0"] = [{**good("c0|x"), "passes": False}]
    by_city["c1"] = [{**good("c1|x"), "passes": False}]
    assert C.check_passes(by_city, 8, deciding, set_aside=["c8|y"])["verdict"] is False
    with pytest.raises(ValueError, match="sampled deciding groups"):
        C.check_passes({"c8": [good("c8|x"), good("c8|y")]}, 8, deciding, set_aside=["c8|y"])
    # Without a set-aside list nothing changes for the callers there were.
    assert C.check_passes({}, 8, deciding)["not_sampled"] == []


def test_the_spec_switches_the_stop_rule_on_and_gives_it_no_number():
    spec = config.load("news_spec")
    assert spec["jev_check"]["stages"] == {"stop_when_it_cannot_pass": True}
