"""Prep for a panel run under the tie-break design (Cayden, 2026-12-13 5:51 PM ET): the
design's trigger and audit, weighted agreement with stratified bootstrap intervals, the
spending line shared across machines, effort on the batch path, Gemini's output limit.

No network, no model call, no bucket: the line's object lives in memory here.
"""

from __future__ import annotations

import copy
import json
import random
import threading
import types
import urllib.request

import pytest

from och_pipeline import config
from och_pipeline.news import batches as B
from och_pipeline.news import ledger as L
from och_pipeline.news import panel as P
from och_pipeline.news import reference as RF
from och_pipeline.news import run as R
from och_pipeline.news import run_panel as RP
from och_pipeline.news import tiebreak as T

from .test_news_panel import MemoryStore, _args, _folder

FIELDS = ("about_city", "category", "tone")
LABELS = {
    "about_city": ["mainly", "partly", "not"],
    "category": ["a", "b", "c"],
    "tone": ["x", "y"],
}


# -- the trigger and the identity of the reference ----------
def test_agreeing_usable_answers_do_not_trigger_and_anything_else_does():
    first = {
        1: {"about_city": "mainly", "category": "a", "tone": "x"},
        2: {"about_city": "mainly", "category": "a", "tone": "x"},
        3: {"about_city": "mainly", "category": "a", "tone": "x"},
        4: {"about_city": "mainly", "category": "a", "tone": "x"},
        5: {"about_city": "unclear", "category": "a", "tone": "x"},
        6: {"about_city": "mainly", "category": "zzz", "tone": "x"},
        7: None,
    }
    second = {
        1: {"about_city": "mainly", "category": "a", "tone": "x"},
        2: {"about_city": "mainly", "category": "b", "tone": "x"},
        3: {"about_city": "mainly", "category": "a", "tone": "y"},
        4: {"about_city": "mainly", "category": "a"},
        5: {"about_city": "unclear", "category": "a", "tone": "x"},
        6: {"about_city": "mainly", "category": "zzz", "tone": "x"},
        7: {"about_city": "mainly", "category": "a", "tone": "x"},
        8: {"about_city": "mainly", "category": "a", "tone": "x"},
    }
    got = T.triggered(first, second, FIELDS, LABELS)
    # 1 agrees on all three; 2 category, 3 tone, 4 a missing field, 5 both "unclear", 6 the
    # same made-up label, 7 and 8 a missing reply.
    assert got == {2, 3, 4, 5, 6, 7, 8}


def _full_and_design(answers, trigger_fields):
    """References with the third model on every item, and with it only on triggered items."""
    full = RF.reference(answers, ["f", "a", "g"], FIELDS, 2, LABELS)
    trig = T.triggered(
        {i: r["f"] for i, r in answers.items()},
        {i: r["a"] for i, r in answers.items()},
        trigger_fields,
        LABELS,
    )
    design = {i: dict(r, g=(r["g"] if i in trig else None)) for i, r in answers.items()}
    return full, RF.reference(design, ["f", "a", "g"], FIELDS, 2, LABELS)


def test_the_design_gives_the_full_panels_reference_on_every_item_and_field():
    """Every combination of answers, missing replies and an off-list label on a small label
    set: with all three fields as triggers, the reference is the full panel's every time."""
    vals = {
        "about_city": ["mainly", "not", None],
        "category": ["a", "b", "zzz"],
        "tone": ["x", "y"],
    }
    rng = random.Random(7)
    answers = {}
    for n in range(4000):
        answers[n] = {
            role: (None if rng.random() < 0.05 else {f: rng.choice(vals[f]) for f in FIELDS})
            for role in ("f", "a", "g")
        }
    full, design = _full_and_design(answers, FIELDS)
    assert design == full


def test_leaving_tone_out_of_the_trigger_changes_the_tone_reference():
    """Why trigger_fields must be every reference field: a tone split goes unclear where the
    third model would have broken it (the trial's item 0801bef36462 had this shape)."""
    answers = {
        1: {
            "f": {"about_city": "mainly", "category": "a", "tone": "x"},
            "a": {"about_city": "mainly", "category": "a", "tone": "y"},
            "g": {"about_city": "mainly", "category": "a", "tone": "x"},
        }
    }
    full, design = _full_and_design(answers, ("about_city", "category"))
    assert full[1]["tone"] == "x" and design[1]["tone"] == RF.UNCLEAR
    full, design = _full_and_design(answers, FIELDS)
    assert design == full


# -- the audit ----------
def _groups(sizes):
    return {g: [f"{g}-{i}" for i in range(n)] for g, n in sizes.items()}


@pytest.mark.parametrize(
    ("n", "t", "audited"),
    [
        (150, 15, 35),  # 10% of 135 is 14; raised to 50 reads
        (150, 0, 50),
        (150, 45, 11),  # 10.5 -> 11, already 56 reads
        (150, 60, 9),
        (150, 150, 0),
        (30, 5, 25),  # fewer than 50 items: all read
        (300, 30, 27),
    ],
)
def test_the_audit_takes_ten_percent_raised_to_fifty_reads(n, t, audited):
    groups = _groups({"g": n})
    trig = set(groups["g"][:t])
    out = T.audit(groups, trig, rate=0.10, min_reads=50, seed="s")
    assert out["groups"]["g"] == {
        "items": n,
        "triggered": t,
        "audited": audited,
        "read": t + audited,
    }
    assert len(out["audited"]) == audited and not out["audited"] & trig
    for i in groups["g"]:
        want = 1.0 if i in trig else (audited / (n - t) if n > t else None)
        if want is not None:
            assert out["chance"][i] == pytest.approx(want)
    assert out["read"] == trig | out["audited"]


def test_the_audit_order_is_fixed_by_the_seed_before_any_answer():
    """Whatever triggers, the audited items are the first non-triggered ones in the seed's
    order: no answer can move an item in it."""
    groups = _groups({"g": 200})
    order = sorted(groups["g"], key=lambda i: T.audit_rank(i, "s"))
    for k in (0, 10, 40):
        trig = set(order[5 : 5 + k])
        out = T.audit(groups, trig, rate=0.1, min_reads=50, seed="s")
        rest = [i for i in order if i not in trig]
        assert out["audited"] == set(rest[: out["groups"]["g"]["audited"]])
    other = T.audit(groups, set(), rate=0.1, min_reads=50, seed="another seed")
    assert other["audited"] != T.audit(groups, set(), rate=0.1, min_reads=50, seed="s")["audited"]


def test_audit_refuses_an_item_in_two_groups_and_a_rate_that_is_not_a_share():
    with pytest.raises(ValueError, match="two groups"):
        T.audit({"a": [1, 2], "b": [2, 3]}, set(), rate=0.1, min_reads=1, seed="s")
    for rate in (-0.1, 1.5, float("nan")):
        with pytest.raises(ValueError):
            T.audit({"a": [1]}, set(), rate=rate, min_reads=1, seed="s")
    with pytest.raises(ValueError):
        T.audit({"a": [1]}, set(), rate=0.1, min_reads=-1, seed="s")


def test_design_weights_are_pool_weight_over_chance_and_refuse_impossible_reads():
    w = T.design_weights([1, 2], {1: 1.0, 2: 0.25}, {1: 2.0, 2: 3.0})
    assert w == {1: 2.0, 2: 12.0}
    with pytest.raises(ValueError):
        T.design_weights([3], {3: 0.0})
    with pytest.raises(ValueError):
        T.design_weights([4], {})


def test_weighted_figures_from_the_audit_center_on_the_full_panels():
    """Over many audit seeds, the weighted all-agree share on the items the third model read
    averages to the share on every item: the weights undo the design's lean toward
    disagreements."""
    rng = random.Random(3)
    items = [f"i{n}" for n in range(300)]
    ans = {}
    for i in items:
        base = rng.choice("abc")
        ans[i] = {r: (base if rng.random() < 0.8 else rng.choice("abc")) for r in ("f", "a", "g")}
    units_all = [[ans[i][r] for r in ("f", "a", "g")] for i in items]
    truth, _ = T.all_agree_share(units_all)
    trig = {i for i in items if ans[i]["f"] != ans[i]["a"]}
    groups = {"g1": items[:150], "g2": items[150:]}
    est = []
    for s in range(400):
        out = T.audit(groups, trig, rate=0.1, min_reads=50, seed=f"seed{s}")
        read = sorted(out["read"])
        w = T.design_weights(read, out["chance"])
        v, _ = T.all_agree_share(
            [[ans[i][r] for r in ("f", "a", "g")] for i in read], [w[i] for i in read]
        )
        est.append(v)
    assert sum(est) / len(est) == pytest.approx(truth, abs=0.01)


# -- weighted alpha and the agreement report ----------
def test_weighted_alpha_with_equal_weights_is_the_unweighted_alpha():
    units = [["a", "a", "b"], ["b", "b", "b"], ["a", None, "a"], ["c", "a", "c"], ["b", "c", None]]
    plain = RF.krippendorff_alpha(units)
    assert RF.krippendorff_alpha(units, [3.0] * 5) == pytest.approx(plain)
    assert RF.krippendorff_alpha(units, [1.0] * 5) == pytest.approx(plain)


def test_a_unit_of_weight_zero_is_left_out_of_alpha():
    units = [["a", "a"], ["b", "b"], ["a", "b"], ["a", "a"]]
    assert RF.krippendorff_alpha(units, [1, 1, 0, 1]) == pytest.approx(
        RF.krippendorff_alpha([units[0], units[1], units[3]])
    )


def test_weights_move_alpha_toward_the_heavier_units():
    agree = [["a", "a", "a"], ["b", "b", "b"]] * 5
    split = [["a", "b", "a"], ["b", "a", "b"]] * 5
    up = RF.krippendorff_alpha(agree + split, [9.0] * 10 + [1.0] * 10)
    down = RF.krippendorff_alpha(agree + split, [1.0] * 10 + [9.0] * 10)
    assert up > RF.krippendorff_alpha(agree + split) > down
    with pytest.raises(ValueError):
        RF.krippendorff_alpha(agree, [1.0])
    with pytest.raises(ValueError):
        RF.krippendorff_alpha(agree, [-1.0] * 10)


def test_panel_agreement_now_weights_alpha_as_well_as_the_pairs():
    panel = {
        i: {"r1": {"f": v1}, "r2": {"f": v2}, "r3": {"f": v1}}
        for i, (v1, v2) in enumerate([("a", "a")] * 10 + [("a", "b")] * 10)
    }
    w = {i: (5.0 if i < 10 else 1.0) for i in range(20)}
    out = RF.panel_agreement(panel, ["r1", "r2", "r3"], "f", weights=w)
    units = [[panel[i][r]["f"] for r in ("r1", "r2", "r3")] for i in range(20)]
    assert out["alpha"] == pytest.approx(RF.krippendorff_alpha(units, [w[i] for i in range(20)]))
    assert out["alpha"] != pytest.approx(RF.krippendorff_alpha(units))


def _design_case(n_groups=2, n=150, seed=11):
    rng = random.Random(seed)
    ans, of, groups = {}, {}, {}
    for g in range(n_groups):
        ids = [f"g{g}-{k}" for k in range(n)]
        groups[g] = ids
        for i in ids:
            base = rng.choice("abcd")
            ans[i] = {
                r: (base if rng.random() < 0.85 else rng.choice("abcd")) for r in ("f", "a", "g")
            }
    trig = {i for i in ans if ans[i]["f"] != ans[i]["a"]}
    out = T.audit(groups, trig, rate=0.1, min_reads=50, seed="aud")
    for g, ids in groups.items():
        for i in ids:
            of[i] = g
    seen = {i: (dict(r) if i in out["read"] else {**r, "g": None}) for i, r in ans.items()}
    return seen, out, of


def test_the_agreement_report_uses_each_pairs_own_items_and_weights():
    seen, out, of = _design_case()
    rep = T.agreement(
        seen,
        ["f", "a", "g"],
        read=out["read"],
        chance=out["chance"],
        groups=of,
        draws=200,
        seed="b",
    )
    assert rep["items"] == 300 and rep["read"] == len(out["read"])
    assert rep["pairs"]["f|a"]["items"] == 300
    assert rep["pairs"]["f|g"]["items"] == rep["pairs"]["a|g"]["items"] == len(out["read"])
    # The pairs with the third model are weighted: fewer effective items than items.
    assert rep["pairs"]["f|g"]["kish_n"] < rep["pairs"]["f|g"]["items"]
    assert rep["pairs"]["f|a"]["kish_n"] == pytest.approx(300)
    w = T.design_weights(sorted(out["read"]), out["chance"])
    read = sorted(out["read"])
    k, _ = RF.cohen_kappa(
        [seen[i]["f"] for i in read], [seen[i]["g"] for i in read], [w[i] for i in read]
    )
    assert rep["pairs"]["f|g"]["kappa"] == pytest.approx(k)
    for key in ("f|a", "f|g", "a|g"):
        lo, hi = rep["pairs"][key]["interval"]
        assert lo <= rep["pairs"][key]["kappa"] <= hi
    lo, hi = rep["alpha"]["interval"]
    assert lo <= rep["alpha"]["value"] <= hi
    again = T.agreement(
        seen,
        ["f", "a", "g"],
        read=out["read"],
        chance=out["chance"],
        groups=of,
        draws=200,
        seed="b",
    )
    assert again == rep


def test_the_agreement_report_refuses_missing_groups_and_wrong_roles():
    seen, out, of = _design_case(n_groups=1)
    of.pop(next(iter(of)))
    with pytest.raises(ValueError, match="group"):
        T.agreement(
            seen, ["f", "a", "g"], read=out["read"], chance=out["chance"], groups=of, draws=10
        )
    with pytest.raises(ValueError):
        T.agreement(seen, ["f", "a"], read=out["read"], chance=out["chance"], groups=of, draws=10)


def test_kish_n():
    assert T.kish_n([1, 1, 1, 1]) == pytest.approx(4)
    assert T.kish_n([1, 1, 1, 9]) < 4
    assert T.kish_n([]) is None


# -- the committed design ----------
def test_the_committed_tie_break_design_keeps_its_rules():
    spec = config.load("news_spec")
    tb = T.check_design(spec)
    assert tb["trigger_fields"] == list(spec["reference"]["fields"])
    assert tb["audit"]["rate"] == 0.10 and tb["audit"]["min_reads_per_group"] == 50


@pytest.mark.parametrize(
    "change",
    [
        lambda tb: tb.update(trigger_fields=["about_city", "category"]),
        lambda tb: tb["audit"].update(min_reads_per_group=40),
        lambda tb: tb["audit"].update(rate=1.2),
        lambda tb: tb["audit"].update(seed=""),
        lambda tb: tb.update(tie_breaker={"ref_a": "xhigh"}),
        lambda tb: tb.update(always={"ref_a": "high", "ref_c": "turbo"}),
    ],
)
def test_check_design_refuses_a_config_that_breaks_a_rule(change):
    spec = copy.deepcopy(config.load("news_spec"))
    change(spec["tie_break"])
    with pytest.raises(ValueError):
        T.check_design(spec)


# -- the shared spending line ----------
def test_a_line_grants_blocks_up_to_its_cap_and_no_further():
    store = MemoryStore()
    line = L.SharedLine(store, "pilot", 10.0, "f1")
    assert line.grow("l1", 6.0) and line.grow("l1", 4.0)
    assert not line.grow("l1", 0.01)
    assert L.committed(store.doc) == pytest.approx(10.0)
    line.close("l1", 3.5)
    assert L.committed(store.doc) == pytest.approx(3.5)
    other = L.SharedLine(store, "pilot", 10.0, "f2")
    assert other.grow("l2", 6.5) and not other.grow("l2", 0.01)


def test_two_machines_never_take_more_than_the_cap_together():
    """Many threads on two folders grow leases at once against one object: the sum of what
    was granted never passes the cap, because every write names the version it read."""

    class Racy(MemoryStore):
        def __init__(self):
            super().__init__()
            self.lock = threading.Lock()

        def read(self):
            with self.lock:
                return super().read()

        def write(self, doc, version):
            with self.lock:
                return super().write(doc, version)

    store = Racy()
    granted = []
    glock = threading.Lock()

    def worker(folder, lease):
        line = L.SharedLine(store, "pilot", 5.0, folder, sleep=lambda s: None)
        for _ in range(40):
            try:
                ok = line.grow(lease, 0.1)
            except L.LineError:
                ok = False
            if ok:
                with glock:
                    granted.append(0.1)

    ts = [threading.Thread(target=worker, args=(f"f{k % 2}", f"l{k}")) for k in range(8)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert sum(granted) <= 5.0 + 1e-9
    assert L.committed(store.doc) == pytest.approx(sum(granted))


def test_a_write_that_loses_the_race_reads_again_and_retries():
    store = MemoryStore()
    real_write = store.write
    lost = {"n": 0}

    def flaky(doc, version):
        if lost["n"] < 2:
            lost["n"] += 1
            store.version += 1  # someone else wrote
            return False
        return real_write(doc, version)

    store.write = flaky
    line = L.SharedLine(store, "pilot", 5.0, "f1", sleep=lambda s: None)
    assert line.grow("l1", 1.0)
    assert lost["n"] == 2 and L.committed(store.doc) == pytest.approx(1.0)


def test_a_line_stops_on_a_different_cap_a_bad_name_or_a_bad_object():
    store = MemoryStore()
    L.SharedLine(store, "pilot", 5.0, "f1").state()
    with pytest.raises(L.LineError, match="opened at"):
        L.SharedLine(store, "pilot", 6.0, "f1").state()
    for name in ("", "Pilot", "../x", "a" * 64, "pilot/x"):
        with pytest.raises(L.LineError):
            L.SharedLine(store, name, 5.0, "f1")
    for bad in (
        [],
        {"line": "other", "cap_usd": 5.0, "leases": []},
        {"line": "pilot", "cap_usd": -1, "leases": []},
        {"line": "pilot", "cap_usd": 5.0, "leases": {}},
        {"line": "pilot", "cap_usd": 5.0, "leases": [{"id": "x", "folder": "f", "usd": "1"}]},
        {
            "line": "pilot",
            "cap_usd": 5.0,
            "leases": [{"id": "x", "folder": "f", "usd": float("nan")}],
        },
        {
            "line": "pilot",
            "cap_usd": 5.0,
            "leases": [{"id": "x", "folder": "f", "usd": 1}, {"id": "x", "folder": "f", "usd": 1}],
        },
    ):
        s = MemoryStore()
        s.doc, s.version = bad, 1
        with pytest.raises(L.LineError):
            L.SharedLine(s, "pilot", 5.0, "f1").state()


def test_the_first_run_writes_the_line_so_its_cap_is_fixed_before_any_spend():
    store = MemoryStore()
    st = L.SharedLine(store, "pilot", 5.0, "f1").state()
    assert st["committed_usd"] == 0 and store.doc["cap_usd"] == 5.0 and store.writes == 1
    L.SharedLine(store, "pilot", 5.0, "f2").state()
    assert store.writes == 1


def test_open_leases_are_this_folders_only_and_closing_twice_changes_nothing():
    store = MemoryStore()
    a, b = L.SharedLine(store, "pilot", 5.0, "fa"), L.SharedLine(store, "pilot", 5.0, "fb")
    a.grow("la", 1.0)
    b.grow("lb", 1.0)
    assert a.open_leases() == ["la"] and b.open_leases() == ["lb"]
    a.close("la", 0.4)
    a.close("la", 0.0)
    assert L.committed(store.doc) == pytest.approx(1.4)
    a.close("never-taken", 0.0)  # a run that took no block closes nothing
    with pytest.raises(L.LineError):
        a.close("never-taken", 0.2)


def test_the_folder_id_is_hidden_kept_and_never_synced(tmp_path):
    from och_pipeline.news import store as S

    one = L.folder_id(tmp_path)
    assert one == L.folder_id(tmp_path) and len(one) == 32
    assert not S.is_work(".folder_id")
    (tmp_path / ".folder_id").write_text("not an id")
    assert L.folder_id(tmp_path) != one


def test_a_shared_budget_takes_blocks_as_it_needs_them_and_gives_the_rest_back():
    store = MemoryStore()
    line = L.SharedLine(store, "pilot", 2.0, "f1")
    b = P.SharedBudget(line, "l1", step_usd=0.5)
    assert b.reserve(0.3) and b.leased == pytest.approx(0.5)
    b.settle(0.3, 0.1)
    assert b.reserve(0.6) and b.leased == pytest.approx(1.0)
    b.settle(0.6, 0.2)
    assert not b.reserve(1.8)  # 0.3 spent, nothing in flight, only 1.7 left on the line
    assert b.reserve(1.7) and b.leased == pytest.approx(2.0)
    b.settle(1.7, 0.0)
    b.close()
    assert L.committed(store.doc) == pytest.approx(0.3)
    assert not b.reserve(0.01)  # closed


def test_lease_spend_counts_unsettled_requests_at_their_worst_case():
    rows = [
        {"id": "1", "state": "sent", "lease": "L", "usd": 0.5},
        {"id": "1", "state": "settled", "usd": 0.1},
        {"id": "2", "state": "sent", "lease": "L", "usd": 0.7},
        {"id": "3", "state": "sent", "lease": "other", "usd": 9.0},
    ]
    assert P.lease_spend(rows, "L") == pytest.approx(0.8)


def test_the_runner_needs_a_line_and_sends_nothing_without_one(tmp_path, monkeypatch):
    sent = _folder(tmp_path, monkeypatch)
    with pytest.raises(SystemExit, match="--line"):
        RP.step_panel_trial(_args(line=None))
    assert sent == []


def test_two_folders_on_one_line_share_the_one_cap(tmp_path, monkeypatch):
    """The trial's two machines on one line: both runs book against it, and the total stays
    under the one cap."""
    (tmp_path / "mac").mkdir()
    (tmp_path / "cloud").mkdir()
    _folder(tmp_path / "mac", monkeypatch)
    store = RP._line_store("x")
    RP.step_panel_trial(_args(approved_usd=3.0, role="ref_c"))
    spent_mac = L.committed(store.doc)
    _folder(tmp_path / "cloud", monkeypatch)
    monkeypatch.setattr(RP, "_line_store", lambda name: store)
    RP.step_panel_trial(_args(approved_usd=3.0, role="ref_a"))
    assert len({x["folder"] for x in store.doc["leases"]}) == 2
    assert spent_mac < L.committed(store.doc) <= 3.0
    assert all(x["spent"] is not None for x in store.doc["leases"])


def test_a_run_sees_spend_from_another_machine_and_sends_nothing_past_the_cap(
    tmp_path, monkeypatch
):
    """Another folder already spent $1.00 of a $1.40 line; one request's worst case is about
    $1.28, so this run may send nothing. With a line per folder it would have sent."""
    sent = _folder(tmp_path, monkeypatch)
    store = RP._line_store("x")
    other = L.SharedLine(store, "t-line", 1.40, "another-folder")
    other.grow("theirs", 1.2)
    other.close("theirs", 1.0)
    RP.step_panel_trial(_args(approved_usd=1.40, role="ref_c"))
    assert sent == []
    assert L.committed(store.doc) == pytest.approx(1.0)


def test_the_next_run_closes_a_dead_runs_lease_at_its_block(tmp_path, monkeypatch):
    """At its whole block, or the journal's figure if that is more (break pass: the journal
    can lose rows the line never saw; test_news_panel_prep_break.py)."""
    _folder(tmp_path, monkeypatch)
    store = RP._line_store("x")
    line = L.SharedLine(store, "t-line", 12.0, L.folder_id(RP.PANEL_DIR))
    line.grow("dead", 3.0)
    RP.SPEND.parent.mkdir(parents=True, exist_ok=True)
    RP.SPEND.write_text(
        json.dumps({"id": "b1", "state": "sent", "lease": "dead", "usd": 0.9})
        + "\n"
        + json.dumps({"id": "b1", "state": "settled", "usd": 0.2})
        + "\n"
        + json.dumps({"id": "b2", "state": "sent", "lease": "dead", "usd": 0.4})
        + "\n",
        "utf-8",
    )
    RP.step_panel_trial(_args(role="ref_c"))
    dead = next(x for x in store.doc["leases"] if x["id"] == "dead")
    assert dead["spent"] == pytest.approx(3.0)  # the journal's 0.6 would be less
    assert all(x["spent"] is not None for x in store.doc["leases"])
    # A journal that shows more than the block (a reply priced above its worst case) wins.
    line.grow("dead2", 0.5)
    rows = [{"id": "b9", "state": "sent", "lease": "dead2", "usd": 0.5}]
    rows.append({"id": "b9", "state": "settled", "usd": 0.7})
    assert RP.close_dead_leases(line, rows) == [("dead2", pytest.approx(0.7))]


def test_a_run_that_fails_halfway_still_closes_its_lease(tmp_path, monkeypatch):
    def boom(api, effort, body):
        raise KeyboardInterrupt

    _folder(tmp_path, monkeypatch, behave=boom)
    store = RP._line_store("x")
    with pytest.raises(KeyboardInterrupt):
        RP.step_panel_trial(_args(role="ref_c"))
    assert store.doc["leases"] and all(x["spent"] is not None for x in store.doc["leases"])
    # The requests in flight when it stopped count at their worst case.
    rows = R.read_jsonl(RP.SPEND)
    assert L.committed(store.doc) == pytest.approx(
        sum(r["usd"] for r in rows if r["state"] == "sent"), rel=1e-6
    )


# -- effort on the batch path ----------
def _fmt(n, r):
    return f"{n}. {r['item_id']}"


def test_batch_requests_carry_the_roles_effort_or_the_runs():
    cfg = {"model": "m", "max_output_tokens": 10, "effort": "high", "role": "ref_a"}
    reqs, _ = B.requests_for([{"item_id": "a"}], cfg=cfg, system="s", fmt=_fmt, per_request=1)
    assert reqs[0]["params"]["output_config"] == {"effort": "high"}
    reqs, _ = B.requests_for(
        [{"item_id": "a"}], cfg=cfg, system="s", fmt=_fmt, per_request=1, effort="xhigh"
    )
    assert reqs[0]["params"]["output_config"] == {"effort": "xhigh"}
    with pytest.raises(B.ModelError):
        B.requests_for(
            [{"item_id": "a"}], cfg=cfg, system="s", fmt=_fmt, per_request=1, effort="hi"
        )


def test_a_role_without_effort_sends_the_same_batch_bytes_as_before():
    cfg = dict(config.load("models")["roles"]["labeler"], role="labeler")
    reqs, _ = B.requests_for(
        [{"item_id": "a"}, {"item_id": "b"}], cfg=cfg, system="s", fmt=_fmt, per_request=2
    )
    assert "output_config" not in reqs[0]["params"]
    assert list(reqs[0]["params"]) == ["model", "max_tokens", "system", "messages"]


def test_the_effort_is_stored_with_the_batch_and_on_every_row_collected(tmp_path):
    cfg = {
        "model": "m",
        "max_output_tokens": 10,
        "effort": "high",
        "role": "ref_a",
        "batch_endpoint": "https://x.test/v1/batches",
        "price_per_mtok": {"input": 1, "output": 1},
    }
    sent = []

    def http_fn(method, url, headers, body=None):
        if method == "POST":
            sent.append(body)
            return 200, json.dumps({"id": "b1", "processing_status": "in_progress"}).encode()
        if url.endswith("/b1"):
            return 200, json.dumps(
                {"processing_status": "ended", "results_url": "https://x.test/r"}
            ).encode()
        line = {
            "custom_id": sent[0]["requests"][0]["custom_id"],
            "result": {
                "type": "succeeded",
                "message": {
                    "model": "m-1",
                    "usage": {"input_tokens": 5, "output_tokens": 5},
                    "content": [{"text": '[{"n": 1, "v": "ok"}]'}],
                },
            },
        }
        return 200, (json.dumps(line) + "\n").encode()

    B.submit(
        [{"item_id": "a"}],
        cfg=cfg,
        system="s",
        fmt=_fmt,
        per_request=1,
        work=tmp_path,
        tag={"run": "t"},
        http_fn=http_fn,
        key="k",
    )
    assert sent[0]["requests"][0]["params"]["output_config"] == {"effort": "high"}
    assert B.states(tmp_path)[0]["effort"] == "high"
    out = tmp_path / "rows.jsonl"
    B.collect(
        cfg=cfg,
        parse=lambda x: (x["n"], {"v": x["v"]}),
        work=tmp_path,
        out=out,
        http_fn=http_fn,
        key="k",
    )
    assert R.read_jsonl(out)[0]["effort"] == "high"


def test_the_batch_path_follows_a_redirect_only_to_the_same_host():
    h = B._SameHostRedirect()
    req = urllib.request.Request(
        "https://api.example.test/v1/batches/1/results", headers={"x-api-key": "k"}
    )
    hdrs = types.SimpleNamespace()
    assert h.redirect_request(req, None, 302, "Found", hdrs, "https://elsewhere.test/r") is None
    assert h.redirect_request(req, None, 302, "Found", hdrs, "http://api.example.test/r") is None
    assert (
        h.redirect_request(req, None, 302, "Found", hdrs, "https://api.example.test:444/r") is None
    )
    same = h.redirect_request(req, None, 302, "Found", hdrs, "https://api.example.test/v1/other")
    assert same is not None and same.full_url == "https://api.example.test/v1/other"


# -- Gemini's output limit ----------
def test_gemini_may_answer_up_to_its_own_output_limit():
    """The trial's longest Extra reply used 27,485 of the 32,000 first set; the model allows
    65,536 (thinking counts as output)."""
    ref_b = config.load("models")["roles"]["ref_b"]
    assert ref_b["max_output_tokens"] == 65536
    worst = P.worst_case_usd(ref_b, "s", "u")
    assert worst == pytest.approx(2 / 1e6 * 3.0 + 65536 / 1e6 * 15.0)
