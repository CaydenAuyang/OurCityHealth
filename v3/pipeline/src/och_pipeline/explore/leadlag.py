"""Does one voice move before another? The lead-lag arithmetic.

For a pair (a fixed side, usually the official figure, and an attention side), both are put
in yearly changes on one monthly grid, as the alignment code does. The attention change is
averaged over the months each official value covers. Then the correlation is taken at every
lag from -K to +K periods, where a positive lag means the attention value is taken from k
periods *before* the official one (attention moves first).

The lead score of a pair is

    D = mean over k = 1..K of [ r(+k) - r(-k) ], times the sign of the mean of all r(k).

Under a relation with no lead, r(+k) and r(-k) are the same in expectation, whatever the
noise on either side, because both are the autocorrelation of the shared movement at lag k.
So D is centred on zero. A positive D means attention moves first, in the direction of the
relation. A negative D means the official figure moves first.

Chance is measured as in the alignment code: the attention series is redrawn with its own
rhythm and random timing (``core.phase_randomize``), and D is recomputed on each redraw.
When several attention series are tested together, every series in one redraw gets the same
random phases, so they keep their relation to each other (searches in neighbouring cities
move together, and a pooled test must not treat them as separate evidence).

Nothing here reads a file.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from ..alignment import core


@dataclass
class Pair:
    """One pair on a group's common monthly grid.

    fixed: the fixed side's yearly change on the grid (NaN where it has no value), signed so
        positive means worse for an official figure.
    att_change: the attention side's monthly yearly change on the same grid, unwindowed,
        with NaN where it has none.
    step: months between the fixed side's periods (1, 3 or 12).
    window: months each fixed value covers; attention is averaged over the same months.
    """

    key: tuple
    fixed: np.ndarray
    att_change: np.ndarray
    step: int
    window: int
    meta: dict = field(default_factory=dict)

    @property
    def lags(self) -> int:
        """K: lags up to a year, in periods."""
        return max(1, 12 // self.step)


def windowed(change: np.ndarray, window: int) -> np.ndarray:
    """Attention change averaged over the months a fixed value covers (last axis)."""
    if window == 1:
        return np.asarray(change, dtype=float)
    return core.window_mean(change, window, 0.75)


def lag_profile(
    att: np.ndarray,
    fixed: np.ndarray,
    step: int,
    lags: int,
    min_points: int,
    t_range: tuple[int, int] | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Correlation of attention at t - k*step with the fixed side at t, for k = -lags..lags.

    att: (D, M) windowed attention changes, all rows with the same NaN pattern (the first row's
    pattern is used). fixed: (M,). t_range: the first and last grid position of t that every
    lag may use, so all lags are read over the same official periods. Returns (D, 2*lags+1)
    correlations (NaN where a lag has fewer than ``min_points`` matched periods) and the
    matched counts per lag.
    """
    att = np.atleast_2d(att)
    m = len(fixed)
    ok_a = ~np.isnan(att[0])
    ok_f = ~np.isnan(fixed)
    t = np.arange(m)
    out = np.full((att.shape[0], 2 * lags + 1), np.nan)
    counts = np.zeros(2 * lags + 1, dtype=int)
    for j, k in enumerate(range(-lags, lags + 1)):
        src = t - k * step
        valid = (src >= 0) & (src < m)
        if t_range is not None:
            valid &= (t >= t_range[0]) & (t <= t_range[1])
        valid[valid] &= ok_f[t[valid]] & ok_a[src[valid]]
        tt, ss = t[valid], src[valid]
        counts[j] = len(tt)
        if len(tt) >= min_points:
            out[:, j] = core.correlation(att[:, ss], fixed[tt])
    return out, counts


def lead_score(profile: np.ndarray) -> np.ndarray:
    """D for each row of a lag profile (see the module text). NaN if any lag is missing."""
    profile = np.atleast_2d(profile)
    k = (profile.shape[1] - 1) // 2
    ahead = profile[:, k + 1 :]
    behind = profile[:, :k][:, ::-1]
    diff = (ahead - behind).mean(axis=1)
    sign = np.sign(profile.mean(axis=1))
    sign = np.where(sign == 0, 1.0, sign)
    return diff * sign


def level_score(profile: np.ndarray) -> np.ndarray:
    """The plain correlation at lag zero, for the 'do they move together at all' angle."""
    profile = np.atleast_2d(profile)
    return profile[:, (profile.shape[1] - 1) // 2]


def mask_months(series: np.ndarray, first: int, drop: tuple[int, int] | None) -> np.ndarray:
    """NaN for grid months whose yearly change touches the months in ``drop`` (inclusive).

    A yearly change at t compares t with t-12, so it touches the stretch when either does.
    """
    if drop is None:
        return series
    out = np.array(series, dtype=float, copy=True)
    t = first + np.arange(out.shape[-1])
    lo, hi = drop
    touch = ((t >= lo) & (t <= hi)) | ((t - 12 >= lo) & (t - 12 <= hi))
    out[..., touch] = np.nan
    return out


def fixed_mask(pair: Pair, first: int, drop: tuple[int, int] | None) -> np.ndarray:
    """The fixed side with every period whose window touches ``drop`` removed."""
    if drop is None:
        return pair.fixed
    touched = np.isnan(mask_months(np.zeros(len(pair.fixed)), first, drop))
    if pair.window > 1:
        touched = (core.window_mean(np.where(touched, 1.0, 0.0), pair.window, 0.0) > 0) | touched
    out = pair.fixed.copy()
    out[touched] = np.nan
    return out


@dataclass(frozen=True)
class Options:
    draws: int = 2000
    chunk: int = 250
    seed: int = 20261209
    min_points_monthly: int = 36
    min_points_periods: int = 8
    drop: tuple[int, int] | None = None  # months removed from both sides (inclusive)


def _min_points(step: int, opt: Options) -> int:
    return opt.min_points_monthly if step == 1 else opt.min_points_periods


def t_range(fixed: np.ndarray, step: int, lags: int) -> tuple[int, int] | None:
    """Official periods at least a year inside the stretch both sides cover.

    Every lag is read over these same periods. Without the trim, the lags that reach past
    either end of the official series would be read over fewer periods than the others.
    """
    ok = np.flatnonzero(~np.isnan(fixed))
    if len(ok) == 0:
        return None
    lo, hi = int(ok[0]) + lags * step, int(ok[-1]) - lags * step
    return (lo, hi) if hi > lo else None


def official_filled(fixed: np.ndarray) -> np.ndarray:
    """The official change on every month of the grid: straight lines between its values
    and flat beyond its ends. Used only to build no-lead redraws, never as a figure."""
    ok = np.flatnonzero(~np.isnan(fixed))
    x = np.arange(len(fixed))
    return np.interp(x, ok, fixed[ok])


def contemporaneous_slope(att_w: np.ndarray, fixed: np.ndarray, rng_t) -> float:
    """Least-squares slope of the attention change on the official change at lag zero."""
    t = np.arange(len(fixed))
    ok = ~np.isnan(att_w) & ~np.isnan(fixed)
    if rng_t is not None:
        ok &= (t >= rng_t[0]) & (t <= rng_t[1])
    a, o = att_w[ok], fixed[ok]
    oc = o - o.mean()
    den = float((oc * oc).sum())
    return float(((a - a.mean()) * oc).sum() / den) if den > 0 else 0.0


def run_group(pairs: list[Pair], first: int, opt: Options) -> dict:
    """Observed and redrawn lead scores and lag-zero correlations for a group of pairs that
    share one grid. One set of random phases per redraw for every series in the group.

    Two kinds of redraw:

    * independent (for the lag-zero correlation): the attention series redrawn on its own,
      so it has no relation to the official figure. As in the alignment code.
    * no lead (for the lead score): the attention series rebuilt as the part the official
      figure explains at lag zero, plus its own remainder redrawn. Such a series moves with
      the official figure in the same month, as strongly as the real one does, and never
      before or after it. The spread of the lead score across these redraws is how far a
      relation with no lead carries it by chance.

    Returns {"keys", "observed": {"lead", "level", "profile", "counts", "slope"},
    "null": {"lead": (draws, P), "level": (draws, P)}} with NaN for pairs that fall short of
    the minimum number of points at some lag.
    """
    n_pairs = len(pairs)
    if n_pairs == 0:
        return {"keys": [], "observed": None, "null": None}
    m = len(pairs[0].fixed)
    att_real, fixed, ranges, slopes, filled_o = [], [], [], [], []
    obs_lead = np.full(n_pairs, np.nan)
    obs_level = np.full(n_pairs, np.nan)
    profiles, counts = [], []
    for i, p in enumerate(pairs):
        a = windowed(mask_months(p.att_change, first, opt.drop), p.window)
        f = fixed_mask(p, first, opt.drop)
        okat = np.flatnonzero(~np.isnan(a))
        span = np.zeros(m, dtype=bool)
        if len(okat):
            span[okat[0] : okat[-1] + 1] = True
        tr = t_range(np.where(span, f, np.nan), p.step, p.lags)
        att_real.append(a)
        fixed.append(f)
        ranges.append(tr)
        if tr is None:
            profiles.append(None)
            counts.append(None)
            slopes.append(0.0)
            filled_o.append(np.zeros(m))
            continue
        prof, cnt = lag_profile(a, f, p.step, p.lags, _min_points(p.step, opt), tr)
        profiles.append(prof[0])
        counts.append(cnt)
        obs_lead[i] = lead_score(prof)[0]
        obs_level[i] = level_score(prof)[0]
        slopes.append(contemporaneous_slope(a, f, tr))
        filled_o.append(official_filled(fixed_mask(p, first, None)))

    # The redraws are made from each series' monthly yearly change, filled inside and laid on
    # one common stretch, so one set of phases fits all of them.
    def stack_of(series: list[np.ndarray]) -> tuple[np.ndarray, int, int]:
        # A series that starts late or ends early (two cities' search starts a year or two
        # after the rest) is held at its first and last value over the missing months, so one
        # set of phases fits all. Those months are never read: the redraws are masked to the
        # months the real series has.
        filled, starts, stops = zip(*(core.fill_inside(x) for x in series), strict=True)
        start, stop = min(starts), max(stops)
        if min(b - a for a, b in zip(starts, stops, strict=True)) < 24:
            raise ValueError("a series is too short to redraw")
        rows = [
            np.pad(f, (s0 - start, stop - s1), mode="edge")
            for f, s0, s1 in zip(filled, starts, stops, strict=True)
        ]
        return np.stack(rows), start, stop

    raw = [p.att_change for p in pairs]
    remainder = [p.att_change - slopes[i] * filled_o[i] for i, p in enumerate(pairs)]
    stack_ind, s0, s1 = stack_of(raw)
    stack_rem, r0, r1 = stack_of(remainder)
    rng = np.random.default_rng(opt.seed)
    null_lead = np.full((opt.draws, n_pairs), np.nan)
    null_level = np.full((opt.draws, n_pairs), np.nan)
    done = 0
    while done < opt.draws:
        k = min(opt.chunk, opt.draws - done)
        sur_ind = core.phase_randomize(stack_ind, k, rng)
        sur_rem = core.phase_randomize(stack_rem, k, rng)
        for i, p in enumerate(pairs):
            if math.isnan(obs_lead[i]):
                continue
            keep = np.isnan(att_real[i])[None, :]
            for kind in ("level", "lead"):
                grid = np.full((k, m), np.nan)
                if kind == "level":
                    grid[:, s0:s1] = sur_ind[:, i, :]
                else:
                    grid[:, r0:r1] = sur_rem[:, i, :]
                    grid = grid + slopes[i] * filled_o[i][None, :]
                g = windowed(mask_months(grid, first, opt.drop), p.window)
                g = np.where(keep, np.nan, g)
                if np.isnan(g[:, ~keep[0]]).any():
                    raise ValueError(f"a redraw has a missing value for {p.key}")
                prof, _ = lag_profile(
                    g, fixed[i], p.step, p.lags, _min_points(p.step, opt), ranges[i]
                )
                if kind == "level":
                    null_level[done : done + k, i] = level_score(prof)
                else:
                    null_lead[done : done + k, i] = lead_score(prof)
        done += k
    return {
        "keys": [p.key for p in pairs],
        "observed": {
            "lead": obs_lead,
            "level": obs_level,
            "profile": profiles,
            "counts": counts,
            "slope": np.array(slopes),
        },
        "null": {"lead": null_lead, "level": null_level},
    }


def two_sided_p(observed: float, null: np.ndarray) -> float:
    """Share of redraws at least as far from zero as the observed value (counting the
    observed one, so p is never zero)."""
    null = null[~np.isnan(null)]
    if math.isnan(observed) or len(null) == 0:
        return math.nan
    return float((1 + np.sum(np.abs(null) >= abs(observed))) / (1 + len(null)))


def pooled(result: dict, members: np.ndarray, stat: str = "lead") -> dict:
    """Mean score over the member pairs, against the same mean on every redraw.

    For the level angle the mean is taken on Fisher's z scale.
    """
    obs = result["observed"][stat][members]
    nul = result["null"][stat][:, members]
    keep = ~np.isnan(obs)
    obs, nul = obs[keep], nul[:, keep]
    if len(obs) == 0:
        return {"n": 0, "mean": None, "p": None}
    if stat == "level":
        o = float(np.tanh(core.fisher_z(obs).mean()))
        nm = np.tanh(core.fisher_z(nul).mean(axis=1))
    else:
        o = float(obs.mean())
        nm = nul.mean(axis=1)
    return {
        "n": int(len(obs)),
        "mean": o,
        "p": two_sided_p(o, nm),
        "null_sd": float(np.nanstd(nm, ddof=1)),
    }
