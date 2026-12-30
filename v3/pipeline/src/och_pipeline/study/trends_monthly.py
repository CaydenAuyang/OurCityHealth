"""The study cities' search shares, month by month.

DECISIONS.md, "Hong Kong and New York are pulled monthly, with the study's requests and the
study's arithmetic" (2026-12-30).

Three things live here.

``table`` is the study's own Google Trends arithmetic (its ``src/trends/build_trends.py``,
Appendix B of its methodology), written again so that it can run on downloads the study never
made. A test holds it to the study's published table, row by row.

``agreement`` sets a table computed from new downloads against the study's published one, by
the pass lines in ``config/search/pulls.yml``. The lines were written before any download of
these requests existed for v3, and nothing here is fitted to a result.

``read`` finds a study city's three requests in the pipeline's raw folder, takes the newest
range in which all three have enough downloads and computes the table from it.
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from ..periods import month_index, month_text
from ..search import build as search_build
from ..search import config as search_config
from ..search import plan as search_plan
from . import load

REFERENCE = "economy"
# The order the study's script holds its twelve sets in. A share's denominator is summed in
# this order, and the published table lists a city's rows in it.
CATEGORIES = (
    "safety",
    "economy",
    "housing",
    "transport",
    "environment",
    "health",
    "education",
    "cost_of_living",
    "governance",
    "culture",
    "technology",
    "community",
)
# The study's line for its own sparse flag (not v3's gate, which reads zero_month_flag).
SPARSE_ABOVE = 0.10

DownloadValues = Mapping[str, Mapping[str, float]]  # month -> {set -> value}


def source_requests(requests: Mapping[str, Sequence[str]]) -> dict[str, str]:
    """The request each set's ratio is taken from: the first that holds it. Safety is in A and
    in C and comes from A; the reference is in every request and has no one source."""
    out: dict[str, str] = {}
    for req in sorted(requests):
        for cat in requests[req]:
            if cat != REFERENCE and cat not in out:
                out[cat] = req
    return out


def _zero_share(download: DownloadValues, cat: str) -> float:
    return sum(1 for row in download.values() if row[cat] == 0) / len(download)


def table(
    code: str,
    downloads: Mapping[str, Sequence[DownloadValues]],
    requests: Mapping[str, Sequence[str]],
) -> list[dict]:
    """The study's table for one city, from its downloads: one row for each set and month, in
    the shape of ``load.search_rows()`` (a ratio or share that is not defined is NaN).

    ``downloads`` maps a request to its downloads, each month -> {set -> value} with "<1"
    already 0.5. ``requests`` maps a request to the sets it holds.

    The study's rules, in its words:
      - Inside each download every set is divided by Economy in the same month. If Economy
        reads 0 the ratio is left missing.
      - Each ratio is averaged across the downloads of the same request. Economy's own ratio
        is 1 where every request has a download that defines it.
      - share = ratio / sum of the twelve ratios. If any of the twelve is missing, all twelve
        shares are missing for that month.
      - A zero month is a month the set read zero in at least one download used.
    """
    if set(requests) != set(downloads) or any(not downloads[r] for r in requests):
        raise ValueError(f"{code}: every one of the requests {sorted(requests)} needs a download")
    sets = {c for cats in requests.values() for c in cats}
    if sets != set(CATEGORIES):
        raise ValueError(f"{code}: the requests hold {sorted(sets)}, not the study's twelve sets")
    source = source_requests(requests)
    months = sorted({m for dls in downloads.values() for dl in dls for m in dl})

    def cell(req: str, cat: str, month: str) -> tuple[float, int, int]:
        """(mean ratio or NaN, downloads that define it, downloads in which the set reads 0)"""
        ratios, zeros = [], 0
        for dl in downloads[req]:
            row = dl.get(month)
            if row is None:
                continue
            zeros += row[cat] == 0
            if row[REFERENCE] > 0:
                ratios.append(row[cat] / row[REFERENCE])
        return (sum(ratios) / len(ratios) if ratios else math.nan), len(ratios), zeros

    per: dict[str, dict[str, tuple[float, int, int]]] = {}
    for cat in CATEGORIES:
        per[cat] = {}
        for month in months:
            if cat == REFERENCE:
                cells = [cell(req, REFERENCE, month) for req in sorted(requests)]
                n = min(c[1] for c in cells)
                per[cat][month] = (1.0 if n >= 1 else math.nan, n, sum(c[2] for c in cells))
            else:
                per[cat][month] = cell(source[cat], cat, month)

    sparse: dict[str, int] = {}
    for cat in CATEGORIES:
        reqs = sorted(requests) if cat == REFERENCE else [source[cat]]
        by_req = [statistics.fmean(_zero_share(dl, cat) for dl in downloads[r]) for r in reqs]
        sparse[cat] = int(max(by_req) > SPARSE_ABOVE)

    rows = []
    totals = {}
    for month in months:
        ratios = [per[cat][month][0] for cat in CATEGORIES]
        totals[month] = math.nan if any(math.isnan(r) for r in ratios) else sum(ratios)
    for cat in CATEGORIES:
        for month in months:
            ratio, n, zeros = per[cat][month]
            total = totals[month]
            defined = not math.isnan(total)
            rows.append(
                {
                    "city": code,
                    "month": month,
                    "category": cat,
                    "ratio_to_economy": ratio,
                    "share": ratio / total if defined else math.nan,
                    "n_downloads": n,
                    "sparse_flag": sparse[cat],
                    "zero_month_flag": int(zeros >= 1),
                    "n_zero_downloads": zeros,
                    "source_request": "+".join(sorted(requests))
                    if cat == REFERENCE
                    else source[cat],
                    "shares_defined": int(defined),
                }
            )
    return rows


# ------------------------------------------------------------------ old against new
def lines() -> dict:
    """The pass lines, as pulls.yml holds them."""
    a = search_config.pulls()["study_monthly"]["agreement"]
    out = {
        "average_months": int(a["average_months"]),
        "min_correlation": float(a["min_correlation"]),
        "max_mean_difference": float(a["max_mean_difference"]),
    }
    if not (
        out["average_months"] >= 1
        and 0 < out["min_correlation"] <= 1
        and 0 < out["max_mean_difference"] < 1
    ):
        raise ValueError(f"study_monthly.agreement in config/search/pulls.yml is not usable: {a}")
    for k in ("min_correlation", "max_mean_difference"):
        # The figures are stored to four decimals and judged as stored (``_cut``, ``_away``).
        if abs(out[k] * _GRID - round(out[k] * _GRID)) > _NOISE:
            raise ValueError(
                f"study_monthly.agreement.{k} in config/search/pulls.yml has more than four "
                f"decimals ({a[k]}); the comparison's figures are stored to four"
            )
    return out


def _shares(rows: Sequence[Mapping], cat: str) -> dict[int, float]:
    return {
        month_index(r["month"]): r["share"]
        for r in rows
        if r["category"] == cat and not math.isnan(r["share"])
    }


def _pearson(x: Sequence[float], y: Sequence[float]) -> float | None:
    if len(x) < 3 or statistics.pstdev(x) == 0 or statistics.pstdev(y) == 0:
        return None
    return statistics.correlation(x, y)


# The comparison's two figures are stored to four decimals and judged as stored, so a reader
# who applies the lines to the file gets the answer the build got. Stored that way a figure
# must never read better than the true one: rounded to the nearest, a correlation of 0.89996
# was stored as 0.9 and passed a line that says "at least 0.90" (break pass, 2026-12-30). So
# a correlation is cut, never rounded up, and a ratio of means is taken away from 1. The lines
# have at most four decimals, so cutting never fails a figure that is on or inside its line.
# (The small allowance is for the arithmetic: a ratio of exactly 1.1 computes as
# 1.1000000000000003, and a series set against itself correlates at 0.9999999999999998.)
_GRID = 10_000
_NOISE = 1e-6  # in units of the last stored decimal


def _cut(x: float | None) -> float | None:
    """A correlation as it is stored: to four decimals, never above the true figure."""
    if x is None or not math.isfinite(x):
        return None
    return math.floor(x * _GRID + _NOISE) / _GRID


def _away(x: float | None) -> float | None:
    """A ratio of mean shares as it is stored: to four decimals, never nearer 1 than the
    true figure."""
    if x is None or not math.isfinite(x):
        return None
    if x >= 1:
        return math.ceil(x * _GRID - _NOISE) / _GRID
    return math.floor(x * _GRID + _NOISE) / _GRID


def agreement(
    old: Sequence[Mapping], new: Sequence[Mapping], sets: Sequence[str], rule: Mapping
) -> dict:
    """How the new table agrees with the study's, for each of ``sets``, by ``rule``.

    Compared over the months for which both tables have shares. The two series are averaged
    over ``average_months`` calendar months in a row (an average is made only where both have
    every one of those months) and the averages correlated; the mean shares over the common
    months are set against each other. A set passes when the correlation is at least
    ``min_correlation`` and the new mean differs from the study's by at most
    ``max_mean_difference`` of it. Both are read off the figures as they are stored, to four
    decimals, so a reader who applies the lines to the file gets the same answer; and they
    are stored so that neither reads better than the true figure (``_cut``, ``_away``). A set
    with too few months to make three averages, or with no movement to correlate, does not
    pass.
    """
    k = int(rule["average_months"])
    out_sets: dict[str, dict] = {}
    first = last = None
    n_common = 0
    for cat in sets:
        a, b = _shares(old, cat), _shares(new, cat)
        common = sorted(set(a) & set(b))
        if common:
            first = common[0] if first is None else min(first, common[0])
            last = common[-1] if last is None else max(last, common[-1])
            n_common = max(n_common, len(common))
        have = set(common)
        ends = [m for m in common if all(m - i in have for i in range(k))]
        xa = [sum(a[m - i] for i in range(k)) / k for m in ends]
        xb = [sum(b[m - i] for i in range(k)) / k for m in ends]
        r = _pearson(xa, xb)
        mean_old = statistics.fmean(a[m] for m in common) if common else None
        mean_new = statistics.fmean(b[m] for m in common) if common else None
        ratio = mean_new / mean_old if mean_old else None
        stored_r, stored_ratio = _cut(r), _away(ratio)
        ok = (
            stored_r is not None
            and stored_ratio is not None
            and stored_r >= rule["min_correlation"]
            and abs(stored_ratio - 1) <= rule["max_mean_difference"] + 1e-12
        )
        out_sets[cat] = {
            "months_compared": len(common),
            "averages_compared": len(ends),
            "correlation": stored_r,
            "mean_ratio": stored_ratio,
            "passes": bool(ok),
        }
    return {
        "compared_with": "search_attention_monthly.csv",
        "months": [month_text(first), month_text(last)] if first is not None else None,
        "average_months": k,
        "min_correlation": rule["min_correlation"],
        "max_mean_difference": rule["max_mean_difference"],
        "sets": out_sets,
        "passes": bool(out_sets) and all(s["passes"] for s in out_sets.values()),
    }


def missed(agree: Mapping, names: Mapping[str, str] | None = None) -> list[str]:
    """The sets that missed a line, each with the figure it missed by, in words."""
    out = []
    for cat, s in agree["sets"].items():
        if s["passes"]:
            continue
        name = (names or {}).get(cat, cat)
        if s["correlation"] is None or s["mean_ratio"] is None:
            out.append(f"{name} could not be compared ({s['months_compared']} months in common)")
            continue
        parts = []
        if s["correlation"] < agree["min_correlation"]:
            parts.append(f"correlation {s['correlation']:.4f}, line {agree['min_correlation']}")
        if abs(s["mean_ratio"] - 1) > agree["max_mean_difference"] + 1e-12:
            parts.append(
                f"mean share {s['mean_ratio']:.4f} of the study's, line within "
                f"{agree['max_mean_difference']:.0%}"
            )
        out.append(f"{name} ({'; '.join(parts)})")
    return out


# ------------------------------------------------------------------ the pipeline's downloads
def cities() -> dict[str, dict]:
    """city id -> {"code", "geo", "label", "requests": {request: (sets, items)}} for the study
    cities that are pulled monthly, with the study's own requests, term sets and areas."""
    cfg = search_config.pulls().get("study_monthly") or {}
    terms = load.search_term_sets()
    out = {}
    for code, city in (cfg.get("cities") or {}).items():
        out[city] = {
            "code": code,
            "geo": terms["geos"][code],
            "label": terms["geo_labels"][code],
            "requests": {
                req: (list(cats), [terms["sets"][code][c] for c in cats])
                for req, cats in sorted(terms["requests"].items())
            },
        }
    return out


@dataclass(frozen=True)
class Monthly:
    """A study city's downloads of its three requests in the pipeline's raw folder.

    per:     every such download, of any range and however few, by request.
    every:   the same downloads in one list. Read for the start month.
    window:  the newest range in which all three requests have enough downloads, or None.
    pulls:   the downloads of that range, by request. The table is computed from these.
    rows:    the study's table computed from them, or None without a window.
    """

    city: str
    code: str
    per: dict[str, list[search_build.Pull]]
    every: list[search_build.Pull]
    window: str | None
    pulls: dict[str, list[search_build.Pull]]
    rows: list[dict] | None


def read(city: str, raw_dir: Path | None = None, through: str | None = None) -> Monthly | None:
    """The city's monthly downloads up to ``through`` (the staging point when the folder is
    the repository's own), or None for a city that is not pulled monthly."""
    spec = cities().get(city)
    if spec is None:
        return None
    if raw_dir is None:
        raw_dir, through = search_config.RAW_DIR, search_build.staged_through()
    per: dict[str, list[search_build.Pull]] = {}
    for req, (cats, items) in spec["requests"].items():
        job = {
            "id": search_plan.job_id(spec["geo"], req, items),
            "items": items,
            "categories": cats,
        }
        per[req] = search_build.load_pulls(job, raw_dir, through)
    every = [x for req in sorted(per) for x in per[req]]
    # A download read as this city's has to be a download of the area the study pulled.
    elsewhere = sorted({x.download.label for x in every} - {spec["label"]})
    if elsewhere:
        raise ValueError(
            f"{city}: a download of the study's requests names another area {elsewhere}, "
            f"not {spec['label']!r}, the area the study pulled"
        )
    window = search_build.newest_window(per) if every else None
    if window is None:
        return Monthly(city, spec["code"], per, every, None, {}, None)
    pulls = {req: search_build.in_window(v, window) for req, v in per.items()}
    covered = {tuple(sorted(x.download.values)) for v in pulls.values() for x in v}
    if len(covered) != 1:
        raise ValueError(
            f"{city}: the downloads of the range to {window} do not all cover the same months"
        )
    rows = table(
        spec["code"],
        {req: [x.download.values for x in v] for req, v in pulls.items()},
        {req: cats for req, (cats, _items) in spec["requests"].items()},
    )
    return Monthly(city, spec["code"], per, every, window, pulls, rows)
