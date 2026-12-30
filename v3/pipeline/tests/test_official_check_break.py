"""Break pass on pull request 98 (2026-12-30), by a thread that built none of it: the source
check (`official check`) when a publisher answers 200 with something other than its data.

Pull request 98 made the check treat an answer the adapter cannot read as no answer, after the
Census API answered with a page of HTML. It caught the one error that page raised. Here each
adapter's own reader is handed the other things a publisher sends with a 200: an error page
where a table or an archive should be, an error object, a table of another shape, and an
answer that is in the source's format with the one cell blank. The first three are no answer
(the value is drawn again); the last is the source answering without the value, which the
check's own rule calls a mismatch.
"""

from __future__ import annotations

import io
import json
import zipfile

import pytest

from och_pipeline.official import check
from och_pipeline.official import http as ohttp
from och_pipeline.refresh import runner

HTML = b"""<!DOCTYPE html>
<html>
<head><title>Service temporarily unavailable</title></head>
<body>
<h1>Service temporarily unavailable</h1>
<p>Please try again later, or see our status page.</p>
</body>
</html>
"""
ONE_LINE = b"<html><body><h1>Service temporarily unavailable</h1></body></html>"

NOMIS = {
    "extract": "nomis_single",
    "gss": "E08000025",
    "period_end": "2004-12-31",
    "component": "value",
}
FINGERTIPS = {
    "extract": "fingertips",
    "gss": "E08000025",
    "period_end": "2001-12-31",
    "component": "female",
}
BLS = {"extract": "bls_single", "family": "bls", "series": "LAUCT350200000000003"}
BLS = {**BLS, "period": "2005-01"}
EPA = {"extract": "epa_aqi", "family": "epa", "series": "10740", "period": "2000"}
RENT = {"extract": "acs_rent", "family": "acs", "series": "rent", "period": "2005"}
COMMUTE = {"extract": "acs_commute", "family": "acs", "series": "commute", "period": "2006"}
UNINSURED = {"extract": "acs_uninsured", "family": "acs", "series": "uninsured", "period": "2009"}
FBI = {
    "extract": "fbi_violent",
    "family": "fbi",
    "series": "NM0010100",
    "agency": "Albuquerque Police Department",
    "period": "2015-01",
}
EUROSTAT = {"extract": "eurostat_single"}
WORLDBANK = {"extract": "worldbank_single"}


def _zip(files: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, text in files.items():
            z.writestr(name, text)
    return buf.getvalue()


def _check(monkeypatch, tmp_path, adapter, target, body, values: int = 3, status: int = 200):
    """Run the real check for one adapter over `values` stored values, every request answered
    with `body` (200 unless `status` says otherwise)."""
    data = tmp_path / "data"
    (data / "official").mkdir(parents=True, exist_ok=True)
    (data / "official" / "x.json").write_text(json.dumps({"v": [1.0] * values}))
    pool = [
        {
            **target,
            "label": f"value {i}",
            "file": "official/x.json",
            "pointer": f"/v/{i}",
            "url": f"https://example.test/{i}",
        }
        for i in range(values)
    ]
    monkeypatch.setattr(check, "DATA", data)
    monkeypatch.setattr(check, "targets_for", lambda name: pool)
    monkeypatch.setattr(
        check.http,
        "get",
        lambda url, data=None, headers=None: ohttp.Response(
            url, status, "text/html", body, 0.0, None if status == 200 else f"HTTP {status}"
        ),
    )
    return check.run_one(adapter, values, 1)


def _locked(archive: bytes) -> bytes:
    """The same archive with its one file marked as needing a password."""
    out = bytearray(archive)
    for magic, at in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):  # the flag in both headers
        i = out.index(magic)
        out[i + at] |= 1
    return bytes(out)


# What three sources sent on 2026-12-30, each asked once for something it would not give.
BLS_REFUSED = (
    b'{"status":"REQUEST_NOT_PROCESSED","responseTime":0,"message":["Request could not be '
    b"serviced, as the daily threshold for total number of requests allocated to the user with "
    b'registration key  has been reached."],"Results":{}}'
)
WORLDBANK_NO_ROWS = (
    b'[{"page":0,"pages":0,"per_page":0,"total":0,"sourceid":null,"lastupdated":null},null]'
)
EUROSTAT_NO_ROWS = b'{"version":"2.0","class":"dataset","value":{},"size":[1,1,1,0]}'

# -- an answer that is not in the source's format is no answer ------------------------------------
NOT_THE_FORMAT = [
    ("uk", NOMIS, HTML, "a page where Nomis's table should be"),
    ("uk", FINGERTIPS, HTML, "a page where Fingertips's table should be"),
    ("uk", NOMIS, b"DATE,OBS_VALUE\n2004-12,8.6\n", "a Nomis table without its area column"),
    ("uk", NOMIS, ONE_LINE, "a page of one line where Nomis's table should be"),
    ("uk", FINGERTIPS, ONE_LINE, "a page of one line where Fingertips's table should be"),
    ("uk", NOMIS, b"", "nothing where Nomis's table should be"),
    ("us", EPA, _zip({"a.csv": "moved\n"}), "an EPA table that is one word"),
    ("us", EPA, HTML, "a page where the EPA's archive should be"),
    ("us", EPA, _zip({"readme.txt": "moved"}), "an EPA archive with no table in it"),
    ("us", EPA, _zip({"a.csv": "CBSA,AQI\n10740,61\n"}), "an EPA table of another shape"),
    ("us", EPA, _zip({"a.csv": "x"})[:40], "an EPA archive cut short"),
    ("us", EPA, _locked(_zip({"a.csv": "CBSA Code,Median AQI\n1,2\n"})), "an EPA archive locked"),
    ("us", RENT, b'{"error": "unknown variable"}', "an error object from the Census"),
    ("us", RENT, b"[]", "an empty list from the Census"),
    ("us", RENT, b'[["B25064_001E", "state"]]', "a Census answer with its heading only"),
    ("us", RENT, b'[["NAME", "state"], ["x", "35"]]', "a Census answer without the variable"),
    ("us", FBI, b"[]", "a list where the FBI's object should be"),
    ("us", FBI, b'{"offenses": {"actuals": "none"}}', "an FBI object of another shape"),
    ("us", BLS, b"[]", "a list where the BLS's object should be"),
    (
        "us",
        BLS,
        b'{"status": "REQUEST_SUCCEEDED", "Results": {"series": [{"seriesID": "X"}]}}',
        "a BLS series without its data",
    ),
    ("us", BLS, BLS_REFUSED, "the BLS saying its daily limit is reached"),
    ("eurostat", EUROSTAT, b"[1, 2]", "a list where Eurostat's object should be"),
    ("eurostat", EUROSTAT, b'{"value": [1, 2]}', "Eurostat values as a list"),
    ("worldbank", WORLDBANK, b'[{"page": 1}, {"oops": 1}]', "a World Bank answer of another shape"),
    ("worldbank", WORLDBANK, b'[{"page": 1}, [7]]', "World Bank rows that are not objects"),
    ("us", RENT, b"[" * 100_000, "an answer nested too deep to read"),
    ("uk", NOMIS, b"\xff\xfe\x00\x00not text", "bytes that are not text"),
]


@pytest.mark.parametrize(
    ("adapter", "target", "body"),
    [c[:3] for c in NOT_THE_FORMAT],
    ids=[c[3] for c in NOT_THE_FORMAT],
)
def test_an_answer_that_is_not_the_sources_format_is_no_answer(
    monkeypatch, tmp_path, adapter, target, body
):
    """Pull request 98: "a publisher's error page should never stop the check". As built that
    held for a page that fails as JSON and for nothing else: a page where a table or an
    archive should be, or an object of another shape, still ended the check with a
    traceback."""
    res = _check(monkeypatch, tmp_path, adapter, target, body)
    assert res["drawn"] == 0 and res["values"] == []
    assert len(res["unreachable"]) == 3
    assert all(u["error"].startswith("unreadable answer") for u in res["unreachable"])
    assert all(src["unreachable"] for src in res["by_source"].values())


# -- an answer in the source's format, without the value, is a mismatch ---------------------------
def _nomis(value: str) -> bytes:
    return f"DATE,GEOGRAPHY_CODE,OBS_VALUE\n2004-12,E08000025,{value}\n".encode()


def _fingertips(value: str) -> bytes:
    head = "Area Code,Category,Time period range,Time period,Sex,Value"
    return f"{head}\nE08000025,,1y,2001,Female,{value}\n".encode()


def _bls(value: str) -> bytes:
    row = {"year": "2005", "period": "M01", "value": value}
    doc = {"status": "REQUEST_SUCCEEDED", "Results": {"series": [{"data": [row]}]}}
    return json.dumps(doc).encode()


def _fbi(value) -> bytes:
    actuals = {"Albuquerque Police Department Offenses": {"01-2015": value}}
    return json.dumps({"offenses": {"actuals": actuals}}).encode()


WITHOUT_THE_VALUE = [
    ("uk", NOMIS, _nomis(""), "Nomis, the cell blank"),
    ("uk", NOMIS, _nomis("-"), "Nomis, a dash"),
    ("uk", FINGERTIPS, _fingertips(""), "Fingertips, the cell blank"),
    ("us", BLS, _bls("-"), "BLS, a dash (a month it did not publish)"),
    ("us", BLS, _bls(""), "BLS, the value blank"),
    ("us", RENT, b'[["B25064_001E", "state"], [null, "35"]]', "Census, a null"),
    (
        "us",
        COMMUTE,
        b'[["B08013_001E", "B08303_001E", "state"], ["100", "0", "35"]]',
        "Census, nobody commuting to divide by",
    ),
    (
        "us",
        COMMUTE,
        b'[["B08013_001E", "B08303_001E", "state"], ["100", null, "35"]]',
        "Census, one of two cells null",
    ),
    (
        "us",
        UNINSURED,
        b'[["B27001_001E", "B27001_005E", "state"], ["0", "0", "35"]]',
        "Census, a total of nobody",
    ),
    ("us", FBI, _fbi("n/a"), "FBI, words where the count should be"),
    ("us", EPA, _zip({"a.csv": "CBSA Code,Median AQI\n10740,\n"}), "EPA, the cell blank"),
    ("worldbank", WORLDBANK, WORLDBANK_NO_ROWS, "World Bank, no rows for the year"),
    ("eurostat", EUROSTAT, EUROSTAT_NO_ROWS, "Eurostat, no rows for the year"),
    ("eurostat", EUROSTAT, b'{"value": {"0": null}}', "Eurostat, a null"),
    ("eurostat", EUROSTAT, b'{"value": {"0": ":"}}', "Eurostat, its mark for not available"),
    ("worldbank", WORLDBANK, b'[{"page": 1}, [{"value": ""}]]', "World Bank, the value blank"),
    ("worldbank", WORLDBANK, b'[{"page": 1}, [{"value": "NaN"}]]', "World Bank, not a number"),
]


@pytest.mark.parametrize(
    ("adapter", "target", "body"),
    [c[:3] for c in WITHOUT_THE_VALUE],
    ids=[c[3] for c in WITHOUT_THE_VALUE],
)
def test_a_source_that_answers_without_the_value_is_a_mismatch_not_a_redraw(
    monkeypatch, tmp_path, adapter, target, body
):
    """The check's rule: "A mismatch is only a value the source answered differently, or a
    value the source answered without." An answer in the source's own format whose one cell
    is blank, a dash or a null is the source answering without the value: the site shows a
    figure the publisher no longer gives. Before pull request 98 that ended the check with a
    traceback, which at least failed the step. As built it was "unreadable", drawn again and
    passed in silence."""
    res = _check(monkeypatch, tmp_path, adapter, target, body)
    assert res["unreachable"] == []
    assert res["drawn"] == 3 and res["matched"] == 0
    assert all(v["source"] is None and v["matches"] is False for v in res["values"])


def test_a_value_the_source_still_gives_matches_as_before(monkeypatch, tmp_path):
    """The other side of the two tests above: each reader still reads its own format."""
    cases = [
        ("uk", NOMIS, _nomis("1.0")),
        ("uk", FINGERTIPS, _fingertips("1.0")),
        ("us", BLS, _bls("1.0")),
        ("us", RENT, b'[["B25064_001E", "state"], ["1", "35"]]'),
        ("us", COMMUTE, b'[["B08013_001E", "B08303_001E", "state"], ["50", "50", "35"]]'),
        ("us", UNINSURED, b'[["B27001_001E", "B27001_005E", "state"], ["100", "1", "35"]]'),
        ("us", FBI, _fbi(1)),
        ("us", EPA, _zip({"a.csv": "CBSA Code,Median AQI\n10740,1\n"})),
        ("eurostat", EUROSTAT, b'{"value": {"0": 1.0}}'),
        ("worldbank", WORLDBANK, b'[{"page": 1}, [{"value": 1.0}]]'),
    ]
    for adapter, target, body in cases:
        res = _check(monkeypatch, tmp_path, adapter, target, body)
        assert (res["drawn"], res["matched"], res["unreachable"]) == (3, 3, []), (adapter, target)


@pytest.mark.parametrize("status", [401, 403])
def test_a_request_the_source_refuses_is_no_answer(monkeypatch, tmp_path, status):
    """A request refused for want of a key, or by a wall in front of the source, says nothing
    about the value. As built it was a mismatch: with one free key missing or lapsed, the
    refresh said "values no longer match the publishers"."""
    body = b'{"error": {"code": "API_KEY_MISSING", "message": "An API key was not provided."}}'
    res = _check(monkeypatch, tmp_path, "us", FBI, body, status=status)
    assert res["drawn"] == 0 and res["values"] == []
    assert [u["error"] for u in res["unreachable"]] == [f"HTTP {status}"] * 3
    assert res["by_source"]["fbi"]["unreachable"]


@pytest.mark.parametrize("status", [204, 400, 404])
def test_a_source_that_says_it_has_no_such_thing_is_still_a_mismatch(monkeypatch, tmp_path, status):
    """The other side: no content, no such file and no such variable are the source's answer,
    and the site shows a figure for it."""
    res = _check(monkeypatch, tmp_path, "us", RENT, b"", status=status)
    assert res["unreachable"] == []
    assert res["drawn"] == 3 and res["matched"] == 0


def test_the_us_readers_read_the_real_answers_stored_for_the_build():
    """The cloud session has no keys, so the rehearsal of 3 January could not ask the Census,
    the BLS or the FBI, and this pass changed all three readers. Their real answers are stored
    for the build in the same formats. Each reader is run here on those bytes, cut down to
    what one check request returns, and has to give the number in the cell."""
    from och_pipeline.official import snapshot
    from och_pipeline.official.adapters import us

    idx = snapshot.index("us")
    stored = [k for k in sorted(idx) if snapshot.has("us", k)]
    read = {"bls": 0, "bls_dash": 0, "rent": 0, "commute": 0, "uninsured": 0, "fbi": 0}

    for key in [k for k in stored if k.startswith("bls_")][:4]:
        doc = json.loads(snapshot.read("us", key))
        for s in doc["Results"]["series"][:5]:
            one = json.dumps({**doc, "Results": {"series": [s]}}).encode()
            months = [d for d in s["data"] if d["period"][1:] in {f"{m:02d}" for m in range(1, 13)}]
            for d in months[:6]:
                got = us.extract("bls_single", one, {"period": f"{d['year']}-{d['period'][1:]}"})
                if d["value"] in ("-", ""):  # a month the BLS did not publish
                    assert got is None, (key, s["seriesID"], d)
                    read["bls_dash"] += 1
                else:
                    assert got == float(d["value"]), (key, s["seriesID"], d)
                    read["bls"] += 1

    def census(head, row, names):  # what a request for `names` alone would have returned
        cells = dict(zip(head, row, strict=True))
        tail = [h for h in head if h in ("state", "place", "county")]
        return json.dumps(
            [[*names, *tail], [*(cells[n] for n in names), *(cells[t] for t in tail)]]
        )

    for key in [k for k in stored if k.startswith("acs_") and "_labels" not in k][::40]:
        head, *rows = json.loads(snapshot.read("us", key))
        for row in rows[:2]:
            c = dict(zip(head, row, strict=True))
            if c.get("B25064_001E") is not None:
                body = census(head, row, ["B25064_001E"]).encode()
                assert us.extract("acs_rent", body, {}) == float(c["B25064_001E"]), key
                read["rent"] += 1
            if "B08013_001E" in c and c["B08013_001E"] is not None and float(c["B08303_001E"]):
                body = census(head, row, ["B08013_001E", "B08303_001E"]).encode()
                want = round(float(c["B08013_001E"]) / float(c["B08303_001E"]), 2)
                assert us.extract("acs_commute", body, {}) == want, key
                read["commute"] += 1
            parts = [h for h in head if h.startswith("B27001_") and h != "B27001_001E"]
            if parts and all(c[h] is not None for h in [*parts, "B27001_001E"]):
                body = census(head, row, [*parts, "B27001_001E"]).encode()
                want = round(100 * sum(float(c[h]) for h in parts) / float(c["B27001_001E"]), 2)
                assert us.extract("acs_uninsured", body, {}) == want, key
                read["uninsured"] += 1

    for key in [k for k in stored if k.startswith("fbi_violent_")][:6]:
        body = snapshot.read("us", key)
        actuals = json.loads(body)["offenses"]["actuals"]
        name = next(n for n in actuals if n.endswith(" Offenses"))
        for mm, count in list(actuals[name].items())[:6]:
            target = {"agency": name.removesuffix(" Offenses"), "period": f"{mm[3:]}-{mm[:2]}"}
            got = us.extract("fbi_violent", body, target)
            assert got == (None if count is None else float(count)), (key, mm)
            read["fbi"] += 1

    # Every kind was read at least once, so the test cannot pass on an empty folder.
    assert all(read[k] for k in ("bls", "rent", "commute", "uninsured", "fbi")), read


def test_one_unreadable_answer_does_not_hide_a_mismatch_in_the_next(monkeypatch, tmp_path):
    """Unreadable answers are drawn again, and the values after them are still checked: a
    source that sends a page for some requests and a different number for the rest fails."""
    data = tmp_path / "data"
    (data / "official").mkdir(parents=True)
    (data / "official" / "x.json").write_text(json.dumps({"v": [1.0] * 12}))
    pool = [
        {
            **NOMIS,
            "label": f"value {i}",
            "file": "official/x.json",
            "pointer": f"/v/{i}",
            "url": f"https://example.test/{i}",
        }
        for i in range(12)
    ]

    def get(url, data=None, headers=None):
        i = int(url.rsplit("/", 1)[1])
        return ohttp.Response(url, 200, "text/html", HTML if i % 2 else _nomis("2.0"), 0.0)

    monkeypatch.setattr(check, "DATA", data)
    monkeypatch.setattr(check, "targets_for", lambda name: pool)
    monkeypatch.setattr(check.http, "get", get)
    res = check.run_one("uk", 4, 1)
    assert res["drawn"] == 4 and res["matched"] == 0
    assert res["unreachable"] and all("unreadable" in u["error"] for u in res["unreachable"])


def test_what_an_unreadable_answer_leaves_in_the_record_is_short(monkeypatch, tmp_path):
    """The record of a check is committed to a public repository. An answer that cannot be
    read leaves the kind of error and a few words in it, not the answer."""
    page = b"<html>\n" + b"key=SECRET-KEY-0123456789,\n" * 4000 + b"</html>\n"
    for adapter, target, body in [
        ("uk", NOMIS, page),
        ("us", RENT, page),
        ("us", BLS, b'{"Results": {"series": [{"data": [{"key=SECRET-KEY-0123456789": 1}]}]}}'),
        ("us", EPA, _zip({"a.csv": "key=SECRET-KEY-0123456789,Median AQI\n1,2\n"})),
    ]:
        res = _check(monkeypatch, tmp_path, adapter, target, body)
        assert len(res["unreachable"]) == 3, (adapter, target)
        assert "SECRET-KEY" not in json.dumps(res), (adapter, target)
        assert all(len(u["error"]) < 200 for u in res["unreachable"])


# -- what the run says about a source it could not read -------------------------------------------
def test_the_run_does_not_say_ten_values_match_for_a_source_it_could_not_read(monkeypatch):
    """The refresh's record and its pull request say, for a check that passed, "ten random
    values per source match". With answers that cannot be read counted as no answer, a source
    can pass without one value read. The summary then has to say so."""
    log = (
        "us: 30 of 30 match (pool 20450, seed 20270103)\n"
        "  acs: 0 of 0 (pool 9000)\n"
        "  bls: 10 of 10 (pool 9000)\n"
        "  acs: source did not answer; checked 0 values, not failed\n"
        "  30 request(s) unanswered, replaced by the next draw\n"
        "uk: 10 of 10 match (pool 1630, seed 20270103)\n"
    )
    monkeypatch.setattr(runner, "sh", lambda *a: (0, log))
    s = runner.run_check()
    assert s["outcome"] != "failed"
    assert "ten random values per source match" not in s["summary"]
    assert "acs" in s["summary"]


def test_a_check_that_stopped_is_not_reported_as_values_that_changed(monkeypatch):
    """A check that ends in an error has compared nothing it did not print. The rehearsal of
    3 January recorded exactly that as "values no longer match the publishers", and the issue
    the refresh opens would have told Cayden a publisher revised its figures."""
    from och_pipeline.refresh import fixes

    log = (
        "worldbank: 10 of 10 match (pool 26607, seed 20270103)\n"
        "Traceback (most recent call last):\n"
        '  File "check.py", line 143, in _check_one\n'
        "json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)\n"
    )
    monkeypatch.setattr(runner, "sh", lambda *a: (1, log))
    s = runner.run_check()
    assert s["outcome"] == "failed"
    assert "no longer match" not in s["summary"]
    fix = fixes.lookup(s["step"], s["summary"] + "\n" + s["log"])
    assert "no longer match" not in fix.broke and "stopped" in fix.broke
    assert fix.claude


def test_values_that_changed_are_still_reported_as_that(monkeypatch):
    from och_pipeline.refresh import fixes

    log = "worldbank: 10 of 10 match (pool 26607, seed 1)\nus: 38 of 40 match (pool 9, seed 1)\n"
    monkeypatch.setattr(runner, "sh", lambda *a: (1, log))
    s = runner.run_check()
    assert (s["outcome"], s["summary"]) == ("failed", "values no longer match the publishers")
    assert "no longer match" in fixes.lookup(s["step"], s["summary"] + "\n" + s["log"]).broke


def test_the_run_still_says_so_when_every_source_was_read(monkeypatch):
    log = "us: 40 of 40 match (pool 20450, seed 1)\nuk: 10 of 10 match (pool 1630, seed 1)\n"
    monkeypatch.setattr(runner, "sh", lambda *a: (0, log))
    s = runner.run_check()
    assert s["outcome"] == "unchanged"
    assert s["summary"] == "ten random values per source match"
