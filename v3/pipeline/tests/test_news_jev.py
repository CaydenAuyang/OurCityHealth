"""The Jev pilot (DECISIONS.md, News, 2026-12-12): typed questions, the decision-model client,
selection with the location rule, the cost estimate, and the report's pass lines. Made-up
inputs, no network, no model."""

from __future__ import annotations

import json
import types
from collections import Counter

import pytest

from och_pipeline import config
from och_pipeline.news import coding, jev, run_jev
from och_pipeline.news import fetch as F
from och_pipeline.news import run as R
from och_pipeline.news.models import Client, ModelError, OutOfCredit, role

J = config.load("news")["jev_pilot"]
BOOK = jev.codebook((R.PIPELINE / config.load("news")["validation"]["prompt"]).read_text("utf-8"))


# -- questions ------------------------------------------------------------------------------
def test_codebook_has_every_label_from_the_coders_prompt():
    assert set(BOOK) == set(coding.LABELS)
    assert "Crime and personal safety" in BOOK["safety"]["covers"]
    assert "road crashes" in BOOK["safety"]["not_for"]


def test_questions_use_descriptive_option_names_for_every_label():
    q = jev.questions("Lviv", J["options"], J["tones"], BOOK)
    assert set(q) == {"category", "tone", "about_city"}
    assert set(q["category"]["criteria"]) == set(J["options"].values())
    assert len(q["category"]["criteria"]) == len(coding.LABELS)
    assert all(len(k.split()) >= 2 for k in q["category"]["criteria"])  # not bare codes
    assert "mainly about Lviv" in q["about_city"]["criteria"]
    assert len(q["tone"]["criteria"]) == 3
    json.dumps(q)  # sendable as JSON


def test_options_must_cover_every_label_with_distinct_names():
    bad = dict(J["options"])
    bad.pop("community")
    with pytest.raises(ValueError, match="every label"):
        jev.check_options(bad, J["tones"])
    dup = {**J["options"], "community": J["options"]["safety"]}
    with pytest.raises(ValueError, match="share"):
        jev.check_options(dup, J["tones"])


def _answers(city, label="housing", tone="negative", about="yes", conf=0.9):
    about_key = {
        "yes": f"mainly about {city}",
        "no": "mainly about somewhere else",
        "unclear": "unclear",
    }[about]
    return {
        "category": {
            "type": "choice",
            "choice": J["options"][label],
            "confidence": conf,
            "probabilities": {J["options"][label]: conf},
        },
        "tone": {"type": "choice", "choice": J["tones"][tone], "confidence": 1.0},
        "about_city": {
            "type": "choice",
            "choice": about_key,
            "confidence": 0.8,
            "probabilities": {about_key: 0.8},
        },
    }


def test_parse_maps_answers_back_to_codebook_labels():
    got = jev.parse(_answers("Tunis", "cost_of_living", "positive", "no"), "Tunis", **_ot())
    assert got["category"] == "cost_of_living"
    assert got["tone"] == "positive"
    assert got["about_city"] == "no"
    assert got["category_probs"] == {"cost_of_living": 0.9}


def test_parse_refuses_an_option_it_did_not_offer():
    a = _answers("Tunis")
    a["category"]["choice"] = "sports"
    with pytest.raises(ValueError, match="unexpected"):
        jev.parse(a, "Tunis", **_ot())


def _ot():
    return {"options": J["options"], "tones": J["tones"]}


# -- client ---------------------------------------------------------------------------------
def _client(reply_status=200, payload=None):
    seen = []

    def transport(url, headers, body, timeout):
        seen.append((url, headers, body))
        return reply_status, payload, {}

    cfg = role("jev")
    return Client(cfg, transport=transport, key="k", sleep=lambda s: None), seen


def test_decide_sends_state_and_questions_with_a_bearer_key():
    q = jev.questions("Lviv", J["options"], J["tones"], BOOK)
    payload = {
        "model": "jev-1.14.0",
        "answers": _answers("Lviv"),
        "usage": {"input_tokens": 1200, "output_tokens": 70},
    }
    cl, seen = _client(payload=payload)
    d = cl.decide({"text": "x"}, q)
    url, headers, body = seen[0]
    assert url == role("jev")["endpoint"]
    assert headers["authorization"] == "Bearer k"
    assert body == {"model": role("jev")["model"], "state": {"text": "x"}, "questions": q}
    assert d.model_version == "jev-1.14.0"
    assert cl.usage == {"requests": 1, "input_tokens": 1200, "output_tokens": 70}
    assert cl.cost_usd() == round(1200 / 1e6 * 0.042, 4)


def test_decide_refuses_a_reply_missing_a_question():
    q = jev.questions("Lviv", J["options"], J["tones"], BOOK)
    a = _answers("Lviv")
    a.pop("tone")
    cl, _ = _client(payload={"model": "m", "answers": a, "usage": {}})
    with pytest.raises(ModelError, match="cannot be read"):
        cl.decide({"text": "x"}, q)


def test_decide_stops_on_an_empty_balance():
    q = jev.questions("Lviv", J["options"], J["tones"], BOOK)
    cl, _ = _client(402, {"error": "payment required"})
    with pytest.raises(OutOfCredit):
        cl.decide({"text": "x"}, q)


def test_a_decision_model_cannot_be_asked_for_text():
    cl, _ = _client(payload={})
    with pytest.raises(ModelError, match="decide"):
        cl.complete("s", "u")


# -- full text ------------------------------------------------------------------------------
def test_fetch_keeps_the_longer_text_only_when_asked():
    paras = "".join(f"<p>{' '.join(['word'] * 50)} {i}</p>" for i in range(10))
    html = f"<html><head><title>A long enough title</title></head><body>{paras}</body></html>"
    short = F.extract(html)
    full = F.extract(html, 400)
    assert F.units(short["opening"]) <= 90
    assert 350 < F.units(full["opening"]) <= 400


# -- selection ------------------------------------------------------------------------------
def _val(city, n):
    return [{"city": city, "item_id": f"{city}-v{i}"} for i in range(n)]


def _lab(city, n):
    return [{"city": city, "item_id": f"{city}-l{i}", "category": "housing"} for i in range(n)]


def test_select_applies_the_location_rule_first_and_keeps_arms_apart():
    val = _val("lviv", 10) + _val("tunis", 4)
    lab = _lab("lviv", 50) + _lab("tunis", 50) + val  # validation items are also labeled
    keep = {x["item_id"] for x in val[:8] + lab[:30] + lab[50:60]} | {"tunis-v0"}
    arms = jev.select(
        cities=["lviv", "tunis"],
        validation_rows=val,
        labeled=lab,
        d1_keep=keep,
        fresh_per_city=20,
        seed=1,
    )
    assert [x["item_id"] for x in arms["A"]] == [f"lviv-v{i}" for i in range(8)] + ["tunis-v0"]
    assert arms["B"] == arms["A"] and arms["B"] is not arms["A"]
    c_ids = [x["item_id"] for x in arms["C"]]
    assert all(i in keep for i in c_ids)
    assert not set(c_ids) & {x["item_id"] for x in val}
    assert Counter(x["city"] for x in arms["C"]) == {"lviv": 20, "tunis": 10}
    again = jev.select(
        cities=["lviv", "tunis"],
        validation_rows=val,
        labeled=list(reversed(lab)),
        d1_keep=keep,
        fresh_per_city=20,
        seed=1,
    )
    assert [x["item_id"] for x in again["C"]] == c_ids  # same draw whatever the input order


# -- money ----------------------------------------------------------------------------------
def test_estimate_prices_full_text_arms_at_the_cap():
    arms = {
        "A": [{"page_title": "t" * 40, "summary": "", "opening": "o" * 600}],
        "B": [{"page_title": "t" * 40, "summary": "", "opening": "o" * 600}],
        "C": [],
    }
    est = jev.estimate(
        arms,
        price_in=0.042,
        price_out=0.0,
        chars_per_token=4,
        question_tokens=1000,
        full_text_chars=6000,
    )
    assert est["A"]["input_tokens"] == int(700 / 4) + 1000
    assert est["B"]["input_tokens"] == int(6100 / 4) + 1000
    assert est["C"] == {"items": 0, "input_tokens": 0, "usd": 0.0}
    assert est["total_usd"] == round(est["A"]["usd"] + est["B"]["usd"], 4)


def test_label_step_sends_nothing_without_an_approved_amount(monkeypatch, tmp_path):
    monkeypatch.setattr(run_jev, "JEV_DIR", tmp_path)
    with pytest.raises(SystemExit, match="approved-usd"):
        run_jev.step_jev_label(types.SimpleNamespace(approved_usd=None, cities=None))


def test_label_step_refuses_when_the_estimate_passes_the_approval(monkeypatch, tmp_path):
    monkeypatch.setattr(run_jev, "JEV_DIR", tmp_path)
    item = {"page_title": "t", "summary": "", "opening": "o" * 500, "city": "lviv"}
    (tmp_path / "items_A.jsonl").write_text(json.dumps(item) + "\n", encoding="utf-8")
    (tmp_path / "items_B.jsonl").write_text((json.dumps(item) + "\n") * 5000, encoding="utf-8")
    (tmp_path / "items_C.jsonl").write_text("", encoding="utf-8")
    monkeypatch.setenv("TYPESAFE_API_KEY", "k")
    with pytest.raises(SystemExit, match="nothing sent"):
        run_jev.step_jev_label(types.SimpleNamespace(approved_usd=0.01, cities=None))


def test_the_pilot_cap_bounds_any_approval():
    assert J["cap_usd"] <= 10


# -- report ---------------------------------------------------------------------------------
def _coded(n, label="housing", about="yes"):
    rows = []
    for i in range(n):
        lab = label if i % 2 else "transport"
        rows.append(
            {
                "item_id": f"i{i}",
                "outlet": "o1",
                "category": lab,
                **{f"{c}_category": lab for c in ("coder_a", "coder_b", "coder_c")},
                **{f"{c}_about_city": about for c in ("coder_a", "coder_b", "coder_c")},
            }
        )
    return rows


def _run_group(rows, answers):
    return jev.report_group(
        val_rows=rows,
        answers=answers,
        pool_category_counts=Counter(r["category"] for r in rows),
        pool_outlet_counts=Counter({"o1": len(rows)}),
        min_kappa=0.61,
        coders=("coder_a", "coder_b", "coder_c"),
        seed=0,
    )


def test_a_model_that_agrees_with_the_coders_passes():
    rows = _coded(60)
    ans = {
        r["item_id"]: {"category": r["category"], "about_city": "yes", "category_confidence": 0.9}
        for r in rows
    }
    g = _run_group(rows, {"A": ans, "B": ans})
    assert g["B"]["overall_kappa"] == 1.0
    assert g["B"]["about_city_agreement_with_coders"] == 1.0
    assert g["B"]["about_city_agreement_coders_pairwise"] == 1.0
    g["decides"] = True
    assert jev.group_passes(g)
    assert jev.passes({"uk": g})


def test_a_model_that_disagrees_on_a_large_category_fails():
    rows = _coded(60)
    ans = {
        r["item_id"]: {
            "category": "housing",  # calls every transport item housing
            "about_city": "yes",
            "category_confidence": 0.9,
        }
        for r in rows
    }
    g = _run_group(rows, {"B": ans})
    g["decides"] = True
    assert not jev.group_passes(g)
    assert not jev.passes({"uk": g})


def test_a_city_with_no_deciding_language_does_not_pass():
    assert not jev.passes({"other": {"decides": False, "B": {}}})


def test_about_city_must_match_the_coders_as_well_as_they_match_each_other():
    rows = _coded(60)
    ans = {
        r["item_id"]: {
            "category": r["category"],
            "about_city": "no" if i < 10 else "yes",
            "category_confidence": 0.9,
        }
        for i, r in enumerate(rows)
    }
    g = _run_group(rows, {"B": ans})
    g["decides"] = True
    assert g["B"]["about_city_agreement_with_coders"] < 1.0
    assert not jev.group_passes(g)


def test_fresh_draw_reports_topic_mix_against_todays_labels():
    fresh = [{"item_id": f"f{i}", "category": "housing", "text": "x"} for i in range(10)]
    got = {
        f"f{i}": {"category": "housing" if i < 8 else "transport", "about_city": "yes"}
        for i in range(10)
    }
    r = jev.report_fresh(fresh, got)
    assert r["items"] == 10
    assert r["topic_mix_distance_vs_labeler"] == 0.2
    assert r["largest_shift"]["label"] in ("housing", "transport")
    assert abs(r["largest_shift"]["points"]) == 0.2


def test_calibration_reports_brier_and_bins():
    c = jev.calibration([0.9, 0.9, 0.1, 0.5], [True, False, False, True])
    assert c["n"] == 4
    assert c["brier"] == round(((0.1) ** 2 + 0.9**2 + 0.1**2 + 0.5**2) / 4, 6)
    assert sum(b["n"] for b in c["bins"]) == 4


def test_jev_steps_are_on_the_command_line():
    assert {"jev-select", "jev-fetch", "jev-estimate", "jev-label", "jev-report"} <= set(
        R.STEP_NAMES
    )
    assert set(run_jev.STEPS) <= set(R.STEP_NAMES)
