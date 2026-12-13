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


def test_refetched_study_series_equal_the_study_where_both_have_a_value():
    from och_pipeline.official import study_refetch
    from och_pipeline.study import load

    got = {}
    for sid in study_refetch.cfg()["series"]:
        c = study_refetch.comparison(sid, load.series_rows(sid))
        assert c["compared"] and not c["different"], sid
        got[sid] = (c["compared"], len(c["only_in_refetch"]), len(c["only_in_study"]))
    assert got == {
        "nyc_economy_main": (608, 1, 0),  # BLS adds October 2026
        "hk_safety_main": (12, 0, 13),  # DATA.GOV.HK has 2013 to 2024
        "hk_safety_backup": (12, 0, 13),
        "hk_education_main": (9, 0, 5),  # DATA.GOV.HK has 2017 to 2025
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


def test_fbi_crime_series_mark_the_move_to_incident_reporting():
    doc = json.loads((check.DATA / "official" / "houston" / "safety.json").read_text())
    assert doc["indicator"]["id"] == "us_fbi_violent_txhpd0000"
    assert doc["source"]["license"]["reuse"] == "open"
    assert [b["start"] for b in doc["breaks"]] == ["2018-06"]
    # months an agency did not report (zero or no value) are left out, not shown as zero
    chicago = json.loads((check.DATA / "official" / "chicago" / "safety.json").read_text())
    values = chicago["components"][0]["values"]
    assert values[-1]["period"] == "2026-03" and all(v["value"] > 0 for v in values)
    assert not chicago["published"]  # stopped reporting in April 2026, so it fails freshness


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
    doc = json.loads((check.DATA / "official" / "sofia" / "safety.json").read_text())
    vals = {v["period"]: v["value"] for v in doc["components"][0]["values"]}
    assert not any(p >= "2010" for p in vals), vals  # Eurostat's 1 a year is left out
    assert not doc["published"]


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
