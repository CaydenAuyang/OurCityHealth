"""The monthly search job on the Mac (tools/trends/monthly.sh), run for real.

The script is run as launchd runs it, against a throwaway origin on this machine. Three things
are stand-ins, because the real ones need the Mac: ``gh`` (it answers from a small state file
and squash-merges in the throwaway origin), the pipeline's Python (``search progress``, ``roll``
and the builds write what the test tells them to) and the browser round (it writes the pulls the
test asks for). Git, bash and the script itself are the real ones.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import shutil
import subprocess
import sys
import textwrap
import time
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1] / "tools/trends"
OWNER = "CaydenAuyang"

pytestmark = pytest.mark.skipif(
    sys.platform == "win32" or not all(shutil.which(x) for x in ("bash", "git", "jq", "shasum")),
    reason="needs bash, git, jq and shasum, as the Mac and the CI image have",
)


def _month(today: str) -> str:
    """The month the job pulls on a day, as the script works it out."""
    t = dt.date.fromisoformat(today)
    y, m = t.year, t.month - (1 if t.day >= 3 else 2)
    while m < 1:
        y, m = y - 1, m + 12
    return f"{y}-{m:02d}"


# The Mac's /bin/bash is 3.2. To run these tests under another shell than this machine's
# /bin/bash (a bash 3.2 built from source, say), name it here.
BASH = os.environ.get("OCH_TEST_BASH", "/bin/bash")


GH = r"""
import json, os, subprocess, sys
from pathlib import Path

ctl, origin = Path(os.environ["OCH_TEST_CTL"]), os.environ["OCH_TEST_ORIGIN"]
state_file = ctl / "gh.json"
state = json.loads(state_file.read_text())
argv = sys.argv[1:]
with (ctl / "gh.log").open("a") as fh:
    fh.write(json.dumps(argv) + "\n")


def git(*args, check=True):
    return subprocess.run(
        ["git", "--git-dir", origin, *args], capture_output=True, text=True, check=check
    ).stdout.strip()


def opt(name, default=None):
    return argv[argv.index(name) + 1] if name in argv else default


def save():
    state_file.write_text(json.dumps(state, indent=1))


def head_of(pr):
    if pr["cross"]:
        return pr["sha"]
    return git("rev-parse", "-q", "--verify", f"refs/heads/{pr['head']}", check=False)


def shown(pr):
    return {
        "number": pr["number"],
        "headRefName": pr["head"],
        "baseRefName": pr["base"],
        "headRefOid": head_of(pr),
        "isCrossRepository": pr["cross"],
        "headRepositoryOwner": {"login": pr["owner"]},
        "author": {"login": pr["owner"]},
        "state": pr["state"].upper(),
    }


def out(value):
    text = json.dumps(value)
    if "--jq" in argv or "-q" in argv:
        expr = opt("--jq") or opt("-q")
        text = subprocess.run(
            ["jq", "-r", expr], input=text, capture_output=True, text=True, check=True
        ).stdout.rstrip("\n")
    if text:
        print(text)


def find(number):
    return next(p for p in state["prs"] if p["number"] == int(number))


kind, verb = argv[0], argv[1]
if kind == "issue" and (ctl / "issues_fail").exists():
    print("could not reach github.com", file=sys.stderr)
    sys.exit(1)
if kind == "pr" and verb == "list":
    # Like the real one: --head is a branch name, and a fork's branch of that name matches.
    prs = [p for p in state["prs"] if p["state"] == "open" and p["head"] == opt("--head")]
    if opt("--base"):
        prs = [p for p in prs if p["base"] == opt("--base")]
    out([shown(p) for p in sorted(prs, key=lambda p: -p["number"])])
elif kind == "pr" and verb == "create":
    state["next"] += 1
    state["prs"].append(
        {"number": state["next"], "head": opt("--head"), "base": opt("--base"),
         "state": "open", "cross": False, "owner": "CaydenAuyang", "body": opt("--body")}
    )
    save()
    print(f"https://github.com/CaydenAuyang/OurCityHealth/pull/{state['next']}")
elif kind == "pr" and verb == "view":
    out(shown(find(argv[2])))
elif kind == "pr" and verb == "checks":
    pr = find(argv[2])
    result = state["checks"].get(head_of(pr), "none")
    extra = ctl / "push_after_checks"
    if extra.exists():  # somebody pushes to the branch just after the checks were read
        subprocess.run(["bash", str(extra)], check=True)
        extra.unlink()
    if result == "pass":
        print("All checks were successful")
    elif result == "pending":
        print("Some checks are still pending")
        sys.exit(8)
    elif result == "fail":
        print("Some checks were not successful")
        sys.exit(1)
    else:
        print(f"no checks reported on the '{pr['head']}' branch")
        sys.exit(1)
elif kind == "pr" and verb == "merge":
    pr = find(argv[2])
    head = head_of(pr)
    want = opt("--match-head-commit")
    if want and want != head:
        print("Head branch was modified. Review and try the merge again.", file=sys.stderr)
        sys.exit(1)
    if (ctl / "refuse_merge").exists():
        print("Pull request is not mergeable", file=sys.stderr)
        sys.exit(1)
    if not pr["cross"]:
        base = git("rev-parse", f"refs/heads/{pr['base']}")
        env = {**os.environ, "GIT_AUTHOR_NAME": "gh", "GIT_AUTHOR_EMAIL": "gh@example.test",
               "GIT_COMMITTER_NAME": "gh", "GIT_COMMITTER_EMAIL": "gh@example.test"}
        new = subprocess.run(
            ["git", "--git-dir", origin, "commit-tree", f"{head}^{{tree}}", "-p", base,
             "-m", opt("--subject", "merge")],
            capture_output=True, text=True, check=True, env=env,
        ).stdout.strip()
        git("update-ref", f"refs/heads/{pr['base']}", new)
    pr["state"] = "merged"
    state["merged"].append({"number": pr["number"], "sha": head, "args": argv})
    save()
elif kind == "issue" and verb == "list":
    out([i for i in state["issues"] if i["state"] == "open"])
elif kind == "issue" and verb == "create":
    state["next"] += 1
    state["issues"].append(
        {"number": state["next"], "title": opt("--title"), "body": opt("--body"), "state": "open"}
    )
    save()
elif kind == "issue" and verb == "comment":
    state["comments"].append({"number": int(argv[2]), "body": opt("--body")})
    save()
else:
    print(f"stand-in gh: not handled: {argv}", file=sys.stderr)
    sys.exit(2)
"""

OCH = r"""
import json, os, re, sys
from pathlib import Path

ctl = Path(os.environ["OCH_TEST_CTL"])
argv = sys.argv[1:]
pulls = Path("config/search/pulls.yml")


def window():
    return re.search(r'date_range: "\S+ (\d{4}-\d{2})', pulls.read_text()).group(1)


if argv[:2] == ["search", "progress"]:
    if (ctl / "progress_fails").exists():
        sys.exit("Traceback: the plan could not be read")
    print(json.dumps({"window": window(), **json.loads((ctl / "progress.json").read_text())}))
elif argv[:2] == ["search", "roll"]:
    month = argv[argv.index("--through") + 1]
    pulls.write_text(f'date_range: "2004-01-01 {month}-28"\n')
    Path("inputs/search/plan.json").write_text(json.dumps({"date_range": f"2004-01-01 {month}-28"}))
elif argv in (["search", "build"], ["build"]):
    if (ctl / "build_fails").exists():
        print(f"wrote {Path.cwd() / 'staged/search/a.json'}")
        sys.exit("ValueError: a pull could not be read")
    version = (ctl / "data").read_text().strip()
    target = Path("staged/search/a.json") if argv[0] == "search" else Path("../data/search.json")
    target.write_text(json.dumps({"v": version}) + "\n")
elif argv == ["validate"]:
    pass
else:
    sys.exit(f"stand-in pipeline: not handled: {argv}")
"""

DUE_JOBS = """\
import os
from pathlib import Path

for i in range(int((Path(os.environ["OCH_TEST_CTL"]) / "due").read_text())):
    print(f"job{i}")
"""

RUN_ROUND = """\
#!/bin/bash
# stand-in for the browser round: writes the pulls the test asks for
HERE="$(cd "$(dirname "$0")" && pwd)"
RAW="$HERE/../../inputs/search/raw"
read -r PULLS RC WAIT <"$OCH_TEST_CTL/round"
echo "browser profile someone@example.test"  # what a round prints lands in the job's log
sleep "${WAIT:-0}"
for i in $(seq 1 "$PULLS"); do
  n="$(( $(cat "$OCH_TEST_CTL/counter") + 1 ))"; echo "$n" >"$OCH_TEST_CTL/counter"
  mkdir -p "$RAW/job"
  echo "pull $n" >"$RAW/job/pull_$n.csv"
  echo "job,job/pull_$n.csv,ok" >>"$RAW/manifest.csv"
done
exit "$RC"
"""


class Job:
    """One Mac, one origin, and the job between them."""

    def __init__(
        self,
        tmp: Path,
        *,
        launched: bool = False,
        auto_merge_main: bool = True,
        today: str = "2027-01-08",
        window: str | None = None,
    ):
        self.tmp = tmp
        self.today = today
        self.month = _month(today)
        self.branch = f"search/pulls-{self.month}"
        self.base = "main" if launched else "v3"
        self.origin = tmp / "origin.git"
        # The Mac's own layout under a throwaway home, so the script's defaults are what run.
        self.home = tmp / "home"
        self.repo = self.home / "Code" / "OurCityHealth"
        self.wt = self.home / "Code" / "och-search"
        self.state = self.home / "Library" / "Application Support" / "och-search"
        self.ctl = tmp / "ctl"
        bin_ = tmp / "bin"
        for d in (self.ctl, self.home, bin_, self.state / "venv/bin"):
            d.mkdir(parents=True)
        self.env = {
            **{k: v for k, v in os.environ.items() if not k.startswith("OCH_")},
            "HOME": str(self.home),
            "PATH": f"{bin_}{os.pathsep}{os.environ['PATH']}",
            "OCH_TEST_CTL": str(self.ctl),
            "OCH_TEST_ORIGIN": str(self.origin),
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_SYSTEM": os.devnull,
            "GIT_AUTHOR_NAME": "Seed",
            "GIT_AUTHOR_EMAIL": "seed@example.test",
            "GIT_COMMITTER_NAME": "Seed",
            "GIT_COMMITTER_EMAIL": "seed@example.test",
        }
        # stand-ins
        (self.ctl / "gh.py").write_text(GH)
        (self.ctl / "och.py").write_text(OCH)
        self._script(bin_ / "gh", f'exec "{sys.executable}" "{self.ctl / "gh.py"}" "$@"')
        self._script(
            self.state / "venv/bin/python",
            f'if [ "$1" = "-m" ] && [ "$2" = "och_pipeline" ]; then shift 2; '
            f'exec "{sys.executable}" "{self.ctl / "och.py"}" "$@"; fi\n'
            f'exec "{sys.executable}" "$@"',
        )
        self.gh_state = {
            "prs": [],
            "issues": [],
            "comments": [],
            "checks": {},
            "merged": [],
            "next": 0,
        }
        self._save_gh()
        (self.ctl / "counter").write_text("0")
        self.due(0)
        self.round(0, 0)
        self.progress(238, 238)
        self.data("old")
        # the origin: one commit on v3 (and on main once launched) with the script as it is
        seed = tmp / "seed"
        p = seed / "v3/pipeline"
        (p / "tools/trends").mkdir(parents=True)
        (p / "config/search").mkdir(parents=True)
        (p / "inputs/search/raw").mkdir(parents=True)
        (p / "staged/search").mkdir(parents=True)
        (seed / "v3/data").mkdir(parents=True)
        (p / "pyproject.toml").write_text("[project]\nname = 'och'\n")
        (p / "config/release.yml").write_text("contract_version: '1.7'\n")
        (p / "config/refresh.yml").write_text(f"auto_merge_main: {str(auto_merge_main).lower()}\n")
        (p / "config/search/pulls.yml").write_text(
            f'date_range: "2004-01-01 {window or self.month}-28"\n'
        )
        (p / "inputs/search/plan.json").write_text("{}")
        (p / "inputs/search/raw/manifest.csv").write_text("job_id,path,status\n")
        (p / "staged/search/a.json").write_text('{"v": "old"}\n')
        (seed / "v3/data/search.json").write_text('{"v": "old"}\n')
        script = (TOOLS / "monthly.sh").read_text()
        (p / "tools/trends/monthly.sh").write_text(script.replace("/bin/bash", BASH))
        (p / "tools/trends/due_jobs.py").write_text(DUE_JOBS)
        (p / "tools/trends/run_round.sh").write_text(RUN_ROUND)
        self.git("init", "-q", "--bare", "-b", "v3", str(self.origin), cwd=tmp)
        # the origin takes no push while the test says so (a sign-in that has expired)
        self._script(
            self.origin / "hooks/pre-receive",
            f'if [ -e "{self.ctl}/refuse_push" ]; then echo "push refused" >&2; exit 1; fi',
        )
        self.git("init", "-q", "-b", "v3", cwd=seed)
        self.git("add", "-A", cwd=seed)
        self.git("commit", "-q", "-m", "seed", cwd=seed)
        self.git("push", "-q", str(self.origin), "v3", cwd=seed)
        if launched:
            self.git("push", "-q", str(self.origin), "v3:main", cwd=seed)
        self.seed = seed
        self.repo.parent.mkdir(parents=True, exist_ok=True)
        self.git("clone", "-q", str(self.origin), str(self.repo), cwd=tmp)
        # as install_monthly.sh makes it
        self.git("worktree", "add", "-q", "--detach", str(self.wt), "origin/v3", cwd=self.repo)
        req = hashlib.sha1((p / "pyproject.toml").read_bytes()).hexdigest()[:16]  # noqa: S324
        (self.state / "venv.req").write_text(req + "\n")

    # -- helpers
    @staticmethod
    def _script(path: Path, body: str) -> None:
        path.write_text("#!/bin/bash\n" + body + "\n")
        path.chmod(0o755)

    def git(self, *args: str, cwd: Path | None = None, check: bool = True) -> str:
        done = subprocess.run(
            ["git", *args], cwd=cwd or self.wt, env=self.env, capture_output=True, text=True
        )
        if check and done.returncode:
            raise AssertionError(f"git {' '.join(args)}: {done.stderr}")
        return done.stdout.strip()

    def at_origin(self, ref: str) -> str:
        """The commit a branch of the origin is at; '' when it has no such branch."""
        return self.git(
            "--git-dir", str(self.origin), "rev-parse", "-q", "--verify", ref, check=False
        )

    def files_at_origin(self, ref: str) -> list[str]:
        return self.git(
            "--git-dir", str(self.origin), "ls-tree", "-r", "--name-only", ref
        ).splitlines()

    def _save_gh(self) -> None:
        (self.ctl / "gh.json").write_text(json.dumps(self.gh_state))

    def gh(self) -> dict:
        self.gh_state = json.loads((self.ctl / "gh.json").read_text())
        return self.gh_state

    def set_gh(self, **changes) -> None:
        self.gh()
        self.gh_state.update(changes)
        self._save_gh()

    def checks(self, sha: str, result: str) -> None:
        self.gh()
        self.gh_state["checks"][sha] = result
        self._save_gh()

    def gh_calls(self, *start: str) -> list[list[str]]:
        log = self.ctl / "gh.log"
        calls = [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
        return [c for c in calls if c[: len(start)] == list(start)]

    def due(self, n: int) -> None:
        (self.ctl / "due").write_text(str(n))

    def round(self, pulls: int, rc: int, seconds: float = 0) -> None:
        """What the next rounds do: how many pulls, the exit code, how long they take."""
        (self.ctl / "round").write_text(f"{pulls} {rc} {seconds}\n")

    def progress(self, enough: int, jobs: int) -> None:
        (self.ctl / "progress.json").write_text(
            json.dumps(
                {"share": {"jobs": jobs, "enough": enough}, "index": {"jobs": 0, "enough": 0}}
            )
        )

    def data(self, version: str) -> None:
        (self.ctl / "data").write_text(version)

    def log(self) -> str:
        f = self.state / "monthly.log"
        return f.read_text() if f.exists() else ""

    def run(self, *, wait_out_backoff: bool = True, today: str | None = None) -> int:
        """One hourly run, as launchd starts it. A back-off the last run left is over by then,
        unless the test says the hour comes sooner."""
        if wait_out_backoff:
            (self.state / "backoff_until").unlink(missing_ok=True)
        if today:
            self.today, self.month = today, _month(today)
            self.branch = f"search/pulls-{self.month}"
        done = subprocess.run(
            [BASH, str(self.wt / "v3/pipeline/tools/trends/monthly.sh")],
            env={**self.env, "OCH_SEARCH_TODAY": self.today},
            capture_output=True,
            text=True,
            timeout=120,
        )
        return done.returncode

    def unmerged(self, branch: str | None = None) -> list[str]:
        """Commits on the origin's search branch that its data branch does not have."""
        branch = branch or self.branch
        if not self.at_origin(branch):
            return []
        return self.git(
            "--git-dir", str(self.origin), "rev-list", f"{self.base}..{branch}"
        ).splitlines()

    def pulls(self, ref: str | None = None, *, at: Path | None = None) -> list[str]:
        """The pulls a branch holds, at the origin or (``at``) in a checkout."""
        if at is not None:
            files = self.git("ls-tree", "-r", "--name-only", ref or "HEAD", cwd=at).splitlines()
        else:
            files = self.files_at_origin(ref or self.branch)
        return sorted(f.rsplit("/", 1)[1] for f in files if "/raw/job/" in f)

    def issue_titles(self) -> list[str]:
        return [i["title"] for i in self.gh()["issues"]]

    def push_code_to_branch(self) -> str:
        """A shell script that adds a file of code to the origin's search branch."""
        other = self.tmp / "other"
        return textwrap.dedent(f"""\
            set -e
            rm -rf "{other}"
            git clone -q -b "{self.branch}" "{self.origin}" "{other}"
            mkdir -p "{other}/v3/pipeline/src"
            echo "print('hello')" >"{other}/v3/pipeline/src/extra.py"
            git -C "{other}" add -A
            git -C "{other}" commit -q -m code
            git -C "{other}" push -q origin "{self.branch}"
        """)

    def open_pr(self) -> dict:
        """Run until the job has opened its pull request; returns it."""
        self.data("new")
        self.run()
        mine = [p for p in self.gh()["prs"] if not p["cross"] and p["state"] == "open"]
        assert len(mine) == 1, self.log()
        return mine[0]


@pytest.fixture
def job(tmp_path):
    return Job(tmp_path)


# -- the harness itself: the plain month, start to finish ---------------------------------------
def test_a_month_runs_from_pulls_to_a_merged_pull_request(job):
    # shared requests not done: pulls are pushed, nothing is built
    job.due(3)
    job.round(2, 0)
    job.progress(100, 238)
    job.data("new")
    assert job.run() == 0
    assert job.at_origin(job.branch) and not job.gh()["prs"]
    assert "v3/pipeline/inputs/search/raw/job/pull_2.csv" in job.files_at_origin(job.branch)
    assert "v3/data/search.json" not in job.git(
        "--git-dir", str(job.origin), "diff", "--name-only", "v3", job.branch
    )
    # shared requests done: data is built and a pull request opened
    job.due(0)
    job.progress(238, 238)
    assert job.run() == 0
    (pr,) = job.gh()["prs"]
    assert (pr["head"], pr["base"], pr["state"]) == (job.branch, "v3", "open")
    head = job.at_origin(job.branch)
    # checks running: nothing merges
    job.checks(head, "pending")
    job.run()
    assert not job.gh()["merged"]
    # checks passed: merged, and the data is on v3
    job.checks(head, "pass")
    job.run()
    (merged,) = job.gh()["merged"]
    assert merged["sha"] == head
    assert json.loads(job.git("--git-dir", str(job.origin), "show", "v3:v3/data/search.json")) == {
        "v": "new"
    }
    subject = merged["args"][merged["args"].index("--subject") + 1]
    assert "[refresh]" not in subject and "[official" not in subject


def test_a_pull_request_that_fails_its_checks_is_not_merged_and_opens_one_issue(job):
    job.open_pr()
    job.checks(job.at_origin(job.branch), "fail")
    job.run()
    job.run()
    assert not job.gh()["merged"]
    assert job.issue_titles() == ["Monthly refresh: search data pull request failed its checks"]
    assert not job.gh()["comments"]
    # a day later it is still failing: one comment on the same issue
    for mark in job.state.glob("issued-*"):
        os.utime(mark, (time.time() - 25 * 3600,) * 2)
    job.run()
    job.run()
    assert len(job.gh()["issues"]) == 1 and len(job.gh()["comments"]) == 1


def test_a_pull_request_that_changes_more_than_data_is_left_open(job):
    pr = job.open_pr()
    # somebody adds code to the branch
    subprocess.run(["bash", "-c", job.push_code_to_branch()], env=job.env, check=True)
    job.checks(job.at_origin(job.branch), "pass")
    job.run()
    job.checks(job.at_origin(job.branch), "pass")
    job.run()
    assert not job.gh()["merged"] and pr["state"] == "open"
    assert "v3/pipeline/src/extra.py" not in job.files_at_origin("v3")


def test_after_launch_a_merge_into_main_needs_auto_merge_main(tmp_path):
    job = Job(tmp_path, launched=True, auto_merge_main=False)
    pr = job.open_pr()
    assert pr["base"] == "main"
    job.checks(job.at_origin(job.branch), "pass")
    job.run()
    assert not job.gh()["merged"]


def test_a_second_run_while_one_is_running_does_nothing(job):
    (job.state / "lock").mkdir()
    job.due(3)
    job.round(2, 0)
    assert job.run() == 0
    assert not job.at_origin(job.branch) and job.log() == ""


# -- break pass (2026-12-13) --------------------------------------------------------------------
def test_a_strangers_pull_request_from_a_branch_of_the_same_name_is_never_merged(job):
    """`gh pr list --head` goes by the branch's name alone, so a pull request anyone opens from
    a fork whose branch is called `search/pulls-<month>` is listed too. The job must neither
    merge it nor take it for its own and stop opening one."""
    theirs = "f" * 40
    job.set_gh(
        prs=[
            {
                "number": 1,
                "head": job.branch,
                "base": "v3",
                "state": "open",
                "cross": True,
                "owner": "stranger",
                "sha": theirs,
            }
        ],
        next=1,
        checks={theirs: "pass"},
    )
    job.data("new")
    job.run()
    job.run()
    assert [m["number"] for m in job.gh()["merged"]] == [], "the stranger's was merged"
    own = [p for p in job.gh()["prs"] if not p["cross"]]
    assert len(own) == 1, "the job did not open its own pull request"
    job.checks(job.at_origin(job.branch), "pass")
    job.run()
    assert [m["number"] for m in job.gh()["merged"]] == [own[0]["number"]]


def test_a_commit_pushed_after_the_checks_were_read_is_not_merged(job):
    """The merge is tied to the commit whose checks and files the job looked at. A commit that
    reaches the branch a moment later (here with code in it) does not ride along."""
    job.open_pr()
    job.checks(job.at_origin(job.branch), "pass")
    (job.ctl / "push_after_checks").write_text(job.push_code_to_branch())
    job.run()
    assert "v3/pipeline/src/extra.py" not in job.files_at_origin("v3")
    assert not job.gh()["merged"]
    # nothing was lost or left stuck: the pull request is still open for a person to look at
    assert [p["state"] for p in job.gh()["prs"]] == ["open"]


def test_a_merged_branch_is_not_pushed_back_by_the_next_run(job):
    job.open_pr()
    job.checks(job.at_origin(job.branch), "pass")
    job.run()
    assert len(job.gh()["merged"]) == 1 and job.unmerged() == []
    job.run()
    assert job.unmerged() == [], "the merged commits are back on the origin"
    assert len(job.gh_calls("pr", "create")) == 1


def test_a_pull_request_whose_checks_passed_merges_though_pulls_are_due_this_hour(job):
    """While requests are due, every run pushes new pulls, and that starts the checks again.
    Passed checks are therefore acted on before the round, or nothing merges until the last
    pull of the month is in."""
    job.open_pr()
    head = job.at_origin(job.branch)
    job.checks(head, "pass")
    job.due(5)
    job.round(2, 0)
    job.run()
    assert [m["sha"] for m in job.gh()["merged"]] == [head]
    # this hour's pulls are kept, on a branch started again from the data branch
    assert len(job.unmerged()) == 1
    raw = [f for f in job.files_at_origin(job.branch) if "/raw/job/" in f]
    assert len(raw) == 2


def test_progress_that_cannot_be_read_builds_nothing_and_opens_an_issue(job):
    job.data("new")
    (job.ctl / "progress_fails").touch()
    job.run()
    assert not job.gh()["prs"], "a pull request was opened without knowing the pulls are in"
    assert job.unmerged() == [], "something was committed without knowing the plan's window"
    (issue,) = job.gh()["issues"]
    assert issue["title"] == "Monthly refresh: the search job cannot read its pull plan"
    assert "the plan could not be read" in issue["body"]  # what the command printed


def test_an_issue_quotes_what_the_failed_command_printed_and_not_the_jobs_whole_log(job):
    """Issues are public, and the job's log also holds what the browser round printed."""
    job.due(2)
    job.round(1, 0)
    job.progress(100, 238)
    job.run()
    assert "someone@example.test" in job.log()
    (job.ctl / "progress_fails").touch()
    job.run()
    (issue,) = job.gh()["issues"]
    assert "someone@example.test" not in issue["body"]
    assert "the plan could not be read" in issue["body"]


def test_an_issue_does_not_carry_the_macs_home_folder(job):
    """Issues are public. The build log names files under the home folder."""
    job.data("new")
    (job.ctl / "build_fails").touch()
    job.run()
    (issue,) = job.gh()["issues"]
    assert issue["title"] == "Monthly refresh: search build failed"
    assert "staged/search/a.json" in issue["body"]  # the log's last lines are there
    assert str(job.home) not in issue["body"]


def test_pulls_are_kept_on_the_mac_while_pushes_fail(job):
    """A round whose push fails is on the Mac alone. The next run builds on it. Starting the
    branch again from the origin would throw the pulls away and ask Google for them again,
    every hour, for as long as the pushes fail."""
    (job.ctl / "refuse_push").touch()
    job.due(3)
    job.round(2, 0)
    job.progress(100, 238)
    job.run()
    assert not job.at_origin(job.branch)
    job.round(1, 0)
    job.run()
    assert job.pulls(job.branch, at=job.wt) == ["pull_1.csv", "pull_2.csv", "pull_3.csv"]
    (job.ctl / "refuse_push").unlink()
    job.due(0)
    job.run()
    assert job.pulls() == ["pull_1.csv", "pull_2.csv", "pull_3.csv"]


def test_pushes_that_keep_failing_open_an_issue_after_six_hours(job):
    (job.ctl / "refuse_push").touch()
    job.due(3)
    job.round(1, 0)
    job.progress(100, 238)
    job.run()
    assert job.issue_titles() == []
    stamp = job.state / "push_failed"
    stamp.write_text(str(int(stamp.read_text()) - 6 * 3600 - 1))  # six hours on
    job.run()
    assert job.issue_titles() == ["Monthly refresh: the search job cannot push to GitHub"]
    (job.ctl / "refuse_push").unlink()
    job.run()
    assert not stamp.exists() and job.pulls() == ["pull_1.csv", "pull_2.csv", "pull_3.csv"]


def test_an_issue_github_did_not_take_is_tried_again_next_run(job):
    job.data("new")
    (job.ctl / "build_fails").touch()
    (job.ctl / "issues_fail").touch()
    job.run()
    assert job.issue_titles() == []
    (job.ctl / "issues_fail").unlink()
    job.run()
    assert job.issue_titles() == ["Monthly refresh: search build failed"]


def test_shared_pulls_not_done_by_the_12th_open_one_issue_even_if_github_was_away(tmp_path):
    job = Job(tmp_path, today="2027-01-11")
    job.due(3)
    job.round(1, 0)
    job.progress(100, 238)
    job.run()
    assert job.issue_titles() == []
    (job.ctl / "issues_fail").touch()
    job.run(today="2027-01-12")
    (job.ctl / "issues_fail").unlink()
    job.run(today="2027-01-13")
    job.run(today="2027-01-14")
    assert job.issue_titles() == ["Monthly refresh: search pulls for 2026-12 are behind"]
    assert not job.gh()["comments"]


def test_the_plan_rolls_once_to_the_new_month_and_the_roll_merges_as_data(tmp_path):
    job = Job(tmp_path, window="2026-11")  # the plan still ends in November; the job pulls December
    job.due(2)
    job.round(2, 0)
    job.data("new")
    job.run()
    plan = "v3/pipeline/config/search/pulls.yml"
    show = ("--git-dir", str(job.origin), "show")
    assert "2026-12" in job.git(*show, f"{job.branch}:{plan}")
    assert len(job.gh()["prs"]) == 1
    job.checks(job.at_origin(job.branch), "pass")
    job.run()
    assert len(job.gh()["merged"]) == 1 and "2026-12" in job.git(*show, f"v3:{plan}")
    job.run()
    assert job.log().count("rolled the plan") == 1


def test_a_plan_that_cannot_be_rolled_opens_an_issue_and_pulls_nothing(tmp_path):
    job = Job(tmp_path, window="2026-11")
    # the stand-in pipeline refuses the roll
    och = job.ctl / "och.py"
    roll = 'elif argv[:2] == ["search", "roll"]:'
    refuse = roll + '\n    sys.exit("ValueError: no date_range line to roll")'
    och.write_text(och.read_text().replace(roll, refuse))
    job.due(2)
    job.round(2, 0)
    job.run()
    assert job.issue_titles() == ["Monthly refresh: the search plan could not be moved to 2026-12"]
    assert not job.at_origin(job.branch) and not job.gh()["prs"]


def test_a_google_block_stops_the_job_for_three_hours_and_keeps_the_pulls_made(job):
    job.due(3)
    job.round(1, 2)
    job.progress(100, 238)
    job.run()
    until = int((job.state / "backoff_until").read_text())
    assert 10700 < until - time.time() < 10900
    assert job.pulls() == ["pull_1.csv"]
    calls = len(job.gh_calls())
    job.round(5, 0)
    job.run(wait_out_backoff=False)
    assert job.pulls() == ["pull_1.csv"] and len(job.gh_calls()) == calls


def test_a_data_branch_that_moved_under_built_data_opens_one_issue_and_merges_nothing(job):
    """The job and the data branch both rebuilt v3/data. The two do not merge by themselves:
    the job says so and waits for a person (open item in DECISIONS.md)."""
    job.open_pr()
    (job.seed / "v3/data/search.json").write_text('{"v": "other"}\n')
    job.git("commit", "-qam", "other data", cwd=job.seed)
    job.git("push", "-q", str(job.origin), "v3", cwd=job.seed)
    job.checks(job.at_origin(job.branch), "pass")
    job.run()
    job.run()
    assert not job.gh()["merged"]
    assert job.issue_titles() == ["Monthly refresh: search branch conflicts with v3"]


def test_a_data_branch_that_moved_elsewhere_is_merged_in_and_the_checks_are_read_again(job):
    job.open_pr()
    first = job.at_origin(job.branch)
    (job.seed / "v3/data/official.json").write_text('{"v": "other"}\n')
    job.git("add", "-A", cwd=job.seed)
    job.git("commit", "-qm", "other data", cwd=job.seed)
    job.git("push", "-q", str(job.origin), "v3", cwd=job.seed)
    job.checks(first, "pass")  # passed, but on a branch that lacks what v3 has now
    job.run()
    assert not job.gh()["merged"] and job.at_origin(job.branch) != first
    job.checks(job.at_origin(job.branch), "pass")
    job.run()
    (merged,) = job.gh()["merged"]
    assert merged["sha"] != first
    assert "v3/data/official.json" in job.files_at_origin("v3")


def test_pulls_left_uncommitted_by_a_run_that_was_stopped_are_committed_by_the_next(job):
    job.due(3)
    job.round(1, 0)
    job.progress(100, 238)
    job.run()
    raw = job.wt / "v3/pipeline/inputs/search/raw/job"
    (raw / "pull_8.csv").write_text("pull 8\n")  # the Mac slept mid-round
    (raw / "pull_9.csv").write_text("pull 9\n")
    job.due(0)
    job.run()
    assert job.pulls() == ["pull_1.csv", "pull_8.csv", "pull_9.csv"]


def test_a_lock_left_by_a_run_that_died_is_taken_over_after_six_hours(job):
    lock = job.state / "lock"
    lock.mkdir()
    os.utime(lock, (time.time() - 7 * 3600,) * 2)
    job.due(1)
    job.round(1, 0)
    job.progress(100, 238)
    job.run()
    assert job.pulls() == ["pull_1.csv"] and not lock.exists()


def test_two_runs_started_together_make_one_round(job):
    job.due(3)
    job.round(2, 0, seconds=2)
    job.progress(100, 238)
    script = str(job.wt / "v3/pipeline/tools/trends/monthly.sh")
    env = {**job.env, "OCH_SEARCH_TODAY": job.today}
    both = [subprocess.Popen([BASH, script], env=env) for _ in range(2)]
    assert [p.wait(timeout=120) for p in both] == [0, 0]
    assert job.pulls() == ["pull_1.csv", "pull_2.csv"]
    assert not (job.state / "lock").exists()


def test_a_merge_github_refuses_opens_an_issue_and_keeps_the_pull_request(job):
    job.open_pr()
    job.checks(job.at_origin(job.branch), "pass")
    (job.ctl / "refuse_merge").touch()
    job.run()
    assert not job.gh()["merged"] and job.at_origin(job.branch)
    assert job.issue_titles() == ["Monthly refresh: search data pull request did not merge"]
    assert [p["state"] for p in job.gh()["prs"]] == ["open"]


def test_a_pull_request_merged_by_a_person_starts_the_branch_again(job):
    pr = job.open_pr()
    gh = [str(job.tmp / "bin/gh"), "pr", "merge", str(pr["number"]), "--squash", "--subject", "x"]
    subprocess.run(gh, env=job.env, check=True)  # a person merges it; the branch stays
    job.run()
    assert not job.at_origin(job.branch), "the merged branch is still at the origin"
    job.due(2)
    job.round(1, 0)
    job.run()
    assert len(job.unmerged()) == 1 and job.pulls() == ["pull_1.csv"]
    assert len(job.gh_calls("pr", "create")) == 1


def test_at_the_turn_of_the_month_unpushed_pulls_go_up_and_a_new_branch_starts(tmp_path):
    job = Job(tmp_path, today="2027-01-20")
    last = job.branch
    (job.ctl / "refuse_push").touch()
    job.due(3)
    job.round(2, 0)
    job.progress(100, 238)
    job.run()
    (job.ctl / "refuse_push").unlink()
    job.round(1, 0)
    job.run(today="2027-02-02")  # the 2nd: still last month's branch
    assert job.branch == last and job.pulls() == ["pull_1.csv", "pull_2.csv", "pull_3.csv"]
    (job.ctl / "refuse_push").touch()
    job.run(today="2027-02-02")
    (job.ctl / "refuse_push").unlink()
    job.run(today="2027-02-03")  # the 3rd: January's branch, from v3, with the plan rolled
    assert job.branch == "search/pulls-2027-01" != last
    assert job.pulls(last) == ["pull_1.csv", "pull_2.csv", "pull_3.csv", "pull_4.csv"]
    assert job.pulls() == ["pull_5.csv"]
    plan = job.git(
        "--git-dir", str(job.origin), "show", f"{job.branch}:v3/pipeline/config/search/pulls.yml"
    )
    assert "2027-01" in plan
