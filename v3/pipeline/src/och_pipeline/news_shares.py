"""Monthly news attention from labeled items, in the three forms the contract carries.

* share: each category's share of an outlet's labeled items in a month, averaged across the
  city's outlets with equal weights. The denominator is every labeled item, including items
  that describe no civic problem.
* rate per outlet: the estimated number of items about the category per outlet. An outlet's
  share times the number of its items that month (all of them, not just the labeled sample),
  averaged across outlets. Unlike a share, it does not fall when another category spikes.
* log-ratio: ln(share / (1 - share)).

The share is ported from ``shares()`` in ``src/build_index.py`` of the fall 2026 study. The
rate and the log-ratio are new in v3. Nothing here calls a model: labels come in as data.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable, Mapping

Key = tuple[str, str]  # (outlet, month)


def outlet_shares(
    items: Iterable[Mapping], labels: list[str]
) -> tuple[dict[Key, dict[str, float]], dict[Key, int]]:
    """Per outlet and month: each label's share of labeled items, and the item count.

    items: mappings with ``outlet``, ``month`` and ``category``. Items without a category are
    not counted.
    """
    counts: dict[Key, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for it in items:
        if it.get("category") is None:
            continue
        if it["category"] not in labels:
            raise ValueError(f"unknown label: {it['category']!r}")
        counts[(it["outlet"], it["month"])][it["category"]] += 1
    shares: dict[Key, dict[str, float]] = {}
    n: dict[Key, int] = {}
    for key, c in counts.items():
        total = sum(c.values())
        n[key] = total
        shares[key] = {k: c.get(k, 0) / total for k in labels}
    return shares, n


def city_month(
    items: Iterable[Mapping],
    labels: list[str],
    outlet_volume: Mapping[Key, int] | None = None,
) -> dict[str, dict]:
    """Per month: share, rate per outlet and log-ratio for every label, plus counts.

    outlet_volume: (outlet, month) -> number of the outlet's items that month after the city
    filter. Without it the rate per outlet is None.
    Returns month -> {"n_items", "n_outlets", "min_items_per_outlet", "share": {...},
    "rate_per_outlet": {...} or None, "log_ratio": {...}}.
    """
    shares, n = outlet_shares(items, labels)
    by_month: dict[str, list[str]] = defaultdict(list)
    for outlet, month in shares:
        by_month[month].append(outlet)
    out: dict[str, dict] = {}
    for month in sorted(by_month):
        outlets = sorted(by_month[month])
        share = {k: sum(shares[(o, month)][k] for o in outlets) / len(outlets) for k in labels}
        rate = None
        if outlet_volume is not None and all((o, month) in outlet_volume for o in outlets):
            rate = {
                k: sum(shares[(o, month)][k] * outlet_volume[(o, month)] for o in outlets)
                / len(outlets)
                for k in labels
            }
        out[month] = {
            "n_items": sum(n[(o, month)] for o in outlets),
            "n_outlets": len(outlets),
            "min_items_per_outlet": min(n[(o, month)] for o in outlets),
            "share": share,
            "rate_per_outlet": rate,
            "log_ratio": {k: log_ratio(v) for k, v in share.items()},
        }
    return out


def log_ratio(share: float | None) -> float | None:
    """ln(share / (1 - share)), or None when the share is missing, 0 or 1."""
    if share is None or not 0 < share < 1:
        return None
    return math.log(share / (1 - share))
