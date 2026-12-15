"""The alignment and gaps files, built for made-up cities where the answers are known."""

import copy
import math

import numpy as np
import pytest

from och_pipeline import config, contract, gates
from och_pipeline.alignment import build as B
from och_pipeline.alignment import core, rules
from och_pipeline.alignment import made_up as MU
from och_pipeline.periods import month_index, month_text

ISSUES = config.issues()
OFFICIAL_ISSUES = [i["id"] for i in ISSUES if "official" in i["voices"]]
START = month_index("2004-01")
MONTHS = 274  # January 2004 to October 2026, the span of a search series


def months(n=MONTHS, first=START):
    return [month_text(first + i) for i in range(n)]


def official_doc(city, issue, level, freq="M", published=True, short_title=None, breaks=()):
    off = MU.official_from_level(level, freq, START)
    return {
        "city": city,
        "issue": issue,
        "published": published,
        "indicator": {
            "id": f"{city}_{issue}_main",
            "name": f"Made-up {issue} indicator",
            "short_title": short_title or f"Made-up {issue}",
            "unit": "index",
            "frequency": freq,
            "window_months": off.window,
        },
        "source": {"publisher": "Made-up Statistics Office"},
        "yearly_change": [
            {"month": month_text(int(e)), "value": float(v), "break": month_text(int(e)) in breaks}
            for e, v in zip(off.ends, off.change, strict=True)
        ],
        "backup": None,
    }


def to_share(x):
    """Squash a made-up level into a share between 0 and 1."""
    z = (x - x.mean()) / x.std()
    return 0.2 + 0.03 * z


def news_doc(city, shares, rates, published=()):
    cats = {}
    for i in ISSUES:
        k = i["id"]
        s = shares[k]
        cats[k] = {
            "published": k in published,
            "share": [float(v) for v in s],
            "rate_per_outlet": [float(v) for v in rates[k]],
            "log_ratio": [float(np.log(v / (1 - v))) for v in s],
        }
    return {"city": city, "months": months(len(next(iter(shares.values())))), "categories": cats}


def search_doc(city, shares, published=(), index=None):
    cats = {}
    for i in ISSUES:
        k = i["id"]
        cats[k] = {
            "published": k in published,
            "share": [float(v) for v in shares[k]],
            "ratio_to_reference": [
                float(v / shares["economy"][j]) for j, v in enumerate(shares[k])
            ],
        }
        if index is not None:
            cats[k]["index"] = [float(v) for v in index[k]]
    return {"city": city, "months": months(len(next(iter(shares.values())))), "categories": cats}


def thresholds(**gaps):
    th = copy.deepcopy(rules.thresholds())
    B.gap_rule(th).update({"max_draws": 20000, **gaps})
    return th


# The planted gap: from month 130 (November 2014) the official level climbs and attention
# falls for three years, each by six times its usual yearly swing per year. It is very large
# on purpose. These tests are about what the build writes once a gap is confirmed. How often
# the rule confirms a gap of a given size is in v3/docs/alignment/calibration.md, and the
# test of the smaller gap below shows the rule's strictness on one case.
GAP_FROM, GAP_MONTHS, GAP_DEPTH = 130, 36, 6.0


def make_world(seed=2026, gap_depth=GAP_DEPTH):
    """Two made-up cities.

    alpha: news and search. Safety has a planted three-year gap in news. Economy news follows
    the official series closely. Housing is yearly. Health has a break. The rest are unrelated.
    beta: news only, Economy follows the official series weakly, and Education is hidden.
    """
    rng = np.random.default_rng(seed)
    docs = {}
    truth = {}
    for city in ("alpha", "beta"):
        shares, rates, levels = {}, {}, {}
        for issue in [i["id"] for i in ISSUES]:
            lo = MU.ar1(MONTHS, 0.9, rng)
            la = MU.ar1(MONTHS, 0.9, rng)
            if issue == "economy":
                rho = 0.9 if city == "alpha" else 0.35
                scale = np.nanstd(core.yearly_change(la)) / np.nanstd(core.yearly_change(lo))
                la = rho / np.sqrt(1 - rho**2) * scale * lo + la
            if issue == "safety" and city == "alpha":
                climb = np.zeros(MONTHS)
                stop = GAP_FROM + GAP_MONTHS
                climb[GAP_FROM:stop] = np.arange(1, GAP_MONTHS + 1) / 12.0
                climb[stop:] = GAP_MONTHS / 12.0
                lo = lo + gap_depth * climb * np.nanstd(core.yearly_change(lo))
                la = la - gap_depth * climb * np.nanstd(core.yearly_change(la))
            levels[issue] = lo
            shares[issue] = to_share(la)
            rates[issue] = 50 * (1 + 0.1 * (la - la.mean()) / la.std()) + rng.normal(0, 0.3, MONTHS)
        for issue in OFFICIAL_ISSUES:
            docs[f"official/{city}/{issue}.json"] = official_doc(
                city,
                issue,
                levels[issue],
                freq="A" if issue == "housing" else "Q" if issue == "transport" else "M",
                published=not (city == "beta" and issue == "education"),
                short_title="Unemployment rate" if issue == "economy" else None,
                breaks=("2015-06", "2015-07") if issue == "health" else (),
            )
        pub = [i["id"] for i in ISSUES if i["id"] != "environment"]
        docs[f"news/{city}.json"] = news_doc(city, shares, rates, published=pub)
        if city == "alpha":
            sshare = {k: to_share(MU.ar1(MONTHS, 0.9, rng)) for k in shares}
            docs[f"search/{city}.json"] = search_doc(city, sshare, published=pub)
        truth[city] = {"levels": levels, "shares": shares, "rates": rates}
    # A third city with official data only gets no alignment or gaps.
    docs["official/gamma/economy.json"] = official_doc("gamma", "economy", MU.ar1(MONTHS, 0.9, rng))
    out = B.build(
        docs, ["alpha", "beta", "gamma"], ISSUES, gates.thresholds(), contract.VERSION, thresholds()
    )
    return {"docs": docs, "out": out, "truth": truth}


@pytest.fixture(scope="module")
def world():
    return make_world()


def test_files_made_and_they_match_the_contract(world):
    out = world["out"]
    assert sorted(out) == ["alignment.json", "gaps/alpha.json", "gaps/beta.json"]
    for rel, doc in out.items():
        doc = {**doc, "provenance": {"basis": "pipeline", "note": "made up", "inputs": []}}
        assert contract._schema_problems(rel, doc, contract.kind_of(rel)) == []
    a = out["alignment.json"]
    assert set(a["cities"]) == {"alpha", "beta"}
    assert a["method"]["thresholds_sha256"] == rules.thresholds_sha256()
    assert out["gaps/alpha.json"]["method"]["thresholds_committed"] is True
    assert out["gaps/alpha.json"]["status"] == "final"


def test_pairings(world):
    alpha = world["out"]["alignment.json"]["cities"]["alpha"]
    assert set(alpha["economy"]) == {"news", "search", "news_search"}
    # Governance has no official series, so only news with search.
    assert set(alpha["governance"]) == {"news_search"}
    assert alpha["governance"]["news_search"]["indicator"] is None
    beta = world["out"]["alignment.json"]["cities"]["beta"]
    assert set(beta["economy"]) == {"news"} and "governance" not in beta


def test_a_pair_is_published_only_when_both_voices_are_and_the_gate_passes(world):
    c = world["out"]["alignment.json"]["cities"]
    assert c["alpha"]["economy"]["news"]["published"] is True
    assert c["alpha"]["environment"]["news"]["published"] is False  # the news issue is hidden
    assert c["beta"]["education"]["news"]["published"] is False  # the official series is
    assert c["alpha"]["environment"]["news"]["r"] is not None  # computed all the same


def test_known_links_get_the_right_band(world):
    c = world["out"]["alignment.json"]["cities"]
    strong = c["alpha"]["economy"]["news"]
    assert strong["r"] > 0.8 and strong["band"] == "high" and strong["r_ci_low"] >= 0.5
    assert strong["single_form"] is False and set(strong["forms"]) == {
        "share",
        "rate_per_outlet",
        "log_ratio",
    }
    assert strong["reliability_class"] == "high"
    weak = c["beta"]["economy"]["news"]
    assert weak["band"] in ("middle", "unclear", "low") and weak["r"] < strong["r"]
    # Unrelated pairs: none is called high, and nearly all intervals hold zero.
    unrelated = [
        e
        for city in c.values()
        for issue, cell in city.items()
        for k, e in cell.items()
        if issue not in ("economy", "safety") and e["r"] is not None
    ]
    assert len(unrelated) >= 20
    assert not any(e["band"] == "high" for e in unrelated)
    assert sum(e["r_ci_low"] <= 0 <= e["r_ci_high"] for e in unrelated) >= len(unrelated) - 3


def test_frequencies_and_the_gate(world):
    c = world["out"]["alignment.json"]["cities"]["alpha"]
    yearly, quarterly, monthly = c["housing"]["news"], c["transport"]["news"], c["economy"]["news"]
    assert (yearly["frequency"], quarterly["frequency"], monthly["frequency"]) == ("A", "Q", "M")
    assert yearly["n"] == 21 and quarterly["n"] == 87 and monthly["n"] == 262
    assert yearly["gate"]["passes"] and yearly["r"] is not None
    assert yearly["n_eff_years"] == 21.0 and monthly["n_eff_years"] == 21.8
    assert yearly["n_eff"] <= yearly["n"]


def test_too_few_periods_gives_no_figure():
    rng = np.random.default_rng(5)
    n = 83  # seven years of news: six yearly periods
    lo = MU.ar1(MONTHS, 0.9, rng)
    shares = {i["id"]: to_share(MU.ar1(n, 0.9, rng)) for i in ISSUES}
    docs = {
        "official/short/housing.json": official_doc("short", "housing", lo, freq="A"),
        "news/short.json": {
            **news_doc("short", shares, shares, published=["housing"]),
            "months": months(n, month_index("2020-01")),
        },
    }
    out = B.build(docs, ["short"], ISSUES, gates.thresholds(), contract.VERSION, thresholds())
    e = out["alignment.json"]["cities"]["short"]["housing"]["news"]
    assert e["n"] == 6 and not e["gate"]["passes"] and e["excluded"] == "too few matched periods"
    assert e["r"] is None and e["band"] is None and e["published"] is False
    failed = [k["id"] for k in e["gate"]["checks"] if not k["passes"]]
    assert failed == ["matched_periods"]  # 72 months is enough, six periods is not
    rows = out["gaps/short.json"]["tests"]
    assert [(r["issue"], r["tested"]) for r in rows] == [("housing", False)]
    assert rows[0]["why_not"] == "Not computed: too few matched periods."
    assert out["gaps/short.json"]["gaps"] == []


def test_break_periods_are_left_out(world):
    e = world["out"]["alignment.json"]["cities"]["alpha"]["health"]["news"]
    assert e["n"] == 262 - 2


def test_the_planted_gap_is_flagged_and_nothing_else(world):
    out = world["out"]
    gaps = out["gaps/alpha.json"]["gaps"]
    assert {(g["issue"], g["voice"]) for g in gaps} == {("safety", "news")}
    g = max(gaps, key=lambda g: g["months"])
    # Planted from November 2014 for 36 months. The yearly change stays apart for a year
    # after the levels stop moving, and the 12-month average trails it by up to a year more.
    assert "2014-05" <= g["start"] <= "2015-06" and "2017-06" <= g["end"] <= "2019-12"
    assert g["official_direction"] == "worsening" and g["attention_direction"] == "falling"
    assert g["months"] >= 24 and g["size"] >= 0.5 and g["published"] is True
    assert out["gaps/beta.json"]["gaps"] == []
    test = next(
        t for t in out["gaps/alpha.json"]["tests"] if (t["issue"], t["voice"]) == ("safety", "news")
    )
    fdr = B.gap_rule(rules.thresholds())["fdr"]
    assert test["flagged"] and test["p_adjusted"] <= fdr
    assert test["forms"] == ["share", "rate_per_outlet"]
    assert any(r["start"] == g["start"] for r in test["runs"])
    m = out["gaps/alpha.json"]["method"]
    assert m["pairs_flagged"] == 1 and m["pairs_tested"] == 16  # every news pair, both cities
    assert (m["version"], m["smooth_months"], m["fdr"]) == (2, 12, fdr)
    entry = out["alignment.json"]["cities"]["alpha"]["safety"]["news"]
    assert entry["gap_test"]["flagged"] is True


def test_a_smaller_planted_gap_is_placed_but_not_confirmed():
    """The rule is strict: the same gap at four times the usual swing does not get through.

    The run is found where it was planted and its p is the smallest of the 16 pairs, but it
    does not survive the false-discovery step, so the gaps list stays empty. An empty list
    means nothing could be confirmed. It does not mean nothing is there.
    """
    out = make_world(gap_depth=4.0)["out"]
    rows = {
        (c, t["issue"]): t
        for c in ("alpha", "beta")
        for t in out[f"gaps/{c}.json"]["tests"]
        if t["tested"]
    }
    planted = rows[("alpha", "safety")]
    top = max(planted["runs"], key=lambda r: r["score"])
    assert "2014-05" <= top["start"] <= "2015-06" and "2017-06" <= top["end"] <= "2019-12"
    assert top["months"] >= 24
    assert planted["p"] == min(t["p"] for t in rows.values()) and planted["p"] < 0.01
    assert not planted["flagged"] and planted["p_adjusted"] > B.gap_rule(rules.thresholds())["fdr"]
    assert out["gaps/alpha.json"]["gaps"] == [] and out["gaps/beta.json"]["gaps"] == []
    assert out["gaps/alpha.json"]["method"]["pairs_flagged"] == 0


def test_search_has_no_second_form_yet_so_it_is_not_tested(world):
    out = world["out"]
    e = out["alignment.json"]["cities"]["alpha"]["economy"]["search"]
    assert e["single_form"] is True and e["gap_test"]["tested"] is False
    assert "index" in e["gap_test"]["why_not"]
    assert set(e["forms"]) == {"share", "ratio_to_reference", "log_ratio"} - {"ratio_to_reference"}
    rows = [t for t in out["gaps/alpha.json"]["tests"] if t["voice"] == "search"]
    assert len(rows) == 8 and not any(t["tested"] for t in rows)


def test_search_is_tested_once_its_files_carry_an_index(world):
    """The slot search plugs into: add `index` to each category and the same code tests it."""
    docs = dict(world["docs"])
    old = docs["search/alpha.json"]
    rng = np.random.default_rng(9)
    index = {
        k: 40 + 400 * (np.array(c["share"]) - 0.2) + rng.normal(0, 0.5, MONTHS)
        for k, c in old["categories"].items()
    }
    shares = {k: np.array(c["share"]) for k, c in old["categories"].items()}
    docs["search/alpha.json"] = search_doc(
        "alpha",
        shares,
        published=[k for k, c in old["categories"].items() if c["published"]],
        index=index,
    )
    out = B.build(docs, ["alpha"], ISSUES, gates.thresholds(), contract.VERSION, thresholds())
    e = out["alignment.json"]["cities"]["alpha"]["economy"]["search"]
    assert e["single_form"] is False and e["gap_test"]["tested"] is True
    assert e["gap_test"]["forms"] == ["share", "index"]
    assert out["gaps/alpha.json"]["method"]["pairs_tested"] == 16


def test_two_forms_are_not_enough_when_the_official_figure_comes_every_other_month(world):
    """The gap rule reads 12-month averages and needs nine of each twelve months. A figure
    published every other month has six, so no gap can be looked for, and the reason given is
    that one and not a missing second form. Ten cities' Cost of Living pairs are this case."""
    docs = dict(world["docs"])
    old = docs["search/alpha.json"]
    rng = np.random.default_rng(9)
    index = {
        k: 40 + 400 * (np.array(c["share"]) - 0.2) + rng.normal(0, 0.5, MONTHS)
        for k, c in old["categories"].items()
    }
    shares = {k: np.array(c["share"]) for k, c in old["categories"].items()}
    docs["search/alpha.json"] = search_doc(
        "alpha",
        shares,
        published=[k for k, c in old["categories"].items() if c["published"]],
        index=index,
    )
    sparse = copy.deepcopy(docs["official/alpha/economy.json"])
    sparse["yearly_change"] = sparse["yearly_change"][::2]
    docs["official/alpha/economy.json"] = sparse
    out = B.build(docs, ["alpha"], ISSUES, gates.thresholds(), contract.VERSION, thresholds())
    e = out["alignment.json"]["cities"]["alpha"]["economy"]["search"]
    assert e["excluded"] is None and e["single_form"] is False and "index" in e["forms"]
    g = e["gap_test"]
    assert g["tested"] is False and g["flagged"] is False and g["p"] is None
    assert "second form" not in g["why_not"]
    assert g["why_not"] == (
        "The gap rule reads 12-month averages, and this official figure has too few months "
        "in each to make one."
    )
    row = next(
        t
        for t in out["gaps/alpha.json"]["tests"]
        if (t["issue"], t["voice"]) == ("economy", "search")
    )
    assert row["tested"] is False and row["why_not"] == g["why_not"]
    # The news pair on the same figure is the same case, and says the same.
    n = out["alignment.json"]["cities"]["alpha"]["economy"]["news"]
    assert n["single_form"] is False and n["gap_test"]["tested"] is False
    assert n["gap_test"]["why_not"] == g["why_not"]
    # Every other pair of the city is tested as before: 16 with a monthly figure, now 14.
    assert out["alignment.json"]["cities"]["alpha"]["safety"]["search"]["gap_test"]["tested"]
    assert out["gaps/alpha.json"]["method"]["pairs_tested"] == 14
    for rel, doc in out.items():
        assert contract._schema_problems(rel, doc, contract.kind_of(rel)) == []


def _with_index(docs, change=None):
    """The made-up city with an index for every search set; ``change`` edits them first."""
    docs = dict(docs)
    old = docs["search/alpha.json"]
    rng = np.random.default_rng(9)
    index = {
        k: 40 + 400 * (np.array(c["share"]) - 0.2) + rng.normal(0, 0.5, MONTHS)
        for k, c in old["categories"].items()
    }
    if change:
        change(index)
    shares = {k: np.array(c["share"]) for k, c in old["categories"].items()}
    doc = search_doc(
        "alpha",
        shares,
        published=[k for k, c in old["categories"].items() if c["published"]],
        index=index,
    )
    for c in doc["categories"].values():
        c["index"] = [None if math.isnan(v) else v for v in c["index"]]
    docs["search/alpha.json"] = doc
    return docs


def _built(docs):
    out = B.build(docs, ["alpha"], ISSUES, gates.thresholds(), contract.VERSION, thresholds())
    for rel, doc in out.items():
        assert contract._schema_problems(rel, doc, contract.kind_of(rel)) == []
    return out


def test_an_index_that_never_moves_is_not_called_a_missing_second_form(world):
    """A set's index that stands still over every period the official figure has cannot check
    the share, so the pair is read on the share alone. The file does carry the second form,
    though, and the reason no gap was looked for has to be the true one."""

    def still(index):
        v = np.full(MONTHS, 40.0)
        v[:3] = [40, 55, 41]  # it moves only before the official figure begins
        index["economy"] = v

    docs = _with_index(world["docs"], still)
    late = copy.deepcopy(docs["official/alpha/economy.json"])
    late["yearly_change"] = late["yearly_change"][30:]
    docs["official/alpha/economy.json"] = late
    out = _built(docs)
    e = out["alignment.json"]["cities"]["alpha"]["economy"]["search"]
    assert e["excluded"] is None and e["single_form"] is True
    assert "index" in docs["search/alpha.json"]["categories"]["economy"]
    g = e["gap_test"]
    assert g["tested"] is False
    assert "no second form" not in g["why_not"]
    assert g["why_not"] == "One of the series does not move over the periods the gap rule reads."
    # A set with no index at all still says that it has none.
    plain = B.build(
        world["docs"], ["alpha"], ISSUES, gates.thresholds(), contract.VERSION, thresholds()
    )
    p = plain["alignment.json"]["cities"]["alpha"]["economy"]["search"]
    assert p["single_form"] is True
    assert p["gap_test"]["why_not"] == (
        "This series has no second form (index), and a gap must show in two."
    )


def test_two_forms_with_too_few_periods_to_average_say_so(world):
    """The index is there in eight months of each year. Month by month the pair has plenty of
    periods; the gap rule's 12-month averages need nine months of twelve and have none."""

    def eight(index):
        v = index["economy"].copy()
        v[np.arange(MONTHS) % 12 >= 8] = np.nan
        index["economy"] = v

    out = _built(_with_index(world["docs"], eight))
    e = out["alignment.json"]["cities"]["alpha"]["economy"]["search"]
    assert e["excluded"] is None and e["single_form"] is False
    g = e["gap_test"]
    assert g["tested"] is False and g["flagged"] is False
    assert g["why_not"] == (
        "Fewer than four periods of this pair have every figure the gap rule reads."
    )


def test_ranks_need_the_same_indicator_and_separate_intervals(world):
    c = world["out"]["alignment.json"]["cities"]
    a, b = c["alpha"]["economy"]["news"], c["beta"]["economy"]["news"]
    assert a["rank"]["among"]["indicator"] == "Unemployment rate" and a["rank"]["of"] == 2
    if a["r_ci_low"] > b["r_ci_high"]:
        assert (a["rank"]["position"], b["rank"]["position"]) == (1, 2)
    else:
        assert a["rank"]["position"] is None and b["rank"]["position"] is None
    # Other issues use a different made-up indicator in each city, so there is no rank.
    assert c["alpha"]["health"]["news"]["rank"] is None


def test_a_city_gets_its_own_figure(world):
    level = world["out"]["alignment.json"]["city_level"]
    news = level["alpha"]["news"]
    assert news["published"] and news["n_pairs"] == 7 and "environment" not in news["issues"]
    assert news["r_ci_low"] < news["r_mean"] < news["r_ci_high"]
    pairs = world["out"]["alignment.json"]["cities"]["alpha"]
    mean_z = np.mean([np.arctanh(pairs[i]["news"]["r"]) for i in news["issues"]])
    assert abs(np.tanh(mean_z) - news["r_mean"]) < 1e-3
    assert level["alpha"]["search"]["band"] in ("low", "unclear", "middle")


def test_same_inputs_same_files_and_a_new_city_leaves_the_others_alone(world):
    docs = world["docs"]
    again = B.build(
        docs, ["alpha", "beta", "gamma"], ISSUES, gates.thresholds(), contract.VERSION, thresholds()
    )
    assert again == world["out"]
    alone = B.build(
        {k: v for k, v in docs.items() if "/beta" not in k},
        ["alpha"],
        ISSUES,
        gates.thresholds(),
        contract.VERSION,
        thresholds(),
    )
    a, b = (
        alone["alignment.json"]["cities"]["alpha"],
        world["out"]["alignment.json"]["cities"]["alpha"],
    )
    for issue in a:
        for pairing in a[issue]:
            for key in ("r", "r_ci_low", "r_ci_high", "p", "band", "reliability", "n"):
                assert a[issue][pairing][key] == b[issue][pairing][key]


# ------------------------------------------------------------------ observations (2026-12-09)
def test_observations_describe_where_the_drawn_lines_parted(world):
    """Every pair that passed its gate gets its stretches listed, as a description.

    The planted stretch is listed for the pair the test confirmed, and marked confirmed. A
    listed stretch elsewhere is not marked confirmed, because only the gap test can say so.
    """
    out = world["out"]
    obs = out["gaps/alpha.json"]["observations"]
    planted = [o for o in obs if (o["issue"], o["voice"]) == ("safety", "news")]
    assert planted, "the planted stretch is described"
    top = max(planted, key=lambda o: o["months"])
    assert top["official_direction"] == "worsening" and top["attention_direction"] == "falling"
    assert top["months"] >= 24 and top["confirmed"] is True
    gaps = out["gaps/alpha.json"]["gaps"]
    for o in obs:
        same = [g for g in gaps if (g["issue"], g["voice"]) == (o["issue"], o["voice"])]
        overlaps = any(g["start"] <= o["end"] and o["start"] <= g["end"] for g in same)
        assert o["confirmed"] is overlaps
        assert o["months"] >= 6 and o["size"] >= 0.5
        assert "score" not in o and "p" not in o
    assert not any(o["confirmed"] for o in out["gaps/beta.json"]["observations"])
    assert "chance" in out["gaps/alpha.json"]["method"]["observations"]


def test_a_described_stretch_ends_where_the_official_line_turns():
    """Opposite every month, but the official line turns halfway: two stretches, each with one
    direction, never one stretch said to go both ways."""
    first = month_index("2010-01")
    n = 60
    level = np.zeros(n)
    # Attention: yearly change up for the first stretch, down for the second.
    a = np.concatenate([np.zeros(24), np.linspace(0, 10, 12), np.linspace(10, 0, 12), np.zeros(12)])
    level[:] = 50 + a
    ends = np.arange(first + 12, first + n, dtype=np.int64)
    change = np.zeros(len(ends))
    # Official: yearly change down while attention is up, then up while attention is down.
    t = ends - first
    change[(t >= 24) & (t < 36)] = -3.0
    change[(t >= 36) & (t < 48)] = 3.0
    change += 0.01 * np.sin(np.arange(len(ends)))
    off = core.Official(ends=ends, change=change, step=1, window=1)
    res = core.parted_runs(off, level, first, smooth_months=1, rule=core.GapRule(6, 0.5))
    assert res is not None
    dirs = [np.sign(res["o"][r["first"] : r["last"] + 1]) for r in res["runs"]]
    assert len(res["runs"]) >= 2
    assert all(len(set(d.tolist())) == 1 for d in dirs)
