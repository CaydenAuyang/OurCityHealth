"""Break pass on the panel prep (PR 75): each test failed on 53f995e1 before its fix.

No network, no model call, no bucket: lines live in memory or in a fake bucket, models answer
through a fake transport.
"""

from __future__ import annotations

import concurrent.futures as cf
import json
import threading
import time

import pytest

from och_pipeline import config
from och_pipeline.news import batches as B
from och_pipeline.news import ledger as L
from och_pipeline.news import panel as P
from och_pipeline.news import run_panel as RP
from och_pipeline.news import store as S
from och_pipeline.news import tiebreak as T

from .test_news_panel import MemoryStore, _args, _folder
from .test_news_store import FakeBucket


# -- the spending line under crashes and copies ----------
@pytest.mark.parametrize(
    "journal",
    [
        [],  # the journal was deleted (rm work/news/panel/*.jsonl keeps .folder_id)
        # an older copy, put back by `news sync --pull` after the local one was lost
        [{"id": "b1", "state": "sent", "lease": "dead", "usd": 0.2}],
    ],
)
def test_a_dead_lease_stays_counted_at_its_block_when_the_journal_does_not_know_it(journal):
    store = MemoryStore()
    line = L.SharedLine(store, "pilot", 3.0, "folder-1")
    assert line.grow("dead", 2.5)
    RP.close_dead_leases(line, journal)
    # The run may have spent all of its block before it died; the line must not forget it.
    assert L.committed(store.doc) >= 2.5 - 1e-9
    assert not L.SharedLine(store, "pilot", 3.0, "folder-2").grow("other", 0.6)


def test_a_copied_folder_cannot_free_a_live_runs_block():
    """Two work folders with one id (a copied folder keeps its hidden .folder_id). The second
    run's clean-up must not hand the first run's block to anyone while the first run can
    still spend inside it."""
    store = MemoryStore()
    live = L.SharedLine(store, "pilot", 3.0, "same-id")
    budget = P.SharedBudget(live, "live", step_usd=1.0)
    for _ in range(2):
        assert budget.reserve(0.9)
        budget.settle(0.9, 0.9)
    assert budget.leased == pytest.approx(2.0)
    copy = L.SharedLine(store, "pilot", 3.0, "same-id")
    RP.close_dead_leases(copy, [])  # its own journal has none of the live run's rows
    room = 3.0 - budget.leased  # what is left once the live run's block is counted
    assert not copy.grow("copy", room + 0.01)


def test_a_write_that_landed_but_reported_a_conflict_does_not_grant_twice():
    """The storage library retries a write whose reply was lost; the retry then fails its
    precondition because the first try landed. The line must not apply the change again."""
    store = MemoryStore()
    real = store.write
    calls = {"n": 0}

    def landed_then_412(doc, version):
        calls["n"] += 1
        ok = real(doc, version)
        return ok if calls["n"] > 1 else False  # first write landed, reply says conflict

    store.write = landed_then_412
    line = L.SharedLine(store, "pilot", 5.0, "f1", sleep=lambda s: None)
    assert line.grow("l1", 1.0)
    assert L.committed(store.doc) == pytest.approx(1.0)


def test_the_line_records_at_least_what_the_run_may_spend():
    """Rounding the block to six decimals on the line must never leave the run able to spend a
    fraction more than the line holds."""
    store = MemoryStore()
    line = L.SharedLine(store, "pilot", 2.0, "f1")
    budget = P.SharedBudget(line, "l1", step_usd=1 / 3)
    assert budget.reserve(0.1)
    lease = next(x for x in store.doc["leases"] if x["id"] == "l1")
    assert lease["usd"] >= budget.leased


def test_news_sync_never_carries_a_spending_line(tmp_path):
    """The line lives under the sync's own prefix (work/news/spend/). A local copy pushed by
    `news sync --push` would put an old state of the line back and forget every block taken
    since."""
    assert not S.is_work("spend/pilot.json")
    root, b = tmp_path / "work", FakeBucket()
    (root / "spend").mkdir(parents=True)
    (root / "spend" / "pilot.json").write_text('{"line": "pilot", "leases": []}')
    (root / "labels.jsonl").write_text("a\n")
    b.data["work/news/spend/pilot.json"] = b'{"live": true}'
    b.gen["work/news/spend/pilot.json"] = 7
    S.push("b", "work/news", root, bucket=b)
    assert b.data["work/news/spend/pilot.json"] == b'{"live": true}'


def test_bucket_store_swaps_only_from_the_version_it_read():
    b = FakeBucket()
    st = L.BucketStore(b, "work/news/spend/pilot.json")
    assert st.read() == (None, 0)
    assert st.write({"a": 1}, 0)
    doc, v = st.read()
    assert doc == {"a": 1} and v > 0
    assert not st.write({"a": 2}, 0)  # someone created it first
    assert st.write({"a": 2}, v)
    assert not st.write({"a": 3}, v)  # someone wrote since
    assert st.read()[0] == {"a": 2}


def test_a_run_stopped_halfway_sends_no_queued_request(tmp_path, monkeypatch):
    """Ctrl-C (or any error) in the main loop: requests not yet started must not be sent,
    the ones already sent are booked, and the lease is closed."""
    # A real request is on the wire for seconds; the stand-in answers at once. Left like that,
    # the one worker can send every queued request in the moment between the first answer and
    # the stop, and how many it sends is up to the scheduler (three on one CI run, where this
    # test allowed two). So each request after the first stays "on the wire" until the run has
    # begun to stop, and the main loop is held up long enough for the worker to get there.
    stopping = threading.Event()
    asked, late = [], []

    def on_the_wire(api, effort, body):
        asked.append(api)
        if len(asked) > 1 and not stopping.wait(20):
            late.append(api)

    sent = _folder(tmp_path, monkeypatch, behave=on_the_wire)
    real_cfg = RP.trial_cfg
    monkeypatch.setattr(RP, "trial_cfg", lambda: {**real_cfg(), "workers": 1})
    real_ac = cf.as_completed

    def interrupted(fs, *a, **kw):
        it = real_ac(fs, *a, **kw)
        yield next(it)
        time.sleep(0.05)
        raise KeyboardInterrupt

    monkeypatch.setattr(RP.cf, "as_completed", interrupted)
    # The run sets its stop flag and then shuts the pool down: by then nothing new may be sent.
    real_shutdown = cf.ThreadPoolExecutor.shutdown

    def shutdown(self, *a, **kw):
        stopping.set()
        return real_shutdown(self, *a, **kw)

    monkeypatch.setattr(cf.ThreadPoolExecutor, "shutdown", shutdown)
    before = set(threading.enumerate())
    with pytest.raises(KeyboardInterrupt):
        RP.step_panel_trial(_args(role="ref_c"))
    # The run shuts its pool down before the error leaves it. A pool left open sends every queued
    # request later, after this test has looked (break pass on this test, 2026-12-14: with the
    # stop path cut down to a bare `raise` the test passed, and its worker waited 20 s). Whatever
    # happened, anything still "on the wire" is let go and the workers are waited for, so the
    # count below is final.
    shut = stopping.is_set()
    stopping.set()
    assert shut, "the run left without shutting its pool down"
    for worker in set(threading.enumerate()) - before:
        worker.join(10)
    assert not late
    # The first, and the one already on the wire when the run stopped. No third.
    assert 1 <= len(sent) <= 2
    store = RP._line_store("x")
    assert all(x["spent"] is not None for x in store.doc["leases"])


# -- the tie-break design ----------
def test_an_item_both_models_failed_on_triggers():
    """No row at all from either model (both failed): the full panel would ask the third, so
    the design must too, and the item must not land among the audit's 'others'."""
    first = {"x": {"about_city": "mainly", "category": "a", "tone": "x"}}
    second = {"x": {"about_city": "mainly", "category": "a", "tone": "x"}}
    got = T.triggered(first, second, ["about_city", "category", "tone"], items=["x", "y"])
    assert got == {"y"}


def test_check_design_needs_the_bootstrap_within_groups():
    """The spec first said strata of group x triggered or audited. An item triggers when the
    first two models disagree, so that split fixes their disagreements in every draw."""
    spec = json.loads(json.dumps(config.load("news_spec")))
    T.check_design(spec)
    for bad in (None, "group x triggered or audited"):
        spec["tie_break"]["bootstrap"]["strata"] = bad
        with pytest.raises(ValueError, match="strata"):
            T.check_design(spec)


def _case(rng, n_groups=2, n=150):
    labels = ["mainly", "partly", "not"]
    ans, of, groups = {}, {}, {}
    for g in range(n_groups):
        for _k in range(n):
            i = f"g{g}-{rng.getrandbits(40):010x}"
            truth = rng.choices(labels, [0.6, 0.25, 0.15])[0]
            ans[i] = {
                r: (truth if rng.random() > e else rng.choice([x for x in labels if x != truth]))
                for r, e in (("f", 0.12), ("a", 0.15), ("g", 0.2))
            }
            of[i] = g
            groups.setdefault(g, []).append(i)
    trig = T.triggered(
        {i: {"x": a["f"]} for i, a in ans.items()},
        {i: {"x": a["a"]} for i, a in ans.items()},
        ["x"],
    )
    d = T.audit(groups, trig, rate=0.1, min_reads=50, seed=f"s{rng.random()}")
    return ans, of, trig, d


def test_the_bootstrap_lets_the_number_of_disagreements_vary(monkeypatch):
    import random

    ans, of, trig, d = _case(random.Random(3))
    seen = []
    real = T._stats

    def spy(answers, roles, ids, *a):
        seen.append(sum(1 for x in ids if x in trig))
        return real(answers, roles, ids, *a)

    monkeypatch.setattr(T, "_stats", spy)
    T.agreement(ans, ["f", "a", "g"], read=d["read"], chance=d["chance"], groups=of, draws=50)
    assert len(set(seen[1:])) > 5  # draws, after the point estimate


@pytest.mark.slow
def test_the_intervals_hold_the_true_agreement_about_as_often_as_they_say():
    """Coverage on simulated samples against figures from a large sample of the same models.
    Split by triggered, the first pair's 95% interval held its kappa about half the time."""
    import random

    from och_pipeline.news import reference as RF

    rng = random.Random(5)
    big, _, _, _ = _case(rng, n_groups=20, n=2000)
    ids = list(big)
    true = {
        "f|a": RF.cohen_kappa([big[i]["f"] for i in ids], [big[i]["a"] for i in ids])[0],
        "f|g": RF.cohen_kappa([big[i]["f"] for i in ids], [big[i]["g"] for i in ids])[0],
        "alpha": RF.krippendorff_alpha([[big[i][r] for r in "fag"] for i in ids]),
    }
    reps, hit = 60, {k: 0 for k in true}
    for rep in range(reps):
        ans, of, trig, d = _case(rng)
        out = T.agreement(
            ans,
            ["f", "a", "g"],
            read=d["read"],
            chance=d["chance"],
            groups=of,
            draws=200,
            seed=f"b{rep}",
        )
        got = {
            "f|a": out["pairs"]["f|a"]["interval"],
            "f|g": out["pairs"]["f|g"]["interval"],
            "alpha": out["alpha"]["interval"],
        }
        for k, iv in got.items():
            hit[k] += bool(iv and iv[0] <= true[k] <= iv[1])
    for k in true:
        assert hit[k] / reps >= 0.85, (k, hit[k] / reps)


def test_check_design_holds_the_bootstrap_to_the_reference_interval_level():
    spec = json.loads(json.dumps(config.load("news_spec")))
    spec["tie_break"]["bootstrap"]["level"] = 0.90
    with pytest.raises(ValueError, match="bootstrap"):
        T.check_design(spec)
    spec["tie_break"]["bootstrap"]["level"] = spec["interval"]["level"]
    spec["tie_break"]["bootstrap"]["draws"] = 0
    with pytest.raises(ValueError, match="bootstrap"):
        T.check_design(spec)


# -- the batch path sends the key only to the API's own host, over https ----------
def _cfg(endpoint="https://api.example.test/v1/batches"):
    return {
        "model": "m",
        "max_output_tokens": 10,
        "role": "ref_a",
        "batch_endpoint": endpoint,
        "price_per_mtok": {"input": 1, "output": 1},
    }


def _state(work, bid="b1"):
    work.mkdir(parents=True, exist_ok=True)
    (work / f"batch_{bid}.json").write_text(
        json.dumps({"id": bid, "owners": {"r": ["a"]}, "tag": {}, "collected": False})
    )


@pytest.mark.parametrize(
    "results_url",
    ["https://elsewhere.test/r", "http://api.example.test/r", "https://api.example.test:8443/r"],
)
def test_collect_sends_the_key_only_to_the_batch_hosts_https_address(tmp_path, results_url):
    _state(tmp_path)
    asked = []

    def http_fn(method, url, headers, body=None):
        asked.append(url)
        return 200, json.dumps({"processing_status": "ended", "results_url": results_url}).encode()

    with pytest.raises(B.ModelError, match="results"):
        B.collect(
            cfg=_cfg(),
            parse=lambda x: (1, {}),
            work=tmp_path,
            out=tmp_path / "o",
            http_fn=http_fn,
            key="k",
        )
    assert results_url not in asked


def test_the_batch_endpoint_must_be_https(tmp_path):
    def http_fn(method, url, headers, body=None):
        raise AssertionError("nothing may be sent")

    with pytest.raises(B.ModelError, match="https"):
        B.submit(
            [{"item_id": "a"}],
            cfg=_cfg("http://api.example.test/v1/batches"),
            system="s",
            fmt=lambda n, r: "x",
            per_request=1,
            work=tmp_path,
            tag={},
            http_fn=http_fn,
            key="k",
        )
    _state(tmp_path)
    with pytest.raises(B.ModelError, match="https"):
        B.collect(
            cfg=_cfg("http://api.example.test/v1/batches"),
            parse=lambda x: (1, {}),
            work=tmp_path,
            out=tmp_path / "o",
            http_fn=http_fn,
            key="k",
        )


def test_a_batch_id_from_the_api_never_becomes_a_path_outside_the_work_folder(tmp_path):
    def http_fn(method, url, headers, body=None):
        return 200, json.dumps({"id": "../../escape", "processing_status": "x"}).encode()

    work = tmp_path / "a" / "b" / "work"
    with pytest.raises(B.ModelError, match="batch id"):
        B.submit(
            [{"item_id": "a"}],
            cfg=_cfg(),
            system="s",
            fmt=lambda n, r: "x",
            per_request=1,
            work=work,
            tag={},
            http_fn=http_fn,
            key="k",
        )
    assert not list(tmp_path.rglob("*escape*"))
