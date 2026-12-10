"""Months as plain integers, so series can be shifted and matched without a date library.

A month index is ``year * 12 + (month - 1)``. "2015-02" is 24181. Twelve months earlier is
the index minus 12.
"""

from __future__ import annotations

import calendar


def month_index(text: str) -> int:
    """'2015-02' or '2015-02-28' -> month index."""
    year, month = int(text[0:4]), int(text[5:7])
    if not 1 <= month <= 12:
        raise ValueError(f"not a month: {text!r}")
    return year * 12 + (month - 1)


def month_text(index: int) -> str:
    """Month index -> '2015-02'."""
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


def year_of(index: int) -> int:
    return index // 12


def month_end_date(index: int) -> str:
    """Month index -> the ISO date of the month's last day."""
    year, month = index // 12, index % 12 + 1
    return f"{year:04d}-{month:02d}-{calendar.monthrange(year, month)[1]:02d}"


def add_months(date_text: str, months: int) -> str:
    """The last day of the month that is `months` after the month of an ISO date."""
    return month_end_date(month_index(date_text) + months)
