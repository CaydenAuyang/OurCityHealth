"""Thread 6: search areas, term sets, the pull plan, and averaging pulls into search files."""

import csv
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


MONTHS = [f"{y}-{m:02d}" for y in range(2004, 2007) for m in range(1, 13)]


def _value(job_i, cat_i, month_i, pull):
    if cat_i == 2 and month_i % 5 == 0:
        return "0"  # this set reads zero in one month in five: sparse
    return str(10 + (job_i * 7 + cat_i * 13 + month_i * 3 + pull) % 80)


@pytest.fixture
def tokyo_raw(tmp_path, monkeypatch):
    """Two pulls a day apart for both of Tokyo's jobs."""
    monkeypatch.setitem(C.pulls(), "date_range", "2004-01-01 2006-12-31")
    area = {a.city: a for a in A.matched()}["tokyo"]
    plan = P.build_plan()["jobs"]
    jobs = [j for j in plan if "tokyo" in j["cities"] and j["phase"] == "share"]
    raw = tmp_path / "raw"
    rows = []
    for ji, job in enumerate(jobs):
        for pull, when in enumerate(["2026-12-08T10:00:00Z", "2026-12-09T11:00:00Z"]):
            rel = f"{job['id']}/{when[:10]}.csv"
            data = [
                (m, [_value(ji, ci, mi, pull) for ci in range(len(job["items"]))])
                for mi, m in enumerate(MONTHS)
            ]
            (raw / rel).parent.mkdir(parents=True, exist_ok=True)
            (raw / rel).write_text(_csv(job["items"], "Tokyo", data), encoding="utf-8")
            rows.append([job["id"], rel, when, "x", "Tokyo", "ok", ""])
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


# ---------------------------------------------------------------- monthly pulls (option B)
LATER = MONTHS + ["2007-01"]


def _add_pulls(raw, job, label, months, whens, value=lambda ji, ci, mi, pull: "50"):
    rows = []
    for pull, when in enumerate(whens):
        rel = f"{job['id']}/{when[:10]}-{len(months)}.csv"
        data = [
            (m, [value(0, ci, mi, pull) for ci in range(len(job["items"]))])
            for mi, m in enumerate(months)
        ]
        (raw / rel).parent.mkdir(parents=True, exist_ok=True)
        (raw / rel).write_text(_csv(job["items"], label, data), encoding="utf-8")
        rows.append([job["id"], rel, when, "x", label, "ok", ""])
    with (raw / "manifest.csv").open("a", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerows(rows)


def test_pulls_of_two_windows_are_never_averaged(tokyo_raw):
    """Each month every request is pulled again over a range one month longer. A city is built
    from the newest window in which all its shared requests have enough pulls, and never from
    a mix: before, two windows in one request stopped the build ("pulls cover different
    months"), and averaging them would mix two scalings of the index."""
    area, jobs, raw = tokyo_raw
    before = json.loads(B.build_all(raw)["tokyo"])
    a, b = sorted(jobs, key=lambda j: j["request"])
    _add_pulls(raw, a, "Tokyo", LATER, ["2027-02-04T10:00:00Z", "2027-02-05T11:00:00Z"], _value)
    # only request A has the new window: the city stays on the old one, unchanged
    assert json.loads(B.build_all(raw)["tokyo"]) == before
    # one pull of B in the new window is not enough either
    _add_pulls(raw, b, "Tokyo", LATER, ["2027-02-04T12:00:00Z"], _value)
    assert json.loads(B.build_all(raw)["tokyo"]) == before
    _add_pulls(raw, b, "Tokyo", LATER, ["2027-02-05T13:00:00Z"], _value)
    after = json.loads(B.build_all(raw)["tokyo"])
    assert after["months"] == LATER
    assert after["method"]["date_range"] == "2004-01-01 2007-01-31"
    assert before["method"]["date_range"] == "2004-01-01 2006-12-31"
    assert after["method"]["retrieved_between"] == ["2027-02-04", "2027-02-05"]
    assert all("2027-02-0" in p for p in after["provenance"]["inputs"])


def test_a_sets_own_request_counts_only_in_the_citys_window(tokyo_raw):
    area, jobs, raw = tokyo_raw
    solo = next(
        j for j in P.build_plan()["jobs"] if "tokyo" in j["cities"] and j["request"] == "S-safety"
    )
    # the set's own request has two pulls, but only in a newer window than the shared ones
    _add_pulls(raw, solo, "Tokyo", LATER, ["2027-02-04T10:00:00Z", "2027-02-05T11:00:00Z"])
    doc = json.loads(B.build_all(raw)["tokyo"])
    assert doc["months"] == MONTHS
    assert doc["categories"]["safety"]["index_request"] == "A"


def test_roll_moves_the_range_forward_and_only_forward(tmp_path, monkeypatch):
    import datetime as dt

    folder = tmp_path / "search"
    shutil.copytree(C.SEARCH_DIR, folder)
    pulls = folder / "pulls.yml"
    monkeypatch.setattr(C, "SEARCH_DIR", folder)
    monkeypatch.setattr(cli, "PULLS", pulls)
    monkeypatch.setattr(cli, "PLAN", tmp_path / "plan.json")
    C.pulls.cache_clear()
    before = pulls.read_text(encoding="utf-8")
    try:
        assert cli.roll("2026-12", today=dt.date(2027, 1, 3)) == "2004-01-01 2026-12-31"
        text = pulls.read_text(encoding="utf-8")
        assert 'date_range: "2004-01-01 2026-12-31"' in text
        # every other line, comments included, is left as it was
        assert text.replace("2026-12-31", "2026-11-30") == before
        plan = json.loads((tmp_path / "plan.json").read_text(encoding="utf-8"))
        assert plan["date_range"] == "2004-01-01 2026-12-31"
        assert all("2026-12-31" in j["url"] for j in plan["jobs"])
        # job ids hang on the terms alone, so a request keeps its id from month to month
        assert {j["id"] for j in plan["jobs"]} == {
            j["id"]
            for j in json.loads((C.INPUTS_DIR / "plan.json").read_text(encoding="utf-8"))["jobs"]
        }
        with pytest.raises(ValueError, match="has not ended"):
            cli.roll("2027-01", today=dt.date(2027, 1, 31))
        with pytest.raises(ValueError, match="does not move back"):
            cli.roll("2026-10", today=dt.date(2027, 1, 3))
        with pytest.raises(ValueError, match="YYYY-MM"):
            cli.roll("2026-13", today=dt.date(2027, 1, 3))
        with pytest.raises(ValueError, match="YYYY-MM"):
            cli.roll("", today=dt.date(2027, 1, 3))
        assert cli.roll("2026-12", today=dt.date(2027, 1, 3)) == "2004-01-01 2026-12-31"
    finally:
        C.pulls.cache_clear()


def test_due_jobs_counts_only_pulls_of_the_plans_window(tmp_path):
    import subprocess
    import sys

    job = {"id": "XX_A_1", "phase": "share", "priority": 1}
    plan = {
        "date_range": "2004-01-01 2026-10-31",
        "pulls_target": 3,
        "pulls_min": 2,
        "min_hours_between_pulls": 20,
        "jobs": [job],
    }
    root = tmp_path / "pipeline"
    raw = root / "inputs/search/raw"
    (raw / "XX_A_1").mkdir(parents=True)
    (root / "inputs/search/plan.json").write_text(json.dumps(plan), encoding="utf-8")
    rows = []
    for i, (last, when) in enumerate(
        [
            ("2026-09", "2026-10-07T00:00:00Z"),
            ("2026-09", "2026-10-08T00:00:00Z"),
            ("2026-10", "2026-11-03T00:00:00Z"),
            (None, "2026-11-04T00:00:00Z"),
        ]
    ):
        rel = f"XX_A_1/{i}.csv"
        body = "Month,a: (X)\n2004-01,5\n" + (f"{last},7\n" if last else "")
        (raw / rel).write_text("Category: All categories\n\n" + body, encoding="utf-8")
        rows.append(["XX_A_1", rel, when, "x", "X", "ok", ""])
    with (raw / "manifest.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(B.MANIFEST_FIELDS)
        w.writerows(rows)
    tool = Path(__file__).resolve().parents[1] / "tools/trends/due_jobs.py"
    shutil.copy(tool, tmp_path / "due_jobs.py")

    def due(min_only):
        env = {"OCH_PULLS_MIN_ONLY": "1"} if min_only else {}
        return subprocess.run(
            [sys.executable, "-I", str(tmp_path / "due_jobs.py"), str(root), "0"],
            capture_output=True,
            text=True,
            check=True,
            env=env,
        ).stdout.split()

    # two old-window pulls do not count; one of this window does, and the last pull is days old
    assert due(min_only=True) == ["XX_A_1"]
    with (raw / "manifest.csv").open("a", newline="", encoding="utf-8") as fh:
        (raw / "XX_A_1/9.csv").write_text("Month,a: (X)\n2026-10,7\n", encoding="utf-8")
        csv.writer(fh).writerow(
            ["XX_A_1", "XX_A_1/9.csv", "2026-11-05T00:00:00Z", "x", "X", "ok", ""]
        )
    # two pulls in the window: done for the monthly job, still due for a third otherwise
    assert due(min_only=True) == []
    assert due(min_only=False) == ["XX_A_1"]


def test_an_empty_staged_folder_stops_the_build(staged_copy):
    """With nothing staged the build went on and dropped search from every page, silently."""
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
    assert sp["cities_matched"] == len(staged)
    assert sp["published"] == sorted(c for c, d in staged.items() if d["published"])
    assert sp["cities_published"] == len(sp["published"])
    assert sp["window"] == [
        min(d["months"][0] for d in staged.values()),
        max(d["months"][-1] for d in staged.values()),
    ]
