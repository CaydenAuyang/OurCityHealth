"""Break pass on the monthly search job (2026-12-20), by a thread that built none of it.

Each test is one way a month on the Mac goes wrong: the Mac asleep and woken, two runs at once,
a Google block, the network dropping, a conflict on the pulls branch, the time zone changing,
Ego Lite not running, gh signed out, a full disk, a download that did not finish, the kit run
twice, and an uninstall after a run that failed. The job, ``run_round.sh`` and the kit are the
real scripts; the stand-ins are test_trends_monthly.py's.
"""

from __future__ import annotations

import ast
import json
import os
import plistlib
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from och_pipeline.search import build as B

from .test_search import MONTHS, _add_rows, _csv, _value, tokyo_raw  # noqa: F401  (a fixture)
from .test_trends_monthly import BASH, DUE_JOBS, NOTHING, TOOLS, Job
from .test_trends_monthly import pytestmark as _needs  # noqa: F401  (same machine needs)

pytestmark = _needs
RAW = "v3/pipeline/inputs/search/raw"


@pytest.fixture
def job(tmp_path):
    return Job(tmp_path)


def start(job: Job) -> subprocess.Popen:
    """Start a run and come back while it is still going. It is its own process group, as a
    launchd job is, so the whole of it can be stopped at once."""
    (job.state / "backoff_until").unlink(missing_ok=True)
    (job.ctl / "round_calls").unlink(missing_ok=True)
    return subprocess.Popen(
        [BASH, str(job.wt / "v3/pipeline/tools/trends/monthly.sh")],
        env={**job.env, "OCH_SEARCH_TODAY": job.today},
        start_new_session=True,
    )


def wait_for(path: Path, seconds: float = 30) -> None:
    end = time.time() + seconds
    while not path.exists():
        assert time.time() < end, f"{path.name} never appeared"
        time.sleep(0.05)


# -- two runs at once, and the Mac asleep mid-run -------------------------------------------------
def test_a_run_that_was_killed_outright_does_not_hold_the_next_one_back(job):
    """The Mac loses power mid-round. Nothing removes the lock. The next run must see that no
    run holds it, and go on; under the six-hour rule alone the job sat out six hours."""
    job.due(3)
    job.round(2, 0, seconds=3)
    job.progress(100, 238)
    run = start(job)
    wait_for(job.ctl / "round_calls")
    os.killpg(run.pid, signal.SIGKILL)
    run.wait(timeout=30)
    assert (job.state / "lock").exists(), "the lock should outlive a kill"
    job.round(2, 0)
    assert job.run() == 0
    assert job.pulls(), job.log()
    assert not (job.state / "lock").exists()


def test_a_run_still_going_after_six_hours_keeps_its_lock(job):
    """The Mac slept in the middle of a round and woke seven hours later. The run goes on from
    where it was. A second run started then must not take its lock for a dead one's: the two
    would work in one worktree at once."""
    job.due(3)
    job.round(2, 0, seconds=2)
    job.progress(100, 238)
    first = start(job)
    wait_for(job.ctl / "round_calls")
    lock = job.state / "lock"
    os.utime(lock, (time.time() - 7 * 3600,) * 2)
    second = subprocess.run(
        [BASH, str(job.wt / "v3/pipeline/tools/trends/monthly.sh")],
        env={**job.env, "OCH_SEARCH_TODAY": job.today},
        capture_output=True,
        timeout=120,
    )
    assert second.returncode == 0
    assert first.wait(timeout=120) == 0
    assert "removing a stale lock" not in job.log()
    assert (job.ctl / "counter").read_text() == "2", "two rounds ran at once"
    assert job.pulls() == ["pull_1.csv", "pull_2.csv"]


def test_a_run_stopped_by_launchd_frees_its_lock(job):
    """`launchctl bootout` (a second install, a logout, a restart) ends the job with SIGTERM."""
    job.due(3)
    job.round(2, 0, seconds=3)
    job.progress(100, 238)
    run = start(job)
    wait_for(job.ctl / "round_calls")
    os.kill(run.pid, signal.SIGTERM)
    run.wait(timeout=30)
    assert not (job.state / "lock").exists()


# -- a conflict on the pulls branch ---------------------------------------------------------------
def test_a_pull_request_merged_by_a_person_while_the_mac_holds_a_newer_round(job):
    """Cayden merges the open pull request by hand. The Mac has since made a round it has not
    pushed. The branch then holds the merged rows and its own: the two must come together
    without a person, and the round must not be lost."""
    pr = job.open_pr()
    (job.ctl / "refuse_push").touch()  # the network is away for one run
    job.due(3)
    job.round(2, 0)
    job.run()
    assert job.pulls(job.branch, at=job.wt) == ["pull_1.csv", "pull_2.csv"]
    (job.ctl / "refuse_push").unlink()
    gh = [str(job.tmp / "bin/gh"), "pr", "merge", str(pr["number"]), "--squash", "--subject", "x"]
    subprocess.run(gh, env=job.env, check=True)
    job.due(0)
    job.run()
    job.run()
    assert job.issue_titles() == [], job.log()
    assert job.pulls() == ["pull_1.csv", "pull_2.csv"]


def test_a_round_pushed_after_the_pull_request_was_merged_elsewhere_comes_together(job):
    """The same, with rows on both sides: the pull request held one round when it was merged,
    and the Mac's branch has that round and a later one."""
    job.due(3)
    job.round(1, 0)
    job.data("new")
    job.run()
    (pr,) = job.gh()["prs"]
    job.round(1, 0)
    (job.ctl / "refuse_push").touch()
    job.run()  # a second round, on the Mac only
    (job.ctl / "refuse_push").unlink()
    gh = [str(job.tmp / "bin/gh"), "pr", "merge", str(pr["number"]), "--squash", "--subject", "x"]
    subprocess.run(gh, env=job.env, check=True)  # merged at the first round
    job.due(0)
    job.run()
    job.run()
    assert job.issue_titles() == [], job.log()
    assert job.pulls() == ["pull_2.csv"] or job.pulls() == ["pull_1.csv", "pull_2.csv"]
    rows = (job.wt / "v3/pipeline/inputs/search/raw/manifest.csv").read_text().splitlines()
    assert rows == ["job_id,path,status", "job,job/pull_1.csv,ok", "job,job/pull_2.csv,ok"]


# -- helpers for the faults below -----------------------------------------------------------------
def git_that(job: Job, body: str) -> None:
    """Put a `git` in front of the real one that misbehaves as ``body`` says, then hands on."""
    real = subprocess.run(["which", "git"], capture_output=True, text=True, check=True).stdout
    job._script(job.tmp / "bin/git", f'REAL="{real.strip()}"\n{body}\nexec "$REAL" "$@"')


def gh_that(job: Job, before: str) -> None:
    """Make the stand-in gh do ``before`` (Python) ahead of its own answer."""
    gh = job.ctl / "gh.py"
    mark = "kind, verb = argv[0], argv[1]\n"
    text = gh.read_text()
    assert mark in text
    gh.write_text(text.replace(mark, mark + before + "\n"))


SIGNED_OUT = """\
if (ctl / "gh_signed_out").exists():
    print("To get started with GitHub CLI, please run:  gh auth login", file=sys.stderr)
    sys.exit(4)"""


# -- the network dropping --------------------------------------------------------------------------
def test_a_push_that_landed_though_the_answer_was_lost_is_not_sent_twice(job):
    git_that(
        job,
        'if [ "$1" = push ] && [ -e "$OCH_TEST_CTL/push_answer_lost" ]; then\n'
        '  rm "$OCH_TEST_CTL/push_answer_lost"; "$REAL" "$@"\n'
        '  echo "fatal: the remote end hung up" >&2; exit 1\nfi',
    )
    (job.ctl / "push_answer_lost").touch()
    job.due(3)
    job.round(2, 0)
    job.progress(100, 238)
    job.run()
    assert "push failed; next run retries" in job.log()
    assert job.pulls() == ["pull_1.csv", "pull_2.csv"]  # it did land
    job.round(1, 0)
    job.run()
    assert job.pulls() == ["pull_1.csv", "pull_2.csv", "pull_3.csv"]
    assert job.issue_titles() == [] and not (job.state / "push_failed").exists()


def test_a_merge_that_landed_though_the_answer_was_lost_leaves_nothing_stuck(job):
    """The network drops while GitHub answers the merge. The pull request is merged, gh says
    it failed, and the same run goes on to make a round on the branch that was just merged."""
    gh_that(
        job,
        'lost = kind == "pr" and verb == "merge" and (ctl / "merge_answer_lost").exists()',
    )
    gh = job.ctl / "gh.py"
    gh.write_text(
        gh.read_text().replace(
            '    pr["state"] = "merged"\n',
            '    pr["state"] = "merged"\n'
            "    if lost:\n"
            '        (ctl / "merge_answer_lost").unlink()\n'
            '        state["merged"].append({"number": pr["number"], "sha": head, "args": argv})\n'
            "        save()\n"
            '        print("error connecting to api.github.com", file=sys.stderr)\n'
            "        sys.exit(1)\n",
        )
    )
    job.due(3)
    job.round(1, 0)
    job.data("new")
    job.run()
    head = job.at_origin(job.branch)
    job.checks(head, "pass")
    (job.ctl / "merge_answer_lost").touch()
    job.round(1, 0)
    job.run()  # merged (answer lost), then a round on top
    assert [m["sha"] for m in job.gh()["merged"]] == [head]
    job.due(0)
    job.run()
    job.run()
    assert job.issue_titles() == [], job.log()
    job.checks(job.at_origin(job.branch), "pass")
    for mark in job.state.glob("last_merge"):
        mark.unlink()
    job.run()
    rows = job.git(
        "--git-dir", str(job.origin), "show", "v3:v3/pipeline/inputs/search/raw/manifest.csv"
    ).splitlines()
    assert rows == ["job_id,path,status", "job,job/pull_1.csv,ok", "job,job/pull_2.csv,ok"]


def test_checks_that_could_not_be_read_are_not_taken_for_checks_that_failed(job):
    """GitHub does not answer `gh pr checks` for a moment (the network, a 502). That is not a
    failed check: nothing is run again and no issue says a check failed twice."""
    gh_that(
        job,
        'if kind == "pr" and verb == "checks" and (ctl / "checks_unreachable").exists():\n'
        '    print("error connecting to api.github.com", file=sys.stderr)\n'
        "    sys.exit(1)",
    )
    job.open_pr()
    head = job.at_origin(job.branch)
    job.checks(head, "pass")
    (job.ctl / "checks_unreachable").touch()
    job.run()
    assert job.issue_titles() == [] and not job.gh().get("reruns"), job.log()
    assert not job.gh()["merged"]
    (job.ctl / "checks_unreachable").unlink()
    job.run()
    assert [m["sha"] for m in job.gh()["merged"]] == [head]


# -- gh signed out ---------------------------------------------------------------------------------
def test_with_gh_signed_out_the_downloads_go_on_and_the_job_says_what_is_wrong(job):
    """Issues go through gh, so a job whose gh is signed out cannot say so on GitHub. It keeps
    downloading and pushing (git has its own sign-in), merges nothing, and its log and its dry
    run name the cause."""
    gh_that(job, SIGNED_OUT)
    (job.ctl / "gh_signed_out").touch()
    job.due(3)
    job.round(2, 0)
    job.data("new")
    job.run()
    assert job.pulls() == ["pull_1.csv", "pull_2.csv"]
    assert not job.gh()["prs"] and not job.gh()["issues"]
    assert "gh is not signed in" in job.log()
    out = job.dry_run()
    assert "gh is not signed in" in out and "none open" not in out
    # signed in again: the pull request opens, nothing was lost
    (job.ctl / "gh_signed_out").unlink()
    job.due(0)
    job.run()
    assert len(job.gh()["prs"]) == 1


# -- what the job merges by itself -----------------------------------------------------------------
def test_code_moved_into_a_data_folder_is_not_data(job):
    """`git diff --name-only` pairs a deleted file with a new one that reads the same and shows
    only the new name. A commit that moves a file of code into v3/data would then list data
    paths alone, though it takes the code away."""
    code = job.seed / "v3/pipeline/src/check.py"
    code.parent.mkdir(parents=True)
    code.write_text("".join(f"def check_{i}():\n    return {i}\n" for i in range(40)))
    job.git("add", "-A", cwd=job.seed)
    job.git("commit", "-qm", "a check", cwd=job.seed)
    job.git("push", "-q", str(job.origin), "v3", cwd=job.seed)
    pr = job.open_pr()
    other = job.tmp / "other"
    job.git("clone", "-q", "-b", job.branch, str(job.origin), str(other), cwd=job.tmp)
    job.git("mv", "v3/pipeline/src/check.py", "v3/data/check.py", cwd=other)
    job.git("commit", "-qm", "tidy", cwd=other)
    job.git("push", "-q", "origin", job.branch, cwd=other)
    job.checks(job.at_origin(job.branch), "pass")
    job.run()
    job.checks(job.at_origin(job.branch), "pass")
    job.run()
    assert not job.gh()["merged"] and pr["state"] == "open"
    assert "v3/pipeline/src/check.py" in job.files_at_origin("v3")
    assert job.issue_titles() == [
        "Monthly refresh: the search branch holds changes that are not data"
    ]


def test_googles_list_of_areas_is_not_the_jobs_to_change(job):
    """inputs/search/ also holds trends_geos.json, the list an area must be in to be pulled at
    all. The job never writes it. A change to it on the search branch drops cities from search
    and is not data."""
    geos = job.seed / "v3/pipeline/inputs/search/trends_geos.json"
    geos.write_text('{"HK": "Hong Kong", "US-NY-501": "New York NY"}\n')
    job.git("add", "-A", cwd=job.seed)
    job.git("commit", "-qm", "areas", cwd=job.seed)
    job.git("push", "-q", str(job.origin), "v3", cwd=job.seed)
    job.open_pr()
    other = job.tmp / "other"
    job.git("clone", "-q", "-b", job.branch, str(job.origin), str(other), cwd=job.tmp)
    (other / "v3/pipeline/inputs/search/trends_geos.json").write_text('{"HK": "Hong Kong"}\n')
    job.git("commit", "-qam", "one area fewer", cwd=other)
    job.git("push", "-q", "origin", job.branch, cwd=other)
    job.checks(job.at_origin(job.branch), "pass")
    job.run()
    job.checks(job.at_origin(job.branch), "pass")
    job.run()
    assert not job.gh()["merged"]
    assert "New York" in job.git(
        "--git-dir", str(job.origin), "show", "v3:v3/pipeline/inputs/search/trends_geos.json"
    )


# -- a Google block, and rounds that bring nothing -------------------------------------------------
def test_a_round_in_which_every_request_fails_its_page_check_is_not_repeated_every_hour(job):
    """Google changes the page and every request fails its page check. Nothing is downloaded
    and nothing is written down, so every request stays due. Asking for all of them again each
    hour is 960 page loads a day that can only end in a block."""
    job.due(5)
    job.round(0, 3)
    job.progress(100, 238)
    job.run()
    assert (job.ctl / "round_calls").read_text() == "5"
    job.run(wait_out_backoff=False)  # the next hour
    assert not (job.ctl / "round_calls").exists(), "the same round again an hour later"


def test_rounds_that_bring_nothing_for_a_day_open_an_issue(job):
    """A block that does not lift (a consent page, a sign-in page, a captcha every time) is
    backed off from three hours at a time, for ever. After a day of it somebody is told."""
    job.due(5)
    job.round(0, 2)
    job.progress(100, 238)
    job.run()
    assert job.issue_titles() == []
    stamp = job.state / "round_empty"
    assert stamp.exists(), sorted(p.name for p in job.state.iterdir())
    stamp.write_text(str(int(stamp.read_text().split()[0]) - 24 * 3600 - 1) + " 8\n")
    job.run()
    assert job.issue_titles() == ["Monthly refresh: the search job's rounds bring no downloads"]
    # a round that works clears it
    job.round(1, 0)
    job.run()
    assert not stamp.exists() and job.pulls() == ["pull_1.csv"]


# -- a full disk, a step failing halfway -----------------------------------------------------------
def test_downloads_that_could_not_be_committed_are_not_thrown_away(job):
    """The disk fills as the round is committed: `git add` takes the downloads and `git commit`
    fails. The next run starts by setting the worktree straight (`git reset --hard`), which
    deletes files that are staged and not committed. The downloads must still be there."""
    git_that(
        job,
        'for a in "$@"; do if [ "$a" = commit ] && [ -e "$OCH_TEST_CTL/commit_fails" ]; then\n'
        '  echo "fatal: unable to write new commit: No space left on device" >&2\n'
        "  exit 128\nfi; done",
    )
    (job.ctl / "commit_fails").touch()
    job.due(3)
    job.round(2, 0)
    job.progress(100, 238)
    job.run()
    raw = job.wt / "v3/pipeline/inputs/search/raw"
    assert sorted(p.name for p in (raw / "job").iterdir()) == ["pull_1.csv", "pull_2.csv"]
    job.round(0, 0)
    job.due(0)
    job.run()  # the disk is still full
    assert sorted(p.name for p in (raw / "job").iterdir()) == ["pull_1.csv", "pull_2.csv"], (
        job.log()
    )
    assert "pull_1.csv" in (raw / "manifest.csv").read_text()
    (job.ctl / "commit_fails").unlink()  # space again
    job.run()
    assert job.pulls() == ["pull_1.csv", "pull_2.csv"]


@pytest.mark.parametrize("mark", ["push_failed", "space_failed"])
def test_a_mark_the_full_disk_left_empty_does_not_silence_the_issue(job, mark):
    """`date +%s >mark` on a full disk leaves an empty file. The six hours are counted from
    what the mark holds, so an empty one must not stop the count for good."""
    if mark == "push_failed":
        (job.ctl / "refuse_push").touch()
    else:
        (job.ctl / "space_fails").touch()
    (job.state / mark).write_text("")
    job.due(3)
    job.round(1, 0)
    job.progress(100, 238)
    job.run()
    stamp = job.state / mark
    assert stamp.read_text().strip().isdigit(), "the mark is still empty"
    stamp.write_text(str(int(stamp.read_text()) - 6 * 3600 - 1))
    job.run()
    assert len(job.issue_titles()) == 1


def test_a_git_lock_left_by_a_run_that_was_killed_is_cleared(job):
    """A run killed inside a git command leaves index.lock in the worktree's git folder. Every
    git command after it fails, the downloads are never committed, and nothing says so."""
    job.due(3)
    job.round(1, 0)
    job.progress(100, 238)
    job.run()
    gitdir = Path(job.git("rev-parse", "--absolute-git-dir"))
    lock = gitdir / "index.lock"
    lock.write_text("")
    os.utime(lock, (time.time() - 3600,) * 2)
    job.round(1, 0)
    job.run()
    assert job.pulls() == ["pull_1.csv", "pull_2.csv"], job.log()
    assert not lock.exists()


def test_a_commit_that_keeps_failing_opens_an_issue_after_six_hours(job):
    git_that(
        job,
        'for a in "$@"; do if [ "$a" = commit ] && [ -e "$OCH_TEST_CTL/commit_fails" ]; then\n'
        '  echo "fatal: unable to write new commit: No space left on device" >&2\n'
        "  exit 128\nfi; done",
    )
    (job.ctl / "commit_fails").touch()
    job.due(3)
    job.round(1, 0)
    job.progress(100, 238)
    job.run()
    job.round(0, 0)
    job.run()
    assert job.issue_titles() == []
    stamp = job.state / "commit_failed"
    stamp.write_text(str(int(stamp.read_text()) - 6 * 3600 - 1))
    job.run()
    assert job.issue_titles() == ["Monthly refresh: the search job cannot commit its downloads"]


def test_a_copy_of_the_script_that_was_cut_short_is_not_run(job):
    """The job runs from a copy of itself in its state folder. On a full disk the copy is cut
    short, and bash would run the part that is there: whatever half of a run that is."""
    job._script(
        job.tmp / "bin/cp",
        'if [ -e "$OCH_TEST_CTL/disk_full" ]; then\n'
        "  for last; do :; done\n"
        '  head -n 300 "$1" >"$last"; echo "cp: $last: No space left on device" >&2; exit 1\nfi\n'
        'exec /bin/cp "$@"',
    )
    job.due(3)
    job.round(1, 0)
    job.progress(100, 238)
    job.run()
    whole = (job.state / "monthly-run.sh").read_text()
    (job.ctl / "disk_full").touch()
    done = subprocess.run(
        [BASH, str(job.wt / "v3/pipeline/tools/trends/monthly.sh")],
        env={**job.env, "OCH_SEARCH_TODAY": job.today},
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert done.returncode == 1 and "could not copy itself" in done.stderr
    assert (job.state / "monthly-run.sh").read_text() == whole
    assert not list(job.state.glob("monthly-run.sh.*")), "a cut-off copy was left behind"
    (job.ctl / "disk_full").unlink()
    job.round(1, 0)
    assert job.run() == 0 and job.pulls() == ["pull_1.csv", "pull_2.csv"]


def test_an_issue_is_opened_however_long_a_line_of_the_log_is(job):
    """GitHub takes an issue of at most 65,536 characters. One long line in a build log (a
    download with a cell that goes on for ever) would mean the failure is never said."""
    gh_that(
        job,
        'if kind == "issue" and verb in ("create", "comment") and len(opt("--body")) > 65536:\n'
        '    print("Body is too long (maximum is 65536 characters)", file=sys.stderr)\n'
        "    sys.exit(1)",
    )
    och = job.ctl / "och.py"
    och.write_text(
        och.read_text().replace(
            'sys.exit("ValueError: a pull could not be read")',
            'sys.exit("ValueError: row " + "9" * 200000 + " is not a month")',
        )
    )
    job.data("new")
    (job.ctl / "build_fails").touch()
    job.run()
    (issue,) = job.gh()["issues"]
    assert issue["title"] == "Monthly refresh: search build failed"
    assert "ValueError: row 999" in issue["body"] and len(issue["body"]) < 30000


# -- a run that never ends -------------------------------------------------------------------------
def test_a_run_that_hangs_is_stopped_and_said(job):
    """Ego Lite does not answer, or a push waits on a network that went away without a word.
    launchd starts no second run while one is going, so a run that never ends is the end of
    the job, and nothing would say so."""
    ego = job.ctl / "ego.py"
    ego.write_text(
        ego.read_text().replace(
            "time.sleep(float(wait))",
            'time.sleep(600 if (ctl / "hangs").exists() else float(wait))',
        )
    )
    (job.ctl / "hangs").touch()
    job.due(3)
    job.round(2, 0)
    job.progress(100, 238)
    (job.state / "backoff_until").unlink(missing_ok=True)
    run = subprocess.Popen(
        [BASH, str(job.wt / "v3/pipeline/tools/trends/monthly.sh")],
        env={**job.env, "OCH_SEARCH_TODAY": job.today, "OCH_SEARCH_LIMIT": "3"},
        start_new_session=True,
    )
    try:
        assert run.wait(timeout=60) != 0
    finally:
        try:
            os.killpg(run.pid, signal.SIGKILL)  # what launchd does with what a job leaves
        except ProcessLookupError:
            pass
    assert not (job.state / "lock").exists()
    assert "stopped" in job.log()
    (job.ctl / "hangs").unlink()
    job.run()
    assert job.issue_titles() == ["Monthly refresh: a run of the search job did not end"]
    assert job.pulls() == ["pull_1.csv", "pull_2.csv"]


def test_a_sleep_that_comes_back_at_once_does_not_stop_the_run(job):
    """The time limit is a sleep the run starts beside itself. A sleep that waits for nothing
    (the month-long rehearsal has one on the PATH, so that the pause between two requests
    takes no time) ended it at once, and the run was stopped in its first second, every
    hour. By the clock the limit has not passed: the run goes on, without a limit."""
    (job.tmp / "bin" / "sleep").write_text("#!/bin/bash\nexit 0\n")
    (job.tmp / "bin" / "sleep").chmod(0o755)
    job.due(3)
    job.round(2, 0)
    job.progress(100, 238)
    assert job.run() == 0, job.log()
    assert "is stopped" not in job.log()
    assert not (job.state / "run_stopped").exists()
    assert job.pulls() == ["pull_1.csv", "pull_2.csv"]


# -- a download that did not finish ----------------------------------------------------------------
REAL_EGO = r"""
# As test_trends_monthly's stand-in, with rows as download_job.mjs writes them: seven columns
# and the file's hash.
import hashlib, os, re, sys
from pathlib import Path

ctl = Path(os.environ["OCH_TEST_CTL"])
root = Path(re.search(r'root: "([^"]+)"', sys.stdin.readline()).group(1))
n = int((ctl / "counter").read_text()) + 1
(ctl / "counter").write_text(str(n))
raw = root / "inputs/search/raw"
(raw / "job").mkdir(parents=True, exist_ok=True)
text = f"Month,a: (Tokyo)\n2004-01,{n}\n"
(raw / "job" / f"pull_{n}.csv").write_text(text)
digest = hashlib.sha256(text.encode()).hexdigest()
with (raw / "manifest.csv").open("a") as fh:
    fh.write(f"job,job/pull_{n}.csv,2027-01-08T0{n}:00:00Z,{digest},Tokyo,ok,note\n")
print("OCH_STATUS=ok")
"""


def test_a_download_cut_short_after_its_row_was_written_is_set_aside_and_asked_for_again(job):
    """The Mac loses power a moment after a download: its row is in the manifest, its file is
    there and short. Committed, it would fail the check of the raw folder on every build
    until a person took it out. It is set aside with its row instead."""
    manifest = "v3/pipeline/inputs/search/raw/manifest.csv"
    (job.seed / manifest).write_text("job_id,path,retrieved_utc,sha256,area_shown,status,note\n")
    job.git("commit", "-qam", "the manifest as the pipeline writes it", cwd=job.seed)
    job.git("push", "-q", str(job.origin), "v3", cwd=job.seed)
    (job.ctl / "ego.py").write_text(REAL_EGO)
    job.due(2)
    job.progress(100, 238)
    job.run()
    assert job.pulls() == ["pull_1.csv", "pull_2.csv"]
    # the next round's two downloads are on disk with their rows when the power goes
    raw = job.wt / "v3/pipeline/inputs/search/raw"
    subprocess.run(
        [str(job.home / ".local/bin/ego-browser"), "nodejs"],
        input=f'const OCH = {{ root: "{job.wt / "v3/pipeline"}", job: "job0" }};\n',
        env=job.env,
        text=True,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [str(job.home / ".local/bin/ego-browser"), "nodejs"],
        input=f'const OCH = {{ root: "{job.wt / "v3/pipeline"}", job: "job1" }};\n',
        env=job.env,
        text=True,
        check=True,
        capture_output=True,
    )
    (raw / "job/pull_4.csv").write_text("Month,a: (To")  # cut short
    job.due(0)
    job.run()
    assert job.pulls() == ["pull_1.csv", "pull_2.csv", "pull_3.csv"]
    rows = job.git("--git-dir", str(job.origin), "show", f"{job.branch}:{manifest}")
    assert "pull_3.csv" in rows and "pull_4.csv" not in rows
    (kept,) = (job.state / "strays").iterdir()
    assert kept.name.endswith("job_pull_4.csv") and kept.read_text() == "Month,a: (To"
    assert "pull_4.csv" in job.log()


def test_a_pull_request_that_rewrites_a_download_the_data_branch_holds_is_not_merged(job):
    """A download is written once and its row is only ever added. A commit on the search
    branch that rewrites or deletes one the data branch already holds changes only data
    paths, and is not the job's: it would change published figures with nobody looking."""
    job.due(2)
    job.round(2, 0)
    job.data("new")
    job.run()
    job.checks(job.at_origin(job.branch), "pass")
    job.due(0)
    job.run()
    assert len(job.gh()["merged"]) == 1  # the data branch now holds pull_1 and pull_2
    (job.state / "last_merge").unlink()
    job.due(1)
    job.round(1, 0)
    job.data("newer")
    job.run()  # a later round, and the pull request for it
    other = job.tmp / "other"
    job.git("clone", "-q", "-b", job.branch, str(job.origin), str(other), cwd=job.tmp)
    (other / RAW / "job/pull_1.csv").write_text("pull 1, as somebody would have it\n")
    job.git("commit", "-qam", "a better pull", cwd=other)
    job.git("push", "-q", "origin", job.branch, cwd=other)
    job.checks(job.at_origin(job.branch), "pass")
    job.due(0)
    job.run()
    job.checks(job.at_origin(job.branch), "pass")
    job.run()
    assert len(job.gh()["merged"]) == 1, job.log()
    held = job.git("--git-dir", str(job.origin), "show", f"v3:{RAW}/job/pull_1.csv")
    assert held == "pull 1"
    assert job.issue_titles() == [
        "Monthly refresh: the search branch holds changes that are not data"
    ]


# -- the dry run tells what a run would meet -------------------------------------------------------
def test_dry_run_says_when_a_run_is_going_on_or_left_its_lock(job):
    job.due(3)
    job.round(2, 0, seconds=3)
    job.progress(100, 238)
    run = start(job)
    wait_for(job.ctl / "round_calls")
    done = subprocess.run(
        [BASH, str(job.wt / "v3/pipeline/tools/trends/monthly.sh"), "--dry-run"],
        env={**job.env, "OCH_SEARCH_TODAY": job.today},
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert f"A run of the job is going on now (process {run.pid})" in done.stdout
    os.killpg(run.pid, signal.SIGKILL)
    run.wait(timeout=30)
    out = job.dry_run()
    assert "A run that was killed left its lock. The next run takes it over." in out


def test_a_link_on_the_search_branch_is_not_data(job):
    """git carries links. One under the raw folder has a data path and points anywhere on the
    machine that checks the branch out."""
    job.open_pr()
    other = job.tmp / "other"
    job.git("clone", "-q", "-b", job.branch, str(job.origin), str(other), cwd=job.tmp)
    (other / RAW / "job").mkdir(exist_ok=True)
    os.symlink("/etc/hosts", other / RAW / "job/pull_7.csv")
    job.git("add", "-A", cwd=other)
    job.git("commit", "-qm", "a seventh pull", cwd=other)
    job.git("push", "-q", "origin", job.branch, cwd=other)
    job.checks(job.at_origin(job.branch), "pass")
    job.run()
    job.checks(job.at_origin(job.branch), "pass")
    job.run()
    assert not job.gh()["merged"], job.log()
    assert not (job.wt / RAW / "job/pull_7.csv").is_symlink(), "the link was checked out on the Mac"
    assert job.issue_titles() == [
        "Monthly refresh: the search branch holds changes that are not data"
    ]


# -- the Mac's own Python --------------------------------------------------------------------------
def _notes(tree: ast.AST):
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            yield from (a.annotation for a in node.args.args + node.args.kwonlyargs if a.annotation)
            if node.returns:
                yield node.returns
        elif isinstance(node, ast.AnnAssign):
            yield node.annotation


def _plan_folder(tmp_path: Path, rows: list[str] | None = None) -> Path:
    root = tmp_path / "pipeline"
    (root / "inputs/search/raw").mkdir(parents=True)
    plan = {
        "date_range": "2004-01-01 2026-12-31",
        "min_hours_between_pulls": 20,
        "pulls_min": 2,
        "pulls_target": 3,
        "jobs": [{"id": "a"}],
    }
    (root / "inputs/search/plan.json").write_text(json.dumps(plan))
    if rows:
        head = "job_id,path,retrieved_utc,sha256,area_shown,status,note"
        (root / "inputs/search/raw/manifest.csv").write_text("\n".join([head, *rows]) + "\n")
    return root


def test_due_jobs_keeps_to_what_the_macs_own_python_can_run(tmp_path):
    """macOS's own python3 is 3.9, and due_jobs.py says it runs there. When it does not, the
    job reads "no request is due" and downloads nothing, hour after hour."""
    tree = ast.parse((TOOLS / "due_jobs.py").read_text(), feature_version=(3, 9))
    held = any(
        isinstance(n, ast.ImportFrom)
        and n.module == "__future__"
        and n.names[0].name == "annotations"
        for n in tree.body
    )
    unions = [
        n.lineno
        for note in _notes(tree)
        for n in ast.walk(note)
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.BitOr)
    ]
    assert held or not unions, f"`X | Y` in an annotation on line {unions} fails on Python 3.9"
    old = os.environ.get("OCH_TEST_PY39") or shutil.which("python3.9")
    if old:  # and for real, where a 3.9 is at hand
        root = _plan_folder(tmp_path)
        done = subprocess.run(
            [old, str(TOOLS / "due_jobs.py"), str(root), "0"], capture_output=True, text=True
        )
        assert done.returncode == 0 and done.stdout == "a\n", done.stderr


def test_due_jobs_opens_only_downloads_inside_the_raw_folder(tmp_path):
    """The manifest is data, and a row names a path. A row that names a pipe (or /dev/zero)
    would hold the job for ever on its first read; one that names a file elsewhere on the Mac
    would have it read."""
    pipe = tmp_path / "pipe"
    os.mkfifo(pipe)
    (tmp_path / "outside.csv").write_text("Month,a\n2026-12,5\n")
    root = _plan_folder(
        tmp_path,
        [
            f"a,{pipe},2027-01-05T00:00:00Z,x,Tokyo,ok,",
            "a,../../../../outside.csv,2027-01-05T00:00:00Z,x,Tokyo,ok,",
            "a,../../../../outside.csv,2027-01-07T00:00:00Z,x,Tokyo,ok,",
        ],
    )
    inside = root / "inputs/search/raw/a"
    inside.mkdir()
    os.symlink(tmp_path / "outside.csv", inside / "link.csv")
    with (root / "inputs/search/raw/manifest.csv").open("a") as fh:
        fh.write("a,a/link.csv,2027-01-08T00:00:00Z,x,Tokyo,ok,\n")
    done = subprocess.run(
        [sys.executable, str(TOOLS / "due_jobs.py"), str(root), "0"],
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout == "a\n", "a file outside the raw folder was counted as this job's download"


def test_progress_counts_only_downloads_inside_the_raw_folder(tokyo_raw, tmp_path):  # noqa: F811
    """`search progress` is what the job reads on every run, before anything is staged and so
    before the check of the raw folder. A row that names a file outside the folder is not a
    download of the job's, however well the file reads."""
    _, jobs, raw = tokyo_raw
    job = jobs[0]
    rows = [
        (m, [_value(0, ci, mi, 2) for ci in range(len(job["items"]))])
        for mi, m in enumerate(MONTHS)
    ]
    outside = tmp_path / "outside.csv"
    outside.write_text(_csv(job["items"], "Tokyo", rows), encoding="utf-8")
    before = {r["job"]: r["pulls"] for r in B.status_rows(raw)}[job["id"]]
    _add_rows(
        raw,
        [
            [job["id"], "../outside.csv", "2026-12-10T12:00:00Z", "x", "Tokyo", "ok", ""],
            [job["id"], str(outside), "2026-12-11T12:00:00Z", "x", "Tokyo", "ok", ""],
        ],
    )
    assert {r["job"]: r["pulls"] for r in B.status_rows(raw)}[job["id"]] == before == 2


def test_requests_due_that_cannot_be_counted_are_not_taken_for_none_due(job):
    due = job.seed / "v3/pipeline/tools/trends/due_jobs.py"
    due.write_text(
        "import os, sys\nfrom pathlib import Path\n"
        'if (Path(os.environ["OCH_TEST_CTL"]) / "due_fails").exists():\n'
        '    sys.exit("TypeError: unsupported operand type(s) for |")\n' + DUE_JOBS
    )
    job.git("commit", "-qam", "due jobs that can fail", cwd=job.seed)
    job.git("push", "-q", str(job.origin), "v3", cwd=job.seed)
    (job.ctl / "due_fails").touch()
    job.due(3)
    job.round(2, 0)
    job.progress(100, 238)
    job.run()
    (issue,) = job.gh()["issues"]
    assert issue["title"] == "Monthly refresh: the search job cannot count the requests due"
    assert "TypeError: unsupported operand" in issue["body"]
    assert not (job.ctl / "round_calls").exists()
    (job.ctl / "due_fails").unlink()
    job.run()
    assert job.pulls() == ["pull_1.csv", "pull_2.csv"]


def test_a_python_environment_that_cannot_be_made_opens_an_issue_after_six_hours(job):
    """pip needs the network and a Python new enough. When it fails the job backs off an hour
    and tries again, for ever, and nothing was said."""
    job._script(
        job.tmp / "bin/python3",
        'case " $* " in *" -m venv "*) echo "Error: no venv" >&2; exit 1 ;; esac\n'
        f'exec "{sys.executable}" "$@"',
    )
    (job.state / "venv.req").write_text("another\n")  # the requirements changed
    job.due(3)
    job.round(2, 0)
    job.run()
    assert job.issue_titles() == [] and "pip install failed" in job.log()
    stamp = job.state / "venv_failed"
    stamp.write_text(str(int(stamp.read_text()) - 6 * 3600 - 1))
    job.run()
    assert job.issue_titles() == [
        "Monthly refresh: the search job cannot make its Python environment"
    ]


# -- the kit: install twice, uninstall after a run that failed ------------------------------------
@pytest.fixture
def mac(tmp_path):
    """A Mac the job is not installed on yet, with the old loop's folder in the checkout."""
    job = Job(tmp_path, installed=False, window="2026-11", today="2027-01-03")
    shutil.rmtree(job.state)
    job.old_loop()
    return job


def _installed_and_run(mac: Job) -> Job:
    done = mac.kit("install_monthly.sh")
    assert done.returncode == 0, done.stderr
    mac.due(3)
    mac.round(2, 0)
    mac.progress(0, 238)
    assert mac.run_as_launchd() == 0
    (mac.home / "Library/Logs/och-search-monthly.out").write_text("")  # launchd makes it
    return mac


# launchd as it can be on the Mac: a job that was told to go is still there for a moment, and
# cannot be loaded again until it has gone.
SLOW_LAUNCHCTL = """\
echo "$*" >>"$OCH_TEST_CTL/launchctl.log"
leaving="$OCH_TEST_CTL/leaving"
gone() { [ ! -e "$leaving" ] || [ "$(( $(date +%s) - $(cat "$leaving") ))" -ge 2 ]; }
case "$1" in
  bootstrap)
    gone || { echo "Bootstrap failed: 5: Input/output error" >&2; exit 5; }
    plutil -lint "$3" >/dev/null || exit 5; touch "$OCH_TEST_CTL/loaded" ;;
  bootout)
    [ -e "$OCH_TEST_CTL/loaded" ] || { echo "Boot-out failed: 3: No such process" >&2; exit 3; }
    rm "$OCH_TEST_CTL/loaded"; date +%s >"$leaving" ;;
  print) if [ -e "$OCH_TEST_CTL/loaded" ] || ! gone; then exit 0; fi; exit 113 ;;
esac
"""


def test_install_again_while_launchd_is_still_letting_the_job_go(mac):
    """`launchctl bootout` can come back before the job has gone, and `bootstrap` then fails
    with error 5. An install that gives up there has taken the job out and not put it back."""
    mac._script(mac.tmp / "bin/launchctl", SLOW_LAUNCHCTL)
    assert mac.kit("install_monthly.sh").returncode == 0
    again = mac.kit("install_monthly.sh")
    assert again.returncode == 0, again.stderr
    assert mac.on_the_mac()["loaded"] is True


def test_install_again_keeps_what_the_job_holds(mac):
    (mac.ctl / "refuse_push").touch()
    _installed_and_run(mac)  # two downloads, on this Mac only
    before = mac.on_the_mac()
    again = mac.kit("install_monthly.sh")
    assert again.returncode == 0, again.stderr
    assert mac.on_the_mac() == before
    assert mac.pulls(mac.branch, at=mac.wt) == ["pull_1.csv", "pull_2.csv"]
    (mac.ctl / "refuse_push").unlink()
    mac.due(0)
    assert mac.run_as_launchd() == 0
    assert mac.pulls() == ["pull_1.csv", "pull_2.csv"]


def test_install_checks_the_python_the_job_will_run_and_hands_it_to_the_job(mac):
    """The install is run from a terminal, whose PATH is not launchd's. `python3` there can
    be a new one while the job's own PATH finds macOS's 3.9, which cannot run the pipeline."""
    job_bin = mac.tmp / "jobbin"
    job_bin.mkdir()
    mac._script(
        job_bin / "python3",
        f'case "$*" in *version_info*) echo 3.9; exit 1 ;; esac\nexec "{sys.executable}" "$@"',
    )
    mac.env["OCH_SEARCH_PATH"] = os.pathsep.join(
        [str(job_bin), str(mac.tmp / "bin"), os.environ["PATH"]]
    )
    done = mac.kit("install_monthly.sh")
    assert done.returncode == 1 and "3.9" in done.stderr and "OCH_PYTHON" in done.stderr
    assert mac.on_the_mac() == NOTHING
    # named a newer one: it is checked, and the job is told to use it
    mac.env["OCH_PYTHON"] = sys.executable
    done = mac.kit("install_monthly.sh")
    assert done.returncode == 0, done.stderr
    env = plistlib.loads(mac.plist.read_bytes())["EnvironmentVariables"]
    assert env["OCH_PYTHON"] == sys.executable
    assert env["PATH"] == mac.env["OCH_SEARCH_PATH"]


def test_uninstall_after_a_run_that_was_killed_does_not_wait_six_hours(mac):
    """A run that lost power left its lock. Nothing is going on, and nothing would be lost."""
    _installed_and_run(mac)
    mac.due(3)
    mac.round(0, 0, seconds=5)  # a round that is waiting on the browser, with nothing downloaded
    run = start(mac)
    wait_for(mac.ctl / "round_calls")
    os.killpg(run.pid, signal.SIGKILL)
    run.wait(timeout=30)
    assert (mac.state / "lock").exists()
    done = mac.kit("uninstall_monthly.sh")
    assert done.returncode == 0, done.stdout + done.stderr
    assert mac.on_the_mac() == NOTHING


def test_uninstall_with_discard_ends_a_run_that_is_going_on(mac):
    """launchd ends the job's run when the job is booted out. A run started by hand is not
    launchd's to end, and it would go on writing into folders that were just removed."""
    _installed_and_run(mac)
    mac.due(3)
    mac.round(2, 0, seconds=2)
    run = start(mac)
    wait_for(mac.ctl / "round_calls")
    done = mac.kit("uninstall_monthly.sh", "--discard")
    assert done.returncode == 0, done.stdout + done.stderr
    assert run.wait(timeout=30) != 0, "the run went on after the job was removed"
    time.sleep(5)  # long enough for what the round had started to write its download
    assert mac.on_the_mac() == NOTHING


@pytest.mark.parametrize("failed", ["the build", "a conflict", "the Space step"])
def test_uninstall_after_a_run_that_failed_leaves_nothing(mac, failed):
    _installed_and_run(mac)
    if failed == "the build":
        mac.progress(238, 238)
        mac.data("new")
        (mac.ctl / "build_fails").touch()
    elif failed == "a conflict":
        (mac.seed / "v3/pipeline/config/release.yml").write_text("contract_version: '1.9'\n")
        mac.git("commit", "-qam", "a release", cwd=mac.seed)
        mac.git("push", "-q", str(mac.origin), "v3", cwd=mac.seed)
        other = mac.tmp / "other"
        mac.git("clone", "-q", "-b", mac.branch, str(mac.origin), str(other), cwd=mac.tmp)
        (other / "v3/pipeline/config/release.yml").write_text("contract_version: '2.0'\n")
        mac.git("commit", "-qam", "another release", cwd=other)
        mac.git("push", "-q", "origin", mac.branch, cwd=other)
    else:
        (mac.ctl / "space_fails").touch()
    mac.due(1)
    mac.round(0, 0)
    mac.run_as_launchd()
    assert mac.on_the_mac()["state"], "the run left no state to remove"
    done = mac.kit("uninstall_monthly.sh")
    assert done.returncode == 0, done.stdout + done.stderr
    assert mac.on_the_mac() == NOTHING
    # and it installs again afterwards
    assert mac.kit("install_monthly.sh").returncode == 0 and mac.on_the_mac()["loaded"] is True


def test_uninstall_names_the_run_that_is_going_on(mac):
    _installed_and_run(mac)
    mac.due(3)
    mac.round(0, 0, seconds=3)
    run = start(mac)
    wait_for(mac.ctl / "round_calls")
    refused = mac.kit("uninstall_monthly.sh")
    assert refused.returncode == 1 and f"(process {run.pid})" in refused.stdout
    assert run.wait(timeout=60) == 0


# -- the Mac asleep for a week and then woken -----------------------------------------------------
def test_a_run_frozen_for_a_week_by_sleep_keeps_the_worktree_to_itself(job):
    """The lid closes in the middle of a round and opens a week later. The run is where it
    was. launchd starts the hour it missed at once, while that run is still going."""
    job.due(3)
    job.round(2, 0, seconds=2)
    job.progress(100, 238)
    first = start(job)
    wait_for(job.ctl / "round_calls")
    os.killpg(first.pid, signal.SIGSTOP)
    week = time.time() - 7 * 86400
    for path in [job.state / "lock", *(job.state / "lock").iterdir()]:
        os.utime(path, (week, week))
    second = subprocess.run(
        [BASH, str(job.wt / "v3/pipeline/tools/trends/monthly.sh")],
        env={**job.env, "OCH_SEARCH_TODAY": job.today},
        capture_output=True,
        timeout=120,
    )
    os.killpg(first.pid, signal.SIGCONT)
    assert second.returncode == 0 and first.wait(timeout=120) == 0
    assert (job.ctl / "counter").read_text() == "2", "two rounds ran in one worktree"
    assert job.pulls() == ["pull_1.csv", "pull_2.csv"] and not (job.state / "lock").exists()


def test_two_runs_that_find_a_dead_runs_lock_make_one_round(job):
    gone = subprocess.Popen(["true"])
    gone.wait()
    lock = job.state / "lock"
    lock.mkdir()
    (lock / f"pid.{gone.pid}").touch()
    job.due(3)
    job.round(2, 0, seconds=1)
    job.progress(100, 238)
    script = str(job.wt / "v3/pipeline/tools/trends/monthly.sh")
    env = {**job.env, "OCH_SEARCH_TODAY": job.today}
    both = [subprocess.Popen([BASH, script], env=env) for _ in range(2)]
    assert [p.wait(timeout=120) for p in both] == [0, 0]
    assert (job.ctl / "counter").read_text() == "2"
    assert job.pulls() == ["pull_1.csv", "pull_2.csv"] and not lock.exists()


def test_woken_before_the_network_is_back_the_job_waits_and_loses_nothing(job):
    job.due(3)
    job.round(1, 0)
    job.progress(100, 238)
    job.run()
    away = job.origin.with_name("origin.away")
    job.origin.rename(away)  # GitHub cannot be reached
    assert job.run() == 0
    assert "fetch failed" in job.log() and "backing off 600 s" in job.log()
    assert not (job.ctl / "round_calls").exists() and job.issue_titles() == []
    away.rename(job.origin)
    job.run()
    assert job.pulls() == ["pull_1.csv", "pull_2.csv"]


# -- Ego Lite not running --------------------------------------------------------------------------
def test_with_ego_lite_gone_rounds_bring_nothing_and_a_day_of_it_is_said(job):
    """The Space step is the first to notice, and has its own issue. Where it does not (it
    passed, and Ego Lite went away after), every round ends at its first request."""
    (job.home / ".local/bin/ego-browser").unlink()
    job.due(3)
    job.progress(100, 238)
    job.run()
    assert job.issue_titles() == [] and "backing off 10800 s" in job.log()
    stamp = job.state / "round_empty"
    stamp.write_text(f"{int(stamp.read_text().split()[0]) - 86401} 8\n")
    job.run()
    assert job.issue_titles() == ["Monthly refresh: the search job's rounds bring no downloads"]


# -- the time zone changing mid-month --------------------------------------------------------------
@pytest.mark.skipif(not shutil.which("faketime"), reason="needs faketime")
@pytest.mark.parametrize(
    ("zone", "clock", "month"),
    [
        # the same evening, flown from Hong Kong to New York: the local date goes back a day
        # and UTC goes on
        ("Asia/Hong_Kong", "2027-01-03 06:30:00", "2026-11"),  # 22:30 on the 2nd by UTC
        ("America/New_York", "2027-01-02 20:30:00", "2026-12"),  # 01:30 on the 3rd by UTC
        ("Pacific/Kiritimati", "2027-01-03 13:59:00", "2026-11"),  # 23:59 on the 2nd by UTC
        ("Pacific/Pago_Pago", "2027-01-02 13:01:00", "2026-12"),  # 00:01 on the 3rd by UTC
    ],
)
def test_the_month_turns_at_the_same_moment_in_every_zone(tmp_path, zone, clock, month):
    job = Job(tmp_path, window="2026-11")
    done = subprocess.run(
        ["faketime", clock, BASH, str(job.wt / "v3/pipeline/tools/trends/monthly.sh"), "--dry-run"],
        env={**job.env, "TZ": zone},
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert done.returncode == 0, done.stderr
    assert f"Month to pull: {month} " in done.stdout
    assert f"Working branch: search/pulls-{month}." in done.stdout


# -- a full disk, for real -------------------------------------------------------------------------
@pytest.fixture
def small_disk(tmp_path):
    """The Mac's home folder on a disk of its own (48 MB), which a test can fill. The origin
    stays outside it: GitHub is not full. Needs root on Linux, so it runs where it can."""
    if sys.platform != "linux" or os.geteuid() != 0 or not shutil.which("mount"):
        pytest.skip("needs root on Linux to mount a small disk")
    job = Job(tmp_path)
    keep = job.tmp / "home.keep"
    job.home.rename(keep)
    job.home.mkdir()
    mounted = subprocess.run(
        ["mount", "-t", "tmpfs", "-o", "size=48m", "tmpfs", str(job.home)], capture_output=True
    )
    if mounted.returncode:
        pytest.skip("this machine does not let a test mount a disk")
    try:
        subprocess.run(["cp", "-a", f"{keep}/.", str(job.home)], check=True)
        shutil.rmtree(keep)
        yield job
    finally:
        subprocess.run(["umount", "-l", str(job.home)], capture_output=True)


def _fill(job: Job) -> Path:
    ballast = job.home / "ballast"
    with ballast.open("wb", buffering=0) as fh:
        for size in (1 << 20, 1 << 12, 1):
            try:
                while fh.write(b"\0" * size):
                    pass
            except OSError:
                pass
    return ballast


def _sound(job: Job) -> None:
    """Every download GitHub holds has its row and its bytes, and nothing else is there."""
    manifest = job.git("--git-dir", str(job.origin), "show", f"{job.branch}:{RAW}/manifest.csv")
    listed = sorted(row.split(",")[1].split("/")[1] for row in manifest.splitlines()[1:])
    assert listed == job.pulls()
    for name in listed:
        text = job.git("--git-dir", str(job.origin), "show", f"{job.branch}:{RAW}/job/{name}")
        assert text == f"pull {name[5:-4]}", f"{name} went up cut short"
    assert job.git("status", "--porcelain") == ""
    job.git("fsck", "--no-dangling", "--no-progress")


def test_a_full_disk_stops_the_job_and_nothing_is_lost_once_there_is_room(small_disk):
    job = small_disk
    job.due(3)
    job.round(1, 0)
    job.progress(100, 238)
    job.run()
    assert job.pulls() == ["pull_1.csv"]
    ballast = _fill(job)
    job.round(2, 0)
    for _ in range(3):  # three hours with no room at all
        job.run()
    ballast.unlink()
    job.round(2, 0)
    job.run()
    assert job.pulls()[0] == "pull_1.csv" and len(job.pulls()) >= 3, job.log()
    _sound(job)


def test_a_disk_that_fills_in_the_middle_of_a_round_loses_no_download(small_disk):
    job = small_disk
    job.due(4)
    job.round(3, 0, seconds=1.5)
    job.progress(100, 238)
    run = start(job)
    wait_for(job.ctl / "round_calls")
    time.sleep(2)  # the first download is in
    ballast = _fill(job)
    run.wait(timeout=120)
    job.round(0, 0)
    job.run()  # an hour later, still full
    ballast.unlink()
    job.round(1, 0)
    job.run()
    assert "pull_1.csv" in job.pulls(), job.log()
    _sound(job)
    assert job.issue_titles() == []


def test_a_run_that_ends_before_its_time_limit_is_set_up_says_nothing(tmp_path):
    """Found on 2026-12-30, when the January rehearsal failed on a busy machine with
    "nap: unbound variable". A run is given four hours by a watcher that sleeps in the
    background, and the run stops the watcher when it ends. A run that ends at once (one
    that is backing off, say) can stop the watcher before the watcher has started its sleep,
    and the watcher's own TERM trap then read a variable that was not set yet. The run
    itself had ended well, but the line went to launchd's error log. Here ``date`` takes a
    second, the watcher is stopped while it is still reading the clock, and it has to end
    without a word."""
    text = (TOOLS / "monthly.sh").read_text(encoding="utf-8")
    first = text.index('LIMIT="${OCH_SEARCH_LIMIT:-14400}"')
    last = text.index("WATCH=$!", first) + len("WATCH=$!")
    shim, flag = tmp_path / "bin", tmp_path / "reading_the_clock"
    shim.mkdir()
    (shim / "date").write_text(
        f'#!/bin/sh\n: >"{flag}"\nsleep 1\nexec "{shutil.which("date")}" "$@"\n', encoding="utf-8"
    )
    (shim / "date").chmod(0o755)
    script = "\n".join(
        [
            "set -u",
            f'STATE="{tmp_path}"',
            "say() { :; }",
            f'PATH="{shim}:$PATH"',
            text[first:last],
            f'while [ ! -e "{flag}" ]; do sleep 0.05; done',
            'kill "$WATCH"',
            'wait "$WATCH"',
            'echo "the watcher ended with $?"',
        ]
    )
    done = subprocess.run([BASH, "-c", script], capture_output=True, text=True, timeout=60)
    assert done.stderr == "", done.stderr
    assert "the watcher ended with 0" in done.stdout, done.stdout
    assert not (tmp_path / "run_stopped").exists()
