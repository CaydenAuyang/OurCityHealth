"""Thread 6: search areas, term sets, the pull plan, and averaging pulls into search files."""

import csv
import hashlib
import json
import math
import shutil
import statistics
from pathlib import Path

import pytest

from och_pipeline import config as base_config
from och_pipeline import contract, gazetteer, jsonio
from och_pipeline.search import areas as A
from och_pipeline.search import build as B
from och_pipeline.search import cli
from och_pipeline.search import config as C
from och_pipeline.search import plan as P
from och_pipeline.search import terms as T
from och_pipeline.search.trends_csv import parse


# ---------------------------------------------------------------- config
def test_every_pack_is_complete_and_clean():
    problems = [p for code in C.pack_codes() for p in T.pack_problems(code)]
    assert problems == []


def test_requests_cover_every_search_issue_once():
    p = C.pulls()
    ref = p["reference_set"]
    seen = []
    for cats in p["requests"].values():
        assert cats[0] == ref
        assert len(cats) <= 5  # Trends compares at most five items
        seen += cats[1:]
    assert sorted(seen) == sorted(i for i in T.search_issues() if i != ref)


def test_areas_name_real_cities_and_packs():
    by = gazetteer.by_id()
    allowed = set(base_config.load("gates")["search"]["area_scopes_that_match"])
    for e in C.areas()["areas"]:
        assert e["city"] in by, e["city"]
        assert e["scope"] in {"city", "metro", "region", "country", "narrower", "part"}
        if e["scope"] in allowed and not e.get("study"):
            assert e.get("languages"), e["city"]
            for code in e["languages"]:
                C.pack(code)
        if e["kind"] == "metro":
            assert e["geo"].startswith("US-"), e["city"]
        if e["scope"] == "metro":
            assert "metro" in e["area"], "the page must name the metro"


def test_study_cities_follow_caydens_rule():
    by = {a.city: a for a in A.match_all()}
    assert by["hong-kong"].matches and by["hong-kong"].scope == "city"
    assert by["new-york"].matches and by["new-york"].scope == "metro"
    assert not by["london"].matches  # England is a region
    assert not by["brooklyn"].matches  # a borough belongs to New York City
    assert all(not a.matches for a in by.values() if a.country_code in ("CN", "KP"))


def test_city_sets():
    by = {a.city: a for a in A.matched()}
    cap = C.pulls()["max_terms_per_set"]
    for area in by.values():
        sets = T.city_sets(area)
        assert list(sets) == T.search_issues()
        for issue, terms in sets.items():
            assert 1 <= len(terms) <= cap, (area.city, issue)
            assert len(set(terms)) == len(terms)
            assert len(T.item(terms)) <= C.pulls()["max_item_chars"], (area.city, issue)
    # two languages are taken in turn
    brussels = T.city_sets(by["brussels"])["economy"]
    fr, nl = T.resolved_pack("fr-be")["economy"], T.resolved_pack("nl")["economy"]
    assert brussels[:4] == [fr[0], nl[0], fr[1], nl[1]]
    # a city override wins
    assert T.city_sets(by["tokyo"])["governance"][0] == "都知事"


def test_shared_metros_share_jobs():
    jobs = P.build_plan()["jobs"]
    dfw = [j for j in jobs if j["geo"] == "US-TX-623"]
    assert len(dfw) == 2 + 9 and all(j["cities"] == ["dallas", "fort-worth"] for j in dfw)
    assert len({j["id"] for j in jobs}) == len(jobs)


def test_generated_files_are_current():
    assert cli.REPORT.read_text(encoding="utf-8") == A.report_markdown()
    assert cli.PLAN.read_text(encoding="utf-8") == P.plan_text()


def test_staged_files_are_what_the_pipeline_builds():
    built = B.build_all()
    on_disk = {p.stem: p.read_text(encoding="utf-8") for p in C.STAGED_DIR.glob("*.json")}
    assert on_disk == built


# ---------------------------------------------------------------- CSV and averaging
def _csv(items, label, rows):
    head = "Category: All categories\n\nMonth," + ",".join(f"{i}: ({label})" for i in items)
    return head + "\n" + "\n".join(f"{m}," + ",".join(v) for m, v in rows) + "\n"


def test_parse_reads_lt1_and_refuses_wrong_columns():
    items = ["a + b", "c"]
    text = _csv(items, "Tokyo", [("2004-01", ["10", "<1"]), ("2004-02", ["0", "3"])])
    d = parse(text, items, ["economy", "safety"])
    assert d.label == "Tokyo"
    assert d.values["2004-01"] == {"economy": 10.0, "safety": 0.5}
    with pytest.raises(ValueError):
        parse(text, ["a + b", "d"], ["economy", "safety"])


# Six years, so the made-up city has the five years of data a search voice needs.
MONTHS = [f"{y}-{m:02d}" for y in range(2004, 2010) for m in range(1, 13)]


def _value(job_i, cat_i, month_i, pull):
    if cat_i == 2 and month_i % 5 == 0:
        return "0"  # this set reads zero in one month in five: sparse
    return str(10 + (job_i * 7 + cat_i * 13 + month_i * 3 + pull) % 80)


def _download(raw, job, when, text, name=None):
    """Write one download into a raw folder and return its manifest row."""
    rel = f"{job['id']}/{name or when[:10]}.csv"
    (raw / rel).parent.mkdir(parents=True, exist_ok=True)
    (raw / rel).write_text(text, encoding="utf-8")
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return [job["id"], rel, when, digest, "Tokyo", "ok", ""]


def _add_rows(raw, rows):
    with (raw / "manifest.csv").open("a", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerows(rows)


@pytest.fixture
def tokyo_raw(tmp_path, monkeypatch):
    """Two pulls a day apart for both of Tokyo's jobs."""
    monkeypatch.setitem(C.pulls(), "date_range", "2004-01-01 2009-12-31")
    area = {a.city: a for a in A.matched()}["tokyo"]
    plan = P.build_plan()["jobs"]
    jobs = [j for j in plan if "tokyo" in j["cities"] and j["phase"] == "share"]
    raw = tmp_path / "raw"
    rows = []
    for ji, job in enumerate(jobs):
        for pull, when in enumerate(["2026-12-08T10:00:00Z", "2026-12-09T11:00:00Z"]):
            data = [
                (m, [_value(ji, ci, mi, pull) for ci in range(len(job["items"]))])
                for mi, m in enumerate(MONTHS)
            ]
            rows.append(_download(raw, job, when, _csv(job["items"], "Tokyo", data)))
    with (raw / "manifest.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(B.MANIFEST_FIELDS)
        w.writerows(rows)
    return area, jobs, raw


def test_build_averages_pulls_and_matches_the_contract(tokyo_raw):
    area, jobs, raw = tokyo_raw
    texts = B.build_all(raw)
    assert list(texts) == ["tokyo"]
    doc = json.loads(texts["tokyo"])
    rel = "search/tokyo.json"
    assert contract._schema_problems(rel, doc, "search") == []
    assert contract.validate_doc(rel, doc) == []
    assert doc["method"]["pulls_averaged"] == 2
    assert doc["area"]["trends_label"] == "Tokyo" and doc["area"]["must_be_named"] is False
    # hand-check one ratio: safety in request A, first month, mean of value/economy over pulls
    a = next(j for j in jobs if j["request"] == "A")
    ji, ci = jobs.index(a), a["categories"].index("safety")
    want = sum(float(_value(ji, ci, 0, p)) / float(_value(ji, 0, 0, p)) for p in range(2)) / 2
    assert math.isclose(doc["categories"]["safety"]["ratio_to_reference"][0], want, rel_tol=1e-8)
    # the set's own index: raw value averaged across pulls, with the sample sd between pulls
    vals = [float(_value(ji, ci, 0, p)) for p in range(2)]
    assert math.isclose(doc["categories"]["safety"]["index"][0], sum(vals) / 2, rel_tol=1e-6)
    assert math.isclose(
        doc["categories"]["safety"]["index_pull_sd"][0], statistics.stdev(vals), rel_tol=1e-5
    )
    # economy is the reference, so its ratio is flat but its index is not
    assert set(doc["categories"]["economy"]["ratio_to_reference"]) == {1.0}
    assert len(set(doc["categories"]["economy"]["index"])) > 1
    # shares sum to one every month
    for i in range(len(doc["months"])):
        total = sum(c["share"][i] for c in doc["categories"].values())
        assert math.isclose(total, 1, abs_tol=1e-7)
    # the third column of each request reads zero one month in five: sparse, so unpublished
    for job in jobs:
        cat = job["categories"][2]
        assert doc["categories"][cat]["sparse"] is True
        assert doc["categories"][cat]["published"] is False
    assert doc["categories"]["safety"]["published"] is True


def test_build_needs_enough_pulls_on_separate_days(tokyo_raw, monkeypatch):
    area, jobs, raw = tokyo_raw
    monkeypatch.setitem(C.pulls(), "pulls_min", 3)
    assert B.build_all(raw) == {}
    monkeypatch.setitem(C.pulls(), "pulls_min", 2)
    monkeypatch.setitem(C.pulls(), "min_hours_between_pulls", 48)
    assert B.build_all(raw) == {}


def test_index_across_pulls_has_no_spread_with_one_pull():
    from och_pipeline.search_shares import index_across_pulls

    one = [{"2004-01": {"safety": 4.0}}]
    mean, sd = index_across_pulls(one, "safety")
    assert mean == {"2004-01": 4.0} and sd == {"2004-01": None}
    two = one + [{"2004-01": {"safety": 0.5}}]
    mean, sd = index_across_pulls(two, "safety")
    assert mean["2004-01"] == 2.25
    assert math.isclose(sd["2004-01"], statistics.stdev([4.0, 0.5]))


def test_index_is_left_out_when_too_coarse():
    from och_pipeline.search_shares import index_fine_enough

    assert index_fine_enough({"a": 10.0, "b": 12.0, "c": 9.0}, 10)
    assert not index_fine_enough({"a": 1.0, "b": 1.5, "c": 3.0}, 10)
    assert not index_fine_enough({"a": None}, 10)


def test_index_comes_from_the_sets_own_request_once_it_has_enough_pulls(tokyo_raw):
    area, jobs, raw = tokyo_raw
    solo = next(
        j for j in P.build_plan()["jobs"] if "tokyo" in j["cities"] and j["request"] == "S-safety"
    )
    assert solo["phase"] == "index" and solo["categories"] == ["safety"]
    rows = []
    for pull, when in enumerate(["2026-12-10T10:00:00Z", "2026-12-11T11:00:00Z"]):
        rel = f"{solo['id']}/{when[:10]}.csv"
        data = [(m, [str(40 + (mi + pull) % 50)]) for mi, m in enumerate(MONTHS)]
        (raw / rel).parent.mkdir(parents=True, exist_ok=True)
        (raw / rel).write_text(_csv(solo["items"], "Tokyo", data), encoding="utf-8")
        rows.append([solo["id"], rel, when, "x", "Tokyo", "ok", ""])
    with (raw / "manifest.csv").open("a", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerows(rows)
    doc = json.loads(B.build_all(raw)["tokyo"])
    safety = doc["categories"]["safety"]
    assert safety["index_request"] == "S-safety"
    assert safety["index"][0] == (40 + 41) / 2
    # the share still comes from the shared request
    assert safety["request"] == "A"
    assert doc["categories"]["housing"]["index_request"] == "A"
    assert any(solo["id"] in x for x in doc["provenance"]["inputs"])


# ---------------------------------------------------------------- the start month
def _write_raw(raw, jobs, cell, months=MONTHS, pulls=2):
    """A raw folder for Tokyo's shared requests: ``cell(request, set, month number, pull)``
    is the text of each cell."""
    rows = []
    for job in jobs:
        for pull, when in enumerate(["2026-12-08T10:00:00Z", "2026-12-09T11:00:00Z"][:pulls]):
            data = [
                (m, [cell(job["request"], c, mi, pull) for c in job["categories"]])
                for mi, m in enumerate(months)
            ]
            rows.append(_download(raw, job, when, _csv(job["items"], "Tokyo", data)))
    with (raw / "manifest.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(B.MANIFEST_FIELDS)
        w.writerows(rows)


def _tokyo(tokyo_raw, cell, months=MONTHS):
    area, jobs, raw = tokyo_raw
    shutil.rmtree(raw)
    _write_raw(raw, jobs, cell, months)
    doc = json.loads(B.build_all(raw)["tokyo"])
    assert contract._schema_problems("search/tokyo.json", doc, "search") == []
    assert contract.validate_doc("search/tokyo.json", doc) == []
    return doc


def _check(gate, name):
    return next(c for c in gate["checks"] if c["id"] == name)


def test_the_start_month_is_the_first_month_with_any_reading():
    from och_pipeline.search_shares import from_month, months_between, start_month

    names = ["economy", "safety"]
    empty = {"2004-01": {"economy": 0, "safety": 0}, "2004-02": {"economy": 0, "safety": 0}}
    one = {
        **empty,
        "2004-03": {"economy": 0, "safety": 0.5},
        "2004-04": {"economy": 9, "safety": 0},
    }
    two = {**empty, "2004-03": {"economy": 0, "safety": 0}, "2004-04": {"economy": 7, "safety": 2}}
    # A "<1" cell (0.5) in one download of one set is a reading.
    assert start_month([two, one], names) == "2004-03"
    assert start_month([two], names) == "2004-04"
    # No month with a reading: no start month. No downloads at all: the same.
    assert start_month([empty, empty], names) is None
    assert start_month([], names) is None
    # A set that is not one of the area's term sets does not start the series.
    other = {"2004-01": {"economy": 0, "safety": 0, "culture": 40}, "2004-02": {"economy": 3}}
    assert start_month([other], names) == "2004-02"
    assert list(from_month(one, "2004-03")) == ["2004-03", "2004-04"]
    assert from_month(one, None) == one
    assert months_between("2016-07", "2026-11") == 125
    assert months_between("2004-01", "2004-01") == 1


def test_a_city_with_no_early_data_starts_where_its_data_starts(tokyo_raw):
    """Seoul's case: every set reads zero in every month until Google has data for the area.
    Those months are left out, and the 10% line is applied to the months after them."""
    empty = 10

    def cell(req, cat, mi, pull):
        if mi < empty:
            return "0"
        # health reads zero in 6 of the 62 months from the start on (9.7%): under the line.
        # housing reads zero in 7 of them (11.3%): over it, in one download only.
        if cat == "health" and mi in range(empty + 5, empty + 11):
            return "0"
        if cat == "housing" and pull == 1 and mi in range(empty + 5, empty + 12):
            return "0"
        return str(20 + (mi * 3 + len(cat) + pull) % 60)

    doc = _tokyo(tokyo_raw, cell)
    n = len(MONTHS) - empty
    assert doc["months"][0] == MONTHS[empty] and len(doc["months"]) == n
    assert doc["method"]["start"] == {
        "month": MONTHS[empty],
        "first_month_pulled": MONTHS[0],
        "months_left_out": empty,
        "months_from_start": n,
        "rule": B.START_RULE,
    }
    assert doc["method"]["date_range"] == "2004-01-01 2009-12-31"
    for c in doc["categories"].values():
        for key in ("share", "ratio_to_reference", "index", "index_pull_sd"):
            assert len(c[key]) == n
        assert _check(c["gate"], "history") == _check(doc["gate"], "history")
    assert _check(doc["gate"], "history")["measured"] == n
    health, housing = doc["categories"]["health"], doc["categories"]["housing"]
    assert health["zero_month_share"] == round(6 / n, 6) and health["published"] is True
    assert housing["zero_month_share"] == round(7 / n, 6) and housing["sparse"] is True
    assert housing["published"] is False
    # Counted from January 2004, as before the rule, every set would be over the line.
    assert (empty + 6) / len(MONTHS) > 0.10
    assert doc["categories"]["economy"]["zero_month_share"] == 0 and doc["published"] is True
    # The first value in the file is the first month's, not a month that was left out.
    first = [float(cell("A", "safety", empty, p)) for p in range(2)]
    assert math.isclose(doc["categories"]["safety"]["index"][0], sum(first) / 2)
    assert doc["categories"]["safety"]["facts"]["first_month"] == MONTHS[empty]


def test_one_stray_early_reading_starts_the_series_there(tokyo_raw):
    """Taipei's case: one request has a single reading years before the steady data. The
    series starts at that reading, the empty years after it count as zeros, and the city stays
    hidden. The rule has nothing to choose, so it is not bent for such a city."""

    def cell(req, cat, mi, pull):
        if req == "B" and cat == "education" and mi == 3 and pull == 1:
            return "<1"
        return "0" if mi < 30 else str(20 + (mi + len(cat)) % 60)

    doc = _tokyo(tokyo_raw, cell)
    assert doc["method"]["start"]["month"] == MONTHS[3]
    assert doc["method"]["start"]["months_left_out"] == 3
    n = len(MONTHS) - 3
    # Request A never read above zero before month 30, and it starts in the same month as B.
    safety = doc["categories"]["safety"]
    assert len(safety["share"]) == n and safety["zero_month_share"] == round(27 / n, 6)
    assert doc["published"] is False
    assert all(c["sparse"] for c in doc["categories"].values())
    assert doc["gate"]["passes"] is True  # the city checks pass; every set is sparse


@pytest.mark.parametrize(("months_of_data", "shown"), [(60, True), (59, False)])
def test_a_city_needs_five_years_from_its_start_month(tokyo_raw, months_of_data, shown):
    empty = len(MONTHS) - months_of_data

    def cell(req, cat, mi, pull):
        return "0" if mi < empty else str(20 + (mi + len(cat) + pull) % 60)

    doc = _tokyo(tokyo_raw, cell)
    history = _check(doc["gate"], "history")
    assert history["measured"] == months_of_data and history["required"] == 60
    assert history["passes"] is shown and doc["gate"]["passes"] is shown
    assert doc["published"] is shown
    for c in doc["categories"].values():
        # Not one zero month from the start on, and still nothing is shown under five years.
        assert c["zero_month_share"] == 0 and c["sparse"] is False
        assert c["published"] is shown


def test_an_area_with_no_reading_at_all_has_no_start_month_and_no_search(tokyo_raw):
    doc = _tokyo(tokyo_raw, lambda req, cat, mi, pull: "0")
    start = doc["method"]["start"]
    assert start["month"] is None and start["months_from_start"] is None
    assert start["months_left_out"] == 0 and doc["months"] == MONTHS
    history = _check(doc["gate"], "history")
    assert history["measured"] is None and history["passes"] is False
    assert doc["published"] is False
    assert not any(c["published"] for c in doc["categories"].values())


def _own_request(raw, issue, cell, whens=("2026-12-10T10:00:00Z", "2026-12-11T11:00:00Z")):
    """Add downloads of Tokyo's one-set request for ``issue``: ``cell(month number, pull)``."""
    solo = next(
        j for j in P.build_plan()["jobs"] if "tokyo" in j["cities"] and j["request"] == f"S-{issue}"
    )
    rows = []
    for pull, when in enumerate(whens):
        data = [(m, [cell(mi, pull)]) for mi, m in enumerate(MONTHS)]
        rows.append(_download(raw, solo, when, _csv(solo["items"], "Tokyo", data)))
    _add_rows(raw, rows)
    return solo


def _empty_until(empty):
    return lambda req, cat, mi, pull: "0" if mi < empty else str(20 + (mi + len(cat) + pull) % 60)


def test_a_sets_own_download_starts_the_series_where_it_first_reads(tokyo_raw):
    """Cayden, 2026-12-14: "Count every download of the area". A set's own one-set request can
    read above zero before the shared requests do. That is Google having data for the area: the
    series starts there, and the months the shared requests read zero count as zero months."""
    area, jobs, raw = tokyo_raw
    shutil.rmtree(raw)
    _write_raw(raw, jobs, _empty_until(6))
    before = json.loads(B.build_all(raw)["tokyo"])
    assert before["method"]["start"]["month"] == MONTHS[6] and before["published"] is True
    # Safety's own request reads "<1" in the third month, in one of its two downloads.
    _own_request(
        raw, "safety", lambda mi, pull: "<1" if (mi, pull) == (2, 1) else "0" if mi < 6 else "40"
    )
    doc = json.loads(B.build_all(raw)["tokyo"])
    assert contract.validate_doc("search/tokyo.json", doc) == []
    start = doc["method"]["start"]
    assert start["month"] == MONTHS[2] and start["months_left_out"] == 2
    assert doc["months"][0] == MONTHS[2] and len(doc["months"]) == len(MONTHS) - 2
    safety = doc["categories"]["safety"]
    assert safety["index_request"] == "S-safety" and safety["index"][0] == 0.25
    # Four months (the third to the sixth) read zero in the shared requests: 4 of 70 is under
    # the line, so the sets still show.
    assert safety["zero_month_share"] == round(4 / 70, 6) and safety["published"] is True
    assert doc["categories"]["health"]["zero_month_share"] == round(4 / 70, 6)
    assert doc["categories"]["safety"]["share"][:4] == [None] * 4


def test_one_download_of_a_sets_own_request_is_enough_to_start_the_series(tokyo_raw):
    """One download is too few for the set's own index and it still counts for the start month.
    Here its early reading puts every set over the 10% line, and the city is hidden."""
    area, jobs, raw = tokyo_raw
    shutil.rmtree(raw)
    _write_raw(raw, jobs, _empty_until(8))
    assert json.loads(B.build_all(raw)["tokyo"])["published"] is True
    solo = _own_request(
        raw, "housing", lambda mi, pull: "7" if mi == 0 else "0", whens=("2026-12-10T10:00:00Z",)
    )
    doc = json.loads(B.build_all(raw)["tokyo"])
    assert contract.validate_doc("search/tokyo.json", doc) == []
    assert doc["method"]["start"]["month"] == MONTHS[0]
    assert doc["method"]["start"]["months_left_out"] == 0
    housing = doc["categories"]["housing"]
    assert housing["index_request"] == "A"  # one download gives no index of its own
    assert housing["zero_month_share"] == round(8 / len(MONTHS), 6) and housing["sparse"] is True
    assert doc["published"] is False
    # The download is named among the file's inputs: it decided the start month.
    assert any(solo["id"] in x for x in doc["provenance"]["inputs"])


def test_a_set_that_is_not_the_requests_own_cannot_start_the_series(tokyo_raw):
    """Only above-zero cells count, and a one-set download that reads zero until the shared
    requests' first reading changes nothing."""
    area, jobs, raw = tokyo_raw
    shutil.rmtree(raw)
    _write_raw(raw, jobs, _empty_until(6))
    before = B.build_all(raw)["tokyo"]
    _own_request(
        raw, "safety", lambda mi, pull: "0" if mi < 6 else "40", whens=("2026-12-10T10:00:00Z",)
    )
    after = json.loads(B.build_all(raw)["tokyo"])
    was = json.loads(before)
    assert after["method"]["start"] == was["method"]["start"]
    assert after["months"] == was["months"] and after["categories"] == was["categories"]


def test_a_start_five_years_back_can_come_from_a_sets_own_download(tokyo_raw):
    """The five-year check counts from the start month, whichever download gave it."""
    area, jobs, raw = tokyo_raw
    shutil.rmtree(raw)
    _write_raw(raw, jobs, _empty_until(len(MONTHS) - 59))
    assert json.loads(B.build_all(raw)["tokyo"])["gate"]["passes"] is False
    first = len(MONTHS) - 60
    _own_request(raw, "safety", lambda mi, pull: "3" if mi >= first else "0")
    doc = json.loads(B.build_all(raw)["tokyo"])
    assert _check(doc["gate"], "history")["measured"] == 60 and doc["gate"]["passes"] is True


def test_a_sets_own_reading_before_the_shared_requests_first_month_stops_the_build(tokyo_raw):
    area, jobs, raw = tokyo_raw
    solo = next(
        j for j in P.build_plan()["jobs"] if "tokyo" in j["cities"] and j["request"] == "S-safety"
    )
    data = [("2003-12", ["5"])] + [(m, ["9"]) for m in MONTHS]
    _add_rows(
        raw, [_download(raw, solo, "2026-12-10T10:00:00Z", _csv(solo["items"], "Tokyo", data))]
    )
    with pytest.raises(ValueError, match="before 2004-01"):
        B.build_all(raw)


def test_a_start_month_rule_the_code_does_not_run_stops_the_build(tokyo_raw, monkeypatch):
    from och_pipeline import gates

    area, jobs, raw = tokyo_raw
    cfg = json.loads(json.dumps(base_config.load("gates")))
    assert gates.search_start_rule(cfg) == "first_month_with_any_reading"
    cfg["search"]["start_month_rule"] = "steady_data"
    with pytest.raises(ValueError, match="start_month_rule"):
        gates.search_start_rule(cfg)
    # The build asks too: with another rule in force, the name in gates.yml no longer matches.
    monkeypatch.setattr(gates, "START_MONTH_RULE", "by_hand")
    with pytest.raises(ValueError, match="start_month_rule"):
        B.build_all(raw)


def test_the_validator_holds_a_search_file_to_its_start_month(tokyo_raw):
    area, jobs, raw = tokyo_raw

    def cell(req, cat, mi, pull):
        return "0" if mi < 4 else str(20 + (mi + len(cat) + pull) % 60)

    was = _tokyo(tokyo_raw, cell)
    rel = "search/tokyo.json"

    def broken(change):
        doc = json.loads(json.dumps(was))
        change(doc)
        return contract.validate_doc(rel, doc)

    # The series begins before the start month it names.
    def earlier(doc):
        doc["months"].insert(0, MONTHS[3])
        doc["not_shown"]["share"].insert(0, None)
        for c in doc["categories"].values():
            for key in ("share", "ratio_to_reference", "index", "index_pull_sd"):
                c[key].insert(0, None)

    assert any("not the start month" in p for p in broken(earlier))

    # The five-year check counts other months than the file holds.
    def miscounted(doc):
        _check(doc["gate"], "history")["measured"] = 400

    assert any("history check measures another count" in p for p in broken(miscounted))

    # A term set without the five-year check.
    def unchecked(doc):
        gate = doc["categories"]["safety"]["gate"]
        gate["checks"] = [c for c in gate["checks"] if c["id"] != "history"]

    assert any("categories/safety/gate: 0 history checks" in p for p in broken(unchecked))

    # Months left out that do not match the two months named.
    def miscount_left(doc):
        doc["method"]["start"]["months_left_out"] = 0

    assert any("months_left_out" in p for p in broken(miscount_left))

    # Published with no start month.
    def no_start(doc):
        doc["method"]["start"].update(month=None, months_from_start=None, months_left_out=0)

    assert any("published with no start month" in p for p in broken(no_start))
    # A file from before the rule, with no start block, does not pass the schema.
    doc = json.loads(json.dumps(was))
    del doc["method"]["start"]
    assert contract._schema_problems(rel, doc, "search")


def test_every_staged_city_was_built_by_the_one_rule():
    """No start month is set by hand or by city: each staged file's start month is what the
    one function gives for that city's own downloads, and every file carries the same words
    for the rule."""
    from och_pipeline.search_shares import start_month

    staged = {p.stem: jsonio.read(p) for p in sorted(C.STAGED_DIR.glob("*.json"))}
    assert {d["method"]["start"]["rule"] for d in staged.values()} == {B.START_RULE}
    through = B.staged_through()
    # Every download of the area: its shared requests and each set's own request.
    jobs = P.build_plan()["jobs"]
    names = sorted({c for cats in C.pulls()["requests"].values() for c in cats})
    seen = 0
    for area in A.matched():
        if area.city not in staged:
            continue
        mine = [j for j in jobs if area.city in j["cities"]]
        downloads = [x.download.values for j in mine for x in B.load_pulls(j, C.RAW_DIR, through)]
        doc = staged[area.city]
        assert doc["method"]["start"]["month"] == start_month(downloads, names), area.city
        assert doc["months"][0] == doc["method"]["start"]["month"], area.city
        seen += 1
    assert seen == len(staged) > 100


# ---------------------------------------------------------------- the staging point
def _third_pull(raw, jobs, when="2026-12-12T12:00:00Z"):
    """A later download of Tokyo's request A with other numbers in it."""
    a = next(j for j in jobs if j["request"] == "A")
    ji = jobs.index(a)
    data = [
        (m, [_value(ji, ci, mi, 7) for ci in range(len(a["items"]))]) for mi, m in enumerate(MONTHS)
    ]
    _add_rows(raw, [_download(raw, a, when, _csv(a["items"], "Tokyo", data))])
    return a


def test_a_download_after_the_staging_point_changes_nothing_until_it_is_staged(tokyo_raw):
    """The Mac pushes rounds of downloads for days. Each one used to change what the build
    makes, so the committed files stopped being what the pipeline builds and the branch of
    downloads failed its check on every round."""
    area, jobs, raw = tokyo_raw
    before = B.build_all(raw)
    _third_pull(raw, jobs)
    assert B.build_all(raw, through="2026-12-09T11:00:00Z") == before
    # the same moment as a download is still inside the point
    assert B.build_all(raw, through="2026-12-12T11:59:59Z") == before
    staged = B.build_all(raw, through="2026-12-12T12:00:00Z")
    assert staged != before and staged == B.build_all(raw)
    assert json.loads(staged["tokyo"])["method"]["retrieved_between"][1] == "2026-12-12"
    # a point before the second pull leaves too few to average
    assert B.build_all(raw, through="2026-12-09T10:59:59Z") == {}


def test_the_repositorys_own_folder_is_read_up_to_the_staging_point(tokyo_raw, monkeypatch):
    area, jobs, raw = tokyo_raw
    whole = B.build_all(raw)
    monkeypatch.setattr(C, "RAW_DIR", raw)
    _third_pull(raw, jobs)
    monkeypatch.setitem(C.pulls(), "staged_through", "2026-12-09T11:00:00Z")
    assert B.build_all() == whole
    monkeypatch.setitem(C.pulls(), "staged_through", "2026-12-08T10:00:00Z")
    assert B.build_all() == {}
    # no line at all reads everything, as before there was a staging point
    monkeypatch.delitem(C.pulls(), "staged_through")
    assert B.staged_through() is None and B.build_all() == B.build_all(raw) != whole


def test_the_study_cities_index_requests_stop_at_the_staging_point(tokyo_raw, monkeypatch):
    """Hong Kong's and New York's own-set requests are read by the main build straight from
    the raw folder, which is why alignment.json went out of date with every round."""
    area, jobs, raw = tokyo_raw
    solo = next(
        j for j in P.build_plan()["jobs"] if "tokyo" in j["cities"] and j["request"] == "S-safety"
    )
    rows = []
    for pull, when in enumerate(["2026-12-10T10:00:00Z", "2026-12-11T11:00:00Z"]):
        data = [(m, [str(40 + (mi + pull) % 50)]) for mi, m in enumerate(MONTHS)]
        rows.append(_download(raw, solo, when, _csv(solo["items"], "Tokyo", data)))
    _add_rows(raw, rows)
    monkeypatch.setattr(C, "RAW_DIR", raw)
    args = (solo["geo"], "safety", solo["items"][0])
    monkeypatch.setitem(C.pulls(), "staged_through", "2026-12-11T10:59:59Z")
    assert B.staged_index_pulls(*args) is None
    # Every download up to the point is read for the start month, one being enough for that.
    assert len(B.staged_every_index_pull(*args)) == 1
    monkeypatch.setitem(C.pulls(), "staged_through", "2026-12-11T11:00:00Z")
    assert len(B.staged_index_pulls(*args)) == 2
    assert len(B.staged_every_index_pull(*args)) == 2
    import inspect

    from och_pipeline.study import build as study_build

    source = inspect.getsource(study_build)
    assert "staged_every_index_pull(" in source and "RAW_DIR" not in source


@pytest.mark.parametrize(
    "bad",
    [
        "2026-12-12",  # a date sorts before every download of its day
        "2026-12-12 18:05:55",
        "2026-12-12T18:05:55+00:00",
        "2026-13-45T18:05:55Z",  # the right shape, no such day
        "",
        20261212,
        __import__("datetime").datetime(2026, 12, 12, 18, 5, 55),  # YAML reads it unquoted
        None,  # "staged_through:" with nothing after it is not the same as no line
        "２０２６-12-12T18:05:55Z",  # other digits sort after every download: all would be read
        "٢٠٢٦-12-12T18:05:55Z",
    ],
)
def test_a_staging_point_in_another_form_stops_the_build(tokyo_raw, monkeypatch, bad):
    """Moments are compared as text. One in another form would not fail, it would quietly
    read too many downloads or too few."""
    area, jobs, raw = tokyo_raw
    monkeypatch.setattr(C, "RAW_DIR", raw)
    monkeypatch.setitem(C.pulls(), "staged_through", bad)
    with pytest.raises(ValueError, match="staged_through"):
        B.build_all()
    with pytest.raises(ValueError, match="through"):
        B.build_all(raw, through=bad or "x")


def test_a_manifest_row_with_a_moment_in_another_form_stops_a_build_with_a_point(tokyo_raw):
    area, jobs, raw = tokyo_raw
    text = (raw / "manifest.csv").read_text(encoding="utf-8")
    (raw / "manifest.csv").write_text(
        text.replace("2026-12-09T11:00:00Z", "2026-12-09 11:00"), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="retrieved_utc"):
        B.build_all(raw, through="2026-12-12T00:00:00Z")


def test_a_point_handed_to_the_build_is_checked_for_the_repositorys_folder_too(
    tokyo_raw, monkeypatch
):
    """``search stage`` hands its point to the build with no folder. It was checked only when
    a folder came with it."""
    area, jobs, raw = tokyo_raw
    monkeypatch.setattr(C, "RAW_DIR", raw)
    for bad in ["2026-12-12", "x", __import__("datetime").datetime(2026, 12, 12, 18, 5, 55)]:
        with pytest.raises(ValueError, match="through"):
            B.build_all(through=bad)


def test_the_build_reads_no_file_the_manifest_names_outside_the_raw_folder(tokyo_raw, tmp_path):
    """The check of the raw folder refuses such a row, but the build is what opens the file,
    and it runs without the check."""
    area, jobs, raw = tokyo_raw
    a = jobs[0]
    first = (raw / "manifest.csv").read_text(encoding="utf-8").splitlines()[1].split(",")[1]
    elsewhere = tmp_path / "elsewhere.csv"
    shutil.copy(raw / first, elsewhere)
    for rel in ["../elsewhere.csv", str(elsewhere), f"../{raw.name}/{first}", f"{a['id']}/./x"]:
        good = (raw / "manifest.csv").read_text(encoding="utf-8")
        _add_rows(raw, [[a["id"], rel, "2026-12-11T00:00:00Z", "x", "Tokyo", "ok", ""]])
        with pytest.raises(ValueError, match="raw folder"):
            B.build_all(raw)
        (raw / "manifest.csv").write_text(good, encoding="utf-8")


# ---------------------------------------------------------------- the raw folder's own check
def test_the_raw_folder_is_sound():
    """Every download in the repository, staged or not. This is what a round on the Mac's
    branch is checked by: the build no longer reads a download before it is staged."""
    assert B.raw_problems() == []


def test_the_raw_check_names_each_kind_of_fault(tokyo_raw):
    area, jobs, raw = tokyo_raw
    assert B.raw_problems(raw) == []
    a, b = jobs[0], jobs[1]
    good = (raw / "manifest.csv").read_text(encoding="utf-8")
    first = good.splitlines()[1].split(",")[1]

    def problems(change):
        (raw / "manifest.csv").write_text(good, encoding="utf-8")
        undo = change()
        found = B.raw_problems(raw)
        if undo:
            undo()
        return found

    def edited():
        f = raw / first
        was = f.read_text(encoding="utf-8")
        f.write_text(was.replace("10", "11", 1), encoding="utf-8")
        return lambda: f.write_text(was, encoding="utf-8")

    assert problems(edited) == [f"manifest.csv line 2: {first} does not match its hash"]

    def gone():
        f = raw / first
        was = f.read_text(encoding="utf-8")
        f.unlink()
        return lambda: f.write_text(was, encoding="utf-8")

    assert problems(gone) == [f"manifest.csv line 2: {first} is missing"]

    def stray():
        f = raw / a["id"] / "left-behind.csv"
        f.write_text("x", encoding="utf-8")
        return f.unlink

    assert problems(stray) == [
        f"{a['id']}/left-behind.csv: in the raw folder but not marked ok in manifest.csv"
    ]

    def row(*cells):
        def change():
            _add_rows(raw, [list(cells)])

        return change

    digest = good.splitlines()[1].split(",")[3]
    assert problems(row("XX_A_00000000", first, "2026-12-10T00:00:00Z", digest, "T", "ok", "")) == [
        "manifest.csv line 6: XX_A_00000000 is not a job in the plan"
    ]
    assert problems(row(a["id"], first, "2026-12-10T00:00:00Z", digest, "Tokyo", "ok", "")) == [
        f"manifest.csv line 6: {first} is listed twice"
    ]
    found = problems(row(a["id"], "", "yesterday", "", "", "no_data", "nothing to show"))
    assert len(found) == 1 and "line 6" in found[0] and "UTC moment" in found[0]
    outside = "../" + raw.name + "/" + first
    found = problems(row(a["id"], outside, "2026-12-10T00:00:00Z", digest, "Tokyo", "ok", ""))
    assert found == [f"manifest.csv line 6: path {outside!r} must be written as {first!r}"]

    def other_folder():
        # a sound download of request A's, saved in request B's folder
        text = (raw / first).read_text(encoding="utf-8")
        made = _download(raw, b, "2026-12-10T00:00:00Z", text)
        _add_rows(raw, [[a["id"], *made[1:]]])
        return (raw / made[1]).unlink

    assert problems(other_folder) == [
        f"manifest.csv line 6: {b['id']}/2026-12-10.csv is not in the folder of its job {a['id']}"
    ]
    found = problems(row(a["id"], "../../etc/hosts", "2026-12-10T00:00:00Z", "0", "T", "ok", ""))
    assert found == [
        "manifest.csv line 6: path '../../etc/hosts' is not a file inside the raw folder"
    ]
    assert problems(row(a["id"], "one", "two")) == ["manifest.csv line 6: not 7 columns"]
    # a path no file system takes is a fault on its line, not a crash of the check
    found = problems(row(a["id"], "a\x00b", "2026-12-10T00:00:00Z", digest, "Tokyo", "ok", ""))
    assert found == ["manifest.csv line 6: path 'a\\x00b' is not a file inside the raw folder"]

    def other_request():
        # request B's file saved under request A's job
        text = (raw / good.splitlines()[3].split(",")[1]).read_text(encoding="utf-8")
        _add_rows(raw, [_download(raw, a, "2026-12-10T00:00:00Z", text)])
        return (raw / a["id"] / "2026-12-10.csv").unlink

    assert a["items"] != b["items"]
    found = problems(other_request)
    assert len(found) == 1 and "does not read as its job's request" in found[0]

    def other_area():
        text = (raw / first).read_text(encoding="utf-8").replace("(Tokyo)", "(Osaka)")
        _add_rows(raw, [_download(raw, a, "2026-12-10T00:00:00Z", text)])
        return (raw / a["id"] / "2026-12-10.csv").unlink

    assert problems(other_area) == [
        f"{a['id']}: its downloads name different areas ['Osaka', 'Tokyo']"
    ]

    def columns():
        (raw / "manifest.csv").write_text(good.replace("job_id,", "job,", 1), encoding="utf-8")

    assert "columns are" in problems(columns)[0]


def test_one_file_listed_under_two_spellings_is_not_two_downloads(tokyo_raw):
    """A second row that reaches the same file by another spelling passed every check, and
    the build then averaged one download as two pulls."""
    area, jobs, raw = tokyo_raw
    a = jobs[0]
    good = (raw / "manifest.csv").read_text(encoding="utf-8")
    first, _, digest = good.splitlines()[1].split(",")[1:4]
    folder, name = first.split("/")
    link = raw / folder / "link.csv"
    spellings = [
        f"{folder}/./{name}",
        f"{folder}//{name}",
        f"{folder}/../{folder}/{name}",
        f"./{first}",
        f"{first}/",
        f"{folder}/link.csv",
    ]
    for rel in spellings:
        if rel == f"{folder}/link.csv":
            link.symlink_to(raw / first)
        (raw / "manifest.csv").write_text(good, encoding="utf-8")
        _add_rows(raw, [[a["id"], rel, "2026-12-11T00:00:00Z", digest, "Tokyo", "ok", ""]])
        stray = [f"{rel}: in the raw folder but not marked ok in manifest.csv"] * link.is_symlink()
        assert (
            B.raw_problems(raw)
            == [f"manifest.csv line 6: path {rel!r} must be written as {first!r}"] + stray
        ), rel
    link.unlink()


def test_the_raw_check_counts_lines_as_the_file_has_them(tokyo_raw):
    """A blank line in the manifest is skipped by the reader; the line named in a fault must
    still be the line an editor shows."""
    area, jobs, raw = tokyo_raw
    lines = (raw / "manifest.csv").read_text(encoding="utf-8").splitlines()
    lines[2:2] = ["", ""]
    lines[-1] = lines[-1].replace("2026-12-09T11:00:00Z", "yesterday")
    (raw / "manifest.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    found = B.raw_problems(raw)
    assert len(found) == 1 and found[0].startswith("manifest.csv line 7: ")


def test_a_raw_folder_with_downloads_and_no_manifest_is_not_sound(tokyo_raw):
    area, jobs, raw = tokyo_raw
    (raw / "manifest.csv").unlink()
    found = B.raw_problems(raw)
    assert len(found) == 4 and all("not marked ok in manifest.csv" in f for f in found)
    shutil.rmtree(raw)
    assert B.raw_problems(raw) == []  # no folder at all: nothing has been pulled yet


def test_a_staging_point_later_than_every_download_is_a_fault(tokyo_raw, monkeypatch):
    """A point with no download at it (a slip in the year, a merge that kept the wrong line)
    builds the same files today, and then every later round changes the build again: the very
    failure the point is there to stop. ``search stage`` always sets it to a download's
    moment, so a sound point is never later than the newest one."""
    area, jobs, raw = tokyo_raw
    monkeypatch.setattr(C, "RAW_DIR", raw)
    monkeypatch.setitem(C.pulls(), "staged_through", "2026-12-09T11:00:00Z")
    assert B.raw_problems() == []
    monkeypatch.setitem(C.pulls(), "staged_through", "2026-12-09T11:00:01Z")
    assert B.raw_problems() == [
        "staged_through in config/search/pulls.yml is 2026-12-09T11:00:01Z, later than the "
        "newest download (2026-12-09T11:00:00Z)"
    ]
    # a folder handed in is not the repository's own: the point says nothing about it
    assert B.raw_problems(raw) == []


# ---------------------------------------------------------------- search stage
@pytest.fixture
def stage_box(tokyo_raw, tmp_path, monkeypatch):
    """Tokyo's raw folder, a copy of the search config and an empty staged folder, for
    ``search stage`` to write to. The staging point starts before the second pull."""
    area, jobs, raw = tokyo_raw
    cfg = tmp_path / "search"
    cfg.mkdir()
    shutil.copy(C.SEARCH_DIR / "areas.yml", cfg / "areas.yml")
    text = (C.SEARCH_DIR / "pulls.yml").read_text(encoding="utf-8")
    real = B.staged_through()
    assert text.count(f'staged_through: "{real}"') == 1
    text = text.replace(f'staged_through: "{real}"', 'staged_through: "2026-12-08T10:00:00Z"')
    text = text.replace(C.pulls()["date_range"], "2004-01-01 2006-12-31")
    (cfg / "pulls.yml").write_text(text, encoding="utf-8")
    staged = tmp_path / "staged"
    staged.mkdir()
    monkeypatch.setattr(C, "SEARCH_DIR", cfg)
    monkeypatch.setattr(C, "RAW_DIR", raw)
    monkeypatch.setattr(C, "STAGED_DIR", staged)
    C.pulls.cache_clear()
    yield jobs, raw, cfg / "pulls.yml", staged
    C.pulls.cache_clear()


def _tree(folder):
    return {p.name: p.read_text(encoding="utf-8") for p in sorted(folder.iterdir())}


def test_stage_moves_the_point_to_the_newest_download_and_rebuilds(stage_box, capsys):
    jobs, raw, pulls_file, staged = stage_box
    before = pulls_file.read_text(encoding="utf-8")
    assert cli.run("build") == 0 and _tree(staged) == {}  # one pull each at the point
    assert cli.run("status") == 0
    assert "2 downloads are newer than the staging point" in capsys.readouterr().out
    assert cli.run("stage") == 0
    out = capsys.readouterr().out
    assert "staged through 2026-12-09T11:00:00Z" in out and "och_pipeline build" in out
    after = pulls_file.read_text(encoding="utf-8")
    assert after == before.replace("2026-12-08T10:00:00Z", "2026-12-09T11:00:00Z")
    assert B.staged_through() == "2026-12-09T11:00:00Z"
    assert _tree(staged) == {"tokyo.json": B.build_all(raw)["tokyo"]}
    assert list(pulls_file.parent.glob("*.part")) == []
    # a round lands: the build makes the same files until it is staged
    first = _tree(staged)
    _third_pull(raw, jobs)
    assert cli.run("build") == 0 and _tree(staged) == first
    assert cli.run("stage") == 0 and _tree(staged) != first
    assert B.staged_through() == "2026-12-12T12:00:00Z"


def test_stage_twice_is_the_same_as_once(stage_box, capsys):
    jobs, raw, pulls_file, staged = stage_box
    cli.run("stage")
    once = (pulls_file.read_text(encoding="utf-8"), _tree(staged))
    capsys.readouterr()
    cli.run("stage")
    assert "(no newer download)" in capsys.readouterr().out
    assert (pulls_file.read_text(encoding="utf-8"), _tree(staged)) == once


def test_stage_refuses_a_point_later_than_every_download(stage_box):
    """It used to keep such a point and say "no newer download". The point never moves back,
    so the only honest answer is to stop: either the line is wrong or downloads are missing."""
    jobs, raw, pulls_file, staged = stage_box
    (staged / "tokyo.json").write_text("the last staged file", encoding="utf-8")
    text = pulls_file.read_text(encoding="utf-8")
    later = text.replace("2026-12-08T10:00:00Z", "2027-01-01T00:00:00Z")
    pulls_file.write_text(later, encoding="utf-8")
    C.pulls.cache_clear()
    with pytest.raises(ValueError, match="later than the newest download"):
        cli.stage()
    assert pulls_file.read_text(encoding="utf-8") == later
    assert _tree(staged) == {"tokyo.json": "the last staged file"}


def test_stage_does_not_move_the_point_back_when_downloads_are_missing(stage_box):
    """Staged through the second pull, then the second pulls go missing from the folder (a
    checkout without them): the point stays and nothing is rebuilt from fewer downloads."""
    jobs, raw, pulls_file, staged = stage_box
    cli.stage()
    once = (pulls_file.read_text(encoding="utf-8"), _tree(staged))
    rows = (raw / "manifest.csv").read_text(encoding="utf-8").splitlines()
    for line in [r for r in rows if "2026-12-09T11:00:00Z" in r]:
        (raw / line.split(",")[1]).unlink()
    kept = [r for r in rows if "2026-12-09T11:00:00Z" not in r]
    (raw / "manifest.csv").write_text("\n".join(kept) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="later than the newest download"):
        cli.stage()
    assert (pulls_file.read_text(encoding="utf-8"), _tree(staged)) == once


@pytest.mark.parametrize(
    "second",
    [
        "staged_through: '2026-12-08T10:00:00Z'",  # the reader takes the last one
        'staged_through:   "2026-12-08T10:00:00Z"',
        '"staged_through": "2026-12-08T10:00:00Z"',
    ],
)
def test_stage_refuses_a_file_where_another_line_would_win(stage_box, second):
    """A second ``staged_through`` in a form the rewrite does not see is the one the build
    reads. Stage rewrote the first, said it had staged, and the build went on reading up to
    the old point."""
    jobs, raw, pulls_file, staged = stage_box
    (staged / "tokyo.json").write_text("the last staged file", encoding="utf-8")
    text = pulls_file.read_text(encoding="utf-8") + second + "\n"
    pulls_file.write_text(text, encoding="utf-8")
    C.pulls.cache_clear()
    with pytest.raises(ValueError, match="staged_through"):
        cli.stage()
    assert pulls_file.read_text(encoding="utf-8") == text
    assert _tree(staged) == {"tokyo.json": "the last staged file"}
    assert list(pulls_file.parent.glob("*.part")) == []


def test_stage_does_not_undo_a_stage_that_finished_while_it_was_building(stage_box, monkeypatch):
    """Two at once, a round landing between their starts: the one that started first held the
    older point and wrote it last, moving the point back."""
    jobs, raw, pulls_file, staged = stage_box
    (staged / "tokyo.json").write_text("what the other stage wrote", encoding="utf-8")
    real = B.build_all

    def slow_build(*args, **kwargs):
        texts = real(*args, **kwargs)
        other = pulls_file.read_text(encoding="utf-8")
        other = other.replace("2026-12-08T10:00:00Z", "2026-12-12T12:00:00Z")
        pulls_file.write_text(other, encoding="utf-8")
        return texts

    monkeypatch.setattr(B, "build_all", slow_build)
    with pytest.raises(ValueError, match="changed while"):
        cli.stage()
    assert 'staged_through: "2026-12-12T12:00:00Z"' in pulls_file.read_text(encoding="utf-8")
    assert _tree(staged) == {"tokyo.json": "what the other stage wrote"}
    assert list(pulls_file.parent.glob("*.part")) == []


def test_a_stage_that_fails_while_writing_is_put_right_by_running_it_again(stage_box, monkeypatch):
    """The point is written before the staged files. If a write then fails (a full disk),
    the folder is half old, half new until the step is run again; either ``search stage`` or
    ``search build`` finishes it."""
    jobs, raw, pulls_file, staged = stage_box
    (staged / "left-over.json").write_text("a city that no longer builds", encoding="utf-8")
    real = cli._write

    def full_disk(path, text):
        raise OSError("no space left on device")

    monkeypatch.setattr(cli, "_write", full_disk)
    with pytest.raises(OSError):
        cli.stage()
    monkeypatch.setattr(cli, "_write", real)
    assert B.staged_through() == "2026-12-09T11:00:00Z"
    assert list(pulls_file.parent.glob("*.part")) == []
    assert cli.run("build") == 0
    assert _tree(staged) == {"tokyo.json": B.build_all(raw)["tokyo"]}
    again = (pulls_file.read_text(encoding="utf-8"), _tree(staged))
    cli.stage()
    assert (pulls_file.read_text(encoding="utf-8"), _tree(staged)) == again


@pytest.mark.parametrize("fault", ["edited file", "months differ", "no line", "two lines", "empty"])
def test_stage_changes_nothing_when_it_cannot_finish(stage_box, fault):
    jobs, raw, pulls_file, staged = stage_box
    (staged / "tokyo.json").write_text("the last staged file", encoding="utf-8")
    text = pulls_file.read_text(encoding="utf-8")
    line = 'staged_through: "2026-12-08T10:00:00Z"\n'
    match = "problem"
    if fault == "edited file":
        f = next(p for p in sorted(raw.rglob("*.csv")) if p.name != "manifest.csv")
        f.write_text(f.read_text(encoding="utf-8") + "2007-01,1,1,1,1,1\n", encoding="utf-8")
    elif fault == "months differ":
        # a sound download that cannot be averaged with the others of its range (it ends in
        # the same month and begins a month later): the build refuses it
        a = next(j for j in jobs if j["request"] == "A")
        data = [(m, ["5"] * len(a["items"])) for m in MONTHS[1:]]
        row = _download(raw, a, "2026-12-12T12:00:00Z", _csv(a["items"], "Tokyo", data))
        _add_rows(raw, [row])
        match = "different months"
    elif fault == "no line":
        text = text.replace(line, "")
        match = "exactly one staged_through line"
    elif fault == "two lines":
        text = text + line
        match = "exactly one staged_through line"
    else:
        (raw / "manifest.csv").write_text(",".join(B.MANIFEST_FIELDS) + "\n", encoding="utf-8")
        shutil.rmtree(raw / jobs[0]["id"])
        shutil.rmtree(raw / jobs[1]["id"])
        match = "nothing to stage"
    pulls_file.write_text(text, encoding="utf-8")
    C.pulls.cache_clear()
    with pytest.raises(ValueError, match=match):
        cli.stage()
    assert pulls_file.read_text(encoding="utf-8") == text
    assert _tree(staged) == {"tokyo.json": "the last staged file"}
    assert list(pulls_file.parent.glob("*.part")) == []


def test_share_jobs_kept_their_ids_and_come_first(tmp_path):
    import shutil
    import subprocess
    import sys

    plan = P.build_plan()
    ids = {j["id"] for j in plan["jobs"]}
    for row in B.read_manifest(C.RAW_DIR):
        assert row["job_id"] in ids, row["job_id"]
    # due_jobs.py: shared requests to pulls_min first, then index requests by priority
    root = tmp_path / "pipeline"
    (root / "inputs/search/raw").mkdir(parents=True)
    (root / "inputs/search/plan.json").write_text(json.dumps(plan), encoding="utf-8")
    tool = Path(__file__).resolve().parents[1] / "tools/trends/due_jobs.py"
    shutil.copy(tool, tmp_path / "due_jobs.py")
    out = subprocess.run(
        [sys.executable, "-I", str(tmp_path / "due_jobs.py"), str(root), "0"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    phase = {j["id"]: j["phase"] for j in plan["jobs"]}
    n_share = sum(1 for p in phase.values() if p == "share")
    assert {phase[j] for j in out[:n_share]} == {"share"}
    assert out[n_share].startswith(("HK_S-", "US-NY-501_S-"))


def test_assemble_keeps_only_passing_search_and_adds_rows_for_new_cities():
    from och_pipeline import config as base_config
    from och_pipeline.search import assemble

    gates_cfg = base_config.load("gates")
    files = assemble.staged()
    some_rows = {c for c, d in files.items() if not d["published"]} | {"tokyo-not-a-city"}
    out = assemble.build_all(
        contract_version=str(base_config.load("release")["contract_version"]),
        gates_cfg=gates_cfg,
        as_of="2026-12-12",
        with_rows=some_rows,
        study_ids=set(),
    )
    kept = {p.split("/")[1][:-5] for p in out["docs"]}
    assert kept == {c for c, d in files.items() if d["published"]}
    assert all(out["docs"][f"search/{c}.json"]["published"] for c in kept)
    # a passing city without a row gets one; a failing city with a row keeps an empty voice
    assert {c.id for c in out["new_cities"]} == kept - some_rows
    for c in some_rows & set(files):
        assert out["voices"][c]["published"] is False and out["voices"][c]["area"] is None
        assert out["status"][c]["failed_checks"], c
    assert gates_cfg["search"]["frozen"] is True


# ---------------------------------------------------------------- break pass on the staging step
@pytest.fixture
def staged_copy(tmp_path, monkeypatch):
    """A copy of the staged folder the build reads, free to damage."""
    folder = tmp_path / "staged"
    shutil.copytree(C.STAGED_DIR, folder)
    monkeypatch.setattr(C, "STAGED_DIR", folder)
    return folder


def _passing(folder):
    """A staged file that is published, as (path, document)."""
    for f in sorted(folder.glob("*.json")):
        doc = json.loads(f.read_text(encoding="utf-8"))
        if doc["published"]:
            return f, doc
    raise AssertionError("no staged city passes")


def _assemble():
    from och_pipeline.search import assemble

    return assemble.build_all(
        contract_version=str(base_config.load("release")["contract_version"]),
        gates_cfg=base_config.load("gates"),
        as_of="2026-12-12",
        with_rows=set(),
        study_ids=set(),
    )


def test_two_staged_files_for_one_city_stop_the_build(staged_copy):
    """The staged files are read by the city each names, so a second file for a city (a copy
    left behind, a file saved under another name) silently replaced the first: an old copy
    that passes could publish over a file that fails, or the other way round."""
    f, doc = _passing(staged_copy)
    doc["published"] = False
    for c in doc["categories"].values():
        c["published"] = False
    (staged_copy / "zz-copy.json").write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(ValueError, match="zz-copy.json"):
        _assemble()


def test_a_staged_file_under_another_citys_name_stops_the_build(staged_copy):
    f, doc = _passing(staged_copy)
    other = next(g for g in sorted(staged_copy.glob("*.json")) if g != f)
    other.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(ValueError, match=other.name):
        _assemble()


@pytest.mark.parametrize("keep", [0, 5000])
def test_a_half_written_staged_file_stops_the_build_and_is_named(staged_copy, keep):
    f, _ = _passing(staged_copy)
    f.write_text(f.read_text(encoding="utf-8")[:keep], encoding="utf-8")
    with pytest.raises(ValueError, match=f"{f.name}.*search build"):
        _assemble()


def test_a_staged_city_the_gazetteer_does_not_have_stops_the_build_and_is_named(staged_copy):
    f, doc = _passing(staged_copy)
    doc["city"] = "atlantis"
    f.unlink()
    (staged_copy / "atlantis.json").write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(ValueError, match="atlantis.json.*not a city"):
        _assemble()


def test_the_validator_catches_search_published_past_its_gate(data_dir, tmp_path):
    """Nothing is published from a city or a term set that fails a search check. The build
    copies a staged file as it stands, so the validator is what stands between a file that
    says "published" beside a failed check and the site."""
    folder = tmp_path / "data"
    shutil.copytree(data_dir, folder)
    study = {c["id"] for c in base_config.load("cities")["cities"]}
    path = next(
        p
        for p in sorted((folder / "search").glob("*.json"))
        if p.stem not in study and jsonio.read(p)["published"]
    )
    was = jsonio.read(path)
    # The city-level check fails while the file and its term sets still say published.
    doc = json.loads(json.dumps(was))
    doc["gate"]["passes"] = False
    doc["gate"]["checks"][0]["passes"] = False
    jsonio.write(path, doc)
    problems = contract.validate_dir(folder)
    assert any(f"search/{path.name}: published without passing its gate" in p for p in problems)
    assert any(f"search/{path.name}#/categories/" in p and "gate" in p for p in problems)
    # A term set marked sparse while it says published.
    doc = json.loads(json.dumps(was))
    cat = next(k for k, c in doc["categories"].items() if c["published"])
    doc["categories"][cat]["sparse"] = True
    jsonio.write(path, doc)
    problems = contract.validate_dir(folder)
    assert any(
        f"search/{path.name}#/categories/{cat}: published while sparse" in p for p in problems
    )


# ---------------------------------------------------------------- break pass on the start month
# Pull request 80, 2026-12-14. Under the rule one cell can decide a city: the first cell above
# zero is where its series starts, and a cell that is neither a reading nor a zero is not
# counted as a zero month. So these hold three things the build did not: a download reads only
# as Trends writes one, a file cannot say a check passed against its own numbers, and staging
# says which cities a new download moved.
REL = "search/tokyo.json"


# A download reads as Trends writes it.
@pytest.mark.parametrize(
    "cell",
    [
        "nan",  # neither a reading nor a zero: the month would not count as a zero month
        "-3",  # the same, and a share below zero
        "inf",
        "1e3",
        "101",  # Trends tops out at 100
        "0.5",  # Trends writes "<1", never the number
        "1.0",
        "1_0",  # Python reads this as 10
        "٣",  # a digit of another script, which Python reads as 3
        "",
        "< 1",
    ],
)
def test_a_cell_trends_would_not_write_stops_the_parse(cell):
    """A cell is "<1" or a whole number from 0 to 100. Anything else used to be read as
    whatever Python's float() made of it, and could start a city's series or dodge the count
    of zero months."""
    items = ["a + b", "c"]
    text = _csv(items, "Tokyo", [("2004-01", ["10", cell]), ("2004-02", ["0", "3"])])
    with pytest.raises(ValueError, match="2004-01"):
        parse(text, items, ["economy", "safety"])


def test_the_cells_trends_does_write_still_read():
    items = ["a + b", "c"]
    rows = [("2004-01", ["100", " <1 "]), ("2004-02", ["0", "07"])]
    d = parse(_csv(items, "Tokyo", rows), items, ["economy", "safety"])
    assert d.values == {
        "2004-01": {"economy": 100.0, "safety": 0.5},
        "2004-02": {"economy": 0.0, "safety": 7.0},
    }


def test_a_month_given_twice_stops_the_parse():
    """The second row for a month silently replaced the first, so one added line could put a
    reading in an early month (or take one out) without changing the months a file covers."""
    items = ["a + b", "c"]
    rows = [("2004-01", ["0", "0"]), ("2004-02", ["4", "3"]), ("2004-01", ["9", "9"])]
    with pytest.raises(ValueError, match="2004-01.*twice"):
        parse(_csv(items, "Tokyo", rows), items, ["economy", "safety"])


@pytest.mark.parametrize("month", ["2004-1", "2004-13", "٢٠٠٤-٠١", "2004/01", "Total"])
def test_a_row_that_is_not_a_month_stops_the_parse(month):
    """Such a row was skipped without a word. A skipped early row with the area's first
    reading in it would start the series later than Google's data does."""
    items = ["a + b", "c"]
    rows = [("2004-01", ["0", "0"]), (month, ["5", "5"]), ("2004-03", ["4", "3"])]
    with pytest.raises(ValueError, match="not a month"):
        parse(_csv(items, "Tokyo", rows), items, ["economy", "safety"])


def test_blank_lines_after_the_rows_are_still_fine():
    items = ["a + b", "c"]
    text = _csv(items, "Tokyo", [("2004-01", ["1", "2"])]) + "\n\n"
    assert list(parse(text, items, ["economy", "safety"]).values) == ["2004-01"]


def test_a_download_with_a_cell_that_is_no_trends_value_fails_the_raw_check(tokyo_raw):
    area, jobs, raw = tokyo_raw
    job = jobs[0]
    data = [(m, ["5"] * len(job["items"])) for m in MONTHS]
    data[3] = (MONTHS[3], ["nan"] + ["5"] * (len(job["items"]) - 1))
    row = _download(raw, job, "2026-12-12T12:00:00Z", _csv(job["items"], "Tokyo", data))
    _add_rows(raw, [row])
    problems = B.raw_problems(raw)
    assert len(problems) == 1 and "does not read as its job's request" in problems[0]
    assert MONTHS[3] in problems[0]
    with pytest.raises(ValueError, match=MONTHS[3]):
        B.build_all(raw)


# A file cannot pass a check against its own numbers.
def _late(tokyo_raw, months_of_data):
    empty = len(MONTHS) - months_of_data
    return _tokyo(
        tokyo_raw,
        lambda req, cat, mi, pull: "0" if mi < empty else str(20 + (mi + len(cat) + pull) % 60),
    )


def _gates(doc):
    return [doc["gate"]] + [c["gate"] for c in doc["categories"].values()]


def test_a_file_cannot_show_a_city_with_under_five_years_by_saying_the_check_passed(tokyo_raw):
    """A city with 59 months from its start month, edited by hand to say the five-year check
    passed. The build copies a staged file as it stands, and the validator read only the count
    of months, so it had nothing to say."""
    doc = _late(tokyo_raw, 59)
    assert doc["published"] is False
    for gate in _gates(doc):
        _check(gate, "history")["passes"] = True
        gate["passes"] = True
    doc["published"] = True
    for c in doc["categories"].values():
        c["published"] = True
    problems = contract.validate_doc(REL, doc)
    assert any("history" in p and "59" in p for p in problems), problems


def test_the_five_year_check_in_a_file_is_the_one_in_gates_yml(tokyo_raw):
    need = base_config.load("gates")["search"]["min_months_from_start"]
    assert need == 60
    doc = _late(tokyo_raw, 59)
    for gate in _gates(doc):
        h = _check(gate, "history")
        h["required"], h["passes"] = 12, True
        gate["passes"] = True
    doc["published"] = True
    for c in doc["categories"].values():
        c["published"] = True
    problems = contract.validate_doc(REL, doc)
    assert any("history" in p and "gates.yml" in p for p in problems), problems


def test_a_term_set_over_the_ten_percent_line_cannot_be_marked_under_it(tokyo_raw):
    """The 10% line applies unchanged from the start month on. A file that calls a set with
    more zero months than that "not sparse" is not what the gate decided."""
    limit = base_config.load("gates")["search"]["max_zero_month_share"]
    assert limit == 0.10
    was = _late(tokyo_raw, 66)

    def broken(change):
        doc = json.loads(json.dumps(was))
        change(doc["categories"]["safety"])
        return contract.validate_doc(REL, doc)

    assert contract.validate_doc(REL, was) == []

    # More zero months than the line allows, and the file still says the set is shown.
    def over(c):
        c["zero_month_share"] = 0.3
        _check(c["gate"], "not_sparse")["measured"] = 0.3

    assert any("categories/safety" in p and "not_sparse" in p for p in broken(over))

    # The check measured one share and the file states another.
    def two_numbers(c):
        c["zero_month_share"] = 0.02

    assert any("categories/safety" in p and "not_sparse" in p for p in broken(two_numbers))

    # A looser line than the one in gates.yml.
    def looser(c):
        _check(c["gate"], "not_sparse")["required"] = 0.5

    assert any("categories/safety" in p and "gates.yml" in p for p in broken(looser))

    # Sparse by the check, not sparse by the flag the site reads.
    def flag(c):
        g = c["gate"]
        _check(g, "not_sparse").update(passes=False, measured=0.3)
        g["passes"] = False
        c["zero_month_share"], c["published"] = 0.3, False

    assert any("categories/safety" in p and "sparse" in p for p in broken(flag))


def test_a_gate_passes_only_when_every_check_in_it_does(tokyo_raw):
    doc = _late(tokyo_raw, 59)
    doc["gate"]["passes"] = True  # the history check under it still says it failed
    problems = contract.validate_doc(REL, doc)
    assert any("gate" in p and "passes" in p for p in problems), problems


def test_every_staged_and_published_search_file_still_passes_the_validator(data_dir):
    """The new checks hold on the real files: every staged city and every search file in the
    data folder."""
    staged = sorted(C.STAGED_DIR.glob("*.json"))
    assert len(staged) > 100
    for f in staged:
        assert contract.validate_doc(f"search/{f.name}", jsonio.read(f)) == [], f.name
    published = sorted((data_dir / "search").glob("*.json"))
    assert len(published) > 50
    for f in published:
        assert contract.validate_doc(f"search/{f.name}", jsonio.read(f)) == [], f.name


# Staging says what a new download moved.
def _late_start_box(stage_box, empty=10):
    """Tokyo's raw folder rewritten so its data starts in month ``empty``: 62 months from the
    start, every set under the line. Staged once, so there is a file to compare with."""
    jobs, raw, pulls_file, staged = stage_box
    shutil.rmtree(raw)
    _write_raw(
        raw,
        jobs,
        lambda req, cat, mi, pull: "0" if mi < empty else str(20 + (mi + len(cat) + pull) % 60),
    )
    assert cli.run("stage") == 0
    doc = json.loads((staged / "tokyo.json").read_text(encoding="utf-8"))
    assert doc["method"]["start"]["month"] == MONTHS[empty] and doc["published"] is True
    return jobs, raw, pulls_file, staged


def _pull_with_an_early_reading(raw, jobs, at, when="2026-12-12T12:00:00Z", empty=10):
    """A third download of request A: the same data, and one "<1" in month ``at``."""
    a = next(j for j in jobs if j["request"] == "A")

    def cell(cat, mi):
        if mi == at and cat == "housing":
            return "<1"
        return "0" if mi < empty else str(20 + (mi + len(cat) + 2) % 60)

    data = [(m, [cell(c, mi) for c in a["categories"]]) for mi, m in enumerate(MONTHS)]
    _add_rows(raw, [_download(raw, a, when, _csv(a["items"], "Tokyo", data))])


def test_stage_says_when_a_new_download_moves_a_start_month_and_hides_a_city(stage_box, capsys):
    """Downloads are samples. A later one can show a first reading in a month that read zero
    before: the series then starts there, the months between count as zeros, and a city that
    was shown is hidden. That is the rule, and staging used to do it without a word: it printed
    the staging point and nothing about the city."""
    jobs, raw, pulls_file, staged = _late_start_box(stage_box)
    capsys.readouterr()
    _pull_with_an_early_reading(raw, jobs, at=2)
    assert cli.run("stage") == 0
    out = capsys.readouterr().out
    doc = json.loads((staged / "tokyo.json").read_text(encoding="utf-8"))
    # The rule did what it says: an earlier start, eight more zero months, nothing shown.
    assert doc["method"]["start"]["month"] == MONTHS[2] and doc["published"] is False
    assert f"tokyo: start month moved from {MONTHS[10]} to {MONTHS[2]}" in out
    assert "tokyo: search is no longer shown (9 term sets before)" in out
    assert "search shown for 0 cities, 1 before" in out


def test_stage_says_nothing_moved_when_nothing_did(stage_box, capsys):
    jobs, raw, pulls_file, staged = _late_start_box(stage_box)
    capsys.readouterr()
    _pull_with_an_early_reading(raw, jobs, at=10)  # a reading where the data already starts
    assert cli.run("stage") == 0
    out = capsys.readouterr().out
    assert "start month moved from" not in out and "no longer shown" not in out
    assert "no start month moved and no city gained or lost search" in out


def test_stage_says_when_a_city_gains_search_or_term_sets(stage_box, capsys):
    jobs, raw, pulls_file, staged = stage_box
    assert cli.run("stage") == 0
    out = capsys.readouterr().out
    # Nothing was staged before, so the city is new to the folder.
    assert "tokyo: staged for the first time, search shown (7 term sets)" in out
    assert "search shown for 1 city, 0 before" in out


def test_the_staging_report_reads_a_damaged_old_file_as_no_file(stage_box, capsys):
    """The report compares with what was staged before. A half-written old file is replaced
    by the rebuild and must not stop it."""
    jobs, raw, pulls_file, staged = stage_box
    (staged / "tokyo.json").write_text('{"city": "tokyo", "meth', encoding="utf-8")
    assert cli.run("stage") == 0
    assert "tokyo: staged for the first time" in capsys.readouterr().out
    assert _tree(staged) == {"tokyo.json": B.build_all(raw)["tokyo"]}


# ----------------------------------- break pass on "every download of the area" (2026-12-14)
def _own_job(issue="safety"):
    return next(
        j for j in P.build_plan()["jobs"] if "tokyo" in j["cities"] and j["request"] == f"S-{issue}"
    )


def test_a_sets_own_download_of_another_area_cannot_start_the_series(tokyo_raw):
    """A set's own download now decides where a city's series starts, so it has to be a
    download of the city's area. The shared requests were held to one area; a set's own request
    was not, and one that Google answered for another place moved the city's start month."""
    area, jobs, raw = tokyo_raw
    shutil.rmtree(raw)
    _write_raw(raw, jobs, _empty_until(6))
    solo = _own_job()
    data = [(m, ["9" if mi == 1 else "0" if mi < 6 else "40"]) for mi, m in enumerate(MONTHS)]
    text = _csv(solo["items"], "Osaka", data)
    _add_rows(raw, [_download(raw, solo, "2026-12-10T10:00:00Z", text)])
    with pytest.raises(ValueError, match="names another area"):
        B.build_all(raw)


def test_the_raw_check_names_a_request_answered_for_another_area(tokyo_raw):
    """Each round on the Mac's branch is checked before anything is staged, so the fault shows
    the day the download is made and not at the next staging."""
    area, jobs, raw = tokyo_raw
    solo = _own_job()
    text = _csv(solo["items"], "Osaka", [(m, ["40"]) for m in MONTHS])
    _add_rows(raw, [_download(raw, solo, "2026-12-10T10:00:00Z", text)])
    assert B.raw_problems(raw) == [
        f"{solo['geo']}: its requests' downloads name different areas ['Osaka', 'Tokyo']"
    ]


def test_a_sets_own_reading_after_the_shared_requests_last_month_stops_the_build(tokyo_raw):
    """A reading before the first month the shared requests cover is named when the build
    stops. One after their last month stopped it with KeyError('economy')."""
    area, jobs, raw = tokyo_raw
    shutil.rmtree(raw)
    _write_raw(raw, jobs, lambda req, cat, mi, pull: "0")
    solo = _own_job()
    data = [(m, ["0"]) for m in MONTHS] + [("2010-01", ["7"])]
    text = _csv(solo["items"], "Tokyo", data)
    _add_rows(raw, [_download(raw, solo, "2026-12-10T10:00:00Z", text)])
    with pytest.raises(ValueError, match="after 2009-12, the last month the shared requests"):
        B.build_all(raw)


def test_a_later_month_in_a_sets_own_download_changes_nothing_where_the_area_has_data(tokyo_raw):
    """A set's own request pulled a month after the shared ones covers one month more. The
    city's months stay those of the shared requests and its start month where it was."""
    area, jobs, raw = tokyo_raw
    shutil.rmtree(raw)
    _write_raw(raw, jobs, _empty_until(6))
    before = json.loads(B.build_all(raw)["tokyo"])
    solo = _own_job()
    rows = []
    for when in ("2026-12-10T10:00:00Z", "2026-12-11T11:00:00Z"):
        data = [(m, ["0" if mi < 6 else "40"]) for mi, m in enumerate(MONTHS)]
        text = _csv(solo["items"], "Tokyo", [*data, ("2010-01", ["33"])])
        rows.append(_download(raw, solo, when, text))
    _add_rows(raw, rows)
    doc = json.loads(B.build_all(raw)["tokyo"])
    assert contract.validate_doc("search/tokyo.json", doc) == []
    assert doc["method"]["start"] == before["method"]["start"]
    assert doc["months"] == before["months"]
    safety = doc["categories"]["safety"]
    assert safety["index_request"] == "S-safety" and len(safety["index"]) == len(doc["months"])


def test_a_sets_own_download_after_the_staging_point_does_not_start_the_series(tokyo_raw):
    area, jobs, raw = tokyo_raw
    shutil.rmtree(raw)
    _write_raw(raw, jobs, _empty_until(6))
    _own_request(
        raw,
        "safety",
        lambda mi, pull: "5" if mi == 1 else "0" if mi < 6 else "40",
        whens=("2026-12-10T10:00:00Z",),
    )

    def start(through):
        return json.loads(B.build_all(raw, through)["tokyo"])["method"]["start"]["month"]

    assert start("2026-12-10T09:59:59Z") == MONTHS[6]
    assert start("2026-12-10T10:00:00Z") == MONTHS[1]


def test_stage_says_when_a_sets_own_download_moves_a_start_month(stage_box, capsys):
    """Second and third pulls of the one-set requests are what the next staging brings in."""
    jobs, raw, pulls_file, staged = _late_start_box(stage_box)
    capsys.readouterr()
    _own_request(
        raw,
        "housing",
        lambda mi, pull: "<1" if mi == 2 else "0",
        whens=("2026-12-12T12:00:00Z",),
    )
    assert cli.run("stage") == 0
    out = capsys.readouterr().out
    assert f"tokyo: start month moved from {MONTHS[10]} to {MONTHS[2]}" in out
    assert "tokyo: search is no longer shown (9 term sets before)" in out


# ---------------------------------------------------------------- the monthly refresh
# Each month the plan's range ends a month later and every request is downloaded again
# (DECISIONS.md, "Search refreshes itself monthly on the Mac"). A download's range is named by
# its last month. What follows holds the rule a monthly download enters under.
NEXT = [*MONTHS, "2010-01"]  # the range after one roll


def _month_later(raw, job, whens, cell, months=NEXT):
    """Downloads of ``job`` in the next month's range: ``cell(set, month number, pull)``."""
    rows = []
    for pull, when in enumerate(whens):
        data = [(m, [cell(c, mi, pull) for c in job["categories"]]) for mi, m in enumerate(months)]
        text = _csv(job["items"], "Tokyo", data)
        rows.append(_download(raw, job, when, text, name=f"{when[:10]}-{len(months)}"))
    _add_rows(raw, rows)


def _figures(doc):
    """Everything in a search file but the list of downloads it read and their dates."""
    out = json.loads(json.dumps(doc))
    out["method"].pop("retrieved_between")
    out["provenance"].pop("inputs")
    return out


TWO_DAYS = ("2027-01-03T10:00:00Z", "2027-01-04T11:00:00Z")


def test_after_a_roll_a_city_moves_to_the_new_range_once_both_requests_have_two_pulls(tokyo_raw):
    """Rolling forward. The new range is built once it is complete, from its own downloads
    alone: a Trends value is scaled to the highest point of its range, so downloads of two
    ranges are never averaged."""
    area, jobs, raw = tokyo_raw
    before = json.loads(B.build_all(raw)["tokyo"])
    assert before["months"][-1] == "2009-12"
    assert before["method"]["date_range"] == "2004-01-01 2009-12-31"

    def cell(c, mi, pull):
        return str(30 + (mi + len(c) + pull) % 40)

    for job in jobs:
        _month_later(raw, job, TWO_DAYS, cell)
    doc = json.loads(B.build_all(raw)["tokyo"])
    assert contract.validate_doc("search/tokyo.json", doc) == []
    assert doc["months"][-1] == "2010-01" and len(doc["months"]) == len(before["months"]) + 1
    assert doc["method"]["date_range"] == "2004-01-01 2010-01-31"
    assert doc["method"]["pulls_averaged"] == 2
    # the same figures as a folder that never held last month's downloads
    alone = raw.parent / "alone"
    alone.mkdir()
    with (alone / "manifest.csv").open("w", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerow(B.MANIFEST_FIELDS)
    for job in jobs:
        _month_later(alone, job, TWO_DAYS, cell)
    assert _figures(json.loads(B.build_all(alone)["tokyo"])) == _figures(doc)
    # and every download of the area is still listed as read: the old range counts for the
    # start month
    assert len(doc["provenance"]["inputs"]) == 8


@pytest.mark.parametrize("which", ["one of each", "two of A, one of B", "two of A, none of B"])
def test_a_month_with_one_pull_only_keeps_last_months_figures(tokyo_raw, which):
    """A month with one pull only. Until both shared requests have two downloads of the new
    range, at least 20 hours apart, the city's figures are last month's, to the last digit.
    The Mac being off, or Google blocking it, costs a month and never publishes a figure that
    rests on one sample."""
    area, jobs, raw = tokyo_raw
    before = json.loads(B.build_all(raw)["tokyo"])

    def cell(c, mi, pull):
        return str(30 + (mi + len(c) + pull) % 40)

    a = next(j for j in jobs if j["request"] == "A")
    b = next(j for j in jobs if j["request"] == "B")
    if which == "one of each":
        _month_later(raw, a, TWO_DAYS[:1], cell)
        _month_later(raw, b, TWO_DAYS[:1], cell)
    elif which == "two of A, one of B":
        _month_later(raw, a, TWO_DAYS, cell)
        _month_later(raw, b, TWO_DAYS[:1], cell)
    else:
        _month_later(raw, a, TWO_DAYS, cell)
    doc = json.loads(B.build_all(raw)["tokyo"])
    assert contract.validate_doc("search/tokyo.json", doc) == []
    assert _figures(doc) == _figures(before)
    assert doc["months"][-1] == "2009-12" and doc["method"]["date_range"] == "2004-01-01 2009-12-31"
    # the new downloads were read (for the start month) and the file says so
    assert doc["method"]["retrieved_between"][1] == "2027-01-04" if "two" in which else "2027-01-03"
    assert len(doc["provenance"]["inputs"]) > len(before["provenance"]["inputs"])


def test_two_pulls_of_the_new_range_on_the_same_day_are_one_pull(tokyo_raw):
    area, jobs, raw = tokyo_raw
    before = json.loads(B.build_all(raw)["tokyo"])
    for job in jobs:
        _month_later(
            raw, job, ("2027-01-03T10:00:00Z", "2027-01-03T12:00:00Z"), lambda c, mi, pull: "44"
        )
    assert _figures(json.loads(B.build_all(raw)["tokyo"])) == _figures(before)


def test_a_new_months_single_download_counts_for_the_start_month_at_once(tokyo_raw):
    """Every download of the area counts for the start month (Cayden, 2026-12-14), whatever
    range it covers and however few there are of its range. One download of the new month
    with an earlier reading moves the start while the figures are still last month's."""
    area, jobs, raw = tokyo_raw
    shutil.rmtree(raw)
    _write_raw(raw, jobs, _empty_until(10))
    before = json.loads(B.build_all(raw)["tokyo"])
    assert before["method"]["start"]["month"] == MONTHS[10] and before["published"] is True
    a = next(j for j in jobs if j["request"] == "A")
    _month_later(
        raw,
        a,
        TWO_DAYS[:1],
        lambda c, mi, pull: "<1" if (mi == 8 and c == "housing") else "0" if mi < 10 else "40",
    )
    doc = json.loads(B.build_all(raw)["tokyo"])
    assert contract.validate_doc("search/tokyo.json", doc) == []
    assert doc["method"]["start"]["month"] == MONTHS[8]
    assert doc["months"][0] == MONTHS[8] and doc["months"][-1] == "2009-12"
    # the two months now in the file read zero in last month's downloads
    assert all(c["share"][0] is None or c["share"][0] == 0 for c in doc["categories"].values())


def test_a_city_whose_new_download_would_hide_it_is_hidden_when_staged_and_named(stage_box, capsys):
    """A city whose new download would hide it. Tokyo is shown with a start in November 2004.
    The first download of the new month reads "<1" in March 2004. Nothing changes while the
    download is not staged. Staging it moves the start month, the eight months between count
    as zeros, every set goes over the 10% line and the city is hidden, as Mersin was on
    2026-12-15. `search stage` names it, and so does `search compare` against the files the
    data branch holds, which is what the Mac job puts in its pull request."""
    jobs, raw, pulls_file, staged = _late_start_box(stage_box)
    capsys.readouterr()
    base = staged.parent / "base"
    shutil.copytree(staged, base)
    a = next(j for j in jobs if j["request"] == "A")
    _month_later(
        raw,
        a,
        TWO_DAYS[:1],
        lambda c, mi, pull: "<1" if (mi == 2 and c == "housing") else "0" if mi < 10 else "40",
    )
    # downloaded and not staged: the build makes what it made
    assert cli.run("build") == 0 and _tree(staged) == _tree(base)
    capsys.readouterr()
    assert cli.run("stage") == 0
    out = capsys.readouterr().out
    doc = json.loads((staged / "tokyo.json").read_text(encoding="utf-8"))
    assert doc["method"]["start"]["month"] == MONTHS[2] and doc["published"] is False
    assert doc["months"][-1] == "2009-12"  # still last month's range: one pull is not a figure
    assert f"tokyo: start month moved from {MONTHS[10]} to {MONTHS[2]}" in out
    assert "tokyo: search is no longer shown (9 term sets before)" in out
    assert cli.run("compare", against=str(base)) == 0
    said = capsys.readouterr().out.splitlines()
    assert said == [
        f"tokyo: start month moved from {MONTHS[10]} to {MONTHS[2]}",
        "tokyo: search is no longer shown (9 term sets before)",
        "search shown for 0 cities, 1 before",
    ]
    # the Mac job opens an issue from the cities that lose search, and from nothing else
    assert cli.run("compare", against=str(base), lost=True) == 0
    assert capsys.readouterr().out.splitlines() == [
        "tokyo: search is no longer shown (9 term sets before)"
    ]
    with pytest.raises(ValueError, match="--against must be a folder"):
        cli.compare(str(base / "nowhere"))


def test_a_sets_own_index_comes_from_its_own_newest_complete_range(tokyo_raw):
    """A set's own request is pulled after the shared ones, so for some days each month the
    city is on the new range and the set's own request still on the old one. The index then
    stays that of the old range (it has no value for the newest month) and moves when the own
    request has two downloads of the new range. It is never an average over two ranges, and
    it does not fall back to the coarser shared request in between."""
    area, jobs, raw = tokyo_raw
    _own_request(raw, "safety", lambda mi, pull: str(40 + mi % 30 + pull))
    for job in jobs:
        _month_later(raw, job, TWO_DAYS, lambda c, mi, pull: str(30 + (mi + len(c) + pull) % 40))
    doc = json.loads(B.build_all(raw)["tokyo"])
    assert contract.validate_doc("search/tokyo.json", doc) == []
    safety = doc["categories"]["safety"]
    assert doc["months"][-1] == "2010-01" and safety["index_request"] == "S-safety"
    assert safety["index"][-1] is None and safety["index"][-2] == 40 + 71 % 30 + 0.5
    # one download of the new range changes nothing in the index
    solo = _own_job()
    _month_later(raw, solo, ("2027-01-05T10:00:00Z",), lambda c, mi, pull: "90")
    again = json.loads(B.build_all(raw)["tokyo"])
    assert again["categories"]["safety"]["index"] == safety["index"]
    # the second one moves it to the new range
    _month_later(raw, solo, ("2027-01-06T11:00:00Z",), lambda c, mi, pull: "90")
    moved = json.loads(B.build_all(raw)["tokyo"])["categories"]["safety"]
    assert moved["index"][-1] == 90 and set(moved["index"]) == {90}


# ------------------------------------ the cities that lose search (Cayden, 2026-12-30)
def _staged_doc(sets_shown, start="2004-01"):
    cats = {f"set{i}": {"published": i < sets_shown} for i in range(3)}
    return {"published": sets_shown > 0, "categories": cats, "method": {"start": {"month": start}}}


def test_lost_search_names_only_the_cities_whose_search_line_is_gone():
    """The issue the Mac job opens is for a city that had a search line and has none now. A
    city that lost one of its term sets, gained search, moved its start month or never had
    search is in the pull request's report and not in the issue."""
    before = {
        "hidden": _staged_doc(2),
        "gone": _staged_doc(1),
        "fewer": _staged_doc(3),
        "moved": _staged_doc(2, start="2010-05"),
        "never": _staged_doc(0),
        "back": _staged_doc(0),
        "left_unshown": _staged_doc(0),
    }
    after = {
        "hidden": _staged_doc(0),
        "fewer": _staged_doc(1),
        "moved": _staged_doc(2, start="2009-01"),
        "never": _staged_doc(0),
        "back": _staged_doc(2),
        "new": _staged_doc(3),
    }
    lost = cli.lost_search(before, after)
    assert lost == [
        "gone: no longer staged (search was shown, 1 term set)",
        "hidden: search is no longer shown (2 term sets before)",
    ]
    # the same words as the report, so the issue and the pull request say one thing
    report = cli.staging_changes(before, after)
    assert set(lost) <= set(report)
    assert "left_unshown: no longer staged" in report
    assert cli.lost_search(before, before) == [] and cli.lost_search({}, after) == []


def test_compare_refuses_a_folder_with_no_staged_file(stage_box, tmp_path):
    """An empty folder would read as "no city lost its search", and the job would say nothing.
    No answer is not the answer no."""
    jobs, raw, pulls_file, staged = stage_box
    assert cli.run("stage") == 0
    empty = tmp_path / "empty"
    empty.mkdir()
    for lost in (False, True):
        with pytest.raises(ValueError, match="holds no staged search file"):
            cli.compare(str(empty), lost)


# ------------------------------------ only what a page reads is asked for (2026-12-30)
def _tokyo_index_jobs():
    return {
        j["categories"][0]: j
        for j in P.build_plan()["jobs"]
        if j["cities"] == ["tokyo"] and j["phase"] == "index"
    }


def test_a_sets_own_request_is_asked_for_only_where_it_has_an_official_figure(monkeypatch):
    """The site reads a set's own index in one place, the alignment figures, where the set
    stands beside a published official figure. Only those requests are asked for. Every
    request stays in the plan with its id, so its downloads stay known to the raw check."""
    monkeypatch.setattr(P, "official_pairs", lambda: {("tokyo", "housing")})
    plan = P.build_plan()
    assert plan["index_requests_for"] == "paired"
    assert all(j["asked"] is True for j in plan["jobs"] if j["phase"] == "share")
    mine = _tokyo_index_jobs()
    assert set(mine) == set(T.search_issues())
    assert {c for c, j in mine.items() if j["asked"]} == {"housing"}
    asked = [j for j in plan["jobs"] if j["phase"] == "index" and j["asked"]]
    assert [j["id"] for j in asked] == [mine["housing"]["id"]]
    # the plan as it was: every request asked for, and nothing else about a job differs
    monkeypatch.setitem(C.pulls(), "index_requests_for", "all")
    plan_all = P.build_plan()
    assert plan_all["index_requests_for"] == "all"
    assert all(j["asked"] is True for j in plan_all["jobs"])
    assert [{**j, "asked": True} for j in plan["jobs"]] == plan_all["jobs"]
    # a job two cities share is asked for when either has the figure
    monkeypatch.setitem(C.pulls(), "index_requests_for", "paired")
    monkeypatch.setattr(P, "official_pairs", lambda: {("fort-worth", "safety")})
    shared = [j for j in P.build_plan()["jobs"] if j["phase"] == "index" and j["asked"]]
    assert [sorted(j["cities"]) for j in shared] == [["dallas", "fort-worth"]]


@pytest.mark.parametrize("value", ["some", "", None, True, "ALL"])
def test_a_setting_the_plan_does_not_know_stops_it(monkeypatch, value):
    """A slip in the setting is not read as "all": that is hundreds of downloads a month,
    each one a chance of a stray early reading."""
    monkeypatch.setitem(C.pulls(), "index_requests_for", value)
    with pytest.raises(ValueError, match="index_requests_for"):
        P.build_plan()
    monkeypatch.delitem(C.pulls(), "index_requests_for")
    with pytest.raises(ValueError, match="index_requests_for"):
        P.build_plan()


def test_every_search_pair_alignment_publishes_has_its_own_request_asked_for():
    """What "a page reads" means, held to the data: every search pair the alignment page
    shows is a set whose own request the plan asks for. If alignment ever published a pair
    the plan does not ask for, its second form would go stale without a word."""
    plan = P.build_plan()
    asked = {
        (city, j["categories"][0])
        for j in plan["jobs"]
        if j["phase"] == "index" and j["asked"]
        for city in j["cities"]
    }
    alignment = json.loads((P.DATA_DIR / "alignment.json").read_text(encoding="utf-8"))
    shown = {
        (city, issue)
        for city, issues in alignment["cities"].items()
        for issue, pairs in issues.items()
        if (pairs.get("search") or {}).get("published")
    }
    assert shown, "alignment.json publishes no search pair: the test reads the wrong field"
    # (a study city whose search area is not a metro, London, has no request at all)
    in_plan = {c for j in plan["jobs"] for c in j["cities"]}
    assert {p for p in shown if p[0] in in_plan} <= asked
    # and the plan asks for nothing more: each of those requests has a published official
    # figure in one of the cities it serves (two cities of one metro share a request)
    paired = P.official_pairs()
    for j in plan["jobs"]:
        if j["phase"] == "index":
            has_figure = any((c, j["categories"][0]) in paired for c in j["cities"])
            assert j["asked"] == has_figure, j["id"]


def test_a_request_that_is_not_asked_for_is_never_due_and_nothing_waits_for_it(
    tokyo_raw, tmp_path, monkeypatch
):
    """The Mac's `due_jobs.py` and the pipeline's count agree on it: a set's own request that
    no page reads is in the plan, is never due, and is not among the requests `search
    progress` counts. Its downloads are still read."""
    area, jobs, raw = tokyo_raw
    monkeypatch.setattr(C, "RAW_DIR", raw)
    monkeypatch.setattr(P, "official_pairs", lambda: {("tokyo", "housing")})
    mine = _tokyo_index_jobs()
    root = tmp_path / "pipeline"
    (root / "inputs/search").mkdir(parents=True)
    (root / "inputs/search/raw").symlink_to(raw, target_is_directory=True)
    (root / "inputs/search/plan.json").write_text(P.plan_text(), encoding="utf-8")
    due = _run_due(root, {"OCH_PULLS_MIN_ONLY": "1"})
    ids = {c: j["id"] for c, j in mine.items()}
    assert ids["housing"] in due and ids["safety"] not in due
    assert not ({i for c, i in ids.items() if c != "housing"} & set(due))
    # the same without the monthly job's switch: not asked for is not asked for
    assert ids["safety"] not in _run_due(root)
    p = B.progress(raw)
    assert p["index_requests_for"] == "paired"
    assert p["index"]["jobs"] == 1 and p["index"]["settled"] == 0
    assert p["index"]["not_asked"] == len(P.build_plan()["jobs"]) - p["share"]["jobs"] - 1
    assert p["share"]["not_asked"] == 0
    rows = {r["job"]: r for r in B.status_rows(raw)}
    assert rows[ids["housing"]]["asked"] is True and rows[ids["safety"]]["asked"] is False
    # downloads of a request that is not asked for are counted where they exist, and read
    _own_request(raw, "safety", lambda mi, pull: "40")
    assert {r["job"]: r for r in B.status_rows(raw)}[ids["safety"]]["pulls"] == 2
    doc = json.loads(B.build_all(raw)["tokyo"])
    assert doc["categories"]["safety"]["index_request"] == "S-safety"
    assert B.raw_problems(raw) == []
    # once the plan asks for all, it is due like any other
    monkeypatch.setitem(C.pulls(), "index_requests_for", "all")
    monkeypatch.setitem(C.pulls(), "date_range", "2004-01-01 2010-01-31")
    (root / "inputs/search/plan.json").write_text(P.plan_text(), encoding="utf-8")
    assert ids["safety"] in _run_due(root, {"OCH_PULLS_MIN_ONLY": "1"})


def test_a_plan_written_before_the_mark_asks_for_every_request(tokyo_raw, tmp_path, monkeypatch):
    """The Mac may hold a plan.json from before `asked` existed (the job's branch, until its
    first run writes the plan again). Such a plan asks for every job, as it always did."""
    area, jobs, raw = tokyo_raw
    plan = json.loads(P.plan_text())
    for j in plan["jobs"]:
        del j["asked"]
    root = tmp_path / "pipeline"
    (root / "inputs/search/raw").mkdir(parents=True)
    (root / "inputs/search/plan.json").write_text(json.dumps(plan), encoding="utf-8")
    assert len(_run_due(root, {"OCH_PULLS_MIN_ONLY": "1"})) == len(plan["jobs"])


def _plan_box(tmp_path, monkeypatch):
    """A copy of the search config and a plan file of its own, for ``search roll``.

    The copy's range ends in November 2026 whatever month the repo's plan has
    reached: the monthly job rolls the real one forward, and these tests run on
    its pull request too.
    """
    cfg = tmp_path / "search"
    cfg.mkdir()
    shutil.copy(C.SEARCH_DIR / "areas.yml", cfg / "areas.yml")
    text = (C.SEARCH_DIR / "pulls.yml").read_text(encoding="utf-8")
    line = f'date_range: "{C.pulls()["date_range"]}"'
    assert text.count(line) == 1
    (cfg / "pulls.yml").write_text(
        text.replace(line, 'date_range: "2004-01-01 2026-11-30"'), encoding="utf-8"
    )
    monkeypatch.setattr(C, "SEARCH_DIR", cfg)
    monkeypatch.setattr(cli, "PLAN", tmp_path / "plan.json")
    C.pulls.cache_clear()
    return cfg / "pulls.yml", tmp_path / "plan.json"


def test_roll_moves_the_range_forward_and_only_forward(tmp_path, monkeypatch):
    from datetime import date

    pulls_file, plan_file = _plan_box(tmp_path, monkeypatch)
    try:
        before = pulls_file.read_text(encoding="utf-8")
        old = C.pulls()["date_range"]
        ids = [j["id"] for j in P.build_plan()["jobs"]]
        third = date(2027, 1, 3)
        # a month that has not ended (by UTC) cannot be asked for
        for month in ("2027-01", "2027-02"):
            with pytest.raises(ValueError, match="has not ended yet on 2027-01-03"):
                cli.roll(month, today=third)
        for bad in ("2026-13", "2026-1", "", "2026-12-31", "٢٠٢٦-١٢", None):
            with pytest.raises(ValueError, match="--through must be a month"):
                cli.roll(bad, today=third)
        assert pulls_file.read_text(encoding="utf-8") == before and not plan_file.exists()
        assert cli.roll("2026-12", today=third) == "2004-01-01 2026-12-31"
        after = pulls_file.read_text(encoding="utf-8")
        assert after == before.replace(
            f'date_range: "{old}"', 'date_range: "2004-01-01 2026-12-31"'
        )
        assert B.plan_window() == "2026-12"
        plan = json.loads(plan_file.read_text(encoding="utf-8"))
        assert plan["date_range"] == "2004-01-01 2026-12-31"
        # a request keeps its id, and so its history, from month to month
        assert [j["id"] for j in plan["jobs"]] == ids
        assert all("2026-12-31" in j["url"] and "2026-11-30" not in j["url"] for j in plan["jobs"])
        # again: nothing to do
        assert cli.roll("2026-12", today=third) == "2004-01-01 2026-12-31"
        assert pulls_file.read_text(encoding="utf-8") == after
        # never back
        with pytest.raises(ValueError, match="does not move back"):
            cli.roll("2026-11", today=third)
        # a February of a leap year ends on the 29th
        assert cli.roll("2028-02", today=date(2028, 3, 3)) == "2004-01-01 2028-02-29"
        assert list(pulls_file.parent.glob("*.part")) == []
    finally:
        C.pulls.cache_clear()


def test_roll_refuses_a_file_with_two_range_lines(tmp_path, monkeypatch):
    from datetime import date

    pulls_file, plan_file = _plan_box(tmp_path, monkeypatch)
    try:
        text = pulls_file.read_text(encoding="utf-8")
        pulls_file.write_text(text + 'date_range: "2004-01-01 2026-10-31"\n', encoding="utf-8")
        C.pulls.cache_clear()
        with pytest.raises(ValueError, match="exactly one date_range line"):
            cli.roll("2026-12", today=date(2027, 1, 3))
        assert not plan_file.exists()
    finally:
        C.pulls.cache_clear()


def _run_due(root, env=None):
    import os
    import subprocess
    import sys

    tool = Path(__file__).resolve().parents[1] / "tools/trends/due_jobs.py"
    return subprocess.run(
        [sys.executable, "-I", str(tool), str(root), "0"],
        capture_output=True,
        text=True,
        check=True,
        env={**os.environ, **(env or {})},
    ).stdout.split()


def test_progress_and_due_jobs_count_only_downloads_of_the_plans_range(
    tokyo_raw, tmp_path, monkeypatch
):
    """After a roll every request is due again: last month's downloads are of another range.
    The pipeline's count (`search progress`, which the Mac job reads) and the Mac's own
    `due_jobs.py` (standard library only) must agree, request by request."""
    area, jobs, raw = tokyo_raw
    monkeypatch.setattr(C, "RAW_DIR", raw)
    # every set's own request is asked for here: this test is about ranges, not about which
    # requests the plan asks for (the tests below are)
    monkeypatch.setitem(C.pulls(), "index_requests_for", "all")
    solo = _own_request(raw, "safety", lambda mi, pull: "40")
    root = tmp_path / "pipeline"
    (root / "inputs/search").mkdir(parents=True)
    (root / "inputs/search/raw").symlink_to(raw, target_is_directory=True)

    def write_plan():
        (root / "inputs/search/plan.json").write_text(P.plan_text(), encoding="utf-8")

    mine = {j["id"] for j in [*jobs, solo]}

    def state():
        rows = {r["job"]: r for r in B.status_rows(raw) if r["job"] in mine}
        due = set(_run_due(root, {"OCH_PULLS_MIN_ONLY": "1"})) & mine
        # a job is due on the Mac exactly when the pipeline says it is not settled (the
        # downloads here are more than 20 hours old)
        assert due == {j for j, r in rows.items() if not r["settled"]}
        return {j: (r["pulls"], r["settled"]) for j, r in rows.items()}

    write_plan()
    assert set(state().values()) == {(2, True)}
    assert B.progress(raw)["window"] == "2009-12"
    # the plan rolls: nothing of the new range yet
    monkeypatch.setitem(C.pulls(), "date_range", "2004-01-01 2010-01-31")
    write_plan()
    assert set(state().values()) == {(0, False)}
    assert B.progress(raw)["window"] == "2010-01"
    a = next(j for j in jobs if j["request"] == "A")
    _month_later(raw, a, TWO_DAYS, lambda c, mi, pull: "40")
    now = state()
    assert now[a["id"]] == (2, True) and now[solo["id"]] == (0, False)
    # "not enough data", twice, after the range's last month: settled, and not asked again
    _add_rows(
        raw,
        [
            [solo["id"], "", when, "", "", "no_data", "warning Hmm"]
            for when in ("2027-01-05T10:00:00Z", "2027-01-06T10:00:00Z")
        ],
    )
    assert state()[solo["id"]] == (0, True)
    # the same two answers from before the range could be asked for do not count
    monkeypatch.setitem(C.pulls(), "date_range", "2004-01-01 2027-01-31")
    write_plan()
    assert set(state().values()) == {(0, False)}
    # without the switch the Mac goes on to a third pull, as the first month's loop did
    monkeypatch.setitem(C.pulls(), "date_range", "2004-01-01 2009-12-31")
    write_plan()
    assert a["id"] in _run_due(root) and a["id"] not in _run_due(root, {"OCH_PULLS_MIN_ONLY": "1"})


def test_progress_counts_the_repositorys_own_downloads():
    """On the repo's own folder, in whatever month its plan has reached. The monthly job's
    pull request runs this too, and from the 12th it builds with the shared requests it has,
    so the count is held to its order and not to "every shared request is done"."""
    p = B.progress()
    assert p["window"] == B.plan_window() == C.pulls()["date_range"].split()[1][:7]
    for phase in ("share", "index"):
        assert 0 <= p[phase]["enough"] <= p[phase]["settled"] <= p[phase]["jobs"]


def test_an_empty_staged_folder_stops_the_build(staged_copy):
    """With nothing staged the build went on and took search off every page without a word
    (an open item since 2026-12-13)."""
    for f in staged_copy.glob("*.json"):
        f.unlink()
    with pytest.raises(ValueError, match="holds no files"):
        _assemble()


def test_methods_states_the_search_pull():
    data = Path(__file__).resolve().parents[2] / "data"
    m = json.loads((data / "methods.json").read_text(encoding="utf-8"))
    sp = m["search_pull"]
    staged = {
        p.stem: json.loads(p.read_text(encoding="utf-8")) for p in C.STAGED_DIR.glob("*.json")
    }
    last = max(d["months"][-1] for d in staged.values())
    assert sp["window"] == [min(d["months"][0] for d in staged.values()), last]
    assert sp["cities_matched"] == len(staged)
    assert sp["cities_through_last_month"] == sum(d["months"][-1] == last for d in staged.values())
    cities = json.loads((data / "cities.json").read_text(encoding="utf-8"))["cities"]
    shown = sorted(
        c["id"] for c in cities if c["id"] in staged and c["voices"]["search"]["published"]
    )
    assert sp["published"] == shown and sp["cities_published"] == len(shown)


def test_a_download_that_covers_a_month_in_progress_fails_the_raw_check(tokyo_raw):
    """Trends shows a month that is not over as a part month. `search roll` never asks for
    one; a download that holds one all the same (a plan edited by hand, a wrong clock) is
    named by the check of the raw folder, which every pull request runs."""
    area, jobs, raw = tokyo_raw
    assert B.raw_problems(raw) == []
    a = next(j for j in jobs if j["request"] == "A")
    months = [*MONTHS, "2010-01"]
    for when in ("2010-01-20T10:00:00Z", "2009-12-31T23:59:59Z"):
        _month_later(raw, a, (when,), lambda c, mi, pull: "40", months=months)
    problems = B.raw_problems(raw)
    assert len(problems) == 2 and all("a month that was not over" in p for p in problems)
    # made on the first day of the next month it is sound
    box = raw.parent / "sound"
    shutil.copytree(raw, box)
    text = (box / "manifest.csv").read_text(encoding="utf-8")
    text = text.replace("2010-01-20T10:00:00Z", "2010-02-01T00:00:00Z")
    text = text.replace("2009-12-31T23:59:59Z", "2010-02-02T00:00:00Z")
    (box / "manifest.csv").write_text(text, encoding="utf-8")
    assert B.raw_problems(box) == []
