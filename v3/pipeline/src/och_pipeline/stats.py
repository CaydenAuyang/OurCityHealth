"""The statistics behind every figure: yearly change, pooled regression with one intercept per
pair, moving-block bootstrap, lead and lag, opposite-direction share, false-discovery control.

Ported from ``src/stats_lib.py`` in CaydenAuyang/measuring-what-matters (the fall 2026 study).
The arithmetic and the random-number calls are kept in the same order, so that the same inputs
and seeds give the study's published numbers. ``tests/test_study_reproduction.py`` checks that
against the study's ``results.json``.

A series is a ``dict`` from month index (see ``periods``) to a float. No language model is
involved anywhere in this module.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence

import numpy as np

Series = dict[int, float]

# A 12-month block in each frequency: monthly, quarterly, annual.
BLOCK = {"M": 12, "Q": 4, "A": 1}


def _clean(s: Mapping[int, float]) -> tuple[np.ndarray, np.ndarray]:
    """Sorted month indexes and values, with missing values dropped."""
    keys = sorted(k for k, v in s.items() if v is not None and not math.isnan(v))
    return np.array(keys, dtype=np.int64), np.array([s[k] for k in keys], dtype=float)


def _lookup(idx: np.ndarray, val: np.ndarray, want: np.ndarray) -> np.ndarray:
    """Values at the wanted month indexes, NaN where the series has none."""
    table = dict(zip(idx.tolist(), val.tolist(), strict=True))
    return np.array([table.get(int(k), np.nan) for k in want], dtype=float)


# ------------------------------------------------------------------ yearly change
def yearly_change(s: Mapping[int, float], rule: str, worse_when: str) -> Series:
    """Compare each value with the value exactly 12 months earlier. Positive means worse.

    rule: ``pct_log`` (100 times the natural log of the ratio), ``points`` (difference) or
    ``inflation_points`` (change in the 12-month rate of increase).
    worse_when: ``higher``, ``lower`` or ``faster``. Only ``lower`` flips the sign.
    """
    idx, cur = _clean(s)
    prev = _lookup(idx, cur, idx - 12)
    if rule == "pct_log":
        ok = (cur > 0) & (prev > 0)
        ch = np.full(len(cur), np.nan)
        ch[ok] = 100 * np.log(cur[ok] / prev[ok])
    elif rule == "points":
        ch = cur - prev
    elif rule == "inflation_points":
        infl = 100 * (cur / prev - 1)
        ch = infl - _lookup(idx, infl, idx - 12)
    else:
        raise ValueError(f"unknown change rule: {rule}")
    if worse_when == "lower":
        ch = -ch
    elif worse_when not in ("higher", "faster"):
        raise ValueError(f"unknown direction: {worse_when}")
    return {int(k): float(v) for k, v in zip(idx, ch, strict=True) if not np.isnan(v)}


def window_mean(
    att: Mapping[int, float], end_months: Iterable[int], window: int, min_frac: float = 0.75
) -> Series:
    """Mean of a monthly series over the `window` months ending at each end month.

    A window needs at least `min_frac` of its months present, otherwise it has no value.
    """
    need = max(1, int(math.ceil(window * min_frac)))
    out: Series = {}
    for t in end_months:
        vals = [att[t - k] for k in range(window) if (t - k) in att and not math.isnan(att[t - k])]
        if len(vals) >= need:
            out[int(t)] = float(np.mean(np.array(vals, dtype=float)))
    return out


# ------------------------------------------------------------------ pooled regression
def _fit_arrays(a, o, gid, ng, w, split):
    """Weighted least squares with one intercept per pair (weighted demeaning inside a pair)."""
    sw = np.bincount(gid, w, ng)

    def dm(x):
        return x - (np.bincount(gid, w * x, ng) / sw)[gid]

    ad = dm(a)
    if not split:
        od = dm(o)
        den = np.sum(w * od * od)
        return {"beta": float(np.sum(w * od * ad) / den) if den > 0 else np.nan}
    op = dm(np.clip(o, 0, None))
    om = dm(np.clip(o, None, 0))
    x = np.column_stack([op, om])
    xtx = x.T @ (x * w[:, None])
    xty = x.T @ (w * ad)
    try:
        bb = np.linalg.solve(xtx, xty)
    except np.linalg.LinAlgError:
        bb = np.array([np.nan, np.nan])
    return {
        "beta_worse": float(bb[0]),
        "beta_better": float(bb[1]),
        "diff": float(bb[0] - bb[1]),
    }


class Pooled:
    """Matched changes for several pairs, sorted by pair and then by month.

    rows: mappings with ``pair`` (str), ``t`` (month index), ``a`` (attention change in
    standard deviations), ``o`` (official change in standard deviations) and ``freq``.
    """

    def __init__(self, rows: Iterable[Mapping]):
        rows = sorted(rows, key=lambda r: (r["pair"], r["t"]))
        self.rows = rows
        self.pairs = sorted({r["pair"] for r in rows})
        code = {p: i for i, p in enumerate(self.pairs)}
        self.gid = np.array([code[r["pair"]] for r in rows], dtype=np.int64)
        self.a = np.array([r["a"] for r in rows], dtype=float)
        self.o = np.array([r["o"] for r in rows], dtype=float)
        self.ng = len(self.pairs)
        n = np.bincount(self.gid, minlength=self.ng)
        self.w = 1.0 / n[self.gid]  # every pair gets equal total weight
        self.bounds = np.concatenate([[0], np.cumsum(n)])
        first = {}
        for r in rows:
            first.setdefault(r["pair"], r["freq"])
        self.freqs = [first[p] for p in self.pairs]

    def __len__(self) -> int:
        return len(self.rows)


def pooled_fit(rows: Iterable[Mapping], split: bool = False) -> dict[str, float]:
    """Slope of attention change on official change, one intercept per pair, equal pair weights.

    Returns ``{"beta"}``, or ``{"beta_worse", "beta_better", "diff"}`` when split is true.
    """
    p = Pooled(rows)
    return _fit_arrays(p.a, p.o, p.gid, p.ng, p.w, split)


def block_resample_index(n: int, block: int, rng: np.random.Generator) -> np.ndarray:
    """Moving-block bootstrap: indexes for one resample of a series of length n."""
    if block <= 1 or n <= block:
        return rng.integers(0, n, n)
    nb = int(np.ceil(n / block))
    starts = rng.integers(0, n - block + 1, nb)
    return (starts[:, None] + np.arange(block)[None, :]).ravel()[:n]


def pooled_bootstrap(
    rows: Iterable[Mapping],
    split: bool = False,
    reps: int = 2000,
    seed: int = 1,
    block_months: int = 12,
) -> dict:
    """Block bootstrap with 12-month blocks inside every pair.

    Returns point estimates, 95% intervals and bootstrap p-values, plus ``_n`` with the number
    of observations, pairs and independent pair-years.
    """
    p = Pooled(rows)
    rng = np.random.default_rng(seed)
    point = _fit_arrays(p.a, p.o, p.gid, p.ng, p.w, split)
    bounds = p.bounds
    blocks = [max(1, int(round(BLOCK[f] * block_months / 12))) for f in p.freqs]
    draws = {k: np.empty(reps) for k in point}
    for r in range(reps):
        idx = np.concatenate(
            [
                bounds[g] + block_resample_index(int(bounds[g + 1] - bounds[g]), blocks[g], rng)
                for g in range(p.ng)
            ]
        )
        est = _fit_arrays(p.a[idx], p.o[idx], p.gid, p.ng, p.w, split)
        for k in point:
            draws[k][r] = est[k]
    out: dict = {}
    for k in point:
        dd = draws[k][~np.isnan(draws[k])]
        lo, hi = np.percentile(dd, [2.5, 97.5])
        pv = 2 * min((dd <= 0).mean(), (dd >= 0).mean())
        pv = min(1.0, max(pv, 1.0 / (len(dd) + 1)))
        out[k] = {"est": point[k], "ci_low": float(lo), "ci_high": float(hi), "p_boot": float(pv)}
    n_eff = sum((bounds[g + 1] - bounds[g]) / BLOCK[p.freqs[g]] for g in range(p.ng))
    out["_n"] = {
        "n_obs": int(len(p)),
        "n_pairs": int(p.ng),
        "n_eff_years": float(round(float(n_eff), 1)),
    }
    return out


# ------------------------------------------------------------------ pair level
def pair_corr_boot(a: Sequence[float], o: Sequence[float], block: int, reps=2000, seed=2) -> dict:
    """Correlation of one pair's changes with a block-bootstrap interval and p-value."""
    a = np.asarray(a, float)
    o = np.asarray(o, float)
    n = len(a)
    if n < 4 or np.std(a) == 0 or np.std(o) == 0:
        return {"r": np.nan, "p": np.nan, "ci_low": np.nan, "ci_high": np.nan, "n": int(n)}
    r = float(np.corrcoef(a, o)[0, 1])
    rng = np.random.default_rng(seed)
    d = []
    for _ in range(reps):
        idx = block_resample_index(n, block, rng)
        aa, oo = a[idx], o[idx]
        if np.std(aa) > 0 and np.std(oo) > 0:
            d.append(np.corrcoef(aa, oo)[0, 1])
    d = np.array(d)
    p = 2 * min((d <= 0).mean(), (d >= 0).mean())
    p = min(1.0, max(p, 1.0 / (len(d) + 1)))
    lo, hi = np.percentile(d, [2.5, 97.5])
    return {"r": r, "p": float(p), "ci_low": float(lo), "ci_high": float(hi), "n": int(n)}


def benjamini_hochberg(pvals: Sequence[float]) -> np.ndarray:
    """Benjamini-Hochberg adjusted p-values. Missing p-values stay missing."""
    p = np.asarray(pvals, float)
    out = np.full(len(p), np.nan)
    ok = ~np.isnan(p)
    m = int(ok.sum())
    if m == 0:
        return out
    order = np.argsort(p[ok])
    ranked = p[ok][order]
    adj = ranked * m / (np.arange(m) + 1)
    adj = np.minimum.accumulate(adj[::-1])[::-1]
    res = np.empty(m)
    res[order] = np.minimum(adj, 1.0)
    out[ok] = res
    return out


# ------------------------------------------------------------------ lead and lag
def _grid(a: Mapping[int, float], o: Mapping[int, float]) -> tuple[np.ndarray, np.ndarray]:
    lo = min(min(a), min(o))
    hi = max(max(a), max(o))
    months = range(lo, hi + 1)
    return (
        np.array([a.get(m, np.nan) for m in months], dtype=float),
        np.array([o.get(m, np.nan) for m in months], dtype=float),
    )


def _lagc(av: np.ndarray, ov: np.ndarray, lags: Iterable[int], min_n: int = 24) -> dict:
    out = {}
    n = len(av)
    for k in lags:  # corr(a[t+k], o[t])
        if k >= 0:
            x, y = av[k:], ov[: n - k]
        else:
            x, y = av[: n + k], ov[-k:]
        m = ~np.isnan(x) & ~np.isnan(y)
        if m.sum() >= min_n and np.std(x[m]) > 0 and np.std(y[m]) > 0:
            out[k] = float(np.corrcoef(x[m], y[m])[0, 1])
        else:
            out[k] = np.nan
    return out


def lag_corr(a: Mapping[int, float], o: Mapping[int, float], lags=range(-12, 13)) -> dict:
    """corr(a[t+k], o[t]). k above zero means a moves after o."""
    av, ov = _grid(a, o)
    return _lagc(av, ov, lags)


def lag_perm_test(
    a: Mapping[int, float], o: Mapping[int, float], reps=1000, seed=3, lags=range(-12, 13)
) -> dict:
    """Permutation test by circular shifts of the attention series.

    Returns the lag with the largest absolute correlation, that correlation, and the share of
    shifted series whose peak is at least as large.
    """
    av, ov = _grid(a, o)
    obs = _lagc(av, ov, lags)
    vals = {k: v for k, v in obs.items() if not np.isnan(v)}
    if not vals:
        return {"best_lag": None, "best_r": np.nan, "p_perm": np.nan, "by_lag": obs}
    best = max(vals, key=lambda k: abs(vals[k]))
    peak = abs(vals[best])
    rng = np.random.default_rng(seed)
    n = len(av)
    cnt = 0
    done = 0
    for _ in range(reps):
        sh = int(rng.integers(13, n - 13)) if n > 40 else int(rng.integers(1, max(2, n)))
        v = [abs(x) for x in _lagc(np.roll(av, sh), ov, lags).values() if not np.isnan(x)]
        if v:
            done += 1
            cnt += max(v) >= peak
    return {
        "best_lag": int(best),
        "best_r": float(vals[best]),
        "p_perm": float((cnt + 1) / (done + 1)),
        "by_lag": obs,
    }


# ------------------------------------------------------------------ opposite movement
def opposite_share(a: Sequence[float], o: Sequence[float]) -> tuple[float, int]:
    """Share of periods where attention and the official measure moved in opposite directions."""
    a = np.asarray(a, float)
    o = np.asarray(o, float)
    m = (a != 0) & (o != 0) & ~np.isnan(a) & ~np.isnan(o)
    if m.sum() == 0:
        return np.nan, 0
    return float((np.sign(a[m]) != np.sign(o[m])).mean()), int(m.sum())


def opposite_runs(rows: Iterable[Mapping], min_len: int = 6) -> list[dict]:
    """Runs of consecutive months moving in opposite directions.

    rows: mappings with ``t`` (month index), ``a`` and ``o``. Returns one dict per run of at
    least `min_len` months.
    """
    from .periods import month_text

    d = sorted(rows, key=lambda r: r["t"])
    t = [r["t"] for r in d]
    a = np.array([r["a"] for r in d], dtype=float)
    o = np.array([r["o"] for r in d], dtype=float)
    opp = (np.sign(a) != np.sign(o)) & (a != 0) & (o != 0)
    runs, start = [], None
    for i in range(len(d)):
        consecutive = i > 0 and t[i] - t[i - 1] == 1
        if opp[i] and start is not None and consecutive:
            continue
        if start is not None and (not opp[i] or not consecutive):
            if i - start >= min_len:
                runs.append((start, i - 1))
            start = None
        if opp[i] and start is None:
            start = i
    if start is not None and len(d) - start >= min_len:
        runs.append((start, len(d) - 1))
    out = []
    for s, e in runs:
        sa, so = a[s : e + 1], o[s : e + 1]
        out.append(
            {
                "start": month_text(t[s]),
                "end": month_text(t[e]),
                "months": int(e - s + 1),
                "official_direction": "worsening" if so.mean() > 0 else "improving",
                "attention_direction": "rising" if sa.mean() > 0 else "falling",
                "mean_official_change_sd": float(so.mean()),
                "mean_attention_change_sd": float(sa.mean()),
            }
        )
    return out
