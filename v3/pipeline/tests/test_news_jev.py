"""The Jev pilot (DECISIONS.md, News, 2026-12-12): typed questions, the decision-model client,
selection with the location rule, the cost estimate, and the report's pass lines. Made-up
inputs, no network, no model."""

from __future__ import annotations

import csv
import fcntl
import gzip
import http.server
import json
import threading
import types
from collections import Counter

import pytest

from och_pipeline import agreement, config
from och_pipeline.news import coding, jev, models, robots, run_jev
from och_pipeline.news import fetch as F
from och_pipeline.news import run as R
from och_pipeline.news.models import Client, ModelError, OutOfCredit, role
from och_pipeline.news.textprep import item_id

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


def test_select_marks_the_location_rule_and_keeps_arms_apart():
    # D1 is a comparison, not a filter (DECISIONS.md, News, 2026-12-13): every coded item is in
    # arms A and B with its mark; arm C draws from what D1 keeps, arm D from what it drops.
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
        dropped_per_city=15,
    )
    assert [x["item_id"] for x in arms["A"]] == [x["item_id"] for x in val]
    assert [x["d1_kept"] for x in arms["A"]] == [x["item_id"] in keep for x in val]
    assert arms["B"] == arms["A"] and arms["B"] is not arms["A"]
    c_ids = [x["item_id"] for x in arms["C"]]
    assert all(i in keep for i in c_ids)
    assert not set(c_ids) & {x["item_id"] for x in val}
    assert Counter(x["city"] for x in arms["C"]) == {"lviv": 20, "tunis": 10}
    d_ids = [x["item_id"] for x in arms["D"]]
    assert not set(d_ids) & keep and not set(d_ids) & {x["item_id"] for x in val}
    assert Counter(x["city"] for x in arms["D"]) == {"lviv": 15, "tunis": 15}
    assert not any(x["d1_kept"] for x in arms["D"])
    again = jev.select(
        cities=["lviv", "tunis"],
        validation_rows=val,
        labeled=list(reversed(lab)),
        d1_keep=keep,
        fresh_per_city=20,
        seed=1,
        dropped_per_city=15,
    )
    assert [x["item_id"] for x in again["C"]] == c_ids  # same draw whatever the input order
    assert [x["item_id"] for x in again["D"]] == d_ids
    none = jev.select(
        cities=["lviv"], validation_rows=val, labeled=lab, d1_keep=keep, fresh_per_city=5, seed=1
    )
    assert none["D"] == []  # no arm D unless asked for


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
    # What is left to send is what the approval is checked against: items the model can be
    # asked about (arm A needs no fetched page), each with the id its answer is stored under.
    item = {
        "page_title": "t",
        "summary": "",
        "opening": "o" * 500,
        "city": "lviv",
        "city_name": "Lviv",
    }
    rows = [json.dumps({**item, "item_id": f"a{i:04d}"}) for i in range(5000)]
    (tmp_path / "items_A.jsonl").write_text("\n".join(rows) + "\n", encoding="utf-8")
    (tmp_path / "items_B.jsonl").write_text("", encoding="utf-8")
    (tmp_path / "items_C.jsonl").write_text("", encoding="utf-8")
    monkeypatch.setenv("TYPESAFE_API_KEY", "k")
    sent = _provider(monkeypatch)
    with pytest.raises(SystemExit, match="nothing sent"):
        run_jev.step_jev_label(types.SimpleNamespace(approved_usd=0.01, cities=None))
    assert sent == []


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


# -- break pass (2026-12-12): the cap, the provider's replies, the report's pass lines ---------
# Each test below failed on the code as it was first proposed.
def _jsonl(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def _pilot_folder(tmp_path, monkeypatch, n=60):
    """A made-up pilot folder: ``n`` arm A items in Lviv, nothing in arms B and C. The cost
    log is caught, so no test writes to the repo's own log."""
    monkeypatch.setattr(run_jev, "JEV_DIR", tmp_path)
    items = [
        {
            "item_id": f"a{i:03d}",
            "city": "lviv",
            "city_name": "Lviv",
            "outlet": "o1",
            "outlet_name": "Outlet",
            "page_title": f"Headline number {i}",
            "summary": "",
            "opening": "word " * 80,
        }
        for i in range(n)
    ]
    _jsonl(tmp_path / "items_A.jsonl", items)
    (tmp_path / "items_B.jsonl").write_text("")
    (tmp_path / "items_C.jsonl").write_text("")
    logged = []
    monkeypatch.setattr(R, "_log_model_cost", lambda *a: logged.append(a))
    return items, logged


def _good(body, tokens=None):
    """What the provider sends back for a request it can answer."""
    n = len(json.dumps(body)) // 4 if tokens is None else tokens
    return (
        200,
        {
            "model": "jev-1.14.0",
            "answers": _answers(body["state"]["city"]),
            "usage": {"input_tokens": n, "output_tokens": 70},
        },
        {},
    )


def _provider(monkeypatch, reply=_good, price=None):
    """Stand in for the provider: every request the label step sends goes to ``reply(body)``.
    Returns the list of request bodies sent. ``price`` sets dollars per million input tokens
    for both the estimate and the client."""
    sent, lock = [], threading.Lock()

    def transport(url, headers, body, timeout):
        with lock:
            sent.append(body)
        return reply(body)

    real_client, real_role = models.Client, models.role

    def priced(name):
        r = real_role(name)
        if price is not None:
            r["price_per_mtok"] = {"input": price, "output": 0.0}
        return r

    monkeypatch.setattr(models, "role", priced)
    monkeypatch.setattr(
        models,
        "Client",
        lambda cfg, **kw: real_client(cfg, transport=transport, key="k", sleep=lambda s: None),
    )
    return sent


def _label(approved=1.0):
    run_jev.step_jev_label(types.SimpleNamespace(approved_usd=approved, cities=None))


def test_the_cap_is_one_budget_for_the_whole_pilot_not_one_for_each_run(tmp_path, monkeypatch):
    _pilot_folder(tmp_path, monkeypatch, n=150)
    # The provider counts about three times the tokens the estimate expects, at a price that
    # makes a request cost 14 cents: the estimate is under the cap and the bill is not.
    sent = _provider(monkeypatch, lambda b: _good(b, tokens=4000), price=36.0)
    for _ in range(3):  # a run that stops, then the same command again, and again
        try:
            _label(approved=10.0)
        except SystemExit:
            pass
    billed = len(sent) * 4000 / 1e6 * 36.0
    assert billed <= J["cap_usd"]


def test_two_label_runs_at_once_are_refused(tmp_path, monkeypatch):
    _pilot_folder(tmp_path, monkeypatch, n=5)
    sent = _provider(monkeypatch)
    with (tmp_path / "label.lock").open("w") as other:  # another run holds the pilot's lock
        fcntl.flock(other, fcntl.LOCK_EX)
        with pytest.raises(SystemExit, match="already running"):
            _label()
    assert sent == []


@pytest.mark.parametrize("amount", [float("nan"), float("-inf"), 0.0, -3.0])
def test_the_approved_amount_must_be_a_positive_number(tmp_path, monkeypatch, amount):
    _pilot_folder(tmp_path, monkeypatch, n=5)
    sent = _provider(monkeypatch)
    with pytest.raises(SystemExit, match="approved"):
        _label(approved=amount)
    assert sent == []


@pytest.mark.parametrize(
    "usage", ["absent", None, {}, {"input_tokens": 0}, {"input_tokens": -500}, [1200]]
)
def test_a_reply_without_a_token_count_stops_the_run(tmp_path, monkeypatch, usage):
    items, _ = _pilot_folder(tmp_path, monkeypatch, n=100)

    def reply(body):
        status, payload, headers = _good(body)
        payload["usage"] = usage
        if usage == "absent":
            del payload["usage"]
        return status, payload, headers

    sent = _provider(monkeypatch, reply)
    with pytest.raises(SystemExit, match="token count"):
        _label()
    assert len(sent) < len(items)  # it did not go on sending requests it cannot price


def test_a_reply_that_cannot_be_used_is_set_aside_and_the_paid_answers_are_kept(
    tmp_path, monkeypatch
):
    items, _ = _pilot_folder(tmp_path, monkeypatch, n=60)

    def reply(body):
        status, payload, headers = _good(body)
        if body["state"]["headline"] == "Headline number 7":
            payload["answers"]["category"]["choice"] = "sports"  # not an option it was given
        return status, payload, headers

    sent = _provider(monkeypatch, reply)
    _label()
    answered = sorted(r["item_id"] for r in R.read_jsonl(tmp_path / "answers_A.jsonl"))
    assert answered == [x["item_id"] for x in items if x["item_id"] != "a007"]
    assert [r["item_id"] for r in R.read_jsonl(tmp_path / "failed_A.jsonl")] == ["a007"]
    n = len(sent)
    _label()  # the same command again does not pay for that article a second time
    assert len(sent) == n


def test_a_provider_whose_replies_cannot_be_used_costs_a_few_requests_not_a_batch(
    tmp_path, monkeypatch
):
    _pilot_folder(tmp_path, monkeypatch, n=100)

    def reply(body):
        status, payload, headers = _good(body)
        payload["answers"]["category"] = {"type": "choice", "choice": "sports"}
        return status, payload, headers

    sent = _provider(monkeypatch, reply)
    with pytest.raises(SystemExit, match="could not be used"):
        _label()
    assert len(sent) <= 5


def test_a_request_with_no_reply_is_counted_at_the_most_it_can_cost_and_asked_again(
    tmp_path, monkeypatch
):
    items, _ = _pilot_folder(tmp_path, monkeypatch, n=20)
    down = {"Headline number 3"}

    def reply(body):
        if body["state"]["headline"] in down:
            raise TimeoutError("timed out")  # sent; the provider may have done the work
        return _good(body)

    sent = _provider(monkeypatch, reply, price=1.0)
    _label()
    answered = sorted(r["item_id"] for r in R.read_jsonl(tmp_path / "answers_A.jsonl"))
    assert answered == [x["item_id"] for x in items if x["item_id"] != "a003"]  # the rest kept
    assert not R.read_jsonl(tmp_path / "failed_A.jsonl")
    ledger = [r for r in R.read_jsonl(tmp_path / "spend.jsonl") if r["state"] == "done"]
    lost = sum(r["no_reply_usd"] for r in ledger)
    asked = [b for b in sent if b["state"]["headline"] == "Headline number 3"]
    assert lost == pytest.approx(len(json.dumps(asked[0]).encode()) / 1e6 * 1.0, rel=1e-3)
    counted = sum(r["input_tokens"] for r in ledger) / 1e6 * 1.0
    assert run_jev.spent_so_far(1.0, 0.0) == pytest.approx(counted + lost)
    down.clear()
    n = len(sent)
    _label()  # the article is asked again, and only that one
    assert len(sent) == n + 1
    assert len(R.read_jsonl(tmp_path / "answers_A.jsonl")) == 20


class _Killed(BaseException):
    """Stands in for a run stopped from outside while a batch is in flight."""


def test_a_run_stopped_in_the_middle_of_a_batch_keeps_its_answers_and_its_count(
    tmp_path, monkeypatch
):
    items, _ = _pilot_folder(tmp_path, monkeypatch, n=60)
    state = {"stop": True}

    def reply(body):
        if state["stop"] and body["state"]["headline"] == "Headline number 20":
            raise _Killed()
        return _good(body)

    sent = _provider(monkeypatch, reply, price=1.0)
    with pytest.raises(_Killed):
        _label()
    answered = {r["item_id"] for r in R.read_jsonl(tmp_path / "answers_A.jsonl")}
    asked = {f"a{int(b['state']['headline'].split()[-1]):03d}" for b in sent}
    assert answered == asked - {"a020"}  # every answer the provider gave is on disk
    paid = sum(len(json.dumps(b)) // 4 for b in sent if b["state"]["headline"][-3:] != " 20")
    # the count is never below what was paid: the batch was booked before it was sent
    assert run_jev.spent_so_far(1.0, 0.0) >= paid / 1e6
    state["stop"] = False
    n = len(sent)
    _label()
    assert len(sent) - n == 60 - len(answered)  # only what is missing is asked
    assert len(R.read_jsonl(tmp_path / "answers_A.jsonl")) == 60
    # a batch that finished is counted at what it cost, not at what was booked for it
    total = sum(len(json.dumps(b)) // 4 for b in sent[n:]) / 1e6
    done = [r for r in R.read_jsonl(tmp_path / "spend.jsonl") if r.get("state") == "done"]
    assert sum(r["usd"] for r in done[-2:]) == pytest.approx(total, rel=1e-6)


def test_requests_that_keep_getting_no_reply_stop_the_run(tmp_path, monkeypatch):
    _pilot_folder(tmp_path, monkeypatch, n=100)

    def reply(body):
        raise ConnectionResetError("reset")

    sent = _provider(monkeypatch, reply)
    with pytest.raises(SystemExit, match="no reply"):
        _label()
    assert len(sent) <= 5


def test_the_spend_file_alone_holds_the_cap_when_the_answers_are_gone(tmp_path, monkeypatch):
    # The answers were moved away (a sync that did not bring them, a folder tidied up). The
    # money was still spent: the spend file keeps the next run inside the same budget.
    _pilot_folder(tmp_path, monkeypatch, n=150)
    sent = _provider(monkeypatch, lambda b: _good(b, tokens=4000), price=36.0)
    for _ in range(4):
        try:
            _label(approved=10.0)
        except SystemExit:
            pass
        for name in ("answers_A.jsonl", "failed_A.jsonl"):
            (tmp_path / name).unlink(missing_ok=True)
    assert len(sent) * 4000 / 1e6 * 36.0 <= J["cap_usd"]


def test_a_run_after_a_cut_off_answers_file_carries_on(tmp_path, monkeypatch):
    items, _ = _pilot_folder(tmp_path, monkeypatch, n=6)
    sent = _provider(monkeypatch)
    whole = {
        "item_id": "a000",
        "arm": "A",
        "city": "lviv",
        "model_version": "jev-1.14.0",
        "input_tokens": 1200,
        "category": "housing",
        "tone": "negative",
        "about_city": "yes",
    }
    # the run before this one was killed while writing its second line
    (tmp_path / "answers_A.jsonl").write_text(
        json.dumps(whole) + "\n" + '{"item_id": "a001", "arm": "A", "cat', encoding="utf-8"
    )
    _label()
    rows = R.read_jsonl(tmp_path / "answers_A.jsonl")
    assert sorted(r["item_id"] for r in rows) == [x["item_id"] for x in items]
    assert len(sent) == 5


def test_the_cost_log_row_counts_the_items_answered(tmp_path, monkeypatch):
    _, logged = _pilot_folder(tmp_path, monkeypatch, n=7)
    _provider(monkeypatch)
    _label()
    ((job, _tag, _cfg, stats),) = logged
    assert job == "jev_pilot"
    assert stats.get("labeled") == 7  # the column `_log_model_cost` writes as items


def _set(path, value):
    def change(a):
        d = a
        for k in path[:-1]:
            d = d[k]
        d[path[-1]] = value

    return change


@pytest.mark.parametrize(
    "change",
    [
        _set(("category", "confidence"), 1.7),
        _set(("category", "confidence"), -0.1),
        _set(("category", "confidence"), "high"),
        _set(("category", "confidence"), float("nan")),
        _set(("category", "confidence"), True),
        _set(("category", "probabilities"), {J["options"]["housing"]: 1.7}),
        _set(("category", "probabilities"), {"sports": 0.5}),
        _set(("category", "probabilities"), [0.9]),
        _set(("about_city", "probabilities"), {"mainly about Tunis": 2}),
        _set(("about_city", "probabilities"), {"mainly about Paris": 0.5}),
        _set(("category", "choice"), ["housing"]),
        _set(("tone",), None),
        _set(("category",), J["options"]["housing"]),
    ],
)
def test_parse_refuses_an_answer_that_is_not_what_was_asked_for(change):
    a = _answers("Tunis")
    change(a)
    with pytest.raises(ValueError):
        jev.parse(a, "Tunis", **_ot())


def test_parse_takes_an_answer_with_no_confidence():
    a = _answers("Tunis")
    del a["category"]["confidence"], a["category"]["probabilities"]
    got = jev.parse(a, "Tunis", **_ot())
    assert got["category"] == "housing" and got["category_confidence"] is None


def test_calibration_leaves_out_answers_that_gave_no_confidence():
    rows = _coded(60)
    ans = {r["item_id"]: {"category": r["category"], "about_city": "yes"} for r in rows}
    g = _run_group(rows, {"B": ans})
    assert g["B"]["calibration"]["n"] == 0  # not sixty answers at a confidence of zero


# -- break pass: the client -------------------------------------------------------------------
def test_decide_counts_what_a_reply_cost_even_when_it_cannot_be_read():
    q = jev.questions("Lviv", J["options"], J["tones"], BOOK)
    a = _answers("Lviv")
    a.pop("tone")
    usage = {"input_tokens": 1200, "output_tokens": 70}
    cl, _ = _client(payload={"model": "m", "answers": a, "usage": usage})
    with pytest.raises(ModelError, match="cannot be read"):
        cl.decide({"text": "x"}, q)
    assert cl.usage == {"requests": 1, "input_tokens": 1200, "output_tokens": 70}


@pytest.mark.parametrize(
    "usage",
    [
        "absent",
        None,
        {},
        {"input_tokens": 0},
        {"input_tokens": -500, "output_tokens": -70},
        {"input_tokens": "many"},
        {"input_tokens": True},
        {"input_tokens": float("inf")},
        [1200],
    ],
)
def test_decide_prices_a_reply_with_no_usable_token_count_at_what_was_sent(usage):
    q = jev.questions("Lviv", J["options"], J["tones"], BOOK)
    payload = {"model": "m", "answers": _answers("Lviv"), "usage": usage}
    if usage == "absent":
        del payload["usage"]
    cl, seen = _client(payload=payload)
    cl.decide({"text": "x"}, q)
    # A token is at least one byte, so the bytes sent are the most the request can have cost.
    assert cl.usage["input_tokens"] == len(json.dumps(seen[0][2]).encode("utf-8"))
    assert cl.usage["output_tokens"] >= 0
    assert getattr(cl, "unmetered", 0) == 1


def test_a_reply_that_is_not_an_object_is_a_model_error_not_a_crash():
    q = jev.questions("Lviv", J["options"], J["tones"], BOOK)
    for payload in (None, [], "ok", 7):
        cl, _ = _client(payload=payload)
        with pytest.raises(ModelError, match="cannot be read"):
            cl.decide({"text": "x"}, q)
        assert cl.usage["requests"] == 1 and cl.usage["input_tokens"] > 0


def test_a_client_refuses_an_endpoint_that_is_not_https():
    with pytest.raises(ModelError, match="https"):
        Client({**role("jev"), "endpoint": "http://api.example.com/v1"}, key="k")


class _Serve:
    """A throwaway web server on this machine for one test."""

    def __init__(self, respond):
        outer = self
        self.requests = []

        class H(http.server.BaseHTTPRequestHandler):
            def _any(self):
                outer.requests.append(
                    {"method": self.command, "path": self.path, "headers": dict(self.headers)}
                )
                respond(self)

            do_GET = do_POST = _any

            def log_message(self, *a):
                pass

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.server.server_port

    def __enter__(self):
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *a):
        self.server.shutdown()
        self.server.server_close()


def _send(h, status, body=b"", headers=()):
    h.send_response(status)
    for k, v in headers:
        h.send_header(k, v)
    h.send_header("content-length", str(len(body)))
    h.end_headers()
    h.wfile.write(body)


def test_a_model_call_is_never_sent_on_to_another_address_with_its_key():
    with _Serve(lambda h: _send(h, 200, b"{}", [("content-type", "application/json")])) as other:
        there = f"http://127.0.0.1:{other.port}/elsewhere"
        with _Serve(lambda h: _send(h, 302, headers=[("location", there)])) as api:
            status, _payload, _headers = models.http_transport(
                f"http://127.0.0.1:{api.port}/v1",
                {"authorization": "Bearer SECRET", "content-type": "application/json"},
                {"state": "x"},
                5,
            )
    assert other.requests == []  # the key went nowhere but the endpoint in config
    assert status == 302


def test_a_reply_body_that_is_not_json_does_not_crash_the_transport():
    with _Serve(lambda h: _send(h, 200, b"<html>busy</html>")) as api:
        status, payload, _ = models.http_transport(
            f"http://127.0.0.1:{api.port}/v1", {"content-type": "application/json"}, {}, 5
        )
    assert status == 200 and not isinstance(payload, dict)


# -- break pass: selection ---------------------------------------------------------------------
ALL_TAG = [c for c in J["cities"] if c not in R.TEST_CITIES]


def _flags_file(path, rows):
    """rows: (city, akey, d1) as the flag tables' download writes them."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["city", "akey", "n_city_level", "n_in_city", "d1", "d2", "no_match"])
        for city, akey, d1 in rows:
            w.writerow([city, akey, 1, 1, d1, d1, False])


class _FlagTables:
    """Stands in for BigQuery: the download holds the cities the query named."""

    def __init__(self, keys):
        self.keys, self.sql, self.downloads = keys, "", 0

    def download(self, table, out):
        self.downloads += 1
        _flags_file(
            out,
            [
                (c, k, True)
                for c, ks in sorted(self.keys.items())
                if f"'{c}'" in self.sql
                for k in ks
            ],
        )


def test_flags_kept_from_a_one_city_run_do_not_empty_the_other_cities(tmp_path, monkeypatch):
    monkeypatch.setattr(run_jev, "JEV_DIR", tmp_path)
    monkeypatch.setattr(R, "guarded", lambda client, sql, *a, **k: setattr(client, "sql", sql))
    tables = _FlagTables({c: [f"k-{c}"] for c in ALL_TAG})
    assert run_jev.d1_keep(["lviv"], client=tables) == {item_id("lviv|k-lviv")}
    both = run_jev.d1_keep(["lviv", "tunis"], client=tables)
    assert both == {item_id("lviv|k-lviv"), item_id("tunis|k-tunis")}


def _select_inputs(tmp_path, monkeypatch, *, unflagged=()):
    """Two cities, each with 4 coded validation items and 30 more labeled items, all kept by
    the location rule; ``unflagged`` item keys have no row in the flag table."""
    monkeypatch.setattr(run_jev, "JEV_DIR", tmp_path)
    val, lab, flags = [], [], []
    for city in ("lviv", "tunis"):
        for i in range(34):
            key = f"{city}-k{i}"
            row = {"city": city, "item_id": item_id(f"{city}|{key}"), "category": "housing"}
            (val if i < 4 else lab).append(row)
            if key not in unflagged:
                flags.append((city, key, True))
    flags += [(c, f"{c}-other", True) for c in ALL_TAG]  # the file covers every pilot city
    _flags_file(tmp_path / "flags_all.csv.gz", flags)
    monkeypatch.setattr(
        run_jev,
        "_coded_validation",
        lambda tag, names: [dict(r) for r in val if r["city"] in names],
    )
    monkeypatch.setattr(R, "_labeled", lambda tag, cities=None: [dict(r) for r in val + lab])
    monkeypatch.setattr(run_jev, "recall_items", lambda tag, names, j, client=None: [])
    return val, lab


def test_selecting_one_city_again_keeps_the_other_cities_items(tmp_path, monkeypatch):
    _select_inputs(tmp_path, monkeypatch)
    run_jev.step_jev_select(types.SimpleNamespace(cities=["lviv", "tunis"]))
    before = {a: R.read_jsonl(tmp_path / f"items_{a}.jsonl") for a in jev.ARMS}
    assert Counter(x["city"] for x in before["A"]) == {"lviv": 4, "tunis": 4}
    run_jev.step_jev_select(types.SimpleNamespace(cities=["lviv"]))
    for a in jev.ARMS:
        after = R.read_jsonl(tmp_path / f"items_{a}.jsonl")
        assert sorted(x["item_id"] for x in after) == sorted(x["item_id"] for x in before[a])
    assert set(json.loads((tmp_path / "selection.json").read_text())) == {"lviv", "tunis"}


def test_an_item_with_no_location_flag_stops_the_selection(tmp_path, monkeypatch):
    _select_inputs(tmp_path, monkeypatch, unflagged={"tunis-k20"})
    with pytest.raises(SystemExit, match="no location flag"):
        run_jev.step_jev_select(types.SimpleNamespace(cities=["lviv", "tunis"]))
    assert not (tmp_path / "items_A.jsonl").exists()


# -- break pass: the report --------------------------------------------------------------------
CODERS = ("coder_a", "coder_b", "coder_c")


def _page(iid):
    return {
        "item_id": iid,
        "source": "live",
        "title": "A long enough title",
        "summary": "",
        "opening": "text",
    }


def _report_folder(
    tmp_path,
    monkeypatch,
    *,
    cities,
    langs=("en",),
    val_langs=None,
    n=60,
    fresh=4,
    answered_b=lambda i: True,
    right=lambda city, i: True,
    kept=lambda category: True,
    pool_n=lambda lang: 3000,
):
    """A made-up finished pilot. Each city has 3,000 labeled items a language (so every
    language decides; ``pool_n`` says otherwise), ``n`` coded validation items a language,
    half housing and half transport, all readable, and a model that answers as ``right``
    says. ``kept`` is the location rule on the labeled pool by today's label."""
    monkeypatch.setattr(run_jev, "JEV_DIR", tmp_path)
    monkeypatch.setattr(run_jev, "REPORT", tmp_path / "jev_pilot.json")
    pool, items_a, items_c, pages, flags = [], [], [], [], {"test": [], "all": []}
    answers = {a: [] for a in jev.ARMS}

    def cat(i):
        return "housing" if i % 2 else "transport"

    for city in cities:
        tag = "test" if city in R.TEST_CITIES else "all"
        for lang in langs:
            for i in range(pool_n(lang)):
                key = f"p-{lang}-{i}"
                iid = item_id(f"{city}|{key}")
                pool.append(
                    {"item_id": iid, "city": city, "lang": lang, "outlet": "o1", "category": cat(i)}
                )
                flags[tag].append((city, key, kept(cat(i))))
            if lang not in (val_langs or langs):
                continue
            for i in range(n):
                key = f"v-{lang}-{i}"
                iid = item_id(f"{city}|{key}")
                flags[tag].append((city, key, True))
                pool.append(
                    {"item_id": iid, "city": city, "lang": lang, "outlet": "o1", "category": cat(i)}
                )
                items_a.append(
                    {
                        "item_id": iid,
                        "city": city,
                        "city_name": city,
                        "lang": lang,
                        "lang_group": lang,
                        "outlet": "o1",
                        "category": cat(i),
                        **{f"{c}_category": cat(i) for c in CODERS},
                        **{f"{c}_about_city": "yes" for c in CODERS},
                    }
                )
                ans = {
                    "item_id": iid,
                    "city": city,
                    "model_version": "jev-1.14.0",
                    "category": cat(i) if right(city, i) else "not_civic",
                    "category_confidence": 0.9,
                    "about_city": "yes",
                    "tone": "neutral",
                }
                answers["A"].append({**ans, "arm": "A"})
                if answered_b(i):
                    answers["B"].append({**ans, "arm": "B"})
                pages.append(_page(iid))
        for i in range(fresh):
            key = f"f-{i}"
            iid = item_id(f"{city}|{key}")
            flags[tag].append((city, key, True))
            row = {"item_id": iid, "city": city, "lang": langs[0], "category": "housing"}
            items_c.append(row)
            pool.append({**row, "outlet": "o1"})
            ans = {"item_id": iid, "arm": "C", "city": city, "model_version": "jev-1.14.0"}
            answers["C"].append({**ans, "category": "housing", "about_city": "yes"})
            pages.append(_page(iid))
    _jsonl(tmp_path / "items_A.jsonl", items_a)
    _jsonl(tmp_path / "items_B.jsonl", items_a)
    _jsonl(tmp_path / "items_C.jsonl", items_c)
    _jsonl(tmp_path / "pages_full.jsonl", pages)
    for a in jev.ARMS:
        _jsonl(tmp_path / f"answers_{a}.jsonl", answers[a])
    for tag, rows in flags.items():
        covered = {c for c, _, _ in rows}
        rows += [(c, "none", True) for c in J["cities"] if c not in covered]
        own = [r for r in rows if (r[0] in R.TEST_CITIES) == (tag == "test")]
        _flags_file(tmp_path / f"flags_{tag}.csv.gz", own)
    monkeypatch.setattr(R, "_labeled", lambda tag, cities=None: pool)
    return pool


def _report(cities=None):
    run_jev.step_jev_report(types.SimpleNamespace(cities=cities))
    return json.loads((run_jev.REPORT).read_text(encoding="utf-8"))


def test_a_finished_pilot_where_the_model_matches_the_coders_passes(tmp_path, monkeypatch):
    _report_folder(tmp_path, monkeypatch, cities=J["cities"])
    rep = _report()
    assert rep["cities_passing"] == sorted(J["cities"])
    assert rep["pilot_passes"] is True


def test_seven_cities_passing_is_not_a_pass(tmp_path, monkeypatch):
    wrong = set(J["cities"][:3])
    _report_folder(
        tmp_path, monkeypatch, cities=J["cities"], right=lambda city, i: city not in wrong
    )
    rep = _report()
    assert len(rep["cities_passing"]) == 7
    assert rep["pilot_passes"] is False


def test_the_report_gives_its_verdict_on_the_whole_pilot_only(tmp_path, monkeypatch):
    eight = J["cities"][:8]
    _report_folder(tmp_path, monkeypatch, cities=eight)
    with pytest.raises(SystemExit, match="whole pilot"):
        run_jev.step_jev_report(types.SimpleNamespace(cities=eight))
    assert not run_jev.REPORT.exists()  # no file that says 8 of 8 pass


def test_a_deciding_language_with_no_validation_items_fails_the_city(tmp_path, monkeypatch):
    _report_folder(tmp_path, monkeypatch, cities=J["cities"], langs=("en", "zh"), val_langs=("en",))
    rep = _report()
    assert rep["cities_passing"] == []
    assert rep["cities"]["lviv"]["by_language"]["zh"]["decides"] is True


def test_a_city_is_not_passed_on_part_of_its_full_text_answers(tmp_path, monkeypatch):
    # a run that stopped a third of the way through arm B: 20 of 60 readable items answered
    _report_folder(tmp_path, monkeypatch, cities=J["cities"], answered_b=lambda i: i < 20)
    rep = _report()
    assert rep["cities_passing"] == []
    assert rep["pilot_passes"] is None  # not decided yet, which is not the same as failed
    assert rep["cities"]["lviv"]["by_language"]["en"]["B"]["unanswered"] == 40


def test_a_reply_that_could_not_be_used_counts_against_the_model_not_as_unfinished(
    tmp_path, monkeypatch
):
    # Arm B: the model's reply for every transport article (30 of 60 a city) could not be
    # used. Those articles are not asked again, so the cities are finished; leaving them out
    # would judge the model on the housing articles alone, where it matches the coders.
    _report_folder(tmp_path, monkeypatch, cities=J["cities"], answered_b=lambda i: i % 2 == 1)
    items = R.read_jsonl(tmp_path / "items_A.jsonl")
    answered = {r["item_id"] for r in R.read_jsonl(tmp_path / "answers_B.jsonl")}
    failed = [x for x in items if x["item_id"] not in answered]
    _jsonl(
        tmp_path / "failed_B.jsonl",
        [{"item_id": x["item_id"], "arm": "B", "city": x["city"], "error": "e"} for x in failed],
    )
    rep = _report()
    b = rep["cities"]["lviv"]["by_language"]["en"]["B"]
    assert (b["unanswered"], b["unusable_replies"], b["items"]) == (0, 30, 60)
    assert b["categories"]["transport"]["passes"] is False
    assert b["about_city_agreement_with_coders"] == 0.5
    assert b["share_about_city_model"] == 1.0  # of the answers that could be used
    assert rep["replies_that_could_not_be_used"]["B"] == 30 * len(J["cities"])
    assert rep["cities_passing"] == [] and rep["cities_not_finished"] == []
    assert rep["pilot_passes"] is False


def test_a_language_pruned_below_the_minimum_after_the_draw_does_not_stop_the_report(
    tmp_path, monkeypatch
):
    # Madrid's case in `news score` (DECISIONS.md, 2026-12-12): the panel review took out a
    # city's English outlets after the validation sample was drawn. Its sample still holds
    # rows marked English; its labeled items no longer have an English group to weight to.
    few = {"es": 3000, "en": 0}
    _report_folder(
        tmp_path, monkeypatch, cities=J["cities"], langs=("es", "en"), pool_n=lambda g: few[g]
    )
    rep = _report()
    groups = rep["cities"]["lviv"]["by_language"]
    assert sorted(groups) == ["es", "other"]  # the English rows fold into the small group
    assert groups["es"]["decides"] and not groups["other"]["decides"]
    assert groups["other"]["B"]["items"] == 60
    assert rep["pilot_passes"] is True


def test_validation_items_that_are_not_among_the_labeled_items_stop_the_report(
    tmp_path, monkeypatch
):
    pool = _report_folder(tmp_path, monkeypatch, cities=J["cities"])
    gone = {x["item_id"] for x in R.read_jsonl(tmp_path / "items_A.jsonl") if x["city"] == "tunis"}
    pool[:] = [x for x in pool if x["item_id"] not in gone]  # labels from another pull
    with pytest.raises(SystemExit, match="not among the labeled items"):
        _report()
    assert not run_jev.REPORT.exists()


def test_a_report_before_the_pages_are_fetched_is_not_a_verdict(tmp_path, monkeypatch):
    # Steps in the wrong order: the report is run while the full-text fetch has not reached
    # every validation item. A page that was tried and could not be read is left out and
    # counted; a page that was never tried is not "unreadable", and the city is not finished.
    _report_folder(tmp_path, monkeypatch, cities=J["cities"])
    val = {x["item_id"] for x in R.read_jsonl(tmp_path / "items_A.jsonl")}
    pages = [r for r in R.read_jsonl(tmp_path / "pages_full.jsonl") if r["item_id"] not in val]
    _jsonl(tmp_path / "pages_full.jsonl", pages)  # the fetch has done arm C only
    (tmp_path / "answers_B.jsonl").write_text("")
    rep = _report()
    assert rep["cities"]["lviv"]["full_text_not_fetched"] == 60
    assert rep["cities_passing"] == [] and rep["cities_not_finished"] == sorted(J["cities"])
    assert rep["pilot_passes"] is None


def test_pages_that_were_tried_and_could_not_be_read_do_not_hold_the_report_open(
    tmp_path, monkeypatch
):
    _report_folder(tmp_path, monkeypatch, cities=J["cities"])
    lviv = [x["item_id"] for x in R.read_jsonl(tmp_path / "items_A.jsonl") if x["city"] == "lviv"]
    gone = set(lviv)
    pages = [
        {**r, "source": "none", "title": "", "opening": ""} if r["item_id"] in gone else r
        for r in R.read_jsonl(tmp_path / "pages_full.jsonl")
    ]
    _jsonl(tmp_path / "pages_full.jsonl", pages)
    answers = [r for r in R.read_jsonl(tmp_path / "answers_B.jsonl") if r["item_id"] not in gone]
    _jsonl(tmp_path / "answers_B.jsonl", answers)
    rep = _report()
    city = rep["cities"]["lviv"]
    assert (city["full_text_readable"], city["full_text_not_fetched"]) == (0, 0)
    assert city["passes"] is False  # no readable page: it counts as not passing, as written
    assert rep["cities_not_finished"] == []
    assert rep["pilot_passes"] is True  # nine of ten


@pytest.mark.parametrize("step", ["jev-label", "jev-report"])
def test_a_step_run_before_the_selection_says_so(tmp_path, monkeypatch, step):
    monkeypatch.setattr(run_jev, "JEV_DIR", tmp_path)
    monkeypatch.setattr(run_jev, "REPORT", tmp_path / "jev_pilot.json")
    monkeypatch.setattr(run_jev, "d1_keep", lambda cities, client=None: set())
    monkeypatch.setattr(R, "_labeled", lambda tag, cities=None: [])
    sent = _provider(monkeypatch)
    with pytest.raises(SystemExit, match="jev-select"):
        run_jev.STEPS[step](types.SimpleNamespace(approved_usd=1.0, cities=None))
    assert sent == [] and not (tmp_path / "jev_pilot.json").exists()


def test_the_report_is_written_when_a_city_has_no_fresh_answers(tmp_path, monkeypatch):
    _report_folder(tmp_path, monkeypatch, cities=J["cities"], fresh=0)
    rep = _report()
    assert rep["cities"]["lviv"]["fresh"]["items"] == 0
    assert rep["cities"]["lviv"]["fresh"]["topic_mix_distance_vs_labeler"] is None


def test_weights_come_from_the_label_an_item_was_drawn_under_not_the_models_answer():
    # 30 items drawn as housing and 30 as transport, from a pool that is 90% housing. The
    # coders agree with the draw. The model calls half of the transport items housing.
    rows = []
    for i in range(60):
        drawn = "housing" if i < 30 else "transport"
        rows.append(
            {
                "item_id": f"i{i}",
                "outlet": "o1",
                "category": drawn,
                **{f"{c}_category": drawn for c in CODERS},
                **{f"{c}_about_city": "yes" for c in CODERS},
            }
        )
    said = ["housing" if i < 45 else "transport" for i in range(60)]
    ans = {
        r["item_id"]: {"category": s, "about_city": "yes", "category_confidence": 0.9}
        for r, s in zip(rows, said, strict=True)
    }
    pool = {"housing": 900, "transport": 100}
    g = jev.report_group(
        val_rows=rows,
        answers={"B": ans},
        pool_category_counts=pool,
        pool_outlet_counts={"o1": 1000},
        min_kappa=0.61,
        coders=CODERS,
        seed=0,
    )
    drawn = [r["category"] for r in rows]
    w = agreement.rake_weights(drawn, pool, ["o1"] * 60, {"o1": 1000})
    want = agreement.weighted_kappa(said, drawn, w, coding.LABELS)
    assert g["B"]["overall_kappa"] == round(float(want), 6)


def test_the_report_weights_to_the_whole_pool_and_the_d1_comparison_to_what_d1_keeps(
    tmp_path, monkeypatch
):
    # the rule drops every transport item in the labeled pool
    _report_folder(tmp_path, monkeypatch, cities=J["cities"], kept=lambda c: c == "housing")
    seen = []
    real = jev.report_group

    def spy(**kw):
        seen.append(dict(kw["pool_category_counts"]))
        return real(**kw)

    monkeypatch.setattr(jev, "report_group", spy)
    _report()
    # D1 is a comparison (2026-12-13): the pass line weights to the whole labeled pool, and
    # the comparison to what D1 keeps of it (1,500 housing items, the 60 validation items,
    # half of each label, and the 4 fresh ones).
    whole, kept = {"housing": 1534, "transport": 1530}, {"housing": 1534, "transport": 30}
    assert seen and all(k in (whole, kept) for k in seen)
    assert seen.count(whole) == seen.count(kept) == len(J["cities"])


def test_the_pilot_design_is_the_one_written_down_before_any_result():
    """DECISIONS.md, News, 2026-12-12, "Jev pilot". A change to any of these after results
    exist is a change to the pass line: it has to show up here, in a diff."""
    assert J["cities"] == [
        "new-york",
        "london",
        "hong-kong",
        "lviv",
        "tunis",
        "saint-petersburg",
        "ciudad-juarez",
        "beijing",
        "sao-paulo",
        "tokyo",
    ]
    assert (J["location_rule"], J["seed"]) == ("d1", 20261212)
    assert (J["fresh_items_per_city"], J["full_text_words"], J["cap_usd"]) == (2000, 1000, 10)
    assert J["max_crawl_delay_seconds"] == 30  # which sites the full-text fetch leaves alone
    assert (jev.MIN_CITIES_PASSING, jev.MIN_REFERENCE_ITEMS) == (8, 10)
    assert config.load("gates")["news"]["min_kappa"] == 0.61
    assert config.load("news")["validation"]["min_language_items"] == 3000


def test_the_estimate_counts_the_questions_at_their_real_size():
    # The questions go out with every article, so the estimate must not count them short.
    book = jev.codebook((R.PIPELINE / R.cfg()["validation"]["prompt"]).read_text("utf-8"))
    for name in ("Lviv", "Saint Petersburg", "Ciudad Juárez"):
        sent = json.dumps(jev.questions(name, J["options"], J["tones"], book), ensure_ascii=False)
        assert J["question_tokens"] >= len(sent) / J["chars_per_token"]


def _fetch_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(run_jev, "JEV_DIR", tmp_path)
    items = [
        {"item_id": k, "city": "lviv", "url": f"https://news.example/{k}", "pdate": "2026-01-01"}
        for k in "abcdefg"
    ]
    _jsonl(tmp_path / "items_B.jsonl", items[:4])
    _jsonl(tmp_path / "items_C.jsonl", items[3:])  # one item is in both arms
    return items


def test_the_pilot_fetch_asks_each_sites_robots_file(tmp_path, monkeypatch):
    # Decided 2026-12-13: the pilot's pages are read only by a fetcher that asks each site's
    # robots.txt first and keeps its crawl delay. The step has no way to run without it.
    items = _fetch_folder(tmp_path, monkeypatch)
    seen = {}

    def fetch_all(todo, out, **kw):
        seen.update(kw, todo=todo, out=out)
        return 0

    monkeypatch.setattr(F, "fetch_all", fetch_all)
    run_jev.step_jev_fetch(types.SimpleNamespace(workers=3))
    assert isinstance(seen["robots"], robots.Robots)
    assert seen["robots"].agent == robots.AGENT
    assert seen["robots"].max_delay == J["max_crawl_delay_seconds"] == 30
    assert "get" not in seen and "step" not in seen  # the fetcher's own requests, unreplaced
    assert [x["item_id"] for x in seen["todo"]] == [x["item_id"] for x in items]
    assert seen["out"] == tmp_path / "pages_full.jsonl"


def test_a_second_fetch_on_the_same_folder_is_refused(tmp_path, monkeypatch):
    # Two runs at once would ask every site twice as often as its crawl delay allows, and
    # each would write over the other's rows.
    _fetch_folder(tmp_path, monkeypatch)
    asked = []
    monkeypatch.setattr(F, "fetch_all", lambda *a, **k: asked.append(a) or 0)
    with (tmp_path / "fetch.lock").open("w") as other:  # another run holds the fetch lock
        fcntl.flock(other, fcntl.LOCK_EX)
        with pytest.raises(SystemExit, match=r"jev-fetch is already running.*Nothing was fetched"):
            run_jev.step_jev_fetch(types.SimpleNamespace(workers=1))
    assert asked == []
    run_jev.step_jev_fetch(types.SimpleNamespace(workers=1))  # the lock goes with the run
    assert len(asked) == 1


def _fetched_rows():
    blank = {"title": "", "summary": "", "opening": ""}
    return [
        {**_page("a"), "source": "live"},
        {**_page("b"), "source": "archive"},
        {"item_id": "c", "source": "none", **blank},
        {"item_id": "d", "source": "none", **blank, "skipped": "robots"},
        {"item_id": "e", "source": "none", **blank, "skipped": "robots_unreachable"},
        {"item_id": "f", "source": "none", **blank, "skipped": "robots_delay"},
    ]


def test_the_fetch_counts_pages_skipped_for_robots_on_their_own(tmp_path, monkeypatch, capsys):
    _fetch_folder(tmp_path, monkeypatch)
    _jsonl(tmp_path / "pages_full.jsonl", _fetched_rows())  # "g" has not been tried
    want = {
        "items": 7,
        "readable_live": 1,
        "readable_archive": 1,
        "not_readable": 1,
        "robots_disallowed": 1,
        "robots_rules_unreadable": 1,
        "robots_delay_over_limit": 1,
        "not_tried": 1,
    }
    assert run_jev.fetch_counts(list("abcdefg")) == want
    assert sum(v for k, v in want.items() if k != "items") == want["items"]
    # the step prints the same count when it ends
    monkeypatch.setattr(F, "fetch_all", lambda *a, **k: 0)
    run_jev.step_jev_fetch(types.SimpleNamespace(workers=1))
    printed = capsys.readouterr().out
    assert json.loads(printed[printed.index("{") :]) == want


def test_the_report_counts_pages_skipped_for_robots_and_does_not_wait_for_them(
    tmp_path, monkeypatch
):
    # A page not asked for because of a robots.txt is like any page that could not be read:
    # left out of arm B, counted, and no reason to call the city unfinished.
    _report_folder(tmp_path, monkeypatch, cities=J["cities"])
    val = R.read_jsonl(tmp_path / "items_A.jsonl")
    lviv = [x["item_id"] for x in val if x["city"] == "lviv"]
    reasons = ["robots"] * 3 + ["robots_unreachable"] * 2 + ["robots_delay"]
    why = dict(zip(lviv[:6], reasons, strict=True))
    pages = [
        {**r, "source": "none", "title": "", "opening": "", "skipped": why[r["item_id"]]}
        if r["item_id"] in why
        else r
        for r in R.read_jsonl(tmp_path / "pages_full.jsonl")
    ]
    _jsonl(tmp_path / "pages_full.jsonl", pages)
    answers = [r for r in R.read_jsonl(tmp_path / "answers_B.jsonl") if r["item_id"] not in why]
    _jsonl(tmp_path / "answers_B.jsonl", answers)
    # the pilot's items carry their addresses, as `jev-select` writes them
    for arm in ("B", "C"):
        rows = R.read_jsonl(tmp_path / f"items_{arm}.jsonl")
        _jsonl(
            tmp_path / f"items_{arm}.jsonl",
            [
                {**x, "url": f"https://news.example/{x['item_id']}", "pdate": "2026-01-01"}
                for x in rows
            ],
        )
    rep = _report()
    city = rep["cities"]["lviv"]
    assert city["full_text_skipped_for_robots"] == {
        "robots_disallowed": 3,
        "robots_rules_unreadable": 2,
        "robots_delay_over_limit": 1,
    }
    assert (city["full_text_readable"], city["full_text_not_fetched"]) == (54, 0)
    assert rep["cities"]["tunis"]["full_text_skipped_for_robots"] == {
        "robots_disallowed": 0,
        "robots_rules_unreadable": 0,
        "robots_delay_over_limit": 0,
    }
    assert rep["cities_not_finished"] == []
    total = rep["full_text_fetch"]
    assert total["items"] == 10 * (60 + 4) and total["readable_live"] == total["items"] - 6
    assert (total["robots_disallowed"], total["robots_rules_unreadable"]) == (3, 2)
    assert (total["robots_delay_over_limit"], total["not_tried"]) == (1, 0)
    assert rep["design"]["max_crawl_delay_seconds"] == 30


def test_no_test_can_reach_bigquery():
    """The cloud run of 2026-12-13 found a select test sending the real recall query (about
    $0.23 each time) because the session had Google credentials. Tests get a stand-in."""
    with pytest.raises(RuntimeError, match="BigQuery"):
        R.bq_client(R.cfg())


def test_selection_tests_draw_no_recall_items(tmp_path, monkeypatch):
    _select_inputs(tmp_path, monkeypatch)
    run_jev.step_jev_select(types.SimpleNamespace(cities=["lviv", "tunis"]))
    assert R.read_jsonl(tmp_path / "items_R.jsonl") == []
