"""Agreement between coders: weighted Cohen's kappa and the weights that carry a validation
sample back to the full labeled sample.

Ported from ``wkappa`` and ``rake_weights`` in ``src/validation_lib.py`` of the fall 2026 study.
A category is published in a city only at kappa 0.61 or higher (config/gates.yml).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import numpy as np


def weighted_kappa(a: Sequence, b: Sequence, w: Sequence[float] | None, labels: Sequence) -> float:
    """Cohen's kappa between two coders' labels, with one weight per item."""
    a = np.asarray(a)
    b = np.asarray(b)
    w = np.ones(len(a)) if w is None else np.asarray(w, float)
    total = w.sum()
    po = (w * (a == b)).sum() / total
    pe = sum(((w * (a == k)).sum() / total) * ((w * (b == k)).sum() / total) for k in labels)
    return float((po - pe) / (1 - pe)) if pe < 1 else float("nan")


def category_kappa(a: Sequence, b: Sequence, w: Sequence[float] | None, label) -> float:
    """Kappa for one category against everything else."""
    a = np.asarray(a)
    b = np.asarray(b)
    return weighted_kappa(a == label, b == label, w, [True, False])


def rake_weights(
    strata: Sequence[str],
    pool_counts: Mapping[str, int],
    outlets: Sequence[str] | None = None,
    outlet_counts: Mapping[str, int] | None = None,
    iters: int = 100,
) -> np.ndarray:
    """Weights that match a validation sample to the full labeled sample.

    First margin: the first coder's category, in proportion to its count in the full sample.
    Second margin, when outlets are given: the outlet, in proportion to its weight in the
    attention index. The two margins are matched by raking. Weights average 1.
    """
    cat = np.asarray(strata)
    w = np.ones(len(cat))
    n_pool = sum(pool_counts.values())
    tc = {k: pool_counts.get(k, 0) / n_pool for k in set(cat.tolist())}
    tsum = sum(tc.values())
    tc = {k: v / tsum for k, v in tc.items()}
    to = None
    out = None
    if outlets is not None and outlet_counts:
        out = np.asarray(outlets)
        m = sum(outlet_counts.get(o, 0) for o in set(out.tolist()))
        to = {o: outlet_counts.get(o, 0) / m for o in set(out.tolist())} if m else None
    for _ in range(iters if to else 1):
        tot = w.sum()
        for k, t in tc.items():
            mask = cat == k
            cur = w[mask].sum() / tot
            if cur > 0:
                w[mask] *= t / cur
        if to:
            tot = w.sum()
            for o, t in to.items():
                mask = out == o
                cur = w[mask].sum() / tot
                if cur > 0 and t > 0:
                    w[mask] *= t / cur
    return w * len(cat) / w.sum()
