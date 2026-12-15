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
    """A set's index comes from its own request once that request has enough downloads at or
    before the staging point, else from the study's request, and is kept only where its
    median is at least the floor. London has no requests of its own, so it reads the study's.
    """
    import statistics

    from och_pipeline.search import build as search_build
    from och_pipeline.search import config as search_config
    from och_pipeline.search import plan as search_plan

    floor = search_config.pulls()["index_min_median"]
    raw = load.trends_downloads()
    own_sets = search_plan.study_index_sets()
    with_index = {}
    for city, code in (("hong-kong", "hk"), ("new-york", "nyc"), ("london", "london")):
        doc = json.loads((DATA / "search" / f"{city}.json").read_text(encoding="utf-8"))
        geo, _, items = own_sets.get(city, (None, None, {}))
        for k, c in doc["categories"].items():
            req = c["request"].split("+")[0]
            own = search_build.staged_every_index_pull(geo, k, items[k]) if geo else []
            if own and search_build.enough_pulls(own):
                source, downloads = f"S-{k}", [x.download.values for x in own]
            else:
                source, downloads = req, raw[(code, req)]
            vals = [sum(d[m][k] for d in downloads) / len(downloads) for m in doc["months"]]
            assert ("index" in c) == (statistics.median(vals) >= floor), (city, k)
            assert ("index" in c) == ("index_pull_sd" in c) == ("index_request" in c), (city, k)
            if "index" in c:
                assert c["index_request"] == source, (city, k)
                assert len(c["index"]) == len(doc["months"])
                assert [round(v, 6) for v in vals] == [round(v, 6) for v in c["index"]], (city, k)
                with_index.setdefault(city, []).append(k)
    assert with_index["london"] == ["safety", "economy", "health"]
    # Hong Kong and New York: the study's requests are too coarse for every set (Economy sets
    # their scale), so a set there has an index only from a request of its own.
    for city in ("hong-kong", "new-york"):
        doc = json.loads((DATA / "search" / f"{city}.json").read_text(encoding="utf-8"))
        for k in with_index.get(city, []):
            assert doc["categories"][k]["index_request"] == f"S-{k}", (city, k)
