"""The arithmetic for one pair of voices: matched yearly changes, the correlation and its
interval, reliability, and the gap test.

Two findings from the fall study shape this module. Its 12-month block bootstrap gave
intervals that were too narrow on persistent series (on unrelated made-up series they
excluded zero in 7 of 40 trials). And a share is a closed sum: when one issue's share rises
the others fall, with no change in their coverage. So:

* The interval comes from surrogates. The attention series is redrawn many times with its
  own rhythm kept (the same power at every frequency, so the same persistence and the same
  month-to-month noise) and its timing shuffled (random phases). How far the correlation
  with the official series strays across those redraws is how far chance alone carries it.
  Every form of one attention series gets the same random phases, so the forms stay related
  to each other as they are in the data.
* A gap has to show in two forms of the attention measure that fail in different ways: the
  share, and a level form (items per outlet for news) that does not move when another
  issue's coverage does.

Nothing here reads a file. A series is a numpy array on a monthly grid, with NaN where a
month has no value.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np

STEP_MONTHS = {"M": 1, "Q": 3, "A": 12}
Z95 = 1.959963984540054  # the 97.5th percentile of the standard normal


# ------------------------------------------------------------------ changes on a monthly grid
def yearly_change(level: np.ndarray) -> np.ndarray:
    """Each month minus the same month a year earlier. NaN where either is missing."""
    level = np.asarray(level, dtype=float)
    out = np.full(len(level), np.nan)
    if len(level) > 12:
        out[12:] = level[12:] - level[:-12]
    return out


def window_mean(d: np.ndarray, window: int, min_frac: float = 0.75) -> np.ndarray:
    """Mean of the `window` months ending at each month.

    A window needs at least `min_frac` of its months, otherwise it has no value. Works on the
    last axis, so it takes one series or a stack of them.
    """
    d = np.asarray(d, dtype=float)
    ok = ~np.isnan(d)
    pad = [(0, 0)] * (d.ndim - 1) + [(1, 0)]
    total = np.pad(np.cumsum(np.where(ok, d, 0.0), axis=-1), pad)
    count = np.pad(np.cumsum(ok, axis=-1), pad)
    n = d.shape[-1]
    out = np.full(d.shape, np.nan)
    if n < window:
        return out
    s = total[..., window:] - total[..., :-window]
    k = count[..., window:] - count[..., :-window]
    need = max(1, math.ceil(window * min_frac))
    with np.errstate(invalid="ignore", divide="ignore"):
        out[..., window - 1 :] = np.where(k >= need, s / np.maximum(k, 1), np.nan)
    return out


@dataclass(frozen=True)
class Official:
    """The official side of a pair: yearly changes at period ends, break periods removed.

    ends: month index of each period's last month, ascending.
    change: yearly change, signed so that positive means worse.
    step: months from one period to the next (1, 3 or 12).
    window: months each value covers (the attention series is averaged over the same months).
    """

    ends: np.ndarray
    change: np.ndarray
    step: int
    window: int


@dataclass(frozen=True)
class Attention:
    """The attention side: one or more forms of the same series on one monthly grid.

    first: month index of the grid's first month.
    forms: form name -> monthly level (NaN where missing). All the same length.
    """

    first: int
    forms: Mapping[str, np.ndarray]


@dataclass(frozen=True)
class Matched:
    """Periods where the official change and every attention form have a value."""

    ends: np.ndarray  # month index of each matched period's end
    pos: np.ndarray  # the same months as positions on the attention grid
    o: np.ndarray  # official change at those periods
    a: dict[str, np.ndarray]  # form -> attention change at those periods
    step: int
    window: int

    @property
    def n(self) -> int:
        return int(len(self.ends))

    @property
    def months_covered(self) -> int:
        return self.n * self.step


def match(official: Official, attention: Attention, min_frac: float = 0.75) -> Matched:
    """Attention change over the months each official value covers, at every official period.

    The attention change is the mean, over the window, of each month's change from the same
    month a year earlier, so a month counts only when both years have it.
    """
    n = len(next(iter(attention.forms.values())))
    change = {
        k: window_mean(yearly_change(v), official.window, min_frac)
        for k, v in attention.forms.items()
    }
    pos = np.asarray(official.ends, dtype=np.int64) - attention.first
    keep = (pos >= 0) & (pos < n) & ~np.isnan(official.change)
    for c in change.values():
        ok = np.zeros(len(pos), dtype=bool)
        ok[keep] = ~np.isnan(c[pos[keep]])
        keep &= ok
    return Matched(
        ends=np.asarray(official.ends, dtype=np.int64)[keep],
        pos=pos[keep],
        o=np.asarray(official.change, dtype=float)[keep],
        a={k: c[pos[keep]] for k, c in change.items()},
        step=official.step,
        window=official.window,
    )


# ------------------------------------------------------------------ correlation
def standardize(x: np.ndarray) -> np.ndarray:
    """Divide by the standard deviation (last axis). All NaN where there is no variation."""
    x = np.asarray(x, dtype=float)
    sd = x.std(axis=-1, ddof=1, keepdims=True)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(sd > 0, x / sd, np.nan)


def correlation(a: np.ndarray, o: np.ndarray) -> np.ndarray:
    """Pearson correlation of each row of `a` with `o`. NaN where either has no variation."""
    a = np.asarray(a, dtype=float)
    o = np.asarray(o, dtype=float)
    ac = a - a.mean(axis=-1, keepdims=True)
    oc = o - o.mean()
    den = np.sqrt((ac * ac).sum(axis=-1) * (oc * oc).sum())
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(den > 0, (ac * oc).sum(axis=-1) / np.where(den > 0, den, 1.0), np.nan)


def fisher_z(r: np.ndarray | float) -> np.ndarray:
    return np.arctanh(np.clip(r, -0.999999, 0.999999))


def interval(r: float, null_r: np.ndarray, n: int) -> dict:
    """A 95% interval for a correlation from its spread across surrogates.

    The spread is taken on Fisher's z scale, where it hardly depends on the size of the
    correlation. It is never allowed to be narrower than it would be for `n` independent
    points: overlapping, persistent periods can carry less information than their count,
    never more.
    """
    null_z = fisher_z(null_r[~np.isnan(null_r)])
    sd_null = float(null_z.std(ddof=1)) if len(null_z) > 1 else math.inf
    floor = 1.0 / math.sqrt(n - 3) if n > 3 else math.inf
    sd = max(sd_null, floor)
    if not math.isfinite(sd) or math.isnan(r):
        return {"ci_low": None, "ci_high": None, "p": None, "n_eff": None, "sd_z": None}
    z = float(fisher_z(r))
    return {
        "ci_low": math.tanh(z - Z95 * sd),
        "ci_high": math.tanh(z + Z95 * sd),
        "p": math.erfc(abs(z) / (sd * math.sqrt(2.0))),
        "n_eff": min(float(n), 3.0 + 1.0 / (sd * sd)),
        "sd_z": sd,
    }


# ------------------------------------------------------------------ surrogates
def fill_inside(d: np.ndarray) -> tuple[np.ndarray, int, int]:
    """Trim leading and trailing NaN and fill NaN inside by straight lines.

    Returns (filled, start, stop) with the kept part being d[start:stop]. Surrogates need an
    unbroken series; the figures themselves never use a filled value.
    """
    d = np.asarray(d, dtype=float)
    ok = np.flatnonzero(~np.isnan(d))
    if len(ok) == 0:
        return np.array([]), 0, 0
    start, stop = int(ok[0]), int(ok[-1]) + 1
    part = d[start:stop].copy()
    bad = np.isnan(part)
    if bad.any():
        x = np.arange(len(part))
        part[bad] = np.interp(x[bad], x[~bad], part[~bad])
    return part, start, stop


def phase_randomize(series: np.ndarray, draws: int, rng: np.random.Generator) -> np.ndarray:
    """Surrogates with the same power at every frequency and random phases.

    series: (F, M), F series on the same M months. Returns (draws, F, M). One set of random
    phases is used for all F series in a draw, so each surrogate keeps its own persistence
    and the F series keep their relation to one another.

    Two details, each found on made-up series (v3/docs/ALIGNMENT.md has the numbers):

    * The series is laid end to end with its own mirror image before the transform. A
      transform treats a series as a loop, and a series that ends far from where it began
      has a jump at the join. That jump turns into fast wobble in every surrogate, which
      makes them less sluggish than the data and their runs shorter. A mirrored series has
      no jump.
    * The mean is kept, with a random sign. A sluggish series often sits above or below zero
      for its whole length, and a surrogate that always averaged zero would have shorter
      runs than the data. Which way a series drifts relative to another is one coin toss, so
      the sign is one.
    """
    series = np.atleast_2d(np.asarray(series, dtype=float))
    m = series.shape[-1]
    mean = series.mean(axis=-1, keepdims=True)
    centred = series - mean
    loop = np.concatenate([centred, centred[:, ::-1]], axis=-1)  # length 2M, always even
    spec = np.fft.rfft(loop, axis=-1)
    k = spec.shape[-1]
    phase = rng.uniform(0.0, 2.0 * math.pi, size=(draws, k))
    turn = np.exp(1j * phase)
    turn[:, 0] = 1.0
    turn[:, -1] = np.where(phase[:, -1] < math.pi, 1.0, -1.0)  # the last frequency stays real
    out = np.fft.irfft(spec[None, :, :] * turn[:, None, :], n=2 * m, axis=-1)[..., :m]
    sign = np.where(phase[:, 0] < math.pi, 1.0, -1.0)
    return out + sign[:, None, None] * mean[None, :, :]


# ------------------------------------------------------------------ reliability
def reliability(level: np.ndarray, window: int) -> float | None:
    """Share of the movement in a yearly-change series that is not month-to-month jitter.

    Sampling noise in one month says nothing about the next, while a real shift in attention
    carries over. So the part of the monthly yearly change that does not carry from one month
    to the next (one minus its lag-1 autocorrelation) is counted as noise, and averaging over
    a window of w months divides that noise by w. The result is between 0 and 1. A steady
    series with no noise reads about 0.92 for monthly values, not 1, because some real
    movement also fails to carry over; the figure is a floor, not a best guess.
    """
    d = yearly_change(level)
    ok = ~np.isnan(d)
    both = ok[1:] & ok[:-1]
    if both.sum() < 12:
        return None
    x, y = d[1:][both], d[:-1][both]
    var = float(d[ok].var(ddof=1))
    if var <= 0:
        return None
    mean = float(d[ok].mean())
    rho = float(((x - mean) * (y - mean)).mean() / d[ok].var(ddof=0))
    noise = var * (1.0 - max(min(rho, 1.0), -1.0))
    dw = window_mean(d, window)
    okw = ~np.isnan(dw)
    if okw.sum() < 3:
        return None
    var_w = float(dw[okw].var(ddof=1))
    if var_w <= 0:
        return None
    return float(min(1.0, max(0.0, 1.0 - noise / (window * var_w))))


# ------------------------------------------------------------------ gaps
def smoothed_official(official: Official, months: int, min_frac: float = 0.75) -> np.ndarray:
    """Each official change averaged with the ones before it, over `months` months.

    The value at a period is the mean of the changes whose periods end in the `months` months
    up to and including that period's end. It is NaN where fewer than `min_frac` of the
    periods such a stretch holds have a value. For a monthly figure and 12 months this is the
    yearly change in the 12-month average, which is what a chart of 12-month averages shows.
    """
    ends = np.asarray(official.ends, dtype=np.int64)
    change = np.asarray(official.change, dtype=float)
    out = np.full(len(ends), np.nan)
    need = max(1, math.ceil(min_frac * months / official.step))
    lo = np.searchsorted(ends, ends - months, side="right")
    for i in range(len(ends)):
        part = change[lo[i] : i + 1]
        part = part[~np.isnan(part)]
        if len(part) >= need:
            out[i] = part.mean()
    return out


@dataclass(frozen=True)
class GapRule:
    """What a run of periods needs to count as a gap (config/thresholds.yml, `gaps`)."""

    min_months: int
    min_size: float


def gap_runs(
    o: np.ndarray,
    forms: Sequence[np.ndarray],
    ends: np.ndarray,
    step: int,
    rule: GapRule,
) -> list[dict]:
    """Runs of consecutive periods in which every attention form moved against the official one.

    o and every form are in standard deviations. A period is in a run when the official change
    is not zero and every form has the opposite sign. Its size is the smallest of the
    magnitudes, so one loud series cannot carry it. A run counts when it covers `min_months`
    or more and its mean size is `min_size` or more. The score is the sum of sizes times the
    months each period covers.
    """
    o = np.asarray(o, dtype=float)
    n = len(o)
    opposite = o != 0
    size = np.abs(o)
    for a in forms:
        a = np.asarray(a, dtype=float)
        opposite &= np.sign(a) == -np.sign(o)
        size = np.minimum(size, np.abs(a))
    out = []
    start = None
    for i in range(n + 1):
        joined = i < n and i > 0 and ends[i] - ends[i - 1] == step
        inside = i < n and bool(opposite[i])
        if start is not None and not (inside and joined):
            length = i - start
            s = size[start:i]
            if length * step >= rule.min_months and s.mean() >= rule.min_size:
                out.append(
                    {
                        "first": start,
                        "last": i - 1,
                        "periods": length,
                        "months": length * step,
                        "size": float(s.mean()),
                        "score": float(s.sum() * step),
                    }
                )
            start = None
        if inside and start is None:
            start = i
    return out


def parted_runs(
    official: Official,
    level: np.ndarray,
    first: int,
    *,
    smooth_months: int,
    rule: GapRule,
    min_frac: float = 0.75,
) -> dict | None:
    """Stretches in which the lines a page draws moved in opposite directions. A description,
    not a test: no redraws, no p-value, one form of the attention measure.

    It reads what the gap rule's version 2 reads, with the one form a page draws: the yearly
    change in each 12-month average (`smooth_months`), each in its own standard deviations,
    and keeps the runs that meet the gap rule's months and size. Returns the runs with the
    periods they were read at, or None when the pair has too few periods to read.
    """
    ends_all = np.asarray(official.ends, dtype=np.int64)
    w = official.window
    if smooth_months and smooth_months > w:
        o = smoothed_official(official, smooth_months, min_frac)
        w = smooth_months
    else:
        o = np.asarray(official.change, dtype=float)
    a_all = window_mean(yearly_change(level), w, min_frac)
    pos = ends_all - first
    keep = (pos >= 0) & (pos < len(a_all)) & ~np.isnan(o)
    ok = np.zeros(len(pos), dtype=bool)
    ok[keep] = ~np.isnan(a_all[pos[keep]])
    keep &= ok
    ends, o, a = ends_all[keep], o[keep], a_all[pos[keep]]
    if len(ends) < 4:
        return None
    o_sd, a_sd = standardize(o), standardize(a)
    if np.isnan(o_sd).any() or np.isnan(a_sd).any():
        return None
    # A page says which way each line went over the whole stretch, so a run ends where the
    # official line turns. (The gap rule only asks that the two move apart.)
    runs: list[dict] = []
    for sign in (1.0, -1.0):
        one_way = np.where(np.sign(o_sd) == sign, o_sd, 0.0)
        runs += gap_runs(one_way, [a_sd], ends, official.step, rule)
    runs.sort(key=lambda r: r["first"])
    return {
        "runs": runs,
        "o": o_sd,
        "a": a_sd,
        "ends": ends,
    }


def gap_max_scores(
    o: np.ndarray,
    forms: Sequence[np.ndarray],
    ends: np.ndarray,
    step: int,
    rule: GapRule,
) -> np.ndarray:
    """The largest gap score in each row. `forms` are (draws, n) stacks. 0 where no run counts.

    The same rule as ``gap_runs``, written to run over thousands of surrogates at once.
    """
    o = np.asarray(o, dtype=float)
    draws, n = forms[0].shape
    opposite = np.broadcast_to(o != 0, (draws, n)).copy()
    size = np.broadcast_to(np.abs(o), (draws, n)).copy()
    for a in forms:
        opposite &= np.sign(a) == -np.sign(o)
        np.minimum(size, np.abs(a), out=size)
    best = np.zeros(draws)
    length = np.zeros(draws)
    total = np.zeros(draws)

    def close(mask):
        ok = mask & (length * step >= rule.min_months)
        with np.errstate(invalid="ignore", divide="ignore"):
            ok &= np.where(length > 0, total / np.maximum(length, 1), 0.0) >= rule.min_size
        np.maximum(best, np.where(ok, total * step, 0.0), out=best)
        length[mask] = 0
        total[mask] = 0

    for i in range(n):
        if i > 0 and ends[i] - ends[i - 1] != step:
            close(np.ones(draws, dtype=bool))
        inside = opposite[:, i]
        close(~inside)
        length[inside] += 1
        total[inside] += size[inside, i]
    close(np.ones(draws, dtype=bool))
    return best


# ------------------------------------------------------------------ one pair, start to finish
@dataclass(frozen=True)
class Settings:
    """The numbers from config/thresholds.yml that the pair arithmetic needs."""

    draws: int
    max_draws: int
    enough_exceedances: int
    seed: int
    gap: GapRule
    window_min_frac: float = 0.75
    # Version 2 of the gap rule reads each yearly change averaged over this many months (the
    # 12-month averages a chart draws). 0 is version 1: each period as published.
    gap_smooth_months: int = 0


def analyse(
    official: Official,
    attention: Attention,
    *,
    primary: str,
    level: str | None,
    settings: Settings,
    seed_key: int,
) -> dict:
    """Everything for one pair. `primary` is the form the figures are reported in (the share).
    `level` is the second form a gap must also show in, or None when the series has none.

    Returns the matched periods, per-form correlation with interval, per-form reliability,
    and (when `level` is given) the gap runs with the pair's p-value. Where a pair has both
    forms and the gap rule still cannot be read, `gaps` stays None and `gaps_unread` says why:
    "official_average" (too few periods at which the official figure has its average over
    `gap_smooth_months`), "periods" (too few periods with every figure the rule reads) or
    "flat" (a series that does not move over those periods).
    """
    m = match(official, attention, settings.window_min_frac)
    out: dict = {"matched": m, "forms": {}, "gaps": None, "gaps_unread": None}
    if m.n < 4:
        return out
    names = list(attention.forms)
    filled, starts, stops = zip(
        *(fill_inside(yearly_change(attention.forms[k])) for k in names), strict=True
    )
    start, stop = max(starts), min(stops)
    w = m.window
    # A window may hang over either end of the data by up to a quarter of its months, as it
    # may in the figures themselves, so the surrogates get the same allowance.
    at = m.pos - start + (w - 1)
    inside = (at >= 0) & (at < (stop - start) + 2 * (w - 1))
    usable = stop - start >= 24 and bool(inside.all())
    grid = (
        np.stack([f[start - s0 : stop - s0] for f, s0 in zip(filled, starts, strict=True)])
        if usable
        else np.empty((len(names), 0))
    )
    rng = np.random.default_rng([settings.seed, seed_key])
    observed_r = {k: float(correlation(m.a[k], m.o)) for k in names}

    def read(sur: np.ndarray, width: int, where: np.ndarray) -> dict[str, np.ndarray]:
        """Surrogate attention changes averaged over `width` months, at the grid positions
        `where`: one (count, n) stack per form."""
        edge = np.full(sur.shape[:-1] + (width - 1,), np.nan)
        mean = window_mean(
            np.concatenate([edge, sur, edge], axis=-1), width, settings.window_min_frac
        )
        return {k: mean[:, i, where] for i, k in enumerate(names)}

    first_raw = phase_randomize(grid, settings.draws, rng) if usable else None
    first = read(first_raw, w, at) if usable else None
    for k in names:
        null_r = correlation(first[k], m.o) if usable else np.array([])
        out["forms"][k] = {
            "r": observed_r[k],
            **interval(observed_r[k], null_r, m.n),
            "reliability": reliability(attention.forms[k], m.window),
        }
    if level is None or not usable:
        return out
    # What the gap rule reads. Version 1: each period as matched above. Version 2: every
    # change averaged over `gap_smooth_months` months, and the surrogates read the same way.
    smooth = settings.gap_smooth_months
    if smooth and smooth > w:
        g_w = smooth
        size = len(attention.forms[primary])
        pos = np.asarray(official.ends, dtype=np.int64) - attention.first
        g_o = smoothed_official(official, smooth, settings.window_min_frac)
        g_at = pos - start + (g_w - 1)
        keep = (pos >= 0) & (pos < size) & ~np.isnan(g_o)
        if keep.sum() < 4:
            out["gaps_unread"] = "official_average"
            return out
        keep &= (g_at >= 0) & (g_at < (stop - start) + 2 * (g_w - 1))
        # The pair is averaged over the months the redraws have, and no others. The redraws
        # cover the months in which every form has a yearly change. A form that is missing
        # months the two gap forms have (a log-ratio is undefined where the share is zero)
        # would otherwise leave the pair with periods no redraw can be read at.
        change = {}
        for k in (primary, level):
            d = yearly_change(attention.forms[k])
            d[:start] = np.nan
            d[stop:] = np.nan
            change[k] = window_mean(d, g_w, settings.window_min_frac)
        for c in change.values():
            ok = np.zeros(len(pos), dtype=bool)
            ok[keep] = ~np.isnan(c[pos[keep]])
            keep &= ok
        g_ends = np.asarray(official.ends, dtype=np.int64)[keep]
        g_o, g_at = g_o[keep], g_at[keep]
        g_a = {k: c[pos[keep]] for k, c in change.items()}
    else:
        g_w, g_ends, g_o, g_at = w, m.ends, m.o, at
        g_a = {primary: m.a[primary], level: m.a[level]}
    if len(g_ends) < 4:
        out["gaps_unread"] = "periods"
        return out
    o_gap = standardize(g_o)
    a_gap = {k: standardize(v) for k, v in g_a.items()}
    pair_forms = [a_gap[primary], a_gap[level]]
    if any(np.isnan(f).any() for f in pair_forms) or np.isnan(o_gap).any():
        out["gaps_unread"] = "flat"
        return out
    runs = gap_runs(o_gap, pair_forms, g_ends, m.step, settings.gap)
    top = max((r["score"] for r in runs), default=0.0)
    null_scores: list[np.ndarray] = []
    batch = first if g_w == w else read(first_raw, g_w, g_at)
    total = 0
    while True:
        stack = [standardize(batch[primary]), standardize(batch[level])]
        if any(np.isnan(f).any() for f in stack):
            # A redraw with a missing value scores zero, so nothing would ever beat the pair
            # and its p would come out as small as p can be. Stop instead.
            raise ValueError("a gap test's redraws have missing values at the periods it reads")
        null_scores.append(gap_max_scores(o_gap, stack, g_ends, m.step, settings.gap))
        total += len(null_scores[-1])
        exceed = int(sum((s >= top).sum() for s in null_scores))
        if top <= 0 or exceed >= settings.enough_exceedances or total >= settings.max_draws:
            break
        more = phase_randomize(grid, min(settings.draws, settings.max_draws - total), rng)
        batch = read(more, g_w, g_at)
    null = np.concatenate(null_scores)
    for r in runs:
        r["p"] = float((1 + (null >= r["score"]).sum()) / (len(null) + 1))
    out["gaps"] = {
        "runs": runs,
        "p": float((1 + (null >= top).sum()) / (len(null) + 1)) if top > 0 else 1.0,
        "draws": int(len(null)),
        "o": o_gap,
        "a": a_gap,
        "ends": g_ends,
        "smooth_months": g_w if g_w != w else 0,
    }
    return out


def joint_mean(
    matched: Sequence[Matched],
    levels: Sequence[np.ndarray],
    primary: str,
    settings: Settings,
    seed_key: int,
) -> dict | None:
    """The mean correlation across several issues of one city, with its interval.

    The issues' attention series come from the same months of the same source, so they are
    redrawn together with the same random phases, which keeps how they move with each other.
    The mean is taken on the Fisher z scale. Returns None when the series share too few
    months to redraw.
    """
    filled = [fill_inside(yearly_change(x)) for x in levels]
    start = max(s for _, s, _ in filled)
    stop = min(e for _, _, e in filled)
    if stop - start < 24:
        return None
    grid = np.stack([f[start - s0 : stop - s0] for f, s0, _ in filled])
    rng = np.random.default_rng([settings.seed, seed_key])
    sur = phase_randomize(grid, settings.draws, rng)
    z_obs: list[float] = []
    z_null = np.zeros(settings.draws)
    floor_sq = 0.0
    for i, m in enumerate(matched):
        w = m.window
        at = m.pos - start + (w - 1)
        inside = (at >= 0) & (at < (stop - start) + 2 * (w - 1))
        edge = np.full((settings.draws, w - 1), np.nan)
        mean = window_mean(
            np.concatenate([edge, sur[:, i, :], edge], axis=-1), w, settings.window_min_frac
        )
        a_star = mean[:, at[inside]]
        ok = ~np.isnan(a_star).any(axis=0)
        n = int(ok.sum())
        if n < 4:
            continue
        o = m.o[inside][ok]
        r = float(correlation(m.a[primary][inside][ok], o))
        if math.isnan(r):
            continue
        z_obs.append(float(fisher_z(r)))
        z_null += np.nan_to_num(fisher_z(correlation(a_star[:, ok], o)))
        floor_sq += 1.0 / (n - 3)
    k = len(z_obs)
    if k == 0:
        return None
    z = float(np.mean(z_obs))
    sd = max(float((z_null / k).std(ddof=1)), math.sqrt(floor_sq) / k)
    return {
        "r": math.tanh(z),
        "ci_low": math.tanh(z - Z95 * sd),
        "ci_high": math.tanh(z + Z95 * sd),
        "n_pairs": k,
    }
