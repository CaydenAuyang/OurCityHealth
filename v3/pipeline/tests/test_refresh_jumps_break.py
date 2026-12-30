"""Break and security pass on the refresh's `jumps` step (pull request 112, 2026-12-30), by a
thread that built none of it.

The step opens an issue when a month's figures raise a jump flag that hides a series. As built:

- the issue never closed. An issue closes when its step ran and did not fail, and the step was
  only written down when it failed;
- "known" was a list of flags spelled with their figures, so a known series whose publisher
  revised a figure read as new, and a known series that came back and was flagged again a year
  later never would be;
- a stored report that could not be read stopped the whole run before its build;
- the issue said what to do if the jump is real, and nothing for a month the publisher has not
  finished reporting.

Each test drives ``runner.run`` with everything but the step stood in.
"""

from __future__ import annotations

import datetime as dt
import json

from och_pipeline.refresh import fixes, github, runner

ZARAGOZA = "official/zaragoza/environment.json"
BALTIMORE = "official/baltimore/safety.json"
OLD = "31.8 in 2005, then 21.2 in 2007"
NEW = "676 in 2026-09, then 359 in 2026-10"
ISSUE = "Monthly refresh: jumps failed"


def _row(file: str, role: str, move: str, holds_back: bool = True) -> dict:
    return {"file": file, "role": role, "move": move, "holds_back": holds_back}


def _rows(held: dict[str, str]) -> str:
    rows = [_row(f, "main", m) for f, m in held.items()]
    rows.append(_row("official/x/economy.json", "main", "1 in 2020, then 9 in 2021", False))
    return json.dumps({"flags": rows})


def _refresh(monkeypatch, tmp_path, before, after, build="updated"):
    """One run. The stored report holds ``before`` (text, or a dict of held series, or None
    for no file) and the build step writes ``after``. The state file is kept between calls."""
    report = tmp_path / "jumps.json"

    def write(what):
        if what is None:
            report.unlink(missing_ok=True)
        else:
            report.write_text(what if isinstance(what, str) else _rows(what), encoding="utf-8")

    write(before)
    real = runner.held_back
    monkeypatch.setattr(runner, "held_back", lambda: real(report))
    monkeypatch.setattr(runner, "STATE", tmp_path / "refresh.json")
    monkeypatch.setattr(runner, "status_published", lambda: {})
    monkeypatch.setattr(runner, "bump_release", lambda today: ("2027.01.0", "2027-01-03"))
    monkeypatch.setattr(runner, "run_official", lambda: runner.step("official", "updated", "ok"))
    monkeypatch.setattr(runner, "run_news", lambda as_of: runner.step("news", "skipped", "no"))
    monkeypatch.setattr(runner, "run_search", lambda as_of: runner.step("search", "skipped", "-"))

    def run_build():
        if build == "updated":
            write(after)
        return runner.step("build", build, "data rebuilt and valid")

    monkeypatch.setattr(runner, "run_build", run_build)
    monkeypatch.setattr(
        runner, "run_check", lambda: runner.step("official-check", "unchanged", "match")
    )
    monkeypatch.setattr(runner, "write_record", lambda record: None)
    record = runner.run(dt.date(2027, 1, 3))
    monkeypatch.setattr(runner, "held_back", real)
    return record, json.loads((tmp_path / "refresh.json").read_text(encoding="utf-8"))


def _jumps(record) -> dict | None:
    return next((s for s in record["steps"] if s["step"] == "jumps"), None)


class GitHub:
    """The calls ``github.sync_issues`` and ``publish`` make, with one issue open or none."""

    def __init__(self, open_titles=()):
        self.calls = []
        self.open = [{"number": 100 + i, "title": t} for i, t in enumerate(open_titles)]

    def __call__(self, method, path, body):
        self.calls.append((method, path, body))
        if method == "GET" and "/issues?" in path:
            return 200, self.open
        if method == "GET" and "/files?" in path:
            return 200, [{"filename": "v3/data/status.json"}] if path.endswith("=1") else []
        if method == "POST" and path.endswith("/pulls"):
            return 201, {"number": 7, "html_url": "https://example.test/pull/7"}
        if method == "PUT" and path.endswith("/merge"):
            return 200, {"merged": True, "sha": "abc"}
        if method == "POST" and path.endswith("/issues"):
            return 201, {"number": 200}
        return 200, {}

    def did(self, method, suffix):
        return [c for c in self.calls if c[0] == method and c[1].endswith(suffix)]


# ------------------------------------------------------------------ the first run
def test_the_first_run_takes_what_was_held_before_its_own_figures_as_known(monkeypatch, tmp_path):
    record, state = _refresh(
        monkeypatch, tmp_path, {ZARAGOZA: OLD}, {ZARAGOZA: OLD, BALTIMORE: NEW}
    )
    s = _jumps(record)
    assert s["outcome"] == "failed"
    assert "baltimore" in s["log"] and NEW in s["log"] and "zaragoza" not in s["log"]
    known = " ".join(state["jumps_known"])
    assert "zaragoza" in known and "baltimore" not in known
    # it is still new the month after, and the month after that, until it has a verdict
    for _ in range(2):
        record, state = _refresh(
            monkeypatch, tmp_path, {ZARAGOZA: OLD, BALTIMORE: NEW}, {ZARAGOZA: OLD, BALTIMORE: NEW}
        )
        assert _jumps(record)["outcome"] == "failed" and "baltimore" in _jumps(record)["log"]
        assert "baltimore" not in " ".join(state["jumps_known"])


def test_the_step_holds_nothing_back(monkeypatch, tmp_path):
    record, _ = _refresh(monkeypatch, tmp_path, {}, {BALTIMORE: NEW})
    assert _jumps(record)["outcome"] == "failed"
    assert "jumps" not in runner.BLOCKING and runner.blocked(record) == []
    record["checks"] = {"tests": {"outcome": "passed", "summary": "passed", "log": ""}}
    gh = GitHub()
    out = github.publish("o/r", "refresh/data-2027.01.0", "v3", record, "run", call=gh)
    assert out["merged"] and gh.did("POST", "/issues")[0][2]["title"] == ISSUE


# ------------------------------------------------------------------ the issue closes itself
def test_the_issue_closes_itself_once_no_new_jump_is_left(monkeypatch, tmp_path):
    """The issue's own last line is "This issue closes itself when the step passes again".
    An issue closes when its step ran and did not fail. As built the step was written down
    only when it failed, so its issue stayed open for good: after a verdict, and after the
    publisher filled in the month."""
    record, _ = _refresh(monkeypatch, tmp_path, {ZARAGOZA: OLD}, {ZARAGOZA: OLD, BALTIMORE: NEW})
    gh = GitHub()
    github.sync_issues("o/r", record, "run", None, "CaydenAuyang", call=gh)
    assert gh.did("POST", "/issues")[0][2]["title"] == ISSUE

    # the month after: Baltimore has a verdict, or the publisher revised the month
    record, _ = _refresh(monkeypatch, tmp_path, {ZARAGOZA: OLD, BALTIMORE: NEW}, {ZARAGOZA: OLD})
    s = _jumps(record)
    assert s is not None and s["outcome"] != "failed", "the step is not in the run's record"
    gh = GitHub(open_titles=[ISSUE])
    done = github.sync_issues("o/r", record, "run", None, "CaydenAuyang", call=gh)
    assert done["closed"] == [100]
    assert gh.did("PATCH", "/issues/100")[0][2] == {"state": "closed"}


def test_a_run_whose_build_failed_leaves_the_issue_open(monkeypatch, tmp_path):
    """No build, no fresh report: the run cannot say the jump is gone."""
    _refresh(monkeypatch, tmp_path, {}, {BALTIMORE: NEW})
    record, _ = _refresh(monkeypatch, tmp_path, {BALTIMORE: NEW}, {}, build="failed")
    assert _jumps(record) is None
    gh = GitHub(open_titles=[ISSUE])
    assert github.sync_issues("o/r", record, "run", None, "CaydenAuyang", call=gh)["closed"] == []


# ------------------------------------------------------------------ what counts as known
def test_a_known_series_whose_publisher_revised_a_figure_is_not_new(monkeypatch, tmp_path):
    """A flag was known by its words, figures and all ("31.8 in 2005, then 21.2 in 2007").
    Publishers revise: the FBI changed 134 of 958 monthly counts in three weeks of December
    2026. One revised figure and a series hidden long before read as raised by this run."""
    _refresh(monkeypatch, tmp_path, {ZARAGOZA: OLD}, {ZARAGOZA: OLD})
    revised = "31.9 in 2005, then 21.2 in 2007"
    record, _ = _refresh(monkeypatch, tmp_path, {ZARAGOZA: OLD}, {ZARAGOZA: revised})
    assert _jumps(record)["outcome"] != "failed", _jumps(record)["log"]


def test_a_known_series_that_was_shown_again_and_is_flagged_again_is_new(monkeypatch, tmp_path):
    """The known list was written once and never again. A series on it that got its verdict
    and was shown would hide again without a word the next time a figure jumped."""
    _refresh(monkeypatch, tmp_path, {ZARAGOZA: OLD}, {ZARAGOZA: OLD})
    record, state = _refresh(monkeypatch, tmp_path, {ZARAGOZA: OLD}, {})  # verdict recorded
    assert _jumps(record)["outcome"] != "failed"
    later = "40 in 2027, then 12 in 2028"
    record, _ = _refresh(monkeypatch, tmp_path, {}, {ZARAGOZA: later})
    s = _jumps(record)
    assert s["outcome"] == "failed" and "zaragoza" in s["log"] and later in s["log"]


def test_every_move_of_a_new_series_is_in_the_log_and_the_summary_counts_series(
    monkeypatch, tmp_path
):
    report = tmp_path / "jumps.json"
    rows = [
        _row(BALTIMORE, "main", NEW),
        _row(BALTIMORE, "main", "359 in 2026-10, then 700 in 2026-11"),
        _row(BALTIMORE, "backup", "2 in 2025, then 9 in 2026"),
    ]
    text = json.dumps({"flags": rows})
    record, _ = _refresh(monkeypatch, tmp_path, {}, text)
    s = _jumps(record)
    assert report.exists() and s["outcome"] == "failed"
    assert all(r["move"] in s["log"] for r in rows)
    assert s["summary"].startswith("2 series")  # the main and the backup are two series
    assert fixes.lookup("jumps", s["summary"] + "\n" + s["log"]).pattern, "no advice of its own"


# ------------------------------------------------------------------ a report that cannot be read
def test_a_stored_report_that_cannot_be_read_does_not_stop_the_months_data(monkeypatch, tmp_path):
    """The stored report is read before the build, to know what was held already. It only
    feeds an issue. Cut short by a bad merge, it stopped the run before its build: no data
    that month at all. Now the run goes on, and says every held series, since it cannot
    tell which are new."""
    for bad in ('{"flags": [{"file": ', "", "[]", '{"flags": [{"holds_back": true}]}'):
        (tmp_path / "refresh.json").unlink(missing_ok=True)
        record, _ = _refresh(monkeypatch, tmp_path, bad, {ZARAGOZA: OLD, BALTIMORE: NEW})
        steps = [s["step"] for s in record["steps"]]
        assert steps[-3:] == ["build", "jumps", "official-check"], (bad, steps)
        s = _jumps(record)
        assert s["outcome"] == "failed" and "zaragoza" in s["log"] and "baltimore" in s["log"]


def test_no_stored_report_at_all_is_nothing_held(monkeypatch, tmp_path):
    record, state = _refresh(monkeypatch, tmp_path, None, {})
    assert _jumps(record)["outcome"] != "failed" and state["jumps_known"] == []


def test_a_fresh_report_that_cannot_be_read_says_so_and_holds_nothing_back(monkeypatch, tmp_path):
    """After a good build the report was written a moment ago. If it still cannot be read,
    "no new jump" would be a guess: the step fails, and the data merges as on any month."""
    record, state = _refresh(monkeypatch, tmp_path, {ZARAGOZA: OLD}, '{"flags": 3}')
    s = _jumps(record)
    assert s["outcome"] == "failed" and "could not be read" in s["summary"]
    assert runner.blocked(record) == []
    assert "zaragoza" in " ".join(state["jumps_known"]), "what was known is kept"


def test_the_stored_report_has_what_the_step_reads():
    """The step reads four fields of each row. If the report's writer renames one, the step
    would find nothing held and stay quiet for good."""
    rows = json.loads(runner.JUMPS.read_text(encoding="utf-8"))["flags"]
    assert rows and all(
        isinstance(r["file"], str)
        and r["role"] in ("main", "backup")
        and isinstance(r["move"], str)
        and isinstance(r["holds_back"], bool)
        for r in rows
    )
    held = runner.held_back()
    assert held, "today's data has series held back (Essen, Lisbon, Phoenix ...)"
    assert all(k.endswith((" (main)", " (backup)")) for k in held)


# ------------------------------------------------------------------ what the issue says
def test_the_issue_says_what_to_do_when_the_jump_is_not_real():
    """As built the advice had one branch: the jump is real, add a verdict. The January
    rehearsal's flag (Baltimore, 676 crimes in September 2026 then 359 in October) is on the
    newest month the FBI has, and the FBI changes its recent months a great deal. The issue
    has to say what happens if nothing is done, and what to do with a wrong figure."""
    f = fixes.lookup("jumps", "1 series held back by a new jump until a verdict is recorded")
    todo = " ".join(f.todo)
    assert "jumps.yml" in todo
    assert "drop" in todo, "what to do with a figure that is wrong"
    assert "closes" in todo and "next run" in todo
    # It says nothing about what else merged: a blocking step can fail in the same run.
    assert "merged" not in f.effect


def test_only_a_count_of_the_report_reaches_the_summary(monkeypatch, tmp_path):
    """The summary goes into a cell of the data pull request's table. The report's words (a
    file name, a move) stay in the log, which the issue shows inside a code block."""
    odd = "official/x|y/[z](https://evil.test).json"
    record, _ = _refresh(monkeypatch, tmp_path, {}, {odd: "1 | 2 <b>3</b> @someone"})
    s = _jumps(record)
    assert s["outcome"] == "failed" and odd in s["log"]
    assert not any(c in s["summary"] for c in "|<>[]@") and "evil" not in s["summary"]
