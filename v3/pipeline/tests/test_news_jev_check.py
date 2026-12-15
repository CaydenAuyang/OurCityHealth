"""One check of the tuned Jev (DECISIONS.md, "One check of the tuned Jev (2026-12-14)"):
the frozen version, the sample's line of draws, the pass line and what it can show."""

import copy
import json
from collections import Counter

import numpy as np
import pytest

from och_pipeline import config
from och_pipeline.news import jev_check as C
from och_pipeline.news import reference as REF
from och_pipeline.news import run as R
from och_pipeline.news import run_jev as J
from och_pipeline.news import run_jev_check as RC
from och_pipeline.news import run_jev_tune as TUNE


# -- the frozen version -----------------------------------------------------------------------
def test_the_config_gives_the_frozen_fingerprints():
    spec = config.load("news_spec")["jev_check"]
    f = RC.frozen_version()
    assert f["jev"]["fingerprint"] == spec["version"]["fingerprint"]
    assert f["panel"]["fingerprint"] == spec["panel"]["fingerprint"]
    assert f["jev"]["arm"] == "T4" and f["jev"]["option_set"] == "v2" and f["jev"]["words"] == 300


def test_a_changed_option_rule_or_model_is_a_different_version(monkeypatch):
    frozen = RC.version_now()["fingerprint"]
    real = TUNE._tcfg()

    def changed(edit):
        t = copy.deepcopy(real)
        edit(t)
        monkeypatch.setattr(TUNE, "_tcfg", lambda: t)
        return RC.version_now()["fingerprint"]

    def new_option(t):
        t["options_v2"]["economy"]["covers"] += " and tourism"

    def new_rule(t):
        t["rules"][0] = t["rules"][0] + " "

    def new_words(t):
        t["arms"]["T4"]["words"] = 301

    for edit in (new_option, new_rule, new_words):
        assert changed(edit) != frozen
    t = copy.deepcopy(real)
    t["options_v2"]["economy"]["covers"] += " and tourism"
    monkeypatch.setattr(TUNE, "_tcfg", lambda: t)
    with pytest.raises(SystemExit, match="not the frozen version"):
        RC.frozen_version()


def test_a_changed_panel_prompt_or_effort_is_a_different_reference(monkeypatch):
    frozen = RC.panel_now()["fingerprint"]
    spec = copy.deepcopy(config.load("news_spec"))
    spec["tie_break"]["tie_breaker"] = {"ref_b": "high"}
    monkeypatch.setattr(RC, "_spec", lambda: spec)
    assert RC.panel_now()["fingerprint"] != frozen
    with pytest.raises(SystemExit, match="not the frozen reference"):
        RC.frozen_version()


def test_the_fingerprint_does_not_depend_on_key_order():
    assert C.fingerprint({"a": 1, "b": [1, 2]}) == C.fingerprint({"b": [1, 2], "a": 1})
    assert C.fingerprint({"a": 1}) != C.fingerprint({"a": 2})


def test_the_check_reads_what_the_tuned_arm_read():
    """What the check sends for an article is what the tuning's T4 run sent for it."""
    from och_pipeline.news import jev
    from och_pipeline.news import jev_tune as T

    page = {
        "title": "Rents rise again in the old town",
        "summary": "A short summary.",
        "opening": " ".join(f"w{k}" for k in range(900)),
        "source": "live",
    }
    item = {"item_id": "i1", "city_name": "Lviv", "outlet_name": "Outlet"}
    mine = jev.state(RC.jev_item(item, page, 300), text_field="text")
    # tune_items: {**it, "text": first_words(it["text"], words)} over J._with_text's fields
    theirs_item = {
        **item,
        "page_title": page["title"],
        "summary": page["summary"],
        "text": T.first_words(page["opening"], 300),
    }
    assert mine == jev.state(theirs_item, text_field="text")
    assert tuple(mine) == RC.INPUT_FIELDS
    assert len(mine["text"].split()) == 300


# -- the line of draws ------------------------------------------------------------------------
def _pool(outlets=("a", "b", "c"), months=("2024-01", "2024-02", "2024-03"), per=(40, 6, 1)):
    out = []
    for m in months:
        for o, n in zip(outlets, per, strict=True):
            out += [{"item_id": f"{m}-{o}-{k:03d}", "outlet": o, "month": m} for k in range(n)]
    return out


def test_the_line_is_the_same_whatever_order_the_pool_comes_in():
    pool = _pool()
    ids = {it["item_id"] for it in pool}
    a = C.draw_order(pool, ids, seed="s", group="x|eng", draws=300)
    b = C.draw_order(list(reversed(pool)), ids, seed="s", group="x|eng", draws=300)
    assert a == b and C.order_hash(a) == C.order_hash(list(reversed(b)))
    assert C.draw_order(pool, ids, seed="t", group="x|eng", draws=300) != a
    assert C.draw_order(pool, ids, seed="s", group="y|eng", draws=300) != a
    # A longer line starts with the shorter one: draw t depends on t alone.
    assert C.draw_order(pool, ids, seed="s", group="x|eng", draws=400)[:300] == a


def test_one_known_draw_stays_what_it_is():
    """The line must not change with the Python version: one draw is pinned by hand."""
    import hashlib

    pool = _pool()
    ids = {it["item_id"] for it in pool}
    row = C.draw_order(pool, ids, seed="s", group="x|eng", draws=5)[4]

    def pick(what, n):
        return int.from_bytes(hashlib.sha256(f"s|x|eng|4|{what}".encode()).digest(), "big") % n

    month = ["2024-01", "2024-02", "2024-03"][pick("month", 3)]
    outlet = ["a", "b", "c"][pick("outlet", 3)]
    n = {"a": 40, "b": 6, "c": 1}[outlet]
    assert row == {
        "group": "x|eng",
        "t": 4,
        "month": month,
        "outlet": outlet,
        "item_id": f"{month}-{outlet}-{pick('article', n):03d}",
    }


def test_every_outlet_month_is_drawn_about_as_often_as_the_site_weights_it():
    pool = _pool()
    ids = {it["item_id"] for it in pool}
    line = C.draw_order(pool, ids, seed="s", group="g", draws=9000)
    cells = Counter((r["month"], r["outlet"]) for r in line)
    # 9 outlet-months, each a ninth of the site's weight, whatever its number of articles.
    assert len(cells) == 9 and all(880 < n < 1120 for n in cells.values())
    assert all(r["item_id"] is not None for r in line)


def test_an_outlet_month_with_nothing_left_gives_void_draws_and_keeps_its_place():
    pool = _pool()
    used = {it["item_id"] for it in pool if it["outlet"] == "c"}  # its one article a month
    line = C.draw_order(pool, {it["item_id"] for it in pool} - used, seed="s", group="g", draws=900)
    void = [r for r in line if r["item_id"] is None]
    assert void and all(r["outlet"] == "c" for r in void)
    assert 240 < len(void) < 360  # a third of the weight, not spread over the others
    assert not ({r["item_id"] for r in line} & used)


def test_bad_draw_inputs_are_refused():
    pool = _pool()
    ids = {it["item_id"] for it in pool}
    with pytest.raises(ValueError, match="no pool items"):
        C.draw_order([], [], seed="s", group="g", draws=5)
    with pytest.raises(ValueError, match="twice"):
        C.draw_order([*pool, pool[0]], ids, seed="s", group="g", draws=5)
    with pytest.raises(ValueError, match="whole number"):
        C.draw_order(pool, ids, seed="s", group="g", draws=0)
    with pytest.raises(ValueError, match="seed is empty"):
        C.draw_order(pool, ids, seed=" ", group="g", draws=5)


def test_a_plain_sample_keeps_little_weight_when_one_outlet_holds_most_articles():
    pool = _pool(per=(400, 6, 1))
    ids = {it["item_id"] for it in pool}
    assert C.plain_effective_share(pool, ids) < 0.05
    even = _pool(per=(10, 10, 10))
    assert C.plain_effective_share(even, {it["item_id"] for it in even}) == pytest.approx(1.0)
    assert C.plain_effective_share(pool, set()) is None


# -- the sample from the line -----------------------------------------------------------------
def _line(ids):
    return [
        {"group": "g", "t": t, "month": "m", "outlet": "o", "item_id": i} for t, i in enumerate(ids)
    ]


def test_the_sample_is_the_first_readable_articles_and_repeats_count_twice():
    line = _line(["a", None, "b", "a", "x", "c", "d", "a"])
    state = {
        "a": C.READABLE,
        "b": C.READABLE,
        "c": C.READABLE,
        "d": C.READABLE,
        "x": "not_readable",
    }
    res = C.take(line, state, need=3)
    assert res["complete"] and res["hits"] == {"a": 2, "b": 1, "c": 1}
    assert res["draws_used"] == 6 and res["void_draws"] == 1
    assert res["unreadable_draws"] == {"not_readable": 1} and res["repeat_draws"] == 1
    assert res["first_draw"] == {"a": 0, "b": 2, "c": 5}
    assert res["kish_n"] == pytest.approx(16 / 6)
    # The later "a" and "d" are past the stop: fetched or not, they change nothing.
    assert C.take(line, {k: v for k, v in state.items() if k != "d"}, need=3)["hits"] == res["hits"]


def test_an_article_not_asked_for_yet_keeps_the_sample_open():
    line = _line(["a", "b", "c", "d"])
    res = C.take(line, {"a": C.READABLE, "c": C.READABLE, "d": C.READABLE}, need=2)
    # "b" comes before the stop and could be readable: nothing may be frozen.
    assert not res["complete"] and res["waiting"] == ["b"]
    res = C.take(line, {"a": C.READABLE, "b": "robots_disallowed", "c": C.READABLE}, need=2)
    assert res["complete"] and res["hits"] == {"a": 1, "c": 1}


def test_a_line_that_runs_out_is_short_and_not_complete():
    res = C.take(_line(["a", "b"]), {"a": C.READABLE, "b": "not_readable"}, need=2)
    assert not res["complete"] and res["short"] == 1 and res["waiting"] == []
    with pytest.raises(ValueError, match="in order"):
        C.take(_line(["a", "b"])[1:], {}, need=1)


def test_what_to_fetch_next():
    line = _line([f"i{k}" for k in range(40)])
    first = C.to_fetch(line, {}, need=6, assumed_readable=0.6)
    assert first == [f"i{k}" for k in range(10)]  # 10 x 0.6 reaches 6
    state = {i: (C.READABLE if k % 2 else "not_readable") for k, i in enumerate(first)}
    more = C.to_fetch(line, state, need=6, assumed_readable=0.6)
    assert more == ["i10", "i11"]  # 5 readable so far; one more needs two asked
    state.update({"i10": C.READABLE, "i11": "not_readable"})
    assert C.to_fetch(line, state, need=6, assumed_readable=0.6) == []
    assert C.take(line, state, need=6)["complete"]
    # A line that runs out asks for whatever is left, once.
    assert C.to_fetch(_line(["a", "b"]), {}, need=9, assumed_readable=0.6) == ["a", "b"]
    with pytest.raises(ValueError, match="assumed_readable"):
        C.to_fetch(line, {}, need=6, assumed_readable=0)


def test_the_sample_hash_sees_a_swapped_article_a_changed_count_and_changed_text():
    rows = [
        {"group": "g", "item_id": "a", "hits": 1, "text_sha256": C.text_hash("t", "s", "x")},
        {"group": "g", "item_id": "b", "hits": 2, "text_sha256": C.text_hash("t", "", "y")},
    ]
    h = C.sample_hash(rows)
    assert C.sample_hash(list(reversed(rows))) == h
    for change in ({"item_id": "c"}, {"hits": 3}, {"text_sha256": C.text_hash("t", "", "z")}):
        assert C.sample_hash([rows[0], {**rows[1], **change}]) != h
    # The three parts are kept apart: moving a word from one to the next changes the hash.
    assert C.text_hash("ab", "c", "") != C.text_hash("a", "bc", "")


# -- the pass line ----------------------------------------------------------------------------
def _spec():
    return copy.deepcopy(config.load("news_spec"))


def _tie_breaker_reads(panel, group):
    """The tie-breaker reads what the design gives it for these answers of the two that read
    everything: the articles they differ on, and the design's own audit of the rest (at
    least 50 reads a group in all). It sides with the first model. Returns the articles it
    read and every article's chance of being read."""
    from och_pipeline.news import panel as P
    from och_pipeline.news import tiebreak

    tb = tiebreak.check_design(_spec())
    ids = sorted(panel)
    trig = tiebreak.triggered(
        {i: panel[i].get("ref_a") for i in ids},
        {i: panel[i].get("ref_c") for i in ids},
        tb["trigger_fields"],
        P.CHOICES,
        items=ids,
    )
    design = tiebreak.audit(
        {group: ids},
        trig,
        rate=tb["audit"]["rate"],
        min_reads=tb["audit"]["min_reads_per_group"],
        seed=tb["audit"]["seed"],
    )
    for i in design["read"]:
        panel[i].setdefault("ref_b", dict(panel[i]["ref_a"]))
    return design["read"], design["chance"]


def _sample(n=150, jev_error=0, split_every=0, seed=5, group="x|eng"):
    """A group of ``n`` articles. The panel's two readers agree except on every
    ``split_every``-th article, where the tie-breaker reads and sides with the first. Jev
    gives the reference label except on the first ``jev_error`` articles."""
    import random

    rng = random.Random(seed)
    labels = ["safety"] * 30 + ["economy"] * 30 + ["housing"] * 20 + ["not_civic"] * 70
    hits, jev, panel = {}, {}, {}
    for k in range(n):
        i = f"i{k:03d}"
        cat = labels[k % len(labels)]
        about = "mainly" if rng.random() < 0.7 else ("partly" if rng.random() < 0.5 else "not")
        hits[i] = 1
        a = {"about_city": about, "category": cat, "tone": "neutral"}
        c = dict(a)
        row = {"ref_a": a, "ref_c": c}
        if split_every and k % split_every == 0:
            c["category"] = "governance" if cat != "governance" else "safety"
        panel[i] = row
        wrong = k < jev_error
        jev[i] = {
            "category": ("health" if wrong else cat),
            "about_city": "yes" if about == "mainly" else "no",
        }
    read, chance = _tie_breaker_reads(panel, group)
    return hits, jev, panel, read, chance


def _result(**kw):
    hits, jev, panel, read, chance = _sample(**kw)
    spec = _spec()
    spec["jev_check"]["pass"]["bootstrap"]["draws"] = 60
    return C.group_result(
        hits=hits, jev=jev, panel=panel, read=read, chance=chance, spec=spec, group="x|eng"
    )


def test_a_group_where_jev_matches_a_trusted_panel_passes():
    r = _result(split_every=10)
    assert r["finished"] and r["panel_trusted"] and r["passes"]
    assert set(r["issues"]) == {"safety", "economy", "housing"}
    assert all(v["kappa"] == pytest.approx(1.0) for v in r["issues"].values())
    assert r["about_city"]["precision"]["value"] == 1.0 and r["about_city"]["passes"]
    assert "governance" in r["issues_not_judged"]
    assert r["tie_breaker_read"] == 15 + 35  # the 15 they differ on, and the audit to 50


def test_an_issue_under_the_line_fails_the_group_and_says_which():
    r = _result(split_every=10, jev_error=40)
    assert not r["passes"] and r["panel_trusted"] and not r["issues_pass"]
    failing = [k for k, v in r["issues"].items() if not v["passes"]]
    assert failing and all(r["issues"][k]["kappa"] < 0.61 for k in failing)
    assert all(
        v["reading"] in ("clear pass", "clear fail", "within noise") for v in r["issues"].values()
    )


def test_a_panel_that_is_not_trusted_means_not_judged_not_failed():
    hits, jev, panel, read, chance = _sample(split_every=10)
    for k, i in enumerate(sorted(hits)):
        if k % 2:  # the two readers of everything now disagree on half the articles
            panel[i]["ref_c"] = {**panel[i]["ref_c"], "category": "transport"}
    read, chance = _tie_breaker_reads(panel, "g")  # and the tie-breaker has read those too
    spec = _spec()
    spec["jev_check"]["pass"]["bootstrap"]["draws"] = 40
    r = C.group_result(
        hits=hits, jev=jev, panel=panel, read=read, chance=chance, spec=spec, group="g"
    )
    assert not r["panel_trust"]["category"]["trusted"] and not r["judged"] and not r["passes"]
    out = C.check_passes({"city": [r]}, 1, {"city": ["g"]})
    assert out["verdict"] is False and out["not_judged"] == ["city"] and out["passing"] == []


def test_a_group_is_not_judged_on_part_of_its_sample():
    hits, jev, panel, read, chance = _sample(split_every=10)
    first = sorted(hits)[0]
    spec = _spec()
    spec["jev_check"]["pass"]["bootstrap"]["draws"] = 40
    r = C.group_result(
        hits=hits,
        jev={k: v for k, v in jev.items() if k != first},
        panel=panel,
        read=read,
        chance=chance,
        spec=spec,
        group="g",
    )
    assert r["jev_not_asked"] == 1 and not r["finished"] and not r["passes"]
    # could still pass once finished
    assert C.check_passes({"a": [r]}, 1, {"a": ["g"]})["verdict"] is None
    # An unusable reply is an answer that agrees with nobody, not a missing one.
    jev2 = {**jev, first: {"category": C.NO_ANSWER, "about_city": C.NO_ANSWER}}
    r2 = C.group_result(
        hits=hits, jev=jev2, panel=panel, read=read, chance=chance, spec=spec, group="g"
    )
    assert r2["finished"] and r2["jev_unusable_replies"] == 1


def test_the_panel_labels_are_cut_before_the_majority():
    panel = {
        "i": {
            "ref_a": {"category": "culture", "about_city": "mainly"},
            "ref_c": {"category": "community", "about_city": "mainly"},
            "ref_b": {"category": "economy", "about_city": "mainly"},
        },
        "j": {"ref_a": {"category": "made_up"}, "ref_c": None},
    }
    cut = C.cut_panel(panel)
    assert cut["i"]["ref_a"]["category"] == cut["i"]["ref_c"]["category"] == "other_civic"
    assert cut["j"]["ref_a"]["category"] == "made_up" and cut["j"]["ref_c"] is None
    ref = REF.reference(
        cut, ["ref_a", "ref_c", "ref_b"], ["category"], allowed={"category": C.CUT_LABELS}
    )
    assert ref["i"]["category"] == "other_civic" and ref["j"]["category"] == REF.UNCLEAR


def test_hits_weigh_the_figures():
    """An article drawn three times counts three times, in precision as in kappa."""
    hits, jev, panel, read, chance = _sample(split_every=10)
    spec = _spec()
    spec["jev_check"]["pass"]["bootstrap"]["draws"] = 40
    mainly = next(i for i in sorted(hits) if panel[i]["ref_a"]["about_city"] == "mainly")
    jev[mainly] = {**jev[mainly], "about_city": "no"}  # one article Jev wrongly drops
    r1 = C.group_result(
        hits=hits, jev=jev, panel=panel, read=read, chance=chance, spec=spec, group="g"
    )
    r3 = C.group_result(
        hits={**hits, mainly: 3},
        jev=jev,
        panel=panel,
        read=read,
        chance=chance,
        spec=spec,
        group="g",
    )
    assert r3["about_city"]["recall"]["value"] < r1["about_city"]["recall"]["value"] < 1.0
    assert r3["draws"] == r1["draws"] + 2 and r3["kish_n"] < r1["kish_n"]


def test_the_check_needs_eight_cities_and_every_deciding_group():
    def good(group):
        return {"group": group, "passes": True, "finished": True, "panel_trusted": True}

    def bad(group, finished=True):
        return {"group": group, "passes": False, "finished": finished, "panel_trusted": True}

    assert C.city_passes([good("a"), good("b")]) and not C.city_passes([good("a"), bad("b")])
    assert not C.city_passes([])
    # The frozen list: ten cities, one of them (c8) decided by two language groups.
    deciding = {f"c{k}": [f"c{k}|x"] for k in range(10)} | {"c8": ["c8|x", "c8|y"]}
    by_city = {f"c{k}": [good(f"c{k}|x")] for k in range(8)}
    by_city |= {"c8": [good("c8|x"), bad("c8|y")], "c9": [bad("c9|x")]}
    out = C.check_passes(by_city, 8, deciding)
    assert out["verdict"] is True and len(out["passing"]) == 8
    by_city["c0"] = [bad("c0|x")]
    assert C.check_passes(by_city, 8, deciding)["verdict"] is False
    by_city["c0"] = [bad("c0|x", finished=False)]
    assert C.check_passes(by_city, 8, deciding)["verdict"] is None


# -- what the line can show -------------------------------------------------------------------
def test_the_simulated_kappa_is_the_gate_s_kappa():
    rng = np.random.default_rng(3)
    a, b = rng.random((6, 80)) < 0.3, rng.random((6, 80)) < 0.3
    got = C._kappa_rows(a, b)
    for k in range(6):
        want, _ = REF.cohen_kappa(list(a[k]), list(b[k]))
        assert got[k] == pytest.approx(want)
    same = np.ones((1, 10), dtype=bool)
    assert np.isnan(C._kappa_rows(same, same)[0])


def test_power_rises_with_quality_and_with_the_sample():
    mixes = {
        f"c{k}|x": {"safety": 0.15, "economy": 0.2, "housing": 0.1, "not_civic": 0.55}
        for k in range(10)
    }
    cities = {f"c{k}": [f"c{k}|x"] for k in range(10)}
    rule = {"min_kappa": 0.61, "min_reference_items": 10}

    def run(kappa, items):
        return C.power(
            mixes, cities, kappa=kappa, items=items, rule=rule, min_cities=8, sims=400, seed="s"
        )

    low, mid, high = run(0.5, 150), run(0.75, 150), run(0.95, 150)
    assert low["check_passes"] < mid["check_passes"] <= high["check_passes"]
    assert low["check_passes"] < 0.05 and high["check_passes"] > 0.95
    assert run(0.75, 300)["mean_cities_passing"] > mid["mean_cities_passing"]
    assert run(0.75, 150) == mid  # seeded
    # A labeler that is always right passes whenever an issue is judged at all.
    assert run(1.0, 150)["check_passes"] == 1.0
    with pytest.raises(ValueError, match="between 0 and 1"):
        run(1.2, 150)


# -- the steps, on a small pool in a temporary folder -----------------------------------------
@pytest.fixture
def folder(tmp_path, monkeypatch):
    """A work folder with a labeled pool for two cities, the pilot's item files, and a
    report file of its own, so no step touches the real ones."""
    work, docs = tmp_path / "work", tmp_path / "docs"
    (work / "jev").mkdir(parents=True)
    docs.mkdir()
    monkeypatch.setattr(R, "WORK", work)
    monkeypatch.setattr(J, "JEV_DIR", work / "jev")
    monkeypatch.setattr(RC, "CHECK_DIR", work / "jev" / "check")
    monkeypatch.setattr(RC, "REPORT", docs / "jev_check.json")
    monkeypatch.setattr(RC, "PAGE", docs / "JEV_CHECK.md")
    cats = ["safety", "economy", "housing", "not_civic", "culture"]
    pool = {"lviv": [], "tunis": []}
    for city, langs in (("lviv", ("ukr",)), ("tunis", ("fra", "eng"))):
        for lang in langs:
            n_out = 3 if lang != "eng" else 1
            for m in range(1, 7):
                for o in range(n_out):
                    for k in range(12 if lang != "eng" else 3):
                        i = f"{city}-{lang}-{m}-{o}-{k:02d}"
                        pool[city].append(
                            {
                                "item_id": i,
                                "city": city,
                                "city_name": city.title(),
                                "outlet": f"{lang}{o}.example",
                                "outlet_name": f"Outlet {o}",
                                "month": f"2024-{m:02d}",
                                "pdate": f"2024-{m:02d}-03",
                                "url": f"https://{lang}{o}.example/{i}",
                                "lang": lang,
                                "category": cats[k % len(cats)],
                                "tone": "neutral",
                            }
                        )

    def labeled(tag, cities=None):
        return [it for c in (cities or pool) for it in pool.get(c, [])]

    monkeypatch.setattr(R, "_labeled", labeled)
    j = {**J._cfg(), "cities": ["lviv", "tunis"]}
    monkeypatch.setattr(J, "_cfg", lambda: j)
    real = R.cfg()
    monkeypatch.setattr(
        R, "cfg", lambda: {**real, "validation": {**real["validation"], "min_language_items": 100}}
    )
    spec = copy.deepcopy(config.load("news_spec"))
    # The folder's line has its own two groups, so no group of the real line is set aside.
    spec["jev_check"]["sample"].update(items_per_group=20, draws_per_group=120, set_aside=[])
    spec["jev_check"]["power"].update(sims=50, kappas=[0.7], items_per_group=[150])
    monkeypatch.setattr(RC, "_spec", lambda: spec)
    used = [pool["lviv"][0], pool["lviv"][1]]
    for arm in "ABCD":
        rows = used if arm in "AB" else []
        (work / "jev" / f"items_{arm}.jsonl").write_text(
            "".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8"
        )
    return {"work": work, "docs": docs, "pool": pool, "used": {r["item_id"] for r in used}}


class _Args:
    workers = 2


ODD = ("1", "3", "5", "7", "9")


def _fake_fetch(unreadable=lambda i: i.endswith(ODD)):
    calls = []

    def fetch_all(items, out, **kw):
        calls.append([it["item_id"] for it in items])
        assert kw["robots"] is not None and kw["words"] == 1000
        have = (
            {json.loads(x)["item_id"] for x in out.read_text().splitlines()}
            if out.exists()
            else set()
        )
        out.parent.mkdir(parents=True, exist_ok=True)
        n = 0
        with out.open("a", encoding="utf-8") as fh:
            for it in items:
                if it["item_id"] in have:
                    continue
                bad = unreadable(it["item_id"])
                row = {
                    "item_id": it["item_id"],
                    "source": "none" if bad else "live",
                    "title": "" if bad else f"A headline for {it['item_id']}",
                    "summary": "",
                    "opening": "" if bad else f"text of {it['item_id']} " * 50,
                }
                fh.write(json.dumps(row) + "\n")
                n += 1
        return n

    return fetch_all, calls


def test_draw_fetch_and_freeze_on_a_small_pool(folder, monkeypatch, capsys):
    from och_pipeline.news import fetch

    RC.step_jev_check_draw(_Args())
    rep = json.loads((folder["docs"] / "jev_check.json").read_text())
    s = rep["sample"]
    # "eng" in Tunis has 18 items, under the 100 that make a language decide: not sampled.
    assert sorted(s["groups"]) == ["lviv|ukr", "tunis|fra"]
    assert s["groups"]["lviv|ukr"]["used_before"] == 2
    assert rep["version"]["jev"]["fingerprint"] == RC.version_now()["fingerprint"]
    order = R.read_jsonl(folder["work"] / "jev" / "check" / "order.jsonl")
    assert len(order) == 240 and C.order_hash(order) == s["order_sha256"]
    assert not ({r["item_id"] for r in order} & folder["used"])
    # Nothing private is in the report: no address and no item id.
    text = (folder["docs"] / "jev_check.json").read_text() + (
        folder["docs"] / "JEV_CHECK.md"
    ).read_text()
    assert "example" not in text and "lviv-ukr-1" not in text

    # A second draw rebuilds the same line; a changed pool is refused.
    RC.step_jev_check_draw(_Args())
    assert json.loads((folder["docs"] / "jev_check.json").read_text())["sample"] == s
    folder["pool"]["lviv"].append({**folder["pool"]["lviv"][5], "item_id": "new-one"})
    with pytest.raises(SystemExit, match="already frozen"):
        RC.step_jev_check_draw(_Args())
    folder["pool"]["lviv"].pop()

    with pytest.raises(SystemExit, match="not frozen"):
        RC.step_jev_check_freeze(_Args())
    fake, calls = _fake_fetch()
    monkeypatch.setattr(fetch, "fetch_all", fake)
    RC.step_jev_check_fetch(_Args())
    assert "every group has its articles" in capsys.readouterr().out
    assert len(calls) >= 2  # a first round, then top-ups for the unreadable ones
    asked = [i for c in calls for i in c]
    assert len(asked) == len(set(asked))  # no page is asked for twice

    RC.step_jev_check_freeze(_Args())
    rep = json.loads((folder["docs"] / "jev_check.json").read_text())
    f = rep["frozen"]
    sample = R.read_jsonl(folder["work"] / "jev" / "check" / "sample.jsonl")
    assert f["articles"] == 40 == len(sample) and f["sample_sha256"] == C.sample_hash(sample)
    assert all(not r["item_id"].endswith(ODD) for r in sample)
    g = f["groups"]["lviv|ukr"]
    assert g["articles"] == 20 and g["readable_draws"] == 20 + g["repeat_draws"]
    assert sum(g["unreadable_draws"].values()) > 0 and g["read_live"] == 20
    assert g["mean_words_jev_reads"] <= 300 and "text of" not in json.dumps(sample)

    # Freezing again gives the same sample; a page fetched again with other text is refused.
    RC.step_jev_check_freeze(_Args())
    pages = folder["work"] / "jev" / "check" / "pages.jsonl"
    rows = [json.loads(x) for x in pages.read_text().splitlines()]
    first = next(r for r in rows if r["item_id"] == sample[0]["item_id"])
    first["opening"] += " changed"
    pages.write_text("".join(json.dumps(r) + "\n" for r in rows))
    with pytest.raises(SystemExit, match="already frozen"):
        RC.step_jev_check_freeze(_Args())


def test_the_committed_report_and_the_spec_name_the_same_groups_set_aside():
    """A guard on the committed files: a group the spec sets aside is a group of the frozen
    line that was asked for twice, and once a sample is frozen the two lists are the same."""
    rep = json.loads(RC.REPORT.read_text(encoding="utf-8"))
    named = sorted(config.load("news_spec")["jev_check"]["sample"].get("set_aside") or [])
    assert set(named) <= set(rep["sample"]["groups"])
    assert set(named) <= set(rep["sample"].get("asked_again") or {})
    if rep.get("frozen"):
        assert named == sorted(rep["frozen"].get("set_aside") or {})
        assert not set(named) & set(rep["frozen"]["groups"])


# -- a line that runs out: the second ask, and a group set aside -------------------------------
def _fetch_like_the_real_one(kind):
    """A stand-in for ``fetch.fetch_all`` that keeps its habit with a site whose rules could
    not be read: at the start of every call those rows are taken out of the file (all but
    the ones named in ``keep``), and only the articles handed in are asked for.
    ``kind(item_id)`` says what an article's page does: "ok", "bad" (asked for, no text) or
    "norules"."""
    calls = []

    def fetch_all(items, out, **kw):
        calls.append([it["item_id"] for it in items])
        rows = [json.loads(x) for x in out.read_text().splitlines()] if out.exists() else []
        rows = [
            r
            for r in rows
            if r.get("skipped") != "robots_unreachable" or r["item_id"] in kw.get("keep", ())
        ]
        have = {r["item_id"] for r in rows}
        n = 0
        for it in items:
            i = it["item_id"]
            if i in have:
                continue
            k = kind(i)
            row = {
                "item_id": i,
                "source": "live" if k == "ok" else "none",
                "title": f"A headline for {i}" if k == "ok" else "",
                "summary": "",
                "opening": f"text of {i} " * 50 if k == "ok" else "",
            }
            if k == "norules":
                row["skipped"] = "robots_unreachable"
            rows.append(row)
            n += 1
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        return n

    return fetch_all, calls


class _Again(_Args):
    def __init__(self, *groups):
        self.again = list(groups)


def _line_ids(folder, group):
    order = R.read_jsonl(folder["work"] / "jev" / "check" / "order.jsonl")
    return {r["item_id"] for r in order if r["group"] == group and r["item_id"]}


def test_a_site_whose_rules_cannot_be_read_does_not_keep_its_line_open(folder, monkeypatch, capsys):
    """Found on the real fetch: Tunis's English line, nearly all from one site whose
    robots.txt never answered, kept coming back "not asked for yet". Each round took the
    earlier rounds' rows for that site out of the file and wrote back only its own."""
    from och_pipeline.news import fetch

    RC.step_jev_check_draw(_Args())
    fake, _calls = _fetch_like_the_real_one(lambda i: "norules" if "tunis" in i else "ok")
    monkeypatch.setattr(fetch, "fetch_all", fake)
    RC.step_jev_check_fetch(_Args())
    said = capsys.readouterr().out
    assert "the line ran out" in said and "tunis|fra (0 of 20)" in said
    assert "not settled yet" not in said
    rows = RC._rows_of(RC.PAGES)
    assert _line_ids(folder, "tunis|fra") <= set(rows)  # every article of it has its row
    with pytest.raises(SystemExit, match=r"tunis\|fra \(0 of 20; 0 not asked for yet"):
        RC.step_jev_check_freeze(_Args())


def test_a_line_that_ran_out_is_asked_for_once_more_and_the_first_ask_stays_on_record(
    folder, monkeypatch, capsys
):
    from och_pipeline.news import fetch

    RC.step_jev_check_draw(_Args())
    first, _ = _fetch_like_the_real_one(lambda i: "bad" if "tunis" in i else "ok")
    monkeypatch.setattr(fetch, "fetch_all", first)
    RC.step_jev_check_fetch(_Args())
    assert "the line ran out" in capsys.readouterr().out
    pages = folder["work"] / "jev" / "check" / "pages.jsonl"
    before = pages.read_bytes()

    # Only a line that ran out, and only a group of the frozen line.
    with pytest.raises(SystemExit, match="has not run out"):
        RC.step_jev_check_fetch(_Again("lviv|ukr"))
    with pytest.raises(SystemExit, match="not a group of the frozen line"):
        RC.step_jev_check_fetch(_Again("tunis|ara"))
    assert not (folder["work"] / "jev" / "check" / "pages_again.jsonl").exists()

    second, calls = _fetch_like_the_real_one(lambda i: "bad" if i.endswith(ODD) else "ok")
    monkeypatch.setattr(fetch, "fetch_all", second)
    RC.step_jev_check_fetch(_Again("tunis|fra"))
    assert "every group has its articles" in capsys.readouterr().out
    asked = {i for c in calls for i in c}
    assert asked <= _line_ids(folder, "tunis|fra")  # nothing of the full group is asked again
    assert pages.read_bytes() == before  # the first ask's file is not written by the second
    rep = json.loads((folder["docs"] / "jev_check.json").read_text())
    record = rep["sample"]["asked_again"]["tunis|fra"]["first_ask"]
    assert record["readable"] == 0 and record["asked_for"] == record["articles_in_line"]
    assert record["not_readable_by_reason"] == {"not_readable": record["asked_for"]}
    # Saying it again changes nothing, and a plain run goes on with the second ask.
    RC.step_jev_check_fetch(_Again("tunis|fra"))
    RC.step_jev_check_fetch(_Args())
    assert json.loads((folder["docs"] / "jev_check.json").read_text()) == rep

    RC.step_jev_check_freeze(_Args())
    rep = json.loads((folder["docs"] / "jev_check.json").read_text())
    f = rep["frozen"]
    assert f["articles"] == 40 and f["set_aside"] == {}
    assert f["groups"]["tunis|fra"]["read_on_second_ask"] == 20
    assert f["groups"]["lviv|ukr"]["read_on_second_ask"] == 0
    got = RC.frozen_sample()  # the text is read from whichever ask read it
    assert len(got["pages"]) == 40 and all(p["opening"] for p in got["pages"].values())
    page = (folder["docs"] / "JEV_CHECK.md").read_text()
    assert "asked for once more" in page and "Read on the second ask: tunis|fra, 20" in page
    assert page == RC.render(rep)
    with pytest.raises(SystemExit, match="already frozen"):
        RC.step_jev_check_fetch(_Again("tunis|fra"))


def test_a_second_ask_never_replaces_a_page_the_first_ask_read(folder):
    check = folder["work"] / "jev" / "check"
    check.mkdir(parents=True)
    good = {"item_id": "a", "source": "live", "title": "A headline for a", "opening": "first"}
    bad = {"item_id": "b", "source": "none", "title": "", "opening": ""}
    (check / "pages.jsonl").write_text(json.dumps(good) + "\n" + json.dumps(bad) + "\n")
    (check / "pages_again.jsonl").write_text(
        json.dumps({**good, "opening": "other text"})
        + "\n"
        + json.dumps({**bad, "title": "A headline for b", "opening": "second", "source": "live"})
        + "\n"
    )
    pages = RC._pages()
    assert pages["a"]["opening"] == "first" and pages["b"]["opening"] == "second"
    assert RC._state() == {"a": C.READABLE, "b": C.READABLE}


def test_a_group_short_after_both_asks_is_frozen_without_only_when_the_spec_names_it(
    folder, monkeypatch, capsys
):
    from och_pipeline.news import fetch

    RC.step_jev_check_draw(_Args())
    nothing, _ = _fetch_like_the_real_one(lambda i: "norules" if "tunis" in i else "ok")
    monkeypatch.setattr(fetch, "fetch_all", nothing)
    RC.step_jev_check_fetch(_Args())
    sample_rule = RC._spec()["jev_check"]["sample"]
    # Named after one ask only: refused. Setting aside is not a way round the second ask.
    sample_rule["set_aside"] = ["tunis|fra"]
    with pytest.raises(SystemExit, match="asked twice: no"):
        RC.step_jev_check_freeze(_Args())
    sample_rule["set_aside"] = []
    RC.step_jev_check_fetch(_Again("tunis|fra"))
    assert "the line ran out" in capsys.readouterr().out
    with pytest.raises(SystemExit, match="not frozen: tunis"):
        RC.step_jev_check_freeze(_Args())  # short after both asks, and not named: no freeze
    sample_rule["set_aside"] = ["lviv|ukr"]
    with pytest.raises(SystemExit, match="has not run out on both asks"):
        RC.step_jev_check_freeze(_Args())  # a full group cannot be set aside
    sample_rule["set_aside"] = ["tunis|ara"]
    with pytest.raises(SystemExit, match="not a group of the frozen line"):
        RC.step_jev_check_freeze(_Args())

    sample_rule["set_aside"] = ["tunis|fra"]
    RC.step_jev_check_freeze(_Args())
    rep = json.loads((folder["docs"] / "jev_check.json").read_text())
    f = rep["frozen"]
    assert f["articles"] == 20 and sorted(f["groups"]) == ["lviv|ukr"]
    aside = f["set_aside"]["tunis|fra"]
    assert aside["readable_articles"] == 0 and aside["unreadable_articles"] > 20
    assert RC.set_aside_groups() == ["tunis|fra"]
    assert RC.deciding_groups() == {"lviv": ["lviv|ukr"], "tunis": ["tunis|fra"]}
    assert "**Set aside: tunis|fra.**" in (folder["docs"] / "JEV_CHECK.md").read_text()
    assert len(RC.frozen_sample()["sample"]) == 20
    # The verdict then counts Tunis as a city that cannot pass, not as one still open.
    out = C.check_passes({}, 2, RC.deciding_groups(), set_aside=RC.set_aside_groups())
    assert out["not_sampled"] == ["tunis"] and out["verdict"] is False
    # What the line can show is then worked out with Tunis never passing.
    RC._spec()["jev_check"]["pass"]["min_cities"] = 1
    RC.step_jev_check_power(_Args())
    rep = json.loads((folder["docs"] / "jev_check.json").read_text())
    pw = rep["power"]
    wa = pw["with_groups_set_aside"]
    assert wa["groups"] == ["tunis|fra"] and wa["cities_that_cannot_pass"] == ["tunis"]
    assert wa["cities_left"] == 1 and wa["min_cities"] == 1
    assert len(wa["rows"]) == len(pw["rows"])
    for whole, less in zip(pw["rows"], wa["rows"], strict=True):
        assert less["true_kappa"] == whole["true_kappa"]
        assert less["check_passes"] <= whole["check_passes"]
        assert less["mean_cities_passing"] <= whole["mean_cities_passing"] <= 2
    page = (folder["docs"] / "JEV_CHECK.md").read_text()
    assert "only when 1 of the other 1 cities do" in page and page == RC.render(rep)
    # Which groups are sampled is frozen with the sample.
    sample_rule["set_aside"] = []
    with pytest.raises(SystemExit, match="set_aside no longer names"):
        RC.frozen_sample()
    with pytest.raises(SystemExit, match="not frozen: tunis"):
        RC.step_jev_check_freeze(_Args())


def test_the_fetch_refuses_a_line_that_is_not_the_frozen_one(folder, monkeypatch):
    RC.step_jev_check_draw(_Args())
    path = folder["work"] / "jev" / "check" / "order.jsonl"
    rows = R.read_jsonl(path)
    rows[3]["item_id"] = rows[4]["item_id"]
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    with pytest.raises(SystemExit, match="not the frozen one"):
        RC.step_jev_check_fetch(_Args())
    path.unlink()
    with pytest.raises(SystemExit, match="order.jsonl is missing"):
        RC.step_jev_check_freeze(_Args())


def test_the_draw_needs_the_item_files_of_what_was_used_before(folder):
    (folder["work"] / "jev" / "items_C.jsonl").unlink()
    with pytest.raises(SystemExit, match="items_C.jsonl is missing"):
        RC.step_jev_check_draw(_Args())
    assert not (folder["docs"] / "jev_check.json").exists()


def test_power_step_writes_a_row_per_setting(folder):
    with pytest.raises(SystemExit, match="no frozen line"):
        RC.step_jev_check_power(_Args())
    RC.step_jev_check_draw(_Args())
    RC.step_jev_check_power(_Args())
    rep = json.loads((folder["docs"] / "jev_check.json").read_text())
    (row,) = rep["power"]["rows"]
    assert row["items_per_group"] == 150 and row["true_kappa"] == 0.7
    assert 0 <= row["check_passes"] <= 1
    assert "What the category line can show" in (folder["docs"] / "JEV_CHECK.md").read_text()


# -- the quote --------------------------------------------------------------------------------
def test_the_audit_count_is_the_design_s_own():
    from och_pipeline.news import tiebreak

    for n, t in ((150, 0), (150, 15), (150, 38), (150, 75), (150, 150), (40, 3), (7, 0)):
        ids = [f"i{k}" for k in range(n)]
        got = tiebreak.audit({"g": ids}, ids[:t], rate=0.10, min_reads=50, seed="s")
        assert C.audit_count(n, t, 0.10, 50) == got["groups"]["g"]["audited"]


def _trial(n=4, hard=1):
    return [
        {
            "bytes": 10_000,
            "triggered": k < hard,
            "tokens": {
                "a": (3000, 200),
                "c": (2000, 50),
                "b": (2200, 20_000 if k < hard else 6000 + 1000 * k),
            },
        }
        for k in range(n)
    ]


def _cost(role, tin, tout, batch):
    pin, pout = {"a": (8, 40), "c": (8, 40), "b": (3, 15)}[role]
    return (tin * pin + tout * pout) / 1e6 * (0.5 if batch else 1.0)


def test_the_panel_quote_is_the_trial_s_tokens_on_the_sample_s_bytes():
    groups = {"g1": [10_000] * 150, "g2": [20_000] * 150}
    q = C.panel_quote(
        _trial(),
        groups,
        always=["a", "c"],
        third="b",
        cost=_cost,
        differ=[0.10, 0.50],
        rate=0.10,
        min_reads=50,
        level=0.95,
        draws=200,
        seed="s",
    )
    low = q["0.10"]
    # 300 articles, 4.5 million bytes; a: 0.3 tokens a byte in, 200 out an article.
    assert low["a"]["requests"] == 300
    assert low["a"]["input_tokens"] == pytest.approx(1_350_000)
    assert low["a"]["standard_usd"] == pytest.approx((1_350_000 * 8 + 300 * 200 * 40) / 1e6)
    assert low["a"]["batch_usd"] == pytest.approx(low["a"]["standard_usd"] / 2)
    # The tie-breaker: 15 triggered and 35 audited a group at 10%; 75 and 8 at 50%.
    assert low["b"]["requests"] == 100 and q["0.50"]["b"]["requests"] == 166
    tin = 50 * 10_000 * 0.22 + 50 * 20_000 * 0.22
    tout = 2 * (15 * 20_000 + 35 * 8000)  # the three easy trial items average 8,000
    assert low["b"]["input_tokens"] == pytest.approx(tin)
    assert low["b"]["output_tokens"] == pytest.approx(tout)
    assert low["b"]["batch_usd"] == pytest.approx((tin * 3 + tout * 15) / 1e6 / 2)
    assert low["total"]["batch_usd"] == pytest.approx(sum(low[r]["batch_usd"] for r in "acb"))
    # In two stages: stage 1 is the two that read everything, the same at every share, with
    # its own bound; stage 2 is the tie-breaker's line; the two make the total.
    for kind in ("batch_usd", "standard_usd"):
        one = low["stage_one"]
        assert one[kind] == pytest.approx(low["a"][kind] + low["c"][kind])
        assert one[kind] + low["b"][kind] == pytest.approx(low["total"][kind])
        assert one[kind + "_upper"] >= one[kind] - 1e-9
        assert one[kind + "_upper"] <= low["total"][kind + "_upper"] + 1e-9
    assert q["0.50"]["stage_one"] == low["stage_one"]
    # The two models that read everything cost the same whatever the share.
    assert q["0.50"]["a"] == low["a"] and q["0.50"]["c"] == low["c"]
    assert q["0.50"]["b"]["batch_usd"] > low["b"]["batch_usd"]
    # Trial items that all cost the same leave a's bound at its figure; b's moves with how
    # many hard items a resample holds.
    assert low["a"]["batch_usd_upper"] == pytest.approx(low["a"]["batch_usd"])
    assert low["b"]["batch_usd_upper"] > low["b"]["batch_usd"]
    again = C.panel_quote(
        _trial(), groups, always=["a", "c"], third="b", cost=_cost, differ=[0.10],
        rate=0.10, min_reads=50, level=0.95, draws=200, seed="s",
    )  # fmt: skip
    assert again["0.10"] == low
    with pytest.raises(ValueError, match="no trial rows"):
        C.panel_quote(
            [], groups, always=["a", "c"], third="b", cost=_cost, differ=[0.1],
            rate=0.1, min_reads=50, level=0.95, draws=10, seed="s",
        )  # fmt: skip


def test_a_trial_with_no_hard_item_prices_every_read_at_the_mean():
    rates = C._trial_rates(_trial(hard=0), ["a", "c", "b"], "b")
    assert rates["b"]["out_hard"] == rates["b"]["out_easy"] == rates["b"]["out"] == 7500


def _trial_files(folder, monkeypatch):
    """A four-item panel trial and a tuning run's answers, in the temporary folder."""
    from och_pipeline.news import run_panel as RP

    panel = folder["work"] / "panel"
    panel.mkdir()
    monkeypatch.setattr(RP, "ITEMS", panel / "trial_items.jsonl")
    monkeypatch.setattr(RP, "ANSWERS", panel / "trial_answers.jsonl")
    monkeypatch.setattr(TUNE, "TUNE_DIR", folder["work"] / "jev" / "tune")
    items, answers = [], []
    for k in range(4):
        items.append(
            {
                "item_id": f"t{k}",
                "city": "lviv",
                "city_name": "Lviv",
                "outlet_name": "Outlet",
                "lang_group": "ukr",
                "headline": f"Trial headline {k}",
                "text": "trial words " * 300,
            }
        )
        for role, effort, tin, tout in (
            ("ref_a", "high", 2600, 200),
            ("ref_a", "xhigh", 2600, 300),
            ("ref_c", "high", 1700, 50),
            ("ref_b", "xhigh", 1800, 20_000 if k == 0 else 6000),
            ("ref_b", "high", 1800, 1500),
        ):
            answers.append(
                {
                    "item_id": f"t{k}",
                    "role": role,
                    "effort": effort,
                    "input_tokens": tin,
                    "output_tokens": tout,
                    "about_city": "mainly",
                    # The two that read everything differ on the first item only.
                    "category": "housing" if (k, role) != (0, "ref_c") else "economy",
                    "tone": "neutral",
                }
            )
    RP.ITEMS.write_text("".join(json.dumps(r) + "\n" for r in items), encoding="utf-8")
    RP.ANSWERS.write_text("".join(json.dumps(r) + "\n" for r in answers), encoding="utf-8")
    tuned = [
        {
            "item_id": f"u{k}",
            "city": "lviv",
            "city_name": "Lviv",
            "outlet_name": "Outlet",
            "page_title": f"Tuned headline {k}",
            "summary": "",
            "text": "tuned words " * 150,
            "option_set": "v2",
        }
        for k in range(3)
    ]
    monkeypatch.setattr(TUNE, "tune_items", lambda arm: tuned)
    TUNE.TUNE_DIR.mkdir(parents=True)
    (TUNE.TUNE_DIR / "answers_T4.jsonl").write_text(
        "".join(json.dumps({"item_id": f"u{k}", "input_tokens": 2400}) + "\n" for k in range(2)),
        encoding="utf-8",
    )


def test_the_quote_step_prices_the_frozen_sample_and_shows_no_text(folder, monkeypatch):
    from och_pipeline.news import fetch
    from och_pipeline.news import models as M

    _trial_files(folder, monkeypatch)
    RC.step_jev_check_draw(_Args())
    with pytest.raises(SystemExit, match="no frozen sample"):
        RC.step_jev_check_quote(_Args())
    fake, _calls = _fake_fetch()
    monkeypatch.setattr(fetch, "fetch_all", fake)
    RC.step_jev_check_fetch(_Args())
    RC.step_jev_check_freeze(_Args())
    RC.step_jev_check_quote(_Args())
    rep = json.loads((folder["docs"] / "jev_check.json").read_text())
    q = rep["quote"]
    assert q["articles"] == 40 and q["groups"] == 2
    assert q["sample_sha256"] == rep["frozen"]["sample_sha256"]
    assert q["trial"] == {
        "items": 4,
        "left_out": 0,
        "triggered": 1,
        "mean_bytes_sent": q["trial"]["mean_bytes_sent"],
    }
    assert q["reads_all"] == ["ref_a", "ref_c"] and q["tie_breaker"] == "ref_b"
    assert q["models"]["ref_b"] == {"model": M.role("ref_b")["model"], "effort": "xhigh"}
    assert sorted(q["panel"]) == ["0.10", "0.25", "0.50"]
    for by in q["panel"].values():
        assert by["ref_a"]["requests"] == by["ref_c"]["requests"] == 40
        # 20 articles a group: the audit tops every group up to all 20 (under the 50 reads).
        assert by["ref_b"]["requests"] == 40
        for kind in ("batch_usd", "standard_usd"):
            parts = sum(by[r][kind] for r in ("ref_a", "ref_c", "ref_b"))
            assert by["total"][kind] == pytest.approx(parts, abs=0.02)
            first = by["ref_a"][kind] + by["ref_c"][kind]
            assert by["stage_one"][kind] == pytest.approx(first, abs=0.02)
        assert by["ref_a"]["batch_usd"] == pytest.approx(by["ref_a"]["standard_usd"] / 2, abs=0.01)
    # The role that prices cache writes costs more if the setting does not take effect.
    wr = q["if_cache_writes_are_billed"]["ref_c"]
    assert wr["standard_usd"] >= q["panel"]["0.10"]["ref_c"]["standard_usd"]
    # Jev: priced from the two tuning answers that were billed, on the sample's own requests.
    j = q["jev"]
    assert j["requests"] == 40 and j["tuning_answers_measured"] == 2
    assert j["input_tokens"] == pytest.approx(
        j["bytes_sent"] * j["tokens_per_byte_in_tuning"], rel=0.01
    )
    assert 0 < j["usd"] <= j["usd_if_every_byte_were_a_token"]
    text = (folder["docs"] / "jev_check.json").read_text() + (
        folder["docs"] / "JEV_CHECK.md"
    ).read_text()
    assert "What the check would cost" in text and "Batch price" in text
    # The two stages are on the page: stage 1 is one figure at every share, and the last
    # row is the total above.
    page = (folder["docs"] / "JEV_CHECK.md").read_text().splitlines()
    assert "### In two stages" in page
    (one,) = [ln for ln in page if ln.startswith("| Stage 1, batch price |")]
    cells = [c.strip() for c in one.strip("|").split("|")][1:]
    assert len(cells) == 3 and len(set(cells)) == 1
    money = q["panel"]["0.10"]["stage_one"]["batch_usd"] + j["usd"]
    assert cells[0].startswith(f"${money:,.2f} (")
    (both,) = [ln for ln in page if ln.startswith("| **Both, batch price** |")]
    (total,) = [
        ln for ln in page[: page.index("### Standard price")] if ln.startswith("| **Total** |")
    ]
    assert both.split("|")[2:] == total.split("|")[2:]
    for private in ("example", "text of", "A headline for", "trial words", "Trial headline"):
        assert private not in text
    # A sample file that is not the frozen one is refused.
    path = folder["work"] / "jev" / "check" / "sample.jsonl"
    rows = R.read_jsonl(path)
    rows[0]["hits"] += 1
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    with pytest.raises(SystemExit, match="not the frozen sample"):
        RC.step_jev_check_quote(_Args())


def test_the_quote_step_needs_the_tuning_run_s_answers(folder, monkeypatch):
    from och_pipeline.news import fetch

    _trial_files(folder, monkeypatch)
    (TUNE.TUNE_DIR / "answers_T4.jsonl").write_text("", encoding="utf-8")
    RC.step_jev_check_draw(_Args())
    fake, _calls = _fake_fetch()
    monkeypatch.setattr(fetch, "fetch_all", fake)
    RC.step_jev_check_fetch(_Args())
    RC.step_jev_check_freeze(_Args())
    with pytest.raises(SystemExit, match="no stored answers"):
        RC.step_jev_check_quote(_Args())
    assert "quote" not in json.loads((folder["docs"] / "jev_check.json").read_text())


def test_a_trial_item_one_model_did_not_answer_is_left_out_and_counted(folder, monkeypatch):
    from och_pipeline import config as cfg_mod
    from och_pipeline.news import run_panel as RP
    from och_pipeline.news import tiebreak

    _trial_files(folder, monkeypatch)
    rows = [
        r
        for r in R.read_jsonl(RP.ANSWERS)
        if (r["item_id"], r["role"], r["effort"]) != ("t3", "ref_b", "xhigh")
    ]
    RP.ANSWERS.write_text("".join(json.dumps(r) + "\n" for r in rows))
    tb = tiebreak.check_design(cfg_mod.load("news_spec"))
    trial, left = RC.trial_rows("system", tb["always"], tb["tie_breaker"], tb["trigger_fields"])
    assert len(trial) == 3 and left == 1 and [r["triggered"] for r in trial] == [True, False, False]
    assert trial[0]["tokens"] == {
        "ref_a": (2600, 200),
        "ref_c": (1700, 50),
        "ref_b": (1800, 20_000),
    }
