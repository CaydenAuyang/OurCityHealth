"""The location-rule pilot's two checks (DECISIONS.md, News, 2026-12-12), on made-up rows
with known answers. No network, no model."""

from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path

import numpy as np

from och_pipeline.news import pilot

CODERS = ("coder_a", "coder_b", "coder_c")
LIMITS = {"min_share": 0.85, "max_tvd": 0.10, "max_issue_diff": 0.05}


def _row(ref: str, about: str, cat: str | None = None) -> dict:
    r = {"ref": ref, "category": cat or ref}
    for c in CODERS:
        r[f"{c}_category"] = ref
        r[f"{c}_about_city"] = about
    return r


def test_tvd_and_mix_labels():
    assert pilot.tvd({"a": 0.5, "b": 0.5}, {"a": 0.5, "b": 0.5}) == 0
    assert abs(pilot.tvd({"a": 1.0}, {"b": 1.0}) - 1.0) < 1e-12
    assert pilot.mix_label("culture") == pilot.OTHER
    assert pilot.mix_label("not_civic") == pilot.OTHER
    assert pilot.mix_label("governance") == "governance"


def test_a_filter_that_drops_only_off_city_items_passes_both_checks():
    rows = [_row("housing", "yes")] * 6 + [_row("safety", "yes")] * 3 + [_row("economy", "no")] * 3
    kept = [True] * 9 + [False] * 3
    out = pilot.evaluate(rows, np.ones(len(rows)), kept, CODERS, **LIMITS)
    assert out["share_about_kept"] == 1.0
    assert out["share_about_dropped"] == 0.0
    assert out["recall_about"] == 1.0
    assert out["tvd"] == 0.0
    assert out["passes_first"] and out["passes_second"]


def test_a_filter_that_reaches_85_percent_by_dropping_one_topic_fails_the_second_check():
    # About-city coverage: half housing, half transport. The filter keeps every housing item
    # and drops every transport item, so kept items are all about the city (first check
    # passes) but the city's transport coverage is gone (second check fails).
    rows = [_row("housing", "yes")] * 10 + [_row("transport", "yes")] * 10
    kept = [True] * 10 + [False] * 10
    out = pilot.evaluate(rows, np.ones(len(rows)), kept, CODERS, **LIMITS)
    assert out["passes_first"]
    assert out["share_about_dropped"] == 1.0
    assert out["recall_about"] == 0.5
    assert out["tvd"] == 0.5
    assert out["mix_diff"]["transport"] == -0.5
    assert not out["passes_second"]


def test_weights_count_in_every_share():
    rows = [_row("housing", "yes"), _row("housing", "no")]
    out = pilot.evaluate(rows, np.array([3.0, 1.0]), [True, True], CODERS, **LIMITS)
    assert out["share_about_kept"] == 0.75
    assert not out["passes_first"]


def test_a_two_to_one_no_counts_as_not_about_the_city():
    r = _row("housing", "yes")
    r["coder_a_about_city"] = r["coder_b_about_city"] = "no"
    out = pilot.evaluate([r], np.ones(1), [True], CODERS, **LIMITS)
    assert out["share_about_kept"] == 0.0


def test_city_rows_weights_languages_by_their_labeled_items():
    pool = [{"lang": "eng", "category": "housing", "outlet": "a"}] * 300 + [
        {"lang": "spa", "category": "housing", "outlet": "b"}
    ] * 100
    groups = {"eng": "eng", "spa": "spa"}
    sample = [{**_row("housing", "yes"), "lang_group": "eng", "outlet": "a"}] * 2 + [
        {**_row("housing", "yes"), "lang_group": "spa", "outlet": "b"}
    ] * 2
    rows, w = pilot.city_rows(sample, pool, groups, CODERS)
    assert len(rows) == 4
    assert abs(w[:2].sum() - 300) < 1e-9 and abs(w[2:].sum() - 100) < 1e-9


def test_pilot_step_reads_flags_and_coder_answers(tmp_path, monkeypatch):
    import json

    # Four coded items, the first three about the city and kept by D1; D2 keeps none.
    run, _, docs, _ = _pilot_folder(tmp_path, monkeypatch)
    run.step_pilot(_pilot_args())
    out = json.loads((docs / "pilot_d_t.json").read_text())
    x = out["cities"]["x"]
    assert x["n_without_flags"] == 0
    assert x["none"]["share_about_kept"] == 0.75
    assert x["d1"]["share_about_kept"] == 1.0 and x["d1"]["passes_first"]
    assert x["d1"]["share_about_dropped"] == 0.0
    assert x["d2"]["n_kept"] == 0 and not x["d2"]["passes_first"]
    assert "| Cities scored | 1 | 1 | 1 |" in (docs / "pilot_d_summary.md").read_text()


# The statements the pilot ran (docs/news/pilot_d.sql), tied to what BigQuery recorded and to the
# committed inputs.
SQL_FILE = Path(__file__).resolve().parents[2] / "docs" / "news" / "pilot_d.sql"
INPUTS = Path(__file__).resolve().parents[1] / "inputs" / "news"


def _statements() -> dict[str, tuple[str, str]]:
    out = {}
    parts = re.split(r"^-- statement: (.*)$", SQL_FILE.read_text(encoding="utf-8"), flags=re.M)
    for head, body in zip(parts[1::2], parts[2::2], strict=True):
        fields = dict(f.split(" ", 1) for f in head.split(" | ")[1:])
        sql = body.split("\n", 2)[2].rstrip("\n")
        assert sql.endswith(";")
        out[head.split(" | ")[0]] = (sql[:-1], fields["sha256"])
    return out


def test_pilot_sql_is_what_bigquery_ran():
    st = _statements()
    assert list(st) == ["flags_test", "check_test", "flags_all", "kept", "counts"]
    for sql, sha in st.values():
        assert hashlib.sha256(sql.encode()).hexdigest() == sha


def test_pilot_sql_arrays_follow_from_committed_inputs():
    from och_pipeline.news import run

    st = _statements()
    areas = json.loads((INPUTS / "city_areas.json").read_text(encoding="utf-8"))
    panels = json.loads((INPUTS / "panels.json").read_text(encoding="utf-8"))
    radii = {city.id: (city, r) for city, r in run.city_radii(run.cfg())}
    cc = {"hong-kong": "HK", "singapore": "SN", "macau": "MC"}

    def row(cid: str) -> str:
        city, r = radii[cid]
        return (
            f"('{cid}', {city.lat:.5f}, {city.lon:.5f}, {r:.1f}, "
            f"'{areas.get(cid, '')}', '{cc.get(cid, '')}')"
        )

    all_rows = ",".join(row(c) for c in radii if c in panels)
    assert f"cc STRING>>[\n{all_rows}])" in st["flags_all"][0]
    test_rows = ",\n    ".join(row(c) for c in ("london", "new-york", "hong-kong"))
    assert f"cc STRING>>[\n    {test_rows}])" in st["flags_test"][0]
    smp = run.cfg()["sample"]
    low, per_city = smp["min_items_per_outlet_month"], smp["items_per_city_month"]
    # The statements ran before the panel review of 12 December (DECISIONS.md, News), on panels
    # that still held every outlet the review excludes. A city's panel then is its panel now
    # plus its excluded outlets, so the caps as run still follow from the committed files. A
    # panel that changes for another reason (a new pull) is a new pilot, with new statements.
    excluded = {
        city: sum(1 for d in outs.values() if d["decision"] == "exclude")
        for city, outs in run.panel_review(run.cfg()).items()
    }
    then = {k: len(v) + excluded.get(k, 0) for k, v in panels.items()}
    caps = ",".join(f"('{k}',{max(low, math.ceil(per_city / then[k]))})" for k in sorted(panels))
    assert f"cap INT64>>[{caps}]))" in st["counts"][0]


# -- break pass on the pilot (Dec 12) ------------------------------------------------------------
MONTHS = ["2020-01", "2020-02"]


def _pilot_folder(
    tmp_path, monkeypatch, cities=("x",), flag=str, coder_c_lacks=(), tag="t", d2=False, n_in=1
):
    """A working folder for ``step_pilot``: 5,000 labeled items a city over two months, all with
    a flag row. The first four are coded: three about the city and kept by D1, one not. D1 keeps
    every other item, D2 none. ``flag`` spells the flag values; ``coder_c_lacks`` are item ids
    coder C has not coded."""
    import csv
    import gzip
    import json

    from och_pipeline.news import run
    from och_pipeline.news.textprep import item_id

    work, docs = tmp_path / "work", tmp_path / "docs"
    work.mkdir(exist_ok=True)
    monkeypatch.setattr(run, "WORK", work)
    monkeypatch.setattr(run, "DOCS", docs)
    sample, flags, coded, pool, monthly = [], [], [], [], []
    for city in cities:
        for i in range(5000):
            akey = f"example.com/{city}{i}"
            iid = item_id(f"{city}|{akey}")  # as step_extract names items
            flags.append([city, akey, 2, n_in, flag(i != 3), flag(d2), flag(False)])
            pool.append(
                {
                    "item_id": iid,
                    "city": city,
                    "lang": "eng",
                    "outlet": "o",
                    "month": MONTHS[i % 2],
                    "category": "housing",
                }
            )
            if i < 4:
                coded.append(
                    {"item_id": iid, "category": "housing", "about_city": "yes" if i < 3 else "no"}
                )
                sample.append(
                    {
                        "item_id": iid,
                        "city": city,
                        "lang": "eng",
                        "lang_group": "eng",
                        "outlet": "o",
                        "category": "housing",
                    }
                )
        monthly += [[city, "o", m, 9000, 2500] for m in MONTHS]
    with gzip.open(work / f"pilot_d_flags_{tag}.csv.gz", "wt", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["city", "akey", "n_city_level", "n_in_city", "d1", "d2", "no_match"])
        w.writerows(flags)
    with gzip.open(work / f"monthly_{tag}.csv.gz", "wt", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["city", "outlet", "month", "n_pulled", "n_after_filter"])
        w.writerows(monthly)
    meta = {"cities": list(cities), "caps": dict.fromkeys(cities, 2500), "window": MONTHS}
    (work / f"sample_{tag}.json").write_text(json.dumps(meta))
    for role in CODERS:
        with open(work / f"coder_{role}_{tag}.jsonl", "w") as fh:
            for r in coded:
                if role == "coder_c" and r["item_id"] in coder_c_lacks:
                    continue
                fh.write(json.dumps(r) + "\n")
    monkeypatch.setattr(run, "_validation_sample", lambda tag: [dict(r) for r in sample])
    monkeypatch.setattr(run, "_labeled", lambda tag: pool)
    return run, work, docs, sample


def _pilot_args(tag="t"):
    import argparse

    return argparse.Namespace(tag=tag)


def test_pilot_reads_lower_case_flags_and_refuses_other_spellings(tmp_path, monkeypatch):
    """A flags file written by another tool spells booleans "true" and "false". Read as
    "not True" they would drop every item without a word."""
    import json

    import pytest

    run, _, docs, _ = _pilot_folder(tmp_path, monkeypatch, flag=lambda b: str(b).lower())
    run.step_pilot(_pilot_args())
    x = json.loads((docs / "pilot_d_t.json").read_text())["cities"]["x"]
    assert x["d1"]["n_kept"] == 3 and x["d1"]["share_about_kept"] == 1.0
    _pilot_folder(tmp_path, monkeypatch, flag=lambda b: "yes" if b else "no")
    with pytest.raises(SystemExit, match="d1"):
        run.step_pilot(_pilot_args())


def test_pilot_refuses_a_coded_item_without_a_flag(tmp_path, monkeypatch):
    """Every sampled item has a flag row. A coded item without one means the join is wrong (or
    the download stopped early), and counting it as dropped would bend every share."""
    import csv
    import gzip

    import pytest

    run, work, docs, _ = _pilot_folder(tmp_path, monkeypatch)
    path = work / "pilot_d_flags_t.csv.gz"
    with gzip.open(path, "rt", newline="") as fh:
        rows = list(csv.reader(fh))
    with gzip.open(path, "wt", newline="") as fh:
        csv.writer(fh).writerows([rows[0], *rows[2:]])  # the first coded item's row is gone
    with pytest.raises(SystemExit, match="coded items without a flag row .x: 1"):
        run.step_pilot(_pilot_args())
    assert not (docs / "pilot_d_t.json").exists()
    # A labeled item that was not coded counts in the count checks, so it needs its row too.
    with gzip.open(path, "wt", newline="") as fh:
        csv.writer(fh).writerows(rows[:-1])
    with pytest.raises(SystemExit, match="labeled items without a flag row .x: 1"):
        run.step_pilot(_pilot_args())
    assert not (docs / "pilot_d_t.json").exists()
    assert not (docs / "pilot_d_counts.csv").exists()


def test_pilot_leaves_out_a_city_a_coder_has_not_finished(tmp_path, monkeypatch, capsys):
    """Same rule as ``news score`` (decision of 2026-12-11): a city is measured only when all
    three coders have all of its items, not on the part that happens to be coded."""
    import json

    run, _, docs, sample = _pilot_folder(tmp_path, monkeypatch, cities=("x", "y"))
    lacks = {r["item_id"] for r in sample if r["city"] == "y"}
    lacks = set(sorted(lacks)[:2])
    run, _, docs, _ = _pilot_folder(tmp_path, monkeypatch, cities=("x", "y"), coder_c_lacks=lacks)
    run.step_pilot(_pilot_args())
    assert set(json.loads((docs / "pilot_d_t.json").read_text())["cities"]) == {"x"}
    said = capsys.readouterr().out
    assert "y" in said and "coder_c lacks 2" in said


def test_a_flags_download_that_stops_halfway_leaves_no_file(tmp_path, monkeypatch):
    """The real download closes its gzip file cleanly when the connection drops, so a part of
    the table would look like all of it on the next run."""
    import gzip

    import pytest

    run, work, _, _ = _pilot_folder(tmp_path, monkeypatch)
    (work / "pilot_d_flags_t.csv.gz").unlink()

    class Dropped:
        def download(self, table, out):
            with gzip.open(out, "wt") as fh:
                fh.write("city,akey,n_city_level,n_in_city,d1,d2,no_match\n")
            raise ConnectionError("connection dropped")

    monkeypatch.setattr(run, "bq_client", lambda c: Dropped())
    with pytest.raises(ConnectionError):
        run.step_pilot(_pilot_args())
    assert not (work / "pilot_d_flags_t.csv.gz").exists()


def test_evaluate_reports_weights_small_categories_and_what_failed():
    # 40 housing and 4 transport items about the city; the filter drops all four transport
    # items, so transport's share moves from 1/11 to 0: over the 5-point limit, on four items.
    rows = [_row("housing", "yes")] * 40 + [_row("transport", "yes")] * 4
    kept = [True] * 40 + [False] * 4
    out = pilot.evaluate(rows, np.full(len(rows), 2.0), kept, CODERS, **LIMITS)
    assert out["weight"] == 88 and out["weight_kept"] == 80
    assert out["weight_about"] == 88 and out["weight_kept_about"] == 80
    assert out["n_about"]["housing"] == 40 and out["n_about"]["transport"] == 4
    assert not out["passes_second"] and out["tvd"] <= 0.10
    assert out["issues_over_limit"] == ["housing", "transport"]
    assert out["small_categories"] == ["transport"]
    # Housing is not small, so this failure does not rest on small categories alone.
    assert out["fails_only_on_small_categories"] is False


def test_report_pools_cities_by_weight():
    """Point 4 of the second check: the same two figures pooled across cities, so a filter that
    skews every city the same small way shows. Cities count by their labeled items."""
    big = [_row("housing", "yes")] * 6 + [_row("safety", "yes")] * 4
    small = [_row("housing", "yes")] * 5 + [_row("safety", "yes")] * 5
    kept_big = [True] * 6 + [True, True, False, False]  # drops half of safety
    kept_small = [True] * 10
    res = {
        "a": {
            "none": pilot.evaluate(big, np.full(10, 30.0), [True] * 10, CODERS, **LIMITS),
            "d1": pilot.evaluate(big, np.full(10, 30.0), kept_big, CODERS, **LIMITS),
            "d2": pilot.evaluate(big, np.full(10, 30.0), kept_big, CODERS, **LIMITS),
        },
        "b": {
            "none": pilot.evaluate(small, np.full(10, 10.0), [True] * 10, CODERS, **LIMITS),
            "d1": pilot.evaluate(small, np.full(10, 10.0), kept_small, CODERS, **LIMITS),
            "d2": pilot.evaluate(small, np.full(10, 10.0), kept_small, CODERS, **LIMITS),
        },
    }
    pooled = pilot.pooled(res, "d1")
    # All about-city weight: housing 180+50, safety 120+50 of 400. Kept: housing 230, safety 110.
    assert abs(pooled["mix_all"]["safety"] - 170 / 400) < 1e-6
    assert abs(pooled["mix_kept"]["safety"] - 110 / 340) < 1e-6
    assert abs(pooled["tvd"] - abs(110 / 340 - 170 / 400)) < 1e-6
    assert abs(pooled["share_kept"] - 340 / 400) < 1e-6 and pooled["recall_about"] == 0.85
    assert pooled["largest_issue"] in ("housing", "safety")
    text = pilot.report(res, {})
    assert "Pooled over the coded cities" in text
    # Results written before the weights were kept cannot be pooled, and the report says so.
    old = {
        c: {r: {k: v for k, v in x.items() if not k.startswith("weight")} for r, x in v.items()}
        for c, v in res.items()
    }
    assert pilot.pooled(old, "d1") is None
    assert "run the pilot step again" in pilot.report(old, {})


def test_report_states_its_limits_and_reads_the_count_gates():
    rows = [_row("housing", "yes")] * 10
    one = pilot.evaluate(rows, np.ones(10), [True] * 10, CODERS, **LIMITS)
    res = {"x": {"none": one, "d1": one, "d2": one}}
    row = {"outlets_min_now": "4", "median_items_now": "400"}
    for rule in ("d1", "d2"):
        row[f"outlets_min_{rule}_rerun"] = "4"
        row[f"median_items_{rule}_rerun"] = "400"
    text = pilot.report(res, {"x": row})
    assert "| Count checks on a rerun's draw (estimate) | 1 | 1 | 1 |" in text
    # The gate values come from gates.yml, not from the pilot module.
    strict = pilot.report(res, {"x": row}, min_outlets=5, min_median_items=300)
    assert "| Count checks on a rerun's draw (estimate) | 0 | 0 | 0 |" in strict
    for phrase in ("kappa", "pages could be read", "estimate", "small categor"):
        assert phrase in text
    # Without the counts file the count rows say so instead of showing zeros.
    assert "| Count checks on a rerun's draw (estimate) | n/a | n/a | n/a |" in pilot.report(
        res, {}
    )


def test_refill_uses_the_known_count_when_every_article_was_sampled():
    """The count checks were first estimated by hand-run SQL that, for an outlet-month with
    fewer than 20 sampled items, used the outlet's kept share over all months. But such a month
    was sampled whole (every cap is 20 or more), so its count under a rule is known."""
    assert pilot.refill(available=12, sampled=12, kept=3, cap=67) == 3
    assert pilot.refill(available=12, sampled=12, kept=0, cap=67) == 0
    # A capped month: the kept share of the sample applied to all articles, capped again.
    assert pilot.refill(available=400, sampled=100, kept=10, cap=100) == 40
    assert pilot.refill(available=400, sampled=100, kept=40, cap=100) == 100
    # Never below what the sample already holds, and nothing from nothing.
    assert pilot.refill(available=101, sampled=100, kept=99, cap=100) == 100
    assert pilot.refill(available=150, sampled=100, kept=1, cap=100) == 2  # 1.5 rounds up
    assert pilot.refill(available=0, sampled=0, kept=0, cap=100) == 0


def _count_case():
    months = ["2020-01", "2020-02", "2020-03"]
    items, flags = [], {}

    def add(outlet, month, d1s):
        for i, d1 in enumerate(d1s):
            iid = f"{outlet}-{month}-{i}"
            items.append({"city": "x", "outlet": outlet, "month": month, "item_id": iid})
            flags[("x", iid)] = (d1, False)

    for m in months:  # outlet a: 8 articles a month, capped at 4, half kept by D1
        add("a", m, [True, True, False, False])
    add("b", "2020-01", [True, False])  # outlet b: thin and sampled whole
    add("b", "2020-02", [False, False])
    available = {("x", "a", m): 8 for m in months}
    available |= {("x", "b", "2020-01"): 2, ("x", "b", "2020-02"): 2}
    return items, flags, available, months


def test_count_checks_follow_the_gate_measures():
    items, flags, available, months = _count_case()
    r = pilot.count_checks(items, flags, available, {"x": 4}, months, "2020-01")["x"]
    # Today: 6, 6 and 4 items a month from 2, 2 and 1 outlets.
    assert (r["outlets_min_now"], r["median_items_now"], r["items_now"]) == (1, 6, 16)
    # D1 on the sample: a keeps 2 a month, b keeps 1 then 0.
    got = (r["outlets_min_d1_sample"], r["median_items_d1_sample"], r["items_d1_sample"])
    assert got == (1, 2, 7)
    # D1 on a rerun: a refills to its cap of 4 (8 * 2 / 4); b's counts are known, 1 and 0.
    got = (r["outlets_min_d1_rerun"], r["median_items_d1_rerun"], r["items_d1_rerun"])
    assert got == (1, 4, 13)
    assert (r["outlets_min_d2_rerun"], r["median_items_d2_rerun"], r["items_d2_rerun"]) == (0, 0, 0)
    # Months before the gate's start are not counted.
    late = pilot.count_checks(items, flags, available, {"x": 4}, months, "2020-02")["x"]
    assert late["items_now"] == 10 and late["median_items_now"] == 5
    assert list(r) == pilot.COUNT_FIELDS


def test_flag_tally_counts_rows_that_break_the_rules_as_written():
    t = pilot.tally_flags(
        [
            (4, 2, True, True, False),  # two of four mentions in the city: D2 keeps it
            (3, 0, False, False, False),  # the record read has no in-city mention
            (0, 0, False, False, True),  # no record matched the address
        ]
    )
    assert t == {
        "rows": 3,
        "no_match": 1,
        "no_in_city": 2,
        "d1": 1,
        "d2": 1,
        "d1_without_in_city": 0,
        "d2_not_as_written": 0,
    }
    # Two of five mentions is under half, and a first mention in the city needs one.
    assert pilot.tally_flags([(5, 2, True, True, False)])["d2_not_as_written"] == 1
    assert pilot.tally_flags([(5, 3, False, False, False)])["d2_not_as_written"] == 1
    assert pilot.tally_flags([(2, 0, True, False, False)])["d1_without_in_city"] == 1


def _counts_rows(docs):
    import csv

    with (docs / "pilot_d_counts.csv").open(encoding="utf-8") as f:
        return {r["city"]: r for r in csv.DictReader(f)}


def test_pilot_step_writes_the_count_checks_and_keeps_other_cities_rows(tmp_path, monkeypatch):
    import json

    run, _, docs, _ = _pilot_folder(tmp_path, monkeypatch)
    docs.mkdir()
    stale = dict.fromkeys(pilot.COUNT_FIELDS, "1")
    (docs / "pilot_d_counts.csv").write_text(
        ",".join(pilot.COUNT_FIELDS)
        + "\n"
        + ",".join({**stale, "city": "x"}.values())
        + "\n"
        + ",".join({**stale, "city": "z"}.values())
        + "\n"
    )
    run.step_pilot(_pilot_args())
    rows = _counts_rows(docs)
    assert list(rows) == ["x", "z"] and rows["z"]["items_now"] == "1"
    x = rows["x"]
    # 2,500 items a month from one outlet; D1 drops one item of the second month.
    assert (x["outlets_min_now"], x["median_items_now"], x["items_now"]) == ("1", "2500", "5000")
    assert (x["median_items_d1_sample"], x["items_d1_sample"]) == ("2499.5", "4999")
    assert (x["median_items_d1_rerun"], x["items_d1_rerun"]) == ("2499.5", "4999")
    assert (x["outlets_min_d2_rerun"], x["items_d2_rerun"]) == ("0", "0")
    out = json.loads((docs / "pilot_d_t.json").read_text())
    assert out["flags"] == {
        "rows": 5000,
        "no_match": 0,
        "no_in_city": 0,
        "d1": 4999,
        "d2": 0,
        "d1_without_in_city": 0,
        "d2_not_as_written": 0,
    }
    text = (docs / "pilot_d_summary.md").read_text()
    assert "| Count checks on a rerun's draw (estimate) | 0 | 0 | 0 |" in text  # one outlet
    assert "| Items with a flag row | 5000 |" in text


def test_an_all_cities_run_leaves_the_test_cities_count_rows_to_the_test_run(tmp_path, monkeypatch):
    """The test cities' kept results come from the test run (decision of 2026-12-11), so their
    count rows do too, whichever order the two pilot runs happen in."""
    run, _, docs, _ = _pilot_folder(tmp_path, monkeypatch, cities=("x", "london"), tag="all")
    run.step_pilot(_pilot_args("all"))
    assert list(_counts_rows(docs)) == ["x"]
    _pilot_folder(tmp_path, monkeypatch, cities=("london",), tag="test")
    run.step_pilot(_pilot_args("test"))
    assert list(_counts_rows(docs)) == ["london", "x"]
    # The all-cities run again, on its own labeled items (the helper above swapped them for
    # the test run's).
    _pilot_folder(tmp_path, monkeypatch, cities=("x", "london"), tag="all")
    run.step_pilot(_pilot_args("all"))
    assert list(_counts_rows(docs)) == ["london", "x"]


def test_pilot_refuses_flags_that_do_not_follow_the_rules(tmp_path, monkeypatch):
    """D2 needs two in-city mentions. A table that says D2 keeps an item with one was not
    built by the rule as written, and nothing should be measured from it."""
    import pytest

    run, _, docs, _ = _pilot_folder(tmp_path, monkeypatch, d2=True, n_in=1)
    with pytest.raises(SystemExit, match="d2"):
        run.step_pilot(_pilot_args())
    assert not (docs / "pilot_d_t.json").exists()


def test_pilot_fetches_the_monthly_counts_once_and_needs_the_pulls_record(tmp_path, monkeypatch):
    import pytest

    run, work, docs, _ = _pilot_folder(tmp_path, monkeypatch)
    kept = (work / "monthly_t.csv.gz").read_bytes()
    (work / "monthly_t.csv.gz").unlink()
    asked = []

    class Lists:
        def download(self, table, out):
            asked.append(table)
            out.write_bytes(kept)
            return 2

    monkeypatch.setattr(run, "bq_client", lambda c: Lists())
    run.step_pilot(_pilot_args())
    assert len(asked) == 1 and asked[0].endswith("monthly_t")
    assert _counts_rows(docs)["x"]["items_now"] == "5000"
    # A record without the months: they are read off the monthly counts instead.
    (work / "sample_t.json").write_text('{"caps": {"x": 2500}}')
    run.step_pilot(_pilot_args())
    assert _counts_rows(docs)["x"]["median_items_now"] == "2500"
    # The caps come from the pull's own record, not from today's panel.
    (work / "sample_t.json").unlink()
    (docs / "pilot_d_t.json").unlink()
    with pytest.raises(SystemExit, match="sample_t.json"):
        run.step_pilot(_pilot_args())
    assert not (docs / "pilot_d_t.json").exists()


MEASURES = ("outlets_min", "median_items", "items")


def test_a_rerun_estimate_never_falls_below_what_the_sample_already_holds():
    """A rerun refills each outlet-month's cap from the articles the rule keeps. Where every
    article was sampled the count is known, and a capped month can only gain. So an outlet has
    items in a rerun month exactly when it has kept items in the sample, and no rerun figure is
    below the sample's or above today's."""
    import csv

    with (SQL_FILE.parent / "pilot_d_counts.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    # One row for each city with an outlet in its panel, and none for a city without one:
    # the panel review left Alexandria and Valencia (Venezuela) no outlet.
    panels = json.loads((INPUTS / "panels.json").read_text(encoding="utf-8"))
    assert sorted(r["city"] for r in rows) == sorted(c for c, outlets in panels.items() if outlets)
    bad = []
    for r in rows:
        for rule in ("d1", "d2"):
            for k in MEASURES:
                sample, rerun = float(r[f"{k}_{rule}_sample"]), float(r[f"{k}_{rule}_rerun"])
                ok = sample <= rerun <= float(r[f"{k}_now"])
                if k == "outlets_min":
                    ok = ok and rerun == sample
                if not ok:
                    bad.append((r["city"], rule, k, sample, rerun))
    assert not bad


# -- break pass on the score fix, carried to the pilot (Dec 13) -----------------------------------
def test_pilot_counts_a_pruned_language_in_the_small_group(tmp_path, monkeypatch):
    """Madrid on 2026-12-12: a prune took a language out of the city's labeled items after the
    draw. The sample rows drawn in that language's group then have no labeled items to be
    weighted against, and the pilot divided by zero as the score did. They count in the group
    their language has among the labeled items now, the small-language group."""
    import json

    run, _, docs, sample = _pilot_folder(tmp_path, monkeypatch)
    pool = run._labeled("t")
    for x in pool[4:]:
        x["lang"] = "spa"  # the city's labeled items are Spanish now, bar the four coded ones
    assert {r["lang_group"] for r in sample} == {"eng"}  # as drawn, before the prune
    run.step_pilot(_pilot_args())
    res = json.loads((docs / "pilot_d_t.json").read_text())["cities"]["x"]
    assert res["none"]["n_items"] == 4 and res["d1"]["n_kept"] == 3


def test_pilot_leaves_out_a_city_whose_sample_is_not_among_the_labeled_items(
    tmp_path, monkeypatch, capsys
):
    """A sample row that is not one of the city's labeled items (the sample and the labels are
    not from the same pull, or a label was lost) was weighted against items it was not drawn
    from. The city is left out and named, as `news score` leaves it out, and the other city is
    still scored."""
    import json

    run, _, docs, sample = _pilot_folder(tmp_path, monkeypatch, cities=("x", "y"))
    pool = run._labeled("t")
    gone = {r["item_id"] for r in sample if r["city"] == "x"}
    kept = [x for x in pool if x["item_id"] not in gone]
    monkeypatch.setattr(run, "_labeled", lambda tag: kept)
    run.step_pilot(_pilot_args())
    out = capsys.readouterr().out
    assert "not among the labeled items: x (4 items)" in out
    assert set(json.loads((docs / "pilot_d_t.json").read_text())["cities"]) == {"y"}


def test_a_rerun_removes_the_count_row_of_a_city_with_no_labeled_item_left(
    tmp_path, monkeypatch, capsys
):
    """Alexandria and Valencia on 2026-12-13: the panel review left them no outlet, so the pull
    has no labeled item of theirs any more. The rerun wrote no row for them and kept the old
    one, which still said three outlets and 265 and 459 items a month. A city the pull covers
    has this run's row or none; a city of another pull keeps its row."""
    run, _, docs, sample = _pilot_folder(tmp_path, monkeypatch, cities=("x", "y"))
    docs.mkdir()
    other = {**dict.fromkeys(pilot.COUNT_FIELDS, "1"), "city": "z"}  # not in this pull's record
    (docs / "pilot_d_counts.csv").write_text(
        ",".join(pilot.COUNT_FIELDS) + "\n" + ",".join(other.values()) + "\n"
    )
    run.step_pilot(_pilot_args())
    assert list(_counts_rows(docs)) == ["x", "y", "z"]
    pool = run._labeled("t")
    monkeypatch.setattr(run, "_labeled", lambda tag: [x for x in pool if x["city"] == "x"])
    left = [dict(r) for r in sample if r["city"] == "x"]
    monkeypatch.setattr(run, "_validation_sample", lambda tag: [dict(r) for r in left])
    capsys.readouterr()
    run.step_pilot(_pilot_args())
    rows = _counts_rows(docs)
    assert list(rows) == ["x", "z"] and rows["z"]["items_now"] == "1"
    assert "no labeled item left: y" in capsys.readouterr().out
    assert set(json.loads((docs / "pilot_d_t.json").read_text())["cities"]) == {"x"}


def test_a_test_run_does_not_remove_another_runs_count_rows(tmp_path, monkeypatch):
    """The all-cities pull's record names the test cities too. Its run leaves their rows to the
    test run, also when it has no labeled item of theirs."""
    run, _, docs, _ = _pilot_folder(tmp_path, monkeypatch, cities=("london",), tag="test")
    run.step_pilot(_pilot_args("test"))
    _pilot_folder(tmp_path, monkeypatch, cities=("x", "london"), tag="all")
    pool = run._labeled("all")
    monkeypatch.setattr(run, "_labeled", lambda tag: [x for x in pool if x["city"] == "x"])
    run.step_pilot(_pilot_args("all"))
    assert list(_counts_rows(docs)) == ["london", "x"]
