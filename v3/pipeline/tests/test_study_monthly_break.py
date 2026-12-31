"""Break pass on Hong Kong's and New York's monthly pulls (DECISIONS.md, 2026-12-30, "Hong Kong
and New York monthly, after the break and security pass").

Written by a thread that built none of it. Each test here states one thing that was tried
against the build as handed over. Where the build was at fault the test failed first and the
fix followed; the others record that the build held.

The downloads are made the way test_study_monthly.py makes them: the study's own raw downloads
written again as Trends CSV files, with cells changed where a test says so. Nothing asks
Google anything.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from och_pipeline import contract
from och_pipeline.search import build as B
from och_pipeline.search import config as C
from och_pipeline.search import plan as P
from och_pipeline.search.trends_csv import parse
from och_pipeline.study import build as study_build
from och_pipeline.study import load
from och_pipeline.study import trends_monthly as TM

from . import test_data_files as data_files
from . import test_gates_and_io as pins
from .test_study_monthly import RULE, STAGED, WAVE, _rows, _study, write_downloads


@pytest.fixture
def raw(tmp_path, monkeypatch):
    """An empty raw folder in place of the repository's, staged through 5 January 2027 (the
    fixture of test_study_monthly.py)."""
    folder = tmp_path / "raw"
    folder.mkdir()
    (folder / "manifest.csv").write_text(",".join(B.MANIFEST_FIELDS) + "\n", encoding="utf-8")
    monkeypatch.setattr(C, "RAW_DIR", folder)
    monkeypatch.setitem(C.pulls(), "staged_through", STAGED)
    return folder


@pytest.fixture(scope="module")
def ctx():
    return study_build.Context()


STUDY_RAW = Path(C.INPUTS_DIR).parent / "study_trends"


# -- the requests are the study's, in the form Google answered them ------------------------------
def test_the_studys_real_downloads_read_as_the_plans_six_requests():
    """The only real downloads of these requests are the study's twelve files. Each has to
    read as the plan's job for its city and request (the same items in the same order, the
    area's name as Google wrote it), or the first real download of January would be refused
    as "not its job's request" and stop the month's build for every city."""
    jobs = {j["id"]: j for j in P.build_plan()["jobs"]}
    values = load.trends_downloads()
    read = 0
    for spec in TM.cities().values():
        for req, (cats, items) in spec["requests"].items():
            job = jobs[P.job_id(spec["geo"], req, items)]
            assert (job["phase"], job["asked"], job["categories"]) == ("share", True, cats)
            files = sorted(STUDY_RAW.glob(f"{spec['code']}_{req}_*.csv"))
            assert len(files) == 2
            for i, f in enumerate(files):
                got = parse(f.read_text(encoding="utf-8"), job["items"], job["categories"])
                assert got.label == spec["label"]
                assert got.values == values[(spec["code"], req)][i]
                read += 1
    assert read == 12


# -- the pass lines are the lines as written ------------------------------------------------------
def _with_correlation(lo: float, hi: float) -> list[float]:
    """WAVE with enough of another movement mixed in that the 12-month averages of the two
    correlate between ``lo`` and ``hi``. The mean is left where it was."""
    other = [math.cos(i / 3.1) for i in range(len(WAVE))]
    low, high = 0.0, 1.0
    for _ in range(200):
        mid = (low + high) / 2
        new = [w + mid * o for w, o in zip(WAVE, other, strict=True)]
        shift = sum(new) / len(new) - sum(WAVE) / len(WAVE)
        new = [v - shift for v in new]
        a = _averages(WAVE)
        b = _averages(new)
        r = _corr(a, b)
        if lo <= r < hi:
            return new
        if r >= hi:
            low = mid
        else:
            high = mid
    raise AssertionError("no such series")


def _averages(xs: list[float], k: int = 12) -> list[float]:
    return [sum(xs[i - k + 1 : i + 1]) / k for i in range(k - 1, len(xs))]


def _corr(a: list[float], b: list[float]) -> float:
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b, strict=True))
    den = math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))
    return num / den


def test_a_correlation_a_hair_under_the_line_does_not_pass():
    """The line is "at least 0.90". As handed over the figure was rounded to four decimals
    and then judged, so 0.89996 was stored as 0.9 and passed. The stored figure now never
    reads better than the true one: it is cut, not rounded, and what is stored is what is
    judged."""
    new = _with_correlation(0.89995, 0.90)
    true = _corr(_averages(WAVE), _averages(new))
    assert 0.89995 <= true < 0.90
    s = TM.agreement(_rows("housing", WAVE), _rows("housing", new), ["housing"], RULE)["sets"][
        "housing"
    ]
    assert s["correlation"] < 0.90 and s["correlation"] <= true
    assert not s["passes"]


def test_a_correlation_on_the_line_or_a_hair_over_passes():
    new = _with_correlation(0.90, 0.90005)
    s = TM.agreement(_rows("housing", WAVE), _rows("housing", new), ["housing"], RULE)["sets"][
        "housing"
    ]
    assert s["correlation"] == 0.9 and s["passes"]


@pytest.mark.parametrize(
    ("factor", "stored", "passes"),
    [
        (1.10004, 1.1001, False),  # was stored as 1.1 and passed
        (0.89996, 0.8999, False),  # was stored as 0.9 and passed
        (1.09996, 1.1, True),
        (0.90004, 0.9, True),
        (1.10, 1.1, True),
        (0.90, 0.9, True),
        (1.0, 1.0, True),
    ],
)
def test_a_mean_share_a_hair_outside_ten_percent_does_not_pass(factor, stored, passes):
    """The line is "within 10%". The stored ratio is taken away from 1 to four decimals, so
    it never reads closer to the study's than the true one, and what is stored is judged."""
    new = [s * factor for s in WAVE]
    a = TM.agreement(_rows("housing", WAVE), _rows("housing", new), ["housing"], RULE)
    s = a["sets"]["housing"]
    assert s["mean_ratio"] == stored
    assert s["passes"] is passes
    if not passes:
        assert TM.missed(a) == [
            f"housing (mean share {stored:.4f} of the study's, line within 10%)"
        ]


def test_every_set_that_does_not_pass_is_given_a_reason():
    """`missed` is what the issue and the file's note quote. A set that does not pass never
    comes out of it with empty brackets."""
    for new in (
        _with_correlation(0.89995, 0.90),
        [s * 1.10004 for s in WAVE],
        [s * 0.89996 for s in WAVE],
    ):
        a = TM.agreement(_rows("housing", WAVE), _rows("housing", new), ["housing"], RULE)
        assert not a["passes"]
        (line,) = TM.missed(a)
        assert "()" not in line and ("correlation" in line or "mean share" in line)


# -- a term set gained or lost is said -------------------------------------------------------------
def _quiet_months(code: str, request: str, cat: str, n: int) -> set[str]:
    """The ``n`` months in which the set reads lowest, and above zero, in both of the study's
    downloads of its request."""
    first, second = load.trends_downloads()[(code, request)]
    above = [m for m in sorted(first) if first[m][cat] > 0 and second[m][cat] > 0]
    return set(sorted(above, key=lambda m: (first[m][cat] + second[m][cat], m))[:n])


def _zero_months(code: str, request: str, cat: str) -> list[str]:
    """The months in which the set reads zero in either of the study's downloads."""
    first, second = load.trends_downloads()[(code, request)]
    return [m for m in sorted(first) if first[m][cat] == 0 or second[m][cat] == 0]


def test_hong_kongs_health_is_three_zero_months_from_its_check():
    """Why the next two tests matter. On the study's table Hong Kong's Health reads zero in
    25 of 274 months and Housing in 23; the check allows a tenth. A new pair of downloads is a
    new sample, and the study's own two downloads of Health read zero in 18 and in 23 months.
    Three more zero months in 276 and Health is not shown."""
    assert len(_zero_months("hk", "B", "health")) == 25
    assert len(_zero_months("hk", "A", "housing")) == 23
    assert 25 / 274 <= 0.10 < 28 / 276


def test_a_term_set_the_downloads_take_away_is_named_in_the_report(raw, ctx):
    """Health reads zero in six more months of the new downloads. The shares still agree with
    the study's, so the file is built from the downloads, and under the same check as every
    city Health is then not shown. As handed over the report said only that the downloads
    agree in the six sets compared. `search compare` cannot say it either: it reads
    staged/search/, where Hong Kong has no file."""
    gone = _quiet_months("hk", "B", "health", 6)

    def fewer(cat, month, value):
        return 0.0 if cat == "health" and month in gone else value

    was = _study(ctx, "hk")
    assert was["categories"]["health"]["published"]
    write_downloads(raw, "hk", change=fewer)
    doc = study_build.build_search(ctx, "hk")
    assert doc["provenance"]["basis"] == "pipeline" and doc["method"]["study_agreement"]["passes"]
    assert not doc["categories"]["health"]["published"] and doc["categories"]["health"]["sparse"]
    (line,) = [x for x in study_build.monthly_report(ctx=ctx) if x.startswith("hong-kong")]
    assert "They agree with the study's shares in the 6 term sets compared" in line
    assert (
        "5 term sets are shown, 6 on the study's table. No longer shown: Health (it reads zero "
        "in 31 of 276 months; the check allows 10%)."
    ) in line
    # a city that keeps all its sets says so in a few words
    write_downloads(raw, "nyc")
    (ny,) = [x for x in study_build.monthly_report(ctx=ctx) if x.startswith("new-york")]
    assert ny.endswith("The same 8 term sets are shown as on the study's table.")


def test_a_term_set_the_downloads_bring_in_is_named_and_said_to_be_uncompared(raw, ctx):
    """Safety is not shown on the study's table (zero in 31 of 274 months), so it is not one
    of the sets compared. If the new downloads read zero in fewer months it is shown, under
    the gates like any city's set, without having been set against the study's
    (DECISIONS.md says so). The report names it."""
    zeros = set(_zero_months("hk", "A", "safety")[:8])

    def more(cat, month, value):
        return 0.5 if cat == "safety" and month in zeros and value == 0 else value

    was = _study(ctx, "hk")
    assert not was["categories"]["safety"]["published"]
    write_downloads(raw, "hk", change=more)
    doc = study_build.build_search(ctx, "hk")
    assert doc["provenance"]["basis"] == "pipeline"
    assert doc["categories"]["safety"]["published"]
    assert "safety" not in doc["method"]["study_agreement"]["sets"]
    (line,) = [x for x in study_build.monthly_report(ctx=ctx) if x.startswith("hong-kong")]
    assert (
        "7 term sets are shown, 6 on the study's table. Shown now, and not compared with the "
        "study's: Safety."
    ) in line


# -- downloads that hold less than the study's ----------------------------------------------------
def test_a_month_without_shares_at_the_end_is_a_gap_and_the_build_goes_on(raw, ctx):
    """Economy reads zero in December in both downloads of request B, so December has no
    shares (the study's rule). The file is still built from the downloads, December is null
    for every set, and nothing breaks: what the build makes still meets the contract."""

    def no_economy(cat, month, value):
        return 0.0 if cat == "economy" and month == "2026-12" else value

    write_downloads(raw, "hk", requests=("A", "C"))
    write_downloads(raw, "hk", requests=("B",), change=no_economy)
    doc = study_build.build_search(ctx, "hk")
    assert doc["provenance"]["basis"] == "pipeline" and doc["months"][-1] == "2026-12"
    assert all(
        c["share"][-1] is None and c["share"][-2] is not None for c in doc["categories"].values()
    )
    assert doc["not_shown"]["share"][-1] is None
    assert not contract._schema_problems("search/hong-kong.json", doc, "search")
    assert not contract.validate_doc("search/hong-kong.json", doc)


# -- running it twice, and more downloads than two ------------------------------------------------
def test_building_twice_gives_the_same_file_and_the_same_report(raw, ctx):
    write_downloads(raw, "hk")
    one = study_build.build_search(ctx, "hk")
    two = study_build.build_search(ctx, "hk")
    assert one == two
    assert study_build.monthly_report(ctx=ctx) == study_build.monthly_report(ctx=ctx)


def test_a_third_download_of_a_range_is_averaged_with_the_other_two(raw, ctx):
    """A round that ran twice, or a job asked a third time: three downloads of one range are
    all read, and the file still agrees with the study's (each is one of the study's own)."""
    write_downloads(raw, "hk")
    write_downloads(raw, "hk", days=("2027-01-04T20:00:00Z",))
    doc = study_build.build_search(ctx, "hk")
    assert doc["method"]["pulls_averaged"] == 3 and doc["provenance"]["basis"] == "pipeline"
    assert doc["method"]["retrieved_between"] == ["2027-01-03", "2027-01-04"]
    assert doc["method"]["study_agreement"]["passes"]


def test_one_download_cut_short_stops_the_build_and_names_the_city(raw, ctx):
    """A download of the newest range that lacks a month the others have (cut off, or made
    over another start) is not averaged with them. The build stops and says which city, as
    it does for every other city's shared requests."""
    write_downloads(raw, "hk")
    spec = TM.cities()["hong-kong"]
    jid = P.job_id(spec["geo"], "B", spec["requests"]["B"][1])
    path = sorted((raw / jid).glob("*.csv"))[0]
    lines = path.read_text(encoding="utf-8").split("\n")
    cut = "\n".join(x for x in lines if not x.startswith("2015-06,"))
    path.write_text(cut, encoding="utf-8")
    with pytest.raises(ValueError, match="hong-kong: the downloads of the range to 2026-12"):
        study_build.build_search(ctx, "hk")


def test_downloads_that_all_start_later_than_the_studys_are_not_built_from(raw, ctx, monkeypatch):
    """Only the months both tables hold are compared, so six downloads that all start in 2010
    agree with the study's shares month for month and meet both lines. They are still not
    built from. The city's start month is read from the study's own downloads as well, which
    read above zero from January 2004, and a table that starts later stops the build with
    the city's name, as a download cut short does."""
    from . import test_study_monthly as builders

    whole = builders.study_download

    def later(code, request, which, through, change=None):
        head, rows = whole(code, request, which, through, change).split("\nMonth,")
        first, *rest = rows.split("\n")
        return head + "\nMonth," + "\n".join([first, *(r for r in rest if r[:7] >= "2010-01")])

    monkeypatch.setattr(builders, "study_download", later)
    write_downloads(raw, "hk")
    monthly = TM.read("hong-kong")
    assert min(r["month"] for r in monthly.rows) == "2010-01"
    study = [r for r in load.search_rows() if r["city"] == "hk"]
    assert TM.agreement(study, monthly.rows, ["economy", "housing"], RULE)["passes"]
    with pytest.raises(ValueError, match="hong-kong: the search data start in 2010-01"):
        study_build.build_search(ctx, "hk")


def test_the_index_of_a_file_built_from_downloads_is_read_from_those_downloads(
    raw, ctx, monkeypatch
):
    """Found by planting a fault and looking for the test that fails: with the index still
    read from the study's downloads while the shares came from v3's, none did. On today's
    data no set of either city carries an index of a shared request (each is too coarse, and
    every index shown comes from the set's own request), so the fault changed no file. With
    the floor out of the way every set carries the shared request's index, and it has to be
    the new downloads', month for month, through the last month they cover."""
    monkeypatch.setitem(C.pulls(), "index_min_median", 0.0)
    moved = ("health", "2015-06")

    def change(cat, month, value):
        return value + 1 if (cat, month) == moved and 1 <= value < 100 else value

    write_downloads(raw, "hk", change=change)
    doc = study_build.build_search(ctx, "hk")
    assert doc["provenance"]["basis"] == "pipeline" and doc["months"][-1] == "2026-12"
    monthly = TM.read("hong-kong")
    studys = load.trends_downloads()
    for k, c in doc["categories"].items():
        first = c["request"].split("+")[0]
        assert c["index_request"] == first, k
        new = [x.download.values for x in monthly.pulls[first]]
        want = [round(sum(d[m][k] for d in new) / len(new), 6) for m in doc["months"]]
        assert [round(v, 6) for v in c["index"]] == want, k
        assert c["index"][-1] is not None, k  # the study's downloads end in 2026-10
    cat, month = moved
    first = doc["categories"][cat]["request"].split("+")[0]
    old = [d[month][cat] for d in studys[("hk", first)]]
    assert all(1 <= v < 100 for v in old)  # so the cell was moved in both new downloads
    at = doc["months"].index(month)
    assert doc["categories"][cat]["index"][at] == pytest.approx(sum(old) / len(old) + 1)


def test_a_file_that_says_it_agrees_against_its_own_figures_is_caught(raw, ctx):
    """Found by planting a fault: a comparison that says "passes" whatever it found. The
    tests of the comparison failed, but no test that reads the built files did. The data
    tests now read the recorded comparison as a reader would (test_data_files.py). Here that
    check is held to a file that misses a line, to one that meets them, and to each with its
    word changed."""
    check = data_files._agreement_says_what_its_figures_say

    def third_higher(cat, month, value):
        return min(100, round(value * 1.35)) if cat == "housing" and value >= 1 else value

    write_downloads(raw, "hk", change=third_higher)
    missed = study_build.build_search(ctx, "hk")["method"]["study_agreement"]
    assert not missed["passes"] and not missed["sets"]["housing"]["passes"]
    check(missed, "hong-kong")
    for wrong in (
        {**missed, "passes": True},
        {
            **missed,
            "sets": {**missed["sets"], "housing": {**missed["sets"]["housing"], "passes": True}},
        },
        {**missed, "max_mean_difference": 0.5},
    ):
        with pytest.raises(AssertionError):
            check(wrong, "hong-kong")


def test_a_file_that_agrees_is_read_the_same_way(raw, ctx):
    write_downloads(raw, "hk")
    met = study_build.build_search(ctx, "hk")["method"]["study_agreement"]
    assert met["passes"]
    data_files._agreement_says_what_its_figures_say(met, "hong-kong")
    with pytest.raises(AssertionError):
        data_files._agreement_says_what_its_figures_say({**met, "passes": False}, "hong-kong")


# -- the job's own pull request runs the repository's tests on the month's data ----------------
def _a_month(built, doc, listed=None) -> dict:
    """Every built file, with Hong Kong's search file as ``doc`` and the city list naming the
    term sets that file shows (or ``listed``)."""
    cities = json.loads(built["cities.json"])
    (hk,) = [c for c in cities["cities"] if c["id"] == "hong-kong"]
    shown = [k for k, c in doc["categories"].items() if c["published"]]
    hk["voices"]["search"]["issues_published"] = shown if listed is None else listed
    # A month whose downloads came in: the voice is shown if any set is, whatever the stored
    # data says (on 3 February 2027 the stored study pulls are past their expected update, and
    # without new downloads Hong Kong's search is hidden).
    hk["voices"]["search"]["published"] = bool(hk["voices"]["search"]["issues_published"])
    return {**built, "cities.json": json.dumps(cities), "search/hong-kong.json": json.dumps(doc)}


def test_the_three_city_pins_hold_in_a_month_whose_downloads_take_a_term_set_away(raw, ctx, built):
    """`test_what_the_three_cities_measure` pinned the six term sets Hong Kong's search shows
    and New York's eight. Those are the study's table. A file built from a month's downloads
    shows the sets that pass the gates on those downloads, and Health is three zero months
    from its check, so one ordinary month takes it away. The job's pull request would then
    fail its checks twice and not merge, and every city's search would wait on a test that
    names two (a ninth test of the kind the build found eight of)."""
    gone = _quiet_months("hk", "B", "health", 6)
    write_downloads(raw, "hk", change=lambda cat, m, v: 0.0 if cat == "health" and m in gone else v)
    doc = study_build.build_search(ctx, "hk")
    assert doc["provenance"]["basis"] == "pipeline"
    assert not doc["categories"]["health"]["published"]
    pins.test_what_the_three_cities_measure(_a_month(built, doc))


def test_the_three_city_pins_still_fail_where_the_list_and_the_file_disagree(raw, ctx, built):
    """What the restated pin still catches. On the study's table the sets are the pinned
    ones and nothing else. On a month's downloads the city list names the sets the search
    file shows, each of which passes its own checks, and the file says the downloads agree
    with the study's."""
    was = _study(ctx, "hk")
    five = ["economy", "housing", "environment", "cost_of_living", "governance"]
    pins.test_what_the_three_cities_measure(_a_month(built, was))
    with pytest.raises(AssertionError):  # the study's table, one set short
        pins.test_what_the_three_cities_measure(_a_month(built, was, five))
    write_downloads(raw, "hk")
    doc = study_build.build_search(ctx, "hk")
    pins.test_what_the_three_cities_measure(_a_month(built, doc))
    with pytest.raises(AssertionError):  # the list names a set the file does not show
        pins.test_what_the_three_cities_measure(_a_month(built, doc, [*five, "health", "safety"]))
    with pytest.raises(AssertionError):  # the list leaves out a set the file shows
        pins.test_what_the_three_cities_measure(_a_month(built, doc, five))
    unsaid = json.loads(json.dumps(doc))
    unsaid["method"]["study_agreement"]["passes"] = False
    with pytest.raises(AssertionError):  # built from downloads that do not agree
        pins.test_what_the_three_cities_measure(_a_month(built, unsaid))
    forced = json.loads(json.dumps(doc))
    forced["categories"]["safety"]["published"] = True
    with pytest.raises(AssertionError):  # a set shown though its own checks fail
        pins.test_what_the_three_cities_measure(_a_month(built, forced))


def test_the_data_tests_hold_in_a_month_with_a_third_download_of_a_request(raw, ctx, built):
    """The monthly job stops at two downloads of a request. A round started without its
    setting goes on to a third (``pulls_target``), and the build averages all three. The test
    that holds the study cities' search files to their sources said "two downloads", so the
    job's pull request would have failed on it."""
    write_downloads(raw, "hk")
    write_downloads(raw, "hk", days=("2027-01-04T20:00:00Z",))
    doc = study_build.build_search(ctx, "hk")
    assert doc["method"]["pulls_averaged"] == 3
    # The data test reads each city's downloads again, from this folder. New York has none
    # here, so its file is built here too: in a month whose committed file comes from
    # downloads, the committed one would be set against a folder that does not hold them.
    new_york = {"search/new-york.json": json.dumps(study_build.build_search(ctx, "nyc"))}
    data_files.test_every_search_share_is_the_studys_or_the_studys_arithmetic_on_v3s_downloads(
        {**_a_month(built, doc), **new_york}
    )
    wrong = json.loads(json.dumps(doc))
    wrong["method"]["pulls_averaged"] = 2
    with pytest.raises(AssertionError):  # the file says fewer downloads than were averaged
        data_files.test_every_search_share_is_the_studys_or_the_studys_arithmetic_on_v3s_downloads(
            {**_a_month(built, wrong), **new_york}
        )


def test_months_the_downloads_give_no_shares_for_are_counted_in_the_report(raw, ctx):
    """Both downloads of request C read nothing before 2011 (a history Google stopped
    serving, say). Economy is then zero in those months in one of its three requests, so no
    set has a share in them. Only the months both tables have shares for are compared, the
    190 that are left agree, and the file is built from the downloads with 84 months empty.
    That is the rule as written on 30 December and it is not changed here. As handed over
    the report gave the first month compared as the month the downloads start in, and did
    not say that 84 of the study's months went uncompared."""
    write_downloads(raw, "hk", requests=("C",), change=lambda c, m, v: 0.0 if m < "2011" else v)
    write_downloads(raw, "hk", requests=("A", "B"))
    doc = study_build.build_search(ctx, "hk")
    agree = doc["method"]["study_agreement"]
    assert doc["provenance"]["basis"] == "pipeline" and agree["months"] == ["2011-01", "2026-10"]
    assert {s["months_compared"] for s in agree["sets"].values()} == {190}
    assert sum(v is None for v in doc["categories"]["housing"]["share"]) == 84
    (line,) = [x for x in study_build.monthly_report(ctx=ctx) if x.startswith("hong-kong")]
    assert "which cover 2004-01 to 2026-12." in line
    assert (
        "Only 190 of the study's 274 months could be compared: the downloads give no shares "
        "for the other 84."
    ) in line
    # every month compared: nothing is added
    write_downloads(raw, "nyc")
    (ny,) = [x for x in study_build.monthly_report(ctx=ctx) if x.startswith("new-york")]
    assert "which cover 2004-01 to 2026-12." in ny and "Only" not in ny
