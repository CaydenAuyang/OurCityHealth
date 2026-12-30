"""Hong Kong and New York pulled monthly, with the study's requests and the study's arithmetic
(DECISIONS.md, 2026-12-30).

The downloads these tests use are made from the study's own raw downloads, the only real
downloads of these requests there are: the same cells, written as a Trends CSV, with the months
since added. Nothing here asks Google anything.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path

import pytest

from och_pipeline.search import build as B
from och_pipeline.search import config as C
from och_pipeline.search import plan as P
from och_pipeline.study import build as study_build
from och_pipeline.study import load
from och_pipeline.study import trends_monthly as TM

STUDY_LAST = "2026-10"
DAYS = ("2027-01-03T10:00:00Z", "2027-01-04T11:00:00Z")
STAGED = "2027-01-05T00:00:00Z"


def _next(month: str) -> str:
    y, m = int(month[:4]), int(month[5:7]) + 1
    return f"{y + 1}-01" if m > 12 else f"{y}-{m:02d}"


def _cell(value: float) -> str:
    return "<1" if value == 0.5 else str(int(value))


def study_download(code: str, request: str, which: int, through: str, change=None) -> str:
    """One of the study's raw downloads as the Trends CSV it was, with a row for each month
    up to ``through`` (the last month's values again). ``change(set, month, value)`` may put
    another value in a cell."""
    terms = load.search_term_sets()
    cats = terms["requests"][request]
    values = load.trends_downloads()[(code, request)][which]
    months = sorted(values)
    rows = {m: dict(values[m]) for m in months}
    while months[-1] < through:
        months.append(_next(months[-1]))
        rows[months[-1]] = dict(rows[months[-2]])
    head = "Category: All categories\n\nMonth," + ",".join(
        f"{terms['sets'][code][c]}: ({terms['geo_labels'][code]})" for c in cats
    )
    lines = []
    for m in months:
        cells = [change(c, m, rows[m][c]) if change else rows[m][c] for c in cats]
        lines.append(f"{m}," + ",".join(_cell(v) for v in cells))
    return head + "\n" + "\n".join(lines) + "\n"


def write_downloads(
    raw: Path,
    code: str,
    requests=("A", "B", "C"),
    through: str = "2026-12",
    days=DAYS,
    change=None,
    label: str | None = None,
) -> None:
    """Downloads of a study city's requests in a raw folder, with their manifest rows."""
    spec = next(s for s in TM.cities().values() if s["code"] == code)
    raw.mkdir(parents=True, exist_ok=True)
    manifest = raw / "manifest.csv"
    new = not manifest.exists()
    with manifest.open("a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(B.MANIFEST_FIELDS)
        for req in requests:
            _cats, items = spec["requests"][req]
            jid = P.job_id(spec["geo"], req, items)
            for which, when in enumerate(days):
                text = study_download(code, req, which % 2, through, change)
                if label:
                    text = text.replace(f"({spec['label']})", f"({label})")
                stamp = when.replace("-", "").replace(":", "")
                rel = f"{jid}/{stamp}.csv"
                (raw / rel).parent.mkdir(parents=True, exist_ok=True)
                (raw / rel).write_text(text, encoding="utf-8")
                digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
                w.writerow([jid, rel, when, digest, label or spec["label"], "ok", ""])


@pytest.fixture
def raw(tmp_path, monkeypatch):
    """An empty raw folder in place of the repository's, staged through 5 January 2027."""
    folder = tmp_path / "raw"
    folder.mkdir()
    (folder / "manifest.csv").write_text(",".join(B.MANIFEST_FIELDS) + "\n", encoding="utf-8")
    monkeypatch.setattr(C, "RAW_DIR", folder)
    monkeypatch.setitem(C.pulls(), "staged_through", STAGED)
    return folder


@pytest.fixture(scope="module")
def ctx():
    return study_build.Context()


def _study(ctx, code: str) -> dict:
    """The city's search file with no download of its three requests: the study's table. The
    committed file is this until a month's downloads take its place, so the tests build it
    and do not read the committed one."""
    assert not TM.read(ctx.by_code[code]["id"]).every
    return study_build.build_search(ctx, code)


# -- check 1: the code reproduces the study ----------------------------------------------------
def test_the_code_reproduces_the_studys_published_table():
    """The first pass line of 2026-12-30: given the study's own raw downloads, the code gives
    the study's published table for its three cities, twelve sets and 274 months. Every ratio
    and share to within 0.000000001, every count and flag exactly, and the rows in the
    published order."""
    terms = load.search_term_sets()
    raw = load.trends_downloads()
    published = load.search_rows()
    mine = []
    for code in ("hk", "nyc", "london"):
        mine += TM.table(code, {q: raw[(code, q)] for q in terms["requests"]}, terms["requests"])
    assert len(mine) == len(published) == 3 * 12 * 274
    for got, want in zip(mine, published, strict=True):
        where = (want["city"], want["category"], want["month"])
        assert (got["city"], got["category"], got["month"]) == where
        for k in (
            "n_downloads",
            "sparse_flag",
            "zero_month_flag",
            "n_zero_downloads",
            "source_request",
            "shares_defined",
        ):
            assert got[k] == want[k], (where, k)
        for k in ("ratio_to_economy", "share"):
            if math.isnan(want[k]):
                assert math.isnan(got[k]), (where, k)
            else:
                assert abs(got[k] - want[k]) <= 1e-9, (where, k)


def test_the_table_needs_every_request_and_the_studys_twelve_sets():
    terms = load.search_term_sets()
    raw = load.trends_downloads()
    with pytest.raises(ValueError, match="needs a download"):
        TM.table("hk", {q: raw[("hk", q)] for q in "AB"}, terms["requests"])
    with pytest.raises(ValueError, match="needs a download"):
        TM.table("hk", {"A": raw[("hk", "A")], "B": raw[("hk", "B")], "C": []}, terms["requests"])
    nine = {"A": terms["requests"]["A"], "B": terms["requests"]["B"]}
    with pytest.raises(ValueError, match="twelve sets"):
        TM.table("hk", {q: raw[("hk", q)] for q in "AB"}, nine)


# -- the pass lines -----------------------------------------------------------------------------
def test_the_pass_lines_are_the_ones_written_before_any_download_existed():
    """DECISIONS.md, 2026-12-30: 12-month averages, a correlation of at least 0.90, a mean share
    within 10% of the study's. A change needs its reason there and beside the value; it is not
    made to let a city's search appear."""
    assert TM.lines() == {
        "average_months": 12,
        "min_correlation": 0.90,
        "max_mean_difference": 0.10,
    }
    assert C.pulls()["study_monthly"]["cities"] == {"hk": "hong-kong", "nyc": "new-york"}


@pytest.mark.parametrize(
    "bad",
    [
        {"average_months": 0, "min_correlation": 0.9, "max_mean_difference": 0.1},
        {"average_months": 12, "min_correlation": 0, "max_mean_difference": 0.1},
        {"average_months": 12, "min_correlation": 1.5, "max_mean_difference": 0.1},
        {"average_months": 12, "min_correlation": 0.9, "max_mean_difference": 0},
        {"average_months": 12, "min_correlation": 0.9, "max_mean_difference": 1},
    ],
)
def test_lines_that_would_pass_anything_or_nothing_stop_the_build(monkeypatch, bad):
    monkeypatch.setitem(C.pulls()["study_monthly"], "agreement", bad)
    with pytest.raises(ValueError, match=r"study_monthly\.agreement"):
        TM.lines()


def _rows(cat: str, shares: list[float | None], first: str = "2010-01") -> list[dict]:
    out, month = [], first
    for s in shares:
        out.append({"category": cat, "month": month, "share": math.nan if s is None else s})
        month = _next(month)
    return out


RULE = {"average_months": 12, "min_correlation": 0.90, "max_mean_difference": 0.10}
WAVE = [0.10 + 0.04 * math.sin(i / 7) + 0.0005 * i for i in range(120)]


def test_agreement_passes_a_series_set_against_itself():
    a = TM.agreement(_rows("housing", WAVE), _rows("housing", WAVE), ["housing"], RULE)
    assert a["passes"] and a["months"] == ["2010-01", "2019-12"]
    assert a["sets"]["housing"] == {
        "months_compared": 120,
        "averages_compared": 109,
        "correlation": 1.0,
        "mean_ratio": 1.0,
        "passes": True,
    }


@pytest.mark.parametrize(("factor", "passes"), [(1.10, True), (1.1001, False), (0.90, True)])
def test_the_mean_line_is_ten_percent_either_way(factor, passes):
    new = [s * factor for s in WAVE]
    a = TM.agreement(_rows("housing", WAVE), _rows("housing", new), ["housing"], RULE)
    assert a["sets"]["housing"]["correlation"] == 1.0
    assert a["sets"]["housing"]["passes"] is passes and a["passes"] is passes


def test_a_series_that_moves_another_way_misses_the_correlation_line():
    other = [0.10 + 0.04 * math.cos(i / 7) + 0.0005 * i for i in range(120)]
    a = TM.agreement(_rows("housing", WAVE), _rows("housing", other), ["housing"], RULE)
    s = a["sets"]["housing"]
    assert s["correlation"] < 0.90 and abs(s["mean_ratio"] - 1) < 0.10 and not s["passes"]
    (line,) = TM.missed(a, {"housing": "Housing"})
    assert line.startswith("Housing (correlation ") and "line 0.9" in line


def test_one_set_that_misses_fails_the_city_and_a_set_not_compared_decides_nothing():
    old = _rows("housing", WAVE) + _rows("health", WAVE) + _rows("education", WAVE)
    new = (
        _rows("housing", WAVE)
        + _rows("health", [s * 1.5 for s in WAVE])
        + _rows("education", [s * 3 for s in WAVE])
    )
    assert TM.agreement(old, new, ["housing"], RULE)["passes"]
    a = TM.agreement(old, new, ["housing", "health"], RULE)
    assert not a["passes"] and a["sets"]["housing"]["passes"]
    assert "education" not in a["sets"]
    assert TM.missed(a) == ["health (mean share 1.5000 of the study's, line within 10%)"]


def test_too_few_months_or_no_movement_is_not_agreement():
    """Fewer than three averages, a flat series, or nothing to compare at all: no answer, and
    no answer is not a pass."""
    short = TM.agreement(
        _rows("housing", WAVE[:13]), _rows("housing", WAVE[:13]), ["housing"], RULE
    )
    assert short["sets"]["housing"]["averages_compared"] == 2 and not short["passes"]
    flat = TM.agreement(
        _rows("housing", [0.1] * 60), _rows("housing", [0.1] * 60), ["housing"], RULE
    )
    assert flat["sets"]["housing"]["correlation"] is None and not flat["passes"]
    assert TM.missed(flat) == ["housing could not be compared (60 months in common)"]
    assert not TM.agreement(_rows("housing", WAVE), _rows("housing", WAVE), [], RULE)["passes"]


def test_an_average_is_made_only_from_twelve_calendar_months_in_a_row():
    """A month without shares (Economy read zero) breaks the run: no average spans it."""
    holed = list(WAVE)
    holed[30] = None
    a = TM.agreement(_rows("housing", WAVE), _rows("housing", holed), ["housing"], RULE)
    s = a["sets"]["housing"]
    assert s["months_compared"] == 119 and s["averages_compared"] == 109 - 12


# -- the plan -----------------------------------------------------------------------------------
def test_the_plan_asks_for_the_studys_three_requests_in_hong_kong_and_new_york():
    terms = load.search_term_sets()
    plan = P.build_plan()
    mine = [j for j in plan["jobs"] if j["phase"] == "share" and j["geo"] in ("HK", "US-NY-501")]
    assert sorted((j["geo"], j["request"]) for j in mine) == [
        (geo, req) for geo in ("HK", "US-NY-501") for req in "ABC"
    ]
    for j in mine:
        code = "hk" if j["geo"] == "HK" else "nyc"
        assert j["asked"] is True
        assert j["categories"] == terms["requests"][j["request"]]
        assert j["items"] == [terms["sets"][code][c] for c in j["categories"]]
        assert j["area"] == terms["geo_labels"][code]
        assert j["cities"] == ["hong-kong" if code == "hk" else "new-york"]
        assert j["id"] == P.job_id(j["geo"], j["request"], j["items"])
        assert "date=" + plan["date_range"].replace(" ", "%20") in j["url"]
    # London's area fails the search gate: it is not pulled
    assert not [j for j in plan["jobs"] if "london" in j["cities"]]
    # and they are the plan on disk
    on_disk = json.loads((C.INPUTS_DIR / "plan.json").read_text(encoding="utf-8"))
    assert {j["id"] for j in mine} <= {j["id"] for j in on_disk["jobs"]}


def test_a_city_taken_out_of_study_monthly_is_not_pulled(monkeypatch):
    monkeypatch.setitem(C.pulls()["study_monthly"], "cities", {"hk": "hong-kong"})
    geos = {j["geo"] for j in P.build_plan()["jobs"] if j["request"] == "C"}
    assert geos == {"HK"}
    assert TM.read("new-york") is None


# -- the build ----------------------------------------------------------------------------------
def test_with_no_download_of_the_requests_the_file_is_the_studys_table(raw, ctx):
    """An empty raw folder: the study's published shares, and no word of monthly downloads."""
    doc = _study(ctx, "hk")
    assert doc["months"][0] == "2004-01" and doc["months"][-1] == STUDY_LAST
    assert "study_agreement" not in doc["method"]
    assert doc["method"]["retrieved_between"] == ["2026-11-17", "2026-11-18"]
    assert doc["provenance"]["basis"] == "study"
    assert "No new data were pulled" in doc["provenance"]["note"]
    published = {
        (r["category"], r["month"]): r["share"] for r in load.search_rows() if r["city"] == "hk"
    }
    for k, c in doc["categories"].items():
        for month, share in zip(doc["months"], c["share"], strict=True):
            want = published[(k, month)]
            assert (share is None) == math.isnan(want), (k, month)
            assert share is None or abs(share - want) <= 1e-9, (k, month)
    assert sorted(k for k, c in doc["categories"].items() if c["published"]) == [
        "cost_of_living",
        "economy",
        "environment",
        "governance",
        "health",
        "housing",
    ]


@pytest.mark.parametrize(
    ("requests", "days"),
    [
        (("A", "B"), DAYS),  # the third request has no download yet
        (("A", "B", "C"), DAYS[:1]),  # one download each
        (("A", "B", "C"), ("2027-01-03T10:00:00Z", "2027-01-03T20:00:00Z")),  # ten hours apart
    ],
)
def test_until_all_three_requests_are_complete_the_file_is_the_studys(raw, ctx, requests, days):
    was = _study(ctx, "hk")
    write_downloads(raw, "hk", requests=requests, days=days)
    doc = study_build.build_search(ctx, "hk")
    assert doc["months"][-1] == STUDY_LAST and "study_agreement" not in doc["method"]
    assert doc["method"]["retrieved_between"] == was["method"]["retrieved_between"]
    assert all(c["share"] == was["categories"][k]["share"] for k, c in doc["categories"].items())
    # the downloads are named: they were read for the start month, and gave no figure
    note = doc["provenance"]["note"]
    assert doc["provenance"]["basis"] == "study"
    assert "give no figure in this file: there are not yet two downloads of one range" in note
    listed = [p for p in doc["provenance"]["inputs"] if p.startswith("pipeline/inputs/search/")]
    assert len(listed) == len(requests) * len(days)


def test_complete_downloads_that_agree_take_the_place_of_the_studys_table(raw, ctx):
    """The same cells as the study's downloads with November and December added: every line
    is met exactly, the file runs to December, and the months the study has are unchanged."""
    was = _study(ctx, "hk")
    write_downloads(raw, "hk")
    doc = study_build.build_search(ctx, "hk")
    n = len(was["months"])
    assert doc["months"][:n] == was["months"] and doc["months"][n:] == ["2026-11", "2026-12"]
    assert doc["method"]["date_range"] == "2004-01-01 2026-12-31"
    assert doc["method"]["retrieved_between"] == ["2027-01-03", "2027-01-04"]
    assert doc["method"]["pulls_averaged"] == 2
    assert doc["method"]["term_sets_in_denominator"] == 12
    assert doc["method"]["start"]["month"] == "2004-01"
    agree = doc["method"]["study_agreement"]
    assert agree["passes"] and agree["months"] == ["2004-01", STUDY_LAST]
    assert agree["average_months"] == 12 and agree["min_correlation"] == 0.9
    # the sets compared are the ones the study's table publishes
    assert sorted(agree["sets"]) == sorted(
        k for k, c in was["categories"].items() if c["published"]
    )
    assert all(s == {**s, "correlation": 1.0, "mean_ratio": 1.0} for s in agree["sets"].values())
    for k, c in doc["categories"].items():
        old = was["categories"][k]
        assert c["published"] == old["published"], k
        assert c["request"] == old["request"], k
        assert len(c["share"]) == n + 2
        for mine, theirs in zip(c["share"][:n], old["share"], strict=True):
            assert (mine is None) == (theirs is None)
            assert mine is None or abs(mine - theirs) <= 1e-9, k
        assert c["share"][-1] is not None
    assert len(doc["not_shown"]["share"]) == n + 2
    p = doc["provenance"]
    assert p["basis"] == "pipeline"
    assert "downloaded for v3 between 2027-01-03 and 2027-01-04" in p["note"]
    assert "the study's term sets and the study's arithmetic" in p["note"]
    assert sum(x.startswith("pipeline/inputs/search/raw/HK_") for x in p["inputs"]) == 6


def test_downloads_that_miss_a_line_keep_the_studys_table_whole(raw, ctx):
    """Housing reads a third higher in the new downloads than in the study's: its mean share
    is more than 10% off. The whole city keeps the study's table, and the file says why."""

    def more_housing(cat, _month, value):
        return min(100.0, round(value * 1.5)) if cat == "housing" and value >= 1 else value

    was = _study(ctx, "hk")
    write_downloads(raw, "hk", change=more_housing)
    doc = study_build.build_search(ctx, "hk")
    assert doc["months"] == was["months"]
    assert all(c["share"] == was["categories"][k]["share"] for k, c in doc["categories"].items())
    assert doc["method"]["retrieved_between"] == was["method"]["retrieved_between"]
    agree = doc["method"]["study_agreement"]
    assert not agree["passes"]
    assert not agree["sets"]["housing"]["passes"]
    assert abs(agree["sets"]["housing"]["mean_ratio"] - 1) > 0.10
    note = doc["provenance"]["note"]
    assert doc["provenance"]["basis"] == "study"
    assert "they did not agree closely enough with the study's published shares" in note
    assert "Housing (" in note and "mean share" in note
    assert (
        sum(x.startswith("pipeline/inputs/search/raw/HK_") for x in doc["provenance"]["inputs"])
        == 6
    )


def test_a_newer_range_that_is_not_complete_leaves_the_last_complete_one(raw, ctx, monkeypatch):
    """December's downloads are complete and agree. January's first download of each request
    changes nothing until the second is in (the pipeline's rule for every city)."""
    write_downloads(raw, "hk")
    write_downloads(raw, "hk", through="2027-01", days=("2027-02-03T10:00:00Z",))
    monkeypatch.setitem(C.pulls(), "staged_through", "2027-02-04T00:00:00Z")
    doc = study_build.build_search(ctx, "hk")
    assert doc["months"][-1] == "2026-12"
    assert doc["method"]["retrieved_between"] == ["2027-01-03", "2027-01-04"]
    # all nine downloads were read for the start month, and are listed
    assert (
        sum(x.startswith("pipeline/inputs/search/raw/HK_") for x in doc["provenance"]["inputs"])
        == 9
    )


def test_downloads_past_the_staging_point_are_not_read(raw, ctx, monkeypatch):
    write_downloads(raw, "hk")
    monkeypatch.setitem(C.pulls(), "staged_through", "2027-01-03T23:00:00Z")
    doc = study_build.build_search(ctx, "hk")
    assert doc["months"][-1] == STUDY_LAST and "study_agreement" not in doc["method"]
    listed = [p for p in doc["provenance"]["inputs"] if "raw/HK_" in p]
    assert len(listed) == 3  # the first day's, read for the start month


def test_a_download_that_names_another_area_stops_the_build(raw, ctx):
    write_downloads(raw, "hk", label="Macao")
    with pytest.raises(ValueError, match="names another area"):
        study_build.build_search(ctx, "hk")


def test_new_york_goes_the_same_way_and_london_is_left_alone(raw, ctx):
    was = _study(ctx, "nyc")
    assert sum(c["published"] for c in was["categories"].values()) == 8
    write_downloads(raw, "nyc")
    doc = study_build.build_search(ctx, "nyc")
    assert doc["months"][-1] == "2026-12" and doc["method"]["study_agreement"]["passes"]
    assert len(doc["method"]["study_agreement"]["sets"]) == 8
    london = study_build.build_search(ctx, "london")
    assert london["months"][-1] == STUDY_LAST and "study_agreement" not in london["method"]
    assert london["provenance"]["basis"] == "study"
    assert "No new data were pulled" in london["provenance"]["note"]
    assert TM.read("london") is None


# -- what the job is told ----------------------------------------------------------------------
def test_the_report_names_each_city_and_why_it_keeps_the_studys_table(raw, ctx, monkeypatch):
    """`search study`: a line for each city, the words before the colon naming the city and,
    where it keeps the study's table, the reason. The job says each such name once a month."""
    lines = study_build.monthly_report(ctx=ctx)
    assert [x.split(":")[0] for x in lines] == [
        "hong-kong, nothing staged",
        "new-york, nothing staged",
    ]
    assert lines == study_build.monthly_report(kept=True, ctx=ctx)
    # the stale rule's own day: October's data, one month's lag, one month's grace
    assert all(
        "end in 2026-10 and count as stale at a refresh after 2027-01-31" in x for x in lines
    )

    def more_housing(cat, _month, value):
        return min(100.0, round(value * 1.5)) if cat == "housing" and value >= 1 else value

    monkeypatch.setitem(C.pulls(), "date_range", "2004-01-01 2026-12-31")
    write_downloads(raw, "hk", change=more_housing)
    write_downloads(raw, "nyc", requests=("A",))
    write_downloads(raw, "nyc", requests=("B",), days=DAYS[:1])
    hk, ny = study_build.monthly_report(kept=True, ctx=ctx)
    assert hk.startswith("hong-kong, downloads do not agree: keeps the study's data")
    assert "The downloads of 2027-01-03 to 2027-01-04, which cover the months to 2026-12" in hk
    assert "Housing (mean share " in hk and "line within 10%" in hk
    assert ny.startswith("new-york, requests not complete: keeps the study's data")
    assert "(staged downloads of the range to 2026-12: A 2, B 1, C 0)" in ny


def test_the_report_says_a_city_is_on_the_months_downloads_and_kept_says_nothing(raw, ctx):
    write_downloads(raw, "hk")
    write_downloads(raw, "nyc")
    hk, ny = study_build.monthly_report(ctx=ctx)
    assert hk.startswith(
        "hong-kong: built from the downloads of 2027-01-03 to 2027-01-04, which cover "
        "2004-01 to 2026-12. They agree with the study's shares in the 6 term sets compared "
        "(lowest correlation 1.0000, mean shares 1.0000 to 1.0000 of the study's)"
    )
    assert ny.startswith("new-york: built from the downloads of 2027-01-03 to 2027-01-04")
    assert "the 8 term sets compared" in ny
    assert study_build.monthly_report(kept=True, ctx=ctx) == []
