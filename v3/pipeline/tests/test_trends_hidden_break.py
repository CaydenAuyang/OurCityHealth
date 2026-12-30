"""Break pass on the hidden-city issue of the monthly search job (pull request 97, 2026-12-30),
by a thread that built none of it.

Each test is one way the month goes wrong around the issue "the search downloads for <month>
hide a city": GitHub refusing the issue, GitHub out of reach, a run killed at the wrong
moment, the record of what was said in a state it cannot be read or written in, the issue
closed and a second city, city names made of characters a shell or grep reads as its own, and
a disk that fills in the middle of a run. The job is the real script; the stand-ins are
test_trends_monthly.py's, with one change: `search compare --lost` here answers as the real
one does once the pull request has merged (the data branch then holds what the job holds, so
no city is lost against it).
"""

from __future__ import annotations

import os
import signal

import pytest

from .test_trends_monthly import HIDES, MACAU, MERSIN, OCH, Job
from .test_trends_monthly import pytestmark as _needs  # noqa: F401  (same machine needs)
from .test_trends_monthly_break import (  # noqa: F401  (small_disk is a fixture)
    gh_that,
    small_disk,
    start,
)

pytestmark = _needs
CANNOT_TELL = "Monthly refresh: the search job cannot tell whether the downloads for {} hide a city"

# The comparison is with the data branch. Once the pull request has merged, the data branch
# holds the same staged files as the job, and the real `search compare --lost` prints nothing.
_ASK = (
    '    if "--lost" in argv:'
    "  # only the cities whose search is no longer shown; nothing when none\n"
)
_SAME = (
    '    same = (against / "a.json").read_text() == Path("staged/search/a.json").read_text()\n'
    '    if (ctl / "die_at_compare").exists():\n'
    "        import signal\n"
    '        (ctl / "die_at_compare").unlink()\n'
    "        os.killpg(os.getpgid(0), signal.SIGKILL)\n"
    '    if (ctl / "fill_at_compare").exists():\n'
    '        (ctl / "fill_at_compare").unlink()\n'
    '        with open(os.path.join(os.environ["HOME"], "ballast"), "wb", buffering=0) as fh:\n'
    "            for size in (1 << 20, 1 << 12, 1):\n"
    "                try:\n"
    "                    while fh.write(bytes(size)):\n"
    "                        pass\n"
    "                except OSError:\n"
    "                    pass\n"
    '    if "--lost" in argv and same:\n'
    "        pass\n"
    '    elif "--lost" in argv:\n'
)


def as_the_data_branch_reads(job: Job) -> Job:
    assert _ASK in OCH
    (job.ctl / "och.py").write_text(OCH.replace(_ASK, _SAME))
    return job


@pytest.fixture
def job(tmp_path):
    return as_the_data_branch_reads(Job(tmp_path))


def said(job: Job) -> str:
    """Every word the job has put on GitHub about hidden cities this month."""
    gh = job.gh()
    mine = {i["number"] for i in gh["issues"] if i["title"] == HIDES.format(job.month)}
    return "\n".join(
        [i["body"] for i in gh["issues"] if i["number"] in mine]
        + [c["body"] for c in gh["comments"] if c["number"] in mine]
    )


def merge_passes(job: Job) -> None:
    job.checks(job.at_origin(job.branch), "pass")


# -- GitHub does not take the issue, and the pull request merges ----------------------------------
def test_a_city_github_would_not_take_is_still_said_after_its_pull_request_merged(job):
    """GitHub takes the pull request and, a moment later, refuses the issue (a rate limit, a
    502). The next hour the checks have passed and the job merges first, as it always does.
    The comparison is with the data branch, which now hides the city too, so as built no later
    run found the city lost and it was never said: the first Cayden saw of it was the site."""
    (job.ctl / "lost").write_text(MERSIN + "\n")
    (job.ctl / "issues_fail").touch()
    job.open_pr()
    assert job.issue_titles() == []
    (job.ctl / "issues_fail").unlink()
    merge_passes(job)
    job.run()
    assert job.gh()["merged"], job.log()
    job.run()
    assert MERSIN in said(job), job.log()
    # and once, not every hour
    job.run()
    job.run()
    assert said(job).count(MERSIN) == 1


def test_a_city_hidden_while_github_could_not_be_asked_is_said_before_it_merges(job):
    """A later round hides a city in an hour when `gh` cannot reach GitHub (git can: the push
    goes up). The job could not ask for its pull request, so it stopped before the issue; the
    pull request's description was not brought up to date either. The next hour the checks of
    the pushed commit have passed and the job merges. The city has to be said by then."""
    job.open_pr()
    assert job.issue_titles() == []
    gh_that(
        job,
        'if (ctl / "api_down").exists() and kind != "auth":\n'
        '    print("error connecting to api.github.com", file=sys.stderr)\n'
        "    sys.exit(1)",
    )
    (job.ctl / "lost").write_text(MACAU + "\n")
    (job.ctl / "api_down").touch()
    job.due(1)
    job.round(1, 0)
    job.data("newer")
    job.run()
    assert job.issue_titles() == []
    (job.ctl / "api_down").unlink()
    job.due(0)
    merge_passes(job)
    job.run()
    assert job.gh()["merged"], job.log()
    job.run()
    assert MACAU in said(job), job.log()
    job.run()
    assert said(job).count(MACAU) == 1


def test_a_run_killed_before_it_could_say_a_city_does_not_leave_it_unsaid(job):
    """The Mac loses power after the build was pushed and before the comparison. The pull
    request was open from an earlier round, so the next run finds the pushed commit with its
    checks passed and merges it."""
    job.open_pr()
    (job.ctl / "lost").write_text(MACAU + "\n")
    job.due(1)
    job.round(1, 0)
    job.data("newer")
    (job.ctl / "die_at_compare").touch()
    run = start(job)
    run.wait(timeout=120)
    assert run.returncode == -signal.SIGKILL
    assert job.issue_titles() == []
    job.due(0)
    merge_passes(job)
    job.run()
    assert job.gh()["merged"], job.log()
    job.run()
    assert MACAU in said(job), job.log()
    job.run()
    assert said(job).count(MACAU) == 1


def test_a_comparison_that_could_not_be_made_is_still_said_after_the_merge(job):
    """The same hour, for the other issue: the comparison fails, GitHub refuses the issue, and
    the pull request merges the next hour. Nobody was told that the job could not tell."""
    (job.ctl / "compare_fails").touch()
    (job.ctl / "issues_fail").touch()
    job.open_pr()
    assert job.issue_titles() == []
    (job.ctl / "issues_fail").unlink()
    merge_passes(job)
    job.run()
    assert job.gh()["merged"], job.log()
    job.run()
    assert job.issue_titles() == [CANNOT_TELL.format(job.month)], job.log()


# -- the record of what was said -------------------------------------------------------------------
def test_a_run_killed_once_github_took_the_issue_says_the_city_once_more_at_most(job):
    """GitHub takes the issue and the run dies before it writes the city down. The next run
    cannot know, and says it once more. After that it is written down."""
    (job.ctl / "lost").write_text(MERSIN + "\n")
    gh_that(
        job,
        'die = kind == "issue" and verb == "create" and (ctl / "die_after_issue").exists()',
    )
    gh = job.ctl / "gh.py"
    text = gh.read_text()
    took = '"body": opt("--body"), "state": "open"}\n    )\n    save()\n'
    assert took in text
    gh.write_text(
        text.replace(
            took,
            took
            + "    if die:\n"
            + "        import signal\n"
            + '        (ctl / "die_after_issue").unlink()\n'
            + "        os.killpg(os.getpgid(0), signal.SIGKILL)\n",
        )
    )
    (job.ctl / "die_after_issue").touch()
    job.data("new")
    run = start(job)
    run.wait(timeout=120)
    assert run.returncode == -signal.SIGKILL
    assert job.issue_titles() == [HIDES.format(job.month)]
    for _ in range(4):
        job.run()
    assert 1 <= said(job).count(MERSIN) <= 2, job.log()
    assert (job.state / f"hidden-{job.month}").read_text().split() == ["mersin"]


@pytest.mark.parametrize("what", ["a folder", "a file nobody may read"])
def test_a_record_that_cannot_be_used_does_not_say_the_city_every_hour(job, what):
    """The record of the cities said is there and is no file the job can use (a folder of
    that name, a file it may not read). As built the job found every hidden city new each
    hour, and said it without the daily limit, hour after hour until the merge."""
    if what == "a file nobody may read" and os.geteuid() == 0:
        pytest.skip("root reads every file")
    record = job.state / f"hidden-{job.month}"
    job.state.mkdir(parents=True, exist_ok=True)
    if what == "a folder":
        record.mkdir()
    else:
        record.write_text("")
        record.chmod(0)
    (job.ctl / "lost").write_text(MERSIN + "\n")
    job.open_pr()
    for _ in range(4):
        job.run()
    assert said(job).count(MERSIN) == 1, job.log()


def test_a_merge_github_refuses_does_not_say_the_city_every_hour_without_a_record(job):
    """The job asks once more just before it merges, and there, with no record to go by, it
    says the city again and not under the daily limit: twice is better than not at all. A
    merge GitHub refuses is tried again every hour, though, so that second time has to be
    once for the commit and not once an hour."""
    record = job.state / f"hidden-{job.month}"
    job.state.mkdir(parents=True, exist_ok=True)
    record.mkdir()
    (job.ctl / "lost").write_text(MERSIN + "\n")
    job.open_pr()
    merge_passes(job)
    (job.ctl / "refuse_merge").touch()
    for _ in range(5):
        job.run()
    assert not job.gh()["merged"]
    assert 1 <= said(job).count(MERSIN) <= 2, job.log()


def test_a_second_city_after_the_issue_was_closed_opens_a_new_one(job):
    """The issue says: close this once it is read. A city hidden later in the month is then
    said in an issue of its own, and names only the new city."""
    (job.ctl / "lost").write_text(MERSIN + "\n")
    job.open_pr()
    gh = job.gh()
    gh["issues"][0]["state"] = "closed"
    job.set_gh(issues=gh["issues"])
    (job.ctl / "lost").write_text(MACAU + "\n" + MERSIN + "\n")
    job.due(1)
    job.round(1, 0)
    job.data("newer")
    job.run()
    first, second = job.gh()["issues"]
    assert second["title"] == HIDES.format(job.month) and second["state"] == "open"
    assert MACAU in second["body"] and MERSIN not in second["body"]
    assert not job.gh()["comments"]


def test_a_city_said_this_month_is_not_said_again_after_the_merge_and_a_new_round(job):
    """After the merge the branch starts again from the data branch. Later rounds of the same
    month open a second pull request; a city the first one hid stays hidden and is not news."""
    (job.ctl / "lost").write_text(MERSIN + "\n")
    job.open_pr()
    merge_passes(job)
    job.run()
    assert job.gh()["merged"]
    (job.state / "last_merge").unlink()
    job.due(1)
    job.round(1, 0)
    job.data("newer")
    job.run()
    job.due(0)
    job.run()
    assert len([p for p in job.gh()["prs"] if p["state"] == "open"]) == 1, job.log()
    assert said(job).count(MERSIN) == 1 and not job.gh()["comments"]


# -- city names -----------------------------------------------------------------------------------
ODD = [
    "-n",
    "--help",
    ".*",
    "a",
    "ab",
    "a b",
    "x[1]",
    "a\\b",
    "ñandú",
    "%s%n",
    "@CaydenAuyang",
    '$(touch "$OCH_TEST_CTL/pwned")',
    '`touch "$OCH_TEST_CTL/pwned"`',
    '";touch "$OCH_TEST_CTL/pwned";"',
]


def test_city_names_reach_grep_and_the_issue_as_plain_text(job):
    """A city's name is a file's name in the staged folder. Whatever it is made of, it is
    compared with the record as plain text, written into the issue inside a code block, and
    never read by the shell. Each city is said once, and a name that begins another is not
    taken for it."""
    lines = [f"{name}: search is no longer shown (1 term set before)" for name in ODD]
    (job.ctl / "lost").write_text("\n".join(lines) + "\n")
    job.open_pr()
    (issue,) = job.gh()["issues"]
    for line in lines:
        assert f"\n    {line}\n" in issue["body"], line
    job.run()
    job.run()
    assert len(job.gh()["issues"]) == 1 and not job.gh()["comments"], job.log()
    assert not (job.ctl / "pwned").exists()
    assert (job.state / f"hidden-{job.month}").read_text().splitlines() == ODD
    # one more city, whose name begins with one already said
    (job.ctl / "lost").write_text("\n".join([*lines, "a b c: search is no longer shown"]) + "\n")
    job.due(1)
    job.round(1, 0)
    job.data("newer")
    job.run()
    (comment,) = job.gh()["comments"]
    assert "a b c: search is no longer shown" in comment["body"]
    assert all(line not in comment["body"] for line in lines)


# -- a disk that fills in the middle of a run ------------------------------------------------------
def test_a_disk_that_fills_before_the_city_is_said_does_not_say_it_every_hour(
    small_disk,  # noqa: F811
):
    """The build has been pushed, the disk fills, and the job comes to the city it has to
    say. It cannot keep its record. Whatever it manages, it does not say the city hour after
    hour, and once there is room the city is on record."""
    job = as_the_data_branch_reads(small_disk)
    (job.ctl / "lost").write_text(MERSIN + "\n")
    (job.ctl / "fill_at_compare").touch()
    job.data("new")
    job.run()
    ballast = job.home / "ballast"
    assert ballast.exists(), "the disk was not filled"
    for _ in range(3):  # three hours with no room: the job cannot even copy itself
        job.run()
    assert said(job).count(MERSIN) <= 1
    ballast.unlink()
    for _ in range(3):
        job.run()
    assert 1 <= said(job).count(MERSIN) <= 2, job.log()
    assert (job.state / f"hidden-{job.month}").read_text().split() == ["mersin"]
