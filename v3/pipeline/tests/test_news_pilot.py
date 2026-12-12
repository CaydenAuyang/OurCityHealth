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
    import argparse
    import csv
    import gzip
    import json

    from och_pipeline.news import run
    from och_pipeline.news.textprep import item_id

    work, docs = tmp_path / "work", tmp_path / "docs"
    work.mkdir()
    monkeypatch.setattr(run, "WORK", work)
    monkeypatch.setattr(run, "DOCS", docs)
    akeys = [f"example.com/a{i}" for i in range(4)]
    ids = [item_id(f"x|{a}") for a in akeys]  # as step_extract names items
    with gzip.open(work / "pilot_d_flags_t.csv.gz", "wt", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["city", "akey", "n_city_level", "n_in_city", "d1", "d2", "no_match"])
        for a, d1 in zip(akeys, [True, True, True, False], strict=True):
            w.writerow(["x", a, 2, 1, d1, False, False])
    abouts = ["yes", "yes", "yes", "no"]
    for role in ("coder_a", "coder_b", "coder_c"):
        with open(work / f"coder_{role}_t.jsonl", "w") as fh:
            for i, ab in zip(ids, abouts, strict=True):
                fh.write(json.dumps({"item_id": i, "category": "housing", "about_city": ab}) + "\n")
    sample = [
        {"item_id": i, "city": "x", "lang_group": "eng", "outlet": "o", "category": "housing"}
        for i in ids
    ]
    pool = [{"city": "x", "lang": "eng", "outlet": "o", "category": "housing"}] * 5000
    monkeypatch.setattr(run, "_validation_sample", lambda tag: [dict(r) for r in sample])
    monkeypatch.setattr(run, "_labeled", lambda tag: pool)
    run.step_pilot(argparse.Namespace(tag="t"))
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
    caps = ",".join(
        f"('{k}',{max(low, math.ceil(per_city / len(v)))})" for k, v in sorted(panels.items())
    )
    assert f"cap INT64>>[{caps}]))" in st["counts"][0]
