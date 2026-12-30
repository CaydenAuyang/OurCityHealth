"""Break pass on pull request 112 (2026-12-30), by a thread that built none of it: what the
United States fetch asks the FBI and the Census for around the turn of a month and a year, and
what it takes a 404 to mean.

Pull request 112 makes the fetch ask the FBI only up to the month before the run, and skip the
newest American Community Survey year while the Census says it does not exist. Asked of the
live sources on 2026-12-30: the FBI answers 400 to an end month after the current one and 200
to the current one; the Census answers 404 for every address under a year it has not
published, and the same 404 for a table that is missing from a year it has published.
"""

from __future__ import annotations

import datetime as dt
from types import SimpleNamespace

import pytest

from och_pipeline.official import keys
from och_pipeline.official.adapters import us, us_census, us_fbi
from och_pipeline.refresh import fixes, runner

LAS_VEGAS = {
    "city": "las-vegas",
    "kind": "place",
    "state": "32",
    "acs_geo": ("place", "32", "40000"),
}


# ------------------------------------------------------------------ the FBI's end month
def test_fbi_end_month_is_the_one_before_the_run_on_every_day_of_three_years(monkeypatch):
    """Every day from 2026 to 2028, the first and last of each month and 29 February among
    them: the end month is the month before the run's, never the run's own or a later one."""
    asked: list[str] = []
    monkeypatch.setenv("DATA_GOV_API_KEY", "k")
    monkeypatch.setattr(
        us_fbi.snapshot, "fetch", lambda _id, _name, url, **_: asked.append(url) or True
    )
    monkeypatch.setattr(us_fbi, "agency_for", lambda *_: {"ori": "NV0020100"})
    match = {"city": "las-vegas", "kind": "place", "state": "NV"}
    day = dt.date(2026, 1, 1)
    while day <= dt.date(2028, 12, 31):
        asked.clear()
        assert us_fbi.fetch(us.cfg(), [match], day.isoformat()) == 0
        (url,) = [u for u in asked if "/summarized/" in u]
        before = (day.replace(day=1) - dt.timedelta(days=1)).strftime("%m-%Y")
        assert url.endswith(f"?from=01-2015&to={before}"), (day, url)
        day += dt.timedelta(days=1)


# ------------------------------------------------------------------ the newest ACS year
def _census(monkeypatch, answers: dict[str, int], held: tuple[str, ...] = ()) -> list[str]:
    """Run nothing yet: stub the network. `answers` maps the end of an address to the status
    the Census gives it (the longest match wins; 200 otherwise). Returns the list that the
    data requests are added to."""
    asked: list[str] = []

    def status(url: str) -> int:
        fits = [k for k in answers if url.split("?")[0].endswith(k)]
        return answers[max(fits, key=len)] if fits else 200

    def fetch(_id, _name, url, **_):
        asked.append(url)
        return status(url) == 200

    monkeypatch.setenv("CENSUS_API_KEY", "k")
    monkeypatch.setattr(us_census.snapshot, "fetch", fetch)
    monkeypatch.setattr(us_census.snapshot, "index", lambda _id: dict.fromkeys(held, {}))
    monkeypatch.setattr(us_census.snapshot, "has", lambda _id, key: key in held)
    monkeypatch.setattr(us_census, "uninsured_vars", lambda *_: [])
    monkeypatch.setattr(
        us_census.http, "get", lambda url, **_: SimpleNamespace(status=status(url), body=b"")
    )
    return asked


CFG = us.cfg() | {"acs_first_year": 2025}
NOT_OUT = {"/2026/acs/acs1": 404, "/2026/acs/acs1/groups/B27001.json": 404}


def test_a_year_the_census_has_not_published_is_skipped_until_it_is_due(monkeypatch):
    """January to September: the year before the run is not out, and that is no failure."""
    for as_of in ("2027-01-03", "2027-01-28", "2027-06-03", "2027-09-03", "2027-09-30"):
        asked = _census(monkeypatch, NOT_OUT)
        assert us_census.fetch(CFG, [LAS_VEGAS], 2026, as_of) == 0, as_of
        assert asked and all("/2025/" in u for u in asked), as_of


def test_a_year_published_early_is_downloaded_the_month_it_appears(monkeypatch):
    asked = _census(monkeypatch, {})
    assert us_census.fetch(CFG, [LAS_VEGAS], 2026, "2027-06-03") == 0
    assert any("/2026/" in u for u in asked)


def test_a_table_missing_from_a_published_year_is_not_taken_for_an_unpublished_year(monkeypatch):
    """The Census answers 404 for a table it has dropped from a year exactly as it does for a
    year it has not published. Asking about the table, the fetch took a published year whose
    insurance table had gone for a year not out yet, and skipped its rent and travel time as
    well, with no failed download to say so. The year is out when the year's own address
    answers."""
    asked = _census(monkeypatch, {"/2026/acs/acs1/groups/B27001.json": 404})
    fails = us_census.fetch(CFG, [LAS_VEGAS], 2026, "2027-10-03")
    assert any("/2026/" in u for u in asked), "the published year was never asked for"
    assert fails >= 1


def test_a_year_already_held_that_now_answers_404_is_a_failure(monkeypatch):
    """A year can only be "not published yet" if it has never been downloaded. One that was
    downloaded last month and answers 404 this month has been moved or withdrawn."""
    held = ("acs_2026_place_32.json", "acs_2026_B27001_labels.json")
    asked = _census(monkeypatch, NOT_OUT, held)
    fails = us_census.fetch(CFG, [LAS_VEGAS], 2026, "2027-11-03")
    assert fails >= 1 and any("/2026/" in u for u in asked)


def test_a_year_still_missing_after_the_month_it_is_due_is_a_failure(monkeypatch):
    """A year's estimates are due nine months after it ends (`acs_release_lag_months`), which
    is the day the stale rule expects them by. Past that day a 404 is a late or moved source:
    the figures that wait on it hide a month later, so the run says so and does not go on
    calling it "not published yet" until January."""
    for as_of in ("2027-10-01", "2027-10-03", "2027-12-03"):
        asked = _census(monkeypatch, NOT_OUT)
        fails = us_census.fetch(CFG, [LAS_VEGAS], 2026, as_of)
        assert fails >= 1 and any("/2026/" in u for u in asked), as_of


def test_an_older_year_that_answers_404_is_a_failure_in_any_month(monkeypatch):
    for as_of in ("2027-01-03", "2027-06-03"):
        _census(monkeypatch, {"/2025/acs/acs1": 404, **NOT_OUT})
        assert us_census.fetch(CFG, [LAS_VEGAS], 2026, as_of) >= 1, as_of


@pytest.mark.parametrize("status", [0, 200, 403, 429, 500, 503])
def test_only_a_404_says_a_year_is_not_published(monkeypatch, status):
    """A Census that is down, busy or refusing has not said the year does not exist."""
    asked = _census(monkeypatch, {"/2026/acs/acs1": status})
    us_census.fetch(CFG, [LAS_VEGAS], 2026, "2027-01-03")
    assert any("/2026/" in u for u in asked)


# ------------------------------------------------------------------ a refused key, reported
def _official(monkeypatch, keys_log: str, fetch_log: str = "us: 0 failed download(s)\n") -> dict:
    logs = {"keys": (1, keys_log), "fetch": (0, fetch_log)}
    monkeypatch.setattr(runner, "sh", lambda *a: logs[a[-1]])
    monkeypatch.setattr(runner, "snapshot_hashes", lambda: {})
    return runner.run_official()


@pytest.mark.parametrize(
    "line",
    [
        "CENSUS_API_KEY: REFUSED",
        "CENSUS_API_KEY: REFUSED (HTTP 403) ",
        "CENSUS_API_KEY: REFUSED (first line\nsecond line)",
    ],
)
def test_a_refused_key_is_reported_however_its_line_ends(monkeypatch, line):
    """The step fails on a refused key only through this pattern (the key check's exit code is
    not read). Asking for a bracketed answer at the end of the line, pull request 112 dropped
    a refused key whose line did not end that way, and the step said "fetched every source"."""
    res = _official(monkeypatch, f"BLS_API_KEY: works (REQUEST_SUCCEEDED)\n{line}\n")
    assert res["outcome"] == "failed"
    assert "refused keys: CENSUS_API_KEY" in res["summary"]
    assert "BLS_API_KEY" not in res["summary"]


def test_a_key_check_that_stops_with_an_error_fails_the_step(monkeypatch):
    """The key check is one program for three keys: if it stops at the first, the other two
    are never tried, and no line says REFUSED. The step went on to say every source was
    fetched."""
    log = "Traceback (most recent call last):\n  ...\nAttributeError: 'list' object has no ...\n"
    res = _official(monkeypatch, log)
    assert res["outcome"] == "failed"
    assert "key check stopped with an error" in res["summary"]


def test_the_issue_for_a_refused_key_says_how_to_replace_it_when_the_log_is_long(monkeypatch):
    """A key that is refused fails every download that needs it, and the issue keeps only the
    log's last 60 lines: the key check's line is cut off exactly when a key is the cause, and
    the issue says "usually nothing" (as the January rehearsal's issue 109 did). The summary
    names the key, so the advice is found from it."""
    fetch_log = "".join(f"  FAILED us/fbi_{i}.json: 403 HTTP 403 u\n" for i in range(80))
    fetch_log += "us: 80 failed download(s)\n"
    res = _official(monkeypatch, "DATA_GOV_API_KEY: REFUSED (HTTP 403)\n", fetch_log)
    assert "DATA_GOV_API_KEY: REFUSED" not in res["log"]  # cut off, as in the rehearsal
    f = fixes.lookup("official", res["summary"] + "\n" + res["log"])
    assert "DATA_GOV_API_KEY" in f.broke and "api.data.gov/signup" in f.todo[0]


# ------------------------------------------------------------------ a key check with no answer
def _key_check(monkeypatch, capsys, answer) -> tuple[int, str]:
    """Run the key check with every site giving `answer` (a function of the address)."""
    for name in keys.CHECKS:
        monkeypatch.setenv(name, "0123456789abcdef")
    monkeypatch.setattr(keys.http, "get", lambda url, **_: answer(url))
    code = keys.main()
    return code, capsys.readouterr().out


def _response(status: int, body: bytes = b"") -> SimpleNamespace:
    return SimpleNamespace(status=status, body=body, error=None)


@pytest.mark.parametrize("status", [0, 429, 500, 502, 503, 504])
def test_a_site_that_does_not_answer_the_key_check_has_not_refused_the_key(
    monkeypatch, capsys, status
):
    """A time-out, a busy site or a server error says nothing about the key. The January
    rehearsal's key check called the data.gov key REFUSED, and minutes later the same key
    downloaded every state's agency list. Called refused, such a key opens an issue that says
    to make a new one."""
    code, out = _key_check(monkeypatch, capsys, lambda _url: _response(status))
    assert "REFUSED" not in out
    assert out.count(f"NO ANSWER (HTTP {status})") == 3
    assert code == 1  # the keys were not proved, so the key check alone still says so


@pytest.mark.parametrize("status", [400, 401, 403])
def test_a_site_that_answers_no_has_refused_the_key(monkeypatch, capsys, status):
    code, out = _key_check(monkeypatch, capsys, lambda _url: _response(status, b"{}"))
    assert out.count("REFUSED") == 3 and code == 1


def test_a_key_check_with_no_answer_does_not_fail_a_run_that_downloaded_everything(monkeypatch):
    res = _official(monkeypatch, "DATA_GOV_API_KEY: NO ANSWER (HTTP 503)\n")
    assert res["outcome"] != "failed"
    assert "DATA_GOV_API_KEY (HTTP 503)" in res["summary"]
    # With failed downloads the step fails on those, and still says the key was not tried.
    res = _official(
        monkeypatch, "DATA_GOV_API_KEY: NO ANSWER (HTTP 503)\n", "us: 2 failed download(s)\n"
    )
    assert res["outcome"] == "failed" and "refused" not in res["summary"]
    assert "2 failed download(s)" in res["summary"]
    assert "DATA_GOV_API_KEY (HTTP 503)" in res["summary"]
    f = fixes.lookup("official", res["summary"] + "\n" + res["log"])
    assert "new free key" not in " ".join(f.todo)


@pytest.mark.parametrize("body", [b"[]", b"null", b'"busy"', b"7", b'{"status": null}'])
def test_a_bls_answer_of_another_shape_is_a_refusal_and_the_other_keys_are_still_checked(
    monkeypatch, capsys, body
):
    """The BLS answering JSON that is not its usual object stopped the key check with an
    error at the first key, before the Census and data.gov keys were tried."""

    def answer(url):
        return _response(200, body if "bls.gov" in url else b"[]")

    code, out = _key_check(monkeypatch, capsys, answer)
    assert "BLS_API_KEY: REFUSED" in out
    assert "CENSUS_API_KEY: works" in out and "DATA_GOV_API_KEY: works" in out
    assert code == 1
