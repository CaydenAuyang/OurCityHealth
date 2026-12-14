"""Read one downloaded Google Trends "Interest over time" CSV. Nothing is filled in.

Ported from ``parse_download`` in the study's ``src/trends/build_trends.py``. The file looks
like::

    Category: All categories

    Month,a + b: (Tokyo),c + d: (Tokyo),...
    2004-01,12,<1,...
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass

from ..search_shares import cell_value

_COL = re.compile(r"^(.*): \((.*)\)$")
# [0-9], not \d: \d also matches the digits of other scripts, and months are compared as text.
_MONTH = re.compile(r"[0-9]{4}-(0[1-9]|1[0-2])")


@dataclass(frozen=True)
class Download:
    items: list[str]
    label: str
    values: dict[str, dict[str, float]]  # month -> {item index as category -> value}


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def parse(text: str, items: list[str], categories: list[str]) -> Download:
    """Check the columns are the job's items in order, and return month -> {category: value}."""
    rows = list(csv.reader(text.lstrip("﻿").splitlines()))
    hdr = next((i for i, r in enumerate(rows) if r and r[0].strip() in ("Month", "Time")), None)
    if hdr is None:
        raise ValueError("no header row starting with Month")
    header = rows[hdr]
    if len(header) != 1 + len(items):
        raise ValueError(f"{len(header) - 1} data columns, expected {len(items)}")
    labels = set()
    for cell, want in zip(header[1:], items, strict=True):
        m = _COL.match(cell.strip())
        if not m:
            raise ValueError(f"cannot read column name {cell!r}")
        if _norm(m.group(1)) != _norm(want):
            raise ValueError(f"column {m.group(1)!r} is not the item {want!r}")
        labels.add(m.group(2).strip())
    if len(labels) != 1:
        raise ValueError(f"columns name different areas: {sorted(labels)}")
    values: dict[str, dict[str, float]] = {}
    for r in rows[hdr + 1 :]:
        if not r or not any(cell.strip() for cell in r):
            continue  # a blank line
        month = r[0].strip()
        # Every row is a month, once. A row that is skipped, or a second row that replaces the
        # first, could move the area's first reading: the start month of its whole series.
        if not _MONTH.fullmatch(month):
            raise ValueError(f"row {r[0]!r} is not a month")
        if month in values:
            raise ValueError(f"month {month} is given twice")
        cells = r[1:]
        if len(cells) != len(categories):
            raise ValueError(f"row {month} has {len(cells)} values")
        try:
            values[month] = {c: cell_value(v) for c, v in zip(categories, cells, strict=True)}
        except ValueError as e:
            raise ValueError(f"row {month}: {e}") from e
    if not values:
        raise ValueError("no monthly rows")
    return Download(items=list(items), label=labels.pop(), values=values)
