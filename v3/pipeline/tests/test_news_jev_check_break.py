"""Break and security pass on the Jev check prep (PR 79): each test failed on 1e3863a0 before
its fix, except the one marked as a guard.

No model call and no network: the steps run on the small pool of ``test_news_jev_check``,
with its stand-in for the fetcher.
"""

from __future__ import annotations

import copy
import json
import random
import re
import statistics

import pytest

from och_pipeline import config
from och_pipeline.news import jev_check as C
from och_pipeline.news import panel as P
from och_pipeline.news import run as R
from och_pipeline.news import run_jev_check as RC
from och_pipeline.news import run_jev_tune as TUNE
from och_pipeline.news import tiebreak

from .test_news_jev_check import _Args, _fake_fetch, _trial_files, folder  # noqa: F401


def _check_dir(folder):  # noqa: F811
    return folder["work"] / "jev" / "check"


def _report(folder) -> dict:  # noqa: F811
    return json.loads((folder["docs"] / "jev_check.json").read_text())


def _write(path, rows) -> None:
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def _fetch(monkeypatch, **kw):
    """Run the fetch step on the stand-in fetcher. The real one is never reached, whatever
    the step does."""
    from och_pipeline.news import fetch

    fake, calls = _fake_fetch(**kw)
    monkeypatch.setattr(fetch, "fetch_all", fake)
    RC.step_jev_check_fetch(_Args())
    return calls


def _through_freeze(folder, monkeypatch) -> None:  # noqa: F811
    RC.step_jev_check_draw(_Args())
    _fetch(monkeypatch)
    RC.step_jev_check_freeze(_Args())


# -- the page ---------------------------------------------------------------------------------
def _tables(page: str) -> list[list[str]]:
    out, cur = [], []
    for line in [*page.splitlines(), ""]:
        if line.startswith("|"):
            cur.append(line)
        elif cur:
            out.append(cur)
            cur = []
    return out


def _cells(row: str) -> int:
    """The cells a Markdown table row has: one fewer than its pipes, not counting a pipe
    written with a backslash before it."""
    return len(re.findall(r"(?<!\\)\|", row)) - 1


def test_every_table_row_on_the_page_has_as_many_cells_as_its_header(folder, monkeypatch):  # noqa: F811
    """A group is named ``city|language``. Written into a table cell as it is, the bar splits
    the cell: every number of the row then sits one column to the right of its header and
    the last one is dropped."""
    _trial_files(folder, monkeypatch)
    _through_freeze(folder, monkeypatch)
    RC.step_jev_check_power(_Args())
    RC.step_jev_check_quote(_Args())
    page = (folder["docs"] / "JEV_CHECK.md").read_text()
    tables = _tables(page)
    # The line, the sample, the power table, the two price tables and the two stages.
    assert len(tables) == 6
    for rows in tables:
        assert {_cells(r) for r in rows} == {_cells(rows[0])}, rows[0]
    assert "| lviv\\|ukr |" in page  # the group's name is still there, as one cell


def test_the_committed_page_has_whole_tables():
    tables = _tables(RC.PAGE.read_text(encoding="utf-8"))
    assert tables
    for rows in tables:
        assert {_cells(r) for r in rows} == {_cells(rows[0])}, rows[0]


def test_the_committed_page_is_what_the_committed_report_renders_to():
    """A guard, not a bug found: the page is written by the steps from the report, so a
    change to how it is drawn has to come with the page drawn again."""
    rep = json.loads(RC.REPORT.read_text(encoding="utf-8"))
    assert RC.PAGE.read_text(encoding="utf-8") == RC.render(rep)


# -- what was frozen with the line ------------------------------------------------------------
def _another_version(monkeypatch) -> None:
    """The tuned arm now reads 301 words, and news_spec.yml was given the new fingerprint: a
    deliberate new version, which ``frozen_version`` accepts."""
    t = copy.deepcopy(TUNE._tcfg())
    t["arms"]["T4"]["words"] = 301
    monkeypatch.setattr(TUNE, "_tcfg", lambda: t)
    RC._spec()["jev_check"]["version"]["fingerprint"] = RC.version_now()["fingerprint"]


def test_a_version_changed_after_the_draw_stops_every_later_step(folder, monkeypatch):  # noqa: F811
    """A changed version needs a new check with its own sample. The later steps compared the
    config with news_spec.yml only, so a version changed in both went on with the old line
    and the report kept naming the old version beside the new sample."""
    _trial_files(folder, monkeypatch)
    RC.step_jev_check_draw(_Args())
    _fetch(monkeypatch)
    old_cfg, spec = TUNE._tcfg, RC._spec()["jev_check"]["version"]
    drawn_for = spec["fingerprint"]
    _another_version(monkeypatch)
    assert RC.frozen_version()["jev"]["fingerprint"] != drawn_for
    for step in (RC.step_jev_check_draw, RC.step_jev_check_freeze):
        with pytest.raises(SystemExit, match="another version"):
            step(_Args())
    with pytest.raises(SystemExit, match="another version"):
        _fetch(monkeypatch)
    rep = _report(folder)
    assert "frozen" not in rep and rep["version"]["jev"]["fingerprint"] == drawn_for
    # Back on the version the line was drawn for, the sample freezes; then the quote too
    # refuses another version.
    monkeypatch.setattr(TUNE, "_tcfg", old_cfg)
    spec["fingerprint"] = drawn_for
    RC.step_jev_check_freeze(_Args())
    _another_version(monkeypatch)
    with pytest.raises(SystemExit, match="another version"):
        RC.step_jev_check_quote(_Args())
    with pytest.raises(SystemExit, match="another version"):
        RC.frozen_sample()
    assert "quote" not in _report(folder)


def test_a_sample_rule_changed_after_the_draw_stops_every_later_step(folder, monkeypatch):  # noqa: F811
    RC.step_jev_check_draw(_Args())
    _fetch(monkeypatch)
    s = RC._spec()["jev_check"]["sample"]
    # 10 a group now, where the line was drawn and committed for 20: the freeze took 10 and
    # the report went on saying 20.
    s["items_per_group"] = 10
    for step in (RC.step_jev_check_draw, RC.step_jev_check_freeze):
        with pytest.raises(SystemExit, match="items_per_group"):
            step(_Args())
    with pytest.raises(SystemExit, match="items_per_group"):
        _fetch(monkeypatch)
    assert "frozen" not in _report(folder)
    # Another seed: the fetch went on with the old line under the new seed's name.
    s["items_per_group"] = 20
    s["seed"] = "another-seed"
    with pytest.raises(SystemExit, match="seed"):
        _fetch(monkeypatch)
    with pytest.raises(SystemExit, match="seed"):
        RC.step_jev_check_draw(_Args())
    s["seed"] = _report(folder)["sample"]["seed"]
    RC.step_jev_check_freeze(_Args())  # the rule it was drawn under: frozen as before
    assert _report(folder)["frozen"]["articles"] == 40


def test_a_line_without_its_candidate_rows_is_refused_in_words(folder, monkeypatch):  # noqa: F811
    """candidates.jsonl holds each article's address. It is not under the line's hash, so a
    file from another draw, or one that lost rows, has to be noticed here."""
    RC.step_jev_check_draw(_Args())
    path = _check_dir(folder) / "candidates.jsonl"
    rows = R.read_jsonl(path)
    _write(path, [])
    with pytest.raises(SystemExit, match="candidates.jsonl"):
        _fetch(monkeypatch)
    assert not (_check_dir(folder) / "pages.jsonl").exists()
    # A row that says another outlet than the line drew the article from.
    _write(path, [{**rows[0], "outlet": "another.example"}, *rows[1:]])
    with pytest.raises(SystemExit, match="candidates.jsonl"):
        _fetch(monkeypatch)
    with pytest.raises(SystemExit, match="candidates.jsonl"):
        RC.step_jev_check_freeze(_Args())
    _write(path, rows)
    _fetch(monkeypatch)
    RC.step_jev_check_freeze(_Args())


def test_the_quote_reads_only_the_frozen_text(folder, monkeypatch):  # noqa: F811
    """ "Jev and the panel must read the frozen text, never a page fetched again." The quote
    checked the sample's rows against the frozen hash and then read whatever the pages file
    held for them."""
    _trial_files(folder, monkeypatch)
    _through_freeze(folder, monkeypatch)
    sample = R.read_jsonl(_check_dir(folder) / "sample.jsonl")
    got = RC.frozen_sample()
    assert [r["item_id"] for r in got["sample"]] == [r["item_id"] for r in sample]
    assert set(got["pages"]) == set(got["cands"]) == {r["item_id"] for r in sample}
    pages = _check_dir(folder) / "pages.jsonl"
    rows = R.read_jsonl(pages)
    first = sample[0]["item_id"]
    _write(pages, [{**r, "opening": r["opening"] + " added later"} for r in rows])
    with pytest.raises(SystemExit, match="not the frozen text"):
        RC.step_jev_check_quote(_Args())
    _write(pages, [r for r in rows if r["item_id"] != first])
    with pytest.raises(SystemExit, match="not the frozen text"):
        RC.step_jev_check_quote(_Args())
    assert "quote" not in _report(folder)
    _write(pages, rows)
    RC.step_jev_check_quote(_Args())
    assert _report(folder)["quote"]["articles"] == 40


def test_a_quote_without_the_panel_trial_stops_in_words(folder, monkeypatch):  # noqa: F811
    """The trial's answers are what the panel is priced from. Without them the step ended in
    a traceback from deep inside the pricing."""
    from och_pipeline.news import run_panel as RP

    _trial_files(folder, monkeypatch)
    _through_freeze(folder, monkeypatch)
    RP.ANSWERS.write_text("", encoding="utf-8")
    with pytest.raises(SystemExit, match="panel trial"):
        RC.step_jev_check_quote(_Args())
    assert "quote" not in _report(folder)


def test_a_line_that_ran_out_is_not_told_to_fetch_again(folder, monkeypatch, capsys):  # noqa: F811
    """18 readable articles in a group that needs 20: no fetch can settle it, and both steps
    said to run the fetch again."""
    RC.step_jev_check_draw(_Args())
    _fetch(monkeypatch, unreadable=lambda i: not i.endswith("-00"))
    out = capsys.readouterr().out
    assert "ran out" in out and "lviv|ukr" in out and "tunis|fra" in out
    assert "run the step again" not in out and "every group has its articles" not in out
    with pytest.raises(SystemExit, match="ran out") as stop:
        RC.step_jev_check_freeze(_Args())
    assert "Run `news jev-check-fetch`" not in str(stop.value)
    assert "frozen" not in _report(folder)


def test_the_power_table_s_median_is_the_median(folder):  # noqa: F811
    """With an even number of groups the step gave the upper of the two middle figures (of
    two groups, the higher one) under the heading "median"."""
    RC.step_jev_check_draw(_Args())
    RC.step_jev_check_power(_Args())
    rep, spec = _report(folder), RC._spec()
    (row,) = rep["power"]["rows"]
    r = C.power(
        {g: v["label_mix"] for g, v in rep["sample"]["groups"].items()},
        RC.deciding_groups(),
        kappa=0.7,
        items=150,
        rule=spec["checks"]["category"],
        min_cities=int(spec["jev_check"]["pass"]["min_cities"]),
        sims=50,
        seed=str(spec["jev_check"]["power"]["seed"]),
    )
    low, high = sorted(r["group_passes"].values())
    assert low != high  # or the test shows nothing
    assert row["group_passes_median"] == round(statistics.median([low, high]), 3)
    assert row["group_passes_lowest"] == round(low, 3)


# -- the pass line ----------------------------------------------------------------------------
def _spec():
    spec = copy.deepcopy(config.load("news_spec"))
    spec["jev_check"]["pass"]["bootstrap"]["draws"] = 60
    return spec


def _disputed(spec, *, left_unread: int):
    """150 articles of one group. The two models that read everything differ on tone alone on
    40 articles, and on the category of 20 safety articles, where Jev is wrong. The
    tie-breaker sides with the first model wherever it reads. ``left_unread``: how many of
    the 20 it has not been asked about yet."""
    rng = random.Random(7)
    tb = tiebreak.check_design(spec)
    labels = ["safety"] * 30 + ["economy"] * 30 + ["housing"] * 20 + ["not_civic"] * 70
    hits, jev, panel, hard = {}, {}, {}, []
    for k, cat in enumerate(labels):
        i = f"i{k:03d}"
        about = "mainly" if rng.random() < 0.7 else "not"
        a = {"about_city": about, "category": cat, "tone": "neutral"}
        c = dict(a)
        if k < 20:
            c["category"] = "governance"
            hard.append(i)
        elif 80 <= k < 120:
            c["tone"] = "negative"
        hits[i] = 1
        panel[i] = {"ref_a": a, "ref_c": c}
        jev[i] = {
            "category": "health" if k < 20 else cat,
            "about_city": "yes" if about == "mainly" else "no",
        }
    ids = sorted(hits)
    trig = tiebreak.triggered(
        {i: panel[i]["ref_a"] for i in ids},
        {i: panel[i]["ref_c"] for i in ids},
        tb["trigger_fields"],
        P.CHOICES,
        items=ids,
    )
    design = tiebreak.audit(
        {"x|eng": ids},
        trig,
        rate=tb["audit"]["rate"],
        min_reads=tb["audit"]["min_reads_per_group"],
        seed=tb["audit"]["seed"],
    )
    assert len(trig) == 60 and len(design["read"]) == 69
    waiting = set(hard[:left_unread])
    for i in design["read"] - waiting:
        panel[i]["ref_b"] = dict(panel[i]["ref_a"])
    return hits, jev, panel, design["read"] - waiting, design["chance"]


def test_a_group_is_not_finished_before_the_tie_breaker_has_read_its_disputed_articles():
    """An article the two models differ on has no reference until the third has read it, and
    drops out of Jev's figures. With 19 of them still waiting the group counted as finished,
    its panel as trusted (the third model had read 50 articles) and Jev as passing; once
    they are read Jev is wrong on 20 of 30 safety articles and fails."""
    spec = _spec()
    hits, jev, panel, read, chance = _disputed(spec, left_unread=19)
    early = C.group_result(
        hits=hits, jev=jev, panel=panel, read=read, chance=chance, spec=spec, group="x|eng"
    )
    assert early["panel_trusted"] and early["issues"]["safety"]["kappa"] > 0.9
    assert early["tie_breaker_not_asked"] == 19
    assert not early["finished"] and not early["judged"] and not early["passes"]
    # A group that is not finished keeps its city, and the check, open.
    deciding = {"x": ["x|eng"]}
    assert C.check_passes({"x": [early]}, 1, deciding)["verdict"] is None
    hits, jev, panel, read, chance = _disputed(spec, left_unread=0)
    done = C.group_result(
        hits=hits, jev=jev, panel=panel, read=read, chance=chance, spec=spec, group="x|eng"
    )
    assert done["finished"] and done["panel_trusted"] and done["tie_breaker_not_asked"] == 0
    assert done["issues"]["safety"]["kappa"] < 0.61 and not done["passes"]
    assert C.check_passes({"x": [done]}, 1, deciding)["verdict"] is False


def test_a_reply_the_tie_breaker_could_not_give_is_asked_not_missing():
    """Asked means put to the model: a row with no usable reply counts, as it does for the
    two that read everything. The article then has no majority and is left out and counted."""
    spec = _spec()
    hits, jev, panel, read, chance = _disputed(spec, left_unread=1)
    waiting = next(i for i in sorted(hits) if "ref_b" not in panel[i] and i < "i020")
    panel[waiting]["ref_b"] = None
    r = C.group_result(
        hits=hits,
        jev=jev,
        panel=panel,
        read=read | {waiting},
        chance=chance,
        spec=spec,
        group="x|eng",
    )
    assert r["finished"] and r["tie_breaker_not_asked"] == 0
    assert r["category_unclear_reference"] == 1


def test_reads_that_are_not_the_design_s_are_refused():
    """The figures are weighted by each article's chance of being read. A caller that hands
    in other reads or chances than the design gives for these answers would weight them
    wrongly without a word."""
    spec = _spec()
    hits, jev, panel, read, chance = _disputed(spec, left_unread=0)
    kw = dict(hits=hits, jev=jev, panel=panel, spec=spec, group="x|eng")
    extra = next(i for i in sorted(hits) if i not in read)
    with pytest.raises(ValueError, match="not the ones the design gives"):
        C.group_result(read=read | {extra}, chance=chance, **kw)
    with pytest.raises(ValueError, match="not the ones the design gives"):
        C.group_result(read=read, chance={**chance, extra: 0.5}, **kw)
    # Reads of other groups in the same collections are not this group's business.
    C.group_result(read=read | {"another-group-1"}, chance={**chance, "another-group-1": 1.0}, **kw)


def _g(group: str, *, passes=True, finished=True, trusted=True) -> dict:
    return {"group": group, "passes": passes, "finished": finished, "panel_trusted": trusted}


def test_a_city_cannot_pass_on_part_of_its_deciding_groups():
    """The verdict was read off whatever results were handed in: a city with one of its two
    groups listed passed on that one, and cities with no result yet counted as failed."""
    deciding = {f"c{k}": [f"c{k}|x"] for k in range(9)} | {"hk": ["hk|eng", "hk|zho"]}
    by_city = {f"c{k}": [_g(f"c{k}|x")] for k in range(7)} | {"hk": [_g("hk|zho")]}
    out = C.check_passes(by_city, 8, deciding)
    assert out["passing"] == [f"c{k}" for k in range(7)]
    assert out["unfinished"] == ["c7", "c8", "hk"] and out["verdict"] is None
    assert out["cities"] == 10
    # Seven cities alone are no verdict either way while three have no result.
    seven = {f"c{k}": [_g(f"c{k}|x")] for k in range(7)}
    assert C.check_passes(seven, 8, deciding)["verdict"] is None
    by_city["hk"].append(_g("hk|eng"))
    assert C.check_passes(by_city, 8, deciding)["verdict"] is True
    by_city["hk"][1] = _g("hk|eng", passes=False)
    by_city |= {"c7": [_g("c7|x", passes=False)], "c8": [_g("c8|x", trusted=False, passes=False)]}
    out = C.check_passes(by_city, 8, deciding)
    assert out["verdict"] is False and out["not_judged"] == ["c8"] and out["unfinished"] == []


def test_results_that_are_not_the_frozen_groups_are_refused():
    deciding = {"hk": ["hk|eng", "hk|zho"], "lviv": ["lviv|ukr"]}
    with pytest.raises(ValueError, match="not a city of the frozen sample"):
        C.check_passes({"paris": [_g("paris|fra")]}, 1, deciding)
    with pytest.raises(ValueError, match="deciding groups"):
        C.check_passes({"hk": [_g("hk|zho"), _g("hk|zho")]}, 1, deciding)
    with pytest.raises(ValueError, match="deciding groups"):
        C.check_passes({"lviv": [_g("hk|eng")]}, 1, deciding)
    with pytest.raises(ValueError, match="deciding groups"):
        C.check_passes(
            {"lviv": [{"passes": True, "finished": True, "panel_trusted": True}]}, 1, deciding
        )


def test_the_deciding_groups_come_from_the_frozen_line(folder):  # noqa: F811
    with pytest.raises(SystemExit, match="no frozen line"):
        RC.deciding_groups()
    RC.step_jev_check_draw(_Args())
    assert RC.deciding_groups() == {"lviv": ["lviv|ukr"], "tunis": ["tunis|fra"]}
