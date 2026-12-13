"""The draw-size test of the news method spec (``docs/news/METHOD_SPEC.md`` A4).

Rule fixed before it ran: DECISIONS.md, "News method spec (2026-12-13)", "Draw-size test".
Free: stored label counts only, no model call and no BigQuery.

For every outlet-month the stored items of today's draw (up to 1,000 a city-month) get a
random place in line and a keep mark with probability ``keep``, which removes about a third
of them to stand in for the about-the-city filter. A draw of N a city-month takes from each
outlet present that month the first ceil(N / outlets present) items in line and keeps the
marked ones. Draws are nested: one line and one set of marks for every size.

Readings follow the site: monthly share = mean over present outlets of each outlet's share;
reading = the latest 12 months' mean of monthly shares; change = that minus the 12 months
before (``build._year_change``). Sampling variances are the stratified ones, without
replacement from each outlet-month's kept pile.
"""

from __future__ import annotations

import hashlib
import math
from collections import Counter
from collections.abc import Mapping, Sequence

import numpy as np

from . import intervals as IV
from .build import stable_panel_check
from .coding import LABELS

Z95 = 1.959963984540054
# Check (a): a 1-point change in a 5% issue, and the same signal to noise at other shares.
REF_SHARE = 0.05
REF_CHANGE = 0.01

OM = tuple[str, str]  # (outlet, month)


def city_seed(seed: str, city: str) -> int:
    return int.from_bytes(hashlib.sha256(f"{seed}|{city}".encode()).digest()[:8], "big")


def simulate(
    counts: Mapping[OM, np.ndarray],
    sizes: Sequence[int],
    *,
    keep: float,
    seed: str,
    city: str,
) -> dict[int, dict[OM, np.ndarray]]:
    """Kept label counts per outlet-month for each draw size (nested draws)."""
    rng = np.random.default_rng(city_seed(seed, city))
    present: Counter = Counter()
    for (_o, m), c in counts.items():
        if c.sum() > 0:
            present[m] += 1
    out: dict[int, dict[OM, np.ndarray]] = {n: {} for n in sizes}
    nlab = len(LABELS)
    for key in sorted(counts):
        c = np.asarray(counts[key], dtype=np.int64)
        n = int(c.sum())
        if n == 0:
            continue
        items = np.repeat(np.arange(nlab), c)[rng.permutation(n)]
        marks = rng.random(n) < keep
        for size in sizes:
            cap = math.ceil(size / present[key[1]])
            take = min(cap, n)
            out[size][key] = np.bincount(items[:take][marks[:take]], minlength=nlab)
    return out


def monthly(
    kept: Mapping[OM, np.ndarray],
    pile: Mapping[OM, int],
    months: Sequence[str],
    keep: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(share, variance, items) per month and label; NaN share where no outlet has an item.

    Variance of one outlet's share: p(1 - p)/n x (K - n)/(K - 1), n kept items drawn, K the
    outlet-month's kept pile (``keep`` x the pile after the city filter); a month's share is
    the mean over its outlets, so its variance is their sum over the count squared."""
    idx = {m: i for i, m in enumerate(months)}
    nlab = len(LABELS)
    ssum = np.zeros((len(months), nlab))
    vsum = np.zeros((len(months), nlab))
    nout = np.zeros(len(months))
    items = np.zeros(len(months))
    for (o, m), c in kept.items():
        if m not in idx:
            continue
        n = c.sum()
        if n == 0:
            continue
        p = c / n
        big_k = keep * pile.get((o, m), 0)
        if big_k > 1 and big_k > n:
            fpc = (big_k - n) / (big_k - 1)
        elif big_k > 1:
            fpc = 0.0
        else:
            fpc = 1.0  # no pile figure: no finite-population credit
        i = idx[m]
        ssum[i] += p
        vsum[i] += p * (1 - p) / n * fpc
        nout[i] += 1
        items[i] += n
    with np.errstate(invalid="ignore", divide="ignore"):
        share = ssum / nout[:, None]
        var = vsum / (nout[:, None] ** 2)
    share[nout == 0] = np.nan
    var[nout == 0] = np.nan
    return share, var, items


def year_change(values: np.ndarray, variances: np.ndarray, items: np.ndarray) -> dict:
    """``build._year_change`` with variances: the latest 12 months' mean, its variance and
    items behind it, and the change from the 12 before (None under 9 such months)."""
    idx = [i for i, v in enumerate(values) if not np.isnan(v)]
    if not idx:
        return {"reading": None}
    last = idx[-1]
    recent = [i for i in idx if last - 12 < i <= last]
    prior = [i for i in idx if last - 24 < i <= last - 12]
    k = len(recent)
    reading = float(np.mean(values[recent]))
    var_r = float(np.sum(variances[recent])) / k**2
    out = {
        "reading": reading,
        "var_reading": var_r,
        "items": float(np.sum(items[recent])),
        "change": None,
        "var_change": None,
    }
    if len(prior) >= 9:
        out["change"] = reading - float(np.mean(values[prior]))
        out["var_change"] = var_r + float(np.sum(variances[prior])) / len(prior) ** 2
    return out


def noise_share(values: np.ndarray, variances: np.ndarray) -> float | None:
    """Share of a monthly series' variance over months that is sampling noise."""
    ok = ~np.isnan(values)
    if ok.sum() < 24:
        return None
    total = float(np.var(values[ok], ddof=1))
    if total <= 0:
        return None
    return min(1.0, float(np.mean(variances[ok])) / total)


def a_line(p_ref: float) -> float:
    """Check (a)'s largest half-width: 1 point at a 5% share, scaled by the binomial standard
    deviation to the issue's own share."""
    p = min(max(p_ref, 0.0), 1.0)
    return REF_CHANGE * math.sqrt(p * (1 - p) / (REF_SHARE * (1 - REF_SHARE)))


def to_counter(kept: Mapping[OM, np.ndarray]) -> dict[OM, Counter]:
    return {k: Counter({LABELS[i]: int(v) for i, v in enumerate(c) if v}) for k, c in kept.items()}


def city_readings(
    kept: Mapping[OM, np.ndarray],
    pile: Mapping[OM, int],
    months: Sequence[str],
    issues: Sequence[str],
    keep: float,
    *,
    outlets: Sequence[str],
    stable_rule: Mapping,
    level: float = 0.95,
) -> dict[str, dict]:
    share, var, items = monthly(kept, pile, months, keep)
    stab = stable_panel_check(
        to_counter(kept), outlets=outlets, months=months, issues=issues, rule=stable_rule
    )
    out = {}
    for k in issues:
        j = LABELS.index(k)
        yc = year_change(share[:, j], var[:, j], items)
        if yc["reading"] is not None:
            lo, hi = IV.korn_graubard(yc["reading"], yc["var_reading"], yc["items"], level)
            yc["interval"] = [lo, hi]
        yc["noise_share"] = noise_share(share[:, j], var[:, j])
        yc["stable_agrees"] = bool(stab["issues"][k]["agrees"])
        out[k] = yc
    return out


def compare(base: Mapping, other: Mapping) -> dict:
    """Checks (a), (b), (c) for one city-issue: ``base`` is the 1,000 draw."""
    res: dict = {}
    if base.get("change") is None or other.get("change") is None:
        res["a_applies"] = False
    else:
        line = a_line(base["reading"])
        hw = Z95 * math.sqrt(max(other["var_change"], 0.0))
        res.update(
            a_applies=True,
            a_line=line,
            a_half_width=hw,
            a_pass=hw <= line + 1e-12,
            a_plain_pass=hw <= REF_CHANGE + 1e-12,
        )
    res["b_flip"] = base["stable_agrees"] != other["stable_agrees"]
    if base.get("reading") is None or other.get("reading") is None:
        res["c_applies"] = False
    else:
        lo, hi = other["interval"]
        res.update(
            c_applies=True,
            c_shift=other["reading"] - base["reading"],
            c_inside=lo - 1e-12 <= base["reading"] <= hi + 1e-12,
        )
    return res


def expected_outside(base: Mapping, other: Mapping) -> float | None:
    """Chance that the base reading falls outside the other's interval when the two draws are
    nested and differ only by sampling. The difference other - base has variance
    V_other - V_base (nested draws), and the interval is the one actually drawn for ``other``
    (Korn-Graubard, effective size capped at the nominal size as NCHS does)."""
    if base.get("reading") is None or other.get("reading") is None:
        return None
    vo, vb = other["var_reading"], base["var_reading"]
    if vo <= vb:
        return 0.0
    sd = math.sqrt(vo - vb)
    lo, hi = other["interval"]
    r = other["reading"]

    def tail(z: float) -> float:
        return 0.5 * math.erfc(z / math.sqrt(2.0))

    return tail((r - lo) / sd) + tail((hi - r) / sd)
