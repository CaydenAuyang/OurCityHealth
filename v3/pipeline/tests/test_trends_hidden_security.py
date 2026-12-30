"""Security pass on pull request 97 (2026-12-30), by the thread that did its break pass and
built none of it: the monthly job pulls only what a page reads, and opens an issue when a
month's downloads hide a city.

The job runs on the Mac as Cayden, with his GitHub sign-in. So each test asks what somebody
who can push a branch to the repository, or only open an issue in it, can make the job ask of
Google or write on GitHub in his name. The job and ``run_round.sh`` are the real scripts; the
stand-ins are test_trends_monthly.py's.
"""

from __future__ import annotations

import json

import pytest

from .test_trends_hidden_break import CANNOT_TELL, as_the_data_branch_reads
from .test_trends_monthly import EGO, HIDES, MERSIN, Job
from .test_trends_monthly import pytestmark as _needs  # noqa: F401  (same machine needs)

pytestmark = _needs
PULLS_YML = "v3/pipeline/config/search/pulls.yml"
PLAN = "v3/pipeline/inputs/search/plan.json"
NOT_DATA = "Monthly refresh: the search branch holds changes that are not data"


@pytest.fixture
def job(tmp_path):
    return as_the_data_branch_reads(Job(tmp_path))


def _push_to_the_search_branch(job: Job, change) -> None:
    other = job.tmp / "other"
    job.git("clone", "-q", "-b", job.branch, str(job.origin), str(other), cwd=job.tmp)
    change(other)
    job.git("add", "-A", cwd=other)
    job.git("commit", "-q", "-m", "pushed by somebody else", cwd=other)
    job.git("push", "-q", "origin", job.branch, cwd=other)


def test_which_requests_are_asked_for_is_not_the_search_branchs_to_say(job):
    """`index_requests_for` decides how much is asked of Google: `all` is 869 more requests a
    month. It is a line of pulls.yml, and the job's branch may change two lines of that file
    and no other. Pushed to GitHub's copy of the branch, the setting is not taken in, no round
    is made under it, nothing merges, and an issue names the file."""
    job.open_pr()

    def ask_for_all(other):
        with (other / PULLS_YML).open("a") as fh:
            fh.write("index_requests_for: all\n")

    _push_to_the_search_branch(job, ask_for_all)
    job.checks(job.at_origin(job.branch), "pass")
    downloads = (job.ctl / "counter").read_text()
    job.due(3)
    job.round(2, 0)
    job.run()
    assert "index_requests_for" not in (job.wt / PULLS_YML).read_text()
    assert (job.ctl / "counter").read_text() == downloads, "a round ran under it"
    assert not job.gh()["merged"]
    assert job.issue_titles() == [NOT_DATA]
    assert "pulls.yml" in job.gh()["issues"][0]["body"]


def test_a_plan_pushed_to_the_search_branch_is_written_again_before_any_request(job):
    """The plan file is data, so GitHub's copy of the branch may change it: a plan that marks
    every request as asked for, say. The Mac takes the commit in and then writes the plan
    again from its own pipeline and settings, before it counts what is due and before the
    browser is handed a request. What the round reads is never the plan that was pushed."""
    job.open_pr()

    def every_request(other):
        plan = json.loads((other / PLAN).read_text())
        plan["pushed"] = "by somebody else"
        plan["jobs"] = [{"id": "XX_S-safety_1", "phase": "index", "asked": True}]
        (other / PLAN).write_text(json.dumps(plan))

    _push_to_the_search_branch(job, every_request)
    seen = job.ctl / "plan_at_round"
    (job.ctl / "ego.py").write_text(
        EGO.replace(
            "first = sys.stdin.readline()\n",
            "first = sys.stdin.readline()\n"
            'plan = Path(re.search(r\'root: "([^"]+)"\', first).group(1))'
            ' / "inputs/search/plan.json"\n'
            '(ctl / "plan_at_round").write_text(plan.read_text())\n',
        )
    )
    job.due(2)
    job.round(1, 0)
    job.run()
    assert seen.exists(), job.log()
    assert "pushed" not in json.loads(seen.read_text())
    calls = [c[:2] for c in job.och_calls()]
    assert ["search", "plan"] in calls
    assert job.issue_titles() == []


OFFICIAL = "v3/data/official/tokyo/economy.json"


def test_which_official_figures_are_published_is_not_the_search_branchs_to_say(job):
    """A set's own request is asked for where its city and issue have a published official
    figure, and the plan reads that from `v3/data/official/`. `v3/data/` is the job's to
    change, so as built GitHub's copy of the month's branch had a say as well: a file pushed
    there that says `published` was taken in, and the plan the Mac wrote next asked Google
    for that set. With a file for each set that is the 869 requests a month `all` would add,
    by another way than the setting. The job's own build writes these files as the data
    branch has them, from the same inputs, so a change to them is not the job's and is not
    taken in."""
    job.open_pr()

    def publish_more(other):
        (other / OFFICIAL).parent.mkdir(parents=True)
        (other / OFFICIAL).write_text('{"city": "tokyo", "issue": "economy", "published": true}\n')

    _push_to_the_search_branch(job, publish_more)
    job.checks(job.at_origin(job.branch), "pass")
    downloads = (job.ctl / "counter").read_text()
    job.due(3)
    job.round(2, 0)
    job.run()
    assert not (job.wt / OFFICIAL).exists(), "the Mac took the file in"
    assert (job.ctl / "counter").read_text() == downloads, "a round ran under it"
    assert not job.gh()["merged"]
    assert job.issue_titles() == [NOT_DATA]
    assert "v3/data/official/" in job.gh()["issues"][0]["body"]


@pytest.mark.parametrize(
    ("path", "quoted"),
    [
        ("v3/data/Official/zzz/a.json", True),
        ("v3/data/OFFICIAL/tokyo/economy.json", True),
        ("v3/data/offi\u200ccial/zzz/a.json", False),  # a letter HFS+ leaves out of a name
        ("v3/data/of\ufb01cial/zzz/a.json", False),  # one letter that folds to "fi"
        ("v3/data/offi\u200ccial/zzz/a.json", True),
    ],
    ids=["Official", "OFFICIAL", "a letter that is not seen", "a ligature", "the same, quoted"],
)
def test_a_folder_the_macs_disk_reads_as_official_is_not_taken_in_either(job, path, quoted):
    """Found by /security-review in this pass's own fix. The rule above went by the name as
    git has it, and the plan reads the folder as the disk has it. The Mac's disk takes
    `Official` for `official`, so a file pushed as `v3/data/Official/...` was data by its
    name and landed among the official figures all the same. A name with a letter outside
    ASCII can read as another name on that disk too, and git prints such a name raw where
    `core.quotePath` is off. The pipeline writes neither kind of name under v3/data/."""
    job.open_pr()
    if not quoted:
        job.git("config", "core.quotePath", "false", cwd=job.repo)

    def publish_more(other):
        (other / path).parent.mkdir(parents=True)
        (other / path).write_text('{"city": "tokyo", "issue": "economy", "published": true}\n')

    _push_to_the_search_branch(job, publish_more)
    job.checks(job.at_origin(job.branch), "pass")
    downloads = (job.ctl / "counter").read_text()
    job.due(3)
    job.round(2, 0)
    job.run()
    assert not (job.wt / path).exists(), "the Mac took the file in"
    assert (job.ctl / "counter").read_text() == downloads, "a round ran under it"
    assert not job.gh()["merged"]
    assert job.issue_titles() == [NOT_DATA]


def test_official_figures_that_change_on_the_data_branch_are_taken_in_as_before(job):
    """The other side of the test above. The Actions refresh changes the official figures on
    the data branch every month; the job merges the data branch in and goes on, and its pull
    request merges."""
    job.open_pr()
    (job.seed / OFFICIAL).parent.mkdir(parents=True)
    (job.seed / OFFICIAL).write_text('{"city": "tokyo", "issue": "economy", "published": true}\n')
    job.git("add", "-A", cwd=job.seed)
    job.git("commit", "-qm", "official figures of the month", cwd=job.seed)
    job.git("push", "-q", str(job.origin), "v3", cwd=job.seed)
    job.run()
    assert (job.wt / OFFICIAL).exists()
    assert job.issue_titles() == []
    job.checks(job.at_origin(job.branch), "pass")
    job.run()
    assert job.gh()["merged"], job.log()
    assert job.issue_titles() == []


def test_the_job_adds_its_words_only_to_an_issue_of_its_own_label(job):
    """Anyone can open an issue with the job's title; only somebody with write access can
    label it `refresh`. The job asks GitHub for open issues with that label and no others, so
    a stranger's issue of the same title is never the one it comments on."""
    (job.ctl / "lost").write_text(MERSIN + "\n")
    job.open_pr()
    asked = job.gh_calls("issue", "list")
    assert asked
    for call in asked:
        assert call[call.index("--label") + 1] == "refresh"
        assert call[call.index("--state") + 1] == "open"
        assert call[call.index("--repo") + 1] == "CaydenAuyang/OurCityHealth"
    made = job.gh_calls("issue", "create")
    assert made and all(c[c.index("--label") + 1] == "refresh" for c in made)
    assert all(c[c.index("--assignee") + 1] == "CaydenAuyang" for c in made)


@pytest.mark.parametrize("which", ["a city is hidden", "the job cannot tell"])
def test_neither_new_issue_carries_the_macs_home_folder_or_the_browsers_words(job, which):
    """Issues are public. The job's log holds what the browser round printed, and the build's
    log names files under the home folder."""
    job.due(2)
    job.round(1, 0)
    job.progress(100, 238)
    job.run()
    assert "someone@example.test" in job.log()
    job.due(0)
    job.progress(238, 238)
    (job.ctl / "lost").write_text(MERSIN + "\n")
    if which == "the job cannot tell":
        (job.ctl / "compare_fails").touch()
    job.open_pr()
    (issue,) = job.gh()["issues"]
    want = HIDES if which == "a city is hidden" else CANNOT_TELL
    assert issue["title"] == want.format(job.month)
    assert str(job.home) not in issue["body"]
    assert "someone@example.test" not in issue["body"]
    assert job.home.name not in issue["title"]


def test_the_record_of_cities_said_is_the_jobs_alone_to_read(job):
    """The state folder holds the job's log and its records. It is closed to other accounts
    on the Mac, and the record of hidden cities is inside it and nowhere else."""
    (job.ctl / "lost").write_text(MERSIN + "\n")
    job.open_pr()
    record = job.state / f"hidden-{job.month}"
    assert record.read_text().split() == ["mersin"]
    assert job.state.stat().st_mode & 0o077 == 0
    strays = [p for p in job.home.rglob("hidden-*") if p.parent != job.state]
    assert strays == []
    assert job.git("status", "--porcelain") == "", "the job left something in its worktree"
