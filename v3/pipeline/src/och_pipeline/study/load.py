"""Read the study's published files from ``v3/pipeline/inputs/study/``.

The files are byte-for-byte copies of ``data/public/`` in CaydenAuyang/measuring-what-matters
at the commit named in ``inputs/study/MANIFEST.json``. Nothing is fetched and no model is
called. Every loader returns plain Python structures.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
from functools import cache
from pathlib import Path

from ..pairs import OfficialSeries
from ..periods import month_index

INPUTS = Path(__file__).resolve().parents[3] / "inputs" / "study"
# The study's raw Trends downloads (git-ignored in the study repo, copied from the study machine
# on 2026-12-08; hashes in SOURCE.md). Read only for the search index, which the study did not
# publish.
TRENDS_RAW = INPUTS.parent / "study_trends"

Series = dict[int, float]


def path(name: str) -> Path:
    return INPUTS / name


def sha256(name: str) -> str:
    return hashlib.sha256(path(name).read_bytes()).hexdigest()


@cache
def manifest() -> dict:
    return json.loads(path("MANIFEST.json").read_text(encoding="utf-8"))


def _rows(name: str) -> list[dict[str, str]]:
    with path(name).open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _float(text: str) -> float:
    return float(text) if text != "" else math.nan


def _json(name: str):
    return json.loads(path(name).read_text(encoding="utf-8"))


@cache
def results() -> dict:
    """The study's results file: every number it reported."""
    return _json("results.json")


@cache
def official_meta() -> dict[str, dict]:
    return {m["series_id"]: m for m in _json("official_series_meta.json")}


@cache
def validation_summary() -> dict:
    return _json("validation_summary.json")


@cache
def model_versions() -> dict:
    return _json("model_versions.json")


@cache
def search_term_sets() -> dict:
    return _json("search_term_sets.json")


@cache
def outlets() -> list[dict]:
    out = []
    for r in _rows("outlets.csv"):
        out.append({**r, "number_only": r["number_only"] == "True"})
    return out


@cache
def sample_sizes() -> list[dict]:
    out = []
    for r in _rows("sample_sizes.csv"):
        out.append(
            {
                "city": r["city"],
                "outlet": r["outlet"],
                "outlet_name": r["outlet_name"],
                "panel": r["panel"],
                "month": r["month"],
                "n_gdelt_records": int(r["n_gdelt_records"]),
                "n_after_city_filter_and_dedupe": int(r["n_after_city_filter_and_dedupe"]),
                "n_sampled_main_panel": int(r["n_sampled_main_panel"]),
                "n_sampled_all_outlets_check": int(r["n_sampled_all_outlets_check"]),
                "n_labeled_main": int(float(r["n_labeled_main"] or 0)),
                "n_labeled_check": int(float(r["n_labeled_check"] or 0)),
            }
        )
    return out


@cache
def official_rows() -> list[dict]:
    """One dict per official value. ``end`` is the month index the value is matched on.

    Annual Education series are matched to the school year, September to August, so their end
    month is August of the period year (the study's Appendix C).
    """
    out = []
    for r in _rows("official_series.csv"):
        end = month_index(r["period_end_date"])
        window = int(r["window_months"])
        if r["category"] == "education" and r["frequency"] == "A":
            end = month_index(f"{r['period'][:4]}-08")
            window = 12
        out.append(
            {
                "city": r["city"],
                "category": r["category"],
                "role": r["role"],
                "series_id": r["series_id"],
                "component": r["component"],
                "indicator_name": r["indicator_name"],
                "frequency": r["frequency"],
                "period": r["period"],
                "period_end_date": r["period_end_date"],
                "window_months": window,
                "value": _float(r["value"]),
                "unit": r["unit"],
                "worse_when": r["worse_when"],
                "change_rule": r["change_rule"],
                "break_flag": int(r["break_flag"] or 0),
                "break_note": r["break_note"],
                "provisional": int(r["provisional"] or 0),
                "end": end,
            }
        )
    return out


def series_rows(series_id: str) -> list[dict]:
    """Rows of one series that hold a value, in file order."""
    return [
        r for r in official_rows() if r["series_id"] == series_id and not math.isnan(r["value"])
    ]


def official_series(series_id: str, rows: list[dict] | None = None) -> OfficialSeries | None:
    """The series as the pairing code wants it, or None when it has no values.

    ``rows`` replaces the study's rows (Thread 4's refetched series); the study reproduction
    never passes it.
    """
    rows = series_rows(series_id) if rows is None else rows
    if not rows:
        return None
    meta = official_meta().get(series_id, {})
    comps: dict[str, Series] = {}
    flags: dict[str, dict[int, int]] = {}
    for r in sorted(rows, key=lambda r: r["end"]):
        c = comps.setdefault(r["component"], {})
        if r["end"] not in c:  # a repeated end month keeps its first value
            c[r["end"]] = r["value"]
            flags.setdefault(r["component"], {})[r["end"]] = r["break_flag"]
    first = rows[0]
    return OfficialSeries(
        series_id=series_id,
        name=first["indicator_name"],
        frequency=first["frequency"],
        window_months=first["window_months"],
        change_rule=first["change_rule"],
        worse_when=first["worse_when"],
        components=comps,
        break_flags=flags,
        release_lag_months=int(round(float(meta.get("release_lag_months") or 0))),
        breaks=meta.get("breaks") or [],
        status=meta.get("status", "ok"),
    )


@cache
def news_rows(variant: str = "main") -> list[dict]:
    out = []
    for r in _rows("news_attention_monthly.csv"):
        if r["variant"] != variant:
            continue
        out.append(
            {
                "city": r["city"],
                "month": r["month"],
                "category": r["category"],
                "share": _float(r["share"]),
                "neg_share": _float(r["neg_share"]),
                "n_items": int(r["n_items"]),
                "n_outlets": int(r["n_outlets"]),
                "min_items_per_outlet": int(r["min_items_per_outlet"]),
                "missing_main_outlets": [x for x in r["missing_main_outlets"].split(";") if x],
            }
        )
    return out


@cache
def search_rows() -> list[dict]:
    out = []
    for r in _rows("search_attention_monthly.csv"):
        out.append(
            {
                "city": r["city"],
                "month": r["month"],
                "category": r["category"],
                "ratio_to_economy": _float(r["ratio_to_economy"]),
                "share": _float(r["share"]),
                "n_downloads": int(r["n_downloads"]),
                "sparse_flag": int(r["sparse_flag"]),
                "zero_month_flag": int(r["zero_month_flag"]),
                "n_zero_downloads": int(r["n_zero_downloads"]),
                "source_request": r["source_request"],
                "shares_defined": int(r["shares_defined"]),
            }
        )
    return out


@cache
def attention_tables(source: str, measure: str = "share") -> dict[str, dict[str, Series]]:
    """city -> category -> {month index: share between 0 and 1}. Missing shares are left out."""
    rows = news_rows("main") if source == "news" else search_rows()
    key = measure if source == "news" else "share"
    out: dict[str, dict[str, Series]] = {}
    for r in rows:
        v = r[key]
        if not math.isnan(v):
            out.setdefault(r["city"], {}).setdefault(r["category"], {})[month_index(r["month"])] = v
    return out


@cache
def yearly_changes() -> list[dict]:
    """The study's matched yearly changes, in the shape the pooled model takes."""
    out = []
    for r in _rows("yearly_changes.csv"):
        covid = r["covid"] == "True"
        bo = r["brk_official"] == "True"
        ba = r["brk_attention"] == "True"
        out.append(
            {
                "pair": f"{r['city']}|{r['category']}|{r['source']}",
                "city": r["city"],
                "category": r["category"],
                "source": r["source"],
                "freq": r["freq"],
                "t": month_index(r["period_end_month"]),
                "o_raw": float(r["official_change_worse_positive"]),
                "a_raw": float(r["attention_change_points"]),
                "o": float(r["official_change_sd"]),
                "a": float(r["attention_change_sd"]),
                "covid": covid,
                "brk_official": bo,
                "brk_attention": ba,
                "brk_any": covid or bo or ba,
            }
        )
    return out


@cache
def trends_downloads() -> dict[tuple[str, str], list[dict[str, dict[str, float]]]]:
    """(city code, request) -> one mapping per download, month -> {category -> raw value}.

    From the study's own long table of its raw downloads; a "<1" cell is already 0.5 there.
    """
    by: dict[tuple[str, str], dict[str, dict[str, dict[str, float]]]] = {}
    with (TRENDS_RAW / "trends_raw_long.csv").open(encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            dl = by.setdefault((r["city"], r["request"]), {}).setdefault(r["download_id"], {})
            dl.setdefault(r["month"], {})[r["category"]] = float(r["raw_value"])
    return {key: [d[k] for k in sorted(d)] for key, d in by.items()}
