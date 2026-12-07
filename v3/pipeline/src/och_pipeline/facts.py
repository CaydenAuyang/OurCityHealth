"""Plain figures the site's sentences need, computed here so that no page does arithmetic that
cannot be checked. Each fact is a number (or a period label) stored in a data file, and a page
points at it.
"""

from __future__ import annotations

from collections.abc import Mapping

import numpy as np

from .jsonio import num
from .periods import month_text


def level_facts(series: Mapping[int, float], labels: Mapping[int, str]) -> dict | None:
    """Latest value, the values one and five years earlier, and the changes between them.

    series: level by end month. labels: the period label for each end month.
    ``rate_12m`` is the percent change over 12 months; ``rate_12m_year_ago`` is the same rate a
    year earlier. For a price or rent index these are the figures that matter.
    """
    if not series:
        return None
    months = sorted(series)
    last = months[-1]

    def point(t: int) -> dict | None:
        return {"period": labels[t], "value": series[t]} if t in series else None

    def pct(new: int, old: int) -> float | None:
        if new in series and old in series and series[old] > 0:
            return num(100 * (series[new] / series[old] - 1))
        return None

    def diff(new: int, old: int) -> float | None:
        return num(series[new] - series[old]) if new in series and old in series else None

    hi = max(months, key=lambda t: (series[t], t))
    lo = min(months, key=lambda t: (series[t], -t))
    return {
        "latest": point(last),
        "year_ago": point(last - 12),
        "five_years_ago": point(last - 60),
        "change_1y": diff(last, last - 12),
        "change_1y_pct": pct(last, last - 12),
        "change_5y": diff(last, last - 60),
        "change_5y_pct": pct(last, last - 60),
        "rate_12m": pct(last, last - 12),
        "rate_12m_year_ago": pct(last - 12, last - 24),
        "highest": point(hi),
        "lowest": point(lo),
        "first": point(months[0]),
        "n_values": len(months),
    }


def share_facts(series: Mapping[int, float]) -> dict | None:
    """Figures for a monthly attention share (a number between 0 and 1).

    ``mean_latest_12m`` is the mean over the latest 12 months that have a value, and
    ``mean_prior_12m`` the mean over the 12 months before those. ``change`` is their difference.
    """
    if not series:
        return None
    months = sorted(series)
    last = months[-1]
    recent = [series[t] for t in months if last - 12 < t <= last]
    prior = [series[t] for t in months if last - 24 < t <= last - 12]
    peak = max(months, key=lambda t: (series[t], -t))
    mean_recent = float(np.mean(recent))
    mean_prior = float(np.mean(prior)) if len(prior) >= 9 else None
    return {
        "latest": {"month": month_text(last), "value": series[last]},
        "mean_latest_12m": num(mean_recent, 9),
        "months_in_latest_12m": len(recent),
        "mean_prior_12m": num(mean_prior, 9),
        "change": num(mean_recent - mean_prior, 9) if mean_prior is not None else None,
        "mean_all": num(float(np.mean([series[t] for t in months])), 9),
        "peak": {"month": month_text(peak), "value": series[peak]},
        "first_month": month_text(months[0]),
        "n_months": len(months),
    }
