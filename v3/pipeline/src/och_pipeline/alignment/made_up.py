"""Made-up series with known answers, for testing the alignment and gap code.

Nothing here touches real data. Each kind of series has a known relationship (none, or a
correlation of a stated size, or a gap planted at stated months), so the code can be scored
on how often it gets the answer right. The tests use these, and
``python -m och_pipeline alignment calibrate`` prints the table in v3/docs/ALIGNMENT.md.
"""

from __future__ import annotations

import math

import numpy as np

from .. import stats
from . import core

FIRST = 2000 * 12  # January 2000 as a month index
KINDS = ("white", "ar5", "ar9", "walk", "walk+noise", "spiky")
WINDOW = {"M": 1, "Q": 3, "A": 12}


def ar1(n: int, phi: float, rng: np.random.Generator, burn: int = 300) -> np.ndarray:
    """An autoregressive series. ``phi`` of 1 is a random walk."""
    e = rng.normal(size=n + burn)
    if phi >= 1.0:
        return np.cumsum(e)[burn:]
    x = np.empty(n + burn)
    x[0] = e[0]
    for i in range(1, n + burn):
        x[i] = phi * x[i - 1] + e[i]
    return x[burn:]


def level(kind: str, n: int, rng: np.random.Generator) -> np.ndarray:
    """A monthly level series of one kind.

    white: no memory. ar5, ar9: some and strong memory. walk: a random walk, the sluggish
    kind that fooled the study's intervals. walk+noise: a walk under heavy month-to-month
    noise. spiky: a walk with rare bursts that fade over about a year, like a news event.
    """
    if kind == "white":
        return rng.normal(size=n)
    if kind == "ar5":
        return ar1(n, 0.5, rng)
    if kind == "ar9":
        return ar1(n, 0.9, rng)
    if kind == "walk":
        return ar1(n, 1.0, rng)
    if kind == "walk+noise":
        return ar1(n, 1.0, rng) + 3.0 * rng.normal(size=n)
    if kind == "spiky":
        x = ar1(n, 1.0, rng)
        for t in rng.integers(0, n, size=max(1, n // 60)):
            length = min(n - t, 18)
            x[t : t + length] += (
                rng.choice([-1, 1]) * rng.uniform(8, 20) * np.exp(-np.arange(length) / 6.0)
            )
        return x
    raise ValueError(kind)


def official_from_level(lv: np.ndarray, freq: str, first: int = FIRST) -> core.Official:
    """Yearly changes of a level series published at one frequency (M, Q or A)."""
    step = core.STEP_MONTHS[freq]
    w = WINDOW[freq]
    d = core.window_mean(core.yearly_change(lv), w, 1.0)
    idx = np.arange(len(lv) - 1, -1, -step)[::-1]
    idx = idx[~np.isnan(d[idx])]
    return core.Official(ends=first + idx, change=d[idx], step=step, window=w)


def second_form(share: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """A level form of the same attention: the same signal, a slow drift in volume and its
    own noise."""
    n = len(share)
    return share * np.exp(0.02 * ar1(n, 0.95, rng)) + 0.5 * np.std(np.diff(share)) * rng.normal(
        size=n
    )


def pair(
    kind_attention: str,
    kind_official: str,
    freq: str,
    months: int,
    rho: float,
    rng: np.random.Generator,
    two_forms: bool = True,
) -> tuple[core.Official, core.Attention]:
    """An official series and an attention series whose yearly changes correlate at about
    ``rho`` (0 means unrelated)."""
    lo = level(kind_official, months, rng)
    la = level(kind_attention, months, rng)
    if rho:
        scale = np.nanstd(core.yearly_change(la)) / np.nanstd(core.yearly_change(lo))
        la = rho / math.sqrt(1 - rho * rho) * scale * lo + la
    forms = {"share": la}
    if two_forms:
        forms["rate"] = second_form(la, rng)
    return official_from_level(lo, freq), core.Attention(first=FIRST, forms=forms)


def with_planted_gap(
    months: int,
    start: int,
    length: int,
    rng: np.random.Generator,
    size: float = 2.0,
    phi: float = 0.9,
    jitter: float = 0.0,
    freq: str = "M",
) -> tuple[core.Official, core.Attention]:
    """Unrelated monthly series, except that from ``start`` for ``length`` months the official
    figure worsens steadily while attention falls steadily, in both forms. ``size`` is the
    climb per year, in units of each series' own usual yearly swing. ``freq`` is how often the
    official figure is published (M, Q or A); the attention series is always monthly.

    ``jitter`` adds month-to-month noise to attention, the kind a monthly count has: its
    standard deviation in units of the series' usual yearly swing. It is added last, so it
    takes nothing from the planted stretch, and both forms carry it, as a share and a count
    of the same stories would."""
    lo = ar1(months, phi, rng)
    la = ar1(months, phi, rng)
    ramp = np.zeros(months)
    ramp[start : start + length] = size * np.arange(1, length + 1) / 12.0
    ramp[start + length :] = ramp[start + length - 1]
    swing = np.nanstd(core.yearly_change(la))
    lo = lo + ramp * np.nanstd(core.yearly_change(lo))
    la = la - ramp * swing
    if jitter:
        la = la + jitter * swing * rng.normal(size=months)
    forms = {"share": la, "rate": second_form(la, rng)}
    return official_from_level(lo, freq), core.Attention(first=FIRST, forms=forms)


def settings(draws: int = 1000, max_draws: int | None = None, smooth: int = 0) -> core.Settings:
    """Settings for the tests. ``smooth`` of 12 is version 2 of the gap rule."""
    return core.Settings(
        draws=draws,
        max_draws=max_draws or draws,
        enough_exceedances=10,
        seed=1,
        gap=core.GapRule(6, 0.5),
        gap_smooth_months=smooth,
    )


def null_rates(
    kind: str,
    freq: str,
    months: int,
    trials: int,
    seed: int,
    cfg: core.Settings | None = None,
    block_reps: int | None = None,
    cfg2: core.Settings | None = None,
) -> dict:
    """How often unrelated series of one kind are wrongly called related, or given a gap.

    With ``block_reps``, the fall study's 12-month block bootstrap is run on the same pairs
    for comparison. With ``cfg2``, a second version of the gap rule is run on the same pairs
    and the same redraws, and its p-values come back as ``gap2_p``.
    """
    cfg = cfg or settings()
    rng = np.random.default_rng(seed)
    excluded = block_excluded = 0
    gap_p, gap2_p = [], []
    n = 0
    for t in range(trials):
        off, att = pair(kind, kind, freq, months, 0.0, rng)
        res = core.analyse(off, att, primary="share", level="rate", settings=cfg, seed_key=t)
        f = res["forms"]["share"]
        m = res["matched"]
        n = m.n
        excluded += not (f["ci_low"] < 0 < f["ci_high"])
        gap_p.append(res["gaps"]["p"])
        if cfg2 is not None:
            second = core.analyse(
                off, att, primary="share", level="rate", settings=cfg2, seed_key=t
            )
            gap2_p.append(second["gaps"]["p"])
        if block_reps:
            b = stats.pair_corr_boot(m.a["share"], m.o, stats.BLOCK[freq], reps=block_reps, seed=t)
            block_excluded += not (b["ci_low"] < 0 < b["ci_high"])
    p = np.array(gap_p)
    out = {
        "kind": kind,
        "freq": freq,
        "months": months,
        "periods": n,
        "trials": trials,
        "interval_excludes_zero": excluded / trials,
        "block_excludes_zero": block_excluded / trials if block_reps else None,
        "gap_p_below_05": float((p < 0.05).mean()),
        "gap_p_below_01": float((p < 0.01).mean()),
        "gap_p": p,
    }
    if cfg2 is not None:
        p2 = np.array(gap2_p)
        out["gap2_p_below_05"] = float((p2 < 0.05).mean())
        out["gap2_p_below_01"] = float((p2 < 0.01).mean())
        out["gap2_p"] = p2
    return out


def coverage(kind: str, freq: str, months: int, rho: float, trials: int, seed: int) -> dict:
    """How often the interval holds the true correlation, and how often it clears zero."""
    cfg = settings()
    rng = np.random.default_rng(seed)
    covered = above = 0
    rs = []
    for t in range(trials):
        off, att = pair(kind, kind, freq, months, rho, rng, two_forms=False)
        f = core.analyse(off, att, primary="share", level=None, settings=cfg, seed_key=t)["forms"][
            "share"
        ]
        covered += f["ci_low"] <= rho <= f["ci_high"]
        above += f["ci_low"] > 0
        rs.append(f["r"])
    return {
        "kind": kind,
        "freq": freq,
        "months": months,
        "rho": rho,
        "trials": trials,
        "covers_truth": covered / trials,
        "clears_zero": above / trials,
        "mean_r": float(np.mean(rs)),
    }
