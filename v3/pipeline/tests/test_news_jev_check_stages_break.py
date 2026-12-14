"""Break pass on the two-stage run, the second ask and the group set aside (PR 79, the
commits after 4b25a0a8). Each test failed on 41c5cae3 before its fix, except the ones marked
as guards.

No model call and no network: the steps run on the small pool of ``test_news_jev_check``,
with its stand-ins for the fetcher.
"""

from __future__ import annotations

import copy
import itertools
import json
import random

import pytest

from och_pipeline import config
from och_pipeline.news import jev_check as C
from och_pipeline.news import panel as P
from och_pipeline.news import run as R
from och_pipeline.news import run_jev_check as RC
from och_pipeline.news import tiebreak

from .test_news_jev_check import (  # noqa: F401
    _Again,
    _Args,
    _fake_fetch,
    _fetch_like_the_real_one,
    _line_ids,
    folder,
)


def _check_dir(folder):  # noqa: F811
    return folder["work"] / "jev" / "check"


def _rows(path) -> list[dict]:
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()]


# -- the second ask ---------------------------------------------------------------------------
def _first_ask_with_one_group_cut_short(folder, monkeypatch):  # noqa: F811
    """The first ask: Tunis's site never gives its rules, so its line runs out with every
    row marked "rules could not be read". The run is then cut short for Lviv: the rows of
    its last few articles are not in the file, as after a machine that went to sleep."""
    from och_pipeline.news import fetch

    RC.step_jev_check_draw(_Args())
    first, _ = _fetch_like_the_real_one(lambda i: "norules" if "tunis" in i else "ok")
    monkeypatch.setattr(fetch, "fetch_all", first)
    RC.step_jev_check_fetch(_Args())
    pages = _check_dir(folder) / "pages.jsonl"
    order = R.read_jsonl(_check_dir(folder) / "order.jsonl")
    line = [r["item_id"] for r in order if r["group"] == "lviv|ukr" and r["item_id"]]
    cut = set(line[:5])  # among the first of its line: its sample is open without them
    pages.write_text(
        "".join(json.dumps(r) + "\n" for r in _rows(pages) if r["item_id"] not in cut),
        encoding="utf-8",
    )
    state = RC._state()
    lviv = C.take([r for r in order if r["group"] == "lviv|ukr"], state, need=20)
    assert lviv["waiting"] and not lviv["complete"]
    return pages


def test_a_second_ask_leaves_the_first_ask_s_rows_where_they_are(folder, monkeypatch):  # noqa: F811
    """The second ask has its own file so that what the first ask found stays on record. The
    fetcher takes every "rules could not be read" row out of a file it is given and asks
    again only for what it is handed. A run that asked a group again and, in the same run,
    still had pages to fetch for another group handed the first file to the fetcher without
    the first group's rows: they were deleted from it."""
    from och_pipeline.news import fetch

    pages = _first_ask_with_one_group_cut_short(folder, monkeypatch)
    tunis = _line_ids(folder, "tunis|fra")
    before = {r["item_id"]: r for r in _rows(pages) if r["item_id"] in tunis}
    assert before and all(r.get("skipped") == "robots_unreachable" for r in before.values())

    second, _ = _fetch_like_the_real_one(lambda i: "ok")
    monkeypatch.setattr(fetch, "fetch_all", second)
    RC.step_jev_check_fetch(_Again("tunis|fra"))
    after = {r["item_id"]: r for r in _rows(pages) if r["item_id"] in tunis}
    assert after == before  # the first ask's rows for the group asked again are untouched
    again = {r["item_id"] for r in _rows(_check_dir(folder) / "pages_again.jsonl")}
    assert again and again <= tunis  # and the second ask's pages are in its own file


def test_saying_again_twice_is_still_allowed_after_such_a_run(folder, monkeypatch):  # noqa: F811
    """With the first ask's rows gone, the group no longer read as "ran out on the first
    ask", so naming it again (the way to go on with a second ask that was stopped) was
    refused, and the record of the first ask could no longer be rebuilt from its file."""
    from och_pipeline.news import fetch

    _first_ask_with_one_group_cut_short(folder, monkeypatch)
    second, _ = _fetch_like_the_real_one(lambda i: "ok")
    monkeypatch.setattr(fetch, "fetch_all", second)
    RC.step_jev_check_fetch(_Again("tunis|fra"))
    rep = json.loads((folder["docs"] / "jev_check.json").read_text())
    RC.step_jev_check_fetch(_Again("tunis|fra"))
    assert json.loads((folder["docs"] / "jev_check.json").read_text()) == rep


def test_the_fetcher_leaves_a_kept_row_where_it_is(tmp_path, monkeypatch):
    """The fix sits in the fetcher itself: a row named in ``keep`` is not taken out of the
    file when the rows of sites whose rules could not be read are, and its article is not
    asked for, even when it is handed in."""
    from och_pipeline.news import fetch as F
    from och_pipeline.news import robots as RB

    from .test_news_robots import EVERYONE, PAGE, Web, _never

    monkeypatch.setattr(F, "_addresses", lambda host: ["93.184.216.34"])
    answer = {"robots": (503, "", None)}
    web = Web(
        {
            "https://e.example/robots.txt": lambda: answer["robots"],
            "https://e.example/a": (200, PAGE, None),
            "https://e.example/b": (200, PAGE, None),
        }
    )
    items = [{"item_id": k, "url": f"https://e.example/{k}", "pdate": "2026-01-01"} for k in "ab"]
    out = tmp_path / "pages.jsonl"

    def run(**kw):
        return F.fetch_all(
            items, out, per_host_gap=0.0, get=_never, robots=RB.Robots(), step=web.step, **kw
        )

    assert run() == 2
    first = {r["item_id"]: r for r in _rows(out)}
    assert {r.get("skipped") for r in first.values()} == {"robots_unreachable"}
    answer["robots"] = (200, EVERYONE, None)  # the site answers now
    assert run(keep={"a"}) == 1
    rows = {r["item_id"]: r for r in _rows(out)}
    assert rows["a"] == first["a"] and rows["b"]["source"] == "live"
    assert "https://e.example/a" not in web.urls()
    # Without the list the fetcher does what it did: the row is asked for again.
    assert run() == 1 and {r["source"] for r in _rows(out)} == {"live"}


def _page(i: str) -> dict:
    return {
        "item_id": i,
        "source": "live",
        "title": f"A headline for {i}",
        "summary": "",
        "opening": f"text of {i} " * 50,
    }


def test_the_freeze_refuses_a_second_ask_page_for_a_group_that_was_not_asked_again(
    folder,  # noqa: F811
    monkeypatch,
):
    """Only a group whose line ran out is asked for a second time. The fetch keeps to that;
    the freeze read whatever the second file held. A page there for a group that was never
    asked again (a file left over from another run) went into that group's sample."""
    from och_pipeline.news import fetch

    RC.step_jev_check_draw(_Args())
    fake, _ = _fake_fetch()  # pages whose id ends in an odd digit cannot be read
    monkeypatch.setattr(fetch, "fetch_all", fake)
    RC.step_jev_check_fetch(_Args())
    order = R.read_jsonl(_check_dir(folder) / "order.jsonl")
    state = RC._state()
    early = next(
        r["item_id"]
        for r in order
        if r["group"] == "lviv|ukr" and r["item_id"] and state[r["item_id"]] != C.READABLE
    )
    (_check_dir(folder) / "pages_again.jsonl").write_text(json.dumps(_page(early)) + "\n")
    with pytest.raises(SystemExit, match="was not asked for a second time") as stop:
        RC.step_jev_check_freeze(_Args())
    assert early not in str(stop.value)  # the message names the group, never an article
    assert not json.loads((folder["docs"] / "jev_check.json").read_text()).get("frozen")
    (_check_dir(folder) / "pages_again.jsonl").unlink()
    RC.step_jev_check_freeze(_Args())  # without the stray file the sample is frozen


def test_a_page_a_site_refused_is_not_asked_for_again_and_cannot_be_frozen(
    folder,  # noqa: F811
    monkeypatch,
):
    """What a site's robots.txt refuses is refused from every machine. The second ask does
    not ask for such a page (that part is a guard: it passes on 41c5cae3). The freeze took
    one from the second file all the same."""
    from och_pipeline.news import fetch

    RC.step_jev_check_draw(_Args())
    first, _ = _fetch_like_the_real_one(lambda i: "bad" if "tunis" in i else "ok")
    monkeypatch.setattr(fetch, "fetch_all", first)
    RC.step_jev_check_fetch(_Args())
    pages = _check_dir(folder) / "pages.jsonl"
    rows = _rows(pages)
    refused = [r["item_id"] for r in rows if "tunis" in r["item_id"]][:4]
    for r in rows:
        if r["item_id"] in refused:
            r["skipped"] = "robots"
    pages.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")

    second, calls = _fetch_like_the_real_one(lambda i: "ok")
    monkeypatch.setattr(fetch, "fetch_all", second)
    RC.step_jev_check_fetch(_Again("tunis|fra"))
    asked = {i for c in calls for i in c}
    assert asked and not asked & set(refused)

    again = _check_dir(folder) / "pages_again.jsonl"
    with again.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(_page(refused[0])) + "\n")
    with pytest.raises(SystemExit, match="robots.txt refused") as stop:
        RC.step_jev_check_freeze(_Args())
    assert refused[0] not in str(stop.value)


# -- the stop rule ----------------------------------------------------------------------------
def _stage(group, can=True, why=()):
    return {"group": group, "ready": True, "can_still_pass": can, "why_not": list(why)}


def test_a_stage_one_result_filed_under_another_group_s_name_is_refused():
    """``check_passes`` reads each result's own name against the frozen list. The stop rule
    took the caller's word for which group a result was of: two results swapped, or one
    built without its group's name, decided the stop for the wrong cities."""
    deciding = {"a": ["a|x"], "b": ["b|x"], "c": ["c|x"]}
    good = {g: _stage(g) for gs in deciding.values() for g in gs}
    assert C.stop_decision(good, 2, deciding)["can_still_pass"] == ["a", "b", "c"]
    swapped = {**good, "a|x": _stage("b|x", False, ["about_city"]), "b|x": _stage("a|x")}
    with pytest.raises(ValueError, match="filed under"):
        C.stop_decision(swapped, 2, deciding)
    with pytest.raises(ValueError, match="filed under"):
        C.stop_decision({**good, "c|x": _stage("")}, 2, deciding)  # stage_one's default name
    with pytest.raises(ValueError, match="filed under"):
        C.stop_decision({**good, "c|x": {"ready": True, "can_still_pass": True}}, 2, deciding)


# -- the group set aside ----------------------------------------------------------------------
def _short_after_both_asks(folder, monkeypatch):  # noqa: F811
    from och_pipeline.news import fetch

    RC.step_jev_check_draw(_Args())
    nothing, _ = _fetch_like_the_real_one(lambda i: "norules" if "tunis" in i else "ok")
    monkeypatch.setattr(fetch, "fetch_all", nothing)
    RC.step_jev_check_fetch(_Args())
    RC.step_jev_check_fetch(_Again("tunis|fra"))
    return RC._spec()["jev_check"]["sample"]


def test_a_group_named_twice_in_the_set_aside_list_is_refused_before_the_freeze(
    folder,  # noqa: F811
    monkeypatch,
):
    """Named twice, the group was frozen as set aside once, and from then on every reader of
    the frozen sample stopped with "set_aside no longer names the groups the frozen sample
    left out": the list of two never equals the frozen one. A dead end made by the freeze
    itself. A list that is not a list of group names is refused the same way."""
    rule = _short_after_both_asks(folder, monkeypatch)
    rule["set_aside"] = ["tunis|fra", "tunis|fra"]
    with pytest.raises(SystemExit, match="twice"):
        RC.step_jev_check_freeze(_Args())
    assert not json.loads((folder["docs"] / "jev_check.json").read_text()).get("frozen")
    rule["set_aside"] = "tunis|fra"  # a bare name where the list should be
    with pytest.raises(SystemExit, match="list of group names"):
        RC.step_jev_check_freeze(_Args())
    rule["set_aside"] = ["tunis|fra"]
    RC.step_jev_check_freeze(_Args())
    assert len(RC.frozen_sample()["sample"]) == 20


# -- guards: these pass on 41c5cae3 -------------------------------------------------------------
A, B, T = "ref_a", "ref_c", "ref_b"
LEVELS = list(P.CHOICES["about_city"])
CATS = ["safety", "economy", "culture", "technology", "not_civic"]  # two are cut to one label


def _small_spec(n: int, min_items: int = 2) -> dict:
    """The real spec with the counts a group of ``n`` can reach. No line moves."""
    s = copy.deepcopy(config.load("news_spec"))
    s["checks"]["category"]["min_reference_items"] = min_items
    s["reference"]["min_pair_items"] = 4
    s["tie_break"]["audit"]["min_reads_per_group"] = n  # the tie-breaker reads every article
    s["tie_break"]["bootstrap"]["draws"] = 2
    s["jev_check"]["pass"]["bootstrap"]["draws"] = 2
    return s


def _odd_group(seed: int, n: int = 12, differ: float = 0.07):
    """A small group after stage 1 with the answers a real run brings: labels as the
    codebook gives them (two of them cut to the same site label), a reply missing from
    either model, a made-up label, "unclear", a difference on tone alone, an article drawn
    four times, and a reply of Jev's that could not be used."""
    rng = random.Random(seed)
    hits, jev, panel = {}, {}, {}
    for k in range(n):
        i = f"i{k:02d}"
        hits[i] = rng.choice([1, 1, 1, 2, 4])
        about, cat = rng.choice([*LEVELS, "mainly", "mainly"]), rng.choice(CATS)
        a = {"about_city": about, "category": cat, "tone": "neutral"}
        b = dict(a)
        r = rng.random()
        if r < differ:
            b["category"] = rng.choice([c for c in CATS if c != cat])
        elif r < differ * 1.5:
            b["about_city"] = rng.choice([x for x in LEVELS if x != about])
        elif r < differ * 1.7:
            b = None
        elif r < differ * 1.9:
            a = None
        elif r < differ * 2.0:
            b["category"] = "made_up"
        elif r < differ * 2.1:
            b["about_city"] = "unclear"
        elif r < differ * 2.2:
            b["tone"] = "negative"
        panel[i] = {A: a, B: b}
        right = rng.random() < 0.85
        jev[i] = {
            "category": C.cut(cat) if right else rng.choice([*C.CUT_LABELS, C.NO_ANSWER]),
            "about_city": C.NO_ANSWER
            if rng.random() < 0.03
            else ("yes" if (about == "mainly") == right else "no"),
        }
    return hits, jev, panel


_PLAYED: dict = {}


@pytest.mark.parametrize("seed", [40, 42, 44, 45, 46, 47, 63, 65, 71, 85, 87, 97])
def test_guard_no_finished_group_passes_after_stage_one_called_it_lost(seed):
    """The builder's test of the same name, on answers of other kinds (see ``_odd_group``)
    and with more that the tie-breaker can say: every level and "unclear", labels that are
    cut together, a label neither model gave, a made-up one, and no reply. Stage 2 is played
    out in full through ``group_result``. Run over 783 such groups in the break pass (seeds
    40 to 399, three counts): 517 called lost passed under no answers, and each of the other
    266 passed under some."""
    hits, jev, panel = _odd_group(seed)
    ids = sorted(hits)
    spec = _small_spec(len(ids))
    tb = tiebreak.check_design(spec)
    trig = tiebreak.triggered(
        {i: panel[i].get(A) for i in ids},
        {i: panel[i].get(B) for i in ids},
        tb["trigger_fields"],
        P.CHOICES,
        items=ids,
    )
    assert len(trig) <= 2
    design = tiebreak.audit(
        {"x|eng": ids},
        trig,
        rate=tb["audit"]["rate"],
        min_reads=tb["audit"]["min_reads_per_group"],
        seed=tb["audit"]["seed"],
    )
    stage = C.stage_one(hits=hits, jev=jev, panel=panel, spec=spec, group="x|eng")
    cats = [*sorted({*CATS, "governance", "community", "made_up"}), None]
    choices = [
        {"about_city": a, "category": c, "tone": "neutral"}
        for a in [*LEVELS, "unclear"]
        for c in cats
    ] + [None]
    hard = sorted(trig)
    passed = 0
    for combo in itertools.product(choices, repeat=len(hard)):
        full = {}
        for i in ids:
            same = panel[i][A] or panel[i][B]  # on the audit it sides with the first model
            full[i] = {**panel[i], T: dict(same) if same else None}
        for i, row in zip(hard, combo, strict=True):
            full[i][T] = row
        whole = C.group_result(
            hits=hits,
            jev=jev,
            panel=full,
            read=design["read"],
            chance=design["chance"],
            spec=spec,
            group="x|eng",
        )
        assert whole["finished"]
        if whole["passes"]:
            passed += 1
            assert stage["can_still_pass"], stage["why_not"]
    if not stage["can_still_pass"]:
        assert passed == 0
    _PLAYED[seed] = (stage["can_still_pass"], passed)


def test_guard_the_groups_played_out_above_are_of_both_kinds():
    if len(_PLAYED) < 12:
        pytest.skip("runs after the groups above")
    assert sum(1 for can, _ in _PLAYED.values() if not can) >= 3
    assert sum(1 for can, n in _PLAYED.values() if can and n) >= 3


def test_guard_the_committed_report_is_of_one_piece():
    """The frozen sample, the power table and the quote are written by three steps. A step
    run again without the others would leave figures side by side that are not about the
    same sample: a quote for another freeze, or a power table that does not know a group
    was set aside. Checked on the committed report."""
    rep = json.loads(RC.REPORT.read_text(encoding="utf-8"))
    f, q, pw = rep["frozen"], rep["quote"], rep["power"]
    assert f["articles"] == sum(g["articles"] for g in f["groups"].values())
    assert f["draws"] == sum(g["readable_draws"] for g in f["groups"].values())
    assert set(f["groups"]) | set(f["set_aside"]) == set(rep["sample"]["groups"])
    assert not set(f["groups"]) & set(f["set_aside"])
    for g, v in f["groups"].items():
        assert v["read_live"] + v["read_from_archive"] == v["articles"], g
        if g not in (rep["sample"].get("asked_again") or {}):
            assert v["read_on_second_ask"] == 0, g  # only a group asked twice has any
    assert q["sample_sha256"] == f["sample_sha256"] and q["articles"] == f["articles"]
    assert q["groups"] == len(f["groups"])
    aside = pw.get("with_groups_set_aside") or {}
    assert sorted(aside.get("groups") or []) == sorted(f["set_aside"])
    if aside:
        cities = {rep["sample"]["groups"][g]["city"] for g in f["set_aside"]}
        assert aside["cities_that_cannot_pass"] == sorted(cities)
        every = {v["city"] for v in rep["sample"]["groups"].values()}
        assert aside["cities_left"] == len(every) - len(cities)
    # Each total is the sum of its parts, to the cent the report rounds to.
    always, third = q["reads_all"], q["tie_breaker"]
    for share, by in q["panel"].items():
        for kind in ("standard_usd", "batch_usd"):
            first = sum(by[r][kind] for r in always)
            assert by["stage_one"][kind] == pytest.approx(first, abs=0.011), share
            assert by["total"][kind] == pytest.approx(first + by[third][kind], abs=0.016), share
        for r in always:
            assert by[r]["requests"] == f["articles"]
            # The models that read everything cost the same whatever the share.
            assert by[r] == next(iter(q["panel"].values()))[r]
