"""Gates, the canonical JSON writer, and what the three test cities measure against the gates."""

import json

import pytest

from och_pipeline import config, gates, jsonio
from och_pipeline.periods import add_months


def test_official_gate_needs_every_check():
    ok = dict(
        has_values=True,
        history_years=6.0,
        stale=False,
        source_recorded=True,
        license_recorded=True,
        breaks_reviewed=True,
    )
    assert gates.official_gate(**ok)["passes"]
    for change, failed in (
        ({"history_years": 4.9}, "history"),
        ({"stale": True}, "fresh"),
        ({"license_recorded": False}, "license"),
        ({"source_recorded": False}, "source"),
        ({"breaks_reviewed": False}, "breaks"),
        ({"has_values": False}, "has_values"),
    ):
        g = gates.official_gate(**{**ok, **change})
        assert not g["passes"]
        assert failed in [c["id"] for c in g["checks"] if not c["passes"]]


def test_news_gate_uses_the_starting_values():
    g = gates.news_gate(min_outlets=3, months_below=0, median_items=300, share_about_city=0.85)
    assert g["passes"]
    g = gates.news_gate(min_outlets=2, months_below=1, median_items=299, share_about_city=0.849)
    assert [c["id"] for c in g["checks"] if not c["passes"]] == ["outlets", "items", "about_city"]
    assert gates.category_validation_passes(0.61) and not gates.category_validation_passes(0.6099)
    assert not gates.category_validation_passes(None)


def test_search_and_alignment_checks():
    # The city matches, and so does a metro area the page names. A region or country does not.
    assert gates.search_area_check("city")["passes"]
    assert gates.search_area_check("metro")["passes"]
    for scope in ("region", "country", "wider"):
        assert not gates.search_area_check(scope)["passes"]
    assert gates.search_sparse_check(0.10)["passes"]
    assert not gates.search_sparse_check(0.101)["passes"]
    # Five years of search data from the area's start month, or the city's search is not shown.
    assert gates.search_history_check(60)["passes"]
    assert not gates.search_history_check(59)["passes"]
    assert not gates.search_history_check(None)["passes"]
    assert gates.search_history_check(59)["id"] == "history"
    # Alignment: the matched periods cover four years, and there are at least eight of them.
    assert gates.alignment_gate(48, 48)["passes"]  # monthly, four years
    assert not gates.alignment_gate(47, 47)["passes"]
    assert gates.alignment_gate(16, 48)["passes"]  # quarterly, four years
    assert gates.alignment_gate(8, 96)["passes"]  # yearly, eight years
    yearly = gates.alignment_gate(7, 84)
    assert [c["id"] for c in yearly["checks"] if not c["passes"]] == ["matched_periods"]
    assert not gates.alignment_gate(None, None)["passes"]


def test_gates_are_the_briefs_starting_values_and_every_gate_is_frozen():
    """News frozen 2026-12-08 after the test cities, with no news threshold moved. The top-level
    switch was frozen at launch (2026-12-13), so a voice that fails a gate is hidden."""
    t = gates.thresholds()
    assert t["frozen"] is True and t["official"]["frozen"] is True
    assert t["news"]["frozen"] is True
    assert t["official"]["min_history_years"] == 5
    assert (t["news"]["min_outlets_every_month"], t["news"]["outlets_since"]) == (3, "2020-01")
    assert t["news"]["min_median_items_per_month"] == 300
    assert t["news"]["min_share_about_city"] == 0.85 and t["news"]["min_kappa"] == 0.61
    # Alignment was restated and frozen by Thread 7 before any alignment figure existed: the
    # brief's 48 periods meant four years of monthly data.
    assert t["alignment"] == {"frozen": True, "min_matched_months": 48, "min_matched_periods": 8}


def _search_from_the_months_downloads(built, city) -> bool:
    """Whether the city's search file is built from a month's own downloads, and not the
    study's table. Hong Kong and New York are pulled monthly (DECISIONS.md, 2026-12-30): once
    the downloads of the study's three requests agree with the study's shares, the whole file
    comes from them, and the term sets it shows are the ones that pass the gates on those
    downloads. A new pair of downloads reads zero in other months than the study's pair did,
    so a set can go or come in (Hong Kong's Health is three zero months from its check). The
    job's pull request names any that does, and this repository's tests run on that pull
    request, so the pins of the study's table do not hold for such a file. It is held to what
    it says itself: the downloads agree with the study's, the city list names exactly the
    sets the file shows, and a set is shown only where its own checks pass."""
    d = json.loads(built[f"search/{city['id']}.json"])
    if (d.get("provenance") or {}).get("basis") != "pipeline":
        return False
    assert d["method"]["study_agreement"]["passes"], city["id"]
    shown = [k for k, c in d["categories"].items() if c["published"]]
    for k, c in d["categories"].items():
        assert c["published"] == (d["published"] and c["gate"]["passes"]), (city["id"], k)
    assert city["voices"]["search"]["issues_published"] == shown, city["id"]
    assert city["voices"]["search"]["published"] == bool(shown), city["id"]
    return True


def test_what_the_three_cities_measure(built):
    """Pinned so that a change in the gate results is seen and explained, not silent."""
    cities = {
        c["id"]: c for c in json.loads(built["cities.json"])["cities"] if c["basis"] == "study"
    }
    news = {cid: json.loads(built[f"news/{cid}.json"]) for cid in cities}
    failed = {
        cid: [c["id"] for c in d["gate"]["checks"] if not c["passes"]] for cid, d in news.items()
    }
    assert failed == {"hong-kong": ["about_city"], "new-york": [], "london": ["about_city"]}
    measured = {c["id"]: c["measured"] for c in news["new-york"]["gate"]["checks"]}
    assert measured["outlets"] == {"fewest_outlets_in_a_month": 5, "months_below": 0}
    assert measured["items"] == 476.0
    assert news["hong-kong"]["gate"]["checks"][2]["measured"] == 0.818734
    assert news["london"]["gate"]["checks"][2]["measured"] == 0.832517
    assert cities["new-york"]["voices"]["news"]["issues_published"] == [
        "economy",
        "housing",
        "transport",
        "governance",
    ]
    assert cities["london"]["voices"]["news"]["issues_published"] == []
    # search: Hong Kong's area is the city, New York's is a named metro area, and London's
    # is England, a region, which does not match. The sets pinned are the study's table; a
    # file built from a month's downloads is held to what it says itself (above).
    _search_unless_stale(
        built,
        cities["hong-kong"],
        [
            "economy",
            "housing",
            "environment",
            "health",
            "cost_of_living",
            "governance",
        ],
    )
    _search_unless_stale(
        built,
        cities["new-york"],
        [
            "safety",
            "economy",
            "housing",
            "transport",
            "environment",
            "health",
            "cost_of_living",
            "governance",
        ],
    )
    assert not cities["london"]["voices"]["search"]["published"]
    assert cities["london"]["voices"]["search"]["issues_published"] == []
    # official: licenses are read from each publisher's terms (config/official/). A series
    # passes when its terms let a free, non-commercial site show it and it is fresh.
    # (stale_grace_months is 1: see the reason in gates.yml)
    pinned = {
        "hong-kong": [
            "economy",
            "housing",
            "transport",
            "environment",
            "health",
            "cost_of_living",
        ],
        "new-york": [
            "safety",
            "economy",
            "housing",
            "transport",
            "environment",
            "health",
            "cost_of_living",
        ],
        "london": ["safety", "economy", "housing", "education", "cost_of_living"],
    }
    for cid, issues in pinned.items():
        _published_unless_stale(built, cities[cid], issues)
    # Hong Kong crime: the police's own open copy on DATA.GOV.HK replaced the study's (whose
    # terms need permission); it ends in 2024, so the series is stale until 2025 is added
    d = json.loads(built["official/hong-kong/safety.json"])
    assert [c["id"] for c in d["gate"]["checks"] if not c["passes"]] == ["fresh"]
    assert d["source"]["license"]["reuse"] == "open"
    # New York unemployment: refetched from BLS, public domain (shown unless the stale rule
    # alone hides it, as it does when a month's BLS download fails)
    d = json.loads(built["official/new-york/economy.json"])
    assert d["published"] or _stale_alone(d), d["gate"]["checks"]
    assert d["source"]["license"]["reuse"] == "open"
    assert d["source"]["links"][0] == "https://data.bls.gov/timeseries/LASCT365100000000003"


def _published_unless_stale(built, city, pinned):
    """The official issues a city published at the study's date, less those hidden since by the
    stale rule alone (a study series is not refetched, so each one hides itself once it is past
    its expected update plus the grace in gates.yml). Any other change still fails: an issue
    lost to another check, one hidden while still fresh, or one that was never pinned.

    "Stale" is read from the file's own dates as well as its flag, so a fault that marks a
    series stale while it is on time fails here too (tests/test_three_city_pins_break.py)."""
    published = city["voices"]["official"]["issues_published"]
    assert set(published) <= set(pinned), (city["id"], set(published) - set(pinned))
    for issue in pinned:
        if issue in published:
            continue
        d = json.loads(built[f"official/{city['id']}/{issue}.json"])
        assert _stale_alone(d), (city["id"], issue, d["gate"]["checks"], d["freshness"])


def _stale_alone(d) -> bool:
    """An official file hidden by the stale rule and nothing else: `fresh` is its only failing
    check, its flag says stale, and its own dates agree (the build date is past the expected
    update plus the grace in gates.yml)."""
    failing = [c["id"] for c in d["gate"]["checks"] if not c["passes"]]
    f = d.get("freshness") or {}
    if failing != ["fresh"] or not f.get("stale"):
        return False
    grace = int(config.load("gates")["official"]["stale_grace_months"])
    return f["as_of"] > add_months(f["expected_next_by"], grace)


def _search_unless_stale(built, city, pinned):
    """A city's search issues as pinned, or none at all when the search file was hidden by the
    stale rule alone (a search file whose newest month is past its expected update plus the
    grace hides as a whole). Any other change still fails. A file built from a month's own
    downloads is not the study's table, and is held to what it says itself
    (``_search_from_the_months_downloads``)."""
    if _search_from_the_months_downloads(built, city):
        return
    published = city["voices"]["search"]["issues_published"]
    if published == pinned:
        return
    d = json.loads(built[f"search/{city['id']}.json"])
    failing = [c["id"] for c in d["gate"]["checks"] if not c["passes"]]
    assert published == [] and failing == ["fresh"], (city["id"], published, failing)


def test_canonical_json():
    doc = {"a": [1, 2.5, None, "x"], "b": [{"k": 1, "v": [1, 2]}, {"k": 2, "v": []}], "c": {}}
    text = jsonio.dumps(doc)
    assert json.loads(text) == doc
    assert '"a": [1, 2.5, null, "x"]' in text
    assert '{"k": 1, "v": [1, 2]}' in text
    assert text.endswith("}\n")
    with pytest.raises(ValueError):
        jsonio.dumps({"x": float("nan")})
    assert jsonio.num(float("nan")) is None and jsonio.num(1.23456789) == 1.234568


def test_json_pointers():
    doc = {"a": {"b": [10, {"c/d": 5, "e~f": 6}]}}
    assert jsonio.resolve(doc, "/a/b/0") == 10
    assert jsonio.resolve(doc, "/a/b/1/c~1d") == 5
    assert jsonio.resolve(doc, "/a/b/1/e~0f") == 6
    assert jsonio.resolve(doc, "") == doc
    for bad in ("a/b", "/a/x", "/a/b/7", "/a/b/0/z"):
        with pytest.raises((KeyError, IndexError, ValueError)):
            jsonio.resolve(doc, bad)
