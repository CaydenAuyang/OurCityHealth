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
    assert us.match(cities["brooklyn"])["laus_area"] == "CN3604700000000"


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
    assert len(doc["cities"]) == 1000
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
