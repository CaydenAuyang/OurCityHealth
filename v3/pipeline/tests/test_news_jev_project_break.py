"""Break pass on the cloud Jev pilot (PR 69): the recall draw's money, the projection's city
range, its readable-share labels, the Mac comparison, the fetch rate's record and the order of
steps. Made-up inputs, no network, no model, no query."""

from __future__ import annotations

import csv
import gzip
import json
import socket
import types

import pytest

from och_pipeline import config
from och_pipeline.news import jev, run_jev
from och_pipeline.news import jev_project as P
from och_pipeline.news import run as R

J = config.load("news")["jev_pilot"]
ALL_PILOT = sorted(c for c in J["cities"] if c not in R.TEST_CITIES)


# -- the recall draw ---------------------------------------------------------------------------
def _cost_log(path, rows):
    """rows: (label, billed_usd). The guard's own log format."""
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(
            [
                "when_utc",
                "label",
                "estimated_bytes",
                "byte_cap",
                "billed_bytes",
                "estimated_usd",
                "billed_usd",
            ]
        )
        for label, usd in rows:
            b = int(usd / 6.25 * 1024**4)
            w.writerow(["2026-12-13T18:33:29Z", label, b, b, b, usd, usd])


class _RecallTables:
    """Stands in for BigQuery: the recall table holds 3 rows for each city in ``cities``."""

    def __init__(self, cities=(), fail=False):
        self.cities, self.fail, self.downloads = list(cities), fail, 0

    def download(self, table, out):
        self.downloads += 1
        if self.fail:
            raise RuntimeError("table not found")
        with gzip.open(out, "wt", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["city", "outlet", "month", "pdate", "url", "akey", "lang"])
            for c in self.cities:
                for i in range(3):
                    url = f"https://x/{c}/{i}"
                    w.writerow([c, "local", "2025-01", "2025-01-02", url, i, "eng"])


@pytest.fixture
def recall_folder(tmp_path, monkeypatch):
    """A pilot folder where every 'all' pilot city but Tokyo has a local outlet, and a cost
    log of its own. Returns (log path, list of guarded calls)."""
    jev_dir = tmp_path / "jev"
    jev_dir.mkdir()
    monkeypatch.setattr(run_jev, "JEV_DIR", jev_dir)
    monkeypatch.setattr(R, "WORK", tmp_path)
    panels = {c: [{"id": "local", "name": "Local", "home_share": 0.9}] for c in ALL_PILOT}
    panels["tokyo"] = [{"id": "far", "name": "Far", "home_share": 0.1}]
    (tmp_path / "panels.json").write_text(json.dumps(panels), encoding="utf-8")
    log = tmp_path / "bigquery_costs.csv"
    c = R.cfg()
    c = {**c, "bigquery": {**c["bigquery"], "cost_log": str(log)}}
    monkeypatch.setattr(R, "cfg", lambda: c)
    calls = []

    def guarded(client, sql, label, cfg, cap_usd=None):
        calls.append({"label": label, "cap_usd": cap_usd})

    monkeypatch.setattr(R, "guarded", guarded)
    return log, calls


def test_a_recall_draw_already_paid_for_is_read_back_not_bought_again(recall_folder):
    # Dec 13: the 40 GB recall draw ran ten times ($2.28 list). Once a draw is paid for, the
    # table it wrote is in BigQuery; reading it back is not billed.
    log, calls = recall_folder
    _cost_log(log, [("jev pilot: recall draw (all)", 0.2274)])
    tables = _RecallTables([c for c in ALL_PILOT if c != "tokyo"])
    got = run_jev.recall_items("all", ALL_PILOT, J, client=tables)
    assert calls == []
    assert tables.downloads == 1
    assert {x["city"] for x in got} == {c for c in ALL_PILOT if c != "tokyo"}


def test_the_recall_cap_is_one_amount_for_every_recall_draw_of_the_pilot(recall_folder):
    # DECISIONS.md, News, 2026-12-13: "capped at $0.50 list price for both" tags. A cap on each
    # query let ten queries pass it.
    log, calls = recall_folder
    _cost_log(log, [("jev pilot: recall draw (test)", 0.10)])
    tables = _RecallTables([c for c in ALL_PILOT if c != "tokyo"])
    run_jev.recall_items("all", ALL_PILOT, J, client=tables)
    assert len(calls) == 1
    assert calls[0]["cap_usd"] == pytest.approx(float(J["recall_cap_usd"]) - 0.10, abs=1e-3)
    assert float(J["recall_cap_usd"]) == 0.5


def test_a_recall_draw_past_its_approval_is_refused(recall_folder):
    log, calls = recall_folder
    _cost_log(log, [("jev pilot: recall draw (all)", 0.2274)] * 3)
    tables = _RecallTables(fail=True)  # the paid table is gone, so a new draw would be needed
    with pytest.raises(SystemExit, match=r"recall draw.*approved.*spent"):
        run_jev.recall_items("all", ALL_PILOT, J, client=tables)
    assert calls == []


# -- the city range ------------------------------------------------------------------------------
MONTHS = [f"2025-{m:02d}" for m in range(1, 13)]


def test_the_city_range_refills_to_the_cap_as_the_city_projection_does():
    # Three outlets with 1,000 articles a month each and a cap of 200: the sample holds 600 a
    # month. A pipeline keeping 11.2% of the sample keeps 22 of each outlet's 200, and a rerun
    # draws 110 of its 1,000 (refill), so 330 a month pass the 300 line. Scaling today's
    # median (600 x 0.112 = 67) instead said the city fails.
    available = {(o, m): 1000 for o in ("a", "b", "c") for m in MONTHS}
    assert P.uniform_counts(available, 200, MONTHS, "2025-01", 0.112) == (3, 330.0)
    rng = P.city_range(
        lambda city, share: P.uniform_counts(available, 200, MONTHS, "2025-01", share),
        ["x"],
        [0.112, 0.2, 0.3],
        1.0,
        {"x"},
        min_outlets=3,
        min_median=300,
    )
    assert rng["count_checks_pass_at_low_mid_high"] == [1, 1, 1]


def test_the_city_range_counts_match_the_city_projection_for_one_keep_rate():
    available = {("a", m): 50 + 40 * i for i, m in enumerate(MONTHS)}
    available |= {("b", m): 120 for m in MONTHS}
    cap = 100
    pool = [
        {"item_id": f"{o}{m}{k}", "outlet": o, "month": m}
        for (o, m), n in available.items()
        for k in range(min(cap, n))
    ]
    keep = {x["item_id"] for x in pool}  # every item in the arm the rate is measured on
    got = P.count_checks(
        pool,
        keep,
        {"C": (0.37, {}), "D": (0.37, {})},
        {},
        1.0,
        available,
        cap,
        MONTHS,
        "2025-01",
    )["d1_then_jev"]
    want = P.uniform_counts(available, cap, MONTHS, "2025-01", 0.37)
    assert (got["fewest_outlets_in_a_month"], got["median_items_a_month"]) == want


def test_count_checks_are_unknown_when_a_keep_rate_is_unknown():
    pool = [{"item_id": "i1", "outlet": "a", "month": MONTHS[0]}]
    got = P.count_checks(
        pool, {"i1"}, {"C": (None, {}), "D": (None, {})}, {}, 1.0, {}, 10, MONTHS[:1], MONTHS[0]
    )
    assert got["now"]["fewest_outlets_in_a_month"] == 1
    assert got["d1_then_jev"] is None and got["jev_alone"] is None


# -- what the summary page says ----------------------------------------------------------------
def _projection_stub(**inputs):
    scale = {
        n: {
            "cities": 1,
            "pages_to_fetch": 10,
            "fetch_days": 1.0,
            "fetch_days_at_fast_rate": 0.5,
            "pages_readable": 6,
            "jev_usd": 0.01,
        }
        for n in P.PIPELINES
    }
    scale["inputs"] = {
        "pages_per_hour_cloud": 8400.0,
        "pages_per_hour_cloud_fast": 44100,
        "pages_per_hour_note": "note",
        "pages_per_hour_source": "typed by hand in fetch_timing.json; no stored record",
        "readable_share_cloud": 0.681994,
        "readable_share_cloud_all_asked": 0.651496,
        "tokens_per_full_text_answer": 2596,
        "price_per_mtok_input": 0.042,
        **inputs,
    }
    return {
        "cities": {},
        "scale": scale,
        "city_range": {},
        "readability_all": {
            "pages_asked": 28556,
            "readable": 19489,
            "readable_share": 0.682484,
            "outlet_mix_distance": 0.8,
            "topic_mix_distance": 0.08,
            "outlets_reading_nothing": [],
        },
        "fetch_comparison": None,
    }


def _report_stub():
    return {"cities": {}, "cities_passing": [], "pilot_passes": False, "cities_not_finished": []}


def test_the_summary_page_names_what_its_readable_share_leaves_out():
    # 68.2% is of pages whose robots.txt could be read; of every page asked it is 65.1%.
    page = P.render(_report_stub(), _projection_stub())
    assert "65.1% of all pages asked" in page
    assert "robots.txt could be read" in page
    assert "All pilot pages asked for" not in page


def test_the_summary_page_says_where_the_fetch_rate_comes_from():
    page = P.render(_report_stub(), _projection_stub())
    assert "typed by hand in fetch_timing.json; no stored record" in page


# -- the Mac comparison ---------------------------------------------------------------------------
def _pg(iid, ok=True, source="live", skipped=None):
    row = {"item_id": iid, "source": source if ok else "none", "summary": ""}
    row |= {"title": "A long enough title", "opening": "x"} if ok else {"title": "", "opening": ""}
    if skipped:
        row["skipped"] = skipped
    return row


def test_the_mac_comparison_splits_archive_copies_from_live_pages():
    mac = [_pg("a"), _pg("b", source="archive"), _pg("c", ok=False), _pg("m1"), _pg("m2", False)]
    cloud = [
        _pg("a"),
        _pg("b", ok=False),
        _pg("c", ok=False, skipped="robots"),
        _pg("z", ok=False, skipped="robots_unreachable"),
    ]
    got = P.fetch_comparison(mac, cloud)
    assert got["cloud"] == {
        "pages_asked": 4,
        "readable": 1,
        "robots_disallowed": 1,
        "robots_unreachable": 1,
        "readable_share_all_asked": 0.25,
        "readable_share_robots_answered": round(1 / 3, 6),
        "readable_share_requested": 0.5,
    }
    assert got["mac"]["pages_asked"] == 5 and got["mac"]["readable"] == 3
    assert got["mac"]["readable_archive"] == 1
    assert got["mac"]["readable_share_live_only"] == 0.4
    same = got["same_items"]
    assert same["items"] == 3
    assert same["mac_readable_share"] == round(2 / 3, 6)
    assert same["mac_readable_share_live_only"] == round(1 / 3, 6)
    assert same["cloud_readable_share"] == round(1 / 3, 6)


# -- the fetch rate -------------------------------------------------------------------------------
def test_the_fetch_rate_comes_from_the_recorded_runs():
    runs = [{"pages": 100, "seconds": 3600}, {"pages": 50, "seconds": 1800}]
    assert P.fetch_rate(runs) == 100.0
    assert P.fetch_rate([]) is None


def test_jev_fetch_records_each_run(tmp_path, monkeypatch):
    from och_pipeline.news import fetch as F

    monkeypatch.setattr(run_jev, "JEV_DIR", tmp_path)
    items = [
        {"item_id": k, "city": "lviv", "url": f"https://n.example/{k}", "pdate": "2026-01-01"}
        for k in "abc"
    ]
    (tmp_path / "items_B.jsonl").write_text(
        "".join(json.dumps(x) + "\n" for x in items), encoding="utf-8"
    )
    monkeypatch.setattr(F, "fetch_all", lambda *a, **k: 3)
    run_jev.step_jev_fetch(types.SimpleNamespace(workers=7))
    rows = R.read_jsonl(tmp_path / "fetch_runs.jsonl")
    assert len(rows) == 1
    assert rows[0]["pages"] == 3 and rows[0]["workers"] == 7 and rows[0]["seconds"] >= 0
    assert rows[0]["started_utc"] <= rows[0]["ended_utc"]


# -- the order of steps ---------------------------------------------------------------------------
def _project_folder(tmp_path, monkeypatch, *, answer_c=True):
    monkeypatch.setattr(run_jev, "JEV_DIR", tmp_path)
    monkeypatch.setattr(run_jev, "REPORT", tmp_path / "jev_pilot.json")
    monkeypatch.setattr(run_jev, "PROJECTION", tmp_path / "jev_projection.json")
    monkeypatch.setattr(R, "DOCS", tmp_path)
    (tmp_path / "jev_pilot.json").write_text(json.dumps(_report_stub()), encoding="utf-8")
    item = {"item_id": "c1", "city": "lviv", "outlet": "o", "url": "https://n.example/c1"}
    for a in jev.ARMS:
        rows = [item] if a == "C" else []
        (tmp_path / f"items_{a}.jsonl").write_text(
            "".join(json.dumps(x) + "\n" for x in rows), encoding="utf-8"
        )
        ans = [{"item_id": "c1", "about_city": "yes"}] if a == "C" and answer_c else []
        (tmp_path / f"answers_{a}.jsonl").write_text(
            "".join(json.dumps(x) + "\n" for x in ans), encoding="utf-8"
        )
    (tmp_path / "pages_full.jsonl").write_text(json.dumps(_pg("c1")) + "\n", encoding="utf-8")
    monkeypatch.setattr(R, "_labeled", lambda tag, cities=None: [])
    monkeypatch.setattr(run_jev, "d1_keep", lambda cities, client=None: set())


def test_the_projection_is_not_made_from_a_half_labeled_pilot(tmp_path, monkeypatch):
    # Arm C is answered last. A projection made before it is finished read every city's keep
    # rate as zero and called every count check a fail.
    _project_folder(tmp_path, monkeypatch, answer_c=False)
    monkeypatch.setattr(run_jev, "_projection", lambda *a, **k: pytest.fail("projected"))
    with pytest.raises(SystemExit, match=r"arm C.*1 readable.*no answer.*Nothing was written"):
        run_jev.step_jev_project(types.SimpleNamespace(cities=None))
    assert not (tmp_path / "jev_projection.json").exists()


def test_a_summary_page_that_cannot_be_written_leaves_both_files_as_they_were(
    tmp_path, monkeypatch
):
    _project_folder(tmp_path, monkeypatch)
    (tmp_path / "jev_projection.json").write_text("old", encoding="utf-8")
    (tmp_path / "JEV_PILOT.md").write_text("old", encoding="utf-8")
    monkeypatch.setattr(run_jev, "_projection", lambda *a, **k: _projection_stub())

    def broken(*a, **k):
        raise RuntimeError("render failed")

    monkeypatch.setattr(P, "render", broken)
    with pytest.raises(RuntimeError, match="render failed"):
        run_jev.step_jev_project(types.SimpleNamespace(cities=None))
    assert (tmp_path / "jev_projection.json").read_text(encoding="utf-8") == "old"
    assert (tmp_path / "JEV_PILOT.md").read_text(encoding="utf-8") == "old"


# -- tests and the network -------------------------------------------------------------------
def test_no_test_can_reach_the_internet():
    # This cloud session holds live keys for BigQuery, the bucket and four model providers. A
    # test that misses a stand-in must fail, not call (Dec 13: a test bought the recall draw).
    with pytest.raises(RuntimeError, match="network"):
        socket.create_connection(("192.0.2.1", 443), timeout=1)


def test_tests_can_still_reach_this_machine():
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    try:
        socket.create_connection(srv.getsockname(), timeout=1).close()
    finally:
        srv.close()
