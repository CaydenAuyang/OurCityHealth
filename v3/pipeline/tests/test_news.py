"""News at scale (Thread 5): panels, SQL, model client, labeling runs, validation scoring and
the data-file builders, on made-up inputs with known answers. No network, no model."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import numpy as np
import pytest
import yaml

from och_pipeline import bq, config, contract
from och_pipeline.news import build as B
from och_pipeline.news import cities as C
from och_pipeline.news import coding, panels, publish, run, sql, validation
from och_pipeline.news import fetch as F
from och_pipeline.news.models import Client, ModelError, RateLimited
from och_pipeline.news.textprep import headline_words, path_segments
from och_pipeline.news_shares import city_month

LABELS = coding.LABELS


# -- text ---------------------------------------------------------------------------------------
@pytest.mark.parametrize(
    "url, words",
    [
        (
            "http://www.nydailynews.com/new-york/nyc-crime/ny-man-giving-food-in-queens-park-"
            "stabbed-20210922-j4plnb6rkzbghaa45bgi624tsu-story.html",
            "ny man giving food in queens park stabbed",
        ),
        ("http://orientaldaily.on.cc/cnt/china_world/20150724/00192_001.html", ""),
        (
            "https://www.standard.co.uk/news/politics/oliver-letwin-apologises-over-racist-"
            "1980s-riots-memo-a3145846.html",
            "oliver letwin apologises over racist 1980s riots memo",
        ),
        ("https://www.scmp.com/news/hong-kong/hong-kong-economy", "hong kong economy"),
    ],
)
def test_headline_words_match_the_study(url, words):
    assert headline_words(url) == words


def test_path_segments():
    assert path_segments("https://x.com/News/Crime_Courts/a-b") == ["news", "crime-courts", "a-b"]


# -- cities and SQL -----------------------------------------------------------------------------
def test_radius_grows_with_population_and_is_clamped():
    rule = config.load("news")["city_match"]["radius_km"]
    assert C.radius_km(100_000, rule) == rule["min"]
    assert C.radius_km(50_000_000, rule) == rule["max"]
    assert C.radius_km(1_000_000, rule) < C.radius_km(4_000_000, rule)


def test_test_cities_are_in_the_gazetteer_with_their_published_ids():
    ids = {c.id for c in C.load()}
    assert set(run.TEST_CITIES) <= ids


def test_month_bounds_and_partition_filter():
    assert sql.month_bounds("2020-01", "2026-11") == ("2020-01-01", "2026-12-01")
    assert sql.month_bounds("2020-01", "2026-12") == ("2020-01-01", "2027-01-01")
    f = sql.partition_filter("2020-01", "2026-11")
    assert "_PARTITIONTIME >= TIMESTAMP('2020-01-01')" in f


def _cities():
    rule = config.load("news")["city_match"]["radius_km"]
    return [(c, C.radius_km(c.population, rule)) for c in C.load() if c.id in run.TEST_CITIES]


def test_every_gdelt_query_filters_on_partition_time():
    g = "gdelt-bq.gdeltv2.gkg_partitioned"
    d = sql.discovery_sql(
        gdelt_table=g, cities=_cities(), first_month="2020-01", last_month="2020-03"
    )
    e = sql.extract_sql(
        gdelt_table=g,
        panels={"london": [{"id": "a-com", "host": "a.com"}]},
        first_month="2020-01",
        last_month="2020-03",
    )
    for q in (d, e):
        assert g in q and "_PARTITIONTIME >=" in q and "_PARTITIONTIME <" in q
    assert "('london', 51.50853, -0.12574," in d


def test_quotes_are_escaped():
    assert sql._q("o'brien") == "'o\\'brien'"


class FakeBQ:
    def __init__(self, est):
        self.est, self.caps = est, []

    def dry_run(self, s):
        return self.est

    def execute(self, s, cap):
        self.caps.append(cap)
        return None, self.est


def test_guard_sets_a_byte_cap_and_logs(tmp_path):
    client = FakeBQ(2 * 1024**3)
    log = tmp_path / "costs.csv"
    q = "SELECT 1 FROM `gdelt-bq.gdeltv2.gkg_partitioned` WHERE _PARTITIONTIME >= TIMESTAMP('x')"
    bq.run(client, q, "t", log=log, usd_per_tib=6.25, max_usd_per_query=15, max_usd_total=45)
    assert client.caps == [int(2 * 1024**3 * 1.2)]
    assert "t," in log.read_text()


# -- panels -------------------------------------------------------------------------------------
MONTHS = panels.months_between("2020-01", "2020-12")


def _disc(host, city, per_month, any_city=None):
    rows = [{"host": host, "city": city, "month": m, "n_items": per_month} for m in MONTHS]
    if any_city is not None:
        rows += [{"host": host, "city": "*", "month": m, "n_items": any_city} for m in MONTHS]
    return rows


RULE = {
    "home_city_rank": 1,
    "min_home_share": 0.35,
    "min_items_present": 20,
    "min_months_present_share": 0.9,
    "max_outlets": 2,
}


def test_panel_rule():
    rows = (
        _disc("local.com", "london", 100, any_city=150)  # local: 67% of city items
        + _disc("bigger.co.uk", "london", 300, any_city=400)
        + _disc("third.co.uk", "london", 50, any_city=60)  # eligible but over max_outlets
        + _disc("national.com", "london", 100)  # 10% home share
        + _disc("national.com", "manchester", 200, any_city=1000)
        + _disc("thin.com", "london", 10, any_city=12)  # never 20 a month
        + _disc("msn.com", "london", 500, any_city=600)  # excluded host
    )
    cands = panels.candidates(rows, months=MONTHS, rule=RULE, exclude_hosts={"msn.com"})
    by = {(c.host, c.city): c for c in cands}
    assert by[("national.com", "london")].home_rank == 2
    assert not by[("national.com", "london")].eligible
    assert by[("national.com", "manchester")].home_share == 0.2
    assert not by[("thin.com", "london")].eligible
    assert by[("msn.com", "london")].reasons_out == ["excluded host"]
    chosen = panels.select(
        cands,
        rule=RULE,
        section_outlets={
            "london": [
                {"id": "bbc-london", "host": "bbc.co.uk", "url_regex": "x", "name": "BBC"},
                {"id": "dup", "host": "local.com", "url_regex": "y", "name": "dup"},
            ]
        },
    )
    assert [o["host"] for o in chosen["london"]] == ["bigger.co.uk", "local.com", "bbc.co.uk"]
    assert chosen["london"][-1]["selected_by"] == "hand"
    assert "manchester" not in chosen  # 20% home share


def test_outlet_id():
    assert panels.outlet_id("www.nydailynews.com") == "nydailynews-com"


@pytest.mark.parametrize(
    "host, dom",
    [
        ("orientaldaily.on.cc", "on.cc"),
        ("hk.on.cc", "on.cc"),
        ("news.bbc.co.uk", "bbc.co.uk"),
        ("thestandard.com.hk", "thestandard.com.hk"),
        ("www.nydailynews.com", "nydailynews.com"),
        ("abc.net.au", "abc.net.au"),
        ("localhost", "localhost"),
    ],
)
def test_domain(host, dom):
    assert panels.domain(host) == dom


def test_domain_pattern_is_the_same_in_sql_and_python():
    assert panels._DOMAIN.pattern == sql.DOMAIN_RE


def test_home_country_rule_and_city_states():
    rows = [
        {**r, "kind": "pair" if r["city"] != "*" else "any"}
        for r in _disc("local.co.uk", "london", 100, any_city=150)
        + _disc("gazeta.pl", "london", 300, any_city=400)
    ]
    rows += [
        {
            "kind": "country",
            "host": "local.co.uk",
            "city": "",
            "key": "UK",
            "month": "",
            "n_items": 900,
        },
        {
            "kind": "country",
            "host": "local.co.uk",
            "city": "",
            "key": "*",
            "month": "",
            "n_items": 1000,
        },
        {
            "kind": "country",
            "host": "gazeta.pl",
            "city": "",
            "key": "PL",
            "month": "",
            "n_items": 700,
        },
        {
            "kind": "country",
            "host": "gazeta.pl",
            "city": "",
            "key": "UK",
            "month": "",
            "n_items": 100,
        },
        {
            "kind": "country",
            "host": "gazeta.pl",
            "city": "",
            "key": "*",
            "month": "",
            "n_items": 1000,
        },
        {"kind": "area", "host": "", "city": "london", "key": "UKH9", "month": "", "n_items": 5},
    ]
    rule = {**RULE, "min_home_country_share": 0.3}
    by = {c.host: c for c in panels.candidates(rows, months=MONTHS, rule=rule)}
    assert by["local.co.uk"].eligible and by["local.co.uk"].home_country_share == 0.9
    assert not by["gazeta.pl"].eligible
    assert "10% of its places" in by["gazeta.pl"].reasons_out[0]
    # A subdomain of an excluded host is excluded.
    rows2 = [{**r, "kind": "pair"} for r in _disc("uk.news.yahoo.com", "london", 100)]
    c = panels.candidates(rows2, months=MONTHS, rule=RULE, exclude_hosts={"yahoo.com"})[0]
    assert c.reasons_out[0] == "excluded host"


@pytest.mark.parametrize(
    "host, country",
    [
        ("hkcna.hk", "HK"),
        ("bbc.co.uk", "GB"),
        ("bonde.com.br", "BR"),
        ("nytimes.com", None),
        ("on.cc", None),
        ("example.io", None),
    ],
)
def test_site_country(host, country):
    assert panels.site_country(host) == country


def test_site_country_rule():
    rows = [{**r, "kind": "pair"} for r in _disc("dziennik.pl", "london", 100)]
    rows += [{**r, "kind": "any", "city": "*"} for r in _disc("dziennik.pl", "*", 120)]
    rule = {**RULE, "site_country_must_match": True}
    c = panels.candidates(rows, months=MONTHS, rule=rule, city_iso={"london": "GB"})[0]
    assert c.reasons_out == ["site ends in a PL address, the city is in GB"]


def test_one_outlet_per_publisher():
    rows = [
        {**r, "kind": "pair" if r["city"] != "*" else "any"}
        for r in _disc("big.co.uk", "london", 300, any_city=400)
        + _disc("small.co.uk", "london", 200, any_city=300)
        + _disc("indie.com", "london", 100, any_city=150)
    ]
    cands = panels.candidates(rows, months=MONTHS, rule=RULE)
    rule = {**RULE, "max_outlets": 5, "max_outlets_per_publisher": 1}
    chosen = panels.select(cands, rule=rule, publishers={"chain": ["big.co.uk", "small.co.uk"]})
    assert [o["host"] for o in chosen["london"]] == ["big.co.uk", "indie.com"]
    small = next(c for c in cands if c.host == "small.co.uk")
    assert "one per publisher" in small.reasons_out[0]


def test_detect_publisher():
    sigs = {"newsquest": ["Newsquest"], "reach": ["Reach plc"]}
    assert panels.detect_publisher("<footer>Newsquest Media Group</footer>", sigs) == "newsquest"
    assert panels.detect_publisher("<p>nothing</p>", sigs) is None
    assert panels.detect_publisher("Newsquest Reach plc", sigs) is None  # a tie


def test_publisher_map_reads_config():
    m = run.publisher_map(config.load("news"))
    assert "kilburntimes.co.uk" in m["newsquest"]


def test_parts_are_matched_as_their_city():
    c = config.load("news")
    parts = run.city_parts(c)
    ids = {x.id for x in C.load()}
    assert parts["brooklyn"] == "new-york" and parts["kowloon"] == "hong-kong"
    assert set(parts) <= ids and set(parts.values()) <= ids
    assert not set(parts) & set(parts.values())  # a part is never itself a target
    matched = {x.id for x, _ in run.city_radii(c)}
    assert "brooklyn" not in matched and "new-york" in matched
    d = sql.discovery_sql(
        gdelt_table="t",
        cities=run.city_radii(c, ["hong-kong"]),
        first_month="2020-01",
        last_month="2020-01",
        country_level=run.country_level(c),
    )
    assert "('HK', 'hong-kong')" in d and "city_area" in d
    a = sql.articles_sql(
        extract_table="e",
        cities=run.city_radii(c, ["hong-kong"]),
        seed="s",
        areas={"hong-kong": "HK00"},
        country_level={"hong-kong": "HK"},
    )
    assert "'HK00', 'HK')" in a


# -- model client -------------------------------------------------------------------------------
ROLE = {
    "role": "t",
    "api": "messages",
    "endpoint": "https://example.invalid/v1",
    "model": "m-1",
    "key_env": "X",
    "price_per_mtok": {"input": 1.0, "output": 2.0},
    "requests_per_minute": 60000,
}


def _client(api, payload, status=200, headers=None):
    seen = {}

    def transport(url, h, body, timeout):
        seen.update(url=url, headers=h, body=body)
        return status, payload, headers or {}

    return Client({**ROLE, "api": api}, transport=transport, key="k", sleep=lambda s: None), seen


def test_three_api_shapes_parse():
    c, seen = _client(
        "messages",
        {
            "content": [{"type": "text", "text": "[1]"}],
            "usage": {"input_tokens": 10, "output_tokens": 2},
            "model": "m-1-2026",
            "stop_reason": "end_turn",
        },
    )
    r = c.complete("sys", "hi")
    assert (r.text, r.model_version, r.input_tokens) == ("[1]", "m-1-2026", 10)
    assert seen["body"]["system"] == "sys" and "temperature" not in seen["body"]
    c, seen = _client(
        "generate_content",
        {
            "candidates": [{"content": {"parts": [{"text": "[2]"}]}, "finishReason": "STOP"}],
            "usageMetadata": {"promptTokenCount": 5, "candidatesTokenCount": 1},
            "modelVersion": "v9",
        },
    )
    assert c.complete("s", "u").text == "[2]"
    c, _ = _client(
        "chat_completions",
        {
            "choices": [{"message": {"content": "[3]"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 3, "completion_tokens": 1},
            "model": "z",
        },
    )
    r = c.complete("s", "u")
    assert r.text == "[3]" and c.usage["input_tokens"] == 3
    assert c.cost_usd() == round(3 / 1e6 + 2 / 1e6, 4)


def test_rate_limit_and_errors():
    c, _ = _client("messages", {}, status=429, headers={"retry-after": "7"})
    with pytest.raises(RateLimited) as e:
        c.complete("s", "u")
    assert e.value.retry_after == 7
    # An overload ("high demand") is waited out like a rate limit.
    c, _ = _client("messages", {"error": "overloaded"}, status=503)
    with pytest.raises(RateLimited) as e:
        c.complete("s", "u")
    assert e.value.retry_after == 30
    # An empty balance stops the run: retrying cannot help.
    from och_pipeline.news.models import OutOfCredit

    c, _ = _client("chat_completions", {"error": {"code": "insufficient_quota"}}, status=429)
    with pytest.raises(OutOfCredit):
        c.complete("s", "u")
    c, _ = _client("generate_content", {"error": {"status": "RESOURCE_EXHAUSTED"}}, status=429)
    with pytest.raises(RateLimited):
        c.complete("s", "u")
    c, _ = _client("messages", {"error": "x"}, status=400)
    with pytest.raises(ModelError):
        c.complete("s", "u")
    with pytest.raises(ModelError):
        Client({**ROLE, "model": None}, key="k")


def test_code_names_no_provider():
    """Rule 5: provider names live in config, not code."""
    import pathlib

    src = pathlib.Path(coding.__file__).parent
    for p in src.glob("*.py"):
        text = p.read_text(encoding="utf-8").lower()
        for name in ("anthropic.com", "claude", "gemini", "openai", "googleapis"):
            assert name not in text, f"{p.name} names {name}"


# -- labeling runs ------------------------------------------------------------------------------
class FakeModel:
    """Labels item n as LABELS[n % 13]; can drop items or fail the first call."""

    def __init__(self, drop=(), fail_first=False, cost_per_call=0.0):
        self.drop, self.fail_first, self.calls = set(drop), fail_first, 0
        self.usage = {"requests": 0, "input_tokens": 0, "output_tokens": 0}
        self.cost_per_call = cost_per_call
        self.cfg = {"role": "fake", "model": "fake-1"}

    def sleep(self, s):
        pass

    def cost_usd(self):
        return self.calls * self.cost_per_call

    def complete(self, system, text):
        from och_pipeline.news.models import Reply

        self.calls += 1
        if self.fail_first and self.calls == 1:
            raise ModelError("boom")
        lines = [x for x in text.splitlines() if x.startswith("[")]
        out = []
        for line in lines:
            n = int(line[1 : line.index("]")])
            iid = line.split("outlet: ")[1].split(" |")[0]
            if iid in self.drop:
                continue
            out.append(f"{n}:{LABELS[int(iid[1:]) % 13]}:neutral")
        self.usage["requests"] += 1
        return Reply(json.dumps(out), 10, 5, "fake-1-v", "end")


def _items(n):
    return [
        {
            "item_id": f"i{k}",
            "city_name": "X",
            "outlet_name": f"o{k}",
            "headline": "h",
            "themes": "",
        }
        for k in range(n)
    ]


def test_run_labels_everything_and_resumes(tmp_path):
    out = tmp_path / "l.jsonl"
    m = FakeModel(drop={"o3"}, fail_first=True)
    s = coding.run(
        m,
        _items(40),
        system="s",
        fmt=coding.fmt_label_item,
        parse=coding.parse_label,
        out=out,
        batch=10,
        max_usd=100,
        tag={"role": "labeler"},
        workers=1,
        log=lambda x: None,
    )
    rows = [json.loads(x) for x in out.read_text().splitlines()]
    got = {r["item_id"]: r["category"] for r in rows}
    assert len(got) == 39 and "i3" not in got and s["failed"] == 1
    assert got["i14"] == LABELS[14 % 13] and rows[0]["model_version"] == "fake-1-v"
    s2 = coding.run(
        FakeModel(),
        _items(40),
        system="s",
        fmt=coding.fmt_label_item,
        parse=coding.parse_label,
        out=out,
        batch=10,
        max_usd=100,
        tag={},
        workers=1,
    )
    assert s2["skipped_already_done"] == 39 and s2["labeled"] == 1


def test_run_stops_at_budget(tmp_path):
    s = coding.run(
        FakeModel(cost_per_call=1.0),
        _items(100),
        system="s",
        fmt=coding.fmt_label_item,
        parse=coding.parse_label,
        out=tmp_path / "l.jsonl",
        batch=10,
        max_usd=3,
        tag={},
        workers=1,
    )
    assert s["stopped_at_budget"] and s["labeled"] == 30


def test_parse_validate():
    assert coding.parse_validate("4:housing:negative:no") == (
        4,
        {"category": "housing", "tone": "negative", "about_city": "no"},
    )
    with pytest.raises(ValueError):
        coding.parse_validate("4:sports:negative:no")


# -- validation ---------------------------------------------------------------------------------
def _pool(n=3000, seed=1):
    rng = np.random.default_rng(seed)
    p = np.array([0.2, 0.1, 0.06, 0.08, 0.04, 0.08, 0.04, 0.02, 0.1, 0.03, 0.02, 0.03, 0.2])
    cats = rng.choice(LABELS, size=n, p=p / p.sum())
    return [
        {
            "item_id": f"{k:05d}",
            "outlet": f"o{k % 4}",
            "month": f"{2020 + k % 7}-{1 + k % 12:02d}",
            "category": str(c),
            "url": "https://x.com/crime/a" if c == "safety" and k % 2 else "https://x.com/a",
        }
        for k, c in enumerate(cats)
    ]


def test_draw_meets_floors_and_is_repeatable():
    pool = _pool()
    a = validation.draw(pool, total=300, floor=20, oversample=3, seed=7)
    b = validation.draw(pool, total=300, floor=20, oversample=3, seed=7)
    assert a == b
    need = {x["category"]: x["need"] for x in a}
    assert all(v >= 20 for v in need.values()) and sum(need.values()) >= 300 - 13
    took = validation.take(a, {x["item_id"] for x in a})
    assert Counter(x["category"] for x in took) == Counter(need)


def test_majority():
    assert validation.majority(["a", "a", "b"]) == "a"
    assert validation.majority(["a", "b", "c"]) is None
    assert validation.majority(["a", None, "a"]) == "a"


def _labeled_pool(noise, seed=3):
    """The truth is each item's category. The labeler agrees with it except on a share
    `noise` of Safety items, which it calls not_civic. The sample is drawn on the labeler's
    labels, as in a real run. Coders agree with the truth, except coder_c on a share `noise`
    of items."""
    rng = np.random.default_rng(seed)
    pool = []
    for it in _pool():
        truth = it["category"]
        lab = "not_civic" if truth == "safety" and rng.random() < noise else truth
        pool.append({**it, "truth": truth, "category": lab})
    sample = []
    for it in validation.draw(pool, total=300, floor=20, oversample=1, seed=1):
        sample.append(
            {
                **it,
                "coder_a_category": it["truth"],
                "coder_b_category": it["truth"],
                "coder_c_category": "governance" if rng.random() < noise else it["truth"],
                "coder_a_about_city": "yes",
                "coder_b_about_city": "no" if rng.random() < 0.1 else "yes",
                "coder_c_about_city": "no" if rng.random() < 0.1 else "yes",
            }
        )
    return pool, sample


def _score(noise):
    pool, sample = _labeled_pool(noise)
    return validation.score(
        sample,
        pool_category_counts=Counter(x["category"] for x in pool),
        pool_outlet_counts=Counter(x["outlet"] for x in pool),
        min_kappa=0.61,
    )


def test_score_perfect_and_noisy():
    perfect = _score(0.0)
    assert perfect["overall_kappa"] == 1.0
    assert all(c["passes"] for c in perfect["categories"].values())
    assert perfect["categories"]["safety"]["precision"] == 1.0
    noisy = _score(0.7)
    safety = noisy["categories"]["safety"]
    assert not safety["passes"] and safety["recall"] < 0.5 and safety["precision"] == 1.0
    assert noisy["categories"]["housing"]["passes"]
    lo, hi = safety["kappa_interval"]
    assert lo <= safety["kappa"] <= hi
    assert noisy["coder_pair_kappa"]["coder_a|coder_b"] == 1.0
    assert noisy["coder_pair_kappa"]["coder_a|coder_c"] < 0.6
    # about-city: 'no' only when two coders say no (about 1% here)
    assert 0.95 < perfect["share_about_city"] <= 1.0


def test_city_decision_needs_every_language():
    a = {"categories": {k: {"passes": True} for k in LABELS}}
    b = {"categories": {**{k: {"passes": True} for k in LABELS}, "safety": {"passes": False}}}
    d = validation.city_decision({"eng": a, "spa": b})
    assert d["housing"] and not d["safety"]


def test_sections():
    secs = {"safety": ["crime"], "economy": ["business"]}
    assert validation.section_category("https://x.com/news/crime/a-b", secs) == "safety"
    assert validation.section_category("https://x.com/crime", secs) is None  # last is article
    ref = validation.section_reference(_pool(400), secs)
    s = ref["categories"]["safety"]
    assert s["labeled_as_section"] == 1.0 and s["n_in_section"] > 0


# -- page reading -------------------------------------------------------------------------------
def test_extract_page():
    html = (
        "<html><head><meta property='og:title' content='Rents rise again in Hackney'>"
        "<meta name='description' content='Summary here'></head><body><nav><p>menu menu menu "
        "menu menu menu</p></nav><p>Rents in Hackney rose for the sixth month in a row, "
        "figures show.</p></body></html>"
    )
    p = F.extract(html)
    assert p["title"] == "Rents rise again in Hackney" and p["summary"] == "Summary here"
    assert p["opening"].startswith("Rents in Hackney") and F.readable(p)
    assert not F.readable({"title": "Just a moment...", "opening": "x"})


def test_fetch_falls_back_to_archive():
    copy = "http://web.archive.org/web/20210102000000/https://x/y"  # only the archive's own

    def get(url):
        if "wayback/available" in url:
            return 200, json.dumps(
                {"archived_snapshots": {"closest": {"available": True, "url": copy}}}
            )
        if url == copy:
            return 200, "<title>Old headline here</title><p>One two three four five six seven</p>"
        return 404, ""

    r = F.fetch_one({"item_id": "i", "url": "https://x/y", "pdate": "2021-01-02"}, get)
    assert r["source"] == "archive" and r["title"] == "Old headline here"


# -- data files ---------------------------------------------------------------------------------
def _items_for_city():
    rng = np.random.default_rng(5)
    months = panels.months_between("2020-01", "2022-12")
    items = []
    for m in months:
        for o in ("a", "b", "c"):
            for _ in range(int(rng.integers(100, 140))):
                items.append({"outlet": o, "month": m, "category": str(rng.choice(LABELS))})
    return items, months


def test_counts_give_the_same_shares_as_items():
    items, months = _items_for_city()
    vol = {(o, m): 500 for o in "abc" for m in months}
    a = city_month(items, LABELS, vol)
    b = B.city_month_counts(B.counts_from_items(items), LABELS, vol)
    for m in months:
        for k in LABELS:
            assert a[m]["share"][k] == pytest.approx(b[m]["share"][k], abs=1e-15)
            assert a[m]["rate_per_outlet"][k] == pytest.approx(b[m]["rate_per_outlet"][k])


def _city_val(passes=True, about=0.9):
    cats = {
        k: {
            "kappa": 0.8 if passes else 0.3,
            "kappa_interval": [0.7, 0.9],
            "passes": passes,
            "n_labeler": 20,
            "n_reference": 21,
        }
        for k in LABELS
    }
    lang = {
        "n_items": 300,
        "n_no_majority": 3,
        "overall_kappa": 0.8,
        "overall_kappa_interval": [0.75, 0.85],
        "overall_agreement": 0.85,
        "coder_pair_kappa": {"coder_a|coder_b": 0.8},
        "share_about_city": about,
        "categories": cats,
    }
    return {
        "by_language": {"eng": lang},
        "decision": {k: passes for k in LABELS},
        "share_about_city": about,
        "sections": None,
    }


def _panel_counts(months, shares_by_outlet, absent=None):
    """(outlet, month) -> label counts with 100 items; shares_by_outlet[o](i) is the safety
    share in month i. ``absent`` maps an outlet to the month indexes it is missing."""
    out = {}
    for i, m in enumerate(months):
        for o, f in shares_by_outlet.items():
            if i in (absent or {}).get(o, ()):
                continue
            k = round(100 * f(i))
            out[(o, m)] = Counter({"safety": k, "not_civic": 100 - k})
    return out


STABLE = {
    "min_months_share": 0.9,
    "min_outlets": 2,
    "min_rolling_corr": 0.8,
    "small_change_share": 0.1,
}


def test_stable_panel_agrees_when_a_gap_changes_nothing():
    months = panels.months_between("2020-01", "2026-11")
    trend = lambda i: 0.10 + 0.001 * i  # noqa: E731
    counts = _panel_counts(
        months, {"a": trend, "b": trend, "c": trend}, absent={"c": range(10, 40)}
    )
    r = B.stable_panel_check(
        counts, outlets=["a", "b", "c"], months=months, issues=["safety"], rule=STABLE
    )
    assert r["checkable"] and r["stable_outlets"] == ["a", "b"]
    assert r["issues"]["safety"]["agrees"]


def test_stable_panel_disagrees_when_a_gap_makes_the_trend():
    months = panels.months_between("2020-01", "2026-11")
    flat = lambda i: 0.10  # noqa: E731
    high = lambda i: 0.40  # noqa: E731
    # c, a high-crime outlet, is read only in the last two years: the published share rises
    # although no outlet's own share changed.
    counts = _panel_counts(
        months, {"a": flat, "b": flat, "c": high}, absent={"c": range(0, len(months) - 24)}
    )
    r = B.stable_panel_check(
        counts, outlets=["a", "b", "c"], months=months, issues=["safety"], rule=STABLE
    )
    assert not r["issues"]["safety"]["agrees"]
    changes = B.outlet_set_changes(
        B.monthly_panel(counts, ["a", "b", "c"], months), ["a", "b", "c"]
    )
    assert changes == [{"month": months[len(months) - 24], "joined": ["c"], "left": []}]
    assert B.breaks_from_changes(changes)[0]["years"] == [int(months[-24][:4])]


def test_stable_panel_needs_two_steady_outlets():
    months = panels.months_between("2020-01", "2026-11")
    f = lambda i: 0.1  # noqa: E731
    counts = _panel_counts(months, {"a": f, "b": f}, absent={"b": range(0, 30)})
    r = B.stable_panel_check(
        counts, outlets=["a", "b"], months=months, issues=["safety"], rule=STABLE
    )
    assert not r["checkable"] and not r["issues"]["safety"]["agrees"]


def test_built_files_match_the_contract():
    items, months = _items_for_city()
    gcfg = config.load("gates")
    vc = config.load("release")
    news = B.build_news(
        city_id="london",
        contract_version=str(vc["contract_version"]),
        issues=config.issues(),
        gates_cfg=gcfg,
        panel=[{"id": o, "name": o, "host": f"{o}.com"} for o in "abc"],
        counts=B.counts_from_items(items),
        outlet_volume={(o, m): 500 for o in "abc" for m in months},
        months=months,
        city_val=_city_val(),
        retrieved_between=["2026-12-08", "2026-12-08"],
        labeling={
            "model": "m",
            "model_details": None,
            "prompt_version": "p",
            "labels": 13,
            "reads": "r",
            "items_labeled": len(items),
        },
        city_filter="f",
    )
    assert contract.validate_doc("news/london.json", json.loads(json.dumps(news))) == []
    assert news["gate"]["passes"] and news["categories"]["safety"]["published"]
    assert news["categories"]["safety"]["rate_per_outlet"][0] is not None
    val = B.build_validation(
        city_id="london",
        contract_version=str(vc["contract_version"]),
        threshold=0.61,
        city_val=_city_val(),
        coders=[{"role": "coder_a", "model": "m", "model_details": None, "reads": "r"}],
        sample_rows=[{"outlet": "a", "period": "2020", "not_about_city": False}],
        sections=None,
        audit=None,
        issues=[i["id"] for i in config.issues() if "news" in i["voices"]],
    )
    assert contract.validate_doc("validation/london.json", json.loads(json.dumps(val))) == []


def test_about_city_gate_fails_below_the_line():
    items, months = _items_for_city()
    news = B.build_news(
        city_id="london",
        contract_version="1.0",
        issues=config.issues(),
        gates_cfg=config.load("gates"),
        panel=[{"id": o, "name": o, "host": o} for o in "abc"],
        counts=B.counts_from_items(items),
        outlet_volume={},
        months=months,
        city_val=_city_val(about=0.848),
        retrieved_between=["2026-12-08", "2026-12-08"],
        labeling={},
        city_filter="f",
    )
    assert not news["gate"]["passes"]
    assert not any(c["published"] for c in news["categories"].values())


def test_gates_table():
    items, months = _items_for_city()
    gcfg = config.load("gates")
    rows = publish.gate_rows(
        panels={"london": [{"id": o} for o in "abc"], "leeds": [{"id": "x"}]},
        tried=["london", "leeds"],
        labeled_counts={"london": B.counts_from_items(items)},
        months=months,
        scores={"london": _city_val()},
        gcfg=gcfg,
    )
    md = publish.gates_markdown(rows, gcfg, {i["id"]: i["name"] for i in config.issues()})
    assert "| london | 3 | pass 3 |" in md
    assert "| leeds | 1 | fail 1 in panel |" in md
    assert "Passing the news gate with at least one category: 1." in md


# -- run guards ---------------------------------------------------------------------------------
def test_only_test_cities_until_gates_are_frozen(monkeypatch):
    assert config.load("gates")["news"]["frozen"] is True
    assert run.allowed_cities(None, ["hong-kong", "paris"]) == ["hong-kong", "paris"]
    real = config.load
    monkeypatch.setattr(
        run.config,
        "load",
        lambda n: (
            {**real(n), "news": {**real(n)["news"], "frozen": False}} if n == "gates" else real(n)
        ),
    )
    assert run.allowed_cities(None, ["hong-kong", "paris", "london"]) == ["hong-kong", "london"]
    with pytest.raises(SystemExit):
        run.allowed_cities(["paris"], ["paris"])


def test_estimate():
    role = {"model": "m", "price_per_mtok": {"input": 0.10, "output": 0.50}}
    items = [
        {
            "city": "london",
            "city_name": "London",
            "outlet_name": "o",
            "headline": "a b c",
            "themes": "",
        }
    ] * 1000
    e = run.estimate(items, role, "x" * 3500, 50)
    assert e["requests"] == 20 and e["output_tokens"] == 8000
    assert e["usd_at_study_rate"] == round(1000 * run.STUDY_USD_PER_ITEM, 2)
    assert e["usd_estimate"] >= e["usd_from_tokens"]


# -- batch labeling -----------------------------------------------------------------------------
def test_batch_submit_and_collect(tmp_path):
    from och_pipeline.news import batches

    cfg = {**ROLE, "batch_endpoint": "https://example.invalid/v1/b", "batch_discount": 0.5}
    calls = []
    store = {}

    def http_fn(method, url, headers, body):
        calls.append((method, url))
        if method == "POST":
            store["reqs"] = body["requests"]
            return 200, json.dumps({"id": "B1", "processing_status": "in_progress"}).encode()
        if url.endswith("/B1"):
            st = "ended" if store.get("done") else "in_progress"
            return 200, json.dumps(
                {"processing_status": st, "results_url": "https://example.invalid/v1/b/B1/results"}
            ).encode()
        lines = []
        for r in store["reqs"]:
            n = len(
                [x for x in r["params"]["messages"][0]["content"].splitlines() if x.startswith("[")]
            )
            labels = [f"{k}:housing:neutral" for k in range(1, n + 1)]
            if r["custom_id"].startswith("r00000010"):
                lines.append({"custom_id": r["custom_id"], "result": {"type": "errored"}})
                continue
            lines.append(
                {
                    "custom_id": r["custom_id"],
                    "result": {
                        "type": "succeeded",
                        "message": {
                            "model": "m-1-v",
                            "content": [{"type": "text", "text": json.dumps(labels)}],
                            "usage": {"input_tokens": 100, "output_tokens": 10},
                        },
                    },
                }
            )
        return 200, "\n".join(json.dumps(x) for x in lines).encode()

    items = _items(25)
    ids = batches.submit(
        items,
        cfg=cfg,
        system="s",
        fmt=coding.fmt_label_item,
        per_request=10,
        work=tmp_path,
        tag={"role": "labeler"},
        http_fn=http_fn,
        key="k",
    )
    assert ids == ["B1"] and len(store["reqs"]) == 3
    assert batches.pending_item_ids(tmp_path) == {it["item_id"] for it in items}
    out = tmp_path / "labels.jsonl"
    s = batches.collect(
        cfg=cfg, parse=coding.parse_label, work=tmp_path, out=out, http_fn=http_fn, key="k"
    )
    assert s["in_progress"] == 1 and not out.exists()
    store["done"] = True
    s = batches.collect(
        cfg=cfg, parse=coding.parse_label, work=tmp_path, out=out, http_fn=http_fn, key="k"
    )
    assert s["labeled"] == 15 and s["failed_requests"] == 1
    assert s["usd"] == round(0.5 * (200 / 1e6 * 1.0 + 20 / 1e6 * 2.0), 4)
    assert batches.pending_item_ids(tmp_path) == set()
    rows = [json.loads(x) for x in out.read_text().splitlines()]
    assert {r["item_id"] for r in rows} == {f"i{k}" for k in list(range(10)) + list(range(20, 25))}


def test_plan_takes_whole_cities_largest_first():
    from och_pipeline.news import batches

    items = [{"city": "a"}] * 50 + [{"city": "b"}] * 100 + [{"city": "c"}] * 30
    todo, take, left = batches.plan_by_city(items, 0.01, 1.6)
    assert take == ["b", "a"] and left == ["c"] and len(todo) == 150
    todo, take, left = batches.plan_by_city(items, 0.01, 0.5)
    assert take == [] and left == ["b", "a", "c"]


def test_every_step_is_on_the_command_line():
    import argparse

    ap = argparse.ArgumentParser()
    run.add_parser(ap.add_subparsers(dest="cmd"))
    for name in run.STEP_NAMES:
        assert ap.parse_args(["news", name]).step == name
    assert "collect" in run.STEP_NAMES


def test_a_refused_temperature_is_dropped_and_batches_send_none():
    from och_pipeline.news import batches

    calls = []

    def transport(url, headers, body, timeout):
        calls.append(dict(body))
        if "temperature" in body:
            return 400, {"error": {"message": "`temperature` is deprecated for this model."}}, {}
        return (
            200,
            {
                "choices": [{"message": {"content": "[]"}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1},
                "model": "m",
            },
            {},
        )

    cfg = {
        "role": "c",
        "api": "chat_completions",
        "endpoint": "https://x",
        "model": "m",
        "key_env": "X",
        "temperature": 0,
    }
    cl = Client(cfg, transport=transport, key="k", sleep=lambda s: None, clock=lambda: 0.0)
    cl.complete("s", "u")
    cl.complete("s", "u")
    assert ["temperature" in c for c in calls] == [True, False, False]
    reqs, _ = batches.requests_for(
        [{"item_id": "a"}], cfg={"model": "m"}, system="s", fmt=lambda n, r: "x", per_request=1
    )
    assert "temperature" not in reqs[0]["params"]


def test_guard_respects_an_approved_cap(tmp_path):
    q = "SELECT 1 FROM `gdelt-bq.gdeltv2.gkg_partitioned` WHERE _PARTITIONTIME >= TIMESTAMP('x')"
    client = FakeBQ(10 * 1024**3)
    bq.run(
        client,
        q,
        "t",
        log=tmp_path / "c.csv",
        usd_per_tib=6.25,
        max_usd_per_query=15,
        max_usd_total=45,
        max_bytes=11 * 1024**3,
    )
    assert client.caps == [11 * 1024**3]
    with pytest.raises(bq.QueryRefused):
        bq.run(
            FakeBQ(12 * 1024**3),
            q,
            "t",
            log=tmp_path / "c.csv",
            usd_per_tib=6.25,
            max_usd_per_query=15,
            max_usd_total=45,
            max_bytes=11 * 1024**3,
        )


def test_parse_array_reads_line_replies():
    assert coding.parse_array("1:governance:neutral\n2:economy:negative") == [
        "1:governance:neutral",
        "2:economy:negative",
    ]
    assert coding.parse_label(coding.parse_array("1: safety : negative")[0])[1]["category"] == (
        "safety"
    )
    with pytest.raises(ValueError):
        coding.parse_array("no labels here")


def test_chinese_pages_have_an_opening():
    html = (
        "<html><head><title>西貢萬宜水庫東壩試行預約 - 報</title></head><body><p>"
        + "特區政府漁農自然護理署自今年九月起於特定日子在西貢萬宜水庫東壩試行預約制度" * 10
        + "</p></body></html>"
    )
    pg = F.extract(html)
    assert F.readable(pg)
    assert 170 <= len(pg["opening"]) <= 182


def test_score_survives_a_one_item_group_and_small_groups_do_not_decide():
    row = {"item_id": "x", "outlet": "a", "category": "safety"}
    for c in ("coder_a", "coder_b", "coder_c"):
        row[f"{c}_category"] = "safety"
        row[f"{c}_about_city"] = "yes"
    s = validation.score(
        [row],
        pool_category_counts={"safety": 1},
        pool_outlet_counts={"a": 1},
        min_kappa=0.6,
    )
    assert s["overall_kappa"] is None
    assert s["overall_kappa_interval"] is None
    big = {"categories": {"Safety": {"passes": True}}}
    small = {"categories": {"Safety": {"passes": False}}, "decides": False}
    assert validation.city_decision({"eng": big, "other": small}, labels=["Safety"])["Safety"]
    small["decides"] = True
    assert not validation.city_decision({"eng": big, "other": small}, labels=["Safety"])["Safety"]


def test_extract_cap_is_one_budget_for_every_query(tmp_path, monkeypatch):
    """The 2026-12-08 all-cities pull capped each query at the approved amount and went over
    it in total. The cap now covers the whole step."""
    monkeypatch.setattr(run, "V3", tmp_path / "v3")
    c = {
        "bigquery": {
            "cost_log": "costs.csv",
            "usd_per_tib": 6.25,
            "max_usd_per_query": 15,
            "max_usd_total": 45,
        }
    }
    budget = run.Budget(c, 10.0)
    q = "SELECT 1"
    tib = 1024**4
    run.guarded(FakeBQ(int(1.2 * tib)), q, "a", c, cap_usd=budget.left())  # $7.50
    assert budget.left() == pytest.approx(2.5, abs=1e-3)
    with pytest.raises(bq.QueryRefused):
        run.guarded(FakeBQ(int(0.5 * tib)), q, "b", c, cap_usd=budget.left())  # $3.13 > $2.50


def test_batches_split_by_body_size():
    from och_pipeline.news import batches

    reqs = [{"custom_id": f"r{i}", "params": {"x": "y" * 1000}} for i in range(10)]
    one = len(json.dumps(reqs[0]).encode()) + 1
    parts = batches.split(reqs, max_requests=100, max_bytes=3 * one + 2)
    assert [len(p) for p in parts] == [3, 3, 3, 1]
    assert [r for p in parts for r in p] == reqs
    assert [len(p) for p in batches.split(reqs, max_requests=4, max_bytes=10**9)] == [4, 4, 2]


def test_largest_cities_first_means_most_people():
    from och_pipeline.news import batches

    items = [{"city": "big", "item_id": str(i)} for i in range(2)] + [
        {"city": "busy", "item_id": f"b{i}"} for i in range(5)
    ]
    _, take, left = batches.plan_by_city(items, 1.0, 3.0, population={"big": 9, "busy": 1})
    assert (take, left) == (["big"], ["busy"])
    _, take, _ = batches.plan_by_city(items, 1.0, 9.0)
    assert take == ["busy", "big"]


def test_precheck_runs_the_count_checks_before_validation():
    months = ["2020-01", "2020-02"]
    gcfg = {
        "news": {
            "outlets_since": "2020-01",
            "min_outlets_every_month": 2,
            "min_median_items_per_month": 3,
        }
    }
    items = [
        {"city": "a", "outlet": o, "month": m, "category": "safety"}
        for m in months
        for o in ("x", "y")
        for _ in range(2)
    ] + [{"city": "b", "outlet": "x", "month": m, "category": "safety"} for m in months] * 5
    pan = {"a": [{"id": "x"}, {"id": "y"}], "b": [{"id": "x"}, {"id": "y"}]}
    pre = run.precheck(items, pan, months, gcfg)
    assert pre["a"]["passes"] and pre["a"]["median_items"] == 4.0
    assert not pre["b"]["passes"] and pre["b"]["min_outlets"] == 1


# -- daily limits and stray brackets (coder B, Dec 11) ---------------------------------------------
def test_daily_limit_429_is_not_a_short_rate_limit():
    from och_pipeline.news.models import DailyLimit, retry_delay

    body = {
        "error": {
            "code": 429,
            "status": "RESOURCE_EXHAUSTED",
            "message": "Quota exceeded ... requests per day ... Please retry in 18h1m45.56s.",
            "details": [{"@type": "x.RetryInfo", "retryDelay": "64905s"}],
        }
    }
    assert retry_delay(body) == 64905
    assert round(retry_delay({"error": {"message": "Please retry in 18h1m45.5s."}})) == 64906
    assert retry_delay({"error": {"message": "Please retry in 41.2s."}}) == 41.2
    assert retry_delay({"error": "x"}) is None
    c, _ = _client("generate_content", body, status=429)
    with pytest.raises(DailyLimit) as e:
        c.complete("s", "u")
    assert e.value.retry_after == 64905
    # A per-minute limit with a short delay is still waited out inside the run.
    c, _ = _client("generate_content", {"error": {"message": "Please retry in 41.2s."}}, status=429)
    with pytest.raises(RateLimited):
        c.complete("s", "u")


def test_run_ends_at_daily_limit(tmp_path):
    from och_pipeline.news.models import DailyLimit

    class Limited(FakeModel):
        def complete(self, system, text):
            if self.calls >= 2:
                self.calls += 1
                raise DailyLimit(60000)
            return super().complete(system, text)

    m = Limited()
    s = coding.run(
        m,
        _items(100),
        system="s",
        fmt=coding.fmt_label_item,
        parse=coding.parse_label,
        out=tmp_path / "l.jsonl",
        batch=10,
        max_usd=100,
        tag={},
        workers=1,
        log=lambda x: None,
    )
    # Two batches coded, then one refused call ends the run: no retries, no failures counted.
    assert s["labeled"] == 20 and s["failed"] == 0 and m.calls == 3
    assert s["stopped"] == "daily limit" and s["retry_after_s"] == 60000


def test_parse_array_skips_a_stray_bracket():
    assert coding.parse_array('[note] here: ["1:economy:neutral", "2:housing:negative"]') == [
        "1:economy:neutral",
        "2:housing:negative",
    ]
    assert coding.parse_array('{"labels": ["1:economy:neutral"]}') == ["1:economy:neutral"]
    with pytest.raises(ValueError, match="no JSON array in reply"):
        coding.parse_array("[ 'not json' ]")


def test_billing_errors_stop_the_run():
    from och_pipeline.news.models import OutOfCredit

    for status, body in (
        (
            400,
            {
                "error": {
                    "status": "FAILED_PRECONDITION",
                    "message": "User location is not supported",
                }
            },
        ),
        (403, {"error": {"message": "Billing account is not active for this project."}}),
        (429, {"error": {"message": "Your prepayment credits are depleted."}}),
    ):
        c, _ = _client("generate_content", body, status=status)
        with pytest.raises(OutOfCredit):
            c.complete("s", "u")
    # The free tier's daily limit says "billing details" but is a quota, not a billing error.
    c, _ = _client(
        "generate_content",
        {"error": {"message": "check your plan and billing details. Please retry in 18h1m4s."}},
        status=429,
    )
    from och_pipeline.news.models import DailyLimit

    with pytest.raises(DailyLimit):
        c.complete("s", "u")


def test_parse_array_skips_junk_after_the_bracket():
    reply = '[ج\n  "1:not_civic:neutral:yes",\n  "2:education:negative:yes"\n]'
    assert coding.parse_array(reply) == ["1:not_civic:neutral:yes", "2:education:negative:yes"]
    assert coding.parse_array('[ñones\n"1:economy:positive:no"]') == ["1:economy:positive:no"]


def test_damaged_reply_with_wrong_item_numbers_is_not_written(tmp_path):
    """A reply that parses but names items outside the batch, or too few of them, is retried
    instead of written."""

    class Damaged(FakeModel):
        def complete(self, system, text):
            from och_pipeline.news.models import Reply

            if self.calls == 0:  # junk bracket, numbers past the batch of 10
                self.calls += 1
                return Reply('[ج "11:economy:neutral", "12:housing:neutral"]', 1, 1, "v", "e")
            return super().complete(system, text)

    out = tmp_path / "l.jsonl"
    m = Damaged()
    s = coding.run(
        m,
        _items(10),
        system="s",
        fmt=coding.fmt_label_item,
        parse=coding.parse_label,
        out=out,
        batch=10,
        max_usd=100,
        tag={},
        workers=1,
        log=lambda x: None,
    )
    rows = [json.loads(x) for x in out.read_text().splitlines()]
    assert m.calls == 2 and s["labeled"] == 10 and len(rows) == 10
    assert {r["item_id"] for r in rows} == {f"i{k}" for k in range(10)}


# -- break pass on the all-cities pull (Dec 12) ----------------------------------------------------
def _run_kwargs(tmp_path, **more):
    return {
        "system": "s",
        "fmt": coding.fmt_label_item,
        "parse": coding.parse_label,
        "out": tmp_path / "l.jsonl",
        "batch": 10,
        "max_usd": 100,
        "tag": {},
        "workers": 1,
        "log": lambda x: None,
        **more,
    }


def test_refused_requests_stop_the_run(tmp_path):
    """A bad key, a missing permission or an unknown model fails every request the same way.
    The run stops at the first one instead of retrying and splitting every batch."""
    from och_pipeline.news.models import OutOfCredit, Refused

    for status, body in (
        (401, {"error": {"type": "authentication_error", "message": "invalid x-api-key"}}),
        (403, {"error": {"type": "permission_error", "message": "not allowed"}}),
        (404, {"error": {"type": "not_found_error", "message": "model: nope"}}),
    ):
        c, _ = _client("messages", body, status=status)
        with pytest.raises(Refused):
            c.complete("s", "u")
    # A 403 about billing is still an empty balance, not a refusal.
    c, _ = _client(
        "generate_content", {"error": {"message": "Billing account is not active"}}, status=403
    )
    with pytest.raises(OutOfCredit):
        c.complete("s", "u")

    class BadKey(FakeModel):
        def complete(self, system, text):
            self.calls += 1
            raise Refused("HTTP 401: invalid x-api-key")

    m = BadKey()
    s = coding.run(m, _items(100), **_run_kwargs(tmp_path))
    assert m.calls == 1 and s["labeled"] == 0 and s["failed"] == 0
    assert s["stopped"] == "request refused" and not s["stopped_at_budget"]


def test_low_credit_and_spend_caps_stop_the_run():
    """The messages API answers an empty balance with a 400 and a monthly spend cap with a 429
    that has no retry time. Neither is a rate limit: retrying cannot help."""
    from och_pipeline.news.models import OutOfCredit

    for status, body in (
        (
            400,
            {
                "type": "error",
                "error": {
                    "type": "invalid_request_error",
                    "message": "Your credit balance is too low to access the API. Please go "
                    "to Plans & Billing to upgrade or purchase credits.",
                },
            },
        ),
        (
            429,
            {
                "type": "error",
                "error": {
                    "type": "rate_limit_error",
                    "message": "You have reached your API usage limits: ...",
                    "details": {"error_code": "enforced_spend_limit_reached"},
                },
            },
        ),
        (402, {"type": "error", "error": {"type": "billing_error", "message": "payment"}}),
    ):
        c, _ = _client("messages", body, status=status)
        with pytest.raises(OutOfCredit):
            c.complete("s", "u")
    # A 400 about the request itself is an ordinary failure: the batch is retried and split.
    c, _ = _client(
        "messages",
        {"error": {"type": "invalid_request_error", "message": "prompt is too long"}},
        status=400,
    )
    with pytest.raises(ModelError) as e:
        c.complete("s", "u")
    assert not isinstance(e.value, OutOfCredit)


def test_a_long_wait_in_the_retry_after_header_ends_the_run():
    """Two of the three API shapes give the wait in a header, not in the body."""
    from och_pipeline.news.models import DailyLimit

    c, _ = _client("messages", {"error": "limit"}, status=429, headers={"retry-after": "64800"})
    with pytest.raises(DailyLimit) as e:
        c.complete("s", "u")
    assert e.value.retry_after == 64800
    c, _ = _client("messages", {"error": "limit"}, status=429, headers={"Retry-After": "600"})
    with pytest.raises(RateLimited) as e:
        c.complete("s", "u")
    assert e.value.retry_after == 600


@pytest.mark.parametrize("value", ["-5", "inf", "nan", "soon", "Wed, 21 Oct 2026 07:28:00 GMT"])
def test_a_retry_after_that_is_not_a_usable_number_gets_the_default(value):
    c, _ = _client("messages", {}, status=503, headers={"Retry-After": value})
    with pytest.raises(RateLimited) as e:
        c.complete("s", "u")
    assert e.value.retry_after == 30


def test_an_overload_wait_is_capped():
    from och_pipeline.news.models import MAX_WAIT_S

    c, _ = _client("messages", {}, status=503, headers={"retry-after": "86400"})
    with pytest.raises(RateLimited) as e:
        c.complete("s", "u")
    assert e.value.retry_after == MAX_WAIT_S == 900


def test_retry_delay_reads_durations_and_ignores_what_it_cannot_read():
    from och_pipeline.news.models import retry_delay

    # Half a second is not 500 minutes (which would end the run as a daily limit).
    assert retry_delay({"error": {"message": "Please retry in 500ms."}}) == 0.5
    assert round(retry_delay({"error": {"message": "Please retry in 853.146723ms."}}), 3) == 0.853
    assert retry_delay({"error": {"message": "Please retry in 1h0m0s."}}) == 3600
    assert retry_delay({"error": {"message": "Please retry in 1.2.3s."}}) is None
    assert retry_delay({"error": {"details": [{"retryDelay": "..s"}]}}) is None


def test_backoff_is_capped_and_not_spent_after_the_last_try(tmp_path):
    class Busy(FakeModel):
        slept: list = []

        def sleep(self, s):
            self.slept.append(s)

        def complete(self, system, text):
            self.calls += 1
            raise RateLimited(600)

    m = Busy()
    m.slept = []
    s = coding.run(m, _items(10), **_run_kwargs(tmp_path, max_attempts=6))
    assert m.calls == 6 and s["failed"] == 10 and s["labeled"] == 0
    # Five waits between six tries, none longer than fifteen minutes (plus the second of slack).
    assert len(m.slept) == 5 and max(m.slept) <= 901


def test_parse_array_survives_deep_nesting():
    with pytest.raises(ValueError, match="no JSON array in reply"):
        coding.parse_array("[" * 100_000 + "]")


def test_a_reply_that_is_not_an_object_is_a_model_error():
    c, _ = _client("chat_completions", ["not", "an", "object"])
    with pytest.raises(ModelError):
        c.complete("s", "u")


def test_stopped_at_budget_is_only_for_the_budget(tmp_path):
    from och_pipeline.news.models import DailyLimit

    class Limited(FakeModel):
        def complete(self, system, text):
            self.calls += 1
            raise DailyLimit(60000)

    s = coding.run(Limited(), _items(20), **_run_kwargs(tmp_path))
    assert s["stopped"] == "daily limit" and not s["stopped_at_budget"]


# A small working folder for the steps that read one: two outlets, two months, every label.
import csv as _csv  # noqa: E402
import gzip as _gzip  # noqa: E402
import types as _types  # noqa: E402

from och_pipeline.news.textprep import item_id as _item_id  # noqa: E402

_MONTHS = ("2020-01", "2020-02")


def _write_gz(path, header, rows):
    with _gzip.open(path, "wt", encoding="utf-8", newline="") as fh:
        w = _csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)


def _write_jsonl(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def _write_pull(work, tag, outlets_by_city, *, per_cell, validate):
    """One pull's working files. ``outlets_by_city``: city -> outlet ids. ``validate``: the
    cities that get a validation sample, pages and three coders."""
    sample, labels, cands, pages, monthly = [], [], [], [], []
    for city, outlets in outlets_by_city.items():
        for o in outlets:
            for m in _MONTHS:
                monthly.append([city, o, m, per_cell * 3, per_cell * 2])
                for k in range(per_cell):
                    akey = f"{o}.example/{city}-{m}-{k}"
                    url = f"https://{o}.example/news/{city}-story-{m}-{k}-about-things"
                    iid = _item_id(f"{city}|{akey}")
                    cat = LABELS[k % len(LABELS)]
                    sample.append([city, o, akey, m, f"{m}-15", url, "eng", ""])
                    labels.append(
                        {"item_id": iid, "category": cat, "tone": "neutral", "model_version": "l-1"}
                    )
                    if city in validate:
                        cands.append(
                            {
                                "item_id": iid,
                                "city": city,
                                "city_name": city.title(),
                                "outlet": o,
                                "outlet_name": o.upper(),
                                "month": m,
                                "url": url,
                                "lang": "eng",
                                "category": cat,
                                # under 3,000 items, so the language is in the small group
                                "lang_group": validation.OTHER_LANGUAGE,
                                "need": 10_000,
                                "order_in_category": k + 1,
                            }
                        )
                        pages.append(
                            {
                                "item_id": iid,
                                "title": f"A readable title {k}",
                                "summary": "",
                                "opening": "x",
                            }
                        )
    _write_gz(
        work / f"sample_{tag}.csv.gz",
        ["city", "outlet", "akey", "month", "pdate", "url", "lang", "themes40"],
        sample,
    )
    _write_gz(
        work / f"monthly_{tag}.csv.gz",
        ["city", "outlet", "month", "n_pulled", "n_after_filter"],
        monthly,
    )
    _write_jsonl(work / f"labels_{tag}.jsonl", labels)
    (work / f"sample_{tag}.json").write_text(
        json.dumps({"cities": sorted(outlets_by_city), "retrieved": "2026-12-07"}), encoding="utf-8"
    )
    (work / f"validation_candidates_{tag}.json").write_text(json.dumps(cands), encoding="utf-8")
    _write_jsonl(work / f"pages_{tag}.jsonl", pages)
    for role in ("coder_a", "coder_b", "coder_c"):
        _write_jsonl(
            work / f"coder_{role}_{tag}.jsonl",
            [
                {
                    "item_id": c["item_id"],
                    "category": c["category"],
                    "tone": "neutral",
                    "about_city": "yes",
                    "model_version": f"{role}-{tag}-v",
                }
                for c in cands
            ],
        )


def _write_panels(work, outlets_by_city):
    (work / "panels.json").write_text(
        json.dumps(
            {
                city: [{"id": o, "host": f"{o}.example", "name": o.upper()} for o in outlets]
                for city, outlets in outlets_by_city.items()
            }
        ),
        encoding="utf-8",
    )


def _args(tag, cities=None):
    return _types.SimpleNamespace(tag=tag, cities=cities, role="coder_a", max_usd=1.0)


@pytest.fixture
def news_work(tmp_path, monkeypatch):
    """The test run (three test cities, London with a third outlet) built and kept, then an
    all-cities run whose panel has lost London's third outlet and whose draw skips the test
    cities, as on Dec 11."""
    work, inputs = tmp_path / "work", tmp_path / "inputs"
    work.mkdir()
    monkeypatch.setattr(run, "WORK", work)
    monkeypatch.setattr(run, "DOCS", tmp_path / "docs")
    monkeypatch.setattr(publish, "INPUTS", inputs)
    test_panel = {"hong-kong": ["o1", "o2"], "london": ["o1", "o2", "o3"], "new-york": ["o1", "o2"]}
    _write_panels(work, test_panel)
    _write_pull(work, "test", test_panel, per_cell=13, validate=set(test_panel))
    run.step_score(_args("test"))
    publish.step_build(_args("test"))
    inputs.rename(work / "inputs_test")
    all_panel = {**test_panel, "london": ["o1", "o2"], "lviv": ["o1", "o2"], "tunis": ["o1", "o2"]}
    _write_panels(work, all_panel)
    _write_pull(work, "all", all_panel, per_cell=26, validate={"lviv", "tunis"})
    run.step_score(_args("all"))
    return _types.SimpleNamespace(work=work, inputs=inputs, all_panel=all_panel)


def _kept(inputs):
    counts = Counter()
    for r in publish._read_gz(inputs / "counts.csv.gz"):
        counts[r["city"]] += int(r["n"])
    return {
        "counts": counts,
        "panels": json.loads((inputs / "panels.json").read_text()),
        "scores": json.loads((inputs / "scores.json").read_text()),
        "meta": json.loads((inputs / "meta.json").read_text()),
    }


def test_build_carries_the_test_cities_from_the_test_run(news_work):
    publish.step_build(_args("all"))
    k = _kept(news_work.inputs)
    test_scores = json.loads((news_work.work / "scores_test.json").read_text())
    # London: the test run's items (13 a cell, three outlets), panel and scores.
    assert k["counts"]["london"] == 13 * 3 * 2 and k["counts"]["lviv"] == 26 * 2 * 2
    assert [o["id"] for o in k["panels"]["london"]] == ["o1", "o2", "o3"]
    assert k["scores"]["london"] == test_scores["london"] and set(k["scores"]) == {
        "hong-kong",
        "london",
        "new-york",
        "lviv",
        "tunis",
    }
    # The total counts the items behind the kept counts, not the pull's.
    assert k["meta"]["labeling"]["items_labeled"] == sum(k["counts"].values())
    versions = {c["role"]: c["model_details"]["version"] for c in k["meta"]["coders"]}
    assert versions["coder_a"] == "coder_a-all-v, coder_a-test-v"


def test_build_refuses_a_partial_carry_and_writes_nothing(news_work):
    """The test run's scores without its kept inputs would pair London's validated scores with
    counts from items they were not validated on. The build stops before writing a file."""
    (news_work.work / "inputs_test" / "volume.csv.gz").unlink()
    with pytest.raises(SystemExit, match="inputs_test"):
        publish.step_build(_args("all"))
    assert not news_work.inputs.exists() or not list(news_work.inputs.iterdir())


def test_build_uses_one_run_for_a_test_city(news_work):
    """Once the all-cities run has validated a test city itself, everything for that city comes
    from that run: scores, counts, volume and panel."""
    _write_pull(
        news_work.work,
        "all",
        news_work.all_panel,
        per_cell=26,
        validate={"lviv", "tunis", "london"},
    )
    run.step_score(_args("all"))
    publish.step_build(_args("all"))
    k = _kept(news_work.inputs)
    all_scores = json.loads((news_work.work / "scores_all.json").read_text())
    assert k["scores"]["london"] == all_scores["london"]
    assert k["counts"]["london"] == 26 * 2 * 2
    assert [o["id"] for o in k["panels"]["london"]] == ["o1", "o2"]
    # Hong Kong is still carried whole.
    assert k["counts"]["hong-kong"] == 13 * 2 * 2


def test_build_that_fails_halfway_leaves_the_kept_files_alone(news_work, monkeypatch):
    publish.step_build(_args("all"))
    names = sorted(p.name for p in news_work.inputs.iterdir())
    for name in names:
        (news_work.inputs / name).write_bytes(b"as it was")

    def boom(*a, **k):
        raise RuntimeError("report writer broke")

    monkeypatch.setattr(publish, "validation_markdown", boom)
    with pytest.raises(RuntimeError):
        publish.step_build(_args("all"))
    assert sorted(p.name for p in news_work.inputs.iterdir()) == names
    assert all((news_work.inputs / n).read_bytes() == b"as it was" for n in names)


def test_score_with_cities_keeps_the_other_cities_scores(news_work):
    path = news_work.work / "scores_all.json"
    before = json.loads(path.read_text())
    assert set(before) == {"lviv", "tunis"}
    run.step_score(_args("all", cities=["lviv"]))
    after = json.loads(path.read_text())
    assert after == before  # tunis kept, lviv scored again to the same figures


def test_score_and_code_refuse_a_city_that_is_not_in_the_sample(news_work, monkeypatch):
    path = news_work.work / "scores_all.json"
    before = path.read_text()
    with pytest.raises(SystemExit, match="Lviv"):
        run.step_score(_args("all", cities=["Lviv"]))  # ids are lower case
    assert path.read_text() == before
    from och_pipeline.news import models

    monkeypatch.setattr(models, "Client", lambda r: pytest.fail("no client for a wrong city"))
    with pytest.raises(SystemExit, match="genoa"):
        run.step_code(_args("all", cities=["lviv", "genoa"]))


def test_code_logs_the_cost_when_a_run_crashes(news_work, monkeypatch):
    from och_pipeline.news import models

    class Spent:
        cfg = {"role": "coder_a", "model": "m"}
        usage = {"requests": 3, "input_tokens": 900, "output_tokens": 90}

        def cost_usd(self):
            return 0.42

    def crash(*a, **k):
        raise RuntimeError("worker died")

    logged = []
    monkeypatch.setattr(models, "Client", lambda r: Spent())
    monkeypatch.setattr(coding, "run", crash)
    monkeypatch.setattr(run, "_log_model_cost", lambda *a: logged.append(a))
    with pytest.raises(RuntimeError):
        run.step_code(_args("all"))
    assert len(logged) == 1 and logged[0][3]["cost_usd"] == 0.42 and logged[0][3]["requests"] == 3


def test_code_says_why_it_stopped(news_work, monkeypatch):
    from och_pipeline.news import models

    class Idle:
        cfg = {"role": "coder_a", "model": "m"}
        usage = {"requests": 0, "input_tokens": 0, "output_tokens": 0}

        def cost_usd(self):
            return 0.0

    monkeypatch.setattr(models, "Client", lambda r: Idle())
    monkeypatch.setattr(run, "_log_model_cost", lambda *a: None)
    for why, hint in (
        ("daily limit", "resets"),
        ("out of credit", "balance"),
        ("request refused", "key"),
    ):
        monkeypatch.setattr(coding, "run", lambda *a, why=why, **k: {"stopped": why})
        with pytest.raises(SystemExit, match=hint):
            run.step_code(_args("all"))


def test_score_refuses_a_city_a_coder_has_not_finished(news_work, capsys):
    """Rows a coder has not coded are dropped from the scoring, so a half-coded city would be
    scored on half its sample without a word. A city is scored only when all three coders
    have all of its items (decision of 2026-12-11)."""
    path = news_work.work / "scores_all.json"
    before = path.read_text()
    sample = run._validation_sample("all")
    tunis = [x["item_id"] for x in sample if x["city"] == "tunis"]
    coder_c = news_work.work / "coder_coder_c_all.jsonl"
    rows = run.read_jsonl(coder_c)
    _write_jsonl(coder_c, [r for r in rows if r["item_id"] not in set(tunis[::2])])
    with pytest.raises(SystemExit, match=r"tunis.*coder_c"):
        run.step_score(_args("all", cities=["tunis"]))
    assert path.read_text() == before
    # A full scoring run leaves the unfinished city out and says so.
    run.step_score(_args("all"))
    assert set(json.loads(path.read_text())) == {"lviv"}
    assert "tunis" in capsys.readouterr().out


def test_a_messages_model_that_refuses_temperature_is_asked_once_more_without_it():
    calls = []

    def transport(url, headers, body, timeout):
        calls.append("temperature" in body)
        if "temperature" in body:
            return 400, {"error": {"message": "`temperature` is deprecated for this model."}}, {}
        return 200, {"content": [{"text": "[]"}], "usage": {}, "model": "m-1"}, {}

    c = Client(
        {**ROLE, "api": "messages", "temperature": 0},
        transport=transport,
        key="k",
        sleep=lambda s: None,
    )
    assert c.complete("s", "u").model_version == "m-1"
    assert calls == [True, False]


def test_a_run_killed_mid_write_resumes(tmp_path):
    """A process killed while writing leaves half a line at the end of the output. The next
    run drops it and codes that item again, instead of failing to start."""
    items = _items(30)
    out = tmp_path / "l.jsonl"
    done = [{"item_id": it["item_id"], "category": "safety", "tone": "neutral"} for it in items[:2]]
    out.write_text(
        "".join(json.dumps(r) + "\n" for r in done) + '{"item_id": "' + items[2]["item_id"],
        encoding="utf-8",
    )
    s = coding.run(FakeModel(), items, **_run_kwargs(tmp_path))
    assert s["skipped_already_done"] == 2 and s["labeled"] == 28 and s["failed"] == 0
    rows = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert sorted(r["item_id"] for r in rows) == sorted(it["item_id"] for it in items)


# --- Panel review (DECISIONS.md, News, 2026-12-12: wrong-place outlets) ----------------------


def _set_about(work, tag, city, outlet, answer):
    """Every coder answers ``answer`` to "about the city?" for one outlet's items."""
    cands = json.loads((work / f"validation_candidates_{tag}.json").read_text())
    ids = {c["item_id"] for c in cands if c["city"] == city and c["outlet"] == outlet}
    for role in ("coder_a", "coder_b", "coder_c"):
        path = work / f"coder_{role}_{tag}.jsonl"
        rows = [json.loads(x) for x in path.read_text().splitlines()]
        for r in rows:
            if r["item_id"] in ids:
                r["about_city"] = answer
        _write_jsonl(path, rows)


def test_score_uses_only_outlets_still_in_the_panel(news_work):
    """Saint Petersburg's validation sample held two Florida and Virginia papers after they left
    the panel would have been scored with them. Scores count only current panel outlets."""
    _set_about(news_work.work, "all", "lviv", "o2", "no")
    run.step_score(_args("all", cities=["lviv"]))
    before = json.loads((news_work.work / "scores_all.json").read_text())["lviv"]
    assert before["share_about_city"] < 0.9
    _write_panels(news_work.work, {**news_work.all_panel, "lviv": ["o1"]})
    run.step_score(_args("all", cities=["lviv"]))
    after = json.loads((news_work.work / "scores_all.json").read_text())["lviv"]
    assert after["share_about_city"] == 1.0
    assert after["outlets"] == ["o1"]


def test_build_holds_a_city_scored_on_outlets_that_left_the_panel(news_work):
    """A panel change after scoring leaves the city's validation pending: the build keeps no
    score for it, so its news fails the about-city check until it is scored again."""
    _write_panels(news_work.work, {**news_work.all_panel, "lviv": ["o1"]})
    publish.step_build(_args("all"))
    k = _kept(news_work.inputs)
    assert "lviv" not in k["scores"] and "tunis" in k["scores"]
    assert [o["id"] for o in k["panels"]["lviv"]] == ["o1"]
    assert k["counts"]["lviv"] == 26 * 2  # o1 only
    vol = [r for r in publish._read_gz(news_work.inputs / "volume.csv.gz") if r["city"] == "lviv"]
    assert {r["outlet"] for r in vol} == {"o1"}
    audit = [r for r in publish._read_audit() if r["city"] == "lviv"]
    assert {r["outlet"] for r in audit} <= {"o1"}
    run.step_score(_args("all", cities=["lviv"]))
    publish.step_build(_args("all"))
    assert "lviv" in _kept(news_work.inputs)["scores"]


def test_hold_inputs_applies_the_review_to_the_kept_files(news_work):
    """For the committed files, before the Mac can rescore: drop the excluded outlets and the
    changed cities' scores, nothing else."""
    publish.step_build(_args("all"))
    before = _kept(news_work.inputs)
    changed = publish.hold_inputs(news_work.inputs, {"lviv": {"o2.example"}})
    assert changed == ["lviv"]
    k = _kept(news_work.inputs)
    assert [o["id"] for o in k["panels"]["lviv"]] == ["o1"]
    assert "lviv" not in k["scores"]
    assert k["counts"]["lviv"] == 26 * 2 and k["counts"]["tunis"] == before["counts"]["tunis"]
    assert k["scores"]["tunis"] == before["scores"]["tunis"]
    assert k["meta"]["labeling"]["items_labeled"] == sum(k["counts"].values())
    assert publish.hold_inputs(news_work.inputs, {"lviv": {"o2.example"}}) == []  # twice: same


def _disc_ns(host, city, n_city, countries, area="RS66"):
    rows = [
        {"kind": "pair", "host": host, "city": city, "key": "", "month": m, "n_items": n_city // 2}
        for m in _MONTHS
    ]
    rows += [
        {"kind": "any", "host": host, "city": "*", "key": "", "month": m, "n_items": n_city // 2}
        for m in _MONTHS
    ]
    rows += [
        {"kind": "country", "host": host, "city": "", "key": k, "month": "", "n_items": n}
        for k, n in countries.items()
    ]
    rows.append({"kind": "area", "host": "", "city": city, "key": area, "month": "", "n_items": 1})
    return rows


_RULE = {
    "home_city_rank": 1,
    "min_home_share": 0.25,
    "min_items_present": 20,
    "min_months_present_share": 0.5,
    "min_home_country_share": 0.3,
    "min_home_vs_foreign": 0.3,
    "max_outlets": 10,
}


def test_panel_flags_a_namesake_paper_the_country_check_lets_in():
    """tbnweekly.com: 2,979 items GDELT put in Saint Petersburg (Russia), 35% of its places in
    Russia, so the 30% country check passed it. Outside the city it names Russia 77 times and
    the United States 7,342 times."""
    rows = _disc_ns("tbnweekly.com", "saint-petersburg", 2980, {"*": 8754, "RS": 3057, "US": 7342})
    rows += _disc_ns("fontanka.ru", "saint-petersburg", 1000, {"*": 2000, "RS": 1800, "US": 150})
    cands = panels.candidates(rows, months=list(_MONTHS), rule=_RULE)
    by = {c.host: c for c in cands}
    assert by["tbnweekly.com"].home_country_share > 0.3  # the old check passes it
    assert by["tbnweekly.com"].home_vs_foreign < 0.02
    assert by["fontanka.ru"].home_vs_foreign > 5
    chosen = panels.select(cands, rule=_RULE)
    assert panels.unreviewed(chosen, cands, rule=_RULE, review={}) == [
        ("saint-petersburg", "tbnweekly.com")
    ]
    review = {"saint-petersburg": {"tbnweekly.com": {"decision": "exclude", "why": "namesake"}}}
    cands = panels.candidates(rows, months=list(_MONTHS), rule=_RULE, review=review)
    chosen = panels.select(cands, rule=_RULE)
    assert [o["host"] for o in chosen["saint-petersburg"]] == ["fontanka.ru"]
    assert panels.unreviewed(chosen, cands, rule=_RULE, review=review) == []
    keep = {"saint-petersburg": {"tbnweekly.com": {"decision": "keep", "why": "checked"}}}
    cands = panels.candidates(rows, months=list(_MONTHS), rule=_RULE, review=keep)
    chosen = panels.select(cands, rule=_RULE)
    assert panels.unreviewed(chosen, cands, rule=_RULE, review=keep) == []
    assert len(chosen["saint-petersburg"]) == 2


def test_panel_step_stops_on_an_unreviewed_flag(tmp_path, monkeypatch):
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.setattr(run, "WORK", work)
    monkeypatch.setattr(run, "DOCS", tmp_path / "docs")
    monkeypatch.setattr(run, "panel_review", lambda c: {})
    monkeypatch.setattr(run, "window", lambda c: _MONTHS)
    rows = _disc_ns("tbnweekly.com", "saint-petersburg", 2980, {"*": 8754, "RS": 3057, "US": 7342})
    _write_gz(
        work / "discovery.csv.gz",
        ["kind", "host", "city", "key", "month", "n_items"],
        [[r[k] for k in ("kind", "host", "city", "key", "month", "n_items")] for r in rows],
    )
    with pytest.raises(SystemExit, match="tbnweekly.com"):
        run.step_panels(_args("all"))
    assert not (work / "panels.json").exists()


# --- Break pass on the panel review (DECISIONS.md, News, 2026-12-12) --------------------------


def _review_excludes(monkeypatch, city, host):
    monkeypatch.setattr(
        run,
        "panel_review",
        lambda c: {city: {host: {"decision": "exclude", "why": "namesake", "reason": "test"}}},
    )


def test_build_stops_while_the_working_panel_holds_an_outlet_the_review_excludes(
    news_work, monkeypatch
):
    """Steps in the wrong order. The review excludes an outlet and `news build` runs before
    `news prune` has taken it out of the working panel: the build read that panel as current,
    so the outlet went back into the kept files and the city kept the score it earned with it."""
    _review_excludes(monkeypatch, "lviv", "o2.example")
    with pytest.raises(SystemExit, match="news prune"):
        publish.step_build(_args("all"))
    assert not news_work.inputs.exists() or not list(news_work.inputs.iterdir())


def test_score_stops_while_the_working_panel_holds_an_outlet_the_review_excludes(
    news_work, monkeypatch
):
    """The same wrong order one step earlier: a score taken now would count the excluded
    outlet's items, and coding them would be paid for."""
    _review_excludes(monkeypatch, "lviv", "o2.example")
    before = (news_work.work / "scores_all.json").read_text()
    with pytest.raises(SystemExit, match="news prune"):
        run.step_score(_args("all", cities=["lviv"]))
    assert (news_work.work / "scores_all.json").read_text() == before


def test_prune_takes_out_a_hand_picked_outlet_the_review_excludes(tmp_path, monkeypatch):
    """A review decision is made by hand, about one outlet in one city, after the hand list
    was written. Prune kept every hand-picked outlet whatever the review said, so the decision
    did nothing for the cities whose panels are picked by hand."""
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.setattr(run, "WORK", work)
    _review_excludes(monkeypatch, "london", "o2.example")
    panel = [
        {"id": "o1", "host": "o1.example", "selected_by": "hand"},
        {"id": "o2", "host": "o2.example", "selected_by": "hand"},
    ]
    (work / "panels.json").write_text(json.dumps({"london": panel, "lviv": panel}))
    run.step_prune(_args("all"))
    after = json.loads((work / "panels.json").read_text())
    assert [o["id"] for o in after["london"]] == ["o1"]
    assert [o["id"] for o in after["lviv"]] == ["o1", "o2"]  # the decision names one city


def test_build_stops_when_a_carried_test_panel_holds_an_outlet_the_review_excludes(
    news_work, monkeypatch
):
    """The test cities are carried whole from the test run, panel included. A review decision
    against one of their outlets cannot be applied by carrying, so the build says so and writes
    nothing instead of publishing the city on the panel the review turned down."""
    _review_excludes(monkeypatch, "london", "o3.example")
    with pytest.raises(SystemExit, match="london"):
        publish.step_build(_args("all"))
    assert not news_work.inputs.exists() or not list(news_work.inputs.iterdir())


def test_a_hold_stopped_partway_is_finished_by_the_next_run(news_work, monkeypatch):
    """`news hold` rewrote the panel before the scores. Stopped between the two, the next run
    saw a panel with nothing left to take out and did nothing, so the city kept the score it
    earned with the excluded outlet and could publish on it."""
    publish.step_build(_args("all"))
    real = Path.write_text

    def full_disk(self, *args, **kwargs):
        if self.name == "scores.json":
            raise OSError(28, "No space left on device")
        return real(self, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", full_disk)
    with pytest.raises(OSError, match="No space left"):
        publish.hold_inputs(news_work.inputs, {"lviv": {"o2.example"}})
    monkeypatch.setattr(Path, "write_text", real)
    assert publish.hold_inputs(news_work.inputs, {"lviv": {"o2.example"}}) == ["lviv"]
    k = _kept(news_work.inputs)
    assert "lviv" not in k["scores"]
    assert [o["id"] for o in k["panels"]["lviv"]] == ["o1"]


def test_hold_works_without_an_audit_file(news_work):
    """The audit sample is the one kept file a pull may lack. Hold opened it without looking,
    after it had already rewritten the counts and the volume."""
    publish.step_build(_args("all"))
    (news_work.inputs / "audit_sample.csv").unlink()
    assert publish.hold_inputs(news_work.inputs, {"lviv": {"o2.example"}}) == ["lviv"]
    assert "lviv" not in _kept(news_work.inputs)["scores"]


def test_hold_matches_an_outlet_by_its_site_as_the_other_steps_do(news_work):
    """The panel step and prune match a review entry by the outlet's site, so a decision on
    o2.example covers www.o2.example. Hold compared the two as written."""
    publish.step_build(_args("all"))
    panels_path = news_work.inputs / "panels.json"
    kept = json.loads(panels_path.read_text())
    for o in kept["lviv"]:
        if o["id"] == "o2":
            o["host"] = "www.o2.example"
    panels_path.write_text(json.dumps(kept))
    assert publish.hold_inputs(news_work.inputs, {"lviv": {"o2.example"}}) == ["lviv"]


@pytest.mark.parametrize(
    "entry",
    [
        {"decision": "exlude", "why": "namesake", "reason": "typo"},
        {"decision": "Exclude", "why": "namesake", "reason": "capital"},
        {"why": "namesake", "reason": "no decision"},
        None,
        {"decision": "open", "why": "regional", "reason": "not settled"},
    ],
)
def test_a_review_entry_that_is_not_a_decision_stops_every_step_that_reads_it(
    tmp_path, monkeypatch, entry
):
    """Only `exclude` takes an outlet out, and any entry at all counts as reviewed. A misspelt
    decision therefore kept the outlet in and switched its flag off, without a word.

    `open` was a decision until Cayden's rule of 12 December: an outlet stays only if its
    newsroom is confirmed inside the city's metro area, and an unconfirmed one stays out. An
    entry left open kept its outlet in the panel and passed the namesake check as reviewed,
    so it is no longer a decision."""
    f = tmp_path / "review.yml"
    f.write_text(yaml.safe_dump({"outlets": {"lviv": {"o2.example": entry}}}), encoding="utf-8")
    monkeypatch.setattr(run, "PIPELINE", tmp_path)
    with pytest.raises(SystemExit, match="o2.example"):
        run.panel_review({"panel": {"review_file": "review.yml"}})


def _review_file(tmp_path, monkeypatch, text):
    (tmp_path / "review.yml").write_text(text, encoding="utf-8")
    monkeypatch.setattr(run, "PIPELINE", tmp_path)
    return {"panel": {"review_file": "review.yml"}}


def test_two_review_entries_for_one_site_in_one_city_stop_the_step(tmp_path, monkeypatch):
    """Entries are matched by site, so o2.example and www.o2.example are one outlet. With one
    marked exclude and the other keep, whichever came last in the file won."""
    entry = "      decision: {}\n      why: namesake\n      reason: test\n"
    text = (
        "outlets:\n  lviv:\n"
        + "    o2.example:\n"
        + entry.format("exclude")
        + "    www.o2.example:\n"
        + entry.format("keep")
    )
    with pytest.raises(SystemExit, match="o2.example"):
        run.panel_review(_review_file(tmp_path, monkeypatch, text))


@pytest.mark.parametrize(
    "text",
    ["- lviv\n", "outlets:\n  - lviv\n", "outlets:\n  lviv:\n    - o2.example\n", "outlets: yes\n"],
)
def test_a_review_file_of_the_wrong_shape_stops_with_its_name(tmp_path, monkeypatch, text):
    with pytest.raises(SystemExit, match="review.yml"):
        run.panel_review(_review_file(tmp_path, monkeypatch, text))


def test_building_twice_keeps_the_same_files(news_work):
    """Running the build again over its own output changes nothing in what it keeps."""

    def kept_now():
        out = {}
        for p in sorted(news_work.inputs.iterdir()):
            if p.name.endswith(".gz"):
                out[p.name] = _gzip.decompress(p.read_bytes())
            elif p.is_file():
                out[p.name] = p.read_bytes()
        return out

    publish.step_build(_args("all"))
    first = kept_now()
    publish.step_build(_args("all"))
    assert kept_now() == first


def test_a_held_city_scored_again_twice_and_built_twice_stays_the_same(news_work):
    """The whole path a held city takes on the Mac, in order, with each step run twice."""
    _write_panels(news_work.work, {**news_work.all_panel, "lviv": ["o1"]})
    for _ in range(2):
        run.step_score(_args("all", cities=["lviv"]))
    once = (news_work.work / "scores_all.json").read_text()
    run.step_score(_args("all", cities=["lviv"]))
    assert (news_work.work / "scores_all.json").read_text() == once
    for _ in range(2):
        publish.step_build(_args("all"))
    k = _kept(news_work.inputs)
    assert k["scores"]["lviv"]["outlets"] == ["o1"]
    assert [o["id"] for o in k["panels"]["lviv"]] == ["o1"]


def test_hold_lists_a_city_with_no_outlet_left_as_the_build_would(news_work):
    """Valencia and Alexandria lost every outlet on review. The build lists a city as labeled
    only while it has counts; hold left such a city listed with no rows behind it, which the
    data build has to read as a pull that is not whole."""
    publish.step_build(_args("all"))
    both = {"lviv": {"o1.example", "o2.example"}}
    assert publish.hold_inputs(news_work.inputs, both) == ["lviv"]
    held = _kept(news_work.inputs)
    assert held["panels"]["lviv"] == [] and "lviv" not in held["counts"]
    assert "lviv" not in held["meta"]["cities_labeled"]
    assert "tunis" in held["meta"]["cities_labeled"]
    # Files an earlier hold left with the city still listed are put right by the next run.
    meta_path = news_work.inputs / "meta.json"
    meta = json.loads(meta_path.read_text())
    meta["cities_labeled"] = sorted([*meta["cities_labeled"], "lviv"])
    meta_path.write_text(json.dumps(meta))
    assert publish.hold_inputs(news_work.inputs, both) == []
    assert "lviv" not in _kept(news_work.inputs)["meta"]["cities_labeled"]
    # And it is the list the build writes for the same panel.
    _write_panels(news_work.work, {**news_work.all_panel, "lviv": []})
    publish.step_build(_args("all"))
    assert _kept(news_work.inputs)["meta"]["cities_labeled"] == held["meta"]["cities_labeled"]


def test_score_groups_the_sample_by_the_pruned_pool_languages(news_work):
    """A prune can take a language out of a city's pool after the draw (Madrid lost its
    English outlets on 2026-12-12). The sample's stored group then has no pool to weight
    against; its items fold into the group their language has in the pool now, instead of
    crashing the run."""
    path = news_work.work / "scores_all.json"
    before = json.loads(path.read_text())
    cands_path = news_work.work / "validation_candidates_all.json"
    cands = json.loads(cands_path.read_text())
    moved = 0
    for x in cands:
        if x["city"] == "lviv" and moved < 5:
            x["lang_group"] = "eng-gone"  # a group the pool no longer has
            moved += 1
    cands_path.write_text(json.dumps(cands))
    run.step_score(_args("all"))
    after = json.loads(path.read_text())
    assert "eng-gone" not in after["lviv"]["by_language"]
    assert after == before


# -- break pass on the score fix: language groups after the draw ------------------------------
_BY_LANGUAGE = {
    ("o1", "spa"): 30,
    ("o2", "spa"): 25,
    ("o2", "eng"): 3,
    ("o3", "eng"): 40,
    ("o1", "cat"): 2,
}


def _language_pull(tmp_path, monkeypatch, per_month, *, drawn_on, panel, unlabeled=()):
    """One city's all-cities pull in several languages, with 40 items as a language's minimum.
    ``per_month``: (outlet, language) -> items a month. The candidates are drawn the way
    ``news draw`` draws them, from the outlets in ``drawn_on``; the working panel is
    ``panel``. Items in a language listed in ``unlabeled`` have no label, so they are not
    among the labeled items. Returns the working folder."""
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.setattr(run, "WORK", work)
    real = run.cfg()
    small = {**real, "validation": {**real["validation"], "min_language_items": 40}}
    monkeypatch.setattr(run, "cfg", lambda: small)
    sample, labels, items = [], [], []
    for (o, lang), per in per_month.items():
        for m in _MONTHS:
            for k in range(per):
                akey = f"{o}.example/lviv-{lang}-{m}-{k}"
                url = f"https://{o}.example/news/lviv-{lang}-story-{m}-{k}-about-things"
                it = {
                    "item_id": _item_id(f"lviv|{akey}"),
                    "city": "lviv",
                    "city_name": "Lviv",
                    "outlet": o,
                    "outlet_name": o.upper(),
                    "month": m,
                    "url": url,
                    "lang": lang,
                    "category": LABELS[(k + len(m)) % len(LABELS)],
                }
                items.append(it)
                sample.append(["lviv", o, akey, m, f"{m}-15", url, lang, ""])
                if lang not in unlabeled:
                    labels.append(
                        {
                            "item_id": it["item_id"],
                            "category": it["category"],
                            "tone": "neutral",
                            "model_version": "l-1",
                        }
                    )
    then = [it for it in items if it["outlet"] in drawn_on]
    groups = validation.language_groups(then, 40)
    cands = []
    for group in sorted(set(groups.values())):
        pool = [it for it in then if groups[it["lang"]] == group]
        for c in validation.draw(pool, total=60, floor=2, oversample=3, seed=7):
            cands.append({**c, "lang_group": group})
    _write_gz(
        work / "sample_all.csv.gz",
        ["city", "outlet", "akey", "month", "pdate", "url", "lang", "themes40"],
        sample,
    )
    _write_jsonl(work / "labels_all.jsonl", labels)
    (work / "validation_candidates_all.json").write_text(json.dumps(cands), encoding="utf-8")
    _write_jsonl(
        work / "pages_all.jsonl",
        [
            {"item_id": c["item_id"], "title": "A readable title", "summary": "", "opening": "x"}
            for c in cands
        ],
    )
    for role in ("coder_a", "coder_b", "coder_c"):
        _write_jsonl(
            work / f"coder_{role}_all.jsonl",
            [
                {"item_id": c["item_id"], "category": c["category"], "about_city": "yes"}
                for c in cands
            ],
        )
    _write_panels(work, {"lviv": sorted(panel)})
    return work


def test_score_counts_a_pruned_language_in_the_small_group_with_every_row_kept(
    tmp_path, monkeypatch
):
    """Madrid as it was on 2026-12-12: the English outlet left the panel, a few English items
    of a Spanish outlet stay, under a language's minimum. Their sample rows are scored in the
    small-language group, which does not decide, and no sample row is lost."""
    work = _language_pull(
        tmp_path, monkeypatch, _BY_LANGUAGE, drawn_on={"o1", "o2", "o3"}, panel={"o1", "o2"}
    )
    run.step_score(_args("all"))
    got = json.loads((work / "scores_all.json").read_text())["lviv"]
    sample = run._validation_sample("all")
    small = [x for x in sample if x["lang"] != "spa"]
    assert {x["lang_group"] for x in small} == {"eng", validation.OTHER_LANGUAGE}  # as drawn
    assert set(got["by_language"]) == {"spa", validation.OTHER_LANGUAGE}
    other = got["by_language"][validation.OTHER_LANGUAGE]
    assert other["n_items"] == len(small) and other["pool_items"] == 10
    assert not other["decides"] and got["by_language"]["spa"]["decides"]
    assert sum(g["n_items"] for g in got["by_language"].values()) == len(sample)


def test_a_language_that_grew_into_its_own_group_decides_on_the_rows_it_has(tmp_path, monkeypatch):
    """The other way round: a language drawn in the small group has enough labeled items now
    to be its own group. It decides, and an issue it has no sample row for does not pass, so
    the city cannot publish on a language nobody sampled."""
    work = _language_pull(
        tmp_path,
        monkeypatch,
        {k: n for k, n in _BY_LANGUAGE.items() if k[1] != "cat"},
        drawn_on={"o1", "o2"},
        panel={"o1", "o2", "o3"},
    )
    run.step_score(_args("all"))
    got = json.loads((work / "scores_all.json").read_text())["lviv"]
    eng = [x for x in run._validation_sample("all") if x["lang"] == "eng"]
    assert got["by_language"]["eng"]["decides"] and got["by_language"]["eng"]["n_items"] == len(eng)
    seen = {x["category"] for x in eng}
    assert seen and all(not ok for k, ok in got["decision"].items() if k not in seen)


@pytest.mark.parametrize("small_language", [True, False])
def test_score_leaves_out_a_city_whose_sample_is_not_among_the_labeled_items(
    tmp_path, monkeypatch, capsys, small_language
):
    """Sample rows whose items are not among the labeled items have no pool to be weighted
    against. With a small-language group in the pool they were scored in it (10 rows against
    4 labeled items); without one the run divided by zero. The city is left out and named;
    named with --cities, the run stops."""
    per_month = {k: n for k, n in _BY_LANGUAGE.items() if small_language or k[1] != "cat"}
    work = _language_pull(
        tmp_path,
        monkeypatch,
        per_month,
        drawn_on={"o1", "o2", "o3"},
        panel={"o1", "o2"},
        unlabeled={"eng"},
    )
    run.step_score(_args("all"))
    assert "lviv" not in json.loads((work / "scores_all.json").read_text())
    assert "lviv (6 items)" in capsys.readouterr().out
    with pytest.raises(SystemExit, match="not among the labeled items: lviv"):
        run.step_score(_args("all", ["lviv"]))


@pytest.mark.parametrize("small_group_rows", [320, 300])
def test_validation_headline_figures_come_from_a_language_group_that_decides(small_group_rows):
    """The small-language group can hold the most sample rows once a pruned language's rows
    are counted in it (Riga's has 287 against 301). It does not decide, so the file's headline
    figures are not its figures."""
    cv = _city_val()
    spa = {**cv["by_language"]["eng"], "decides": True}
    other = {**spa, "n_items": small_group_rows, "overall_kappa": 0.2, "decides": False}
    cv["by_language"] = {validation.OTHER_LANGUAGE: other, "spa": spa}
    val = B.build_validation(
        city_id="madrid",
        contract_version="1.6",
        threshold=0.61,
        city_val=cv,
        coders=[{"role": "coder_a", "model": "m", "model_details": None, "reads": "r"}],
        sample_rows=[{"outlet": "a", "period": "2020", "not_about_city": False}],
        sections=None,
        audit=None,
        issues=[i["id"] for i in config.issues() if "news" in i["voices"]],
    )
    assert val["overall"]["kappa"] == 0.8 and "(spa)" in val["note"]
    # The note says so only when a group that does not decide is the larger one.
    assert ("among the languages that decide" in val["note"]) == (small_group_rows > 300)
    assert val["sample"]["by_language"] == {validation.OTHER_LANGUAGE: small_group_rows, "spa": 300}


def test_area_name_says_how_many_outlets_rarely_cover_the_issues():
    # Two of five outlets carry almost only stories outside the nine issues (audit F3).
    counts = {
        ("a", "2025-01"): {"safety": 50, "not_civic": 50},
        ("b", "2025-01"): {"economy": 80, "culture": 20},
        ("c", "2025-01"): {"transport": 60, "community": 40},
        ("d", "2025-01"): {"culture": 95, "health": 5},
        ("e", "2025-01"): {"not_civic": 97, "technology": 2, "housing": 1},
    }
    panel = [{"id": o, "name": o} for o in "abcde"]
    issue_ids = [i["id"] for i in config.issues()]
    assert (
        B.panel_area_name(panel, counts, issue_ids)
        == "5 local outlets, 2 of which rarely cover any of the nine issues"
    )
    plain = {k: v for k, v in counts.items() if k[0] in "abc"}
    assert B.panel_area_name(panel[:3], plain, issue_ids) == "3 local outlets: a, b and c"
    assert B.panel_area_name(panel, {}, issue_ids) == "5 local outlets"
    one = {**plain, ("d", "2025-01"): {"culture": 95, "health": 5}}
    assert B.panel_area_name(panel[:4], one, issue_ids) == (
        "4 local outlets: a, b, c and d, 1 of which rarely covers any of the nine issues"
    )


def test_committed_area_names_follow_from_the_kept_counts():
    """Every committed news file names its panel as the kept counts say, worked out here a second
    way. No figure is typed in: a refresh that changes a city's counts changes its name with
    them, and this still holds. (It read Melbourne's "14 ... 7" as typed before the break pass.)"""
    import re  # noqa: PLC0415

    root = Path(__file__).resolve().parents[2]
    issue_ids = {i["id"] for i in config.issues() if "news" in i["voices"]}
    totals: dict[tuple[str, str], Counter] = {}
    kept = root / "pipeline" / "inputs" / "news" / "counts.csv.gz"
    with _gzip.open(kept, "rt", encoding="utf-8") as fh:
        for r in _csv.DictReader(fh):
            totals.setdefault((r["city"], r["outlet"]), Counter())[r["category"]] += int(r["n"])
    files = sorted((root / "data" / "news").glob("*.json"))
    assert files
    for path in files:
        doc = json.loads(path.read_text())
        poor = 0
        for o in doc["panel"]["outlets"]:
            c = totals.get((path.stem, o["id"]), Counter())
            total = sum(c.values())
            outside = sum(n for label, n in c.items() if label not in issue_ids)
            poor += bool(total) and outside / total >= B.ISSUE_POOR_SHARE
        name = doc["area"]["name"]
        said = re.search(r", (\d+) of which rarely covers? any of the (\w+) issues$", name)
        assert (int(said.group(1)) if said else 0) == poor, path.stem
        assert name.startswith(f"{len(doc['panel']['outlets'])} local outlets"), path.stem


# -- break pass on the panel's name ------------------------------------------------------------
def test_area_name_counts_the_issues_it_is_given():
    """The number of issues in the name is worked out from the issues the build tracks for news,
    not typed: with eight issues it says eight."""
    counts = {
        ("a", "2025-01"): {"safety": 50, "not_civic": 50},
        ("b", "2025-01"): {"culture": 95, "health": 5},
    }
    panel = [{"id": o, "name": o} for o in "abcde"]
    eight = [i["id"] for i in config.issues()][:8]
    assert B.panel_area_name(panel, counts, eight) == (
        "5 local outlets, 1 of which rarely covers any of the eight issues"
    )


def test_area_name_says_nothing_about_issues_when_it_is_given_none():
    """With no issue to compare against, every outlet's stories are outside the issues. The
    name then stays the plain one instead of ending "any of the no issues"."""
    counts = {
        ("a", "2025-01"): {"safety": 50, "not_civic": 50},
        ("b", "2025-01"): {"culture": 95, "health": 5},
    }
    panel = [{"id": o, "name": o} for o in "abcde"]
    assert B.panel_area_name(panel, counts, []) == "5 local outlets"
