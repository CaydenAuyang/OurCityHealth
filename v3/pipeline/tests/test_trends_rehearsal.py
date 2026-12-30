"""The monthly search job, rehearsed against the real pipeline on this machine.

test_trends_monthly.py runs the job against a stand-in pipeline, for speed. Here the pipeline is
the real one. A throwaway origin holds this checkout's files, the kit installs the job on a
throwaway "Mac", and the job is run hour by hour through a January that has not happened yet
(``faketime`` moves the clock, so ``search roll`` and every stamp believe it). Two things are
stand-ins, because the real ones need the Mac: ``gh`` (it answers from a state file and
squash-merges in the throwaway origin) and Ego Lite (for each request it hands back the
request's real downloads with the months since added, stamped with the moved clock).

One test walks the month: the install, the dry runs, a first run, a Google block, a data
change with a download that hides a city (and the issue that says so), checks failing, checks
passing, and the rest of the month to a second merge, with only the requests a page reads
asked for. It takes about fifteen minutes, so it runs only when asked:

    OCH_REHEARSAL=1 pytest tests/test_trends_rehearsal.py -s

``OCH_REHEARSAL_OUT=FILE`` writes what the dry runs printed, the job's log, the pull requests
and the issues to FILE. ``OCH_REHEARSAL_DIR=DIR`` keeps the throwaway Mac and origin in DIR
(an empty or new folder), for a look afterwards.

A second test starts the Mac from an earlier commit of this repository and has this checkout
reach main in the middle of the month, while the Mac holds a month's branch with built data.
It runs when that commit is named as well (and one test at a time, with ``-k``, when a folder
is kept):

    OCH_REHEARSAL=1 OCH_REHEARSAL_BEFORE=<commit> pytest tests/test_trends_rehearsal.py -s
"""

from __future__ import annotations

import hashlib
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from .test_trends_monthly import BASH, GH, LABEL, LAUNCHCTL, OLD_LOOP

ROOT = Path(__file__).resolve().parents[3]  # the repository
TOOLS = "v3/pipeline/tools/trends"
MONTH = "2026-12"
BRANCH = f"search/pulls-{MONTH}"
# Shared requests in the plan: two for each of 119 areas, and the study's three in Hong Kong
# and in New York.
SHARED = 238 + 6
# The files a throwaway origin holds: v3, and the one file of v2 the pipeline reads.
PATHS = ("v3", "v2_engine/frontend_v2/public/snapshot/cities.json")
# A commit of this repository to start the second rehearsal's Mac from.
BEFORE = os.environ.get("OCH_REHEARSAL_BEFORE", "")
# What the job writes, and so what a merge that brings code to main leaves as main has it.
WRITTEN = ("v3/data/", "v3/pipeline/staged/search/", "v3/pipeline/inputs/search/raw/")
PLAN = "v3/pipeline/inputs/search/plan.json"
PULLS = "v3/pipeline/config/search/pulls.yml"

pytestmark = pytest.mark.skipif(
    os.environ.get("OCH_REHEARSAL") != "1"
    or not all(shutil.which(x) for x in ("faketime", "bash", "git", "jq", "shasum")),
    reason="asked for with OCH_REHEARSAL=1; needs faketime, bash, git, jq and shasum",
)

# Stand-in for Ego Lite. run_round.sh pipes one job's script to `ego-browser nodejs`; the first
# line names the pipeline folder and the job. The download it writes is one of the job's real
# ones with a row added for each month up to the end of the plan's range (the last month's
# values again), so it reads as its job's request for its area, as a real one does. A job's
# first new download copies its first real one and its second the second: Trends samples, two
# real downloads differ, and two copies of the same one would read zero in fewer months than
# two downloads do.
#
# The study's three requests in Hong Kong and New York have no download in the raw folder: the
# only real ones are the study's own, two of each, in its long table. For those the stand-in
# writes the study's download as the CSV it was, with every cell moved up, down or not at all
# by about a tenth (decided by a hash of the cell), because a new download of a request never
# repeats an old one cell for cell. The build then has to find that these agree with the
# study's published shares, as it will have to with real ones.
EGO = r"""
import csv, hashlib, json, os, re, sys
from datetime import datetime, timezone
from pathlib import Path

ctl = Path(os.environ["OCH_TEST_CTL"])
first = sys.stdin.readline()
root = Path(re.search(r'root: "([^"]+)"', first).group(1))
job = re.search(r'job: "([^"]+)"', first).group(1)
calls = ctl / "round_calls"
calls.write_text(str(int(calls.read_text()) + 1 if calls.exists() else 1))
if (ctl / "blocked").exists():
    print("OCH_STATUS=blocked")  # a captcha or a 429 page: the round stops here
    sys.exit(0)
raw = root / "inputs/search/raw"
last = json.loads((root / "inputs/search/plan.json").read_text())["date_range"].split()[1][:7]
with (raw / "manifest.csv").open(encoding="utf-8", newline="") as fh:
    mine = [r for r in csv.DictReader(fh) if r["job_id"] == job and r["status"] == "ok"]
now = datetime.now(timezone.utc)
when = now.strftime("%Y-%m-%dT%H:%M:%SZ")


def row(*fields):
    with (raw / "manifest.csv").open("a", encoding="utf-8", newline="") as fh:
        csv.writer(fh, lineterminator="\n").writerow(fields)


def study_request():
    # (lines, area, where from) when the job is one of the study's requests, else None
    jobs = json.loads((root / "inputs/search/plan.json").read_text())["jobs"]
    spec = next(j for j in jobs if j["id"] == job)
    terms = json.loads((root / "inputs/study/search_term_sets.json").read_text())
    code = [c for c, geo in terms["geos"].items() if geo == spec["geo"]]
    if spec["phase"] != "share" or not code:
        return None
    table = {}
    long_table = root / "inputs/study_trends/trends_raw_long.csv"
    with long_table.open(encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            if (r["city"], r["request"]) == (code[0], spec["request"]):
                at = table.setdefault(r["download_id"], {}).setdefault(r["month"], {})
                at[r["category"]] = float(r["raw_value"])
    which = sorted(table)[len(mine) % len(table)]

    def cell(cat, month):
        v = table[which][month][cat]
        if v >= 1:
            turn = int(hashlib.sha256(f"{cat}|{month}|{which}".encode()).hexdigest()[:8], 16) % 3
            step = max(1 if v >= 3 else 0, round(v * 0.10))
            v = max(1, min(100, v + (turn - 1) * step))
        return "<1" if v == 0.5 else str(int(v))

    head = ",".join(f"{item}: ({spec['area']})" for item in spec["items"])
    out = ["Category: All categories", "", "Month," + head]
    for month in sorted(table[which]):
        out.append(",".join([month, *(cell(c, month) for c in spec["categories"])]))
    return out, spec["area"], f"the study's download {which} of this request, resampled"


made = study_request()
if made:
    lines, area, where = made
elif not mine:  # Trends never had enough data for this request
    row(job, "", when, "", "", "no_data", "stand-in: not enough data to show here")
    print("OCH_STATUS=no_data")
    sys.exit(0)
else:
    real = [r for r in mine if not r["note"].startswith("stand-in")]
    source = real[(len(mine) - len(real)) % len(real)]
    lines = (raw / source["path"]).read_text(encoding="utf-8").rstrip("\n").split("\n")
    area, where = source["area_shown"], source["path"]
month, cells = lines[-1].split(",")[0], lines[-1].split(",")[1:]
while month < last:
    y, m = int(month[:4]), int(month[5:7]) + 1
    if m > 12:
        y, m = y + 1, 1
    month = f"{y}-{m:02d}"
    lines.append(",".join([month, *cells]))
planted = ctl / "planted.json"  # readings the rehearsal puts into a request's downloads
plant = json.loads(planted.read_text()).get(job, {}) if planted.exists() else {}
for at, values in plant.items():
    for i, line in enumerate(lines):
        if line.split(",")[0] == at:
            lines[i] = ",".join([at, *values])
body = ("\n".join(lines) + "\n").encode("utf-8")
rel = f"{job}/{now.strftime('%Y%m%dT%H%M%SZ')}.csv"
(raw / job).mkdir(parents=True, exist_ok=True)
(raw / rel).write_bytes(body)
row(job, rel, when, hashlib.sha256(body).hexdigest(), area, "ok",
    f"stand-in download: {where} with the months to {last} added")
print("OCH_STATUS=ok")
"""


def checkout_files() -> list[str]:
    """This checkout's files as they are now, committed or not."""
    listed = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
        + ["--", *PATHS],
        capture_output=True,
        check=True,
    ).stdout.decode()
    return [rel for rel in filter(None, listed.split("\0")) if (ROOT / rel).is_file()]


class Mac:
    """A throwaway Mac and origin with this checkout's files, and the job between them. With
    ``before`` (a commit of this repository) the origin starts with that commit's files."""

    def __init__(self, tmp: Path, before: str = ""):
        self.tmp = tmp
        self.origin = tmp / "origin.git"
        self.home = tmp / "home"
        self.repo = self.home / "Code" / "OurCityHealth"
        self.wt = self.home / "Code" / "och-search"
        self.state = self.home / "Library" / "Application Support" / "och-search"
        self.plist = self.home / "Library/LaunchAgents" / f"{LABEL}.plist"
        self.local = self.wt / TOOLS / "local"
        self.ctl = tmp / "ctl"
        self.told: list[str] = []
        bin_ = tmp / "bin"
        for d in (self.ctl, bin_, self.home / ".local/bin", self.repo.parent):
            d.mkdir(parents=True)
        self.env = {
            **{k: v for k, v in os.environ.items() if not k.startswith("OCH_")},
            "HOME": str(self.home),
            "PATH": f"{bin_}{os.pathsep}{os.environ['PATH']}",
            # the PATH launchd gives the job, which is where the install looks for its tools
            "OCH_SEARCH_PATH": f"{bin_}{os.pathsep}{os.environ['PATH']}",
            "TZ": "UTC",
            "OCH_TEST_CTL": str(self.ctl),
            "OCH_TEST_ORIGIN": str(self.origin),
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_SYSTEM": os.devnull,
            "GIT_AUTHOR_NAME": "Seed",
            "GIT_AUTHOR_EMAIL": "seed@example.test",
            "GIT_COMMITTER_NAME": "Seed",
            "GIT_COMMITTER_EMAIL": "seed@example.test",
        }
        (self.ctl / "gh.py").write_text(GH)
        (self.ctl / "ego.py").write_text(EGO)
        (self.ctl / "gh.json").write_text(
            json.dumps(
                {"prs": [], "issues": [], "comments": [], "checks": {}, "merged": [], "next": 0}
            )
        )
        py = sys.executable
        self._script(self.home / ".local/bin/ego-browser", f'exec "{py}" "{self.ctl}/ego.py" "$@"')
        self._script(bin_ / "gh", f'exec "{py}" "{self.ctl}/gh.py" "$@"')
        self._script(bin_ / "launchctl", LAUNCHCTL)
        self._script(
            bin_ / "plutil",
            f'exec "{py}" -c "import plistlib,sys; plistlib.load(open(sys.argv[1],\'rb\'))" "$2"',
        )
        self._script(bin_ / "pgrep", "exit 1")  # the old loop is not running
        self._script(bin_ / "sleep", "exit 0")  # the pause between two requests of a round
        # The origin: this checkout's files as they are now (or that commit's), in one commit
        # on main.
        seed = tmp / "seed"
        if before:
            seed.mkdir()
            packed = subprocess.run(
                ["git", "-C", str(ROOT), "archive", before, "--", *PATHS],
                capture_output=True,
                check=True,
            ).stdout
            subprocess.run(["tar", "-x", "-C", str(seed)], input=packed, check=True)
        for rel in [] if before else checkout_files():
            (seed / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel, seed / rel)
        self.git("init", "-q", "--bare", "-b", "main", str(self.origin), cwd=tmp)
        self.git("init", "-q", "-b", "main", cwd=seed)
        self.git("add", "-A", cwd=seed)
        self.git("commit", "-q", "-m", "this checkout", cwd=seed)
        self.git("push", "-q", str(self.origin), "main", cwd=seed)
        self.git("clone", "-q", str(self.origin), str(self.repo), cwd=tmp)
        shutil.rmtree(seed)
        # The old loop's git-ignored folder, where the install finds the Space step.
        old = self.repo / TOOLS / "local"
        old.mkdir(parents=True)
        (old / "loop.sh").write_text(OLD_LOOP)
        (old / "taskspace.txt").write_text("41\n")

    @staticmethod
    def _script(path: Path, body: str) -> None:
        path.write_text("#!/bin/bash\n" + body + "\n")
        path.chmod(0o755)

    def git(self, *args: str, cwd: Path | None = None) -> str:
        done = subprocess.run(
            ["git", *args], cwd=cwd or self.repo, env=self.env, capture_output=True, text=True
        )
        assert done.returncode == 0, f"git {' '.join(args)}: {done.stderr}"
        return done.stdout.strip()

    def at_origin(self, ref: str) -> str:
        done = subprocess.run(
            ["git", "--git-dir", str(self.origin), "rev-parse", "-q", "--verify", ref],
            env=self.env,
            capture_output=True,
            text=True,
        )
        return done.stdout.strip()

    def show(self, ref: str, path: str) -> str:
        return self.git("--git-dir", str(self.origin), "show", f"{ref}:{path}")

    def downloads(self, ref: str) -> int:
        """Downloads on a branch of the origin that main does not hold."""
        names = self.git(
            "--git-dir", str(self.origin), "diff", "--name-only", "--diff-filter=A", "main", ref
        )
        return sum(1 for f in names.splitlines() if "/raw/" in f and f.endswith(".csv"))

    def tell(self, title: str, text: str) -> None:
        self.told.append(f"===== {title}\n{text.rstrip()}\n")

    def gh(self) -> dict:
        return json.loads((self.ctl / "gh.json").read_text())

    def checks(self, sha: str, result: str) -> None:
        state = self.gh()
        state["checks"][sha] = result
        (self.ctl / "gh.json").write_text(json.dumps(state))

    def log(self) -> str:
        f = self.state / "monthly.log"
        return f.read_text() if f.exists() else ""

    def python(self) -> None:
        """The job's Python environment: this test's Python, reading the worktree's pipeline.
        The job would make its own with pip, which needs the network."""
        (self.state / "venv/bin").mkdir(parents=True, exist_ok=True)
        self._script(
            self.state / "venv/bin/python",
            f'export PYTHONPATH="{self.wt}/v3/pipeline/src"\nexec "{sys.executable}" "$@"',
        )
        pyproject = (self.wt / "v3/pipeline/pyproject.toml").read_bytes()
        (self.state / "venv.req").write_text(hashlib.sha1(pyproject).hexdigest()[:16] + "\n")  # noqa: S324

    def och(self, *args: str) -> str:
        """The real pipeline in the job's worktree, as the job runs it."""
        done = subprocess.run(
            [str(self.state / "venv/bin/python"), "-m", "och_pipeline", *args],
            cwd=self.wt / "v3/pipeline",
            env=self.env,
            capture_output=True,
            text=True,
        )
        assert done.returncode == 0, done.stderr
        return done.stdout

    def kit(self, when: str, script: str, *args: str) -> subprocess.CompletedProcess:
        done = subprocess.run(
            ["faketime", when, BASH, str(self.repo / TOOLS / script), *args],
            env=self.env,
            capture_output=True,
            text=True,
            timeout=600,
        )
        self.tell(f"{when} UTC: {script} {' '.join(args)}", done.stdout + done.stderr)
        return done

    def dry_run(self, when: str, zone: str = "UTC") -> str:
        refs = ("for-each-ref", "--format=%(refname) %(objectname)", "refs/heads")
        before = (self.git("--git-dir", str(self.origin), *refs), self.git(*refs), self.log())
        done = subprocess.run(
            ["faketime", when, BASH, str(self.wt / TOOLS / "monthly.sh"), "--dry-run"],
            env={**self.env, "TZ": zone},
            capture_output=True,
            text=True,
            timeout=600,
        )
        assert done.returncode == 0, done.stderr
        after = (self.git("--git-dir", str(self.origin), *refs), self.git(*refs), self.log())
        assert after == before, "the dry run changed something"
        self.tell(f"{when} {zone}: monthly.sh --dry-run", done.stdout)
        return done.stdout

    def run(self, when: str, round_size: int = 300) -> str:
        """One hourly run at a moment (UTC), started as the installed launchd file says to.
        Returns what the run added to the job's log."""
        job = plistlib.loads(self.plist.read_bytes())
        env = {**self.env, "OCH_SEARCH_ROUND": str(round_size)}
        env.update({k: v for k, v in job["EnvironmentVariables"].items() if k != "PATH"})
        (self.ctl / "round_calls").unlink(missing_ok=True)
        seen = len(self.log())
        done = subprocess.run(
            ["faketime", when, *job["ProgramArguments"]], env=env, capture_output=True, timeout=3600
        )
        added = self.log()[seen:]
        # the job's own lines, without the two a round writes for every request
        said = [
            x
            for x in added.splitlines()
            if x[:4] == "2027" and x[10:11] == "T" and " status=" not in x and " start " not in x
        ]
        self.tell(
            f"{when} UTC: a run (exit {done.returncode}). What it logged",
            "\n".join(said) or "(nothing)",
        )
        return added

    def round_calls(self) -> int:
        f = self.ctl / "round_calls"
        return int(f.read_text()) if f.exists() else 0

    def lands(self, when: str) -> str:
        """This checkout reaches main while main holds the job's data. The merge that brings
        it in keeps main's copy of what the job writes (the downloads, the staged search
        files, the two lines of pulls.yml the job moves), takes every other file from this
        checkout, and makes the plan, the staged search files and the built data again with
        this checkout's code, at main's staging point. Returns main's new commit."""
        land = self.tmp / "land"
        self.git("clone", "-q", str(self.origin), str(land), cwd=self.tmp)
        two = r'^(date_range|staged_through): ".*"[ \t]*$'
        mains = {m[1]: m[0] for m in re.finditer(two, (land / PULLS).read_text(), re.M)}
        mine = {f for f in checkout_files() if not f.startswith(WRITTEN) and f != PLAN}
        for rel in filter(None, self.git("ls-files", "-z", cwd=land).split("\0")):
            if not rel.startswith(WRITTEN) and rel != PLAN and rel not in mine:
                (land / rel).unlink()
        for rel in mine:
            (land / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel, land / rel)
        text, n = re.subn(two, lambda m: mains[m[1]], (land / PULLS).read_text(), flags=re.M)
        assert n == 2 and len(mains) == 2, "pulls.yml no longer has the two lines the job moves"
        (land / PULLS).write_text(text)
        # (no compiled files: the throwaway origin has no .gitignore, and one committed here
        # would stand in the way of the Mac's merge)
        env = {
            **self.env,
            "PYTHONPATH": str(land / "v3/pipeline/src"),
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        for args in (("search", "plan"), ("search", "build"), ("build",), ("validate",)):
            done = subprocess.run(
                ["faketime", when, sys.executable, "-m", "och_pipeline", *args],
                cwd=land / "v3/pipeline",
                env=env,
                capture_output=True,
                text=True,
            )
            assert done.returncode == 0, done.stdout[-2000:] + done.stderr[-2000:]
        self.git("add", "-A", cwd=land)
        self.git("commit", "-q", "-m", "this checkout reaches main", cwd=land)
        self.git("push", "-q", "origin", "main", cwd=land)
        shutil.rmtree(land)
        self.tell(f"{when} UTC: this checkout reaches main", self.at_origin("main"))
        return self.at_origin("main")


def _rehearse(tmp_path: Path, month, before: str = "") -> None:
    keep = os.environ.get("OCH_REHEARSAL_DIR")
    base = Path(keep) if keep else tmp_path
    base.mkdir(parents=True, exist_ok=True)
    assert not any(base.iterdir()), f"{base} is not empty"
    mac = Mac(base, before)
    try:
        month(mac)
    finally:
        out = os.environ.get("OCH_REHEARSAL_OUT")
        if out:
            state = mac.gh()
            for pr in state["prs"]:
                mac.tell(
                    f"pull request #{pr['number']} ({pr['state']}), its description", pr["body"]
                )
            for issue in state["issues"]:
                mac.tell(f"issue #{issue['number']}: {issue['title']}", issue["body"])
            Path(out).write_text("\n".join(mac.told))


def test_a_january_on_the_real_pipeline(tmp_path):
    _rehearse(tmp_path, _january)


@pytest.mark.skipif(not BEFORE, reason="needs OCH_REHEARSAL_BEFORE: a commit to start the Mac from")
def test_this_checkout_reaches_main_while_the_mac_holds_a_months_branch(tmp_path):
    """Written for the change that has Hong Kong and New York pulled monthly (2026-12-30). It
    adds six requests to the plan and moves the contract's version, which rewrites a line of
    every file under v3/data, the official figures among them. The job refuses a branch that
    changes an official figure, and a Mac that was installed before the change holds a
    month's branch built by the older code when the change reaches main. The job has to take
    the change in, build again, and end the month merged, without an issue and with the
    official figures as main has them."""
    _rehearse(tmp_path, _reaches_main, BEFORE)


def _january(mac: Mac) -> None:
    script = "install_monthly.sh"
    # -- the install, on 2 January: a dry run that changes nothing, then for real
    dry = mac.kit("2027-01-02 12:00:00", script, "--dry-run")
    assert dry.returncode == 0 and "Dry run: nothing was installed" in dry.stdout, dry.stderr
    assert "och-trends on $PROFILE" in dry.stdout  # the Space step it would install, in full
    assert not mac.wt.exists() and not mac.plist.exists() and not mac.state.exists()
    done = mac.kit("2027-01-02 12:05:00", script)
    assert done.returncode == 0, done.stderr
    assert mac.plist.exists() and (mac.local / "space.sh").exists()
    assert not (mac.ctl / "the_old_loop_ran").exists()
    mac.python()

    # -- "from the 3rd" goes by UTC, wherever the Mac is
    out = mac.dry_run("2027-01-03 07:30:00", "Asia/Hong_Kong")  # 2 January, 23:30 UTC
    assert "Month to pull: 2026-11" in out and "Nothing to roll" in out
    out = mac.dry_run("2027-01-02 19:30:00", "America/New_York")  # 3 January, 00:30 UTC
    assert "Month to pull: 2026-12" in out and "A run would move it to 2026-12" in out

    # -- a first run: the plan rolls, a round of downloads goes up, nothing is built yet
    mac.run("2027-01-03 09:00:00")
    assert 'date_range: "2004-01-01 2026-12-31"' in mac.show(
        BRANCH, "v3/pipeline/config/search/pulls.yml"
    )
    assert mac.downloads(BRANCH) == 300 and mac.round_calls() == 300
    progress = json.loads(mac.och("search", "progress"))
    assert progress["window"] == MONTH and progress["share"] == {
        "jobs": SHARED,
        "enough": 0,
        "settled": 0,
        "not_asked": 0,
    }
    # only a set's own request that a page reads is asked for; the others are in the plan
    assert progress["index_requests_for"] == "paired"
    n_index = progress["index"]["jobs"]
    assert 0 < n_index < 1089 and n_index + progress["index"]["not_asked"] == 1089, progress
    assert not mac.gh()["prs"] and not mac.gh()["issues"]
    assert mac.show("main", "v3/data/methods.json") == mac.show(BRANCH, "v3/data/methods.json")

    # -- a Google block: the round stops at the first request and the job waits three hours
    (mac.ctl / "blocked").touch()
    added = mac.run("2027-01-03 10:00:00")
    assert mac.round_calls() == 1 and "backing off 10800 s" in added
    assert mac.downloads(BRANCH) == 300
    assert mac.run("2027-01-03 11:00:00") == "" and mac.round_calls() == 0  # still waiting
    out = mac.dry_run("2027-01-03 11:30:00")
    assert "Waiting: the last run backed off" in out and "2027-01-03 13:00 UTC" in out
    (mac.ctl / "blocked").unlink()

    # -- a data change: the shared requests get their second download, one of them with a
    # reading that moves Macau's start month back to January 2004, which hides Macau
    plan = json.loads(mac.show(BRANCH, "v3/pipeline/inputs/search/plan.json"))
    asked = {j["id"] for j in plan["jobs"] if j["asked"]}
    assert len(asked) == SHARED + n_index
    (macau,) = [j["id"] for j in plan["jobs"] if j["request"] == "A" and "macau" in j["cities"]]
    (mac.ctl / "planted.json").write_text(
        json.dumps({macau: {"2004-01": ["1", "0", "0", "0", "0"]}})
    )
    added = mac.run("2027-01-04 09:30:00")
    assert "opened the pull request" in added, added[-2000:]
    (pr,) = mac.gh()["prs"]
    assert (pr["head"], pr["base"], pr["state"]) == (BRANCH, "main", "open")
    assert "macau: start month moved from 2004-03 to 2004-01" in pr["body"]
    assert "macau: search is no longer shown" in pr["body"]
    assert "search shown for 86 cities, 87 before" in pr["body"], pr["body"]
    # the city the downloads hide is said in an issue too, and the pull request is not held
    hides = f"Monthly refresh: the search downloads for {MONTH} hide a city"
    (issue,) = mac.gh()["issues"]
    assert issue["title"] == hides and f"#{pr['number']}" in issue["body"]
    assert "macau: search is no longer shown (1 term set before)" in issue["body"]
    assert "the downloads hide: macau" in added
    head = mac.at_origin(BRANCH)
    changed = mac.git(
        "--git-dir", str(mac.origin), "diff", "--name-only", "main", head
    ).splitlines()
    assert all(
        f.startswith(("v3/data/", "v3/pipeline/staged/search/", "v3/pipeline/inputs/search/"))
        or f == "v3/pipeline/config/search/pulls.yml"
        for f in changed
    )
    pull = json.loads(mac.show(head, "v3/data/methods.json"))["search_pull"]
    assert pull["window"] == ["2004-01", MONTH] and pull["cities_through_last_month"] == 121
    assert pull["cities_published"] == 86 and "macau" not in pull["published"]
    berlin = json.loads(mac.show(head, "v3/data/search/berlin.json"))
    assert (
        berlin["months"][-1] == MONTH and berlin["method"]["date_range"] == "2004-01-01 2026-12-31"
    )
    # the shares are on the new range; a set's own index is still on November's downloads
    own = [c for c in berlin["categories"].values() if c.get("index_request", "").startswith("S-")]
    assert own and all(c["index"][-1] is None and c["index"][-2] is not None for c in own)
    assert all(c["share"][-1] is not None for c in berlin["categories"].values())
    # Hong Kong and New York: the study's three requests had their two downloads with the
    # shared ones, the shares computed from them agree with the study's published shares, and
    # the search files are built from them, to December. The pull request says so, and no
    # issue is opened for a city that is not left on the study's table.
    for city, sets in (("hong-kong", 6), ("new-york", 8)):
        doc = json.loads(mac.show(head, f"v3/data/search/{city}.json"))
        was = json.loads(mac.show("main", f"v3/data/search/{city}.json"))
        assert was["months"][-1] == "2026-10" and was["provenance"]["basis"] == "study"
        assert doc["months"][-1] == MONTH and doc["provenance"]["basis"] == "pipeline"
        assert doc["method"]["date_range"] == "2004-01-01 2026-12-31"
        assert doc["method"]["retrieved_between"] == ["2027-01-03", "2027-01-04"]
        agree = doc["method"]["study_agreement"]
        assert agree["passes"] and len(agree["sets"]) == sets, agree
        # a resample, not a copy: no set agrees exactly, every set is inside the lines
        assert all(s["correlation"] < 1 and s["passes"] for s in agree["sets"].values()), agree
        assert sorted(k for k, c in doc["categories"].items() if c["published"]) == sorted(
            k for k, c in was["categories"].items() if c["published"]
        )
        assert f"{city}: built from the downloads of 2027-01-03 to 2027-01-04" in pr["body"]
    assert "leave a city on the study's data" not in " ".join(
        i["title"] for i in mac.gh()["issues"]
    )
    out = mac.dry_run("2027-01-04 10:00:00")
    assert f"Pull request: #{pr['number']}" in out and "A run would wait for the checks" in out

    # -- checks failing: run once more, then said in an issue; nothing merges
    (mac.ctl / "blocked").touch()  # no round in between, so the pull request stays at this commit
    mac.checks(head, "fail")
    out = mac.dry_run("2027-01-04 10:20:00")
    assert "checks: fail" in out and "start the failed checks once more" in out
    added = mac.run("2027-01-04 10:30:00")
    assert "started the failed jobs once more" in added and mac.gh()["reruns"] == [7001]
    assert [i["title"] for i in mac.gh()["issues"]] == [hides]
    added = mac.run("2027-01-04 14:00:00")
    assert [i["title"] for i in mac.gh()["issues"]] == [
        hides,
        "Monthly refresh: search data pull request failed its checks",
    ]
    assert not mac.gh()["comments"]  # Macau is said once, however many runs find it hidden
    assert not mac.gh()["merged"] and mac.at_origin(BRANCH) == head

    # -- checks passing: the job merges its own pull request into main, at that commit
    (mac.ctl / "blocked").unlink()
    mac.checks(head, "pass")
    out = mac.dry_run("2027-01-04 17:20:00")
    assert "checks: pass" in out and "A run would squash-merge it into main" in out
    added = mac.run("2027-01-04 17:30:00")
    (merged,) = mac.gh()["merged"]
    assert merged["sha"] == head and f"merged pull request {pr['number']} at {head}" in added
    assert mac.git("--git-dir", str(mac.origin), "rev-parse", "main^{tree}") == mac.git(
        "--git-dir", str(mac.origin), "rev-parse", f"{head}^{{tree}}"
    )
    subject = merged["args"][merged["args"].index("--subject") + 1]
    assert subject == f"Search: Google Trends data through {MONTH} (#{pr['number']})"
    # the same run went on with the month: a round of what is due (a round is 300 requests
    # and the shared ones come first, so the first 56 own requests had their first download
    # on the 3rd, the next 56 on the 4th, under 20 hours ago; the rest have none yet), and
    # no second pull request within a day
    assert mac.round_calls() == min(300, n_index - (300 - SHARED)) and len(mac.gh()["prs"]) == 1

    # -- the rest of the month: every request asked for gets its two downloads, and a second
    # pull request
    mac.run("2027-01-05 18:00:00", round_size=1400)
    mac.run("2027-01-06 19:00:00", round_size=1400)
    added = mac.run("2027-01-07 20:00:00", round_size=1400)
    progress = json.loads(mac.och("search", "progress"))
    assert progress["share"]["enough"] == SHARED
    assert progress["index"]["settled"] == progress["index"]["jobs"] == n_index, progress
    second = [p for p in mac.gh()["prs"] if p["state"] == "open"]
    assert len(second) == 1, added[-2000:]
    head = mac.at_origin(BRANCH)
    # no request that is not asked for was downloaded, all month
    rows = mac.show(head, "v3/pipeline/inputs/search/raw/manifest.csv").splitlines()
    made = [r.split(",")[0] for r in rows if ",2027-01-" in r]
    assert made and set(made) <= asked and len(made) <= 2 * len(asked)
    # where a page reads a set's index (Berlin: three sets stand beside an official figure)
    # it has caught up with the shares; a set no page reads keeps November's, as it did
    berlin = json.loads(mac.show(head, "v3/data/search/berlin.json"))
    own = {
        c: v for c, v in berlin["categories"].items() if v.get("index_request", "").startswith("S-")
    }
    berlins = [j for j in plan["jobs"] if j["phase"] == "index" and "berlin" in j["cities"]]
    read = {j["categories"][0] for j in berlins if j["asked"]}
    assert read and set(own) - read, (sorted(own), sorted(read))
    for c, v in own.items():
        assert (v["index"][-1] is not None) == (c in read), c
        assert v["index"][-2] is not None and v["share"][-1] is not None, c
    mac.checks(head, "pass")
    added = mac.run("2027-01-07 21:00:00")
    assert len(mac.gh()["merged"]) == 2
    # a quiet hour afterwards: nothing to pull, nothing to build, nothing to merge
    added = mac.run("2027-01-07 22:00:00")
    assert mac.round_calls() == 0 and "nothing new since the last build" in added
    assert len(mac.gh()["prs"]) == 2 and len(mac.gh()["issues"]) == 2
    assert not mac.gh()["comments"]
    out = mac.dry_run("2027-01-07 22:30:00")
    assert "Round: no request is due right now" in out and "none open" in out
    assert "Nothing is new since the last build, so a run would not build again" in out

    # -- and out again: the uninstall leaves nothing of the job on the Mac
    done = mac.kit("2027-01-07 23:00:00", "uninstall_monthly.sh")
    assert done.returncode == 0, done.stdout + done.stderr
    assert not mac.wt.exists() and not mac.plist.exists() and not mac.state.exists()


def _reaches_main(mac: Mac) -> None:
    def tree(ref: str, path: str) -> str:
        return mac.git("--git-dir", str(mac.origin), "rev-parse", f"{ref}:{path}")

    def version(ref: str) -> str:
        return json.loads(mac.show(ref, "v3/data/methods.json"))["contract_version"]

    def search(ref: str, city: str) -> dict:
        return json.loads(mac.show(ref, f"v3/data/search/{city}.json"))

    def downloads_of(ref: str, job: str) -> int:
        rows = mac.show(ref, "v3/pipeline/inputs/search/raw/manifest.csv").splitlines()
        return sum(1 for r in rows if r.startswith(job + ",") and ",ok," in r)

    # -- the job as it was: installed on 2 January, its first data pull request merged on the 4th
    done = mac.kit("2027-01-02 12:05:00", "install_monthly.sh")
    assert done.returncode == 0, done.stderr
    mac.python()
    mac.run("2027-01-03 09:00:00")
    added = mac.run("2027-01-04 09:30:00")
    assert "opened the pull request" in added, added[-2000:]
    first = mac.at_origin(BRANCH)
    mac.checks(first, "pass")
    mac.run("2027-01-04 17:30:00")
    assert [m["sha"] for m in mac.gh()["merged"]] == [first]
    # -- the Mac goes on with the month and holds a branch with built data, pushed
    mac.run("2027-01-05 18:00:00", round_size=1400)
    held = mac.at_origin(BRANCH)
    assert held and tree(held, "v3/data") != tree("main", "v3/data"), "no build is held"
    assert tree(held, "v3/data/official") == tree("main", "v3/data/official")
    older = version(held)
    mac.tell("the Mac's branch before", f"{held}, contract {older}, {mac.gh()['prs']}")

    # -- this checkout reaches main
    landed = mac.lands("2027-01-05 20:00:00")
    newer = version(landed)
    assert newer != older, f"{BEFORE} has this checkout's contract version: nothing is tried"
    assert tree(landed, "v3/data/official") != tree(held, "v3/data/official")
    plan = json.loads(mac.show(landed, PLAN))
    six = [
        j["id"]
        for j in plan["jobs"]
        if j["phase"] == "share" and set(j["cities"]) & {"hong-kong", "new-york"}
    ]
    assert len(six) == 6 and all(downloads_of(landed, j) == 0 for j in six)
    for city in ("hong-kong", "new-york"):
        assert search(landed, city)["provenance"]["basis"] == "study"

    # -- the Mac's next run, still started as the older script: it takes main in, asks for
    # the six new requests first, and builds again with main's code
    added = mac.run("2027-01-06 19:00:00", round_size=1400)
    assert "left alone" not in added and "conflicts with" not in added, added[-3000:]
    head = mac.at_origin(BRANCH)
    assert head != held
    mac.git("--git-dir", str(mac.origin), "merge-base", "--is-ancestor", landed, head)
    assert version(head) == newer
    # the official figures are main's, file for file, and so are the files no download changes
    assert tree(head, "v3/data/official") == tree(landed, "v3/data/official")
    assert all(downloads_of(head, j) == 1 for j in six)
    for city in ("hong-kong", "new-york"):
        assert search(head, city)["provenance"]["basis"] == "study"
    # what the branch holds is whole: the pipeline's own check of v3/data passes on it
    assert "data matches the contract" in mac.och("validate")
    assert not mac.gh()["issues"], [i["title"] for i in mac.gh()["issues"]]

    # -- a day later the six requests have their second download, and the two cities are built
    # from them; the job's pull request says so, in the newer script's words
    added = mac.run("2027-01-07 20:00:00", round_size=1400)
    assert "left alone" not in added and "conflicts with" not in added, added[-3000:]
    head = mac.at_origin(BRANCH)
    assert all(downloads_of(head, j) == 2 for j in six)
    (pr,) = [p for p in mac.gh()["prs"] if p["state"] == "open"]
    for city in ("hong-kong", "new-york"):
        doc = search(head, city)
        assert doc["provenance"]["basis"] == "pipeline" and doc["months"][-1] == MONTH
        assert doc["method"]["study_agreement"]["passes"]
        assert f"{city}: built from the downloads of 2027-01-06 to 2027-01-07" in pr["body"]
    assert tree(head, "v3/data/official") == tree(landed, "v3/data/official")
    mac.checks(head, "pass")
    added = mac.run("2027-01-07 21:00:00")
    assert [m["sha"] for m in mac.gh()["merged"]] == [first, head], added[-2000:]
    assert tree("main", "v3/data/official") == tree(landed, "v3/data/official")
    assert not mac.gh()["issues"], [i["title"] for i in mac.gh()["issues"]]
