"""Break pass on the live sources for the study cities (pull request 102).

What a publisher can send that is not its file: an error page, nothing, an error message, half
a file, a file whose layout moved. Each arrives with status 200, so the download itself "works".
The stored answer a series was built from must survive it, the fetch must count a failure and
say why, and the series must read exactly as before. A real update must still get through.

The tests run the real fetchers on a scratch copy of the stored answers, with the network
replaced by what each test says the publisher sent.
"""

import gzip
import json
import shutil

import pytest

from och_pipeline.official import http, snapshot, study_live, study_refetch

ID = study_refetch.ID
REAL = snapshot.INPUTS
CFG = study_refetch.cfg()
SERIES = CFG["series"]

ERROR_PAGE = (
    b"<!DOCTYPE html><html><head><title>Service unavailable</title></head>"
    b"<body><h1>We are carrying out maintenance</h1></body></html>"
)
ERROR_JSON = b'{"error":true,"message":"Internal error","code":"internal"}'
NOT_THE_FILE = {"an error page": ERROR_PAGE, "nothing": b"", "an error message": ERROR_JSON}

# One series for each kind of publisher the pull request added.
ONE_OF_EACH = {
    "fred": "nyc_cost_of_living_main",
    "socrata": "nyc_safety_main",
    "ons_series": "london_cost_of_living_main",
    "ons_dataset": "london_housing_main",
    "lds_latest": "london_safety_main",
    "govuk_ta": "london_housing_backup",
    "govuk_prc": "london_safety_backup",
    "csd": "hk_cost_of_living_main",
    "chp_notifiable": "hk_health_backup",
    "hko_vhot": "hk_environment_backup",
    "td_csv": "hk_transport_main",
    "rvd_csv": "hk_housing_main",
    "ha_sop": "hk_health_main",
    "epa_airdata": "nyc_environment_backup",
}


def test_every_kind_of_live_source_is_broken_here():
    assert set(ONE_OF_EACH) == set(study_live.KINDS)
    assert all(SERIES[sid]["kind"] == kind for kind, sid in ONE_OF_EACH.items())


def _forget():
    for f in (snapshot.read, study_refetch.values, study_refetch.active):
        f.cache_clear()


@pytest.fixture
def store(tmp_path, monkeypatch):
    """A scratch store holding the stored answers of the series a test names, the config cut
    down to those series, and a network that sends what the test says."""

    class Store:
        sent = None  # url -> bytes | None (None: the stored answer, where it is stored whole)
        asked: list[str]
        headers: list[dict]  # the headers each request added to the project's own

        def hold(self, *series_ids, empty=False):
            folder = tmp_path / ID
            folder.mkdir(exist_ok=True)
            real = json.loads((REAL / ID / "SNAPSHOTS.json").read_text(encoding="utf-8"))
            idx = {}
            for sid in series_ids:
                for k, e in real.items():
                    if not empty and k.startswith(study_refetch._prefix(sid, SERIES[sid])):
                        idx[k] = e
                        if "sha256" in e:  # an entry can hold only a failed download's note
                            shutil.copy(REAL / ID / f"{k}.gz", folder / f"{k}.gz")
            (folder / "SNAPSHOTS.json").write_text(json.dumps(idx, indent=1), encoding="utf-8")
            self.real = real
            monkeypatch.setattr(
                study_refetch,
                "cfg",
                lambda: {**CFG, "series": {s: SERIES[s] for s in series_ids}},
            )
            _forget()

        def state(self):
            folder = tmp_path / ID
            idx = json.loads((folder / "SNAPSHOTS.json").read_text(encoding="utf-8"))
            return {
                k: (e.get("sha256"), e.get("retrieved_utc"), (folder / f"{k}.gz").read_bytes())
                for k, e in idx.items()
                if "sha256" in e
            }

        def index(self):
            return json.loads((tmp_path / ID / "SNAPSHOTS.json").read_text(encoding="utf-8"))

        def stored(self, key) -> bytes:
            return gzip.decompress((REAL / ID / f"{key}.gz").read_bytes())

        def url(self, key) -> str:
            return self.real[key]["url"]

        def read(self, sid):
            _forget()
            return study_refetch.values(sid), study_refetch.active(sid)

        def fetch(self) -> int:
            _forget()
            return study_refetch.fetch()

    s = Store()
    s.asked = []
    s.headers = []
    by_url = {}

    def get(url, **kw):
        s.asked.append(url)
        s.headers.append(kw.get("headers") or {})
        if not by_url:
            by_url.update({e["url"]: k for k, e in s.real.items() if "url" in e})
        body = s.sent(url) if callable(s.sent) else s.sent
        if body is None:  # the answer the repository holds, where it holds the whole download
            key = by_url.get(url)
            if key is None or "download_bytes" in s.real[key]:
                return http.Response(url, 0, "", b"", 0.0, "not reachable in this test")
            body = s.stored(key)
        return http.Response(url, 200, "", body, 0.0)

    monkeypatch.setattr(snapshot, "INPUTS", tmp_path)
    monkeypatch.setattr(http, "get", get)
    monkeypatch.setattr(http.time, "sleep", lambda s: None)
    yield s
    _forget()  # nothing read from the scratch store may be remembered by a later test


LIVE = sorted(sid for sid, spec in SERIES.items() if spec["kind"] in study_live.KINDS)
# The series that had a live copy before the pull request are fetched under the same rule.
EARLIER = ["nyc_economy_main", "hk_safety_main", "hk_education_main"]


@pytest.mark.parametrize("what", NOT_THE_FILE)
@pytest.mark.parametrize("sid", LIVE + EARLIER)
def test_an_answer_that_is_not_the_file_keeps_what_was_stored(store, sid, what):
    store.hold(sid)
    before, read_before = store.state(), store.read(sid)
    assert read_before[0] and read_before[1], "the stored copy is in use before the bad answer"

    store.sent = NOT_THE_FILE[what]
    fails = store.fetch()

    assert fails >= 1, "a publisher that did not send its file is a failed download"
    assert store.state() == before, "every stored answer is the one held before, byte for byte"
    assert store.read(sid) == read_before, "the series reads as it did"
    assert any("last_failure" in e for e in store.index().values()), "and the index says so"


@pytest.mark.parametrize(
    "sid, key",
    [
        ("nyc_cost_of_living_main", "nyc_cost_of_living_main.csv"),  # FRED, oldest month first
        ("london_cost_of_living_main", "london_cost_of_living_main.csv"),  # ONS generator
        ("hk_transport_main", "hk_transport_main.csv"),  # Transport Department
        ("hk_housing_main", "hk_housing_main.csv"),  # Rating and Valuation Department
    ],
)
def test_half_a_file_is_not_taken_for_the_file(store, sid, key):
    """A file that stops halfway still reads: its first months are all there and all equal the
    study's. It must not replace the whole file."""
    store.hold(sid)
    before, read_before = store.state(), store.read(sid)
    whole = store.stored(key)
    store.sent = whole[: len(whole) // 2]

    assert store.fetch() >= 1
    assert store.state() == before
    assert store.read(sid) == read_before
    why = store.index()[key]["last_failure"]["error"]
    assert "no longer holds" in why, why


def test_a_page_that_lists_the_file_is_not_kept_without_the_file(store):
    """ONS's list of editions arrives, the workbook does not. If the list were kept, the
    series would show today as its retrieval date over last month's figures."""
    sid = "london_housing_main"
    store.hold(sid)
    before, read_before = store.state(), store.read(sid)
    store.sent = None  # the stored pages; the workbook itself is not reachable in this test
    assert store.fetch() >= 1
    assert store.state() == before and store.read(sid) == read_before
    assert any(u.endswith(".xlsx") for u in store.asked), "the workbook was asked for"
    from och_pipeline.official import snapshot as snap

    assert snap.retrieved_dates(ID, study_refetch.keys(sid)) == [
        min(d[1][:10] for d in before.values()),
        max(d[1][:10] for d in before.values()),
    ]


def test_one_publisher_down_does_not_stop_the_others(store):
    """The Datastore's record is an error page, which the fetcher cannot even read for the
    file's address. The Transport Department's table, fetched after it, still arrives."""
    store.hold("london_safety_main", "hk_transport_main")
    before = store.state()
    london = {store.url(k) for k in before if k.startswith("london_safety_main.")}
    store.sent = lambda url: ERROR_PAGE if url in london else None
    assert store.fetch() == 1
    after = store.state()
    assert {k: v for k, v in after.items() if k.startswith("london_")} == {
        k: v for k, v in before.items() if k.startswith("london_")
    }
    hk = "hk_transport_main.csv"
    assert after[hk][0] == before[hk][0], "the same file"
    assert "last_failure" not in store.index()[hk]
    assert any(u == store.url(hk) for u in store.asked)


def test_a_download_that_fails_outright_says_so_once_and_changes_nothing(store, monkeypatch):
    sid, key = "hk_transport_main", "hk_transport_main.csv"
    store.hold(sid)
    before = store.state()

    def down(url, **kw):
        return http.Response(url, 503, "", b"", 0.0, "HTTP 503")

    monkeypatch.setattr(http, "get", down)
    assert store.fetch() == 1
    assert store.state() == before
    notes = {k: e["last_failure"]["error"] for k, e in store.index().items() if "last_failure" in e}
    assert notes == {key: "HTTP 503"}


def test_a_new_month_gets_through(store):
    sid, key = "nyc_cost_of_living_main", "nyc_cost_of_living_main.csv"
    store.hold(sid)
    held, _ = store.read(sid)
    newest = max(held)
    following = f"{int(newest[:4]) + (newest[5:] == '12')}-{int(newest[5:]) % 12 + 1:02d}"
    store.sent = store.stored(key) + f"{following}-01,333.333\n".encode()

    assert store.fetch() == 0
    got, active = store.read(sid)
    assert active and got[following] == {"value": 333.333, "provisional": False}
    assert set(got) == set(held) | {following}
    assert "last_failure" not in store.index()[key]


def test_a_good_answer_after_a_bad_one_is_stored_and_the_failure_note_goes(store):
    sid, key = "hk_transport_main", "hk_transport_main.csv"
    store.hold(sid)
    store.sent = ERROR_PAGE
    assert store.fetch() >= 1
    assert "last_failure" in store.index()[key]
    store.sent = None  # the publisher's file again
    assert store.fetch() == 0
    assert "last_failure" not in store.index()[key]


def test_a_first_download_that_is_not_the_file_stores_nothing(store, tmp_path):
    sid = "hk_environment_backup"
    store.hold(sid, empty=True)
    store.sent = ERROR_PAGE
    assert store.fetch() >= 1
    assert store.state() == {}
    assert not list((tmp_path / ID).glob("*.gz")), "no file is left behind"
    assert store.read(sid) == ({}, False)
    assert all("sha256" not in e and "last_failure" in e for e in store.index().values())


def _mps(store, change):
    """The Met's file with its month columns changed by ``change(header, rows)``."""
    import csv
    import io

    rows = list(csv.reader(io.StringIO(store.stored("london_safety_main.csv").decode("utf-8-sig"))))
    head, body = change(rows[0], rows[1:])
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows([head, *body])
    data_url = store.url("london_safety_main.csv")
    return lambda url: out.getvalue().encode() if url == data_url else None


def _months(head):
    return [i for i, c in enumerate(head) if c.strip().isdigit() and len(c.strip()) == 6]


def test_a_file_of_the_last_24_months_may_drop_its_oldest_month(store):
    sid = "london_safety_main"
    store.hold(sid)
    held, _ = store.read(sid)

    def roll(head, rows):
        m = _months(head)
        last = head[m[-1]].strip()
        nxt = f"{int(last[:4]) + (last[4:] == '12')}{int(last[4:]) % 12 + 1:02d}"
        drop = m[0]
        head = [c for i, c in enumerate(head) if i != drop] + [nxt]
        return head, [[c for i, c in enumerate(r) if i != drop] + ["1"] for r in rows]

    store.sent = _mps(store, roll)
    assert store.fetch() == 0
    got, _ = store.read(sid)
    assert min(got) > min(held) and max(got) > max(held) and len(got) == len(held)


def test_a_file_of_the_last_24_months_may_not_lose_a_month_inside_it(store):
    sid = "london_safety_main"
    store.hold(sid)
    before, read_before = store.state(), store.read(sid)

    def hole(head, rows):
        drop = _months(head)[10]
        return (
            [c for i, c in enumerate(head) if i != drop],
            [[c for i, c in enumerate(r) if i != drop] for r in rows],
        )

    store.sent = _mps(store, hole)
    assert store.fetch() >= 1
    assert store.state() == before and store.read(sid) == read_before


def test_a_table_whose_series_code_moved_keeps_what_was_stored(store):
    """C&SD answers with a well-formed table that no longer holds the series (a renamed code
    when the index is rebased). The extract would be a header and no rows."""
    sid = "hk_cost_of_living_backup"
    store.hold(sid)
    before, read_before = store.state(), store.read(sid)
    store.sent = json.dumps(
        {"header": {}, "dataSet": [{"freq": "M", "sv": "UCC_CM_2425", "svDesc": "Index",
                                    "period": "202611", "figure": 101.2}]}
    ).encode()  # fmt: skip
    assert store.fetch() >= 1
    assert store.state() == before and store.read(sid) == read_before


@pytest.mark.parametrize("text", ["NaN", "nan", "inf", "-inf", "1e999"])
def test_a_figure_that_is_not_a_number_is_not_a_value(store, text):
    """float() reads "NaN" and "inf". A NaN compares as neither larger nor smaller than
    anything, so it would pass for equal to the study's value."""
    sid, key = "nyc_cost_of_living_main", "nyc_cost_of_living_main.csv"
    store.hold(sid)
    before, read_before = store.state(), store.read(sid)
    lines = store.stored(key).decode().splitlines()
    date = lines[200].split(",")[0]
    lines[200] = f"{date},{text}"
    store.sent = ("\n".join(lines) + "\n").encode()
    assert store.fetch() >= 1
    assert store.state() == before and store.read(sid) == read_before


def test_a_copy_checked_on_no_settled_period_is_not_used(monkeypatch):
    """The copy is used only where it matches the study. If every period both hold is one the
    publisher may still revise, nothing was checked, and any figures at all would pass."""
    spec = {"kind": "fred", "revises_months": 2}
    monkeypatch.setattr(study_refetch, "cfg", lambda: {"series": {"x": spec}})
    monkeypatch.setattr(
        study_refetch,
        "values",
        lambda sid: {
            "2026-09": {"value": 7.0, "provisional": False},
            "2026-10": {"value": 900.0, "provisional": False},
            "2026-11": {"value": 901.0, "provisional": False},
        },
    )
    study = [
        {"period": p, "value": v, "provisional": 0, "component": ""}
        for p, v in [("2026-08", 1.0), ("2026-09", 2.0), ("2026-10", 3.0)]
    ]
    c = study_refetch.comparison("x", study)
    assert c["different"] == [] and c["compared"] == 2 and c["settled"] == 0
    assert not study_refetch.matches("x", study)
    # one settled period in common, and equal: the copy is checked
    study = [{"period": "2026-07", "value": 5.0, "provisional": 0, "component": ""}, *study]
    monkeypatch.setattr(
        study_refetch,
        "values",
        lambda sid: {
            "2026-07": {"value": 5.0, "provisional": False},
            "2026-10": {"value": 3.1, "provisional": False},
        },
    )
    assert study_refetch.comparison("x", study)["settled"] == 1
    assert study_refetch.matches("x", study)


def test_what_is_read_after_a_download_is_what_was_downloaded(store):
    """The stored bytes are remembered once read. A fetcher that reads an index page, downloads
    it again and reads it again must get the new page."""
    store.hold("hk_environment_backup")
    key = "hk_environment_backup.json"
    old = snapshot.read(ID, key)
    store.sent = old + b" "
    assert snapshot.fetch(ID, key, store.url(key))
    assert snapshot.read(ID, key) == old + b" "


def _after(month: str) -> str:
    return f"{int(month[:4]) + (month[5:] == '12')}-{int(month[5:]) % 12 + 1:02d}"


@pytest.mark.parametrize("figure", ["0", "0.0", "-12.5"])
def test_a_zero_in_a_series_that_never_held_one_is_not_kept(store, figure):
    """The jump screen compares the ratio of neighbouring values and passes over a pair with a
    zero in it, and a month the study never had is compared with nothing. A price index at zero
    would be drawn as the newest figure."""
    sid, key = "nyc_cost_of_living_main", "nyc_cost_of_living_main.csv"
    store.hold(sid)
    before, read_before = store.state(), store.read(sid)
    following = _after(max(read_before[0]))
    store.sent = store.stored(key) + f"{following}-01,{figure}\n".encode()
    assert store.fetch() >= 1
    assert store.state() == before and store.read(sid) == read_before
    assert "zero" in store.index()[key]["last_failure"]["error"]


def test_a_zero_is_kept_where_the_series_has_held_one(store):
    """A yearly rate of price change has been zero and below (2015), so a zero there is a figure
    like any other."""
    sid, key = "london_cost_of_living_main", "london_cost_of_living_main.csv"
    store.hold(sid)
    held, _ = store.read(sid)
    assert min(r["value"] for r in held.values()) <= 0
    following = _after(max(held))
    months = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()
    name = f"{following[:4]} {months[int(following[5:]) - 1]}"
    store.sent = store.stored(key) + f'"{name}","0.0"\n'.encode()
    assert store.fetch() == 0
    got, active = store.read(sid)
    assert active and got[following]["value"] == 0.0


def test_a_reader_error_that_repeats_a_sent_key_is_recorded_without_it(store):
    """A publisher's refusal can repeat the key it was sent (the BLS's does), and a reader that
    trips on the answer can quote it in its error. The reason is written to a public file and
    to the refresh log, so the key is taken out, as sent and as it appears in an address."""
    store.hold("hk_environment_backup", empty=True)
    sent = "k3y/with+odd chars=="
    store.sent = b'{"status":"REQUEST_NOT_PROCESSED"}'

    def reader(body):
        raise ValueError(
            f"no table in the answer to ?registrationkey={sent} "
            f"(asked as registrationkey=k3y%2Fwith%2Bodd+chars%3D%3D "
            f"and registrationkey=k3y%2Fwith%2Bodd%20chars%3D%3D)"
        )

    ok = snapshot.fetch(
        ID, "x.json", "https://example.org/x", secret_query={"registrationkey": sent}, reduce=reader
    )
    assert not ok
    assert store.asked == ["https://example.org/x?registrationkey=k3y%2Fwith%2Bodd+chars%3D%3D"]
    recorded = json.dumps(store.index())
    assert "unreadable: no table" in recorded
    for form in (sent, "k3y%2F", "odd+chars", "odd%20chars"):
        assert form not in recorded


# ---------------------------------------------------------------- security pass
ELSEWHERE = (
    "https://files.example.org/MPS%20Borough%20Level%20Crime%20(most%20recent%2024%20months).csv"
)


def test_a_file_the_datastore_lists_on_another_host_is_not_asked_for(store):
    """The London Datastore's record names the file to download. Whoever can edit that record
    could name any address; only the Datastore's own downloads are followed."""
    sid = "london_safety_main"
    store.hold(sid)
    before, read_before = store.state(), store.read(sid)
    record = json.loads(store.stored(f"{sid}.dataset.json"))
    record["resources"]["zz"] = {"url": ELSEWHERE, "origin": "london/dataset/exy3m/2099-01-01"}
    for r in record["resources"].values():
        if SERIES[sid]["match"] in r["url"] and r["url"] != ELSEWHERE:
            r["url"] = r["url"].replace("https://data.london.gov.uk/", "http://data.london.gov.uk/")
    store.sent = lambda url: json.dumps(record).encode() if "/api/" in url else None
    assert store.fetch() >= 1
    assert all(u.startswith("https://data.london.gov.uk/") for u in store.asked), store.asked
    assert store.state() == before and store.read(sid) == read_before


@pytest.mark.parametrize(
    "uri", ["@files.example.org/rents", "//files.example.org/rents", ".example.org/x"]
)
def test_an_edition_address_that_leaves_the_statistics_office_is_not_asked_for(store, uri):
    """The ONS's list of editions names the path of the newest one, and the path is added to
    the ONS's address. A path that does not start with one slash would change the host."""
    sid = "london_housing_main"
    store.hold(sid)
    before, read_before = store.state(), store.read(sid)
    editions = json.loads(store.stored(f"{sid}.editions.json"))
    editions["datasets"][0]["uri"] = uri
    store.sent = lambda url: (
        json.dumps(editions).encode() if url.endswith("statistics/data") else None
    )
    assert store.fetch() >= 1
    assert all(u.startswith("https://www.ons.gov.uk/") for u in store.asked), store.asked
    assert store.state() == before and store.read(sid) == read_before


@pytest.mark.parametrize(
    "sid", ["hk_health_backup", "hk_environment_backup", "hk_transport_main", "hk_housing_main"]
)
def test_every_request_says_who_is_asking(store, sid):
    """Four Hong Kong fetchers sent a browser's name in place of the project's. All four sites
    answer the project's own name with the same bytes (asked 2026-12-30)."""
    store.hold(sid)
    store.fetch()
    assert store.asked
    assert not [h for h in store.headers if "user-agent" in {k.lower() for k in h}]
    assert "OurCityHealth" in http.USER_AGENT


def test_a_copy_that_stops_matching_the_study_says_so(store, capsys):
    """A publisher revises a month the study holds as settled. The copy is then not used and
    the study's values come back, which is the rule. But nothing said so: the series would
    read a little older each month until it hid as stale. The fetch names it and counts it."""
    sid, key = "nyc_cost_of_living_main", "nyc_cost_of_living_main.csv"
    store.hold(sid)
    assert store.read(sid)[1]
    lines = store.stored(key).decode().splitlines()
    i = next(i for i, x in enumerate(lines) if x.startswith("2024-06-01,"))
    lines[i] = f"2024-06-01,{float(lines[i].split(',')[1]) + 1.5:.3f}"
    store.sent = ("\n".join(lines) + "\n").encode()

    assert store.fetch() >= 1
    said = capsys.readouterr().out
    assert f"FAILED {ID}/{sid}: fetched but not used: 1 settled period" in said
    assert "2024-06" in said and "the study's values stay" in said
    assert not store.read(sid)[1]

    store.sent = None  # the publisher's file as the study read it
    assert store.fetch() == 0
    assert "not used" not in capsys.readouterr().out
    assert store.read(sid)[1]


def test_a_file_name_taken_from_an_answer_stays_in_its_folder(store, tmp_path):
    """The archive's list of versions gives the timestamps the stored files are named after.
    A "timestamp" with path parts in it would write, and on a failed month delete, a file
    anywhere the job can write, and the monthly job commits what it finds under v3/."""
    sid = "hk_health_main"
    store.hold(sid)
    before, read_before = store.state(), store.read(sid)
    versions = json.loads(store.stored(f"{sid}.versions_http.json"))
    versions["timestamps"].append("x/../../planted")

    def sent(url):
        if "list-file-versions" in url and "url=http%3A" in url:
            return json.dumps(versions).encode()
        if "get-file" in url:
            return b"[]"
        return None

    store.sent = sent
    assert store.fetch() >= 1
    assert sorted(p.name for p in tmp_path.iterdir()) == [ID]
    assert not [p for p in (tmp_path / ID).iterdir() if p.is_dir()]
    assert not any("planted" in u for u in store.asked)
    assert store.state() == before and store.read(sid) == read_before


@pytest.mark.parametrize(
    "key", ["../x.json", "a/b.json", "a\\b.json", "..", "", "an absolute path"]
)
def test_a_stored_answer_is_named_by_a_plain_file_name(store, tmp_path, key):
    if key == "an absolute path":
        key = str(tmp_path / "elsewhere.json")
    store.hold("hk_environment_backup", empty=True)
    store.sent = b"{}"
    with pytest.raises(ValueError, match="plain file name"):
        snapshot.fetch(ID, key, "https://example.org/x")
    assert store.asked == []
    assert sorted(p.name for p in tmp_path.iterdir()) == [ID]


def test_a_file_the_portal_lists_on_another_host_is_not_asked_for(store):
    """Hong Kong's police figures and exam results are read from the address DATA.GOV.HK's
    catalogue lists. Only the publisher's own address is followed."""
    store.hold("hk_safety_main", "hk_safety_backup")
    before = store.state()
    read_before = store.read("hk_safety_main"), store.read("hk_safety_backup")
    ds = SERIES["hk_safety_main"]["dataset"]
    catalogue = json.loads(store.stored(f"{ds}.catalogue.json"))
    for r in catalogue["result"]["resources"]:
        r["url"] = r["url"].replace("www.police.gov.hk", "files.example.org")
    store.sent = lambda url: json.dumps(catalogue).encode() if "package_show" in url else None
    assert store.fetch() >= 1
    assert all(u.startswith("https://data.gov.hk/") for u in store.asked), store.asked
    assert store.state() == before
    assert (store.read("hk_safety_main"), store.read("hk_safety_backup")) == read_before
