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
    """A set's index comes from its own request once that request has enough downloads of one
    range at or before the staging point, else from the request its share comes from, and is
    kept only where its median is at least the floor. The downloads of that request are the
    study's, or v3's own once the file is built from those (Hong Kong and New York, pulled
    monthly). London has no requests of its own, so it reads the study's. The index is
    averaged over downloads of one range, so where that range ends before the file does the
    months after it have no value.
    """
    import statistics

    from och_pipeline.search import build as search_build
    from och_pipeline.search import config as search_config
    from och_pipeline.search import plan as search_plan
    from och_pipeline.study import trends_monthly

    floor = search_config.pulls()["index_min_median"]
    raw = load.trends_downloads()
    own_sets = search_plan.study_index_sets()
    with_index = {}
    for city, code in (("hong-kong", "hk"), ("new-york", "nyc"), ("london", "london")):
        doc = json.loads((DATA / "search" / f"{city}.json").read_text(encoding="utf-8"))
        geo, _, items = own_sets.get(city, (None, None, {}))
        monthly = trends_monthly.read(city) if doc["provenance"]["basis"] == "pipeline" else None
        assert (monthly is not None) == ("2026-10" < doc["months"][-1]), city
        for k, c in doc["categories"].items():
            req = c["request"].split("+")[0]
            own = search_build.staged_every_index_pull(geo, k, items[k]) if geo else []
            own = search_build.complete_pulls(own)  # its newest range with enough pulls
            if own:
                source, downloads = f"S-{k}", [x.download.values for x in own]
            elif monthly:
                source, downloads = req, [x.download.values for x in monthly.pulls[req]]
            else:
                source, downloads = req, raw[(code, req)]
            covered = [m for m in doc["months"] if all(m in d for d in downloads)]
            assert covered and covered == doc["months"][: len(covered)], (city, k)
            vals = [sum(d[m][k] for d in downloads) / len(downloads) for m in covered]
            assert ("index" in c) == (statistics.median(vals) >= floor), (city, k)
            assert ("index" in c) == ("index_pull_sd" in c) == ("index_request" in c), (city, k)
            if "index" in c:
                assert c["index_request"] == source, (city, k)
                assert len(c["index"]) == len(doc["months"])
                got = c["index"][: len(covered)]
                assert [round(v, 6) for v in vals] == [round(v, 6) for v in got], (city, k)
                assert set(c["index"][len(covered) :]) <= {None}, (city, k)
                with_index.setdefault(city, []).append(k)
    assert with_index["london"] == ["safety", "economy", "health"]
    # Hong Kong and New York: the study's requests are too coarse for every set (Economy sets
    # their scale), so a set there has an index only from a request of its own.
    for city in ("hong-kong", "new-york"):
        doc = json.loads((DATA / "search" / f"{city}.json").read_text(encoding="utf-8"))
        for k in with_index.get(city, []):
            assert doc["categories"][k]["index_request"] == f"S-{k}", (city, k)


# ------------------------------------------------------- an index from a request pulled for v3
STUDY_ONLY = "No new data were pulled"
STUDY_FILES = [
    "search_attention_monthly.csv",
    "search_term_sets.json",
    "study_trends/trends_raw_long.csv",
]


def _own_pulls(issue, moments, label="Hong Kong", level=40):
    """Made-up downloads of one Hong Kong set's own request, for every month the study has."""
    from och_pipeline.search.build import Pull
    from och_pipeline.search.trends_csv import Download

    months = sorted({r["month"] for r in load.search_rows() if r["city"] == "hk"})
    out = []
    for n, when in enumerate(moments):
        values = {m: {issue: float(level + (i + n) % 50)} for i, m in enumerate(months)}
        stamp = when.replace("-", "").replace(":", "")
        out.append(
            Pull(
                f"HK_S-{issue}_made-up",
                f"HK_S-{issue}_made-up/{stamp}.csv",
                when,
                Download(items=["made up"], label=label, values=values),
            )
        )
    return out


def _hong_kong_with(monkeypatch, pulls_by_issue):
    """Hong Kong's search file built from the study's table and these one-set downloads, with
    no download of the study's three requests (those have tests of their own in
    test_study_monthly.py, and once a month's are staged the committed file is built from
    them)."""
    from och_pipeline.search import build as search_build
    from och_pipeline.study import build as study_build
    from och_pipeline.study import trends_monthly

    monkeypatch.setattr(
        search_build,
        "staged_every_index_pull",
        lambda geo, issue, item: pulls_by_issue.get(issue, []),
    )
    monkeypatch.setattr(trends_monthly, "read", lambda city: None)
    return study_build.build_search(study_build.Context(), "hk")


def test_a_study_search_file_built_from_the_study_alone_says_so(monkeypatch):
    doc = _hong_kong_with(monkeypatch, {})
    assert STUDY_ONLY in doc["provenance"]["note"]
    assert doc["provenance"]["inputs"] == STUDY_FILES
    assert not any(c.get("index_request", "").startswith("S-") for c in doc["categories"].values())


def test_a_study_search_file_names_the_downloads_an_index_of_its_own_comes_from(monkeypatch):
    """Hong Kong's and New York's sets have one-set requests pulled for v3. Once a set's index
    comes from them, the file holds figures the study did not have: it may not say that no new
    data were pulled, or that its index fields are the study's, and it lists the downloads."""
    pulls = {
        "safety": _own_pulls("safety", ["2026-12-09T10:00:00Z", "2026-12-11T11:00:00Z"]),
        "housing": _own_pulls("housing", ["2026-12-10T10:00:00Z", "2026-12-13T09:00:00Z"]),
    }
    doc = _hong_kong_with(monkeypatch, pulls)
    assert doc["categories"]["safety"]["index_request"] == "S-safety"
    assert doc["categories"]["housing"]["index_request"] == "S-housing"
    p = doc["provenance"]
    assert p["basis"] == "study"
    assert STUDY_ONLY not in p["note"]
    assert "Safety and Housing" in p["note"]
    assert "between 2026-12-09 and 2026-12-13" in p["note"]
    assert "No model was called" in p["note"]
    assert p["inputs"][:3] == STUDY_FILES
    assert p["inputs"][3:] == sorted(
        f"pipeline/inputs/search/raw/{x.path}" for v in pulls.values() for x in v
    )
    # The shares are still the study's, value for value.
    alone = _hong_kong_with(monkeypatch, {})
    for k, c in doc["categories"].items():
        assert c["share"] == alone["categories"][k]["share"], k


def test_a_download_read_only_for_the_start_month_is_listed_too(monkeypatch):
    """One download of a set's own request is not enough for an index and is still read: the
    start month counts every download of the area. The file says so and lists it."""
    pulls = {"safety": _own_pulls("safety", ["2026-12-09T10:00:00Z"])}
    doc = _hong_kong_with(monkeypatch, pulls)
    assert doc["categories"]["safety"].get("index_request") != "S-safety"
    p = doc["provenance"]
    assert STUDY_ONLY not in p["note"]
    assert "start month" in p["note"]
    assert p["inputs"][3:] == [f"pipeline/inputs/search/raw/{pulls['safety'][0].path}"]


def test_a_study_citys_own_download_must_name_the_studys_area(monkeypatch):
    """The study's downloads are of one area. A one-set download of another area, read as the
    same city's, would give it an index and a start month from somewhere else."""
    import pytest

    moments = ["2026-12-09T10:00:00Z", "2026-12-11T11:00:00Z"]
    pulls = {"safety": _own_pulls("safety", moments, label="Guangdong")}
    with pytest.raises(ValueError, match="Guangdong.*Hong Kong"):
        _hong_kong_with(monkeypatch, pulls)
