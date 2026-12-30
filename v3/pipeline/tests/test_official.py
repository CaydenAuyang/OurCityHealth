"""Official data at scale (Thread 4): the shared builder, licenses, area matching, the stored
snapshots and the coverage table."""

import json

import pytest

from och_pipeline import config, gazetteer
from och_pipeline.official import check, coverage, licenses, snapshot
from och_pipeline.official import indicator as I
from och_pipeline.official.adapters import eurostat, uk, us, worldbank

GATES = config.load("gates")


def spec(**kw):
    base = dict(
        id="t",
        role="main",
        name="Test series",
        short_title="Test",
        unit="percent",
        unit_short="%",
        worse_when="higher",
        change_rule="points",
        frequency="A",
        window_months=12,
        area_name="Testville",
        area_scope="city",
        publisher="Test office",
        links=["https://example.org/data"],
        license_id="ogl-v3",
        release_lag_months=6,
        breaks_reviewed=True,
    )
    base.update(kw)
    return I.Spec(**base)


def annual(values, first=2015):
    return [I.Obs(str(first + i), f"{first + i}-12-31", v) for i, v in enumerate(values)]


def test_builder_computes_change_freshness_and_gate():
    body = I.build(
        spec(),
        {"value": annual([5.0, 6.0, 4.0, 4.5, 7.0, 6.0, 5.5])},
        retrieved_between=["2026-12-07", "2026-12-07"],
        as_of="2026-12-07",
        gates_cfg=GATES,
    )
    assert body["history_years"] == 6.0
    assert [y["value"] for y in body["yearly_change"]] == [1.0, -2.0, 0.5, 2.5, -1.0, -0.5]
    assert body["latest_yearly_change"]["direction"] == "better"
    # latest 2021, next expected one year later plus six months; stale by 2026
    assert body["freshness"]["expected_next_by"] == "2023-06-30"
    assert body["freshness"]["stale"] is True
    assert [c["id"] for c in body["gate"]["checks"] if not c["passes"]] == ["fresh"]
    assert body["source"]["license"]["reuse"] == "open"


def test_gate_fails_short_history_permission_and_unreviewed_breaks():
    body = I.build(
        spec(license_id="hkpf-notice", breaks_reviewed=False),
        {"value": annual([1.0, 2.0, 3.0], first=2023)},
        retrieved_between=["2026-12-07", "2026-12-07"],
        as_of="2026-12-07",
        gates_cfg=GATES,
    )
    failed = [c["id"] for c in body["gate"]["checks"] if not c["passes"]]
    assert failed == ["history", "license", "breaks"]
    assert "permission" in body["source"]["license_note"]


def test_two_values_in_one_month_are_refused():
    with pytest.raises(ValueError):
        I.build(
            spec(),
            {"value": [I.Obs("2024", "2024-12-31", 1.0), I.Obs("2024b", "2024-12-31", 2.0)]},
            retrieved_between=["2026-12-07", "2026-12-07"],
            as_of="2026-12-07",
            gates_cfg=GATES,
        )


def test_license_registry_is_complete():
    reg = licenses.registry()
    for lid, lic in reg.items():
        assert lic["reuse"] in ("open", "non_commercial", "permission_required", "unverified"), lid
        assert lic["url"].startswith("https://") and lic["evidence"].startswith("https://"), lid
    study = config.load("official/study_licenses")["series"]
    assert all(v["license"] is None or v["license"] in reg for v in study.values())
    assert licenses.allows_republishing(licenses.block("laqn-terms")[0])
    assert licenses.allows_republishing(licenses.block("open-ny-terms")[0])
    assert not licenses.allows_republishing(licenses.block("hkpf-notice")[0])
    assert not licenses.allows_republishing(None)


def test_world_bank_license_comes_from_the_indicator_metadata():
    assert worldbank.license_for({"License_Type": "CC BY-4.0"})[0] == "world-bank-cc-by-4"
    assert worldbank.license_for({"License_Type": "Custom terms"})[0] is None


def test_snapshots_match_their_recorded_hashes():
    for name in ("worldbank", "us", "uk", "eurostat"):
        idx = snapshot.index(name)
        assert idx, name
        for key, entry in idx.items():
            if "sha256" in entry:
                snapshot.read(name, key)  # raises when the bytes differ from the record


def test_us_cities_match_the_right_census_place():
    cities = gazetteer.by_id()
    got = {cid: us.match(cities[cid]) for cid in ("san-francisco", "washington", "portland")}
    assert got["san-francisco"]["laus_area"] == "CT0667000000000"
    assert got["washington"]["laus_area"] == "CT1150000000000"
    assert got["portland"]["state"] == "OR"
    # neighborhoods in the gazetteer are not given a city's series
    assert us.match(cities["south-boston"]) is None
    # a borough is part of New York, not a city: no official files, not in the baseline
    from och_pipeline.official.context import Ctx

    ids = {c.id for c in Ctx.load().cities}
    assert not {"brooklyn", "manhattan", "queens", "the-bronx", "kowloon"} & ids
    assert not (check.DATA / "official" / "brooklyn").exists()


def test_every_bls_series_the_us_adapter_needs_was_downloaded():
    # A city matched after the last fetch would otherwise drop out of the data without a sound.
    from och_pipeline.official.context import Ctx

    # BLS answers "Series does not exist" for a city it does not publish (Nashville's LAUS series).
    absent = set()
    for key in snapshot.index("us"):
        if key.startswith("bls_") and snapshot.has("us", key):
            for msg in json.loads(snapshot.read("us", key)).get("message") or []:
                if msg.startswith("Series does not exist for Series "):
                    absent.add(msg.rsplit(" ", 1)[-1])
    missing = set(us.bls_series_for(Ctx.load())) - set(us.bls_data()) - absent
    assert not missing, f"refetch with [official:fetch-us]: {sorted(missing)}"
    assert absent == {"LAUCT475200600000003"}


def test_uk_and_eurostat_matching():
    cities = gazetteer.by_id()
    assert uk.match(cities["glasgow"])["gss"] == "S12000049"
    assert eurostat.match(cities["munich"])[0] == "DE003C"
    assert eurostat.match(cities["lodz"])[0] == "PL002C"
    assert eurostat.match(cities["kleinzschocher"]) is None


def test_eurostat_reads_json_stat_by_position():
    rows = dict((y, v) for y, v, _ in eurostat.series("urb_clma", "EC1020I", "DE001C"))
    doc = json.loads((coverage.DATA / "official/berlin/economy.json").read_text())
    stored = {v["period"]: v["value"] for v in doc["components"][0]["values"]}
    assert stored == rows


def test_coverage_table_is_current():
    assert coverage.OUT.read_text(encoding="utf-8") == coverage.render()


def test_check_compares_numbers_exactly():
    assert check.same(4.6, 4.6) and not check.same(4.6, 4.7) and not check.same(4.6, None)


def test_config_strings_with_commas_are_not_split():
    # An unquoted comma inside a YAML flow mapping silently cut "per 10,000" to "per 10".
    specs = {i["code"]: i for i in config.load("official/eurostat")["indicators"]}
    assert specs["TT1060I"]["unit_short"] == "per 10,000"
    keys = {"issue", "role", "dataset", "code", "short_title", "unit", "unit_short"}
    keys |= {"worse_when", "change_rule"}
    for spec in specs.values():
        assert set(spec) == keys, spec


def test_baseline_cities_carry_a_population_for_the_globe():
    doc = json.loads((coverage.DATA / "baseline.json").read_text())
    # the 1,000 gazetteer entries less the boroughs and districts of other cities
    from och_pipeline.official.context import city_parts

    assert len(doc["cities"]) == 1000 - len(city_parts())
    assert "brooklyn" not in doc["cities"] and "new-york" in doc["cities"]
    assert all(c["population"] > 0 for c in doc["cities"].values())
    assert "GeoNames" in doc["population_source"]


def test_refetched_study_series_are_used_only_where_they_match_the_study():
    """An open copy replaces the study's values only where it holds the same values over the
    periods both have (publisher revisions apart). The monthly refresh changes the snapshots,
    so this checks the rule on whatever is stored, not one month's counts."""
    from och_pipeline.official import study_refetch
    from och_pipeline.study import load

    for sid in study_refetch.cfg()["series"]:
        rows = load.series_rows(sid)
        c = study_refetch.comparison(sid, rows)
        assert study_refetch.active(sid) == bool(c["settled"] and not c["different"]), sid
        if not study_refetch.active(sid):
            continue
        out = {r["period"]: r for r in study_refetch.rows(sid, rows)}
        live = study_refetch.values(sid)
        start = study_refetch.cfg()["series"][sid].get("from") or ""
        for period, v in live.items():
            if period >= start:
                assert out[period]["value"] == v["value"], (sid, period)
        # the study's own periods stay where the copy has none, unless the study's source
        # does not let them be shown (then only the copy's periods are)
        if study_refetch._study_shown(sid):
            assert set(out) >= {r["period"] for r in rows}, sid
        else:
            assert set(out) == {p for p in live if p >= start}, sid


def _with_copy(monkeypatch, spec, live):
    from och_pipeline.official import study_refetch

    monkeypatch.setattr(study_refetch, "cfg", lambda: {"series": {"x": spec}})
    monkeypatch.setattr(
        study_refetch,
        "values",
        lambda sid: {p: {"value": v, "provisional": False} for p, v in live},
    )
    return study_refetch


def _study(values, provisional=()):
    return [
        {"period": p, "value": v, "provisional": int(p in provisional), "component": ""}
        for p, v in values
    ]


def test_a_changed_settled_value_means_a_different_measure(monkeypatch):
    S = _with_copy(monkeypatch, {"kind": "fred"}, [("2026-01", 1.0), ("2026-02", 2.5)])
    c = S.comparison("x", _study([("2026-01", 1.0), ("2026-02", 2.0)]))
    assert c["different"] == ["2026-02"] and not S.matches("x", _study([("2026-01", 1.0)] * 0))
    assert not S.matches("x", _study([("2026-01", 1.0), ("2026-02", 2.0)]))


def test_revisions_are_allowed_only_where_the_publisher_revises(monkeypatch):
    study = _study([("2026-01", 1.0), ("2026-02", 2.0), ("2026-03", 3.0)])
    live = [("2026-01", 1.0), ("2026-02", 2.0), ("2026-03", 3.3), ("2026-04", 4.0)]
    S = _with_copy(monkeypatch, {"kind": "fred", "revises_months": 1}, live)
    c = S.comparison("x", study)
    assert (c["revised"], c["different"], c["only_in_refetch"]) == (["2026-03"], [], ["2026-04"])
    # an older month changing is still a difference
    live[1] = ("2026-02", 2.2)
    assert S.comparison("x", study)["different"] == ["2026-02"]
    # a month the study marked provisional may change
    study = _study([("2026-01", 1.0), ("2026-02", 2.0), ("2026-03", 3.0)], provisional={"2026-02"})
    assert S.comparison("x", study)["different"] == []


def test_tolerance_allows_small_amendments_only(monkeypatch):
    study = _study([("2026-01", 1000.0), ("2026-02", 1000.0)])
    S = _with_copy(
        monkeypatch,
        {"kind": "fred", "tolerance": 0.005},
        [("2026-01", 1004.0), ("2026-02", 1006.0)],
    )
    c = S.comparison("x", study)
    assert (c["revised"], c["different"]) == (["2026-01"], ["2026-02"])


def test_periods_before_from_are_the_studys_and_not_compared(monkeypatch):
    study = _study([("2024-01", 9.0), ("2025-01", 1.0)])
    S = _with_copy(
        monkeypatch, {"kind": "fred", "from": "2025-01"}, [("2024-01", 5.0), ("2025-01", 1.0)]
    )
    c = S.comparison("x", study)
    assert (c["compared"], c["different"], c["only_in_study"]) == (1, [], [])


def test_chp_index_takes_the_first_link_for_each_year(monkeypatch):
    """The index lists each year's page first; later links with a year as text are other
    diseases' pages (the study's downloader kept the first)."""
    from och_pipeline.official import study_live

    html = (
        b'<a href="/en/statistics/data/10/26/43/7120.html">2026</a>'
        b'<a href="/en/statistics/data/10/26/43/7123.html">2026</a>'
    )
    monkeypatch.setattr(study_live.snapshot, "has", lambda a, k: True)
    monkeypatch.setattr(study_live.snapshot, "read", lambda a, k: html)
    assert study_live._chp_years("x") == {2026: "/en/statistics/data/10/26/43/7120.html"}
    assert study_live.html_rows(b"<tr><td>Total</td><td>1,2</td></tr>") == [["Total", "1,2"]]


def test_mhclg_quarter_files_prefer_the_revised_edition():
    from och_pipeline.official import study_live

    a = "https://assets.publishing.service.gov.uk/media/"
    body = (
        f'<a href="{a}1/old.ods">Detailed local authority level tables: January to March 2026</a>'
        f'<a href="{a}2/rev.ods">Detailed local authority level tables: January to March 2026'
        f' (revised)</a><a href="{a}3/acc.ods">Detailed local authority level tables: April to June'
        f" 2026 - Accessible</a>"
    )
    page = json.dumps({"details": {"body": body}}).encode()
    assert study_live.ta_quarter_files(page) == {"2026-Q1": f"{a}2/rev.ods"}


def test_fred_answer_with_other_columns_is_refused(monkeypatch):
    from och_pipeline.official import study_live

    monkeypatch.setattr(study_live.snapshot, "has", lambda a, k: True)
    monkeypatch.setattr(
        study_live.snapshot, "read", lambda a, k: b"observation_date,OTHER\n2026-01-01,1\n"
    )
    with pytest.raises(ValueError):
        study_live.fred_values("x", {"fred_series": "CUURA101SA0L2"})
    monkeypatch.setattr(
        study_live.snapshot,
        "read",
        lambda a, k: b"observation_date,S\n2026-01-01,1.5\n2026-02-01,.\n2026-03-01,\n",
    )
    assert study_live.fred_values("x", {"fred_series": "S"}) == {
        "2026-01": {"value": 1.5, "provisional": False}
    }


def test_fbi_agency_is_the_city_police_or_a_stated_override():
    from och_pipeline.official.adapters import us_fbi

    cities = gazetteer.by_id()
    c = us.cfg()
    houston = us_fbi.agency_for(c, "houston", us.match(cities["houston"]))
    assert (houston["ori"], houston["scope"]) == ("TXHPD0000", "city")
    # Charlotte-Mecklenburg police cover more than the city: the override says so
    charlotte = us_fbi.agency_for(c, "charlotte", us.match(cities["charlotte"]))
    assert (charlotte["ori"], charlotte["scope"]) == ("NC0600100", "wider")


def test_fbi_asks_for_no_month_after_the_one_before_the_run(monkeypatch):
    """The FBI's API answers 400 to an end month that has not begun ("To year and month date
    is not valid"). The fetch asked for December of the run's year, so a run on 3 January
    2027 asked for 12-2027 and every crime series failed to download (rehearsal of the
    January refresh in Actions, 2026-12-30). It asks up to the month before the run."""
    from och_pipeline.official.adapters import us_fbi

    asked: list[str] = []
    monkeypatch.setenv("DATA_GOV_API_KEY", "k")
    monkeypatch.setattr(
        us_fbi.snapshot, "fetch", lambda _id, _name, url, **_: asked.append(url) or True
    )
    monkeypatch.setattr(us_fbi, "agency_for", lambda *_: {"ori": "NV0020100"})
    match = {"city": "las-vegas", "kind": "place", "state": "NV"}
    for as_of, want in [
        ("2027-01-03", "12-2026"),
        ("2026-12-03", "11-2026"),
        ("2027-07-03", "06-2027"),
    ]:
        asked.clear()
        assert us_fbi.fetch(us.cfg(), [match], as_of) == 0
        (url,) = [u for u in asked if "/summarized/" in u]
        assert url.endswith(f"&to={want}"), (as_of, url)


def test_fbi_crime_series_mark_the_move_to_incident_reporting():
    doc = json.loads((check.DATA / "official" / "houston" / "safety.json").read_text())
    assert doc["indicator"]["id"] == "us_fbi_violent_txhpd0000"
    assert doc["source"]["license"]["reuse"] == "open"
    assert [b["start"] for b in doc["breaks"]] == ["2018-06"]
    # months an agency did not report (zero or no value) are left out, not shown as zero
    chicago = json.loads((check.DATA / "official" / "chicago" / "safety.json").read_text())
    values = chicago["components"][0]["values"]
    # Chicago's reports paused after March 2026 (the January 2027 refresh found April too):
    # the series runs at least that far, with no month shown as zero. Whether it is shown
    # follows the stale rule each month, so it is not pinned here.
    assert values[-1]["period"] >= "2026-03" and all(v["value"] > 0 for v in values)


def test_census_survey_backs_up_a_bls_main_series():
    doc = json.loads((check.DATA / "official" / "houston" / "housing.json").read_text())
    assert doc["indicator"]["id"].startswith("us_cpi_")
    assert doc["backup"]["indicator"]["id"] == "us_acs_rent_place_4835000"
    assert doc["backup"]["indicator"]["role"] == "backup"
    assert "2020" not in [v["period"] for v in doc["backup"]["components"][0]["values"]]


def test_no_api_key_is_stored_in_snapshots_or_check_logs():
    texts = [
        (snapshot.folder(n) / "SNAPSHOTS.json").read_text()
        for n in ("worldbank", "us", "uk", "eurostat", "study_refetch")
        if (snapshot.folder(n) / "SNAPSHOTS.json").exists()
    ]
    texts += [p.read_text() for p in check.OUT.glob("*.json")]
    for text in texts:
        for marker in ("key=", "API_KEY=", "registrationkey", "api_key"):
            assert marker not in text


def test_every_source_check_matched_for_each_source():
    for p in sorted(check.OUT.glob("*.json")):
        res = json.loads(p.read_text())
        assert res["matched"] == res["drawn"], p.name
        for fam, b in (res.get("by_source") or {}).items():
            # A source that was down is not a mismatch; every value it did answer must match.
            if b.get("unreachable"):
                assert b["matched"] == b["drawn"], (p.name, fam)
            else:
                assert b["drawn"] == 10 and b["matched"] == 10, (p.name, fam)


def test_cities_are_shown_under_their_english_name():
    from och_pipeline.official import names

    cities = {c["id"]: c for c in json.loads((check.DATA / "cities.json").read_text())["cities"]}
    assert cities["koln"]["name"] == "Cologne" and cities["koln"]["name_local"] == "Köln"
    assert cities["sevilla"]["name"] == "Seville"
    assert cities["munich"]["name"] == "Munich" and cities["munich"]["name_local"] is None
    assert cities["brussels"]["name"] == "Brussels"  # English already: no change
    assert cities["krakow"]["name"] == "Kraków"  # English keeps the accent
    by_id = gazetteer.by_id()
    for cid, c in cities.items():
        if c["basis"] == "pipeline":
            assert c["name"] == names.english(by_id[cid]), cid


def test_munich_deaths_mark_a_change_of_definition_in_2024():
    doc = json.loads((check.DATA / "official" / "munich" / "safety.json").read_text())
    assert [(b["start"], b["kind"]) for b in doc["breaks"]] == [("2024", "definition")]
    last = doc["components"][0]["values"][-1]
    assert (last["period"], last["value"], last["break"]) == ("2024", 10.0, True)


def test_late_series_report_matches_the_data():
    from och_pipeline.official import stale

    report = json.loads(stale.OUT.read_text())
    assert {(r["file"], r["role"]) for r in report["series"]} == {
        (r["file"], r["role"]) for r in stale.late()
    }, "rerun: python -m och_pipeline official stale"
    assert all(r["verdict"] != "fetch_problem" for r in report["series"])


def test_jump_screen_flags_a_scale_change_and_not_small_count_noise():
    from och_pipeline.official import jumps

    yearly = [("2019", 76.0), ("2020", 78.0), ("2021", 80.2), ("2022", 11.57)]
    flags = jumps.screen("t", "euros a year", "pct_log", "A", {"value": yearly})
    assert [(f.before_period, f.period) for f in flags] == [("2021", "2022")]
    # an air index stepping from 53 to 21 in a series that moves by one or two
    aqi = [(str(2018 + i), v) for i, v in enumerate([51, 53, 54, 53, 54, 53, 21])]
    assert [f.period for f in jumps.screen("t", "AQI", "points", "A", {"value": aqi})] == ["2024"]
    # 1 then 8 murders is chance; 12 then 305 is not
    small = [("2020", 1.0), ("2021", 8.0), ("2022", 3.0)]
    assert not jumps.screen("t", "number a year", "pct_log", "A", {"value": small})
    big = [("2010", 10.0), ("2011", 12.0), ("2019", 305.0)]
    assert [
        f.period for f in jumps.screen("t", "number a year", "pct_log", "A", {"value": big})
    ] == ["2019"]


def test_jump_screen_flags_a_count_that_never_moves():
    from och_pipeline.official import jumps

    # Sofia: Eurostat gives exactly 1 murder every year from 2010 to 2025 (80 in 2001)
    sofia = [("2001", 80.0), ("2008", 24.0)] + [(str(y), 1.0) for y in range(2010, 2026)]
    flat = [
        f
        for f in jumps.screen("t", "number a year", "pct_log", "A", {"value": sofia})
        if f.test == "flat"
    ]
    assert [(f.before_period, f.period) for f in flat] == [("2010", "2025")]
    # zeros in a small town, a rate that holds and a short run are not flagged
    zeros = [(str(y), 0.0) for y in range(2010, 2025)]
    assert not jumps.screen("t", "number a year", "pct_log", "A", {"value": zeros})
    rate = [(f"2020-{m:02d}", 4.7) for m in range(1, 10)]
    assert not jumps.screen("t", "% of the labour force", "points", "M", {"value": rate})
    short = [(str(y), 1.0) for y in range(2020, 2024)]
    assert not jumps.screen("t", "number a year", "pct_log", "A", {"value": short})


def test_sofia_murders_are_not_shown_as_one_a_year():
    """Read from what is stored, not from which years are there, so it still passes on the day
    Eurostat replaces its 1 a year with counts and the series comes back."""
    from och_pipeline.official import jumps

    doc = json.loads((check.DATA / "official" / "sofia" / "safety.json").read_text())
    i = doc["indicator"]
    pts = [(v["period"], v["value"]) for v in doc["components"][0]["values"]]
    flags = jumps.screen(i["id"], i["unit"], i["change_rule"], i["frequency"], {"value": pts})
    assert not [f.text() for f in flags if f.test == "flat"]
    since_2010 = [v for p, v in pts if p >= "2010"]
    assert set(since_2010) != {1.0}, pts  # Eurostat's 1 a year is left out
    if not since_2010:
        assert not doc["published"]  # nothing newer than 2008 is too old to show


# -- break pass on the flat-count test ---------------------------------------------------------
def _flat_runs(unit, rule, frequency, points):
    from och_pipeline.official import jumps

    flags = jumps.screen("t", unit, rule, frequency, {"value": points})
    return [(f.before_period, f.period) for f in flags if f.test == "flat"]


def test_flat_count_chance_is_for_the_whole_series_not_for_one_run():
    """The 1 in 1,000 is the chance that a count series of this length shows such a run
    anywhere in it. Judged one run at a time, five 3s in a row somewhere in 300 months flagged
    about one honest series of chance counts in six."""
    import math
    import random

    from och_pipeline.official import jumps

    months = [f"{2000 + i // 12}-{i % 12 + 1:02d}" for i in range(300)]
    moving = [float((2, 4, 5, 6)[i % 4]) for i in range(300)]  # never the same twice running
    five = [*moving]
    five[100:105] = [3.0] * 5
    assert not _flat_runs("deaths", "pct_log", "M", list(zip(months, five, strict=True)))
    # the same five months standing alone are a run chance gives under 1 time in 1,000
    alone = list(zip(months[100:105], [3.0] * 5, strict=True))
    assert _flat_runs("deaths", "pct_log", "M", alone) == [("2008-05", "2008-09")]
    # and a year of 3s is flagged in 300 months too
    year = [*moving]
    year[100:112] = [3.0] * 12
    held = _flat_runs("deaths", "pct_log", "M", list(zip(months, year, strict=True)))
    assert held == [("2008-05", "2009-04")]

    # Made-up chance counts with a steady mean: 2,000 series of 300 months for each mean.
    rng = random.Random(20261213)

    def chance(mean):
        limit, k, p = math.exp(-mean), 0, 1.0
        while True:
            p *= rng.random()
            if p <= limit:
                return float(k)
            k += 1

    for mean in (1, 3, 8):
        flagged = sum(
            bool(jumps._flat([(m, chance(mean)) for m in months], "deaths")) for _ in range(2000)
        )
        assert flagged <= 6, (mean, flagged)  # 6 in 2,000 is 3 in 1,000


def test_a_rate_that_names_what_it_counts_is_screened_as_a_rate():
    """ "percent of student days" (New York's attendance series) names days, and it is a rate:
    it may hold still, and its moves are a rate's moves, not a count's chance."""
    from och_pipeline.official import jumps

    assert not jumps._is_count("percent of student days")
    assert jumps._is_count("number a year") and jumps._is_count("deaths")
    held = [(str(y), 91.3) for y in range(2010, 2020)]
    assert not jumps.screen("t", "percent of student days", "points", "A", {"value": held})
    values = [90.0, 90.2, 90.1, 90.3, 90.2, 90.4, 90.3, 87.9]
    fell = [(str(2010 + i), v) for i, v in enumerate(values)]
    flags = jumps.screen("t", "percent of student days", "points", "A", {"value": fell})
    assert [f.period for f in flags] == ["2017"]


def test_the_sofia_drop_holds_while_the_source_shows_the_run_and_lets_a_corrected_series_through():
    """The verdict leaves values out only while a flag in its years fires. On the day Eurostat
    replaces the 1 a year with counts nothing is flagged, so nothing is left out."""
    from och_pipeline.official import jumps

    sid = "eu_sa3005v_bg001c"
    since_2010 = {str(y) for y in range(2010, 2026)}
    today = [("2001", 80.0), ("2008", 24.0)] + [(str(y), 1.0) for y in range(2010, 2026)]
    res = jumps.review(sid, "number a year", "pct_log", "A", {"value": today})
    assert {p for _, p in res.drop} == since_2010 and not res.unreviewed
    # one more year of 1 is not left out unseen under a note that names 2010 to 2025: it is
    # kept, and its fall from 24 holds the series back until someone checks it (break pass on
    # PR 67, second checker)
    longer = [*today, ("2026", 1.0)]
    res = jumps.review(sid, "number a year", "pct_log", "A", {"value": longer})
    assert {p for _, p in res.drop} == since_2010
    assert [f.period for f in res.unreviewed] == ["2026"]
    # a real count for 2026 is kept and is not held back
    real = [*today, ("2026", 31.0)]
    res = jumps.review(sid, "number a year", "pct_log", "A", {"value": real})
    assert {p for _, p in res.drop} == since_2010 and not res.unreviewed
    assert "2010 to 2025 are left out" in res.caveat()
    # counts in every year: kept
    counts = [(str(y), 30.0 - y % 5) for y in range(2010, 2026)]
    mended = [("2001", 80.0), ("2008", 24.0), *counts]
    res = jumps.review(sid, "number a year", "pct_log", "A", {"value": mended})
    assert not res.drop and not res.unreviewed
    # counts in the last three years only: every year from 2010 stays out, the new ones too,
    # until the verdict is rewritten. Hidden, not shown wrong.
    partly = [*today[:15], ("2023", 31.0), ("2024", 28.0), ("2025", 27.0)]
    res = jumps.review(sid, "number a year", "pct_log", "A", {"value": partly})
    assert {p for _, p in res.drop} == since_2010


def test_no_shown_series_has_a_jump_without_a_verdict():
    from och_pipeline.official import jumps

    report = jumps.report()
    saved = json.loads((check.PIPELINE / "runs" / "official" / "jumps.json").read_text())
    key = lambda r: (r["file"], r["role"], r["test"], r["move"], r["verdict"])  # noqa: E731
    assert sorted(map(key, report["flags"])) == sorted(map(key, saved["flags"])), (
        "rerun: python -m och_pipeline official jumps"
    )
    for r in report["flags"]:
        assert not (r["holds_back"] and r["shown"]), r


def test_reviewed_jumps_are_fixed_in_the_data():
    def values(city, issue):
        doc = json.loads((check.DATA / "official" / city / f"{issue}.json").read_text())
        return dict((v["period"], v["value"]) for v in doc["components"][0]["values"]), doc

    sf, doc = values("san-francisco", "environment")
    assert "2025" not in sf and sf["2024"] == 53.0  # a part year (95 days) is left out
    assert not doc["published"]  # so the newest full year is 2024, past its expected update
    lisbon, _ = values("lisbon", "housing")
    assert max(lisbon) == "2021" and min(lisbon.values()) > 50  # no monthly-scale values
    madrid, _ = values("madrid", "housing")
    assert "2018" not in madrid and madrid["2024"] == 172.36
    hk, doc = values("hong-kong", "transport")
    assert ("2022", "method") in {(b["start"], b["kind"]) for b in doc["breaks"]}


def test_fbi_months_reported_in_part_are_left_out():
    from och_pipeline.official.adapters import us_fbi

    usual = [(f"2021-{m:02d}", 1000.0) for m in range(1, 13)]
    months = [*usual, ("2022-01", 3.0), ("2022-02", 980.0), ("2022-03", 600.0), ("2022-04", 990.0)]
    months += [("2022-05", 1010.0), ("2022-06", 650.0), ("2022-07", 1000.0)]
    kept = dict(us_fbi.complete_months(months, "2022-08-15", 2))
    assert "2022-01" not in kept  # under 40% of the usual month
    assert "2022-03" not in kept  # under 70% of the usual month and of both neighbours
    assert "2022-06" not in kept  # the newest month, under 70% of the usual and of May
    assert "2022-07" not in kept  # inside the release lag: still being filled in
    assert len(kept) == 15


def test_a_source_that_does_not_answer_is_redrawn_not_a_mismatch(monkeypatch, tmp_path):
    """A 503 from a publisher replaces the value with the next draw and never fails the check."""
    from och_pipeline.official import http as ohttp

    data = tmp_path / "data"
    (data / "official").mkdir(parents=True)
    (data / "official" / "x.json").write_text(json.dumps({"v": list(range(30))}))
    pool = [
        {
            "label": f"v{i}",
            "family": "fbi",
            "file": "official/x.json",
            "pointer": f"/v/{i}",
            "url": f"https://example.test/{i}",
            "extract": i,
        }
        for i in range(30)
    ]

    class Mod:
        @staticmethod
        def extract(spec, body, t):
            return float(body.decode())

    def fake_get(url, data=None, headers=None):
        i = int(url.rsplit("/", 1)[1])
        if i % 3 == 0:
            return ohttp.Response(url, 503, "", b"", 0.0, "HTTP 503")
        return ohttp.Response(url, 200, "text/plain", str(i).encode(), 0.0)

    monkeypatch.setattr(check, "DATA", data)
    monkeypatch.setattr(check, "load", lambda name: Mod)
    monkeypatch.setattr(check, "targets_for", lambda name: pool)
    monkeypatch.setattr(check.http, "get", fake_get)
    res = check.run_one("us", 10, 1)
    assert res["drawn"] == 10 and res["matched"] == 10
    assert res["unreachable"] and all(int(u["label"][1:]) % 3 == 0 for u in res["unreachable"])
    assert not res["by_source"]["fbi"]["unreachable"]

    monkeypatch.setattr(
        check.http, "get", lambda url, **k: ohttp.Response(url, 503, "", b"", 0.0, "HTTP 503")
    )
    res = check.run_one("us", 10, 1)
    assert res["drawn"] == 0 and res["by_source"]["fbi"]["unreachable"]


def test_an_unreadable_answer_is_redrawn_not_a_crash(monkeypatch, tmp_path):
    """The Census API can answer 200 with an error page; that is no answer, not a mismatch."""
    from och_pipeline.official import http as ohttp

    data = tmp_path / "data"
    (data / "official").mkdir(parents=True)
    (data / "official" / "x.json").write_text(json.dumps({"v": list(range(30))}))
    pool = [
        {
            "label": f"v{i}",
            "family": "acs",
            "file": "official/x.json",
            "pointer": f"/v/{i}",
            "url": f"https://example.test/{i}",
            "extract": i,
        }
        for i in range(30)
    ]

    class Mod:
        @staticmethod
        def extract(spec, body, t):
            return float(json.loads(body))

    def fake_get(url, data=None, headers=None):
        i = int(url.rsplit("/", 1)[1])
        body = b"<html>error</html>" if i % 4 == 0 else str(i).encode()
        return ohttp.Response(url, 200, "text/plain", body, 0.0)

    monkeypatch.setattr(check, "DATA", data)
    monkeypatch.setattr(check, "load", lambda name: Mod)
    monkeypatch.setattr(check, "targets_for", lambda name: pool)
    monkeypatch.setattr(check.http, "get", fake_get)
    res = check.run_one("us", 10, 1)
    assert res["drawn"] == 10 and res["matched"] == 10
    assert res["unreachable"] and all("unreadable" in u["error"] for u in res["unreachable"])


def test_an_acs_year_not_yet_published_is_skipped_not_failed(monkeypatch):
    """From January the newest year asked for (the year before the run) is not out until
    September, and the Census API answers 404 for it. The January rehearsal counted each of
    those as a failed download, so the official step would fail every month until then."""
    from types import SimpleNamespace

    from och_pipeline.official.adapters import us_census

    asked: list[str] = []
    monkeypatch.setenv("CENSUS_API_KEY", "k")
    monkeypatch.setattr(
        us_census.snapshot, "fetch", lambda _id, _n, url, **_: asked.append(url) or True
    )
    monkeypatch.setattr(us_census, "uninsured_vars", lambda *_: [])
    # No download of 2026 is held. Stubbed, not read from the stored downloads, which will
    # hold that year from September 2027 (a held year is never "not published yet").
    monkeypatch.setattr(us_census.snapshot, "index", lambda _id: {})
    out = {"2026": 404, "2025": 200}
    monkeypatch.setattr(
        us_census.http, "get", lambda url, **_: SimpleNamespace(status=out[url.split("/")[4]])
    )
    m = {"city": "las-vegas", "kind": "place", "state": "32", "acs_geo": ("place", "32", "40000")}
    cfg = us.cfg() | {"acs_first_year": 2025}
    assert us_census.fetch(cfg, [m], 2026, "2027-01-03") == 0
    assert asked and all("/2025/" in u for u in asked)
    # Out once the year is published: asked like any other.
    out["2026"] = 200
    asked.clear()
    assert us_census.fetch(cfg, [m], 2026, "2027-01-03") == 0
    assert any("/2026/" in u for u in asked)
