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


def _sample(n=150, jev_error=0, split_every=0, seed=5):
    """A group of ``n`` articles. The panel's two readers agree except on every
    ``split_every``-th article, where the tie-breaker reads and sides with the first. Jev
    gives the reference label except on the first ``jev_error`` articles."""
    import random

    rng = random.Random(seed)
    labels = ["safety"] * 30 + ["economy"] * 30 + ["housing"] * 20 + ["not_civic"] * 70
    hits, jev, panel, read, chance = {}, {}, {}, set(), {}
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
            row["ref_b"] = dict(a)
            read.add(i)
            chance[i] = 1.0
        panel[i] = row
        wrong = k < jev_error
        jev[i] = {
            "category": ("health" if wrong else cat),
            "about_city": "yes" if about == "mainly" else "no",
        }
    # the audit: the tie-breaker also read 50 of the rest, agreeing with the others
    rest = [i for i in hits if i not in read]
    for i in rest[:50]:
        panel[i]["ref_b"] = dict(panel[i]["ref_a"])
        read.add(i)
        chance[i] = 50 / len(rest)
    for i in rest[50:]:
        chance[i] = 50 / len(rest)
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
    assert r["tie_breaker_read"] == 15 + 50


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
    spec = _spec()
    spec["jev_check"]["pass"]["bootstrap"]["draws"] = 40
    r = C.group_result(
        hits=hits, jev=jev, panel=panel, read=read, chance=chance, spec=spec, group="g"
    )
    assert not r["panel_trust"]["category"]["trusted"] and not r["judged"] and not r["passes"]
    out = C.check_passes({"city": [r]}, 1)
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
    assert C.check_passes({"a": [r]}, 1)["verdict"] is None  # could still pass once finished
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
    good, bad = (
        {"passes": True, "finished": True, "panel_trusted": True},
        {
            "passes": False,
            "finished": True,
            "panel_trusted": True,
        },
    )
    assert C.city_passes([good, good]) and not C.city_passes([good, bad])
    assert not C.city_passes([])
    by_city = {f"c{k}": [good] for k in range(8)} | {"c8": [good, bad], "c9": [bad]}
    out = C.check_passes(by_city, 8)
    assert out["verdict"] is True and len(out["passing"]) == 8
    by_city["c0"] = [bad]
    assert C.check_passes(by_city, 8)["verdict"] is False
    by_city["c0"] = [{"passes": False, "finished": False, "panel_trusted": True}]
    assert C.check_passes(by_city, 8)["verdict"] is None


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
    spec["jev_check"]["sample"].update(items_per_group=20, draws_per_group=120)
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
