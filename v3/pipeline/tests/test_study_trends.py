"""The study's raw Trends downloads are the ones behind its published search table."""

import csv
import hashlib
import json
import math
import re
from pathlib import Path

from och_pipeline.search_shares import cell_value, ratios_to_reference
from och_pipeline.study import load

RAW = load.TRENDS_RAW
DATA = Path(__file__).resolve().parents[2] / "data"


def test_every_raw_file_matches_its_hash():
    listed = dict(re.findall(r"`([^`]+)` ([0-9a-f]{64})", (RAW / "SOURCE.md").read_text()))
    on_disk = {p.name for p in RAW.iterdir()} - {"SOURCE.md"}
    assert set(listed) == on_disk
    for name, digest in listed.items():
        assert hashlib.sha256((RAW / name).read_bytes()).hexdigest() == digest, name


def _order(note: str) -> list[str]:
    return re.search(r"request \w+ \(([^)]+)\)", note).group(1).split("+")


def test_long_table_is_the_raw_csvs():
    want: dict[tuple[str, str], dict[str, dict[str, float]]] = {}
    with (RAW / "manifest.csv").open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            name = Path(row["path"]).name
            city, req, stamp = name[:-4].split("_")
            cats = _order(row["note"])
            lines = (RAW / name).read_text(encoding="utf-8").splitlines()
            body = [ln.split(",") for ln in lines[3:] if ln]
            want[(city, req, stamp)] = {
                b[0]: {c: cell_value(v) for c, v in zip(cats, b[1:], strict=True)} for b in body
            }
    got: dict[tuple[str, str], dict[str, dict[str, float]]] = {}
    with (RAW / "trends_raw_long.csv").open(encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            key = (r["city"], r["request"], r["download_id"])
            got.setdefault(key, {}).setdefault(r["month"], {})[r["category"]] = float(
                r["raw_value"]
            )
    assert got == want


def test_raw_downloads_reproduce_the_studys_ratios():
    raw = load.trends_downloads()
    checked = 0
    for r in load.search_rows():
        req = r["source_request"].split("+")[0]
        mine = ratios_to_reference(raw[(r["city"], req)], "economy")[r["category"]][r["month"]]
        if math.isnan(r["ratio_to_economy"]):
            assert mine is None
        else:
            assert math.isclose(mine, r["ratio_to_economy"], rel_tol=1e-6, abs_tol=1e-9)
            checked += 1
    assert checked > 9_000  # 9,864 defined ratios across the three cities


def test_study_search_files_carry_the_index_only_where_it_is_fine_enough():
    import statistics

    from och_pipeline.search import config as search_config

    floor = search_config.pulls()["index_min_median"]
    raw = load.trends_downloads()
    with_index = {}
    for city, code in (("hong-kong", "hk"), ("new-york", "nyc"), ("london", "london")):
        doc = json.loads((DATA / "search" / f"{city}.json").read_text(encoding="utf-8"))
        for k, c in doc["categories"].items():
            req = c["request"].split("+")[0]
            vals = [
                sum(d[m][k] for d in raw[(code, req)]) / len(raw[(code, req)])
                for m in raw[(code, req)][0]
            ]
            assert ("index" in c) == (statistics.median(vals) >= floor), (city, k)
            assert ("index" in c) == ("index_pull_sd" in c)
            if "index" in c:
                assert len(c["index"]) == len(doc["months"])
                with_index.setdefault(city, []).append(k)
    assert with_index == {"london": ["safety", "economy", "health"]}
