"""News shares, search shares, coder agreement and the BigQuery guard."""

import datetime as dt
import math

import pytest

from och_pipeline import agreement, bq, news_shares, search_shares

LABELS = ["safety", "housing", "not_civic"]


def items(outlet, month, **counts):
    return [
        {"outlet": outlet, "month": month, "category": cat}
        for cat, n in counts.items()
        for _ in range(n)
    ]


def test_news_share_weights_outlets_equally():
    # a big outlet with little safety news and a small one with a lot
    data = items("big", "2024-01", safety=10, housing=40, not_civic=50)
    data += items("small", "2024-01", safety=5, housing=0, not_civic=5)
    month = news_shares.city_month(data, LABELS)["2024-01"]
    assert month["n_items"] == 110 and month["n_outlets"] == 2
    assert month["min_items_per_outlet"] == 10
    assert math.isclose(month["share"]["safety"], (0.10 + 0.50) / 2)
    assert math.isclose(sum(month["share"].values()), 1.0)
    assert month["rate_per_outlet"] is None
    assert math.isclose(month["log_ratio"]["safety"], math.log(0.3 / 0.7))


def test_rate_per_outlet_does_not_fall_when_another_category_spikes():
    volume = {("o", "2024-01"): 1000, ("o", "2024-02"): 2000}
    data = items("o", "2024-01", safety=20, housing=20, not_civic=60)
    # in February housing coverage triples; safety stories stay as many as before
    data += items("o", "2024-02", safety=10, housing=60, not_civic=30)
    out = news_shares.city_month(data, LABELS, volume)
    assert out["2024-02"]["share"]["safety"] < out["2024-01"]["share"]["safety"]
    assert out["2024-01"]["rate_per_outlet"]["safety"] == 200
    assert out["2024-02"]["rate_per_outlet"]["safety"] == 200


def test_unlabeled_items_are_left_out_and_unknown_labels_refused():
    data = items("o", "2024-01", safety=1) + [{"outlet": "o", "month": "2024-01", "category": None}]
    assert news_shares.city_month(data, LABELS)["2024-01"]["n_items"] == 1
    with pytest.raises(ValueError):
        news_shares.city_month(items("o", "2024-01", sport=1), LABELS)
    assert news_shares.log_ratio(0) is None and news_shares.log_ratio(1) is None


def test_search_ratios_and_shares():
    assert search_shares.cell_value("<1") == 0.5 and search_shares.cell_value(" 12 ") == 12
    d1 = {"2024-01": {"economy": 50, "safety": 25}, "2024-02": {"economy": 0, "safety": 5}}
    d2 = {"2024-01": {"economy": 40, "safety": 30}, "2024-02": {"economy": 0, "safety": 0}}
    r = search_shares.ratios_to_reference([d1, d2], "economy")
    assert r["economy"]["2024-01"] == 1
    assert math.isclose(r["safety"]["2024-01"], (0.5 + 0.75) / 2)
    assert r["safety"]["2024-02"] is None  # the reference read zero: undefined, never patched
    sh = search_shares.shares(r)
    assert math.isclose(sh["safety"]["2024-01"] + sh["economy"]["2024-01"], 1.0)
    assert sh["economy"]["2024-02"] is None and sh["safety"]["2024-02"] is None
    assert search_shares.zero_month_share([d1, d2], "safety") == 0.5


def test_kappa_hand_worked():
    a = ["x", "x", "y", "y"]
    b = ["x", "y", "y", "y"]
    # observed agreement 0.75, expected 0.5 * 0.25 + 0.5 * 0.75 = 0.5
    assert math.isclose(agreement.weighted_kappa(a, b, None, ["x", "y"]), 0.5)
    assert agreement.weighted_kappa(a, a, None, ["x", "y"]) == 1.0
    assert math.isclose(agreement.category_kappa(a, b, None, "x"), 0.5)


def test_rake_weights_match_the_full_sample_margins():
    strata = ["x"] * 20 + ["y"] * 20  # the sample has as many x as y
    w = agreement.rake_weights(strata, {"x": 900, "y": 100})  # the full sample is 90% x
    assert math.isclose(w.sum(), 40)
    assert math.isclose(w[:20].sum() / w.sum(), 0.9)
    outlets = (["a"] * 10 + ["b"] * 10) * 2
    w2 = agreement.rake_weights(strata, {"x": 900, "y": 100}, outlets, {"a": 1, "b": 3})
    share_b = sum(x for x, o in zip(w2, outlets, strict=True) if o == "b") / w2.sum()
    assert math.isclose(share_b, 0.75, abs_tol=1e-6)
    assert math.isclose(w2[:20].sum() / w2.sum(), 0.9, abs_tol=1e-6)


class FakeClient:
    def __init__(self, estimate):
        self.estimate = estimate
        self.ran = []

    def dry_run(self, sql):
        return self.estimate

    def execute(self, sql, maximum_bytes_billed):
        self.ran.append(maximum_bytes_billed)
        return "rows", self.estimate


def guard(client, sql, tmp_path, **kw):
    limits = dict(usd_per_tib=6.25, max_usd_per_query=50, max_usd_total=60)
    limits.update(kw)
    return bq.run(
        client,
        sql,
        "test query",
        log=tmp_path / "costs.csv",
        now=lambda: dt.datetime(2026, 12, 7, tzinfo=dt.UTC),
        **limits,
    )


SQL = (
    "SELECT 1 FROM `gdelt-bq.gdeltv2.gkg_partitioned` "
    "WHERE _PARTITIONTIME >= TIMESTAMP('2026-01-01')"
)


def test_bigquery_guard_runs_under_a_cap_and_logs(tmp_path):
    client = FakeClient(2 * bq.TIB)
    result, est = guard(client, SQL, tmp_path)
    assert result == "rows" and est == 2 * bq.TIB
    assert client.ran == [int(2 * bq.TIB * 1.2)]
    assert bq.billed_so_far(tmp_path / "costs.csv") == 2 * bq.TIB
    log = (tmp_path / "costs.csv").read_text()
    assert "test query" in log and "12.5" in log


def test_bigquery_guard_refuses_before_running(tmp_path):
    with pytest.raises(bq.QueryRefused, match="_PARTITIONTIME"):
        guard(FakeClient(1), "SELECT 1 FROM `gdelt-bq.gdeltv2.gkg_partitioned`", tmp_path)
    costly = FakeClient(9 * bq.TIB)  # $56.25
    with pytest.raises(bq.QueryRefused, match="above the limit"):
        guard(costly, SQL, tmp_path)
    assert costly.ran == []
    client = FakeClient(5 * bq.TIB)  # $31.25 each: the second would pass the total
    guard(client, SQL, tmp_path)
    with pytest.raises(bq.QueryRefused, match="already billed"):
        guard(client, SQL, tmp_path)
    assert len(client.ran) == 1
    _, est = guard(FakeClient(9 * bq.TIB), SQL, tmp_path, dry_only=True)
    assert est == 9 * bq.TIB
