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
import json
from types import SimpleNamespace

import pytest

from och_pipeline.official import check, keys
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


def test_a_key_that_is_only_white_space_is_not_set_and_nothing_is_asked(monkeypatch, capsys):
    """A secret saved from an empty file is a line break. Stripped as the fetch strips it,
    it is no key at all, and no request goes out with an empty one."""
    asked: list[str] = []
    for name in keys.CHECKS:
        monkeypatch.setenv(name, " \n\t")
    monkeypatch.setattr(keys.http, "get", lambda url, **_: asked.append(url))
    assert keys.main() == 1
    assert capsys.readouterr().out.count(": not set") == 3 and not asked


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


# ------------------------------------------------------------------ a revised figure
# "A failed fetch does not stop the merge: old figures stay valid" (REFRESH.md). It did, by
# way of the check: the January rehearsal's FBI downloads all failed, the FBI had revised Las
# Vegas, April 2026, from 510 to 509 since the stored copy, the check drew that value, and the
# data pull request would not merge itself. Pull request 112 mends that month's cause of the
# failed downloads. Any other failed download leaves the same trap: on 2026-12-30 the FBI's
# answers differed from the copies of 2026-12-08 in 134 of 958 monthly counts (seven
# agencies), and five of twelve requests for them were answered 503.
VEGAS = {
    "label": "us_fbi_violent_nv0020100 2026-04",
    "file": "official/x.json",
    "pointer": "/v/0",
    "url": "https://example.test/summarized/agency/NV0020100/V?from=04-2026&to=04-2026",
    "extract": "fbi_violent",
    "family": "fbi",
    "series": "NV0020100",
    "agency": "Las Vegas Metropolitan Police Department",
    "period": "2026-04",
    "snapshots": ["fbi_violent_NV0020100.json"],
}
COPY = {"retrieved_utc": "2026-12-08T00:00:14Z", "status": 200, "sha256": "0" * 64}
FAILED = {"retrieved_utc": "2027-01-03T06:20:00Z", "status": 400, "error": "HTTP 400"}


def _fbi_check(monkeypatch, tmp_path, *, stored: float, source, index: dict, target=VEGAS):
    data = tmp_path / "data"
    (data / "official").mkdir(parents=True, exist_ok=True)
    (data / "official" / "x.json").write_text(json.dumps({"v": [stored]}))
    name = "Las Vegas Metropolitan Police Department Offenses"
    body = json.dumps({"offenses": {"actuals": {name: {"04-2026": source}}}}).encode()
    monkeypatch.setattr(check, "DATA", data)
    monkeypatch.setattr(check, "targets_for", lambda _name: [target])
    monkeypatch.setattr(check.snapshot, "index", lambda _adapter: index)
    monkeypatch.setattr(
        check.http,
        "get",
        lambda url, **_: SimpleNamespace(status=200, body=body, error=None),
    )
    return check.run_one("us", 10, 1)


def test_a_figure_revised_on_a_download_that_failed_is_set_aside_not_failed(monkeypatch, tmp_path):
    index = {"fbi_violent_NV0020100.json": {**COPY, "last_failure": FAILED}}
    res = _fbi_check(monkeypatch, tmp_path, stored=510.0, source=509, index=index)
    assert (res["drawn"], res["matched"]) == (0, 0)
    (b,) = res["behind"]
    assert (b["stored"], b["source"], b["matches"]) == (510.0, 509.0, False)
    assert b["download"] == "fbi_violent_NV0020100.json"
    assert (b["copy_from"], b["failed"]) == ("2026-12-08", "2027-01-03")
    assert res["by_source"]["fbi"]["behind"] == 1


def test_a_figure_that_differs_on_a_download_made_this_run_still_fails(monkeypatch, tmp_path):
    """The copy is this run's, so the difference is the pipeline's reading or a revision
    within minutes: the data pull request waits for a person, as before."""
    index = {"fbi_violent_NV0020100.json": COPY}
    res = _fbi_check(monkeypatch, tmp_path, stored=510.0, source=509, index=index)
    assert (res["drawn"], res["matched"], res["behind"]) == (1, 0, [])


def test_a_figure_that_matches_on_a_download_that_failed_is_an_ordinary_match(
    monkeypatch, tmp_path
):
    index = {"fbi_violent_NV0020100.json": {**COPY, "last_failure": FAILED}}
    res = _fbi_check(monkeypatch, tmp_path, stored=510.0, source=510, index=index)
    assert (res["drawn"], res["matched"], res["behind"]) == (1, 1, [])


def test_a_value_whose_download_is_not_named_fails_as_before(monkeypatch, tmp_path):
    """Sources whose values are not tied to one stored download (the BLS's batches, the
    other adapters) are judged as they were."""
    index = {"fbi_violent_NV0020100.json": {**COPY, "last_failure": FAILED}}
    target = {k: v for k, v in VEGAS.items() if k != "snapshots"}
    res = _fbi_check(monkeypatch, tmp_path, stored=510.0, source=509, index=index, target=target)
    assert (res["drawn"], res["matched"], res["behind"]) == (1, 0, [])


def test_the_check_passes_and_says_so_when_only_set_aside_values_differ(
    monkeypatch, tmp_path, capsys
):
    index = {"fbi_violent_NV0020100.json": {**COPY, "last_failure": FAILED}}
    res = _fbi_check(monkeypatch, tmp_path, stored=510.0, source=509, index=index)
    monkeypatch.setattr(check, "OUT", tmp_path / "checks")
    monkeypatch.setattr(check, "run_one", lambda *_: res)
    assert check.main(["us"]) == 0
    out = capsys.readouterr().out
    assert "fbi: 1 value(s) changed at the source on a download the last fetch could not" in out
    # The run's summary carries it, so "ten values match" is not said of copies a month old.
    monkeypatch.setattr(runner, "sh", lambda *a: (0, out))
    step = runner.run_check()
    assert step["outcome"] == "unchanged"
    assert "fbi (1)" in step["summary"] and "could not download again" in step["summary"]


def test_every_download_the_us_check_names_is_one_the_fetch_stores():
    """The names are written a second time in the check's targets. If a name drifts from the
    one the fetch stores under, the rule above silently stops applying."""
    targets = us.check_targets(check._docs())
    named = [t for t in targets if t["family"] in ("fbi", "acs", "epa")]
    assert named and all(t.get("snapshots") for t in named)
    for t in named:
        for key in t["snapshots"]:
            assert check.snapshot.has(us.ID, key), (t["label"], key)
    assert not any(t.get("snapshots") for t in targets if t["family"] == "bls")


def test_the_issue_for_a_value_that_differs_says_run_again_not_merge_by_hand():
    """The advice was to merge the data pull request by hand if the publisher had revised a
    figure. That fitted the January rehearsal (a revision on a download that failed), which
    the check now sets aside. A value that still differs was downloaded minutes before, and
    merging by hand would publish it unchecked: a second run settles it."""
    f = fixes.lookup("official-check", "us: 39 of 40 match (pool 20505, seed 20270103)")
    assert "Re-run all jobs" in f.todo[0]
    assert "merge the data pull request." not in " ".join(f.todo)


# ------------------------------------------------- the reports the refresh's own tests compare


@pytest.mark.parametrize("report", ["coverage", "stale", "jumps"])
def test_the_refresh_writes_each_official_report_again_after_its_build(monkeypatch, report):
    """Three pipeline tests compare a stored report with one made fresh from the data: the
    coverage table, the late series and the jumps. The refresh is what changes the data, and
    its own test step is blocking, so a report it leaves as it was holds the month's data
    back. The jump report was left: both January rehearsals with the real keys (runs
    52803243438 and 52815762284) failed on it, because fresh FBI figures raised a flag."""
    ran: list[tuple[str, ...]] = []

    def sh(*args):
        ran.append(args)
        return 0, ""

    monkeypatch.setattr(runner, "sh", sh)
    assert runner.run_build()["outcome"] == "updated"
    assert ("official", report) in ran, ran
    assert ran.index(("official", report)) > ran.index(("validate",)), "before the rebuild"

    # a report that cannot be written fails the step, and a failed build step merges nothing
    monkeypatch.setattr(
        runner, "sh", lambda *a: (1, "boom") if a == ("official", report) else (0, "")
    )
    step = runner.run_build()
    assert step["outcome"] == "failed" and f"official {report}" in step["summary"]
