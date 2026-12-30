"""Official data adapters. Each module has ``ID``, ``fetch()`` and ``build(ctx)``, and most have
``check_requests(...)`` for the source check.

Order follows the brief: global baseline, United States, United Kingdom, then others.
"""

from __future__ import annotations

import importlib
import math

ORDER = ["worldbank", "us", "uk", "eurostat"]


class NotTheFormat(ValueError):
    """An answer that is not in its source's format: a page where a table should be, a table
    without its columns. The source check counts it as no answer and draws the value again."""


def number(cell) -> float | None:
    """The number in one cell of a source's answer, for the source check. None when the cell
    holds none (a blank, a dash, a null, "NaN"): the source answered, without the value, and
    the check counts that as a mismatch. It is not an answer that cannot be read."""
    if cell is None or isinstance(cell, bool):
        return None
    try:
        v = float(cell)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def columns(reader, needed: tuple[str, ...], what: str) -> None:
    """A table read as CSV must have the columns its reader goes by. A page of HTML read as
    CSV has none of them, and with one line it has no rows either, which would read as "the
    source has no such value"."""
    have = set(reader.fieldnames or [])
    if not set(needed) <= have:
        raise NotTheFormat(f"not {what}: a column it should have is missing")


def load(name: str):
    return importlib.import_module(f"{__name__}.{name}")


def all_adapters():
    return [load(n) for n in ORDER]
