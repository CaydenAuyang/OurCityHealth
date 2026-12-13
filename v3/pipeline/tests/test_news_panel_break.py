"""Break and security pass on the panel trial (PR 74): each test was written to fail on the
builder's code before its fix. No network: every request goes to a fake transport, and every
key is a test value."""

from __future__ import annotations

import http.client
import json
import threading
import types

import pytest

from och_pipeline.news import batches as B
from och_pipeline.news import models
from och_pipeline.news import run as R
from och_pipeline.news import run_panel as RP
from och_pipeline.news.models import Client, ModelError, role

from .test_news_panel import GOOD, _args, _folder, _reply


class Killed(BaseException):
    """The process dies (a kill, the container reclaimed, the laptop lid shut)."""


def _quiet_report(tmp_path, monkeypatch):
    monkeypatch.setattr(RP, "REPORT", tmp_path / "panel_trial.json")
    monkeypatch.setattr(RP, "quote_inputs", lambda: {"pilot": {}, "rebuild": {}, "jev": {}})
    RP.step_panel_trial_report(types.SimpleNamespace())
    return (tmp_path / "panel_trial.json").read_text("utf-8")


# -- the spending line ----------
def test_a_run_killed_with_a_request_in_flight_keeps_its_worst_case_booked(tmp_path, monkeypatch):
    # The provider has the request (and may bill it); then the process dies before any reply
    # is stored. Nothing else leaves a dead process.
    life = {"dead": False, "sent_alive": 0}

    def behave(api, e, b):
        if life["dead"]:
            raise Killed()
        if life["sent_alive"] == 0 and life.get("kill_first"):
            life["dead"] = True
            raise Killed()
        life["sent_alive"] += 1
        return None

    _folder(tmp_path, monkeypatch, behave=behave)
    life["kill_first"] = True
    with pytest.raises(Killed):
        RP.step_panel_trial(_args(approved_usd=1.40, role="ref_c"))
    life.update(dead=False, kill_first=False)
    # The lost request may have cost its worst case (about $1.33), so a $1.40 line has no
    # room for another one: the next run must send nothing.
    RP.step_panel_trial(_args(approved_usd=1.40, role="ref_c"))
    assert life["sent_alive"] == 0


def test_a_reply_cut_off_mid_body_is_counted_at_worst_case_and_the_run_goes_on(
    tmp_path, monkeypatch
):
    def behave(api, e, b):
        if e == "high":
            # The connection drops while the 200's body is being read: billed, never stored.
            raise http.client.IncompleteRead(b'{"choices": [')
        return None

    _folder(tmp_path, monkeypatch, behave=behave)
    RP.step_panel_trial(_args(role="ref_c"))
    failed = R.read_jsonl(RP.FAILED)
    assert len(failed) == 6
    assert all(f["cost_usd"] > 1.3 and f["reason"].startswith("no reply") for f in failed)
    assert len(R.read_jsonl(RP.ANSWERS)) == 6


def test_a_gateway_timeout_may_have_been_billed_so_it_counts_at_worst_case(tmp_path, monkeypatch):
    calls = {"n": 0}

    def behave(api, e, b):
        calls["n"] += 1
        if calls["n"] <= 2:
            # The gateway gave up waiting; the model behind it may have finished and billed.
            return 504, {"error": {"message": "Deadline exceeded"}}, {}
        return None

    _folder(tmp_path, monkeypatch, behave=behave)
    monkeypatch.setattr(RP.time, "sleep", lambda s: None)
    RP.step_panel_trial(_args(role="ref_b"))
    rows = R.read_jsonl(RP.ANSWERS) + R.read_jsonl(RP.FAILED)
    # ref_b's worst case is about $0.50 a request; both 504s must be in the spend.
    assert RP._spent(rows) >= 2 * 0.49


@pytest.mark.parametrize(
    "usage",
    [
        {"prompt_tokens": 900, "completion_tokens": -1_000_000},
        {"prompt_tokens": 900, "completion_tokens": True},
        {"prompt_tokens": 900},
        {"prompt_tokens": 900, "completion_tokens": 0},
        {"prompt_tokens": 900, "completion_tokens": "300"},
    ],
)
def test_a_token_count_that_is_missing_negative_or_not_a_number_counts_at_worst_case(
    tmp_path, monkeypatch, usage
):
    def behave(api, e, b):
        p = _reply(api, GOOD, usage=False)
        p["usage"] = usage
        return 200, p, {}

    _folder(tmp_path, monkeypatch, behave=behave)
    RP.step_panel_trial(_args(role="ref_c", approved_usd=3.0))
    rows = R.read_jsonl(RP.ANSWERS)
    assert rows and all(r["cost_usd"] > 1.3 and r["metered"] is False for r in rows)
    assert RP._spent(rows) <= 3.0


@pytest.mark.parametrize("amount", [float("nan"), float("inf"), -1.0])
def test_an_amount_that_is_not_a_finite_positive_number_is_refused(tmp_path, monkeypatch, amount):
    sent = _folder(tmp_path, monkeypatch)
    out: dict = {}

    def go():
        try:
            RP.step_panel_trial(_args(approved_usd=amount))
        except SystemExit as e:
            out["exit"] = str(e)

    th = threading.Thread(target=go, daemon=True)
    th.start()
    th.join(20)
    assert not th.is_alive(), "panel-trial hung"
    assert "approved" in out.get("exit", "") and sent == []


def test_a_failure_that_cost_nothing_is_asked_again_on_the_next_run(tmp_path, monkeypatch):
    # A setting one company refuses (HTTP 400) fails every item at that effort without a
    # charge. Once the setting is fixed, the next run must ask those items again.
    refuse = {"on": True}

    def behave(api, e, b):
        if refuse["on"] and e == "xhigh":
            return 400, {"error": {"message": "thinkingLevel: invalid value"}}, {}
        return None

    _folder(tmp_path, monkeypatch, behave=behave)
    RP.step_panel_trial(_args(role="ref_b"))
    failed = R.read_jsonl(RP.FAILED)
    assert len(failed) == 6 and all(f["cost_usd"] == 0 for f in failed)
    refuse["on"] = False
    RP.step_panel_trial(_args(role="ref_b"))
    answers = R.read_jsonl(RP.ANSWERS)
    assert len(answers) == 12 and {r["effort"] for r in answers} == {"high", "xhigh"}


def test_a_line_cut_off_by_a_kill_does_not_block_the_next_run(tmp_path, monkeypatch):
    _folder(tmp_path, monkeypatch)
    RP.step_panel_trial(_args(role="ref_b"))
    # The process died while writing an answer line.
    with RP.ANSWERS.open("a", encoding="utf-8") as fh:
        fh.write('{"item_id": "a003", "role": "ref_b", "eff')
    RP.step_panel_trial(_args(role="ref_b"))
    rows = R.read_jsonl(RP.ANSWERS)  # every line whole again
    assert len(rows) == 12


# -- what the other roles send ----------
EXPECTED = {
    "labeler": (
        '{"model": "claude-haiku-5-5", "max_tokens": 16000, "system": "S", "messages": '
        '[{"role": "user", "content": "U"}]}'
    ),
    "coder_a": (
        '{"model": "claude-sonnet-5-5", "max_tokens": 8000, "system": "S", "messages": '
        '[{"role": "user", "content": "U"}]}'
    ),
    "coder_b": (
        '{"systemInstruction": {"parts": [{"text": "S"}]}, "contents": [{"role": "user", '
        '"parts": [{"text": "U"}]}], "generationConfig": {"temperature": 0, "maxOutputTokens": '
        '8000, "responseMimeType": "application/json"}}'
    ),
    "coder_c": (
        '{"model": "gpt-6.1-terra", "max_completion_tokens": 8000, "messages": [{"role": '
        '"system", "content": "S"}, {"role": "user", "content": "U"}], "temperature": 0}'
    ),
}


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_roles_without_effort_send_the_same_bytes_as_before_the_panel(name):
    # The bytes v3's models.py sent before PR 74 (json.dumps of the body, as the transport
    # sends it), copied from a run of that file.
    url, headers, body = Client(role(name), key="k")._request("S", "U")
    assert json.dumps(body) == EXPECTED[name]


# -- keys ----------
def test_a_key_with_a_stray_newline_is_trimmed(monkeypatch):
    monkeypatch.setenv("OCH_T_KEY", "sk-test-value\n")
    assert models.key_from_env("OCH_T_KEY") == "sk-test-value"


def test_a_key_with_a_control_character_inside_is_refused_without_printing_it(monkeypatch):
    monkeypatch.setenv("OCH_T_KEY", "sk-test\r\nX-Injected: SECRETVALUE")
    with pytest.raises(ModelError) as e:
        models.key_from_env("OCH_T_KEY")
    assert "SECRETVALUE" not in str(e.value) and "OCH_T_KEY" in str(e.value)
    with pytest.raises(ModelError) as e2:
        Client(role("coder_c"), key="abc\ndef SECRETVALUE")
    assert "SECRETVALUE" not in str(e2.value)


def test_batches_read_a_key_listed_under_several_names(monkeypatch, tmp_path):
    # ref_a lists two names; the quotes assume the full panel goes through the batch endpoint.
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("OCH_ANTHROPIC_API_KEY", "k2")
    seen = []

    def http_fn(method, url, headers, body=None):
        seen.append(headers.get("x-api-key"))
        return 200, json.dumps({"id": "b1", "processing_status": "in_progress"}).encode()

    B.submit(
        [{"item_id": "i1", "text": "x"}],
        cfg=role("ref_a"),
        system="s",
        fmt=lambda n, it: "u",
        per_request=1,
        work=tmp_path,
        tag={"run": "t"},
        http_fn=http_fn,
    )
    assert seen and set(seen) == {"k2"}


# -- what reaches the report ----------
def test_reply_text_never_reaches_the_report_or_the_failed_file(tmp_path, monkeypatch):
    quote = "Mayor Zbigniew Quartermaine resigned after the audit"

    def behave(api, e, b):
        if api == "messages" and e == "high":
            return 200, _reply(api, f"The article says {quote}."), {}
        if api == "messages" and e == "xhigh":
            text = json.dumps({"about_city": "mainly", "category": quote, "tone": "negative"})
            return 200, _reply(api, text), {}
        return None

    _folder(tmp_path, monkeypatch, behave=behave)
    RP.step_panel_trial(_args())
    assert len(R.read_jsonl(RP.FAILED)) == 12
    assert "Quartermaine" not in RP.FAILED.read_text("utf-8")
    report = _quiet_report(tmp_path, monkeypatch)
    assert "Quartermaine" not in report
    # Nor the article itself (the fake pages' text is "text <item id>").
    assert not any(f"text {r['item_id']}" in report for r in R.read_jsonl(RP.ITEMS))


def test_a_booking_that_cannot_be_written_stops_the_run_instead_of_hanging(tmp_path, monkeypatch):
    # Nothing is sent without its booking; the reservation it held must not keep the other
    # requests waiting.
    sent = _folder(tmp_path, monkeypatch)
    monkeypatch.setattr(RP, "SPEND", tmp_path / "missing" / "trial_spend.jsonl")
    out: dict = {}

    def go():
        try:
            RP.step_panel_trial(_args(role="ref_b"))
        except OSError as e:
            out["error"] = type(e).__name__

    th = threading.Thread(target=go, daemon=True)
    th.start()
    th.join(30)
    assert not th.is_alive(), "panel-trial hung"
    assert out.get("error") == "FileNotFoundError" and sent == []
