"""Security pass on the monthly search job (2026-12-20), by the thread that did its break pass
and built none of it.

launchd starts the script that is in the job's worktree, as Cayden, with his GitHub sign-in and
his browser profile in reach. So the question each test asks is what somebody who can push a
branch to the repository, and nothing more, can make the Mac check out, ask of Google, or run.
The job and ``run_round.sh`` are the real scripts; the stand-ins are test_trends_monthly.py's.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

import pytest

from .test_trends_monthly import BASH, TOOLS, Job
from .test_trends_monthly import pytestmark as _needs  # noqa: F401  (same machine needs)

pytestmark = _needs
SCRIPT = "v3/pipeline/tools/trends/monthly.sh"
PULLS_YML = "v3/pipeline/config/search/pulls.yml"
NOT_DATA = "Monthly refresh: the search branch holds changes that are not data"
# What a script somebody else wrote would do if the job ever ran it.
FOREIGN = '#!/bin/bash\ntouch "$OCH_TEST_CTL/ran_foreign_code"\n'


@pytest.fixture
def job(tmp_path):
    return Job(tmp_path)


def _push_unrelated(job: Job, branch: str, files: dict[str, str]) -> None:
    """A branch of that name on the origin that shares no commit with any other branch."""
    other = job.tmp / "unrelated"
    other.mkdir()
    job.git("init", "-q", "-b", branch, cwd=other)
    for rel, text in files.items():
        (other / rel).parent.mkdir(parents=True, exist_ok=True)
        (other / rel).write_text(text)
    job.git("add", "-A", cwd=other)
    job.git("commit", "-q", "-m", "a branch from nowhere", cwd=other)
    job.git("push", "-q", str(job.origin), branch, cwd=other)


def test_a_search_branch_with_no_commit_in_common_is_never_checked_out(job):
    """The month's branch does not exist on the Mac until the month's first run, which takes
    GitHub's branch of that name if there is one. A branch that shares no commit with the data
    branch cannot be compared with it, and "nothing but data changed" was the answer when the
    comparison failed. The worktree was then left on that branch, and the next hour launchd
    ran its monthly.sh. It is not data: the worktree keeps the data branch's code, an issue
    says so, and nothing of that branch is run."""
    own = (job.wt / SCRIPT).read_text()
    _push_unrelated(job, job.branch, {SCRIPT: FOREIGN})
    job.due(3)
    job.round(2, 0)
    job.run()
    assert (job.wt / SCRIPT).read_text() == own, "the worktree holds the foreign branch"
    job.run()  # the next hour: launchd starts whatever script the worktree holds
    assert not (job.ctl / "ran_foreign_code").exists(), "the job ran a script from that branch"
    assert (job.ctl / "counter").read_text() == "0", "a round ran"
    assert job.issue_titles() == [NOT_DATA]
    assert "no commit in common" in job.gh()["issues"][0]["body"]
    said = job.dry_run()
    assert "changes files that are not data" in said and "no commit in common" in said


def test_an_unrelated_branch_does_not_replace_the_months_branch_on_the_mac(job):
    """The same branch arriving once the Mac has the month's branch: GitHub's is not merged
    into it, and the downloads the Mac holds stay where they are."""
    job.due(3)
    job.round(2, 0)
    job.run()
    held = job.pulls(job.branch)
    assert len(held) == 2
    mine = job.git("rev-parse", job.branch)
    job.git("push", "-q", "origin", "--delete", job.branch)
    _push_unrelated(job, job.branch, {SCRIPT: FOREIGN})
    job.run()
    job.run()
    assert not (job.ctl / "ran_foreign_code").exists()
    assert job.git("rev-parse", job.branch) == mine, "the Mac's branch moved"
    assert job.pulls(job.branch, at=job.wt) == held
    assert job.issue_titles() == [NOT_DATA]


def test_settings_pushed_to_the_search_branch_are_not_taken_in(job):
    """pulls.yml is a file the job's branch may change, for two of its lines. The others say
    what is asked of Google and how often: how many downloads are enough, the hours between
    two of them, the wait between requests, the term sets. A commit on GitHub's branch that
    changes one of them did not come through the data branch. The Mac does not take it in or
    make a round under it, the pull request is not merged, and an issue names the file."""
    job.open_pr()
    other = job.tmp / "other"
    job.git("clone", "-q", "-b", job.branch, str(job.origin), str(other), cwd=job.tmp)
    yml = other / PULLS_YML
    yml.write_text(yml.read_text().replace("pulls_min: 2", "pulls_min: 9"))
    job.git("commit", "-qam", "ask Google for nine of each", cwd=other)
    job.git("push", "-q", "origin", job.branch, cwd=other)
    job.checks(job.at_origin(job.branch), "pass")
    downloads = (job.ctl / "counter").read_text()
    job.due(3)
    job.round(2, 0)
    job.run()
    job.checks(job.at_origin(job.branch), "pass")
    job.run()
    assert "pulls_min: 2" in (job.wt / PULLS_YML).read_text(), "the Mac took the setting in"
    assert (job.ctl / "counter").read_text() == downloads, "a round ran under it"
    assert not job.gh()["merged"]
    assert job.issue_titles() == [NOT_DATA]
    assert "pulls.yml" in job.gh()["issues"][0]["body"]
    assert "pulls.yml" in job.dry_run()


def test_the_range_and_the_staging_point_on_the_search_branch_are_still_taken_in(job):
    """The two lines of pulls.yml the job moves are data: a second Mac, or this one after its
    folders were removed, takes them from GitHub's branch as before."""
    job.open_pr()
    other = job.tmp / "other"
    job.git("clone", "-q", "-b", job.branch, str(job.origin), str(other), cwd=job.tmp)
    yml = other / PULLS_YML
    later = 'staged_through: "2027-01-08T00:00:00Z"'
    yml.write_text(re.sub(r'staged_through: "[^"]+"', later, yml.read_text()))
    assert "2027-01-08T00:00:00Z" in yml.read_text()
    job.git("commit", "-qam", "Search: data through the month", cwd=other)
    job.git("push", "-q", "origin", job.branch, cwd=other)
    theirs = job.at_origin(job.branch)
    job.run()
    # (the commit is in the Mac's branch; the build after it sets the staging point again)
    job.git("merge-base", "--is-ancestor", theirs, job.branch)
    assert job.issue_titles() == []


# -- code the data branch has since changed ------------------------------------------------------
GUARD = "v3/pipeline/src/guard.py"


def _a_fix_lands_on_the_data_branch(job: Job) -> tuple[str, Path]:
    """The job has its pull request open; then the data branch gets a file of code (a fix) and
    the Mac takes it in. Returns the search branch's commit from before the fix, and a clone
    in which somebody with push access builds branches."""
    job.open_pr()
    before = job.at_origin(job.branch)
    fix = job.tmp / "fix"
    job.git("clone", "-q", "-b", job.base, str(job.origin), str(fix), cwd=job.tmp)
    (fix / GUARD).parent.mkdir(parents=True, exist_ok=True)
    (fix / GUARD).write_text("CHECKED = True\n")
    job.git("add", "-A", cwd=fix)
    job.git("commit", "-q", "-m", "a fix to the job", cwd=fix)
    job.git("push", "-q", "origin", job.base, cwd=fix)
    job.run()
    assert (job.wt / GUARD).exists(), "the Mac did not take the data branch's fix in"
    assert job.at_origin(job.branch) == job.git("rev-parse", job.branch)
    other = job.tmp / "other"
    job.git("clone", "-q", "-b", job.branch, str(job.origin), str(other), cwd=job.tmp)
    return before, other


def _commit(job: Job, where: Path, message: str, when: str) -> None:
    done = subprocess.run(
        ["git", "commit", "-q", "--allow-empty", "-m", message],
        cwd=where,
        env={**job.env, "GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when},
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stderr


def test_code_the_data_branch_fixed_is_not_put_back_through_the_search_branch(job):
    """GitHub's branch was tested against the commit it shares with the data branch, and then
    merged, which git does against the commit it shares with the Mac's branch. Those are not
    the same commit once the Mac's branch holds a commit somebody else made: a branch whose
    files read as an older data branch plus data then merges as "this file went back".
    Nothing but lines the data branch once held can come back, and it takes two pushes with a
    run between them, but a fix to the job is undone that way. The Mac's files of code stay
    the data branch's."""
    before, other = _a_fix_lands_on_the_data_branch(job)
    # first push: a merge that brings in a side commit and changes no file at all
    job.git("checkout", "-q", "-b", "side", before, cwd=other)
    (other / GUARD).parent.mkdir(parents=True, exist_ok=True)
    (other / GUARD).write_text("CHECKED = True\n")
    job.git("add", "-A", cwd=other)
    _commit(job, other, "the same file, from the side", "2027-01-08T10:00:00Z")
    job.git("checkout", "-q", job.branch, cwd=other)
    job.git("merge", "-q", "--no-ff", "--no-edit", "side", cwd=other)
    job.git("push", "-q", "origin", job.branch, cwd=other)
    job.run()
    assert job.issue_titles() == [], "a merge that changes no file is data"
    held = job.git("rev-parse", job.branch)
    # second push: the side commit's child, without the fix. Against the data branch's
    # commit it shares (the one before the fix) it changes nothing but data.
    job.git("checkout", "-q", "side", cwd=other)
    job.git("rm", "-q", GUARD, cwd=other)
    _commit(job, other, "Search: Trends round", "2027-01-08T12:00:00Z")
    job.git("push", "-q", "-f", "origin", f"side:{job.branch}", cwd=other)
    job.due(3)
    job.round(2, 0)
    job.run()
    assert (job.wt / GUARD).exists(), "the fix is gone from the Mac's worktree"
    assert job.git("rev-parse", job.branch) == held, "the Mac's branch moved"
    assert (job.ctl / "counter").read_text() == "0", "a round ran"
    assert job.issue_titles() == [NOT_DATA]
    assert GUARD in job.gh()["issues"][0]["body"]


@pytest.mark.parametrize("newer", ["with the fix", "without it"])
def test_what_a_merge_left_on_the_mac_is_compared_with_the_data_branch(job, newer):
    """The same, built so that the two branches share two commits, one with the fix and one
    without. git names one of them when asked what a branch changes, and merges against
    both. Whichever it names, what the merge leaves on the Mac is compared with what was
    there, and anything but data puts the branch back."""
    before, other = _a_fix_lands_on_the_data_branch(job)
    early, late = "2027-01-08T10:00:00Z", "2027-01-08T11:00:00Z"
    job.git("checkout", "-q", "-b", "with", before, cwd=other)
    (other / GUARD).parent.mkdir(parents=True, exist_ok=True)
    (other / GUARD).write_text("CHECKED = True\n")
    job.git("add", "-A", cwd=other)
    _commit(job, other, "the same file, from the side", late if newer == "with the fix" else early)
    job.git("checkout", "-q", "-b", "without", before, cwd=other)
    _commit(job, other, "nothing, from the side", early if newer == "with the fix" else late)
    job.git("checkout", "-q", job.branch, cwd=other)
    job.git("merge", "-q", "--no-ff", "--no-edit", "with", cwd=other)
    job.git("merge", "-q", "--no-ff", "--no-edit", "without", cwd=other)
    job.git("push", "-q", "origin", job.branch, cwd=other)
    job.run()
    assert job.issue_titles() == []
    held = job.git("rev-parse", job.branch)
    # second push: a merge of the two side commits, without the fix
    job.git("checkout", "-q", "with", cwd=other)
    job.git("merge", "-q", "--no-ff", "--no-commit", "without", cwd=other)
    job.git("rm", "-q", "-f", GUARD, cwd=other)
    _commit(job, other, "Search: Trends round", "2027-01-08T12:00:00Z")
    assert (
        len(job.git("merge-base", "--all", "HEAD", f"origin/{job.branch}", cwd=other).split()) == 2
    )
    job.git("push", "-q", "-f", "origin", f"with:{job.branch}", cwd=other)
    job.due(3)
    job.round(2, 0)
    job.run()
    assert (job.wt / GUARD).exists(), "the fix is gone from the Mac's worktree"
    assert job.git("rev-parse", job.branch) == held, "the Mac's branch moved"
    assert (job.ctl / "counter").read_text() == "0", "a round ran"
    assert job.issue_titles() == [NOT_DATA]


# -- what reaches the browser ---------------------------------------------------------------------
def _round_folder(tmp_path: Path) -> tuple[Path, Path]:
    """run_round.sh in a pipeline folder of its own, with an Ego Lite that only writes down the
    first line it is handed (the line that names the folder and the request)."""
    p = tmp_path / "pipeline"
    (p / "tools/trends").mkdir(parents=True)
    (p / "inputs/search").mkdir(parents=True)
    (p / "inputs/search/plan.json").write_text(json.dumps({"wait_seconds": [0, 0], "jobs": []}))
    for name in ("run_round.sh", "download_job.mjs"):
        (p / "tools/trends" / name).write_text((TOOLS / name).read_text())
    seen = tmp_path / "handed_to_the_browser"
    ego = tmp_path / "ego-browser"
    ego.write_text(f'#!/bin/bash\nhead -n 1 >>"{seen}"\necho OCH_STATUS=ok\n')
    ego.chmod(0o755)
    return p, seen


@pytest.mark.parametrize(
    "request_id",
    [
        'JP-13_A_1";require("child_process").execSync("id");//',
        "JP-13_A_1\\",
        "JP-13_A_$(id)",
        "JP-13_A_`id`",
        "../../outside",
    ],
)
def test_a_request_id_that_is_not_in_the_plans_form_never_reaches_the_browser(tmp_path, request_id):
    """run_round.sh writes each request's id into the first line of the script it hands Ego
    Lite, between double quotes, and the download is saved in a folder of that name. The plan
    makes ids of letters, digits, dot, dash and underscore. One of any other form (a plan
    somebody wrote by hand) would end the quotes and be read as JavaScript in a browser signed
    in as Cayden, or name a folder outside the downloads. A round that is handed one asks
    nothing at all: a plan that holds it is not the plan the pipeline wrote."""
    p, seen = _round_folder(tmp_path)
    done = subprocess.run(
        [BASH, str(p / "tools/trends/run_round.sh"), "0", "JP-13_A_0a1b2c3d", request_id],
        env={**os.environ, "HOME": str(tmp_path), "EGO_BROWSER": str(tmp_path / "ego-browser")},
        capture_output=True,
        text=True,
        timeout=60,
    )
    handed = seen.read_text().splitlines() if seen.exists() else []
    assert handed == [], handed
    assert done.returncode == 2, done.stdout + done.stderr
    assert "STOPPED" in done.stdout


def test_a_round_of_the_plans_own_ids_is_handed_to_the_browser_as_before(tmp_path):
    p, seen = _round_folder(tmp_path)
    ids = ["JP-13_A_0a1b2c3d", "US-NY-501_S-cost_of_living_fccf31fa"]
    done = subprocess.run(
        [BASH, str(p / "tools/trends/run_round.sh"), "0", *ids],
        env={**os.environ, "HOME": str(tmp_path), "EGO_BROWSER": str(tmp_path / "ego-browser")},
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert done.returncode == 0, done.stdout + done.stderr
    assert seen.read_text().splitlines() == [
        f'const OCH = {{ root: "{p}", job: "{i}" }};' for i in ids
    ]
