"""Security pass on pull request 98 (2026-12-30), by a thread that built none of it: what the
source check and the fetch write down when a source does not answer.

Both records are committed to a public repository by the monthly refresh: the check's
`runs/official/checks/{adapter}.json` and each adapter's `SNAPSHOTS.json`, and the fetch's
printed lines go into the run's record. Three free keys are sent with the requests (Census and
data.gov in the address, the BLS in the body). Pull request 98 adds a new kind of line to the
first record, so this asks what can end up in either.
"""

from __future__ import annotations

import json

from och_pipeline.official import check, snapshot
from och_pipeline.official import http as ohttp

KEY = "0123456789abcdef0123456789abcdef"


def _pool(target: dict, values: int = 3) -> list[dict]:
    return [
        {
            **target,
            "label": f"value {i}",
            "file": "official/x.json",
            "pointer": f"/v/{i}",
            "url": f"https://example.test/data?get=B25064_001E&for=place:{i}",
        }
        for i in range(values)
    ]


def _run(monkeypatch, tmp_path, target: dict, get) -> dict:
    data = tmp_path / "data"
    (data / "official").mkdir(parents=True, exist_ok=True)
    (data / "official" / "x.json").write_text(json.dumps({"v": [1.0] * 3}))
    monkeypatch.setattr(check, "DATA", data)
    monkeypatch.setattr(check, "targets_for", lambda name: _pool(target))
    monkeypatch.setattr(check.http, "get", get)
    return check.run_one("us", 3, 1)


RENT = {"extract": "acs_rent", "family": "acs", "series": "rent", "period": "2005"}
BLS = {
    "extract": "bls_single",
    "family": "bls",
    "series": "LAUCT350200000000003",
    "period": "2005-01",
    "post": '{"seriesid": ["LAUCT350200000000003"], "startyear": "2005", "endyear": "2005"}',
    "json_key_env": "BLS_API_KEY",
}


def test_a_key_stored_with_a_line_break_does_not_reach_the_checks_record(monkeypatch, tmp_path):
    """A key saved with a line break after it (a secret set from a file) makes an address the
    HTTP library refuses to send, and its error quotes the address, key and all. As built the
    check wrote that error into its record."""
    monkeypatch.setenv("CENSUS_API_KEY", KEY + "\n")
    sent = []

    def get(url, data=None, headers=None):  # what urllib raises, as official/http.py reports it
        sent.append(url)
        said = f"InvalidURL: URL can't contain control characters. {url!r} (found at least '\\n')"
        return ohttp.Response(url, 0, "", b"", 0.0, said)

    res = _run(monkeypatch, tmp_path, {**RENT, "key_env": "CENSUS_API_KEY"}, get)
    assert sent and all(KEY in u for u in sent)  # the key was sent
    assert len(res["unreachable"]) == 3
    assert KEY not in json.dumps(res)
    assert KEY[:8] not in json.dumps(res)


def test_a_key_the_source_repeats_in_an_error_does_not_reach_the_checks_record(
    monkeypatch, tmp_path
):
    """Any error text that holds a key that was sent is written without it, whatever the
    library or the source put around it."""
    monkeypatch.setenv("CENSUS_API_KEY", KEY)

    def get(url, data=None, headers=None):
        return ohttp.Response(url, 0, "", b"", 0.0, f"URLError: could not open {url}")

    res = _run(monkeypatch, tmp_path, {**RENT, "key_env": "CENSUS_API_KEY"}, get)
    assert len(res["unreachable"]) == 3
    assert KEY not in json.dumps(res)


def test_the_bls_repeating_the_key_in_its_refusal_does_not_reach_the_checks_record(
    monkeypatch, tmp_path
):
    """The BLS answers 200 when its daily limit is reached, and the sentence names the
    registration key the request came with. That answer is no answer, and no word of it goes
    into the record."""
    monkeypatch.setenv("BLS_API_KEY", KEY)
    refusal = json.dumps(
        {
            "status": "REQUEST_NOT_PROCESSED",
            "responseTime": 0,
            "message": [
                "Request could not be serviced, as the daily threshold for total number of "
                f"requests allocated to the user with registration key {KEY} has been reached."
            ],
            "Results": {},
        },
        separators=(",", ":"),
    ).encode()
    bodies = []

    def get(url, data=None, headers=None):
        bodies.append(data)
        return ohttp.Response(url, 200, "application/json", refusal, 0.0)

    res = _run(monkeypatch, tmp_path, BLS, get)
    assert bodies and all(KEY.encode() in b for b in bodies)  # the key was sent
    assert res["drawn"] == 0 and len(res["unreachable"]) == 3
    assert res["by_source"]["bls"]["unreachable"]
    assert KEY[:8] not in json.dumps(res)


def test_the_fetch_does_not_write_down_a_key_the_bls_repeats(monkeypatch, tmp_path, capsys):
    """The fetch keeps the first 200 characters of an answer it rejects, in SNAPSHOTS.json and
    in the line it prints (which the run's record keeps). In the BLS's refusal the key starts
    at character 190: as built its first ten characters were written to both."""
    refusal = json.dumps(
        {
            "status": "REQUEST_NOT_PROCESSED",
            "responseTime": 0,
            "message": [
                "Request could not be serviced, as the daily threshold for total number of "
                f"requests allocated to the user with registration key {KEY} has been reached."
            ],
            "Results": {},
        },
        separators=(",", ":"),
    ).encode()
    monkeypatch.setattr(snapshot, "INPUTS", tmp_path)
    monkeypatch.setattr(
        snapshot.http,
        "get",
        lambda url, data=None, **kw: ohttp.Response(url, 200, "application/json", refusal, 0.0),
    )
    ok = snapshot.fetch(
        "us",
        "bls_b00_2000-2009.json",
        "https://example.test/bls",
        data=b'{"seriesid": ["X"]}',
        secret_json={"registrationkey": KEY},
        accept=lambda body: json.loads(body).get("status") == "REQUEST_SUCCEEDED",
    )
    assert ok is False
    written = (tmp_path / "us" / "SNAPSHOTS.json").read_text()
    printed = capsys.readouterr().out
    assert "answer rejected" in written and "daily threshold" in written  # the reason is kept
    for text in (written, printed):
        assert KEY[:6] not in text


def test_what_a_refused_answer_leaves_in_the_fetchs_record_is_short(monkeypatch, tmp_path):
    """A rejected answer leaves at most its first 200 characters, as before."""
    monkeypatch.setattr(snapshot, "INPUTS", tmp_path)
    page = b"<html>" + b"x" * 100_000
    monkeypatch.setattr(
        snapshot.http,
        "get",
        lambda url, data=None, **kw: ohttp.Response(url, 200, "text/html", page, 0.0),
    )
    assert snapshot.fetch("us", "k", "https://example.test/x", accept=lambda b: False) is False
    entry = json.loads((tmp_path / "us" / "SNAPSHOTS.json").read_text())["k"]["last_failure"]
    assert len(entry["error"]) <= len("answer rejected: ") + 200
