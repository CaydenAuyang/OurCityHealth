"""The Jev tuning (DECISIONS.md, "Jev tuning (2026-12-14)")."""

import pytest

from och_pipeline import config
from och_pipeline.news import jev
from och_pipeline.news import jev_tune as T


def _item(i, a, b, c, **kw):
    return {
        "item_id": f"i{i}",
        "city": "lviv",
        "lang_group": "ukr",
        "coder_a_category": a,
        "coder_b_category": b,
        "coder_c_category": c,
        **kw,
    }


def test_cut_folds_the_dropped_labels_and_refuses_unknown_ones():
    assert T.cut("culture") == T.cut("community") == "other_civic"
    assert T.cut("economy") == "economy"
    assert T.cut(None) is None
    with pytest.raises(ValueError, match="unknown category"):
        T.cut("sport")


def test_the_reference_is_cut_before_the_majority():
    assert T.reference(_item(1, "culture", "community", "not_civic")) == "other_civic"
    assert T.reference(_item(2, "culture", "technology", "economy")) == "other_civic"
    assert T.reference(_item(3, "safety", "economy", "not_civic")) is None


def test_rows_skip_unanswered_items_and_count_no_majority():
    items = [
        _item(1, "economy", "economy", "x" if False else "not_civic"),
        _item(2, "a" and "safety", "economy", "housing"),
        _item(3, "health", "health", "health"),
    ]
    answers = {
        "i1": {"category": "governance", "category_confidence": 0.9},
        "i2": {"category": "safety", "category_confidence": 0.5},
    }
    rs, no_ref = T.rows(items, answers)
    assert [r["item_id"] for r in rs] == ["i1"] and no_ref == 1
    assert rs[0]["ref"] == "economy" and rs[0]["jev"] == "governance"


def test_confidence_split_and_confusion():
    rs = [
        {"ref": "economy", "jev": "economy", "confidence": 0.9, "lang_group": "eng"},
        {"ref": "economy", "jev": "not_civic", "confidence": 0.6, "lang_group": "eng"},
        {"ref": "not_civic", "jev": "governance", "confidence": 0.85, "lang_group": "fra"},
        {"ref": "not_civic", "jev": "not_civic", "confidence": None, "lang_group": "fra"},
    ]
    c = T.confidence_split(rs)
    assert c["items"] == 3 and c["no_probability"] == 1
    assert c["agreement_at_or_above"] == 0.5 and c["agreement_below"] == 0.0
    m = T.confusion(rs)
    assert m["all"]["disagreements"] == 2
    assert m["by_language_group"]["fra"]["top_pairs"][0] == {
        "coders": "not_civic",
        "jev": "governance",
        "items": 1,
        "share_of_disagreements": 1.0,
    }


def test_the_reading_draw_is_seeded_and_does_not_depend_on_row_order():
    rs = [
        {"item_id": f"i{k:03d}", "ref": "economy" if k % 2 else "safety", "jev": "not_civic"}
        for k in range(120)
    ]
    a = T.draw_disagreements(rs, seed=7)
    b = T.draw_disagreements(list(reversed(rs)), seed=7)
    assert [r["item_id"] for r in a] == [r["item_id"] for r in b]
    assert sum(r["part"] == "focus" for r in a) == 40 and sum(r["part"] == "rest" for r in a) == 10
    assert all(r["ref"] == "economy" for r in a if r["part"] == "focus")


def test_reading_summary_refuses_an_unknown_verdict():
    with pytest.raises(ValueError, match="verdicts must be"):
        T.reading_summary([{"verdict": "jev wins", "coders": "a", "jev": "b"}])


def test_first_words_counts_two_cjk_characters_as_one_word():
    assert T.first_words("one two three four", 2) == "one two"
    assert T.first_words("一二三四五六", 2) == "一二三四"
    assert T.first_words("", 5) == "" and T.first_words("a b", 0) == ""


def test_the_tuned_set_keeps_the_pilot_tone_and_about_city_questions_word_for_word():
    t = config.load("news")["jev_tuning"]
    j = config.load("news")["jev_pilot"]
    book = {k: {"covers": "c", "not_for": ""} for k in jev.LABELS}
    pilot = jev.questions("Lviv", j["options"], j["tones"], book)
    q = T.tuned_questions(pilot, t["options"], t["rules"], jev.DATA_RULE)
    assert q["tone"] == pilot["tone"] and q["about_city"] == pilot["about_city"]
    assert len(q["category"]["criteria"]) == 11
    assert q["category"]["instructions"]["rules"][-1] == jev.DATA_RULE
    names = T.check_tuned_options(t["options"])
    # answers come back to the cut labels
    ans = {
        "category": {
            "type": "choice",
            "choice": names["other_civic"],
            "confidence": 0.7,
            "probabilities": {names["other_civic"]: 0.7, names["not_civic"]: 0.3},
        },
        "tone": {"type": "choice", "choice": j["tones"]["neutral"]},
        "about_city": {"type": "choice", "choice": "unclear"},
    }
    got = jev.parse(ans, "Lviv", names, j["tones"])
    assert got["category"] == "other_civic"


def test_the_tuned_set_is_checked():
    t = config.load("news")["jev_tuning"]
    bad = {k: dict(v) for k, v in t["options"].items()}
    bad["economy"]["name"] = bad["housing"]["name"]
    with pytest.raises(ValueError, match="share a name"):
        T.check_tuned_options(bad)
    missing = {k: v for k, v in t["options"].items() if k != "other_civic"}
    with pytest.raises(ValueError, match="must name exactly"):
        T.check_tuned_options(missing)
    empty = {k: dict(v) for k, v in t["options"].items()}
    empty["health"]["not_for"] = " "
    with pytest.raises(ValueError, match="non-empty"):
        T.check_tuned_options(empty)


def test_the_random_quote_is_rebuilt_from_the_trial_costs():
    p = config.load("news")["jev_tuning"]["price"]
    total = 14 * T.group_cost_usd(150, 0.25, p)["usd"]
    assert total == pytest.approx(136, abs=1)


def test_active_size_is_the_random_size_when_jev_is_equally_unsure_everywhere():
    rs = [
        {"ref": "economy" if k % 3 else "safety", "B": "economy", "B_p": 0.6 + (k % 4) * 0.1}
        | {f"coder_{c}_category": "economy" for c in "abc"}
        for k in range(60)
    ]
    a = T.active_size(rs, "B", [0.2] * 5, [1.0] * 60, random_n=150)
    assert a["active_n"] == 150


def test_active_size_shrinks_when_disagreements_sit_where_jev_is_unsure():
    rs = []
    for k in range(200):
        sure = k < 140
        rs.append(
            {
                "ref": "economy" if (sure or k % 2) else "safety",
                "B": "economy",
                "B_p": 0.95 if sure else 0.4,
                "coder_a_category": "economy",
                "coder_b_category": "economy",
                "coder_c_category": "economy" if sure else "safety",
            }
        )
    rates = T.band_error_rates(rs, "B")
    a = T.active_size(rs, "B", rates, [1.0] * 200, random_n=150)
    assert a["active_n"] < 150
    assert a["coders_split_ratio_active"] > 1


def test_band_edges():
    assert [T.band(x) for x in (None, 0.1, 0.5, 0.75, 0.8, 0.95, 1.0)] == [0, 0, 1, 2, 3, 4, 4]
