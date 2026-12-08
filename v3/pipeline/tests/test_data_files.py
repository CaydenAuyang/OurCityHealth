"""The committed data files: built by the pipeline, matching the contract, and equal to the
study's published data value for value. This is the data side of the trace test: a number in
``v3/data/`` either is a number in a study file or is computed from one by tested code.
"""

import csv
import gzip
import json
import math
import shutil

import pytest

from och_pipeline import config, contract, jsonio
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
                    n += c["equal"] + len(c["only_in_study"])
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
    # equal to the open copy that replaced it, or (refetched series) is older than that copy
    assert n == RP.counts_block()["official_values"] == 11948


def test_official_yearly_changes_are_the_studys(built):
    """Where the study published a matched change, the data file holds the same change."""
    checked = 0
    for r in load.yearly_changes():
        if r["source"] != "search":
            continue
        cid = next(c for c, code in CODES.items() if code == r["city"])
        d = doc(built, f"official/{cid}/{r['category']}.json")
        ch = {x["month"]: x for x in d["yearly_change"]}
        month = f"{r['t'] // 12:04d}-{r['t'] % 12 + 1:02d}"
        assert math.isclose(ch[month]["value"], r["o_raw"], abs_tol=5e-7), (cid, r["category"])
        assert ch[month]["break"] == r["brk_official"]
        checked += 1
    assert checked == 3980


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


def test_every_search_share_is_the_studys(built):
    n = 0
    for cid, code in CODES.items():
        d = doc(built, f"search/{cid}.json")
        pos = {m: i for i, m in enumerate(d["months"])}
        for r in load.search_rows():
            if r["city"] == code and r["category"] in d["categories"]:
                c = d["categories"][r["category"]]
                assert c["share"][pos[r["month"]]] == r["share"]
                assert c["ratio_to_reference"][pos[r["month"]]] == r["ratio_to_economy"]
                assert c["sparse"] == bool(r["sparse_flag"])
                n += 1
        assert d["method"]["pulls_averaged"] == 2 and len(d["months"]) == 274
        raw = load.search_term_sets()["sets"][code]
        assert all(" + ".join(c["terms"]) == raw[k] for k, c in d["categories"].items())
    assert n == 3 * 274 * 9


def test_alignment_is_the_studys_pair_table(built):
    theirs = {r["pair"]: r for r in load.results()["pair_level"]}
    cities = doc(built, "alignment.json")["cities"]
    n = 0
    for cid, code in CODES.items():
        for issue, voices in cities[cid].items():
            for voice, e in voices.items():
                want = theirs[f"{code}|{issue}|{voice}"]
                assert e["excluded"] == want["excluded"]
                for mine, study in (
                    ("r", "r"),
                    ("r_ci_low", "r_ci_low"),
                    ("r_ci_high", "r_ci_high"),
                    ("slope", "slope_sd"),
                    ("p", "p"),
                    ("p_adjusted", "p_bh"),
                    ("opposite_share", "opposite_share"),
                    ("n", "n"),
                ):
                    assert e[mine] == want.get(study), (cid, issue, voice, mine)
                n += 1
    assert n == 48


def test_gaps_are_the_studys_runs(built):
    runs = load.results()["h3"]["runs"]
    for cid, code in CODES.items():
        mine = doc(built, f"gaps/{cid}.json")
        assert mine["status"] == "provisional" and mine["method"]["thresholds_committed"] is False
        want = {
            (r["category"], r["source"], r["start"], r["end"]) for r in runs if r["city"] == code
        }
        got = {(g["issue"], g["voice"], g["start"], g["end"]) for g in mine["gaps"]}
        assert got == want
        assert all(g["months"] >= 6 for g in mine["gaps"])
        assert "proposed_cause" not in json.dumps(mine)  # causes written by a model stay out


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
    assert m["gates"]["news"]["min_kappa"] == 0.61 and m["gates_frozen"] is False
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
