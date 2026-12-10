"""Candidate cities for news, from the shared gazetteer, and the radius used to match places."""

from __future__ import annotations

import math

from ..gazetteer import City, by_id, load

__all__ = ["City", "by_id", "load", "radius_km"]


def radius_km(population: int | None, rule: dict) -> float:
    """Matching radius around a city's point: grows with the square root of population."""
    m = (population or 0) / 1e6
    r = rule["base"] + rule["per_sqrt_million"] * math.sqrt(m)
    return round(min(rule["max"], max(rule["min"], r)), 1)
