"""News for every city that passes the news gate (news/assemble.py), and what the data folder
says about the cities that do not.

The rules under test: a city's news is in ``v3/data/`` only while it passes the frozen gate
with at least one issue kept; a city with no official data gets a row for its news alone, and
loses it when the news stops passing; a city whose news failed keeps the gate as measured and
nothing else. No test names the passing cities: the set comes from the gate results.
"""

from __future__ import annotations

import copy
import json
import shutil

import pytest

from och_pipeline import config, contract, jsonio
from och_pipeline.news import assemble, publish
from och_pipeline.news import cities as C
from och_pipeline.periods import add_months
from och_pipeline.study import build

STUDY = {c["id"] for c in config.load("cities")["cities"]}
LABELED_CITIES = publish.labeled_cities  # the function itself; one fixture below stands in for it


def doc(built, name):
    return json.loads(built[name])


def rows(built):
    return {r["id"]: r for r in doc(built, "cities.json")["cities"]}


def has_official(built, cid):
    return any(name.startswith(f"official/{cid}/") for name in built)


# ------------------------------------------------------------------ the built data folder


def test_a_news_file_outside_the_study_exists_only_while_its_news_is_published(built):
    kept = {n.split("/")[1][:-5] for n in built if n.startswith("news/")} - STUDY
    assert kept, "the kept pull publishes news for at least one city beyond the study's"
    for cid in kept:
        news = doc(built, f"news/{cid}.json")
        assert news["published"] and news["gate"]["passes"], cid
        assert all(c["passes"] for c in news["gate"]["checks"]), cid
        assert any(c["published"] for c in news["categories"].values()), cid
        assert f"validation/{cid}.json" in built, cid
    pull = doc(built, "methods.json")["news_pull"]
    assert set(pull["published"]) - STUDY == kept
    assert pull["cities_published"] == len(pull["published"])


def test_the_row_says_what_the_news_file_says(built):
    for cid, row in rows(built).items():
        voice = row["voices"]["news"]
        name = f"news/{cid}.json"
        if name in built:
            news = doc(built, name)
            assert voice["gate"] == news["gate"], cid
            assert voice["published"] == news["published"], cid
            assert voice["issues_published"] == [
                k for k, c in news["categories"].items() if c["published"]
            ], cid
        else:
            # Nothing is published from a pull that failed: no issues, no area, only the gate.
            assert voice["published"] is False and voice["issues_published"] == [], cid
            assert voice["issues_with_data"] == [] and voice["area"] is None, cid
            if "gate" in voice and voice["gate"]["passes"]:
                # A city can pass the gate and keep no issue: then the pull holds no issue
                # to publish for it, and that is why it has no file.
                pulled = publish.load_city(cid, contract.VERSION)["news"]
                assert not any(c["published"] for c in pulled["categories"].values()), cid


def test_a_city_with_no_official_data_has_a_row_only_for_published_news(built):
    """The news-only cities are exactly the published cities that have nothing else."""
    pull = doc(built, "methods.json")["news_pull"]
    all_rows = rows(built)
    # Rows with neither official data nor published search (a city can also have a page for
    # its searches alone, search/assemble.py).
    news_only = {
        cid
        for cid in all_rows
        if cid not in STUDY
        and not has_official(built, cid)
        and not all_rows[cid]["voices"]["search"]["published"]
    }
    want = {c for c in pull["published"] if not has_official(built, c)} - STUDY
    assert news_only == {c for c in want if not all_rows[c]["voices"]["search"]["published"]}
    for cid in news_only:
        row = all_rows[cid]
        assert row["voices"]["news"]["published"], cid
        assert row["voices"]["official"]["issues_with_data"] == [], cid
        # A row is a real place: the gazetteer's name, country and coordinates.
        city = C.by_id()[cid]
        assert row["basis"] == "pipeline" and row["country"]["code"] == city.country_code, cid
        assert (row["coordinates"]["lat"], row["coordinates"]["lon"]) == (city.lat, city.lon), cid


def test_a_city_whose_news_failed_publishes_no_series(built):
    alignment = doc(built, "alignment.json")
    failed = [
        cid
        for cid, row in rows(built).items()
        if cid not in STUDY and row["voices"]["news"].get("gate", {}).get("passes") is False
    ]
    assert failed, "the kept pull has cities whose news failed"
    for cid in failed:
        for kind in ("news", "validation"):
            assert f"{kind}/{cid}.json" not in built, (kind, cid)
        # A city whose news failed can still have search, and with it alignment and gaps for
        # search; none of its pairs involves news.
        if f"search/{cid}.json" not in built:
            assert f"gaps/{cid}.json" not in built, cid
            assert cid not in alignment["cities"], cid
            continue
        for pairs in alignment["cities"].get(cid, {}).values():
            assert set(pairs) <= {"search"}, (cid, set(pairs))


def test_status_lists_every_city_whose_news_was_pulled(built):
    status = doc(built, "status.json")["cities"]
    for cid, row in rows(built).items():
        gate = row["voices"]["news"].get("gate")
        if cid in STUDY:
            continue
        if gate is None:
            assert "news" not in status[cid], cid
            continue
        entry = status[cid]["news"]
        assert entry["published"] == row["voices"]["news"]["published"], cid
        assert entry["failed_checks"] == [c["id"] for c in gate["checks"] if not c["passes"]]
        assert entry["freshness"]["last_month"], cid


def test_a_row_made_for_search_alone_still_says_what_its_news_came_to(built):
    """A city can have a row for its searches alone (search/assemble.py). If its news was
    pulled, the row carries the news gate as measured and the status page lists it, exactly
    as for a city with official data: news that was collected and failed a check reads as
    hidden with its reason, not as a city with no news figures."""
    status = doc(built, "status.json")["cities"]
    all_rows = rows(built)
    pulled = (set(publish.labeled_cities()) - STUDY) & set(all_rows)
    for_search_alone = {
        cid
        for cid in pulled
        if not has_official(built, cid) and not all_rows[cid]["voices"]["news"]["published"]
    }
    assert for_search_alone, "the kept pull has cities with a page for search and failed news"
    for cid in sorted(pulled):
        assert all_rows[cid]["voices"]["news"].get("gate") is not None, cid
        assert "news" in status[cid], cid


def test_the_pull_summary_counts_what_the_gates_say(built):
    pull = doc(built, "methods.json")["news_pull"]
    labeled = sorted(publish.labeled_cities())
    gates = {cid: publish.load_city(cid, contract.VERSION)["news"]["gate"] for cid in labeled}
    about = {
        cid: next(c for c in g["checks"] if c["id"] == "about_city") for cid, g in gates.items()
    }
    assert pull["cities_labeled"] == len(labeled)
    assert pull["cities_checked"] == sum(a["measured"] is not None for a in about.values())
    assert pull["cities_passing_about_city"] == sum(
        a["measured"] is not None and a["passes"] for a in about.values()
    )
    assert (
        pull["cities_published"]
        <= pull["cities_passing_about_city"]
        <= pull["cities_checked"]
        <= pull["cities_labeled"]
        <= pull["cities_with_a_panel"]
    )
    # The frozen line, read from the gates and never typed here.
    line = config.load("gates")["news"]["min_share_about_city"]
    for cid in pull["published"]:
        assert about[cid]["measured"] >= line, cid


def test_the_validator_catches_news_published_past_its_gate(built, data_dir, tmp_path):
    folder = tmp_path / "data"
    shutil.copytree(data_dir, folder)
    cities = jsonio.read(folder / "cities.json")
    failing = next(
        r
        for r in cities["cities"]
        if r["id"] not in STUDY and r["voices"]["news"].get("gate", {}).get("passes") is False
    )
    kept = next(
        r for r in cities["cities"] if r["id"] not in STUDY and r["voices"]["news"]["published"]
    )
    # A gate edited in the row no longer matches the news file beside it.
    was = copy.deepcopy(cities)
    kept["voices"]["news"]["gate"]["checks"][0]["passes"] = False
    jsonio.write(folder / "cities.json", cities)
    assert any(kept["id"] in p and "gate" in p for p in contract.validate_dir(folder))
    # A news file for a city whose news failed is a series published past its gate.
    jsonio.write(folder / "cities.json", was)
    shutil.copy(folder / "news" / f"{kept['id']}.json", folder / "news" / f"{failing['id']}.json")
    problems = contract.validate_dir(folder)
    assert any(failing["id"] in p for p in problems), problems[:5]


# ------------------------------------------------------------------ the rule, on made-up pulls


def _news(*, passes: bool, about: float | None, published: bool, last: str = "2026-11") -> dict:
    return {
        "published": published,
        "gate": {
            "passes": passes,
            "checks": [
                {"id": "outlets", "passes": True, "measured": 3, "required": 3, "rule": "r"},
                {
                    "id": "about_city",
                    "passes": about is not None and about >= 0.85,
                    "measured": about,
                    "required": 0.85,
                    "rule": "r",
                },
            ],
        },
        "area": {"name": "3 local outlets", "scope": "panel"},
        "months": ["2026-10", last],
        "categories": {"safety": {"published": published}, "economy": {"published": False}},
    }


PULL = {
    "lviv": dict(passes=True, about=0.9, published=True),  # no row: gets one
    "tunis": dict(passes=False, about=0.5, published=False),  # no row: stays out
    "paris": dict(passes=False, about=0.4, published=False),  # has a row: gate only
    "berlin": dict(passes=True, about=0.95, published=True),  # has a row: news added
    "oslo": dict(passes=False, about=None, published=False),  # has a row, never sampled
    "new-york": dict(passes=True, about=0.94, published=True),  # the study's: counted only
}


@pytest.fixture
def made_up(monkeypatch):
    meta = {
        "window": ["2020-01", "2026-11"],
        "retrieved_between": ["2026-12-07", "2026-12-07"],
        "cities_tried": [*PULL, "madrid"],
        "cities_labeled": list(PULL),
    }
    monkeypatch.setattr(publish, "available", lambda: True)
    monkeypatch.setattr(publish, "_json", lambda name: meta)
    monkeypatch.setattr(publish, "labeled_cities", lambda: set(PULL))
    monkeypatch.setattr(
        publish,
        "load_city",
        lambda cid, version: {"news": _news(**PULL[cid]), "validation": {"city": cid}},
    )

    def run(as_of="2026-12-07"):
        return assemble.build_all(
            contract_version="9.9",
            gates_cfg=config.load("gates"),
            as_of=as_of,
            with_rows={"paris", "berlin", "oslo"},
            study_ids={"new-york"},
        )

    run.meta = meta
    return run


def test_only_passing_news_reaches_the_data_folder(made_up):
    out = made_up()
    assert sorted(out["docs"]) == [
        "news/berlin.json",
        "news/lviv.json",
        "validation/berlin.json",
        "validation/lviv.json",
    ]
    assert [c.id for c in out["new_cities"]] == ["lviv"]
    # A failing city with no row is nowhere; one with a row keeps the gate and nothing else.
    assert "tunis" not in out["voices"] and "tunis" not in out["status"]
    paris = out["voices"]["paris"]
    assert paris["published"] is False and paris["issues_with_data"] == [] and paris["area"] is None
    assert paris["gate"]["passes"] is False
    assert out["status"]["paris"]["failed_checks"] == ["about_city"]
    assert out["voices"]["berlin"]["issues_published"] == ["safety"]
    assert out["voices"]["berlin"]["area"] == "3 local outlets"
    # The study's cities are built elsewhere.
    assert "new-york" not in out["voices"] and "news/new-york.json" not in out["docs"]
    s = out["summary"]
    assert (s["cities_with_a_panel"], s["cities_labeled"]) == (7, 6)
    assert (s["cities_checked"], s["cities_passing_about_city"]) == (5, 3)
    assert s["published"] == ["berlin", "lviv", "new-york"] and s["cities_published"] == 3


def test_running_it_twice_gives_the_same_answer(made_up):
    assert jsonio.dumps(_plain(made_up())) == jsonio.dumps(_plain(made_up()))


def test_stale_news_hides_itself_and_takes_a_news_only_row_with_it(made_up):
    """Months after the last pull every voice is past its update: nothing is published, the
    news-only city has no row, and a city with a row says its news is stale."""
    out = made_up(as_of="2027-06-01")
    assert out["docs"] == {} and out["new_cities"] == []
    assert "lviv" not in out["voices"]
    berlin = out["voices"]["berlin"]
    assert berlin["published"] is False and berlin["gate"]["passes"] is False
    assert out["status"]["berlin"]["freshness"]["stale"] is True
    assert "fresh" in out["status"]["berlin"]["failed_checks"]
    assert out["summary"]["published"] == [] and out["summary"]["cities_published"] == 0


def test_no_pull_kept_adds_nothing(monkeypatch):
    monkeypatch.setattr(publish, "available", lambda: False)
    out = assemble.build_all(
        contract_version="9.9",
        gates_cfg=config.load("gates"),
        as_of="2026-12-07",
        with_rows=set(),
        study_ids=set(),
    )
    assert out == {"docs": {}, "voices": {}, "status": {}, "new_cities": [], "summary": None}


def _plain(out: dict) -> dict:
    return {**out, "new_cities": [c.id for c in out["new_cities"]]}


def test_a_city_with_no_publisher_sections_does_not_say_it_was_checked_against_them(built):
    """The second check compares labels with the section a story's address names. Where no
    address in a city names one, the check has nothing to compare, and the city's record must
    not say it was made."""
    seen = {True: 0, False: 0}
    for name in sorted(n for n in built if n.startswith("validation/")):
        val = doc(built, name)
        if val["basis"] != "pipeline":
            continue
        matched = bool((val["reference_sections"] or {}).get("n_with_section"))
        seen[matched] += 1
        claims = "and against publishers' own sections" in val["note"]
        assert claims == matched, name
        if not matched:
            assert "could not be checked against" in val["note"], name
        for rel in (name, f"news/{val['city']}.json"):
            assert "where an address names one" in doc(built, rel)["provenance"]["note"], rel
    assert seen[True] and seen[False], "the folder should hold both kinds of city"


# ------------------------------------------------------------------ the folder on disk


def _files(folder) -> dict[str, bytes]:
    return {
        p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()
    }


def test_a_rebuild_takes_away_the_files_of_news_that_stopped_passing(
    data_dir, tmp_path, monkeypatch
):
    """The monthly refresh builds over last month's folder. When a city's news stops passing
    (here every city's at once: a year after the last pull each one is past its update), its
    files have to go with it. Left behind, they are a series kept past its gate, the folder
    fails its contract, and the refresh cannot hide what went stale."""
    folder = tmp_path / "data"
    shutil.copytree(data_dir, folder)
    was = _files(folder)
    kept = {n.split("/")[1][:-5] for n in was if n.startswith("news/")} - STUDY
    assert kept, "the committed folder keeps news for at least one city beyond the study's"
    last = publish._json("meta.json")["window"][1]
    release = {**config.load("release"), "as_of": add_months(f"{last}-01", 12)}
    real = config.load
    monkeypatch.setattr(config, "load", lambda name: release if name == "release" else real(name))

    build.write_all(folder)

    now = _files(folder)
    for cid in kept:
        for kind in ("news", "validation", "gaps"):
            assert f"{kind}/{cid}.json" not in now, (kind, cid)
    assert contract.validate_dir(folder) == []
    # Nothing the pipeline does not write is touched.
    assert now["README.md"] == was["README.md"]
    # Building again over the result changes nothing.
    build.write_all(folder)
    assert _files(folder) == now


BUILT = {
    # First here, as a reminder that the order a build makes its files in is not the order
    # they may be written in.
    "manifest.json": json.dumps({"files": {"cities.json": {}, "news/kept.json": {}}}) + "\n",
    "cities.json": "{}\n",
    "news/kept.json": "{}\n",
}
WROTE_BEFORE = [
    "news/kept.json",
    "news/gone.json",
    "validation/gone.json",
    "gaps/gone.json",
    "official/gone/safety.json",
]


def _last_months_folder(tmp_path, also_listed=(), not_listed=()):
    """A folder as an earlier build left it: its manifest lists what that build wrote."""
    folder = tmp_path / "data"
    for rel in [*WROTE_BEFORE, *not_listed]:
        (folder / rel).parent.mkdir(parents=True, exist_ok=True)
        (folder / rel).write_text("old", encoding="utf-8")
    listed = {rel: {} for rel in [*WROTE_BEFORE, *also_listed]}
    (folder / "manifest.json").write_text(json.dumps({"files": listed}), encoding="utf-8")
    return folder


def test_writing_removes_only_what_an_earlier_build_wrote_and_this_one_does_not(
    tmp_path, monkeypatch
):
    """The build deletes a file only when the folder's own manifest says an earlier build
    wrote it, its path is of a kind the contract knows, and this build did not make it."""
    monkeypatch.setattr(build, "build_all", lambda: dict(BUILT))
    # Fits the contract's pattern, but no build wrote it: someone put it there.
    mine = ["README.md", "news/notes.txt", "elsewhere/x.json", "news/planted.json"]
    # Listed by a damaged or hand-edited manifest: not of a kind the contract knows.
    outside = tmp_path / "outside.json"
    outside.write_text("old", encoding="utf-8")
    folder = _last_months_folder(
        tmp_path, also_listed=["../outside.json", str(outside), "elsewhere/x.json"], not_listed=mine
    )

    written = build.write_all(folder)

    assert {"cities.json", "news/kept.json", "manifest.json"} <= set(written)
    assert (folder / "news" / "kept.json").read_text(encoding="utf-8") == "{}\n"
    for rel in WROTE_BEFORE[1:]:
        assert not (folder / rel).exists(), rel
    assert not (folder / "official" / "gone").exists(), "a city folder left empty goes too"
    for rel in mine:
        assert (folder / rel).read_text(encoding="utf-8") == "old", rel
    assert outside.read_text(encoding="utf-8") == "old"


def test_a_write_that_stops_before_the_end_is_put_right_by_the_next_run(tmp_path, monkeypatch):
    """The manifest is the record of what to clear away, so it is replaced last. A run that
    stops anywhere before that leaves the old record in place for the next run to use."""
    monkeypatch.setattr(build, "build_all", lambda: dict(BUILT))
    folder = _last_months_folder(tmp_path)
    old_manifest = (folder / "manifest.json").read_text(encoding="utf-8")
    real = type(folder).write_text

    def full_disk(self, *args, **kwargs):
        if self.name == "kept.json":
            raise OSError(28, "No space left on device")
        return real(self, *args, **kwargs)

    monkeypatch.setattr(type(folder), "write_text", full_disk)
    with pytest.raises(OSError, match="No space left"):
        build.write_all(folder)
    assert (folder / "manifest.json").read_text(encoding="utf-8") == old_manifest

    monkeypatch.setattr(type(folder), "write_text", real)
    build.write_all(folder)
    assert (folder / "manifest.json").read_text(encoding="utf-8") == BUILT["manifest.json"]
    for rel in WROTE_BEFORE[1:]:
        assert not (folder / rel).exists(), rel


def test_a_city_with_a_row_and_no_issue_kept_keeps_its_passing_gate_and_no_file(
    made_up, monkeypatch
):
    """The gate is the city's; each issue then has its own checks. A city can pass the gate
    and keep no issue. With a row it keeps the gate as measured, which passes, and no file."""
    monkeypatch.setitem(PULL, "berlin", dict(passes=True, about=0.95, published=False))
    out = made_up()
    assert "news/berlin.json" not in out["docs"]
    berlin = out["voices"]["berlin"]
    assert berlin["gate"]["passes"] is True and berlin["published"] is False
    assert berlin["issues_published"] == [] and berlin["issues_with_data"] == []
    assert out["status"]["berlin"] == {
        "published": False,
        "failed_checks": [],
        "freshness": out["status"]["berlin"]["freshness"],
    }
    assert "berlin" not in out["summary"]["published"]


# ------------------------------------------------------------------ a kept pull that is not whole


def test_a_city_the_pull_lists_twice_is_one_city(made_up, monkeypatch):
    """Listed twice, a city would be counted twice in the figures the limits page quotes and
    given two rows, so two pages at one address."""
    made_up.meta["cities_labeled"].append("lviv")
    made_up.meta["cities_tried"].append("madrid")
    monkeypatch.setattr(publish, "labeled_cities", LABELED_CITIES)
    out = made_up()
    assert [c.id for c in out["new_cities"]] == ["lviv"]
    s = out["summary"]
    assert (s["cities_with_a_panel"], s["cities_labeled"]) == (7, 6)
    assert (s["cities_checked"], s["cities_passing_about_city"]) == (5, 3)
    assert s["published"] == ["berlin", "lviv", "new-york"] and s["cities_published"] == 3


def test_the_validator_catches_a_city_with_two_rows(data_dir, tmp_path):
    folder = tmp_path / "data"
    shutil.copytree(data_dir, folder)
    cities = jsonio.read(folder / "cities.json")
    twice = cities["cities"][-1]["id"]
    cities["cities"].append(copy.deepcopy(cities["cities"][-1]))
    jsonio.write(folder / "cities.json", cities)
    assert f"cities.json: {twice} has more than one row" in contract.validate_dir(folder)


@pytest.mark.parametrize("name", ["counts.csv.gz", "volume.csv.gz"])
def test_a_labeled_city_with_no_rows_in_a_kept_file_stops_the_build(monkeypatch, name):
    """A file that was created and never filled reads as a good file with no rows. Without
    this stop every city would quietly fail its gate and the build would take all news away."""
    publish.clear_cache()
    cid = sorted(publish.labeled_cities())[0]
    reader = {"counts.csv.gz": "_counts_by_city", "volume.csv.gz": "_volume_by_city"}[name]
    monkeypatch.setattr(publish, reader, lambda: {})
    with pytest.raises(SystemExit, match=name.replace(".", r"\.")):
        publish.load_city(cid, contract.VERSION)


@pytest.mark.parametrize("share", [1.7, -0.1, float("nan"), "0.99", True])
def test_an_about_city_share_that_is_not_a_share_stops_the_build(monkeypatch, share):
    """The gate asks whether the share is at least its line. A value that cannot be a share
    (above one, not a number) must not be put to it: 1.7 would pass."""
    publish.clear_cache()
    real = publish._json
    scores = dict(real("scores.json"))
    cid = sorted(scores)[0]
    scores[cid] = {**scores[cid], "share_about_city": share}
    monkeypatch.setattr(publish, "_json", lambda n: scores if n == "scores.json" else real(n))
    with pytest.raises(SystemExit, match="share_about_city"):
        publish.load_city(cid, contract.VERSION)
