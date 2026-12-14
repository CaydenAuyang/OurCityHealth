"""Break pass on the Jev tuning (PR 76, 2026-12-14): the tuning's labeler on the pilot's money
rules, its own folder and $2 cap, the report steps. Made-up folders, a stand-in provider, no
network. The tests marked "failed on the code as proposed" are the bugs this pass found; the
rest pin behaviour the refactor of ``run_jev._label`` into ``LabelPlan`` must keep."""

from __future__ import annotations

import csv
import fcntl
import json
import threading
import types

import pytest

from och_pipeline import config
from och_pipeline.news import jev_tune as T
from och_pipeline.news import models, run_jev, run_jev_tune
from och_pipeline.news import run as R

NEWS = config.load("news")
J = NEWS["jev_pilot"]
TUNE = NEWS["jev_tuning"]
NAMES = T.check_tuned_options(TUNE["options"])


def _jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def _item(i, coders=("economy", "economy", "economy")):
    return {
        "item_id": f"t{i:03d}",
        "city": "lviv",
        "city_name": "Lviv",
        "outlet": "o1",
        "outlet_name": "Outlet",
        "lang": "ukr",
        "lang_group": "ukr",
        "category": coders[0],
        "page_title": f"Headline number {i}",
        "summary": "",
        "opening": "word " * 80,
        **{f"coder_{c}_category": lab for c, lab in zip("abc", coders, strict=True)},
        **{f"coder_{c}_about_city": "yes" for c in "abc"},
    }


@pytest.fixture
def tune(tmp_path, monkeypatch):
    """A made-up pilot folder with ``n`` readable coded items and an empty tuning folder
    beside it; the report files and the cost log point into ``tmp_path``."""
    jev_dir = tmp_path / "jev"
    monkeypatch.setattr(run_jev, "JEV_DIR", jev_dir)
    monkeypatch.setattr(run_jev_tune, "TUNE_DIR", jev_dir / "tune")
    docs = tmp_path / "docs"
    docs.mkdir()
    monkeypatch.setattr(run_jev_tune, "REPORT", docs / "jev_tuning.json")
    monkeypatch.setattr(run_jev_tune, "READING", docs / "jev_tuning_reading.csv")
    monkeypatch.setattr(run_jev_tune, "PAGE", docs / "JEV_TUNING.md")
    log = tmp_path / "model_costs.csv"
    monkeypatch.setattr(run_jev, "COST_LOG", log, raising=False)
    logged = []
    monkeypatch.setattr(R, "_log_model_cost", lambda *a: logged.append(a))

    def make(n=40, coders=("economy", "economy", "economy")):
        items = [_item(i, coders) for i in range(n)]
        _jsonl(jev_dir / "items_A.jsonl", items)
        _jsonl(jev_dir / "items_B.jsonl", items)
        _jsonl(
            jev_dir / "pages_full.jsonl",
            [
                {
                    "item_id": x["item_id"],
                    "title": x["page_title"],
                    "summary": "",
                    "opening": "full text word " * 200,
                    "source": "live",
                }
                for x in items
            ],
        )
        return items

    return types.SimpleNamespace(
        make=make, dir=jev_dir, tune=jev_dir / "tune", docs=docs, log=log, logged=logged
    )


def _answers(city="Lviv", label="housing", conf=0.9):
    return {
        "category": {
            "type": "choice",
            "choice": NAMES[label],
            "confidence": conf,
            "probabilities": {NAMES[label]: conf},
        },
        "tone": {"type": "choice", "choice": J["tones"]["negative"], "confidence": 1.0},
        "about_city": {
            "type": "choice",
            "choice": f"mainly about {city}",
            "confidence": 1.0,
        },
    }


def _provider(monkeypatch, *, tokens=None, out_tokens=70, price_in=None, price_out=0.0):
    """Stand in for the provider. Returns the list of request bodies sent. Prices are dollars
    per million tokens, for both the estimate and the client."""
    sent, lock = [], threading.Lock()

    def transport(url, headers, body, timeout):
        with lock:
            sent.append(body)
        n = len(json.dumps(body)) // 4 if tokens is None else tokens
        return (
            200,
            {
                "model": "jev-1.14.0",
                "answers": _answers(body["state"]["city"]),
                "usage": {"input_tokens": n, "output_tokens": out_tokens},
            },
            {},
        )

    real_client, real_role = models.Client, models.role

    def priced(name):
        r = real_role(name)
        if price_in is not None:
            r["price_per_mtok"] = {"input": price_in, "output": price_out}
        return r

    monkeypatch.setattr(models, "role", priced)
    monkeypatch.setattr(
        models,
        "Client",
        lambda cfg, **kw: real_client(cfg, transport=transport, key="k", sleep=lambda s: None),
    )
    return sent


def _tune_label(approved=2.0):
    run_jev_tune.step_jev_tune_label(types.SimpleNamespace(approved_usd=approved))


def _runs(approved=2.0, times=4):
    for _ in range(times):
        try:
            _tune_label(approved)
        except SystemExit:
            pass


# -- what the refactor must keep (these pass on the code as proposed) ------------------------
def test_the_tuning_cap_is_one_budget_for_every_tuning_run(tune, monkeypatch):
    tune.make(n=120 // len(TUNE["arms"]))
    # The provider counts over three times the tokens the estimate expects: the estimate
    # (about $1.70 for 120 requests over all arms) fits under $2 and the bill (about $5.80)
    # would not.
    sent = _provider(monkeypatch, tokens=8000, price_in=6.0)
    _runs(approved=50.0)
    assert sent  # it did send, so the cap is what stopped it
    assert len(sent) * 8000 / 1e6 * 6.0 <= TUNE["cap_usd"]


def test_the_tuning_and_the_pilot_keep_separate_spend_files(tune, monkeypatch):
    tune.make(n=10)
    _jsonl(tune.dir / "spend.jsonl", [{"usd": 1.5}])  # the pilot's own spend
    _provider(monkeypatch, price_in=1.0)
    _tune_label()
    assert run_jev._rows(tune.dir / "spend.jsonl") == [{"usd": 1.5}]
    assert run_jev._rows(tune.tune / "spend.jsonl")
    # the pilot's figure does not take in the tuning's answers, nor the tuning the pilot's
    assert run_jev.spent_so_far(1.0, 0.0) == pytest.approx(1.5)
    tuned = run_jev.spent_so_far(1.0, 0.0, tune.tune, tuple(TUNE["arms"]))
    assert 0 < tuned < 1.5


def test_two_tuning_runs_at_once_are_refused(tune, monkeypatch):
    tune.make(n=5)
    sent = _provider(monkeypatch)
    tune.dir.mkdir(parents=True, exist_ok=True)
    with (tune.dir / run_jev_tune.TUNE_LOCK).open("w") as other:
        fcntl.flock(other, fcntl.LOCK_EX)
        with pytest.raises(SystemExit, match="already running"):
            _tune_label()
    assert sent == []


@pytest.mark.parametrize("amount", [None, float("nan"), float("inf"), 0.0, -3.0, True])
def test_the_tuning_sends_nothing_without_a_positive_approved_amount(tune, monkeypatch, amount):
    tune.make(n=5)
    sent = _provider(monkeypatch)
    with pytest.raises(SystemExit, match="approved"):
        _tune_label(amount)
    assert sent == []


def test_the_tuning_estimate_sends_nothing(tune, monkeypatch, capsys):
    tune.make(n=5)
    sent = _provider(monkeypatch)
    run_jev_tune.step_jev_tune_estimate(types.SimpleNamespace())
    assert sent == []
    assert json.loads(capsys.readouterr().out)["cap_usd"] == TUNE["cap_usd"]


# -- bugs found (each failed on the code as proposed) ----------------------------------------
def _log_rows(path, rows):
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(
            [
                "when_utc",
                "job",
                "tag",
                "role",
                "model",
                "items",
                "requests",
                "input_tokens",
                "output_tokens",
                "usd",
            ]
        )
        for job, tag, usd in rows:
            w.writerow(["2026-12-14T00:00:00Z", job, tag, "jev", "jev-1.14.0", 1, 1, 1, 1, usd])


def test_the_committed_cost_log_holds_the_cap_when_the_tuning_folder_is_lost(tune, monkeypatch):
    # A session whose sync did not bring work/news/jev/tune (or a folder tidied up) has no
    # spend file and no answers there. The money was spent all the same, and the committed
    # cost log says so: the next run must stay inside what is left of the $2.
    tune.make(n=50)
    _log_rows(tune.log, [("jev_pilot", "tuning", 1.90), ("jev_pilot", "pilot", 2.79)])
    # About $0.96 estimated for the 100 requests: inside $2, not inside the $0.10 left.
    sent = _provider(monkeypatch, price_in=4.0)
    _runs(approved=2.0, times=2)
    billed = sum(len(json.dumps(b)) // 4 for b in sent) / 1e6 * 4.0
    assert billed <= 2.0 - 1.90 + 1e-9


def test_the_pilot_cap_also_reads_the_cost_log(tune, monkeypatch):
    # The same floor for the pilot: its rows in the log are the pilot's spend.
    tune.make(n=5)
    _log_rows(tune.log, [("jev_pilot", "pilot", 2.79), ("jev_pilot", "tuning", 0.80)])
    assert run_jev.spent_so_far(1.0, 0.0, task="pilot") == pytest.approx(2.79)
    assert run_jev.spent_so_far(1.0, 0.0, tune.tune, ("T1",), task="tuning") == pytest.approx(0.80)


def test_a_reply_with_more_output_than_booked_cannot_carry_a_run_past_the_cap(tune, monkeypatch):
    # The batch was booked at 200 output tokens a request; the pilot's replies averaged 266
    # and the tuning's 238. Output is free on this role today; at any output price the
    # booking must cover what replies are seen to use.
    tune.make(n=100)
    sent = _provider(monkeypatch, tokens=10, out_tokens=600, price_in=0.0, price_out=100.0)
    _runs(approved=2.0, times=3)
    billed = len(sent) * 600 / 1e6 * 100.0
    assert billed <= TUNE["cap_usd"] + 1e-9


class _PastTheCheck(Exception):
    """Raised where the report goes on after its check of what was answered."""


def _report_ready(tune, monkeypatch, n=3):
    items = tune.make(n=n)
    _jsonl(tune.dir / "answers_B.jsonl", [{"item_id": x["item_id"]} for x in items])
    (tune.docs / "jev_tuning.json").write_text(
        json.dumps({"diagnosis": {"reading_draw": {"item_ids": []}}}), encoding="utf-8"
    )

    def labeled(*a, **k):
        raise _PastTheCheck

    monkeypatch.setattr(R, "_labeled", labeled)
    return items


def test_the_report_does_not_wait_for_an_answer_the_labeler_will_never_ask_again(tune, monkeypatch):
    # An unusable reply is paid once and set aside (failed_*.jsonl); jev-tune-label then says
    # "nothing left to label". The report must not keep asking for it.
    items = _report_ready(tune, monkeypatch)
    ids = [x["item_id"] for x in items]
    _jsonl(tune.tune / "answers_T1.jsonl", [{"item_id": i} for i in ids[:-1]])
    _jsonl(tune.tune / "failed_T1.jsonl", [{"item_id": ids[-1], "error": "x"}])
    for arm in set(TUNE["arms"]) - {"T1"}:
        _jsonl(tune.tune / f"answers_{arm}.jsonl", [{"item_id": i} for i in ids])
    with pytest.raises(_PastTheCheck):
        run_jev_tune.step_jev_tune_report(types.SimpleNamespace())


def test_the_report_still_waits_for_an_item_never_asked(tune, monkeypatch):
    items = _report_ready(tune, monkeypatch)
    ids = [x["item_id"] for x in items]
    _jsonl(tune.tune / "answers_T1.jsonl", [{"item_id": i} for i in ids[:-1]])
    for arm in set(TUNE["arms"]) - {"T1"}:
        _jsonl(tune.tune / f"answers_{arm}.jsonl", [{"item_id": i} for i in ids])
    with pytest.raises(SystemExit, match="not answered"):
        run_jev_tune.step_jev_tune_report(types.SimpleNamespace())


@pytest.mark.parametrize(
    "arms",
    [
        {"T1": {"words": 0}},
        {"T1": {"words": -5}},
        {"T1": {"words": 2.5}},
        {"T1": {}},
        {"B": {"words": 1000}},  # the report's name for the pilot's own run
        {},
    ],
)
def test_a_wrong_arm_setting_sends_nothing(tune, monkeypatch, arms):
    # words: 0 would send every article with an empty text and still pay for it; an arm
    # called B would be compared with itself in the report.
    tune.make(n=5)
    sent = _provider(monkeypatch)
    monkeypatch.setattr(run_jev_tune, "_tcfg", lambda: {**TUNE, "arms": arms})
    with pytest.raises((SystemExit, ValueError), match="arms"):
        _tune_label()
    assert sent == []


def _diagnose_ready(tune, n=6):
    items = tune.make(n=n)
    _jsonl(
        tune.dir / "answers_B.jsonl",
        [
            {"item_id": x["item_id"], "category": "not_civic", "category_confidence": 0.9}
            for x in items
        ],
    )
    return items


def _reading(path, rows):
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=run_jev_tune.READING_FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow(r)


def _verdict(item_id, coders="economy", jev="not_civic"):
    return {
        "item_id": item_id,
        "city": "lviv",
        "lang_group": "ukr",
        "coders": coders,
        "jev": jev,
        "verdict": "coders right",
        "full_text_differs": "false",
        "note": "n",
    }


def test_a_verdict_typed_twice_is_refused_not_counted_twice(tune, monkeypatch):
    items = _diagnose_ready(tune)
    rows = [_verdict(x["item_id"]) for x in items]
    _reading(tune.docs / "jev_tuning_reading.csv", [*rows, rows[0]])
    with pytest.raises(SystemExit, match="twice"):
        run_jev_tune.step_jev_diagnose(types.SimpleNamespace())
    assert not (tune.docs / "jev_tuning.json").exists()


def test_a_verdict_whose_labels_are_not_the_drawn_pair_is_refused(tune, monkeypatch):
    items = _diagnose_ready(tune)
    rows = [_verdict(x["item_id"]) for x in items]
    rows[2] = _verdict(items[2]["item_id"], coders="housing")
    _reading(tune.docs / "jev_tuning_reading.csv", rows)
    with pytest.raises(SystemExit, match="labels"):
        run_jev_tune.step_jev_diagnose(types.SimpleNamespace())
    assert not (tune.docs / "jev_tuning.json").exists()


def test_the_diagnosis_counts_a_clean_reading(tune, monkeypatch):
    items = _diagnose_ready(tune)
    _reading(tune.docs / "jev_tuning_reading.csv", [_verdict(x["item_id"]) for x in items])
    run_jev_tune.step_jev_diagnose(types.SimpleNamespace())
    rep = json.loads((tune.docs / "jev_tuning.json").read_text(encoding="utf-8"))
    assert rep["diagnosis"]["reading"]["items"] == len(items)


# -- round 2 (tuned set v2, arm T4) -------------------------------------------------------------
def test_each_arm_is_asked_with_its_own_option_set(tune, monkeypatch):
    tune.make(n=3)
    sent = _provider(monkeypatch, price_in=1.0)
    _tune_label()
    sets = run_jev_tune.option_sets(TUNE)
    by_arm = {}
    for arm, s in run_jev_tune.arm_sets(TUNE).items():
        by_arm[arm] = sets[s]["governance"]["covers"]
    texts = [json.dumps(b["questions"], ensure_ascii=False) for b in sent]
    for arm, covers in by_arm.items():
        n = sum(covers in t for t in texts)
        same = sum(c == covers for c in by_arm.values())
        assert n == 3 * same, arm
    # v2 really differs from v1 where the round 2 rule says it does, and nowhere else
    v1, v2 = sets["v1"], sets["v2"]
    assert {k for k in v1 if v1[k] != v2[k]} == set(TUNE["options_v2"])
    assert "abroad" in v2["governance"]["covers"]
    assert "inflation as an economic statistic" not in v2["cost_of_living"]["not_for"]
    assert "foreign affairs" not in v2["not_civic"]["covers"]


def test_answers_are_parsed_with_the_set_they_were_asked_with(tune, monkeypatch):
    tune.make(n=2)
    _provider(monkeypatch, price_in=1.0)
    _tune_label()
    for arm in TUNE["arms"]:
        rows = run_jev._rows(tune.tune / f"answers_{arm}.jsonl")
        assert [r["category"] for r in rows] == ["housing", "housing"], arm
        assert not run_jev._rows(tune.tune / f"failed_{arm}.jsonl")


@pytest.mark.parametrize(
    "change",
    [
        {"arms": {**TUNE["arms"], "T4": {"words": 300, "set": "v3"}}},
        {"options_v2": {"culture": {"name": "x", "covers": "y", "not_for": "z"}}},
        {"options_v2": {"economy": {"name": "", "covers": "y", "not_for": "z"}}},
        {"options_v2": ["economy"]},
    ],
)
def test_a_wrong_option_set_sends_nothing(tune, monkeypatch, change):
    tune.make(n=3)
    sent = _provider(monkeypatch)
    monkeypatch.setattr(run_jev_tune, "_tcfg", lambda: {**TUNE, **change})
    with pytest.raises((SystemExit, ValueError)):
        _tune_label()
    assert sent == []


def test_t3_wins_an_exact_tie_with_t4():
    cities = {"x": {n: {"passes_kappa": True} for n in run_jev_tune.RUNS}}
    table = {n: {"agreement": 0.8} for n in run_jev_tune.RUNS}
    assert T.best_run(cities, table, run_jev_tune.RUNS, run_jev_tune.RUNS) == "T3"


def test_the_reading_check_counts_the_label_judged_right():
    verdicts = [
        {"item_id": "a", "coders": "economy", "jev": "governance", "verdict": "coders right"},
        {"item_id": "b", "coders": "economy", "jev": "governance", "verdict": "jev right"},
        {"item_id": "c", "coders": "economy", "jev": "not_civic", "verdict": "both defensible"},
        {"item_id": "d", "coders": "housing", "jev": "economy", "verdict": "coders right"},
    ]
    runs = {
        "X": {
            "a": {"category": "economy"},
            "b": {"category": "economy"},
            "c": {"category": "culture"},  # cut to other_civic: neither label
        },
    }
    got = T.reading_check(verdicts, runs)["X"]
    assert got["right"] == 1
    assert got["by_verdict"] == {"jev right": 0, "coders right": 1, "both defensible": 0}
    assert got["unanswered"] == 1
