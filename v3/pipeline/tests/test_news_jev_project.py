"""The Jev pilot's projection (DECISIONS.md, News, 2026-12-13): arms D and R, the two
pipelines, readability, scale and the city range."""

from __future__ import annotations

import pytest

from och_pipeline.news import jev_project as P
from och_pipeline.news import run_jev as RJ
from och_pipeline.news import sql as S


def _ans(about):
    return {"about_city": about}


def test_about_counts_splits_the_three_answers():
    got = P.about_counts([_ans("yes"), _ans("yes"), _ans("no"), _ans("unclear")])
    assert got == {
        "answered": 4,
        "mainly_about_city": 2,
        "somewhere_else": 1,
        "unclear": 1,
        "share_mainly_about_city": 0.5,
    }
    assert P.about_counts([])["share_mainly_about_city"] is None


def test_keep_rates_use_an_outlet_only_with_enough_answers():
    items = [{"item_id": f"a{i}", "outlet": "big"} for i in range(30)]
    items += [{"item_id": f"b{i}", "outlet": "small"} for i in range(5)]
    items.append({"item_id": "unanswered", "outlet": "big"})
    answers = {f"a{i}": _ans("yes" if i < 15 else "no") for i in range(30)}
    answers |= {f"b{i}": _ans("yes") for i in range(5)}
    city, per = P.keep_rates(items, answers)
    assert city == pytest.approx(20 / 35)
    assert per == {"big": 0.5}  # "small" has 5 answers, below MIN_OUTLET_ITEMS
    assert P.keep_rates(items, {}) == (None, {})


def test_kept_shares_combine_what_d1_keeps_and_drops():
    s = P.kept_shares(0.8, 0.9, 0.5)
    assert s["d1_alone"] == 0.8
    assert s["d1_then_jev"] == pytest.approx(0.72)
    assert s["jev_alone"] == pytest.approx(0.72 + 0.1)
    assert P.kept_shares(0.8, 0.9, None)["jev_alone"] is None


def test_readability_compares_outlets_and_topics():
    items = [{"item_id": f"r{i}", "outlet": "a", "category": "safety"} for i in range(10)]
    items += [{"item_id": f"u{i}", "outlet": "b", "category": "housing"} for i in range(10)]
    items.append({"item_id": "never-asked", "outlet": "a", "category": "safety"})
    ok = {f"r{i}": True for i in range(10)} | {f"u{i}": False for i in range(10)}
    got = P.readability(items, ok)
    assert got["pages_asked"] == 20 and got["readable"] == 10
    assert got["outlet_mix_distance"] == 1.0 and got["topic_mix_distance"] == 1.0
    assert got["outlets_reading_nothing"] == ["b"]
    assert got["topic_diff_unreadable_minus_readable"]["housing"] == 1.0


def test_scale_counts_pages_days_and_dollars():
    pools = {"x": {"all": 1000, "d1": 800}, "y": {"all": 3000, "d1": 1200}}
    got = P.scale(
        pools, pages_per_hour=100, readable_share=0.5, tokens_per_answer=2000, price_per_mtok=1.0
    )
    assert got["jev_alone"]["pages_to_fetch"] == 4000
    assert got["jev_alone"]["fetch_days"] == round(4000 / 100 / 24, 2)
    assert got["jev_alone"]["jev_usd"] == round(2000 * 2000 / 1e6, 2)
    assert got["d1_then_jev"]["pages_to_fetch"] == 2000
    assert (
        P.scale(pools, pages_per_hour=0, readable_share=1, tokens_per_answer=1, price_per_mtok=1)[
            "jev_alone"
        ]["fetch_days"]
        is None
    )


def test_city_range_is_capped_by_three_voice_cities():
    today = {"a": (5, 1000.0), "b": (5, 400.0), "c": (2, 1000.0)}

    def measure(city, share):  # "d" has no monthly counts
        return None if city not in today else (today[city][0], today[city][1] * share)

    got = P.city_range(
        measure,
        ["a", "b", "c", "d"],
        [0.5, 0.8, 0.9],
        0.5,
        {"a", "z"},
        min_outlets=3,
        min_median=300,
    )
    assert got["count_checks_pass_at_low_mid_high"] == [1, 2, 2]
    assert got["news_cities_range"] == [0, 2]
    assert got["three_voice_cap"] == 2 and got["three_voice_cap_coded"] == 1
    assert got["three_voices_range"] == [0, 1]
    assert got["cities_with_monthly_counts"] == 3


def test_recall_query_cleans_addresses_as_the_city_filter_does():
    q = S.recall_sql(
        extract_table="p.d.extract_all",
        articles_table="p.d.articles_all",
        local={"lviv": ["zaxid-net"], "tokyo": []},
        per_city=500,
        seed="1",
    )
    assert S.AKEY_EXPR.strip() in q
    assert S.AKEY_EXPR.strip() in S.articles_sql(extract_table="x", cities=[], seed="s")
    assert "('lviv', 'zaxid-net')" in q and "tokyo" not in q
    assert "rk <= 500" in q and "'1|R|'" in q
    with pytest.raises(ValueError):
        S.recall_sql(extract_table="e", articles_table="a", local={"x": []}, per_city=1, seed="s")


def test_local_outlets_need_half_their_located_items_in_the_city():
    panels = {
        "lviv": [
            {"id": "a", "home_share": 0.6},
            {"id": "b", "home_share": 0.5},
            {"id": "c", "home_share": 0.49},
            {"id": "d"},
        ]
    }
    assert RJ.local_outlets("lviv", panels, 0.5) == ["a", "b"]
    assert RJ.local_outlets("tokyo", panels, 0.5) == []
