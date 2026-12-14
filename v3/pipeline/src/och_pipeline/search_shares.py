"""Search attention shares from Google Trends downloads.

Ported from the math in ``src/trends/build_trends.py`` of the fall 2026 study (its Appendix B):

1. A cell shown as "<1" is recorded as 0.5.
2. Inside each downloaded request, every term set is divided by the reference set in the same
   month. If the reference reads 0 the ratio is undefined and left missing.
3. Each ratio is averaged across the downloads of the same request.
4. A month's share is the ratio over the sum of all the ratios. If any ratio is missing, every
   share is missing for that month.
5. A set that reads zero in more than a threshold share of months is sparse. It stays in the
   denominator. No set is dropped or patched.

Not in the study (Cayden, 2026-12-14; ``v3/docs/DECISIONS.md``, "The search line starts where
Google's data for the area starts"): the months are counted from the area's start month, the
first month in which any of its term sets reads above zero in any download (``start_month``).
Google has no numbers for some areas in the early years, and those months are missing data,
not months without searches. Months before the start month are left out (``from_month``).

The set's own index (``index_across_pulls``) is a second form of the same series for the
alignment method: the raw Trends value on the scale of its own request, averaged across pulls
and not divided by any other set, with the spread between pulls. It is not in the study.
"""

from __future__ import annotations

import re
import statistics
from collections.abc import Mapping, Sequence

# [0-9], not \d or float(): those also read digits of other scripts, "1_0", "nan" and "-3".
_WHOLE = re.compile(r"[0-9]{1,3}")


def cell_value(cell: str) -> float:
    """A Trends cell as a number. '<1' is 0.5.

    Trends writes "<1" or a whole number from 0 to 100, and nothing else is read. One cell can
    decide a city under the start-month rule: the first cell above zero is where its series
    starts, and a cell that is neither a reading nor a zero (not a number, below zero) would
    not be counted as a zero month.
    """
    cell = cell.strip()
    if cell == "<1":
        return 0.5
    if not _WHOLE.fullmatch(cell) or int(cell) > 100:
        raise ValueError(f'cell {cell!r} is not "<1" or a whole number from 0 to 100')
    return float(cell)


def ratios_to_reference(
    downloads: Sequence[Mapping[str, Mapping[str, float]]], reference: str
) -> dict[str, dict[str, float | None]]:
    """Mean ratio to the reference set across downloads of one request.

    downloads: one mapping per download, month -> {set name -> value}.
    Returns set name -> {month -> mean ratio, or None when no download defines it}.
    """
    sums: dict[str, dict[str, list[float]]] = {}
    for dl in downloads:
        for month, row in dl.items():
            ref = row.get(reference)
            for name, value in row.items():
                bucket = sums.setdefault(name, {}).setdefault(month, [])
                if ref is not None and ref > 0:
                    bucket.append(value / ref)
    return {
        name: {m: (sum(v) / len(v) if v else None) for m, v in months.items()}
        for name, months in sums.items()
    }


def shares(ratios: Mapping[str, Mapping[str, float | None]]) -> dict[str, dict[str, float | None]]:
    """Each set's ratio over the sum of all ratios, by month. All missing if any is missing."""
    months = sorted({m for r in ratios.values() for m in r})
    out: dict[str, dict[str, float | None]] = {name: {} for name in ratios}
    for m in months:
        vals = {name: r.get(m) for name, r in ratios.items()}
        if any(v is None for v in vals.values()):
            for name in ratios:
                out[name][m] = None
            continue
        total = sum(vals.values())
        for name, v in vals.items():
            out[name][m] = v / total if total > 0 else None
    return out


def start_month(
    downloads: Sequence[Mapping[str, Mapping[str, float]]], names: Sequence[str]
) -> str | None:
    """The first month in which any of the named sets reads above zero in any download, or
    None when no month does. "<1" is a reading (0.5). One rule for every area: nothing here
    can be set for a city."""
    wanted = set(names)
    seen = [
        month
        for dl in downloads
        for month, row in dl.items()
        if any(value is not None and value > 0 for name, value in row.items() if name in wanted)
    ]
    return min(seen) if seen else None


def from_month(
    download: Mapping[str, Mapping[str, float]], start: str | None
) -> dict[str, Mapping[str, float]]:
    """A download without the months before ``start`` (all of it when ``start`` is None)."""
    return {m: row for m, row in download.items() if start is None or m >= start}


def months_between(first: str, last: str) -> int:
    """Months from ``first`` to ``last`` ("YYYY-MM"), both included."""
    return (int(last[:4]) - int(first[:4])) * 12 + int(last[5:7]) - int(first[5:7]) + 1


def zero_month_share(downloads: Sequence[Mapping[str, Mapping[str, float]]], name: str) -> float:
    """Share of months in which the set read zero in at least one download."""
    months = sorted({m for dl in downloads for m in dl})
    if not months:
        return 0.0
    zero = sum(1 for m in months if any(dl.get(m, {}).get(name) == 0 for dl in downloads))
    return zero / len(months)


def index_across_pulls(
    downloads: Sequence[Mapping[str, Mapping[str, float]]], name: str
) -> tuple[dict[str, float | None], dict[str, float | None]]:
    """A set's own Trends value by month: the mean across downloads and the sample standard
    deviation across downloads (None with fewer than two downloads for that month)."""
    months = sorted({m for dl in downloads for m in dl})
    mean: dict[str, float | None] = {}
    sd: dict[str, float | None] = {}
    for m in months:
        vals = [dl[m][name] for dl in downloads if m in dl and dl[m].get(name) is not None]
        mean[m] = sum(vals) / len(vals) if vals else None
        sd[m] = statistics.stdev(vals) if len(vals) >= 2 else None
    return mean, sd


def index_fine_enough(mean: Mapping[str, float | None], min_median: float) -> bool:
    """Whether a set's own index moves in steps small enough to read: its median monthly value
    is at least ``min_median`` (Trends reports whole numbers)."""
    vals = [v for v in mean.values() if v is not None]
    return bool(vals) and statistics.median(vals) >= min_median
