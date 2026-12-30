"""The committed data files: built by the pipeline, matching the contract, and equal to the
study's published data value for value. This is the data side of the trace test: a number in
``v3/data/`` either is a number in a study file or is computed from one by tested code.
"""

import csv
import gzip
import json
import math
import shutil
from collections import Counter

import pytest

from och_pipeline import config, contract, jsonio
from och_pipeline.alignment import build as alignment_build
from och_pipeline.alignment import rules
from och_pipeline.official import study_refetch
from och_pipeline.study import load
from och_pipeline.study import reproduce as RP

CODES = {"hong-kong": "hk", "new-york": "nyc", "london": "london"}


def doc(built, name):
    return json.loads(built[name])


def test_committed_files_are_exactly_what_the_pipeline_builds(built, data_dir):
    """Nothing under v3/data/ is edited by hand: a rebuild gives the same bytes."""
    on_disk = {
        p.relative_to(data_dir).as_posix()
        for p in data_dir.rglob("*.json")
        if "schemas" not in p.parts
    }
    assert on_disk == set(built)
    for name, text in built.items():
        assert (data_dir / name).read_text(encoding="utf-8") == text, f"{name} is out of date"


def test_committed_schemas_are_current(data_dir, tmp_path):
    contract.write_schemas(tmp_path)
    for path in sorted((tmp_path / "schemas").iterdir()):
        assert (data_dir / "schemas" / path.name).read_text() == path.read_text(), path.name


def test_data_matches_the_contract(data_dir):
    assert contract.validate_dir(data_dir) == []


def test_expected_files_exist(built):
    issues = config.issues()
    for cid in CODES:
        for i in issues:
            assert (f"official/{cid}/{i['id']}.json" in built) == ("official" in i["voices"])
        for kind in ("news", "search", "validation", "gaps"):
            assert f"{kind}/{cid}.json" in built
    assert "official/london/governance.json" not in built  # attention only


def test_validator_catches_edits(data_dir, tmp_path):
    copy = tmp_path / "data"
    shutil.copytree(data_dir, copy)
    target = copy / "news" / "london.json"
    d = jsonio.read(target)
    d["categories"]["safety"]["share"][0] = 0.5
    jsonio.write(target, d)
    problems = contract.validate_dir(copy)
    assert any("does not match the hash" in p for p in problems)
    assert any("sum to" in p for p in problems)
    d = jsonio.read(target)
    d["categories"]["safety"]["share"] = d["categories"]["safety"]["share"][:-1]
    d["published"] = "yes"
    jsonio.write(target, d)
    assert any("'yes' is not of type 'boolean'" in p for p in contract.validate_dir(copy))
    (copy / "stray.json").write_text("{}")
    target.write_text(jsonio.dumps(jsonio.read(data_dir / "news" / "london.json")))
    assert any("stray.json" in p for p in contract.validate_dir(copy))


def test_validator_refuses_publishing_past_a_gate(built):
    d = doc(built, "official/hong-kong/safety.json")
    assert d["gate"]["passes"] is False
    d["published"] = True
    assert contract.validate_doc("official/hong-kong/safety.json", d) == [
        "official/hong-kong/safety.json: published without passing its gate"
    ]


# ------------------------------------------------------------------ equal to the study's files
def test_every_official_value_is_the_studys(built):
    n = 0
    for cid, code in CODES.items():
        for issue in (i["id"] for i in config.issues() if "official" in i["voices"]):
            d = doc(built, f"official/{cid}/{issue}.json")
            for block, role in ((d, "main"), (d["backup"], "backup")):
                if block is None:
                    continue
                sid = f"{code}_{issue}_{role}"
                assert block["indicator"]["id"] == sid
                rows = load.series_rows(sid)
                refetched = study_refetch.active(sid)
                if refetched:  # an open copy replaced the study's values (Thread 4)
                    c = study_refetch.comparison(sid, rows)
                    assert not c["different"], sid
                    start = study_refetch.cfg()["series"][sid].get("from") or ""
                    before = sum(1 for r in rows if r["period"] < start)
                    # equal, revised by the publisher, held only by the study, or older than
                    # the copy's ``from``: every study value is accounted for
                    n += c["equal"] + len(c["revised"]) + len(c["only_in_study"]) + before
                    rows = study_refetch.rows(sid, rows)
                got = [
                    (
                        c["id"] if c["id"] != "value" else "",
                        v["period"],
                        v["period_end"],
                        v["value"],
                    )
                    for c in block["components"]
                    for v in c["values"]
                ]
                want = [
                    (r["component"], r["period"], r["period_end_date"], r["value"]) for r in rows
                ]
                assert sorted(got) == sorted(want), sid
                meta = load.official_meta()[sid]
                assert block["indicator"]["name"] == meta["indicator_name"]
                assert block["indicator"]["unit"] == meta["unit"]
                if refetched:
                    continue
                n += len(got)
                assert block["source"]["links"] == meta["source_urls"]
    # the study's count of official values, main and backup: every one is in v3/data, or is
    # equal to the open copy that replaced it (or revised by its publisher), or (refetched
    # series) is older than that copy or its ``from``
    assert n == RP.counts_block()["official_values"] == 11948


def test_official_yearly_changes_are_the_studys(built):
    """Where the study published a matched change, the data file holds the same change."""
    checked = revised = 0
    for r in load.yearly_changes():
        if r["source"] != "search":
            continue
        cid = next(c for c, code in CODES.items() if code == r["city"])
        d = doc(built, f"official/{cid}/{r['category']}.json")
        ch = {x["month"]: x for x in d["yearly_change"]}
        month = f"{r['t'] // 12:04d}-{r['t'] % 12 + 1:02d}"
        if _publisher_revised(d, f"{r['city']}_{r['category']}_main", r["t"]):
            revised += 1  # the open copy's publisher has since revised a value behind it
            continue
        assert math.isclose(ch[month]["value"], r["o_raw"], abs_tol=5e-7), (cid, r["category"])
        assert ch[month]["break"] == r["brk_official"]
        checked += 1
    assert checked + revised == 3980 and revised <= 100, (checked, revised)


def _publisher_revised(d: dict, sid: str, t: int) -> bool:
    """A value at month t, or 12 months before, differs from the study's because the open copy
    that replaced it holds a publisher's revision (study_refetch.comparison lists it)."""
    if not study_refetch.active(sid):
        return False
    rows = load.series_rows(sid)
    c = study_refetch.comparison(sid, rows)
    ends = {r["end"] for r in rows if r["period"] in set(c["revised"])}
    return any(e in ends for e in range(t - 12, t + 1))


def _news_inputs():
    from och_pipeline.news import publish  # noqa: PLC0415

    if not publish.available():
        pytest.skip("news inputs not in the repo")
    counts: dict = {}
    with gzip.open(publish.INPUTS / "counts.csv.gz", "rt", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            key = (r["city"], r["month"], r["outlet"])
            counts.setdefault(key, {})[r["category"]] = int(r["n"])
    scores = json.loads((publish.INPUTS / "scores.json").read_text(encoding="utf-8"))
    meta = json.loads((publish.INPUTS / "meta.json").read_text(encoding="utf-8"))
    return counts, scores, meta


def test_every_news_share_comes_from_the_label_counts(built):
    """Recomputed here, independently of the build: per month, each outlet's share of its own
    labeled items, averaged over the outlets present that month."""
    counts, _, meta = _news_inputs()
    n = 0
    for cid in CODES:
        d = doc(built, f"news/{cid}.json")
        assert d["months"] == meta["months"]
        mine = {k: v for k, v in counts.items() if k[0] == cid}
        for i, m in enumerate(d["months"]):
            outlets = {o: c for (_, mm, o), c in mine.items() if mm == m and sum(c.values())}
            assert d["n_items"][i] == sum(sum(c.values()) for c in outlets.values())
            assert d["n_outlets"][i] == len(outlets)
            for k, cat in d["categories"].items():
                want = sum(c.get(k, 0) / sum(c.values()) for c in outlets.values()) / len(outlets)
                assert math.isclose(cat["share"][i], want, abs_tol=1e-9)
                n += 1
        labeled = sum(sum(c.values()) for c in mine.values())
        assert d["method"]["labeling"]["items_labeled"] == labeled
    assert n == 3 * len(meta["months"]) * 9


def test_every_search_share_is_the_studys_or_the_studys_arithmetic_on_v3s_downloads(built):
    """A study city's search file holds the study's published shares, value for value. Hong
    Kong and New York are pulled monthly: once v3's downloads of the study's three requests
    are complete and agree with the study's shares, the file holds what the study's arithmetic
    gives from those downloads, for every month in it (DECISIONS.md, 2026-12-30). The file
    says which it is in ``provenance.basis``, and it is wholly one or the other."""
    from och_pipeline.study import trends_monthly

    n = months_seen = 0
    for cid, code in CODES.items():
        d = doc(built, f"search/{cid}.json")
        agree = d["method"].get("study_agreement")
        if d["provenance"]["basis"] == "study":
            rows = [r for r in load.search_rows() if r["city"] == code]
            assert agree is None or not agree["passes"], cid
            assert len(d["months"]) == 274, cid
            downloads = 2  # the study made two of each request
        else:
            assert d["provenance"]["basis"] == "pipeline" and cid != "london", cid
            monthly = trends_monthly.read(cid)
            rows = monthly.rows
            assert agree is not None and agree["passes"], cid
            assert d["months"][-1] == monthly.window > "2026-10", cid
            # The monthly job stops at two downloads of a request; a request asked a third
            # time (a round started without the job's setting) is averaged over all three.
            downloads = max(len(v) for v in monthly.pulls.values())
        assert d["months"] == sorted({r["month"] for r in rows}), cid
        pos = {m: i for i, m in enumerate(d["months"])}
        for r in rows:
            if r["category"] in d["categories"]:
                c = d["categories"][r["category"]]
                for field, key in (("share", "share"), ("ratio_to_reference", "ratio_to_economy")):
                    want = None if math.isnan(r[key]) else r[key]
                    assert c[field][pos[r["month"]]] == want, (cid, r["category"], r["month"])
                assert c["sparse"] == bool(r["sparse_flag"])
                n += 1
        months_seen += len(d["months"])
        assert d["method"]["pulls_averaged"] == downloads >= 2, cid
        raw = load.search_term_sets()["sets"][code]
        assert all(" + ".join(c["terms"]) == raw[k] for k, c in d["categories"].items())
    assert n == months_seen * 9 >= 3 * 274 * 9


def _agreement_says_what_its_figures_say(agree, cid) -> None:
    """The comparison a study city's search file records, read as a reader would read it:
    the lines are the ones in pulls.yml, each set passes exactly when its stored figures meet
    them, and the city passes exactly when every set does."""
    from och_pipeline.study import trends_monthly

    rule = trends_monthly.lines()
    for key, value in rule.items():
        assert agree[key] == value, (cid, key)
    assert agree["sets"], cid
    for k, s in agree["sets"].items():
        meets = (
            s["correlation"] is not None
            and s["mean_ratio"] is not None
            and s["correlation"] >= rule["min_correlation"]
            and abs(s["mean_ratio"] - 1) <= rule["max_mean_difference"] + 1e-12
        )
        assert s["passes"] == meets, (cid, k)
    assert agree["passes"] == all(s["passes"] for s in agree["sets"].values()), cid


def test_a_study_citys_agreement_says_what_its_own_figures_say(built):
    """Found by planting a fault (a comparison that says "passes" whatever it found): the
    tests of the comparison itself failed, but nothing that reads the built files did, and
    the data validated. This reads the files. It has something to read once a month's
    downloads of the study's requests are staged; test_study_monthly_break.py runs the same
    check on files built from made-up downloads."""
    for cid in CODES:
        agree = doc(built, f"search/{cid}.json")["method"].get("study_agreement")
        if agree is not None:
            _agreement_says_what_its_figures_say(agree, cid)


def _attention_cities(built):
    return [
        c
        for c in doc(built, "cities.json")["cities"]
        if c["voices"]["news"]["issues_with_data"] or c["voices"]["search"]["issues_with_data"]
    ]


def test_alignment_exists_for_every_city_with_an_attention_voice(built):
    a = doc(built, "alignment.json")
    assert a["basis"] == "pipeline"
    assert a["method"]["thresholds_sha256"] == rules.thresholds_sha256()
    official_issues = [i["id"] for i in config.issues() if "official" in i["voices"]]
    cities = _attention_cities(built)
    assert {c["id"] for c in cities} >= set(CODES)
    n = 0
    for c in cities:
        cid = c["id"]
        assert f"gaps/{cid}.json" in built
        for voice in ("news", "search"):
            for issue in c["voices"][voice]["issues_with_data"]:
                if issue not in official_issues or f"official/{cid}/{issue}.json" not in built:
                    continue
                e = a["cities"][cid][issue][voice]
                off = doc(built, f"official/{cid}/{issue}.json")
                shown = off["published"] and issue in c["voices"][voice]["issues_published"]
                assert e["published"] == bool(shown and e["excluded"] is None), (cid, issue, voice)
                assert e["indicator_id"] == off["indicator"]["id"]
                n += 1
        assert c["voices"]["alignment"]["published"] == any(
            e["published"] for cell in a["cities"].get(cid, {}).values() for e in cell.values()
        )
    assert n >= 45
    # A city with official data only has no alignment and no gaps file.
    assert not set(a["cities"]) - {c["id"] for c in cities}


def test_alignment_entries_follow_the_committed_rules(built):
    a = doc(built, "alignment.json")
    th = rules.thresholds()
    seen = 0
    for cid, issues in a["cities"].items():
        for issue, cell in issues.items():
            for pairing, e in cell.items():
                where = (cid, issue, pairing)
                if e["excluded"] is not None:
                    assert e["r"] is None and e["band"] is None and not e["published"], where
                    continue
                seen += 1
                assert e["gate"]["passes"], where
                assert -1 <= e["r_ci_low"] <= e["r"] <= e["r_ci_high"] <= 1, where
                assert e["n"] >= 8 and e["n_eff"] <= e["n"], where
                assert e["p_adjusted"] >= e["p"], where
                voice = "news" if pairing == "news_search" else pairing
                forms = th["forms"][voice]
                primary = e["forms"][forms["primary"]]
                assert (primary["r"], primary["r_ci_low"]) == (e["r"], e["r_ci_low"]), where
                level = e["forms"].get(forms["level"])
                assert e["single_form"] == (level is None), where
                band, reason = rules.pair_band(
                    {
                        "ci_low": primary["r_ci_low"],
                        "ci_high": primary["r_ci_high"],
                        "reliability": primary["reliability"],
                    },
                    level and {"ci_low": level["r_ci_low"], "ci_high": level["r_ci_high"]},
                    strong=th["bands"]["strong"],
                    min_reliability_for_low=th["bands"]["min_reliability_for_low"],
                )
                assert (e["band"], e["band_reason"]) == (band, reason), where
                if e["rank"] is not None:
                    assert e["published"] and e["reliability_class"] in ("moderate", "high")
                if pairing == "search":
                    # A search gap is tested only where the file carries the set's own index.
                    cat = doc(built, f"search/{cid}.json")["categories"][issue]
                    assert e["single_form"] == ("index" not in cat), where
                g = e["gap_test"]
                if g is None:
                    continue
                if e["single_form"]:
                    # No second form, no gap test, and the reason says so.
                    assert not g["tested"] and "no second form" in g["why_not"], where
                elif not g["tested"]:
                    # Two forms and still no test: only where the official figure comes too
                    # seldom for the rule's 12-month averages (it needs nine months of each
                    # twelve). The reason says that and never that a second form is missing.
                    assert "second form" not in g["why_not"], where
                    assert "official figure has too few months" in g["why_not"], where
                    off = doc(built, f"official/{cid}/{issue}.json")
                    by_year = Counter(y["month"][:4] for y in off["yearly_change"])
                    assert off["indicator"]["frequency"] == "M" and max(by_year.values()) < 9, where
    assert seen >= 30


def test_one_alignment_figure_recomputed_by_hand(built):
    """New York Economy, news: a monthly indicator, so the attention change is the share
    minus the share twelve months earlier, and r is their plain correlation."""
    e = doc(built, "alignment.json")["cities"]["new-york"]["economy"]["news"]
    off = doc(built, "official/new-york/economy.json")
    news = doc(built, "news/new-york.json")
    assert off["indicator"]["frequency"] == "M" and off["indicator"]["window_months"] == 1
    share = dict(zip(news["months"], news["categories"]["economy"]["share"], strict=True))
    xs, ys = [], []
    for y in off["yearly_change"]:
        year, month = y["month"].split("-")
        before = f"{int(year) - 1}-{month}"
        if y["break"] or share.get(y["month"]) is None or share.get(before) is None:
            continue
        xs.append(y["value"])
        ys.append(share[y["month"]] - share[before])
    assert len(xs) == e["n"] and e["first"] <= e["last"]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=True))
    r = cov / math.sqrt(sum((x - mx) ** 2 for x in xs) * sum((y - my) ** 2 for y in ys))
    assert abs(r - e["r"]) < 1e-6


def test_gaps_follow_the_committed_rule(built):
    # Version 2 is the rule in force. Version 1 stays in thresholds.yml, on record.
    th = alignment_build.gap_rule(rules.thresholds())
    assert th == rules.thresholds()["gaps_v2"]
    a = doc(built, "alignment.json")
    tested = flagged = 0
    for c in _attention_cities(built):
        g = doc(built, f"gaps/{c['id']}.json")
        assert g["status"] == "final" and g["method"]["thresholds_committed"] is True
        assert g["method"]["thresholds_sha256"] == rules.thresholds_sha256()
        assert g["method"]["min_months"] == th["min_months"] == 6
        assert g["method"]["version"] == alignment_build.GAP_RULE_VERSION == 2
        assert g["method"]["smooth_months"] == th["smooth_months"] == 12
        assert g["method"]["fdr"] == th["fdr"] == 0.025
        assert "second version" in g["method"]["history"]
        by_pair = {(t["issue"], t["voice"]): t for t in g["tests"]}
        for t in g["tests"]:
            entry = a["cities"][c["id"]][t["issue"]][t["voice"]]
            assert {k: t[k] for k in entry["gap_test"]} == entry["gap_test"]
            tested += t["tested"]
            flagged += t["flagged"]
            for run in t["runs"]:
                assert run["months"] >= th["min_months"] and run["size"] >= th["min_size"]
                assert run["start"] <= run["end"] and 0 < run["p"] <= 1
                # Every period in a run moved in opposite directions (core.gap_runs). The run's
                # means need not: with yearly periods a run can alternate (up then down against
                # down then up; Berlin economy, search, 2021 to 2022). The labels follow the means.
                assert run["official_direction"] == (
                    "worsening" if run["mean_official_change_sd"] > 0 else "improving"
                )
                assert run["attention_direction"] == (
                    "rising" if run["mean_attention_change_sd"] > 0 else "falling"
                )
            if t["flagged"]:
                assert t["p_adjusted"] <= th["fdr"]
        for gap in g["gaps"]:
            t = by_pair[(gap["issue"], gap["voice"])]
            assert t["flagged"] and any(r["start"] == gap["start"] for r in t["runs"])
            # A page says in words which way each line went over a confirmed gap, from these
            # two labels. They follow the run's means, so a run that alternates could carry
            # two labels that do not read as moving apart. No such gap may reach a page.
            assert (gap["official_direction"] == "worsening") == (
                gap["attention_direction"] == "falling"
            ), (c["id"], gap["issue"], gap["voice"])
        if not any(t["flagged"] for t in g["tests"]):
            assert g["gaps"] == []
        assert g["method"]["pairs_tested"] == a["method"]["gap_tests"]
        assert "cause" not in json.dumps(g)  # a gap says what moved, never why
    assert tested == a["method"]["gap_tests"]
    assert flagged == doc(built, "gaps/new-york.json")["method"]["pairs_flagged"]


def test_methods_quotes_the_studys_main_results(built):
    m = doc(built, "methods.json")
    R = load.results()
    assert m["study"]["pooled"] == R["main"]
    for source in ("news", "search"):
        assert (
            m["study"]["pooled_without_2020_to_2022"][source]
            == (R["checks"]["without_covid"][source])
        )
    assert m["study"]["counts"]["cities"] == 3
    assert m["gates"]["news"]["min_kappa"] == 0.61 and m["gates_frozen"] is True
    assert [i["id"] for i in m["issues"]] == [i["id"] for i in config.issues()]


def test_validation_files_carry_the_scored_kappas(built):
    """Each category shows the lowest kappa across the languages that decide the city."""
    _, scores, _ = _news_inputs()
    for cid in CODES:
        sv = scores[cid]
        d = doc(built, f"validation/{cid}.json")
        deciding = [v for v in sv["by_language"].values() if v.get("decides", True)]
        for k, c in d["categories"].items():
            kaps = [v["categories"][k]["kappa"] for v in deciding]
            assert c["kappa"] == (None if None in kaps else min(kaps))
            assert c["passes"] == sv["decision"][k]
        about = sv["share_about_city"]
        assert math.isclose(d["about_city"]["share_not_about_city"], 1 - about, abs_tol=1e-6)
        assert d["sample"]["n_items"] == sum(v["n_items"] for v in sv["by_language"].values())
        news = doc(built, f"news/{cid}.json")
        for k, c in news["categories"].items():
            assert c["validation"]["kappa"] == d["categories"][k]["kappa"]


# ------------------------------------------------------------------ computed figures
def test_facts_are_computed_from_the_values_beside_them(built):
    d = doc(built, "official/new-york/economy.json")
    comp = d["components"][0]
    f = comp["facts"]
    by_end = {v["period_end"][:7]: v["value"] for v in comp["values"]}
    last = max(by_end)
    year_ago = f"{int(last[:4]) - 1}{last[4:]}"
    assert f["latest"] == {"period": comp["values"][-1]["period"], "value": by_end[last]}
    if year_ago in by_end:
        assert f["year_ago"]["value"] == by_end[year_ago]
        assert math.isclose(f["change_1y"], by_end[last] - by_end[year_ago], abs_tol=1e-6)
    else:  # October 2026 from BLS: October 2025 was never collected (federal shutdown)
        assert (last, year_ago) == ("2026-10", "2025-10")
        assert f["year_ago"] is None and f["change_1y"] is None
    assert f["highest"]["value"] == max(by_end.values())
    news = doc(built, "news/london.json")
    c = news["categories"]["housing"]
    recent = c["share"][-12:]
    assert math.isclose(c["facts"]["mean_latest_12m"], sum(recent) / 12, abs_tol=1e-9)
    prior = c["share"][-24:-12]
    assert math.isclose(c["facts"]["change"], sum(recent) / 12 - sum(prior) / 12, abs_tol=2e-9)
    assert math.isclose(c["log_ratio"][-1], math.log(recent[-1] / (1 - recent[-1])), abs_tol=1e-9)
    ranks = sorted(x["facts"]["rank_latest_12m"] for x in news["categories"].values())
    assert ranks == list(range(1, 10))


def test_price_index_facts_give_the_rate_of_increase(built):
    d = doc(built, "official/london/housing.json")
    assert d["indicator"]["worse_when"] == "faster"
    comp = d["components"][0]
    f = comp["facts"]
    assert math.isclose(
        f["rate_12m"], 100 * (f["latest"]["value"] / f["year_ago"]["value"] - 1), abs_tol=1e-6
    )
    # the latest yearly change is the change in that rate, in points
    assert math.isclose(
        d["latest_yearly_change"]["value"], f["rate_12m"] - f["rate_12m_year_ago"], abs_tol=2e-6
    )


def test_missing_series_is_stated_not_filled(built):
    d = doc(built, "official/london/health.json")
    assert d["indicator"]["status"] == "missing" and d["components"] == []
    assert d["published"] is False and d["freshness"] is None
    assert d["backup"]["components"] == []


def test_no_number_is_typed_into_the_display_config():
    """The hand-written display config holds names and areas, never measurements."""
    cfg = config.load("study_official")
    for sid, row in cfg["series"].items():
        assert set(row) == {"short_title", "unit_short", "area", "area_scope", "publisher"}, sid
        assert len(row["short_title"]) <= 40
        assert sid in load.official_meta()
    planned = {s for s in load.official_meta() if not s.endswith("_monthly")}
    assert set(cfg["series"]) == planned


@pytest.mark.parametrize("name", ["news/hong-kong.json", "search/new-york.json"])
def test_canonical_text_round_trips(built, name):
    assert jsonio.dumps(json.loads(built[name])) == built[name]


# Number audit, final rerun (F12): two notes in the public data files were not true.
STUDY_ONLY = "No new data were pulled"


def test_a_study_search_file_with_an_index_of_its_own_request_says_so(built):
    """Hong Kong's and New York's term sets have one-set Trends requests pulled for v3. From
    the staging that gives a set its index from them, the city's search file holds figures the
    study did not have (break pass on the staging of 2026-12-15: both files still said that
    no new data were pulled). Such a file names those sets, lists the downloads, and does not
    say the study's line; a file with no such download still does. Since 2026-12-30 the
    study's three requests are pulled for both cities too, and a file whose shares come from
    those says so and says ``basis: pipeline``."""
    from och_pipeline.search import config as search_config

    raw_dir = search_config.RAW_DIR
    for cid in CODES:
        d = doc(built, f"search/{cid}.json")
        p = d["provenance"]
        own = [
            c["name"] for c in d["categories"].values() if c.get("index_request", "")[:2] == "S-"
        ]
        raw = [i for i in p["inputs"] if i.startswith("pipeline/inputs/search/raw/")]
        assert (STUDY_ONLY in p["note"]) == (not raw), cid
        # The file is the study's unless its shares come from v3's downloads of the study's
        # three requests, which they do only once those agree with the study's shares.
        agree = d["method"].get("study_agreement")
        on_v3_downloads = bool(agree and agree["passes"])
        assert p["basis"] == ("pipeline" if on_v3_downloads else "study"), cid
        assert on_v3_downloads == (
            "with the study's term sets and the study's arithmetic" in p["note"]
        )
        if own:
            assert raw, cid
            assert "downloaded for v3" in p["note"], cid
            for name in own:
                assert name in p["note"], (cid, name)
        for i in raw:
            assert (raw_dir / i.removeprefix("pipeline/inputs/search/raw/")).is_file(), i


def test_files_holding_the_pipelines_own_pulls_do_not_say_nothing_was_pulled(built):
    """cities.json, methods.json and status.json carry official downloads, news labeled by
    language models and Trends downloads; an official file whose series was fetched again
    from its publisher holds values the study did not have. None may say that no new data
    were pulled. A file built from the study's data alone still says so."""
    for name in ("cities.json", "methods.json", "status.json"):
        p = doc(built, name)["provenance"]
        assert STUDY_ONLY not in p["note"], name
        assert p["basis"] == "pipeline", name
    refetched = 0
    for cid, code in CODES.items():
        for name in [n for n in built if n.startswith(f"official/{cid}/")]:
            issue = name.rsplit("/", 1)[1].removesuffix(".json")
            ids = [f"{code}_{issue}_main", f"{code}_{issue}_backup"]
            p = doc(built, name)["provenance"]
            if any(study_refetch.active(i) for i in ids):
                refetched += 1
                assert STUDY_ONLY not in p["note"], name
                assert "fetched again" in p["note"], name
            else:
                assert STUDY_ONLY in p["note"], name
    assert refetched >= 3


def test_search_note_does_not_say_every_set_is_shown_when_one_is_hidden(built):
    """not_shown.note said "Every term set pulled is shown" in files where a term set is not
    published. The shares sum to one across every set pulled, published or not."""
    hidden = 0
    for name in [n for n in built if n.startswith("search/") and n.count("/") == 1]:
        d = doc(built, name)
        if d["not_shown"]["labels"]:
            continue  # the study's files list the sets v3 does not show
        if any(not c["published"] for c in d["categories"].values()):
            hidden += 1
            assert "is shown" not in d["not_shown"]["note"], name
        assert "sum to one" in d["not_shown"]["note"], name
    assert hidden
