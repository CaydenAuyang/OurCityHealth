"""Break pass on "the monthly job pulls only what a page reads" (pull request 97, 2026-12-30),
by a thread that built none of it.

The plan now says, request by request, whether it is asked for, and it takes that from which
official figures are published. These tests are the ways that can go wrong: a setting the plan
does not know, a mark in a plan file that is neither yes nor no, official figures that change
in the middle of a month, the monthly refresh in GitHub Actions (which is what changes them)
and `search compare --lost` handed a folder it cannot read.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from och_pipeline.refresh import github, runner
from och_pipeline.search import build as B
from och_pipeline.search import cli
from och_pipeline.search import config as C
from och_pipeline.search import plan as P

from .test_refresh import FakeGitHub, record
from .test_search import (  # noqa: F401  (tokyo_raw and stage_box are fixtures)
    MONTHS,
    _add_rows,
    _csv,
    _download,
    _own_request,
    _staged_doc,
    stage_box,
    tokyo_raw,
)

DUE_JOBS = Path(__file__).resolve().parents[1] / "tools/trends/due_jobs.py"


# -- the setting -----------------------------------------------------------------------------------
@pytest.mark.parametrize("value", ["Paired", "paired ", ["paired"], {"paired": True}, 0, "none"])
@pytest.mark.parametrize("action", ["progress", "status", "plan", "build"])
def test_a_setting_the_plan_does_not_know_stops_every_step_that_reads_the_plan(
    monkeypatch, tmp_path, value, action
):
    """Not only `search plan`: the count the Mac job waits on, the status and the build all
    read the plan. None of them goes on with a setting it cannot read, and each names it."""
    monkeypatch.setitem(C.pulls(), "index_requests_for", value)
    monkeypatch.setattr(cli, "PLAN", tmp_path / "plan.json")
    monkeypatch.setattr(C, "STAGED_DIR", tmp_path)
    with pytest.raises(ValueError, match="index_requests_for"):
        cli.run(action)
    assert list(tmp_path.iterdir()) == [], "something was written all the same"


# -- the mark in the plan file ---------------------------------------------------------------------
def _plan_folder(tmp_path: Path, jobs: list[dict]) -> Path:
    root = tmp_path / "pipeline"
    (root / "inputs/search/raw").mkdir(parents=True)
    plan = {
        "date_range": "2004-01-01 2026-12-31",
        "pulls_target": 3,
        "pulls_min": 2,
        "min_hours_between_pulls": 20,
        "jobs": jobs,
    }
    (root / "inputs/search/plan.json").write_text(json.dumps(plan), encoding="utf-8")
    return root


def _due(root: Path) -> subprocess.CompletedProcess:
    # macOS's own python3 is 3.9, and the dry run counts with it: where one is named, use it.
    py = os.environ.get("OCH_TEST_PY39") or sys.executable
    return subprocess.run([py, "-I", str(DUE_JOBS), str(root), "0"], capture_output=True, text=True)


@pytest.mark.parametrize("mark", ["false", "no", 0, None, [], "true", 1])
def test_a_mark_that_is_neither_yes_nor_no_is_not_read_as_yes(tmp_path, mark):
    """The plan file is data: the job's branch on GitHub may change it. The pipeline writes
    `asked` as true or false and nothing else. As built, anything but false (the word "false"
    in quotes, a 0, an empty value) asked for the request. A plan with such a mark is not the
    plan the pipeline wrote, and no request of it is asked for: the count fails, and the job
    says so in an issue (monthly.sh, "cannot count the requests due")."""
    jobs = [
        {"id": "XX_A_1", "phase": "share", "priority": 1, "asked": True},
        {"id": "XX_S-safety_2", "phase": "index", "priority": 2, "asked": mark},
    ]
    done = _due(_plan_folder(tmp_path, jobs))
    assert done.returncode != 0, done.stdout
    assert done.stdout == "" and "XX_S-safety_2" in done.stderr and "asked" in done.stderr


def test_the_marks_the_pipeline_writes_are_read_as_before(tmp_path):
    """true, false, and no mark at all (a plan from before the mark existed)."""
    jobs = [
        {"id": "XX_A_1", "phase": "share", "priority": 1, "asked": True},
        {"id": "XX_S-safety_2", "phase": "index", "priority": 2, "asked": False},
        {"id": "XX_S-housing_3", "phase": "index", "priority": 3},
    ]
    done = _due(_plan_folder(tmp_path, jobs))
    assert done.returncode == 0, done.stderr
    assert done.stdout.split() == ["XX_A_1", "XX_S-housing_3"]
    # and the plan the repository holds is one of those: every mark is true or false
    marks = {j["asked"] for j in json.loads(cli.PLAN.read_text(encoding="utf-8"))["jobs"]}
    assert marks <= {True, False}


# -- official figures that change in the middle of a month ----------------------------------------
def _tokyo_own(issue: str) -> dict:
    return next(
        j
        for j in P.build_plan()["jobs"]
        if j["cities"] == ["tokyo"] and j["request"] == f"S-{issue}"
    )


def test_a_request_that_stops_being_asked_for_after_one_download_holds_nothing_back(
    tokyo_raw,  # noqa: F811
    monkeypatch,
):
    """An official figure is published on the 5th, its set's own request is downloaded once,
    and on the 6th the figure is no longer published. The request has one download of the
    month and will never have a second. Nothing waits for it, the raw check passes, the one
    download is still read for the start month, and the set's index stays the shared
    request's (it never had two downloads of its own)."""
    area, jobs, raw = tokyo_raw
    monkeypatch.setattr(C, "RAW_DIR", raw)
    monkeypatch.setattr(P, "official_pairs", lambda: {("tokyo", "safety")})
    solo = _tokyo_own("safety")
    assert solo["asked"] is True
    _own_request(raw, "safety", lambda mi, pull: "40", whens=("2026-12-10T10:00:00Z",))
    every = sum(1 for j in P.build_plan()["jobs"] if j["phase"] == "index")
    assert B.progress(raw)["index"] == {
        "jobs": 1,
        "enough": 0,
        "settled": 0,
        "not_asked": every - 1,
    }
    before = json.loads(B.build_all(raw)["tokyo"])
    monkeypatch.setattr(P, "official_pairs", set)  # the figure is gone
    assert _tokyo_own("safety")["asked"] is False
    assert B.progress(raw)["index"] == {
        "jobs": 0,
        "enough": 0,
        "settled": 0,
        "not_asked": every,
    }
    row = {r["job"]: r for r in B.status_rows(raw)}[solo["id"]]
    assert row["pulls"] == 1 and row["asked"] is False and row["enough"] is False
    assert B.raw_problems(raw) == []
    after = json.loads(B.build_all(raw)["tokyo"])
    assert after == before  # which requests are asked for changes no figure
    assert after["categories"]["safety"]["index_request"] != "S-safety"
    assert any(solo["id"] in i for i in after["provenance"]["inputs"]), "its download is not read"
    # the figure comes back: the request is due again and needs only its second download
    monkeypatch.setattr(P, "official_pairs", lambda: {("tokyo", "safety")})
    assert _tokyo_own("safety")["asked"] is True
    assert B.progress(raw)["index"]["jobs"] == 1


def test_when_an_official_figure_leaves_the_plan_on_disk_is_out_of_date(monkeypatch):
    """Why the next test matters. The plan file is held to what the pipeline builds
    (test_search.py, "generated files are current"), and what it builds follows the official
    figures. So whatever changes which figures are published has to write the plan again, or
    its own tests fail."""
    was = P.official_pairs()
    asked = [j for j in P.build_plan()["jobs"] if j["phase"] == "index" and j["asked"]]
    assert asked, "the plan asks for no one-set request: the test reads the wrong field"
    gone = (asked[0]["cities"][0], asked[0]["categories"][0])
    assert cli.PLAN.read_text(encoding="utf-8") == P.plan_text()
    monkeypatch.setattr(P, "official_pairs", lambda: was - {gone})
    assert cli.PLAN.read_text(encoding="utf-8") != P.plan_text()


def test_the_monthly_refresh_writes_the_plan_again_after_it_rebuilds_the_figures(monkeypatch):
    """The refresh in GitHub Actions is what changes official figures: it moves the date the
    stale rule is judged on and fetches new figures, so on any 3rd of a month a figure can
    join or leave. As built it rebuilt `v3/data` and left the plan file as it was, so the
    refresh's own test step failed whenever a figure with a search request joined or left,
    and its pull request stayed open. (A rebuild of today's data as of 2027-01-03 with no new
    figure fetched: 4 figures leave, 2 requests stop being asked for, and that test fails.)"""
    ran: list[tuple[str, ...]] = []

    def sh(*args):
        ran.append(args)
        return 0, ""

    monkeypatch.setattr(runner, "sh", sh)
    assert runner.run_build()["outcome"] == "updated"
    assert ("search", "plan") in ran, ran
    assert ran.index(("search", "plan")) > ran.index(("build",)), "before the figures were rebuilt"

    # a plan that cannot be written fails the step, and a failed build step merges nothing
    def fails(*args):
        return (1, "ValueError: index_requests_for") if args == ("search", "plan") else (0, "")

    monkeypatch.setattr(runner, "sh", fails)
    step = runner.run_build()
    assert step["outcome"] == "failed" and "search plan" in step["summary"]


def test_a_refresh_that_changes_the_plan_file_still_merges_itself():
    """The plan file is the pipeline's to write. A refresh whose only change outside its data
    folders is the plan merges itself as before; anything else under inputs/search does not
    (the downloads and Google's list of areas are not the refresh's), nor does a file that
    only begins with the plan's name."""
    plan = "v3/pipeline/inputs/search/plan.json"
    gh = FakeGitHub(files=["v3/data/status.json", plan])
    assert github.publish("o/r", "h", "v3", record(), "run", call=gh)["merged"]
    for other in (
        "v3/pipeline/inputs/search/raw/manifest.csv",
        "v3/pipeline/inputs/search/trends_geos.json",
        "v3/pipeline/config/search/pulls.yml",
        plan + ".sh",
        "v3/pipeline/config/release.yml.sh",
    ):
        gh = FakeGitHub(files=["v3/data/status.json", plan, other])
        assert not github.publish("o/r", "h", "v3", record(), "run", call=gh)["merged"], other


# -- `search compare --lost` -----------------------------------------------------------------------
def _folders(tmp_path, monkeypatch, before: dict, after: dict) -> Path:
    here, there = tmp_path / "here", tmp_path / "there"
    for folder, docs in ((here, after), (there, before)):
        folder.mkdir()
        for city, doc in docs.items():
            text = doc if isinstance(doc, str) else json.dumps(doc)
            (folder / f"{city}.json").write_text(text, encoding="utf-8")
    monkeypatch.setattr(C, "STAGED_DIR", here)
    return there


@pytest.mark.parametrize(
    "damaged",
    ['{"published": true, "categories": {"set0": {"publ', "", "[1, 2]", '"a city"', "null"],
    ids=["cut short", "empty", "a list", "a word", "null"],
)
def test_compare_refuses_a_folder_with_a_file_it_cannot_read(tmp_path, monkeypatch, damaged):
    """The folder handed to `--against` is the data branch's copy. A file in it that is cut
    short (a disk that filled while it was copied out) was read as "this city was never
    staged", so a city that had search before and has none now was not in the list, and the
    job said nothing. No answer is not the answer no: the comparison is refused, and the job
    then says it cannot tell."""
    there = _folders(
        tmp_path,
        monkeypatch,
        before={"macau": damaged, "tokyo": _staged_doc(3)},
        after={"macau": _staged_doc(0), "tokyo": _staged_doc(3)},
    )
    for lost in (True, False):
        with pytest.raises(ValueError, match="macau.json"):
            cli.compare(str(there), lost)


def test_compare_reads_a_whole_folder_as_before(tmp_path, monkeypatch):
    there = _folders(
        tmp_path,
        monkeypatch,
        before={"macau": _staged_doc(1), "tokyo": _staged_doc(3)},
        after={"macau": _staged_doc(0), "tokyo": _staged_doc(3)},
    )
    assert cli.compare(str(there), lost=True) == [
        "macau: search is no longer shown (1 term set before)"
    ]
    # a damaged file on this side is the job's own to rebuild, and its city is said, not dropped
    (C.STAGED_DIR / "tokyo.json").write_text("{", encoding="utf-8")
    assert cli.compare(str(there), lost=True) == [
        "macau: search is no longer shown (1 term set before)",
        "tokyo: no longer staged (search was shown, 3 term sets)",
    ]


def test_compare_needs_the_folder_named(tmp_path, monkeypatch):
    """`--against` left out was read as "this folder", whatever folder the command ran in."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "package.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(C, "STAGED_DIR", tmp_path)
    for lost in (True, False):
        with pytest.raises(ValueError, match="--against"):
            cli.compare("", lost)
        with pytest.raises(ValueError, match="--against"):
            cli.run("compare", lost=lost)


def test_compare_lost_on_a_folder_of_real_size_many_times_over(tmp_path, monkeypatch):
    """1,500 cities, twelve times today's, each file the size of a real one, a third hidden:
    the comparison names every one of them and no other."""
    real = json.loads(sorted(C.STAGED_DIR.glob("*.json"))[0].read_text(encoding="utf-8"))
    shown = json.loads(json.dumps(real))
    shown["published"] = True
    first = next(iter(shown["categories"]))
    shown["categories"][first]["published"] = True
    hidden = json.loads(json.dumps(shown))
    hidden["published"] = False
    for c in hidden["categories"].values():
        c["published"] = False
    names = [f"city-{i:04d}" for i in range(1500)]
    there = _folders(
        tmp_path,
        monkeypatch,
        before={n: shown for n in names},
        after={n: (hidden if i % 3 == 0 else shown) for i, n in enumerate(names)},
    )
    lost = cli.compare(str(there), lost=True)
    assert [line.split(":")[0] for line in lost] == names[::3]
