"""Security pass on pull request 112 (2026-12-30), by a thread that built none of it: what the
change sends, and what it writes where the public can read it.

Pull request 112 puts the answer a key check got into the official step's summary. The
summary is not the log: it goes, unmasked until now, into the run's record (committed to a
public repository), the first line of the issue and a table cell of the data pull request.
For the BLS key that answer is a word of the BLS's own reply, and the BLS's refusals repeat
the key a request came with. The change also adds one request to the Census that carries no
key.
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from och_pipeline.official import keys
from och_pipeline.official.adapters import us, us_census
from och_pipeline.refresh import github, runner

KEY = "0123456789abcdef0123456789abcdef"


def _official(monkeypatch, keys_log: str) -> dict:
    logs = {"keys": (1, keys_log), "fetch": (0, "us: 0 failed download(s)\n")}
    monkeypatch.setattr(runner, "sh", lambda *a: logs[a[-1]])
    monkeypatch.setattr(runner, "snapshot_hashes", lambda: {})
    return runner.run_official()


# ------------------------------------------------------------------ the key check's words
@pytest.mark.parametrize(
    "status_word",
    [
        f"The key:{KEY} is invalid",
        f"REQUEST_NOT_PROCESSED for registration key {KEY}",
        {"key": KEY},
        [KEY],
    ],
)
def test_the_key_check_never_prints_a_key_the_bls_puts_in_its_answer(
    monkeypatch, capsys, status_word
):
    """`official keys` promises never to print a key. What it prints for the BLS is the
    `status` of the BLS's answer, whatever that holds."""
    monkeypatch.setenv("BLS_API_KEY", KEY + "\n")
    monkeypatch.delenv("CENSUS_API_KEY", raising=False)
    monkeypatch.delenv("DATA_GOV_API_KEY", raising=False)
    body = json.dumps({"status": status_word, "message": []}).encode()
    monkeypatch.setattr(
        keys.http, "get", lambda url, **_: SimpleNamespace(status=200, body=body, error=None)
    )
    keys.main()
    out = capsys.readouterr().out
    assert "BLS_API_KEY: REFUSED" in out
    assert KEY not in out and KEY[:12] not in out


def test_what_a_site_said_reaches_the_summary_as_one_short_plain_line(monkeypatch):
    """The summary is put into markdown three times (the issue, the pull request's table and
    its record). Words from outside are kept to one short line of letters, digits and plain
    punctuation: no table cell, link, picture, mention or markup of theirs gets there."""
    said = "x | y](https://evil.test) ![i](https://evil.test/p.png) @CaydenAuyang <b>`#1`" * 80
    res = _official(monkeypatch, f"BLS_API_KEY: REFUSED ({said})\n")
    summary = res["summary"]
    assert summary.startswith("refused keys: BLS_API_KEY (")
    assert len(summary) < 120 and "\n" not in summary
    for mark in "|[]()<>`@!#./:-":
        assert mark not in summary.removeprefix("refused keys: BLS_API_KEY (").rstrip(")"), mark
    record = {"data_version": "2027.01.0", "as_of": "2027-01-03", "steps": [res], "checks": {}}
    shown = github.issue_body(res, record, "https://run", None).split("<details>")[0]
    assert not any(mark in shown for mark in ("](", "![", "@", "<b>", "://evil"))
    cell = github.pr_body(record | {"changes": {"now_hidden": [], "now_shown": []}}, "r", 1, [])
    (row,) = [line for line in cell.splitlines() if line.startswith("| official |")]
    assert row.count("|") == 4


def test_a_secret_in_a_summary_is_masked_like_one_in_a_log(monkeypatch):
    """A log's last lines have always been masked before they are recorded. A summary was
    not, and it now carries words that came back from a site the key was sent to."""
    monkeypatch.setenv("BLS_API_KEY", KEY)
    res = _official(monkeypatch, f"BLS_API_KEY: REFUSED (bad key {KEY})\n")
    assert KEY not in json.dumps(res)
    assert KEY not in runner.step("news", "failed", f"ValueError: key {KEY} refused")["summary"]


# ------------------------------------------------------------------ the new Census request
def test_the_question_whether_a_year_is_out_carries_no_key(monkeypatch):
    """The one request the change adds goes straight to the network, not through the stored
    downloads, so nothing takes a key out of it afterwards. It must not carry one."""
    asked: list[str] = []
    monkeypatch.setenv("CENSUS_API_KEY", KEY)
    monkeypatch.setattr(us_census.snapshot, "fetch", lambda *a, **k: True)
    monkeypatch.setattr(us_census.snapshot, "index", lambda _id: {})
    monkeypatch.setattr(us_census, "uninsured_vars", lambda *_: [])

    def get(url, **kw):
        asked.append(url + repr(kw))
        return SimpleNamespace(status=404, body=b"")

    monkeypatch.setattr(us_census.http, "get", get)
    m = {"city": "las-vegas", "kind": "place", "state": "32", "acs_geo": ("place", "32", "40000")}
    us_census.fetch(us.cfg() | {"acs_first_year": 2025}, [m], 2026, "2027-01-03")
    assert len(asked) == 1 and KEY not in asked[0]
    assert asked[0].startswith("https://api.census.gov/data/2026/acs/acs1")


@pytest.mark.parametrize("stored", [KEY + "\n", "  " + KEY, KEY + "\r\n"])
def test_a_key_stored_with_white_space_is_masked_where_it_shows_trimmed(monkeypatch, stored):
    """The mask looked for a secret exactly as stored. A key saved from a file ends in a line
    break, every request sends it trimmed, and a log line or an answer shows it mid-line:
    there it was not masked."""
    monkeypatch.setenv("CENSUS_API_KEY", stored)
    assert KEY not in runner.tail(f"FAILED us/x.json: 0 InvalidURL ...&key={KEY} more")
    assert KEY not in runner.step("official", "failed", f"refused: {KEY}.")["summary"]


def test_a_dotted_name_in_a_sites_words_cannot_become_a_link(monkeypatch):
    res = _official(monkeypatch, "BLS_API_KEY: REFUSED (see www.evil.test or GH-1 now)\n")
    assert res["summary"] == "refused keys: BLS_API_KEY (see www evil test or GH 1 now)"
