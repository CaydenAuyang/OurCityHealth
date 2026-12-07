"""The study's test on made-up series (its ``src/test_synthetic.py``), through the ported code.

The random draws are made in the study's order from the same seed, so the results can be
compared with the study's published ``synthetic_test_results.json``.
"""

from __future__ import annotations

import numpy as np

from och_pipeline import stats as S
from och_pipeline.periods import month_index

START = month_index("2015-01")


def make_pair(name, n, beta, rng, freq="M", asym=None):
    """AR(1) official change; attention is beta times official plus AR(1) noise."""
    o = np.zeros(n)
    e = rng.normal(size=n)
    for i in range(1, n):
        o[i] = 0.8 * o[i - 1] + e[i]
    noise = np.zeros(n)
    e2 = rng.normal(size=n)
    for i in range(1, n):
        noise[i] = 0.8 * noise[i - 1] + e2[i]
    if asym:
        a = asym[0] * np.clip(o, 0, None) + asym[1] * np.clip(o, None, 0) + noise
    else:
        a = beta * o + noise
    a = a / a.std()
    o = o / o.std()
    return [
        {"pair": name, "t": START + i, "a": float(a[i]), "o": float(o[i]), "freq": freq}
        for i in range(n)
    ]


def many(prefix, count, n, beta, rng, **kw):
    rows = []
    for i in range(count):
        rows += make_pair(f"{prefix}{i}", n, beta, rng, **kw)
    return rows


def run() -> dict:
    rng = np.random.default_rng(0)
    out: dict = {}
    together = many("p", 12, 120, 0.6, rng)
    r = S.pooled_bootstrap(together, reps=400)
    out["series_that_move_together"] = {
        "slope": r["beta"]["est"],
        "ci_low": r["beta"]["ci_low"],
        "ci_high": r["beta"]["ci_high"],
        "interval_excludes_zero": bool(r["beta"]["ci_low"] > 0),
    }
    r0 = S.pooled_bootstrap(many("p", 12, 120, 0.0, rng), reps=400)
    out["series_that_do_not"] = {
        "slope": r0["beta"]["est"],
        "ci_low": r0["beta"]["ci_low"],
        "ci_high": r0["beta"]["ci_high"],
        "interval_includes_zero": bool(r0["beta"]["ci_low"] < 0 < r0["beta"]["ci_high"]),
    }
    fp = 0
    trials = 40
    for k in range(trials):
        rr = S.pooled_bootstrap(many("p", 8, 120, 0.0, rng), reps=200, seed=k)
        fp += not (rr["beta"]["ci_low"] < 0 < rr["beta"]["ci_high"])
    out["false_positive_check"] = {
        "trials": trials,
        "intervals_that_wrongly_excluded_zero": int(fp),
        "rate": fp / trials,
        "nominal_rate": 0.05,
    }
    ra = S.pooled_bootstrap(many("p", 12, 120, None, rng, asym=(0.9, 0.1)), split=True, reps=400)
    out["asymmetry_built_in"] = {
        "worse": ra["beta_worse"]["est"],
        "better": ra["beta_better"]["est"],
        "diff_ci_low": ra["diff"]["ci_low"],
        "diff_ci_high": ra["diff"]["ci_high"],
    }
    rs = S.pooled_bootstrap(together, split=True, reps=400)
    out["symmetric_diff_interval"] = (rs["diff"]["ci_low"], rs["diff"]["ci_high"])
    mix = make_pair("long", 240, 0.9, rng) + many("s", 9, 10, 0.0, rng, freq="A")
    out["equal_weight_beta"] = S.pooled_fit(mix)["beta"]
    # lead and lag: attention follows official by 3 months
    n = 140
    raw = rng.normal(size=n)
    o = np.array([raw[i - 5 : i + 1].mean() for i in range(5, n)])
    a = np.roll(o, 3) + 0.05 * rng.normal(size=len(o))
    months = [START + i for i in range(len(o))]
    ll = S.lag_perm_test(
        dict(zip(months[3:], a[3:].tolist(), strict=True)),
        dict(zip(months[3:], o[3:].tolist(), strict=True)),
        reps=200,
    )
    out["lead_lag_built_in_3_months"] = {
        "best_lag": ll["best_lag"],
        "r": ll["best_r"],
        "p_perm": ll["p_perm"],
    }
    return out
