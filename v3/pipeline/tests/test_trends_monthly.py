"""The monthly search job on the Mac (tools/trends/monthly.sh), run for real.

The script is run as launchd runs it, against a throwaway origin on this machine. Three things
are stand-ins, because the real ones need the Mac: ``gh`` (it answers from a small state file
and squash-merges in the throwaway origin), Ego Lite (``ego-browser``: it writes the downloads
the test asks for, or answers as a blocked page does) and the pipeline's Python (``search
progress``, ``roll``, ``stage`` and the builds write what the test tells them to; the real
pipeline is run against the job in test_trends_rehearsal.py). Git, bash, ``run_round.sh`` and
the script itself are the real ones.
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
LABEL = "com.ourcityhealth.search-monthly"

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
if kind == "auth":
    sys.exit(1 if (ctl / "gh_signed_out").exists() else 0)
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
elif kind == "pr" and verb == "edit":
    find(argv[2])["body"] = opt("--body")
    save()
elif kind == "run" and verb == "list":
    sha = opt("--commit")
    failed = state["checks"].get(sha) == "fail" and not (ctl / "no_runs").exists()
    out([{"databaseId": 7001}] if failed else [])
elif kind == "run" and verb == "rerun":
    state.setdefault("reruns", []).append(int(argv[2]))
    save()
    after = ctl / "after_rerun"  # what the checks say once the failed jobs have run again
    if after.exists():
        for sha, result in list(state["checks"].items()):
            if result == "fail":
                state["checks"][sha] = after.read_text().strip()
        save()
elif kind == "pr" and verb == "checks":
    pr = find(argv[2])
    result = state["checks"].get(head_of(pr), "none")
    extra = ctl / "push_after_checks"
    if extra.exists():  # somebody pushes to the branch just after the checks were read
        subprocess.run(["bash", str(extra)], check=True)
        extra.unlink()
    # As the real one answers when its output is not a terminal: a row per check (name,
    # state, time, link, with tabs between) and no summary line; 8 while a check is
    # pending, 1 when one failed, and 1 too when there is none yet.
    link = "https://github.com/CaydenAuyang/OurCityHealth/actions/runs/7001/job/1"
    if result == "pass":
        print(f"pipeline\tpass\t9m2s\t{link}\t\nsite\tpass\t11m40s\t{link}\t")
    elif result == "pending":
        print(f"pipeline\tpass\t9m2s\t{link}\t\nsite\tpending\t0\t{link}\t")
        sys.exit(8)
    elif result == "fail":
        print(f"pipeline\tpass\t9m2s\t{link}\t\nsite\tfail\t3m1s\t{link}\t")
        sys.exit(1)
    else:
        print(f"no checks reported on the '{pr['head']}' branch", file=sys.stderr)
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
with (ctl / "och.log").open("a") as fh:
    fh.write(json.dumps(argv) + "\n")


def window():
    return re.search(r'date_range: "\S+ (\d{4}-\d{2})', pulls.read_text()).group(1)


def set_line(key, value):
    text = pulls.read_text()
    pulls.write_text(re.sub(rf'^{key}: "[^"]*"$', f'{key}: "{value}"', text, flags=re.M))


if argv[:2] == ["search", "progress"]:
    if (ctl / "progress_fails").exists():
        sys.exit("Traceback: the plan could not be read")
    print(json.dumps({"window": window(), **json.loads((ctl / "progress.json").read_text())}))
elif argv[:2] == ["search", "roll"]:
    month = argv[argv.index("--through") + 1]
    set_line("date_range", f"2004-01-01 {month}-28")
    Path("inputs/search/plan.json").write_text(
        json.dumps({"date_range": f"2004-01-01 {month}-28", "wait_seconds": [0, 0]})
    )
elif argv == ["search", "plan"]:
    Path("inputs/search/plan.json").write_text(
        json.dumps({"date_range": f"2004-01-01 {window()}-28", "wait_seconds": [0, 0]})
    )
elif argv in (["search", "stage"], ["build"]):
    if (ctl / "build_fails").exists():
        print(f"wrote {Path.cwd() / 'staged/search/a.json'}")
        sys.exit("ValueError: a pull could not be read")
    version = (ctl / "data").read_text().strip()
    if argv[0] == "search":
        # the staging point moves to the newest download: here, the count of downloads
        n = len(Path("inputs/search/raw/manifest.csv").read_text().splitlines()) - 1
        set_line("staged_through", f"2027-01-01T00:00:{n % 60:02d}Z")
        Path("staged/search/a.json").write_text(json.dumps({"v": version}) + "\n")
    else:
        Path("../data/search.json").write_text(json.dumps({"v": version}) + "\n")
elif argv[:2] == ["search", "compare"]:
    against = Path(argv[argv.index("--against") + 1])
    assert (against / "a.json").exists(), "the data branch's staged files were not handed over"
    if (ctl / "compare_fails").exists():
        sys.exit("ValueError: a staged search file could not be read")
    if "--lost" in argv:  # only the cities whose search is no longer shown; nothing when none
        words = ctl / "lost"
        if words.exists():
            print(words.read_text().strip())
    else:
        words = ctl / "compare"
        print(words.read_text().strip() if words.exists() else "no start month moved")
elif argv[:2] == ["search", "study"]:
    # a line for each study city pulled monthly; with --kept only those left on the study's
    # table, and nothing when there is none
    if (ctl / "study_fails").exists():
        sys.exit("ValueError: a download of the study's requests names another area")
    words = ctl / ("kept" if "--kept" in argv else "study")
    if words.exists():
        print(words.read_text().strip())
    elif "--kept" not in argv:
        print("hong-kong: built from the downloads of 2027-01-03 to 2027-01-04")
        print("new-york: built from the downloads of 2027-01-03 to 2027-01-04")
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

EGO = r"""
# Stand-in for Ego Lite. run_round.sh pipes one job's script to `ego-browser nodejs`; the
# first line names the pipeline folder and the job. This writes the download the test asks
# for, with its manifest row, or answers as a blocked page does.
import os, re, sys, time
from pathlib import Path

ctl = Path(os.environ["OCH_TEST_CTL"])
first = sys.stdin.readline()
root = Path(re.search(r'root: "([^"]+)"', first).group(1))
pulls, rc, wait = (ctl / "round").read_text().split()
calls = ctl / "round_calls"
done = int(calls.read_text()) if calls.exists() else 0
calls.write_text(str(done + 1))
print("browser profile someone@example.test")  # what a round prints lands in the job's log
time.sleep(float(wait))
if done < int(pulls):
    n = int((ctl / "counter").read_text()) + 1
    (ctl / "counter").write_text(str(n))
    raw = root / "inputs/search/raw"
    (raw / "job").mkdir(parents=True, exist_ok=True)
    (raw / "job" / f"pull_{n}.csv").write_text(f"pull {n}\n")
    with (raw / "manifest.csv").open("a") as fh:
        fh.write(f"job,job/pull_{n}.csv,ok\n")
    print("OCH_STATUS=ok")
elif int(rc) == 2:
    print("OCH_STATUS=blocked")  # a captcha or a 429 page: the round stops here
else:
    print("OCH_STATUS=check_failed")
"""

SPACE = """\
#!/bin/bash
# stand-in for the Ego Lite Space step (tools/trends/local/space.sh on the Mac)
echo "space step: profile someone@example.test"
date -u +%s >>"$OCH_TEST_CTL/space_calls"
if [ -e "$OCH_TEST_CTL/space_fails" ]; then echo "ego-browser: not running" >&2; exit 1; fi
"""


# What the Mac has and this machine does not: launchd's launchctl and plutil. And pgrep, so a
# test can say the old loop is running.
LAUNCHCTL = """\
echo "$*" >>"$OCH_TEST_CTL/launchctl.log"
case "$1" in
  bootstrap) plutil -lint "$3" >/dev/null || exit 5; touch "$OCH_TEST_CTL/loaded" ;;
  bootout)
    [ -e "$OCH_TEST_CTL/loaded" ] || { echo "Boot-out failed: 3: No such process" >&2; exit 3; }
    rm "$OCH_TEST_CTL/loaded" ;;
  print) [ -e "$OCH_TEST_CTL/loaded" ] || exit 113 ;;
esac
"""

# The old loop as the install finds it: git-ignored, on the Mac only. Its Space step is a
# function; below it the loop itself, which must never run again.
OLD_LOOP = """\
#!/bin/bash
# the first month's loop: a round an hour, until every request had two pulls
HERE="$(cd "$(dirname "$0")" && pwd)"
EGO="$HOME/.local/bin/ego-browser"
PROFILE="Main"
ROUND=40
exec >>"$HERE/loop.log" 2>&1

ensure_space() {
  # recreate the och-trends Space on the main profile, never another one
  echo "och-trends on $PROFILE through $EGO from $HERE"
  if [ -e "$OCH_TEST_CTL/space_fails" ]; then return 1; fi
  echo "$PROFILE" >>"$OCH_TEST_CTL/space_calls"
}

while true; do
  touch "$OCH_TEST_CTL/the_old_loop_ran"
  ensure_space
  bash "$HERE/../run_round.sh" "$ROUND"
  sleep 3900
done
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
        installed: bool = True,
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
        for d in (self.ctl, self.home, bin_, self.state / "venv/bin", self.home / ".local/bin"):
            d.mkdir(parents=True)
        self.env = {
            **{k: v for k, v in os.environ.items() if not k.startswith("OCH_")},
            "HOME": str(self.home),
            "PATH": f"{bin_}{os.pathsep}{os.environ['PATH']}",
            "OCH_TEST_CTL": str(self.ctl),
            "OCH_TEST_ORIGIN": str(self.origin),
            # the PATH launchd gives the job: here, the stand-ins first
            "OCH_SEARCH_PATH": f"{bin_}{os.pathsep}{os.environ['PATH']}",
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
        (self.ctl / "ego.py").write_text(EGO)
        self._script(
            self.home / ".local/bin/ego-browser",
            f'exec "{sys.executable}" "{self.ctl / "ego.py"}" "$@"',
        )
        self._script(bin_ / "gh", f'exec "{sys.executable}" "{self.ctl / "gh.py"}" "$@"')
        self._script(bin_ / "launchctl", LAUNCHCTL)
        self._script(
            bin_ / "plutil",
            f'exec "{sys.executable}" -c '
            '"import plistlib,sys; plistlib.load(open(sys.argv[1],\'rb\'))" "$2"',
        )
        self._script(bin_ / "pgrep", '[ -e "$OCH_TEST_CTL/old_loop_running" ]')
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
        (p / "config/release.yml").write_text("contract_version: '1.8'\n")
        (p / "config/refresh.yml").write_text(f"auto_merge_main: {str(auto_merge_main).lower()}\n")
        (p / "config/search/pulls.yml").write_text(
            f'date_range: "2004-01-01 {window or self.month}-28"\n'
            'staged_through: "2026-12-15T04:31:49Z"\npulls_min: 2\n'
        )
        (p / "inputs/search/plan.json").write_text(
            json.dumps(
                {"date_range": f"2004-01-01 {window or self.month}-28", "wait_seconds": [0, 0]}
            )
        )
        (p / "tools/trends/.gitignore").write_text("local/\n")
        (p / "inputs/search/raw/manifest.csv").write_text("job_id,path,status\n")
        (p / "staged/search/a.json").write_text('{"v": "old"}\n')
        (seed / "v3/data/search.json").write_text('{"v": "old"}\n')
        script = (TOOLS / "monthly.sh").read_text()
        (p / "tools/trends/monthly.sh").write_text(script.replace("/bin/bash", BASH))
        (p / "tools/trends/due_jobs.py").write_text(DUE_JOBS)
        shutil.copy(TOOLS / "run_round.sh", p / "tools/trends/run_round.sh")
        shutil.copy(TOOLS / "download_job.mjs", p / "tools/trends/download_job.mjs")
        (p / "tools/trends/launchd").mkdir()
        for name in ("install_monthly.sh", "uninstall_monthly.sh", f"launchd/{LABEL}.plist"):
            shutil.copy(TOOLS / name, p / "tools/trends" / name)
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
        self._stand_in_python()
        self.repo.parent.mkdir(parents=True, exist_ok=True)
        self.git("clone", "-q", str(self.origin), str(self.repo), cwd=tmp)
        self.local = self.wt / "v3/pipeline/tools/trends/local"
        self.old_local = self.repo / "v3/pipeline/tools/trends/local"
        self.plist = self.home / "Library/LaunchAgents" / f"{LABEL}.plist"
        if not installed:
            return
        # as install_monthly.sh makes it
        self.git("worktree", "add", "-q", "--detach", str(self.wt), "origin/v3", cwd=self.repo)
        # and as it leaves it: the Space step in the worktree's git-ignored folder
        self.local.mkdir(parents=True)
        (self.local / "space.sh").write_text(SPACE)
        (self.local / "space.sh").chmod(0o755)

    # -- helpers
    def _stand_in_python(self) -> None:
        """The job's Python environment, with the stand-in pipeline in it. The job would make
        the real one with pip, which needs the network."""
        (self.state / "venv/bin").mkdir(parents=True, exist_ok=True)
        self._script(
            self.state / "venv/bin/python",
            f'if [ "$1" = "-m" ] && [ "$2" = "och_pipeline" ]; then shift 2; '
            f'exec "{sys.executable}" "{self.ctl / "och.py"}" "$@"; fi\n'
            f'exec "{sys.executable}" "$@"',
        )
        pyproject = self.seed / "v3/pipeline/pyproject.toml"
        req = hashlib.sha1(pyproject.read_bytes()).hexdigest()[:16]  # noqa: S324
        (self.state / "venv.req").write_text(req + "\n")

    @staticmethod
    def _script(path: Path, body: str) -> None:
        path.write_text("#!/bin/bash\n" + body + "\n")
        path.chmod(0o755)

    def git(self, *args: str, cwd: Path | None = None, check: bool = True) -> str:
        here = cwd or (self.wt if self.wt.exists() else self.repo)
        done = subprocess.run(
            ["git", *args], cwd=here, env=self.env, capture_output=True, text=True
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

    def progress(self, enough: int, jobs: int, settled: int | None = None) -> None:
        """What `search progress` says of the shared requests: how many have their two
        downloads of the month, and how many are settled (those, and the ones Trends twice
        refused for too little data)."""
        share = {"jobs": jobs, "enough": enough, "settled": enough if settled is None else settled}
        (self.ctl / "progress.json").write_text(
            json.dumps({"share": share, "index": {"jobs": 0, "enough": 0, "settled": 0}})
        )

    def och_calls(self, *start: str) -> list[list[str]]:
        log = self.ctl / "och.log"
        calls = [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
        return [c for c in calls if c[: len(start)] == list(start)]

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
        (self.ctl / "round_calls").unlink(missing_ok=True)
        done = subprocess.run(
            [BASH, str(self.wt / "v3/pipeline/tools/trends/monthly.sh")],
            env={**self.env, "OCH_SEARCH_TODAY": self.today},
            capture_output=True,
            text=True,
            timeout=120,
        )
        return done.returncode

    def old_loop(self) -> None:
        """The old loop's git-ignored folder, as the first month left it on the Mac."""
        self.old_local.mkdir(parents=True, exist_ok=True)
        (self.old_local / "loop.sh").write_text(OLD_LOOP)
        (self.old_local / "taskspace.txt").write_text("41\n")

    def kit(self, script: str, *args: str, today: str | None = None) -> subprocess.CompletedProcess:
        """Run install_monthly.sh or uninstall_monthly.sh from the checkout, as on the Mac."""
        return subprocess.run(
            [BASH, str(self.repo / "v3/pipeline/tools/trends" / script), *args],
            env={**self.env, "OCH_SEARCH_TODAY": today or self.today},
            capture_output=True,
            text=True,
            timeout=120,
        )

    def launchctl(self) -> list[str]:
        log = self.ctl / "launchctl.log"
        return log.read_text().splitlines() if log.exists() else []

    def run_as_launchd(self) -> int:
        """Start the job the way the installed launchd file says to: its program, its
        environment and nothing else of this test's."""
        import plistlib

        job = plistlib.loads(self.plist.read_bytes())
        keep = ("OCH_TEST_CTL", "OCH_TEST_ORIGIN", "GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM")
        env = {k: self.env[k] for k in keep}
        env.update(job["EnvironmentVariables"])
        env["PATH"] = f"{self.tmp / 'bin'}{os.pathsep}{os.environ['PATH']}"
        env["OCH_SEARCH_TODAY"] = self.today
        (self.ctl / "round_calls").unlink(missing_ok=True)
        (self.state / "backoff_until").unlink(missing_ok=True)
        self._stand_in_python()
        done = subprocess.run(job["ProgramArguments"], env=env, capture_output=True, timeout=120)
        return done.returncode

    def on_the_mac(self) -> dict:
        """Everything the job can leave on the Mac."""
        return {
            "plist": self.plist.exists(),
            "worktree": self.wt.exists(),
            "state": self.state.exists() and sorted(p.name for p in self.state.iterdir()),
            "launchd log": (self.home / "Library/Logs/och-search-monthly.out").exists(),
            "loaded": (self.ctl / "loaded").exists(),
            "branches": self.git(
                "for-each-ref", "--format=%(refname:short)", "refs/heads/search", cwd=self.repo
            ),
            "worktrees": len(self.git("worktree", "list", cwd=self.repo).splitlines()),
        }

    def dry_run(self, today: str | None = None) -> str:
        """What `monthly.sh --dry-run` prints now. It must change nothing: the origin's
        branches, this Mac's branches and worktree, GitHub and the browser are compared
        before and after."""
        before = self._everything()
        done = subprocess.run(
            [BASH, str(self.wt / "v3/pipeline/tools/trends/monthly.sh"), "--dry-run"],
            env={**self.env, "OCH_SEARCH_TODAY": today or self.today},
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert done.returncode == 0, done.stderr
        assert self._everything() == before, "the dry run changed something"
        return done.stdout

    def _everything(self) -> dict:
        refs = ("for-each-ref", "--format=%(refname) %(objectname)")
        counter = self.ctl / "counter"
        # (`gh auth token` only reads this machine's sign-in: it asks GitHub nothing.)
        reads = (["pr", "list"], ["pr", "checks"], ["auth", "token"])
        gh_writes = [c for c in self.gh_calls() if c[:2] not in reads]
        return {
            "origin": self.git("--git-dir", str(self.origin), *refs, "refs/heads"),
            "mac": self.git(*refs, "refs/heads", cwd=self.repo),
            "head": self.git("rev-parse", "HEAD"),
            "status": self.git("status", "--porcelain"),
            "gh": json.dumps({k: v for k, v in self.gh().items() if k != "checks"}, sort_keys=True),
            "gh_writes": gh_writes,
            "downloads": counter.read_text(),
            "pipeline": self.och_calls("search", "roll") + self.och_calls("search", "stage"),
            "log": self.log(),
            "state": sorted(p.name for p in self.state.iterdir()),
        }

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
    # the first failure: the failed jobs are started once more, and nothing is said yet
    assert job.gh().get("reruns") == [7001] and job.issue_titles() == []
    job.run()
    job.run()
    assert not job.gh()["merged"] and job.gh()["reruns"] == [7001]
    assert job.issue_titles() == ["Monthly refresh: search data pull request failed its checks"]
    assert not job.gh()["comments"]
    # a day later it is still failing: one comment on the same issue
    for mark in job.state.glob("issued-*"):
        os.utime(mark, (time.time() - 25 * 3600,) * 2)
    job.run()
    job.run()
    assert len(job.gh()["issues"]) == 1 and len(job.gh()["comments"]) == 1


def test_code_pushed_to_the_search_branch_is_neither_merged_nor_run(job):
    """The job runs the code of the branch it works on. Code that reaches the origin's search
    branch any other way than through the data branch is not taken into the Mac's branch, the
    pull request is not merged, and an issue says so."""
    pr = job.open_pr()
    # somebody adds code to the branch
    subprocess.run(["bash", "-c", job.push_code_to_branch()], env=job.env, check=True)
    job.checks(job.at_origin(job.branch), "pass")
    job.due(3)
    job.round(2, 0)
    job.run()
    job.checks(job.at_origin(job.branch), "pass")
    job.run()
    assert not job.gh()["merged"] and pr["state"] == "open"
    assert "v3/pipeline/src/extra.py" not in job.files_at_origin("v3")
    assert not (job.wt / "v3/pipeline/src/extra.py").exists(), "the code is in the worktree"
    assert (job.ctl / "counter").read_text() == "0", "a round ran on a branch with foreign code"
    assert job.issue_titles() == [
        "Monthly refresh: the search branch holds changes that are not data"
    ]
    assert "v3/pipeline/src/extra.py" in job.gh()["issues"][0]["body"]


def test_a_pull_request_that_changes_more_of_pulls_yml_than_its_two_lines_is_left_open(job):
    """pulls.yml is on the list of files the job may change, for the range and the staging
    point. Any other line of it (how many downloads are enough, say) changes what is
    published, and waits for a person. Since the security pass the Mac does not take such a
    line in from GitHub's branch either, and says so in an issue: the run ends before it
    looks at the pull request, so the merge's own test of pulls.yml is a second line."""
    job.open_pr()
    other = job.tmp / "other"
    job.git("clone", "-q", "-b", job.branch, str(job.origin), str(other), cwd=job.tmp)
    plan = other / "v3/pipeline/config/search/pulls.yml"
    plan.write_text(plan.read_text().replace("pulls_min: 2", "pulls_min: 1"))
    job.git("commit", "-qam", "one download is enough", cwd=other)
    job.git("push", "-q", "origin", job.branch, cwd=other)
    job.checks(job.at_origin(job.branch), "pass")
    job.run()
    job.checks(job.at_origin(job.branch), "pass")
    job.run()
    assert not job.gh()["merged"]
    assert job.issue_titles() == [
        "Monthly refresh: the search branch holds changes that are not data"
    ]
    assert "pulls.yml" in job.gh()["issues"][0]["body"]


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
    # this hour's pulls are kept, on a branch started again from the data branch: one commit
    # for the round and one for its staging
    assert len(job.unmerged()) == 2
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


def test_a_data_branch_that_moved_under_built_data_is_merged_in_and_built_again(job):
    """The job and the data branch both rebuilt v3/data, so the two no longer merge by
    themselves. The files are the pipeline's to write: the job takes the data branch's
    copies, builds again from the downloads and goes on. Nobody is asked."""
    job.open_pr()
    first = job.at_origin(job.branch)
    (job.seed / "v3/data/search.json").write_text('{"v": "other"}\n')
    job.git("commit", "-qam", "other data", cwd=job.seed)
    job.git("push", "-q", str(job.origin), "v3", cwd=job.seed)
    job.checks(first, "pass")  # passed, but on a branch that lacks what v3 has now
    job.run()
    assert not job.gh()["merged"] and job.issue_titles() == []
    head = job.at_origin(job.branch)
    assert head != first
    show = ("--git-dir", str(job.origin), "show")
    assert json.loads(job.git(*show, f"{head}:v3/data/search.json")) == {"v": "new"}
    job.checks(head, "pass")
    job.run()
    assert [m["sha"] for m in job.gh()["merged"]] == [head]
    assert json.loads(job.git(*show, "v3:v3/data/search.json")) == {"v": "new"}


def test_a_data_branch_that_conflicts_in_a_download_opens_one_issue_and_merges_nothing(job):
    """A conflict outside the files the pipeline writes is not the job's to settle. (Rows
    added to the manifest on both sides are: test_trends_monthly_break.py. Here the data
    branch changed a line of it that was already there.)"""
    job.due(2)
    job.round(1, 0)
    job.progress(100, 238)
    job.run()
    manifest = job.seed / "v3/pipeline/inputs/search/raw/manifest.csv"
    manifest.write_text("job_id,path,status,note\n")
    job.git("commit", "-qam", "another column", cwd=job.seed)
    job.git("push", "-q", str(job.origin), "v3", cwd=job.seed)
    job.run()
    job.run()
    assert not job.gh()["merged"] and not job.gh()["prs"]
    assert job.issue_titles() == ["Monthly refresh: search branch conflicts with v3"]
    assert job.pulls() == ["pull_1.csv"], "the downloads made before the conflict were lost"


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
    raw = job.wt / "v3/pipeline/inputs/search/raw"
    for n in (8, 9):  # the Mac slept mid-round: two downloads saved, with their rows
        (raw / "job" / f"pull_{n}.csv").write_text(f"pull {n}\n")
        with (raw / "manifest.csv").open("a") as fh:
            fh.write(f"job,job/pull_{n}.csv,ok\n")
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
    # the round and its staging
    assert len(job.unmerged()) == 2 and job.pulls() == ["pull_1.csv"]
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


# -- the rebuild on v3's rules (2026-12-20) -----------------------------------------------------
def test_the_job_stages_its_downloads_and_never_builds_around_the_staging_point(job):
    """v3 reads a download only once `search stage` has taken it in. The job calls that, then
    the main build, and commits the staging point with the data."""
    pr = job.open_pr()
    assert job.och_calls("search", "stage") and not job.och_calls("search", "build")
    order = [c for c in job.och_calls() if c in (["search", "stage"], ["build"], ["validate"])]
    assert order[:3] == [["search", "stage"], ["build"], ["validate"]]
    changed = job.git(
        "--git-dir", str(job.origin), "diff", "--name-only", "v3", job.branch
    ).splitlines()
    assert "v3/pipeline/config/search/pulls.yml" in changed
    assert pr["base"] == "v3"


def test_a_run_that_finds_nothing_new_does_not_build_again(job):
    """The build takes minutes on the Mac. Once the shared requests are settled every hourly
    run reaches the build step, so it builds only when the branch has changed since the last
    build: a new download, a new plan, or the data branch moving."""
    job.open_pr()
    assert len(job.och_calls("build")) == 1
    job.checks(job.at_origin(job.branch), "pending")
    job.run()
    job.run()
    assert len(job.och_calls("build")) == 1 and "nothing new since the last build" in job.log()
    assert "Nothing is new since the last build, so a run would not build again" in job.dry_run()
    # a round brings a download: built again
    job.due(1)
    job.round(1, 0)
    job.run()
    assert len(job.och_calls("search", "stage")) == 2 and len(job.och_calls("build")) == 2
    # a build that failed is tried again once the back-off is over
    job.round(1, 0)
    (job.ctl / "build_fails").touch()
    job.run()
    (job.ctl / "build_fails").unlink()
    job.due(0)
    job.run()
    assert len(job.och_calls("search", "stage")) == 4


def test_the_pull_request_says_what_the_downloads_change_for_search(job):
    """A new download can move a city's start month and hide the city. Whatever `search
    compare` reports against the data branch is in the pull request, and follows it as later
    rounds change what it holds."""
    (job.ctl / "compare").write_text(
        "mersin: start month moved from 2004-06 to 2004-03\n"
        "mersin: search is no longer shown (1 term set before)\n"
        "search shown for 86 cities, 87 before\n"
    )
    pr = job.open_pr()
    assert "mersin: search is no longer shown (1 term set before)" in pr["body"]
    assert "search shown for 86 cities, 87 before" in pr["body"]
    # a later round brings another download; the description follows
    (job.ctl / "compare").write_text("search shown for 85 cities, 87 before\n")
    job.due(1)
    job.round(1, 0)
    job.data("newer")
    job.run()
    (pr,) = job.gh()["prs"]
    assert "search shown for 85 cities, 87 before" in pr["body"]
    assert len(job.gh_calls("pr", "edit")) == 1
    job.due(0)
    job.run()
    assert len(job.gh_calls("pr", "edit")) == 1, "the description was written again unchanged"


HIDES = "Monthly refresh: the search downloads for {} hide a city"
MERSIN = "mersin: search is no longer shown (1 term set before)"
MACAU = "macau: search is no longer shown (1 term set before)"


def test_a_city_the_months_downloads_hide_is_said_in_an_issue_and_the_merge_goes_ahead(job):
    """Cayden, 2026-12-30: an issue when a month's downloads hide a city. The pull request
    names the city and merges by itself, so without the issue the first he would see of it is
    the site. The merge is not held: hiding is the rule working as written."""
    (job.ctl / "lost").write_text(MERSIN + "\n")
    pr = job.open_pr()
    (issue,) = job.gh()["issues"]
    assert issue["title"] == HIDES.format(job.month)
    assert MERSIN in issue["body"] and f"#{pr['number']}" in issue["body"]
    assert "merges itself" in issue["body"] and "Nothing needs doing" in issue["body"]
    # the words written for a failure are not in it: nothing failed
    assert "hides itself once it is past its expected update" not in issue["body"]
    issued = [c for c in job.gh_calls("issue", "create")]
    assert issued[0][issued[0].index("--label") + 1] == "refresh"
    # every hourly run finds the city again until the pull request merges: said once
    job.run()
    job.run()
    assert len(job.gh()["issues"]) == 1 and not job.gh()["comments"]
    # and the pull request merges as any other
    head = job.at_origin(job.branch)
    job.checks(head, "pass")
    job.run()
    assert [m["sha"] for m in job.gh()["merged"]] == [head]
    assert len(job.gh()["issues"]) == 1 and not job.gh()["comments"]


def test_no_city_hidden_no_issue(job):
    """A month that moves start months, or takes a term set from a city that keeps others, is
    in the pull request and opens no issue."""
    (job.ctl / "compare").write_text(
        "riga: start month moved from 2013-11 to 2012-02\nriga: 6 term sets shown, 8 before\n"
    )
    pr = job.open_pr()
    assert "riga: 6 term sets shown, 8 before" in pr["body"]
    job.run()
    assert job.issue_titles() == []


def test_a_second_city_hidden_later_in_the_month_is_added_to_the_issue_the_same_day(job):
    """Each set's own downloads arrive over days, and a later round can hide another city.
    It is said when it happens, on the month's one issue, and names only the new city. The
    limit of one comment a day on an issue is for a failure that repeats, not for news."""
    (job.ctl / "lost").write_text(MERSIN + "\n")
    job.open_pr()
    (job.ctl / "lost").write_text(MACAU + "\n" + MERSIN + "\n")
    job.due(1)
    job.round(1, 0)
    job.data("newer")
    job.run()
    assert job.issue_titles() == [HIDES.format(job.month)]
    (comment,) = job.gh()["comments"]
    assert MACAU in comment["body"] and MERSIN not in comment["body"]
    job.due(0)
    job.run()
    assert len(job.gh()["comments"]) == 1
    assert (job.state / f"hidden-{job.month}").read_text().split() == ["mersin", "macau"]


def test_a_hidden_city_github_did_not_take_is_said_by_the_next_run_that_can(job):
    """With GitHub out of reach the issue is not written, and the city is not marked as said."""
    (job.ctl / "lost").write_text(MERSIN + "\n")
    job.open_pr()
    (job.ctl / "lost").write_text(MACAU + "\n" + MERSIN + "\n")
    (job.ctl / "issues_fail").touch()
    job.run()
    assert not job.gh()["comments"]
    assert (job.state / f"hidden-{job.month}").read_text().split() == ["mersin"]
    (job.ctl / "issues_fail").unlink()
    job.run()
    (comment,) = job.gh()["comments"]
    assert MACAU in comment["body"]


def test_a_record_that_could_not_be_appended_to_does_not_say_the_city_every_hour(job):
    """The job keeps what it has said in a file of its own. As first built it added a line to
    that file after the issue went out, and where the line could not be added the next hourly
    run found the city new and said it again, every hour until the merge. The record is now
    written beside the old one before anything is said, and put in its place by a rename."""
    (job.ctl / "lost").write_text(MERSIN + "\n")
    job.state.mkdir(parents=True, exist_ok=True)
    said = job.state / f"hidden-{job.month}"
    said.symlink_to(job.state / "not-there" / "hidden")  # a line cannot be added to this
    job.open_pr()
    job.run()
    job.run()
    assert job.issue_titles() == [HIDES.format(job.month)] and not job.gh()["comments"]
    assert not said.is_symlink() and said.read_text().split() == ["mersin"]


def test_with_no_record_at_all_a_hidden_city_is_said_once_a_day(job):
    """Where even that cannot be written (a full disk), the job has no record of what it has
    said. It then falls back on the limit every issue has, once a day, and says so in its
    log. Once the record can be kept the city is written down and said no more."""
    (job.ctl / "lost").write_text(MERSIN + "\n")
    job.state.mkdir(parents=True, exist_ok=True)
    blocked = job.state / f"hidden-{job.month}.new"
    blocked.mkdir()  # nothing can be written where the new record goes
    (blocked / "x").touch()
    job.open_pr()
    assert job.issue_titles() == [HIDES.format(job.month)]
    assert not (job.state / f"hidden-{job.month}").exists()
    assert "the record of hidden cities cannot be written" in job.log()
    job.run()
    job.run()
    assert len(job.gh()["issues"]) == 1 and not job.gh()["comments"]
    # a day on it is said once more, and still not every hour
    (mark,) = [m for m in job.state.glob("issued-*") if m.stat().st_mtime > time.time() - 3600]
    old = time.time() - 90000
    os.utime(mark, (old, old))
    job.run()
    job.run()
    assert len(job.gh()["comments"]) == 1
    # the record can be kept again: the city is written down as said, and said no more
    (blocked / "x").unlink()
    blocked.rmdir()
    os.utime(mark, (old, old))
    job.run()
    assert len(job.gh()["comments"]) == 2
    assert (job.state / f"hidden-{job.month}").read_text().split() == ["mersin"]
    os.utime(mark, (old, old))
    job.run()
    assert len(job.gh()["comments"]) == 2


def test_a_city_hidden_last_month_is_said_again_only_if_this_month_hides_it_again(job):
    """The record of what was said is the month's. A city this month's downloads hide is said
    this month, whatever was said in an earlier one."""
    (job.ctl / "lost").write_text(MERSIN + "\n")
    job.open_pr()
    head = job.at_origin(job.branch)
    job.checks(head, "pass")
    job.run()
    assert job.gh()["merged"]
    first = job.month
    # next month: its downloads hide the same city (it had come back in between)
    job.data("february")
    job.run(today="2027-02-08")
    assert job.month != first
    assert job.issue_titles() == [HIDES.format(first), HIDES.format(job.month)]


def test_a_comparison_that_cannot_be_made_is_said_and_is_not_no_city(job):
    """`search compare` failing is no answer, not "no city lost its search". The pull request
    says the comparison could not be made, and an issue says the job cannot tell."""
    (job.ctl / "lost").write_text(MERSIN + "\n")
    (job.ctl / "compare_fails").touch()
    pr = job.open_pr()
    assert "the comparison with v3 could not be made" in pr["body"]
    title = (
        "Monthly refresh: the search job cannot tell whether the downloads for "
        f"{job.month} hide a city"
    )
    assert job.issue_titles() == [title]
    (issue,) = job.gh()["issues"]
    assert "a staged search file could not be read" in issue["body"]
    assert f"#{pr['number']}" in issue["body"]
    assert not (job.state / f"hidden-{job.month}").exists()
    # once it can be made, the city is said
    (job.ctl / "compare_fails").unlink()
    job.run()
    assert job.issue_titles() == [title, HIDES.format(job.month)]


def test_a_check_that_fails_once_is_run_again_and_the_pull_request_then_merges(job):
    job.open_pr()
    head = job.at_origin(job.branch)
    job.checks(head, "fail")
    (job.ctl / "after_rerun").write_text("pass")
    job.run()
    assert job.gh()["reruns"] == [7001] and not job.gh()["merged"]
    job.run()
    assert [m["sha"] for m in job.gh()["merged"]] == [head]
    assert job.issue_titles() == []


def test_a_request_trends_twice_refused_does_not_hold_the_month_back(job):
    """237 shared requests have their two downloads and one was twice answered "not enough
    data". It is settled: the build goes ahead and that one city keeps last month's figures."""
    job.progress(237, 238, settled=238)
    job.data("new")
    job.run()
    assert len(job.gh()["prs"]) == 1


def test_before_the_12th_the_build_waits_for_every_shared_request(job):
    job.progress(237, 238)
    job.data("new")
    job.run()  # the 8th
    assert not job.gh()["prs"] and not job.och_calls("search", "stage")


def test_from_the_12th_the_build_goes_ahead_with_what_is_complete(tmp_path):
    """One request that never settles (a page check that keeps failing) must not keep every
    city on last month's figures until search goes stale. From the 12th the job builds with
    the requests that are complete, and says once that the month is behind."""
    job = Job(tmp_path, today="2027-01-12")
    job.progress(237, 238)
    job.data("new")
    job.run()
    assert len(job.gh()["prs"]) == 1
    assert job.issue_titles() == ["Monthly refresh: search pulls for 2026-12 are behind"]
    # with nothing complete there is nothing to build
    other = Job(tmp_path / "second", today="2027-01-12")
    other.progress(0, 238)
    other.data("new")
    other.run()
    assert not other.gh()["prs"] and not other.och_calls("search", "stage")


def test_without_its_space_step_the_job_downloads_nothing_and_says_so(job):
    """The Space step puts the browser's task Space on the right profile. Without it a round
    could open Google Trends on another profile, so there is no round."""
    (job.local / "space.sh").unlink()
    job.due(3)
    job.round(2, 0)
    job.progress(100, 238)
    job.run()
    assert (job.ctl / "counter").read_text() == "0"
    assert job.issue_titles() == ["Monthly refresh: the search job has no Ego Lite Space step"]


def test_a_space_step_that_fails_stops_the_round_and_opens_an_issue_after_six_hours(job):
    (job.ctl / "space_fails").touch()
    job.due(3)
    job.round(2, 0)
    job.progress(100, 238)
    job.run()
    assert (job.ctl / "counter").read_text() == "0" and job.issue_titles() == []
    stamp = job.state / "space_failed"
    stamp.write_text(str(int(stamp.read_text()) - 6 * 3600 - 1))  # six hours on
    job.run()
    assert job.issue_titles() == ["Monthly refresh: the search job cannot open its Ego Lite Space"]
    assert "someone@example.test" not in job.gh()["issues"][0]["body"]
    # Ego Lite is back
    (job.ctl / "space_fails").unlink()
    job.run()
    assert job.pulls() == ["pull_1.csv", "pull_2.csv"] and not stamp.exists()


def test_a_download_that_did_not_finish_is_set_aside_and_not_committed(job):
    """download_job.mjs writes a download's manifest row after its file. A file with no row is
    a download that did not finish: it is not committed (the check of the raw folder would
    fail the pull request) and not deleted."""
    job.due(3)
    job.round(1, 0)
    job.progress(100, 238)
    job.run()
    raw = job.wt / "v3/pipeline/inputs/search/raw"
    (raw / "job" / "half.csv").write_text("Category: All ca")
    job.run()
    assert job.pulls() == ["pull_1.csv", "pull_2.csv"]
    assert not (raw / "job" / "half.csv").exists()
    (kept,) = (job.state / "strays").iterdir()
    assert kept.name.endswith("job_half.csv") and kept.read_text() == "Category: All ca"


def test_a_manifest_row_cut_off_in_the_middle_is_dropped_before_the_next_row_joins_it(job):
    job.due(3)
    job.round(1, 0)
    job.progress(100, 238)
    job.run()
    manifest = job.wt / "v3/pipeline/inputs/search/raw/manifest.csv"
    with manifest.open("a") as fh:
        fh.write("job,job/pull_7")  # the disk filled, or the Mac lost power, mid-row
    job.run()
    rows = job.git(
        "--git-dir",
        str(job.origin),
        "show",
        f"{job.branch}:v3/pipeline/inputs/search/raw/manifest.csv",
    ).splitlines()
    assert rows == ["job_id,path,status", "job,job/pull_1.csv,ok", "job,job/pull_2.csv,ok"]


def test_a_committed_download_that_changed_on_disk_is_put_back(job):
    job.due(3)
    job.round(1, 0)
    job.progress(100, 238)
    job.run()
    first = job.wt / "v3/pipeline/inputs/search/raw/job/pull_1.csv"
    first.write_text("")  # a full disk truncated it
    job.run()
    show = ("--git-dir", str(job.origin), "show")
    assert job.git(*show, f"{job.branch}:v3/pipeline/inputs/search/raw/job/pull_1.csv") == "pull 1"
    assert first.read_text() == "pull 1\n"


def test_an_argument_the_job_does_not_know_stops_it(job):
    done = subprocess.run(
        [BASH, str(job.wt / "v3/pipeline/tools/trends/monthly.sh"), "--dryrun"],
        env=job.env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert done.returncode == 64 and "--dry-run" in done.stderr
    assert not job.at_origin(job.branch) and job.log() == ""


# -- the month goes by UTC ----------------------------------------------------------------------
@pytest.mark.parametrize("zone", ["Pacific/Kiritimati", "Pacific/Pago_Pago", "Asia/Hong_Kong"])
def test_the_month_goes_by_utc_wherever_the_mac_is(job, zone):
    """The Mac moves between time zones. Kiritimati is 14 hours ahead of UTC and Pago Pago 11
    behind, so for most of every day one of them is on another date than UTC."""
    done = subprocess.run(
        [BASH, str(job.wt / "v3/pipeline/tools/trends/monthly.sh"), "--dry-run"],
        env={**job.env, "TZ": zone},
        capture_output=True,
        text=True,
        timeout=60,
    )
    today = dt.datetime.now(dt.UTC).date()
    assert f"Today (UTC): {today.isoformat()}." in done.stdout
    assert f"Month to pull: {_month(today.isoformat())} " in done.stdout


@pytest.mark.parametrize(
    ("today", "month"),
    [("2027-01-02", "2026-11"), ("2027-01-03", "2026-12"), ("2027-03-01", "2027-01")],
)
def test_last_month_is_pulled_from_the_3rd_on(tmp_path, today, month):
    job = Job(tmp_path, today=today)
    assert f"Month to pull: {month} " in job.dry_run()


# -- the dry run: what a run would do, and nothing done -----------------------------------------
def test_dry_run_of_a_first_run(tmp_path):
    """The plan still ends in November and it is 3 January: the first run of the first month.
    (`dry_run` itself checks that nothing changed anywhere.)"""
    job = Job(tmp_path, window="2026-11", today="2027-01-03")
    (job.seed / "v3/pipeline/inputs/search/plan.json").write_text(
        json.dumps(
            {"date_range": "2004-01-01 2026-11-28", "jobs": [{"id": f"j{i}"} for i in range(7)]}
        )
    )
    job.git("commit", "-qam", "a plan with seven requests", cwd=job.seed)
    job.git("push", "-q", str(job.origin), "v3", cwd=job.seed)
    out = job.dry_run()
    assert "Nothing is downloaded from Google, committed, pushed, opened or merged" in out
    assert "Today (UTC): 2027-01-03. Month to pull: 2026-12 " in out
    assert "Data branch: v3. Working branch: search/pulls-2026-12." in out
    assert "not started: a run would make it from origin/v3" in out
    assert "the range ends in 2026-11. A run would move it to 2026-12 (search roll)" in out
    assert "Round: 7 request(s) are due. A run would download up to 40 of them" in out
    assert "Build: not yet. No shared request has its downloads for 2026-12." in out
    assert "Pull request: none open from search/pulls-2026-12." in out
    assert "Space step (tools/trends/local/space.sh): present." in out


def test_dry_run_after_a_google_block(job):
    job.due(3)
    job.round(1, 2)
    job.progress(100, 238)
    job.run()
    out = job.dry_run()
    assert "Waiting: the last run backed off (a Google block or a failure) until 20" in out
    assert "A run before then does nothing." in out
    assert "Build: not yet. 100 of 238 shared requests are settled." in out


def test_dry_run_with_a_data_change_and_checks_that_pass_fail_or_run(job):
    job.due(0)
    job.data("new")
    out = job.dry_run()
    assert "Build: 238 of 238 shared requests are settled. A run would stage the downloads" in out
    assert "Pull request: none open" in out
    pr = job.open_pr()
    head = job.at_origin(job.branch)
    out = job.dry_run()
    assert f"Pull request: #{pr['number']} at {head[:8]}, checks: running." in out
    assert "A run would wait for the checks." in out
    job.checks(head, "pass")
    assert "A run would squash-merge it into v3." in job.dry_run()
    job.checks(head, "fail")
    out = job.dry_run()
    assert "checks: fail." in out
    assert (
        "A run would start the failed checks once more, and open an issue if they fail again" in out
    )
    assert not job.gh()["merged"] and not job.gh().get("reruns")


def test_dry_run_says_when_the_space_step_or_the_worktree_is_missing(job):
    (job.local / "space.sh").unlink()
    out = job.dry_run()
    assert "Space step (tools/trends/local/space.sh): MISSING" in out
    job.git("worktree", "remove", "--force", str(job.wt), cwd=job.repo)
    done = subprocess.run(
        [BASH, str(job.repo / "v3/pipeline/tools/trends/monthly.sh"), "--dry-run"],
        env={**job.env, "OCH_SEARCH_TODAY": job.today},
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert done.returncode == 0
    assert "is not there. A run would make it from" in done.stdout
    assert not job.wt.exists()
    heads = job.git("--git-dir", str(job.origin), "for-each-ref", "refs/heads", cwd=job.repo)
    assert job.branch not in heads


# -- the install kit ----------------------------------------------------------------------------
@pytest.fixture
def mac(tmp_path):
    """A Mac the job is not installed on yet, with the old loop's folder in the checkout."""
    job = Job(tmp_path, installed=False, window="2026-11", today="2027-01-03")
    shutil.rmtree(job.state)  # the job makes it; nothing is there before the install
    job.old_loop()
    return job


NOTHING = {
    "plist": False,
    "worktree": False,
    "state": False,
    "launchd log": False,
    "loaded": False,
    "branches": "",
    "worktrees": 1,
}


def test_install_dry_run_prints_every_step_and_changes_nothing(mac):
    done = mac.kit("install_monthly.sh", "--dry-run")
    assert done.returncode == 0, done.stderr
    out = done.stdout
    assert "would: make the job's worktree" in out
    assert "would: write the Space step to" in out and "would: copy the old loop's Space id" in out
    # the Space step it found is shown in full, so it can be read before anything runs
    assert "ensure_space() {" in out and 'PROFILE="Main"' in out
    assert "while true" not in out and "sleep 3900" not in out
    assert f"<string>{mac.wt}/v3/pipeline/tools/trends/monthly.sh</string>" in out
    assert "would: write " in out and "launchctl bootstrap" in out
    # and what the first run would do
    assert "Today (UTC): 2027-01-03. Month to pull: 2026-12 " in out
    assert "A run would move it to 2026-12 (search roll)" in out
    assert "Dry run: nothing was installed, written or started." in out
    assert mac.on_the_mac() == NOTHING and mac.launchctl() == []
    assert not (mac.ctl / "the_old_loop_ran").exists()
    assert not mac.gh_calls("pr", "create") and not mac.gh_calls("issue")


def test_install_takes_the_space_step_from_the_old_loop_and_starts_the_job(mac):
    done = mac.kit("install_monthly.sh")
    assert done.returncode == 0, done.stderr
    assert "Installed com.ourcityhealth.search-monthly" in done.stdout
    space = mac.local / "space.sh"
    text = space.read_text()
    assert text.startswith("#!/bin/bash\n") and "ensure_space() {" in text
    assert text.rstrip().endswith("ensure_space")
    assert 'PROFILE="Main"' in text and "while true" not in text and "exec >>" not in text
    assert space.stat().st_mode & 0o777 == 0o700
    assert (mac.local / "taskspace.txt").read_text() == "41\n"
    # git-ignored: the step is on the Mac only
    assert mac.git("status", "--porcelain") == ""
    # the launchd file: this Mac's paths, nothing left to fill in, and no secret
    import plistlib

    job = plistlib.loads(mac.plist.read_bytes())
    assert job["Label"] == LABEL and job["StartInterval"] == 3600 and job["RunAtLoad"] is True
    assert job["ProgramArguments"] == ["/bin/bash", f"{mac.wt}/v3/pipeline/tools/trends/monthly.sh"]
    env = job["EnvironmentVariables"]
    assert env["OCH_SEARCH_REPO"] == str(mac.repo) and env["OCH_SEARCH_WT"] == str(mac.wt)
    assert env["OCH_SEARCH_STATE"] == str(mac.state) and env["HOME"] == str(mac.home)
    # the PATH the job was checked under, and the Python (3.11 or newer) found on it
    assert env["PATH"] == mac.env["OCH_SEARCH_PATH"]
    assert env["OCH_PYTHON"] == shutil.which("python3", path=env["PATH"])
    assert "@" not in mac.plist.read_text(), "a path was left to fill in"
    assert not any(w in mac.plist.read_text().lower() for w in ("token", "password", "secret:"))
    uid = os.getuid()
    assert mac.launchctl()[-1] == f"bootstrap gui/{uid} {mac.plist}"
    assert not (mac.ctl / "the_old_loop_ran").exists(), "the install ran the old loop"
    # the job as launchd starts it: the step from the old loop runs, then the first round
    mac.due(3)
    mac.round(2, 0)
    mac.progress(0, 238)
    assert mac.run_as_launchd() == 0
    assert (mac.ctl / "space_calls").read_text() == "Main\n"
    assert mac.pulls() == ["pull_1.csv", "pull_2.csv"] and "rolled the plan to 2026-12" in mac.log()
    assert not (mac.ctl / "the_old_loop_ran").exists()


def test_install_twice_leaves_one_job(mac):
    assert mac.kit("install_monthly.sh").returncode == 0
    first = mac.plist.read_bytes()
    again = mac.kit("install_monthly.sh")
    assert again.returncode == 0, again.stderr
    assert mac.plist.read_bytes() == first
    uid = os.getuid()
    assert mac.launchctl()[-2:] == [
        f"bootout gui/{uid}/{LABEL}",
        f"bootstrap gui/{uid} {mac.plist}",
    ]
    assert mac.on_the_mac()["worktrees"] == 2 and mac.on_the_mac()["loaded"] is True


def test_install_copies_a_space_step_that_is_already_a_file_and_takes_one_handed_to_it(mac):
    (mac.old_local / "space.sh").write_text("#!/bin/bash\necho the step, as a file\n")
    assert mac.kit("install_monthly.sh").returncode == 0
    assert (mac.local / "space.sh").read_text() == "#!/bin/bash\necho the step, as a file\n"
    handed = mac.tmp / "handed.sh"
    handed.write_text("#!/bin/bash\necho handed over\n")
    assert mac.kit("install_monthly.sh", "--space-from", str(handed)).returncode == 0
    assert (mac.local / "space.sh").read_text() == "#!/bin/bash\necho handed over\n"


@pytest.mark.parametrize("case", ["no old loop", "no function", "not a script", "no such file"])
def test_install_stops_without_a_space_step_and_installs_nothing(mac, case):
    args = []
    if case == "no old loop":
        shutil.rmtree(mac.old_local)
    elif case == "no function":
        (mac.old_local / "loop.sh").write_text("#!/bin/bash\nwhile true; do sleep 60; done\n")
    elif case == "not a script":
        (mac.old_local / "space.sh").write_text("if then fi (\n")
    else:
        args = ["--space-from", str(mac.tmp / "nowhere.sh")]
    done = mac.kit("install_monthly.sh", *args)
    assert done.returncode == 1
    assert "Space step" in done.stderr and "--space-from FILE" in done.stderr
    assert mac.on_the_mac() == NOTHING and mac.launchctl() == []
    # the dry run says the same and goes on to show the rest
    dry = mac.kit("install_monthly.sh", "--dry-run", *args)
    assert dry.returncode == 0 and "A real install stops here." in dry.stdout
    assert mac.on_the_mac() == NOTHING


@pytest.mark.parametrize(
    ("case", "words"),
    [
        ("old loop running", "the old loop (local/loop.sh) is running"),
        ("gh signed out", "gh is not signed in"),
        ("job not on the data branch", "does not hold v3/pipeline/tools/trends/monthly.sh yet"),
        ("no ego lite", "ego-browser"),
    ],
)
def test_install_stops_when_the_mac_is_not_ready(mac, case, words):
    if case == "old loop running":
        (mac.ctl / "old_loop_running").touch()
    elif case == "gh signed out":
        (mac.ctl / "gh_signed_out").touch()
    elif case == "no ego lite":
        (mac.home / ".local/bin/ego-browser").unlink()
    else:
        mac.git("rm", "-q", "v3/pipeline/tools/trends/monthly.sh", cwd=mac.seed)
        mac.git("commit", "-qm", "before the job was merged", cwd=mac.seed)
        mac.git("push", "-q", str(mac.origin), "v3", cwd=mac.seed)
    done = mac.kit("install_monthly.sh")
    assert done.returncode == 1 and words in done.stderr
    assert mac.on_the_mac() == NOTHING and mac.launchctl() == []


def _installed_and_run(mac):
    assert mac.kit("install_monthly.sh").returncode == 0
    mac.due(3)
    mac.round(2, 0)
    mac.progress(0, 238)
    assert mac.run_as_launchd() == 0
    (mac.home / "Library/Logs/och-search-monthly.out").write_text("")  # launchd makes it
    return mac


def test_uninstall_leaves_nothing_behind(mac):
    _installed_and_run(mac)
    before = mac.on_the_mac()
    assert before["plist"] and before["worktree"] and before["state"] and before["branches"]
    dry = mac.kit("uninstall_monthly.sh", "--dry-run")
    assert dry.returncode == 0 and "would: remove the worktree" in dry.stdout
    assert "Dry run: nothing was removed." in dry.stdout and mac.on_the_mac() == before
    done = mac.kit("uninstall_monthly.sh")
    assert done.returncode == 0, done.stderr + done.stdout
    assert "Nothing of the job is left on this Mac." in done.stdout
    assert mac.on_the_mac() == NOTHING
    # GitHub is not touched, and it says what is still there
    assert mac.at_origin(mac.branch) and f"  {mac.branch}" in done.stdout
    # the checkout and the old loop's folder are as they were
    assert (mac.old_local / "loop.sh").read_text() == OLD_LOOP
    assert mac.git("status", "--porcelain", cwd=mac.repo) == ""
    # twice
    again = mac.kit("uninstall_monthly.sh")
    assert again.returncode == 0 and "Nothing of the job is left on this Mac." in again.stdout
    # and the job can be installed again afterwards
    assert mac.kit("install_monthly.sh").returncode == 0 and mac.on_the_mac()["loaded"] is True


@pytest.mark.parametrize(
    "what", ["commits not pushed", "downloads not committed", "a run going on"]
)
def test_uninstall_refuses_while_downloads_are_on_the_mac_only(mac, what):
    if what == "commits not pushed":
        (mac.ctl / "refuse_push").touch()
    _installed_and_run(mac)
    if what == "downloads not committed":
        raw = mac.wt / "v3/pipeline/inputs/search/raw"
        (raw / "job" / "pull_9.csv").write_text("pull 9\n")
    elif what == "a run going on":
        (mac.state / "lock").mkdir()
    before, calls = mac.on_the_mac(), mac.launchctl()
    done = mac.kit("uninstall_monthly.sh")
    assert done.returncode == 1 and "Nothing was removed." in done.stdout
    assert mac.on_the_mac() == before and mac.launchctl() == calls
    done = mac.kit("uninstall_monthly.sh", "--discard")
    assert done.returncode == 0, done.stderr
    assert mac.on_the_mac() == NOTHING


def test_uninstall_after_an_install_that_stopped_halfway(mac):
    """The worktree was made and nothing else (the install stopped, or the Mac lost power)."""
    mac.git("worktree", "add", "-q", "--detach", str(mac.wt), "origin/v3", cwd=mac.repo)
    done = mac.kit("uninstall_monthly.sh")
    assert done.returncode == 0, done.stderr
    assert mac.on_the_mac() == NOTHING


def test_the_kit_refuses_arguments_it_does_not_know(mac):
    for script in ("install_monthly.sh", "uninstall_monthly.sh"):
        done = mac.kit(script, "--dryrun")
        assert done.returncode == 64 and "unknown argument" in done.stderr
    assert mac.on_the_mac() == NOTHING and mac.launchctl() == []


def test_the_shell_scripts_pass_shellcheck():
    if not shutil.which("shellcheck"):
        pytest.skip("shellcheck is not installed here")
    scripts = ["monthly.sh", "install_monthly.sh", "uninstall_monthly.sh", "run_round.sh"]
    done = subprocess.run(
        ["shellcheck", "-s", "bash", *[str(TOOLS / s) for s in scripts]],
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stdout


# -- Hong Kong and New York, pulled with the study's requests (DECISIONS.md, 2026-12-30) --------
KEEPS = "Monthly refresh: the search downloads for {} leave a city on the study's data"
HK_DISAGREES = (
    "hong-kong, downloads do not agree: keeps the study's data, which end in 2026-10 and "
    "count as stale at a refresh after 2027-01-31. The downloads of 2027-01-03 to 2027-01-04, "
    "which cover the months to 2026-12, do not agree with the study's shares: Housing (mean "
    "share 1.3200 of the study's, line within 10%)"
)
NY_WAITS = (
    "new-york, requests not complete: keeps the study's data, which end in 2026-10 and count "
    "as stale at a refresh after 2027-01-31. The study's three requests do not each have 2 "
    "staged downloads of one range at least 20 hours apart (staged downloads of the range to "
    "2026-12: A 2, B 1, C 0)"
)
HK_WAITS = HK_DISAGREES.split(":")[0].replace("downloads do not agree", "requests not complete")


def test_the_pull_request_says_which_downloads_hong_kong_and_new_york_are_built_from(job):
    """Both cities on the month's downloads: the pull request says so and no issue opens."""
    pr = job.open_pr()
    assert "hong-kong: built from the downloads of 2027-01-03 to 2027-01-04" in pr["body"]
    assert "new-york: built from the downloads of 2027-01-03 to 2027-01-04" in pr["body"]
    assert "stay the study's table until then" in pr["body"]
    job.run()
    assert job.issue_titles() == []
    assert not (job.state / f"kept-{job.month}").exists()


def test_a_study_city_left_on_the_studys_data_is_said_in_an_issue_and_the_merge_goes_ahead(job):
    """A city whose month's downloads do not agree with the study's keeps the study's table,
    which goes stale. The pull request names it and merges by itself; the issue is how a
    person hears of it before the site hides the city's search."""
    (job.ctl / "kept").write_text(HK_DISAGREES + "\n")
    (job.ctl / "study").write_text(HK_DISAGREES + "\nnew-york: built from the downloads\n")
    pr = job.open_pr()
    assert HK_DISAGREES in pr["body"]
    (issue,) = job.gh()["issues"]
    assert issue["title"] == KEEPS.format(job.month)
    assert HK_DISAGREES in issue["body"] and f"#{pr['number']}" in issue["body"]
    assert "new-york" not in issue["body"]
    assert "The lines are not moved to make a city's search appear" in issue["body"]
    assert "merges itself" in issue["body"] and "method.study_agreement" in issue["body"]
    issued = [c for c in job.gh_calls("issue", "create")]
    assert issued[0][issued[0].index("--label") + 1] == "refresh"
    # every hourly run finds it again until the pull request merges: said once
    job.run()
    job.run()
    assert len(job.gh()["issues"]) == 1 and not job.gh()["comments"]
    assert (job.state / f"kept-{job.month}").read_text().splitlines() == [
        "hong-kong, downloads do not agree"
    ]
    head = job.at_origin(job.branch)
    job.checks(head, "pass")
    job.run()
    assert [m["sha"] for m in job.gh()["merged"]] == [head]
    assert len(job.gh()["issues"]) == 1 and not job.gh()["comments"]


def test_a_study_city_is_said_once_for_each_reason_and_each_city(job):
    """Requests that are not complete by the build, and later downloads that do not agree,
    are different news. Each is said once, when it happens, and names only what is new."""
    (job.ctl / "kept").write_text(NY_WAITS + "\n")
    job.open_pr()
    assert job.issue_titles() == [KEEPS.format(job.month)]
    # a later round: New York still waits (with other counts), Hong Kong's downloads disagree
    (job.ctl / "kept").write_text(HK_DISAGREES + "\n" + NY_WAITS.replace("C 0", "C 1") + "\n")
    job.due(1)
    job.round(1, 0)
    job.data("newer")
    job.run()
    (comment,) = job.gh()["comments"]
    assert HK_DISAGREES in comment["body"] and "new-york" not in comment["body"]
    # Hong Kong's requests had been complete: the same city for another reason is news too
    (job.ctl / "kept").write_text(HK_WAITS + ": keeps the study's data\n")
    job.run()
    assert len(job.gh()["comments"]) == 2
    job.run()
    assert len(job.gh()["comments"]) == 2
    assert (job.state / f"kept-{job.month}").read_text().splitlines() == [
        "new-york, requests not complete",
        "hong-kong, downloads do not agree",
        "hong-kong, requests not complete",
    ]


def test_a_study_city_github_did_not_take_is_said_by_the_next_run_that_can(job):
    job.open_pr()
    (job.ctl / "kept").write_text(HK_DISAGREES + "\n")
    (job.ctl / "issues_fail").touch()
    job.run()
    assert job.issue_titles() == [] and not (job.state / f"kept-{job.month}").exists()
    (job.ctl / "issues_fail").unlink()
    job.run()
    assert job.issue_titles() == [KEEPS.format(job.month)]


def test_a_study_city_github_would_not_take_is_said_before_its_pull_request_merges(job):
    """After the merge no run comes as far as asking until the next download, so the job asks
    once more just before it merges, as it does for a hidden city."""
    (job.ctl / "kept").write_text(HK_DISAGREES + "\n")
    (job.ctl / "issues_fail").touch()
    job.open_pr()
    assert job.issue_titles() == []
    (job.ctl / "issues_fail").unlink()
    job.checks(job.at_origin(job.branch), "pass")
    job.run()
    assert job.gh()["merged"], job.log()
    assert job.issue_titles() == [KEEPS.format(job.month)]
    job.run()
    job.run()
    assert len(job.gh()["issues"]) == 1 and not job.gh()["comments"]


def test_a_study_city_github_does_not_take_at_the_merge_is_kept_and_said_later(job):
    """GitHub refuses the issue at that last moment too. The words are kept on the Mac and
    sent by the next run that can; the city is on record from then, and said once."""
    (job.ctl / "kept").write_text(HK_DISAGREES + "\n")
    (job.ctl / "issues_fail").touch()
    job.open_pr()
    job.checks(job.at_origin(job.branch), "pass")
    job.run()
    assert job.gh()["merged"], job.log()
    assert job.issue_titles() == []
    (owed,) = (job.state / "owed").iterdir()
    assert owed.read_text().splitlines()[0] == KEEPS.format(job.month)
    assert HK_DISAGREES in owed.read_text()
    (job.ctl / "issues_fail").unlink()
    job.run()
    assert job.issue_titles() == [KEEPS.format(job.month)]
    assert HK_DISAGREES in job.gh()["issues"][0]["body"]
    assert not list((job.state / "owed").iterdir())
    job.run()
    assert len(job.gh()["issues"]) == 1 and not job.gh()["comments"]


def test_a_study_city_and_a_hidden_city_in_one_month_are_two_issues(job):
    (job.ctl / "lost").write_text(MERSIN + "\n")
    (job.ctl / "kept").write_text(HK_DISAGREES + "\n")
    job.open_pr()
    assert job.issue_titles() == [HIDES.format(job.month), KEEPS.format(job.month)]
    job.run()
    assert len(job.gh()["issues"]) == 2 and not job.gh()["comments"]
    assert (job.state / f"hidden-{job.month}").read_text().split() == ["mersin"]


def test_with_no_record_a_study_city_is_said_once_a_day(job):
    """The record of what was said about the study's cities is kept as the hidden cities'
    is: beside the old one first, and without one the job says a thing at most daily."""
    (job.ctl / "kept").write_text(HK_DISAGREES + "\n")
    job.state.mkdir(parents=True, exist_ok=True)
    blocked = job.state / f"kept-{job.month}.new"
    blocked.mkdir()
    (blocked / "x").touch()
    job.open_pr()
    assert job.issue_titles() == [KEEPS.format(job.month)]
    assert "the record of cities left on the study's data cannot be written" in job.log()
    job.run()
    job.run()
    assert len(job.gh()["issues"]) == 1 and not job.gh()["comments"]


def test_a_study_report_that_cannot_be_made_is_said_and_is_not_both_cities_fine(job):
    """`search study` failing is no answer, not "both cities are on the month's downloads"."""
    (job.ctl / "kept").write_text(HK_DISAGREES + "\n")
    (job.ctl / "study_fails").touch()
    pr = job.open_pr()
    assert "could not be read" in pr["body"]
    title = (
        "Monthly refresh: the search job cannot tell which data Hong Kong and New York "
        "are built from"
    )
    assert job.issue_titles() == [title]
    (issue,) = job.gh()["issues"]
    assert "names another area" in issue["body"] and f"#{pr['number']}" in issue["body"]
    assert not (job.state / f"kept-{job.month}").exists()
    (job.ctl / "study_fails").unlink()
    job.run()
    assert job.issue_titles() == [title, KEEPS.format(job.month)]


def test_a_plan_with_no_study_city_adds_nothing_to_the_pull_request(job):
    """`study_monthly.cities` emptied on the data branch: no line, no heading, no issue."""
    (job.ctl / "study").write_text("")
    pr = job.open_pr()
    assert "study" not in pr["body"]
    assert job.issue_titles() == []
