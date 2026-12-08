"""The rules applied to the figures: bands, reliability classes, false-discovery control,
ranks. Each takes plain numbers and the thresholds, so each can be tested by hand.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from functools import lru_cache

import numpy as np

from .. import config
from ..stats import benjamini_hochberg

BANDS = ("high", "middle", "low", "opposite", "unclear")
POSITIVE = ("high", "middle")


@lru_cache(maxsize=1)
def thresholds() -> dict:
    return config.load("thresholds")


@lru_cache(maxsize=1)
def thresholds_sha256() -> str:
    return hashlib.sha256((config.CONFIG_DIR / "thresholds.yml").read_bytes()).hexdigest()


@lru_cache(maxsize=1)
def thresholds_values_sha256() -> str:
    """A hash of the values alone, so that rewording a comment does not look like a change."""
    return hashlib.sha256(json.dumps(thresholds(), sort_keys=True).encode("utf-8")).hexdigest()


def band_from_interval(ci_low: float | None, ci_high: float | None, strong: float) -> str:
    """The band an interval gives on its own (config/thresholds.yml, `bands`)."""
    if ci_low is None or ci_high is None:
        return "unclear"
    if ci_low >= strong:
        return "high"
    if ci_low > 0:
        return "middle"
    if ci_high < 0:
        return "opposite"
    if ci_low > -strong and ci_high < strong:
        return "low"
    return "unclear"


def reliability_class(value: float | None, cfg: Mapping) -> str | None:
    if value is None:
        return None
    if value >= cfg["high"]:
        return "high"
    if value >= cfg["moderate"]:
        return "moderate"
    return "low"


def pair_band(
    primary: Mapping,
    level: Mapping | None,
    *,
    strong: float,
    min_reliability_for_low: float,
) -> tuple[str, str | None]:
    """The band a pair is given, and why when it is "unclear".

    primary and level are ``{"ci_low", "ci_high", "reliability"}`` for the two forms. The
    primary form's interval sets the band. The level form can only take it away: where it
    exists and reads differently, the pair is "unclear". Two positive bands agree, and the
    pair gets the weaker of them.
    """
    own = band_from_interval(primary["ci_low"], primary["ci_high"], strong)
    if own == "unclear":
        return own, "The interval is too wide to say."
    if own == "low":
        rel = primary.get("reliability")
        if rel is None or rel < min_reliability_for_low:
            return "unclear", (
                "The attention series is too noisy to tell a weak link from a hidden one."
            )
    if level is None:
        return own, None
    other = band_from_interval(level["ci_low"], level["ci_high"], strong)
    if own in POSITIVE and other in POSITIVE:
        return ("middle" if "middle" in (own, other) else "high"), None
    if own == other:
        return own, None
    return "unclear", "The two forms of the attention measure do not agree."


def adjust(pvalues: Sequence[float | None]) -> list[float | None]:
    """Benjamini-Hochberg adjusted p-values. None stays None and is not counted."""
    arr = np.array([np.nan if p is None else p for p in pvalues], dtype=float)
    adj = benjamini_hochberg(arr)
    return [None if np.isnan(a) else float(a) for a in adj]


def rank_ranges(intervals: Sequence[tuple[float, float]]) -> list[dict]:
    """For each interval, the best and worst rank it could hold among the others.

    Rank 1 is the highest. An entry is certainly above another only when its whole interval
    is above the other's. ``position`` is a rank only when best and worst are the same, which
    is the brief's "ranks only where intervals separate".
    """
    n = len(intervals)
    out = []
    for i, (lo, hi) in enumerate(intervals):
        above = sum(1 for j, (lo2, _) in enumerate(intervals) if j != i and lo2 > hi)
        below = sum(1 for j, (_, hi2) in enumerate(intervals) if j != i and hi2 < lo)
        best, worst = 1 + above, n - below
        out.append(
            {"position": best if best == worst else None, "best": best, "worst": worst, "of": n}
        )
    return out
