"""The ported pipeline reproduces the study's published results exactly.

Every number is compared with ``results.json`` from CaydenAuyang/measuring-what-matters as
published: equal after the study's own rounding to six decimals, with no tolerance. If a port
changes the arithmetic or the order of random draws, these tests fail.
"""

import math

import pytest

from och_pipeline import stats
from och_pipeline.study import load
from och_pipeline.study import pairs as SP
from och_pipeline.study import reproduce as RP


@pytest.fixture(scope="module")
def published() -> dict:
    return load.results()


def differences(mine, theirs, path=""):
    """Every place two nested structures differ. Keys only the study has are ignored."""
    out = []
    if isinstance(mine, dict):
        if not isinstance(theirs, dict):
            return [(path, mine, theirs)]
        for k, v in mine.items():
            if k not in theirs:
                out.append((f"{path}/{k}", v, "<absent>"))
            else:
                out += differences(v, theirs[k], f"{path}/{k}")
    elif isinstance(mine, list):
        if not isinstance(theirs, list) or len(mine) != len(theirs):
            return [(path, mine, theirs)]
        for i, (a, b) in enumerate(zip(mine, theirs, strict=True)):
            out += differences(a, b, f"{path}/{i}")
    elif mine != theirs:
        out.append((path, mine, theirs))
    return out


def test_the_four_main_slopes(published):
    """Pooled H1 and H2 for news and for search: estimates, intervals, p-values, counts."""
    mine = RP.main_block()
    assert differences(mine, published["main"]) == []
    # the headline numbers, spelled out
    assert mine["news"]["h1"]["est"] == 0.070438
    assert (mine["news"]["h1"]["ci_low"], mine["news"]["h1"]["ci_high"]) == (0.016832, 0.102032)
    assert mine["search"]["h1"]["est"] == 0.260928
    assert (mine["search"]["h1"]["ci_low"], mine["search"]["h1"]["ci_high"]) == (0.189514, 0.42224)
    assert mine["news"]["h1"]["n_pairs"] == 21 and mine["news"]["h1"]["n_obs"] == 1994
    assert mine["search"]["h1"]["n_pairs"] == 18 and mine["search"]["h1"]["n_obs"] == 3980


def test_slopes_by_category_and_by_city(published):
    assert differences(RP.h1_by("category"), published["h1_by_category"]) == []
    assert differences(RP.h1_by("city"), published["h1_by_city"]) == []


def test_pair_table(published):
    """Correlation, interval, slope, p-values and opposite share for all 48 pairs."""
    mine = RP.pair_table()
    assert len(mine) == 48
    assert differences(mine, published["pair_level"]) == []


def test_opposite_movement_and_runs(published):
    mine = RP.h3_block()
    theirs = published["h3"]
    assert differences(mine["opposite_share"], theirs["opposite_share"]) == []
    assert differences(mine["safety_rank"], theirs["safety_rank"]) == []
    assert len(mine["runs"]) == len(theirs["runs"])
    key = lambda r: (r["source"], r["city"], r["category"], r["start"])  # noqa: E731
    for a, b in zip(sorted(mine["runs"], key=key), sorted(theirs["runs"], key=key), strict=True):
        assert differences(a, b) == []


def test_checks_that_can_be_rerun(published):
    mine = RP.checks_block()
    assert set(mine) == {
        "without_covid",
        "without_all_breaks",
        "hk_before_2021",
        "hk_from_2021",
        "exploratory_24_month_blocks",
        "backup_indicators",
        "release_date",
    }
    for name, block in mine.items():
        for source, result in block.items():
            assert differences(result, published["checks"][name][source]) == [], (name, source)


def test_ranking_and_attention_only_summaries(published):
    assert differences(RP.ranking_block(), published["ranking"]) == []
    assert differences(RP.signal_only_block(), published["signal_only"]) == []


def test_counts(published):
    mine = RP.counts_block()
    assert differences(mine, published["counts"]) == []
    assert mine["gdelt_rows_listed_outlets"] == 6363992
    assert mine["articles_after_city_filter"] == 2466900
    assert mine["articles_labeled_main_panel_total"] == 286155
    assert mine["official_series_total"] == 45 and mine["official_values"] == 11948
    assert mine["news_months"] == 141 and mine["search_months"] == 274
    assert "articles_labeled_all" not in mine  # see counts_block: 16 items short in public files


@pytest.mark.slow
def test_lead_and_lag(published):
    """About a minute: 1,000 circular shifts for each monthly pair."""
    assert differences(RP.leadlag_block(), published["leadlag"]) == []


# ------------------------------------------------------------------ rebuilding the pairs
def test_search_pairs_rebuild_from_the_level_series():
    """Official levels plus search shares give the study's matched changes, row for row."""
    rebuilt, infos = SP.build_pairs("search")
    theirs = {(r["pair"], r["t"]): r for r in SP.published_pairs("search")}
    mine = {(r["pair"], r["t"]): r for r in rebuilt}
    assert set(mine) == set(theirs) and len(mine) == 3980
    for key, r in mine.items():
        for field in ("o_raw", "a_raw", "o", "a"):
            assert math.isclose(r[field], theirs[key][field], rel_tol=1e-12, abs_tol=1e-12)
        for field in ("covid", "brk_official", "brk_attention"):
            assert r[field] == theirs[key][field]
    # and the pooled model on the rebuilt pairs is the published one
    assert RP.clean(RP.model(rebuilt, RP.REPS)) == load.results()["main"]["search"]


def test_pair_details_match_the_study(published):
    for source in ("news", "search"):
        _, infos = SP.build_pairs(source)
        theirs = {i["pair"]: i for i in published["pairs_used"][source]}
        assert len(infos) == 24
        for info in infos:
            want = theirs[info["pair"]]
            assert info.get("excluded") == want.get("excluded"), info["pair"]
            for field in ("n", "first", "last", "n_break", "freq", "window", "rule"):
                assert info.get(field) == want.get(field), (info["pair"], field)
            if source == "search" and "sd_official" in info:
                assert round(info["sd_official"], 6) == want["sd_official"]
                assert round(info["sd_attention"], 6) == want["sd_attention"]


def test_official_changes_rebuild_for_news_pairs_too():
    """The official side of every news pair comes out of the level series exactly."""
    rebuilt, _ = SP.build_pairs("news")
    theirs = {(r["pair"], r["t"]): r for r in SP.published_pairs("news")}
    mine = {(r["pair"], r["t"]): r for r in rebuilt}
    assert set(mine) == set(theirs) and len(mine) == 1994
    for key, r in mine.items():
        assert math.isclose(r["o_raw"], theirs[key]["o_raw"], rel_tol=1e-12, abs_tol=1e-12)


def test_news_changes_need_the_matched_panel():
    """City averages match the study's news changes only where the outlet panel was complete.

    The study took news changes outlet by outlet and published city averages, so the published
    yearly changes are the record for news. This test pins how far the city average gets:
    London (the same 15 papers throughout) matches everywhere, and 160 of 1,994 rows differ.
    """
    rebuilt, _ = SP.build_pairs("news")
    theirs = {(r["pair"], r["t"]): r for r in SP.published_pairs("news")}
    differ = [r for r in rebuilt if abs(r["a_raw"] - theirs[(r["pair"], r["t"])]["a_raw"]) > 1e-9]
    assert len(differ) == 160
    assert not [r for r in differ if r["city"] == "london"]


def test_study_synthetic_results_are_reproduced():
    """The study's own made-up-series test, rerun through the ported code, gives its numbers."""
    from tests.synthetic import run

    mine = run()
    theirs = load._json("synthetic_test_results.json")
    assert theirs["all_passed"] is True
    for block in (
        "series_that_move_together",
        "series_that_do_not",
        "false_positive_check",
        "asymmetry_built_in",
        "lead_lag_built_in_3_months",
    ):
        for k, v in theirs[block].items():
            if k == "setup":
                continue
            got = mine[block][k]
            if isinstance(v, float):
                assert math.isclose(got, v, rel_tol=1e-9, abs_tol=1e-12), (block, k)
            else:
                assert got == v, (block, k)
    assert stats.BLOCK == {"M": 12, "Q": 4, "A": 1}
