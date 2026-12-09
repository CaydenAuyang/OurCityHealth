"""Made-up series with known answers for the lead-lag test.

Run with ``python -m och_pipeline.explore.made_up_leadlag``. It writes
``v3/docs/explore/lead-lag-made-up.json``, which ``lead-lag.md`` quotes. This was run, and its
results written down, before the lead-lag test was run on any real city.

Kinds of pair:

* unrelated: the two sides have nothing to do with each other.
* together: both sides are noisy views of the same movement in the same month. No lead. The
  noise is put on one side, the other or both, because a lead test that mistakes "less
  noisy" for "earlier" would call a lead here.
* shock together: as above, plus one large shared shock (like spring 2020) in the same month.
* attention first / official first: attention sees the movement L months before (or after)
  the official figure does.

Families of pairs test the pooled score: 30 pairs whose official sides share one movement
(a national cycle) and whose attention sides share another, so the pairs are not separate
evidence.
"""

from __future__ import annotations

import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from ..alignment import core
from ..alignment.made_up import ar1, level
from . import leadlag as L

MONTHS = 275  # Jan 2004 to Nov 2026, like a search file
NEWS_MONTHS = 83  # Jan 2020 to Nov 2026, like a news file
FIRST = 2004 * 12
OUT = Path(__file__).resolve().parents[4] / "docs" / "explore" / "lead-lag-made-up.json"


def _as_pair(o_level: np.ndarray, s_level: np.ndarray, freq: str, key) -> L.Pair:
    n = len(o_level)
    att = core.yearly_change(s_level)
    if freq == "M":
        fixed = core.yearly_change(o_level)
        return L.Pair(key=key, fixed=fixed, att_change=att, step=1, window=1)
    # Annual: the yearly change of the annual mean, at each December.
    d = core.window_mean(core.yearly_change(o_level), 12, 1.0)
    fixed = np.full(n, np.nan)
    ends = np.arange(11, n, 12)
    fixed[ends] = d[ends]
    return L.Pair(key=key, fixed=fixed, att_change=att, step=12, window=12)


def latent(n: int, rng: np.random.Generator, shock: bool = False) -> np.ndarray:
    x = ar1(n, 1.0, rng)
    if shock:
        t = int(rng.integers(n // 3, 2 * n // 3))
        size = 12.0 * rng.choice([-1, 1])
        x[t:] += size * np.exp(-np.arange(n - t) / 10.0)
    return x


def one_pair(kind: str, n: int, rng: np.random.Generator, freq: str, lead: int = 0, idx=0):
    """A pair of one kind. ``lead`` > 0: attention sees the movement that many months first."""
    if kind.startswith("unrelated:"):
        _, ka, ko = kind.split(":")
        return _as_pair(level(ko, n, rng), level(ka, n, rng), freq, (kind, idx))
    noise_o, noise_a = {
        "together:quiet-official": (0.3, 3.0),
        "together:quiet-attention": (3.0, 0.3),
        "together:both-noisy": (3.0, 3.0),
        "shock-together": (0.3, 3.0),
        "attention-first": (0.3, 3.0),
        "official-first": (0.3, 3.0),
    }[kind]
    shift = abs(lead)
    x = latent(n + shift, rng, shock=(kind == "shock-together"))
    if lead >= 0:
        xo, xa = x[:n], x[shift : n + shift]
    else:
        xo, xa = x[shift : n + shift], x[:n]
    o = xo + noise_o * rng.normal(size=n)
    a = xa + noise_a * rng.normal(size=n)
    return _as_pair(o, a, freq, (kind, idx))


def family(kind: str, n: int, rng: np.random.Generator, size: int, lead: int = 0):
    """``size`` pairs that share movements across the family (a national cycle)."""
    common_o = ar1(n + 12, 1.0, rng)
    common_a = ar1(n + 12, 1.0, rng)
    pairs = []
    for i in range(size):
        if kind == "unrelated":
            o = common_o[:n] + 0.7 * ar1(n, 1.0, rng) + rng.normal(size=n)
            a = common_a[:n] + 0.7 * ar1(n, 1.0, rng) + 3.0 * rng.normal(size=n)
        else:
            x = common_o + 0.7 * ar1(n + 12, 1.0, rng)
            o = x[:n] + 0.3 * rng.normal(size=n)
            a = x[lead : n + lead] + 3.0 * rng.normal(size=n)
        pairs.append(_as_pair(o, a, "M", (kind, i)))
    return pairs


def _pair_job(job: tuple) -> list[tuple[float, float]]:
    _case, kind, n, freq, lead, count, seed, draws = job
    rng = np.random.default_rng(seed)
    pairs = [one_pair(kind, n, rng, freq, lead, i) for i in range(count)]
    res = L.run_group(pairs, FIRST, L.Options(draws=draws, seed=seed + 1))
    out = []
    for i in range(count):
        p = L.two_sided_p(res["observed"]["lead"][i], res["null"]["lead"][:, i])
        out.append((p, float(res["observed"]["lead"][i])))
    return out


def _family_job(job: tuple) -> dict:
    kind, n, lead, size, seed, draws = job
    rng = np.random.default_rng(seed)
    pairs = family(kind, n, rng, size, lead)
    joint = L.run_group(pairs, FIRST, L.Options(draws=draws, seed=seed + 1))
    allm = np.arange(size)
    out = {"joint": L.pooled(joint, allm)}
    # The same pooled score with each series redrawn on its own (separate phases), to show why
    # the redraws must share their phases.
    sep_null = np.full((draws, size), np.nan)
    for i, p in enumerate(pairs):
        r = L.run_group([p], FIRST, L.Options(draws=draws, seed=seed + 100 + i))
        sep_null[:, i] = r["null"]["lead"][:, 0]
    obs = float(np.nanmean(joint["observed"]["lead"]))
    out["separate"] = {"mean": obs, "p": L.two_sided_p(obs, np.nanmean(sep_null, axis=1))}
    return out


PAIR_CASES = [
    # (kind, months, freq, lead)
    ("unrelated:walk:walk", MONTHS, "M", 0),
    ("unrelated:ar9:walk", MONTHS, "M", 0),
    ("unrelated:walk+noise:walk", MONTHS, "M", 0),
    ("unrelated:spiky:ar9", MONTHS, "M", 0),
    ("unrelated:walk:walk", MONTHS, "A", 0),
    ("unrelated:walk+noise:walk", NEWS_MONTHS, "M", 0),
    ("together:quiet-official", MONTHS, "M", 0),
    ("together:quiet-attention", MONTHS, "M", 0),
    ("together:both-noisy", MONTHS, "M", 0),
    ("together:quiet-official", MONTHS, "A", 0),
    ("together:quiet-attention", MONTHS, "A", 0),
    ("together:quiet-official", NEWS_MONTHS, "M", 0),
    ("shock-together", MONTHS, "M", 0),
    ("attention-first", MONTHS, "M", 1),
    ("attention-first", MONTHS, "M", 3),
    ("attention-first", MONTHS, "M", 6),
    ("attention-first", MONTHS, "A", 12),
    ("attention-first", NEWS_MONTHS, "M", 3),
    ("official-first", MONTHS, "M", -3),
]
FAMILY_CASES = [
    ("unrelated", MONTHS, 0),
    ("together", MONTHS, 0),
    ("attention-first", MONTHS, 1),
    ("attention-first", MONTHS, 3),
]


def run(
    pairs_per_case: int = 400, families: int = 100, draws: int = 1000, workers: int | None = None
) -> dict:
    workers = workers or os.cpu_count() or 1
    group = 20
    pair_jobs = []
    for c, (kind, n, freq, lead) in enumerate(PAIR_CASES):
        for g in range(pairs_per_case // group):
            pair_jobs.append((c, kind, n, freq, lead, group, 7_000_000 + 1000 * c + g, draws))
    fam_jobs = []
    for c, (kind, n, lead) in enumerate(FAMILY_CASES):
        for f in range(families):
            fam_jobs.append((kind, n, lead, 30, 9_000_000 + 1000 * c + f, draws))
    with ProcessPoolExecutor(workers) as ex:
        pair_out = list(ex.map(_pair_job, pair_jobs, chunksize=1))
        fam_out = list(ex.map(_family_job, fam_jobs, chunksize=1))

    cases = []
    for c, (kind, n, freq, lead) in enumerate(PAIR_CASES):
        rows = [r for j, o in zip(pair_jobs, pair_out, strict=True) if j[0] == c for r in o]
        p = np.array([r[0] for r in rows])
        d = np.array([r[1] for r in rows])
        ok = ~np.isnan(p)
        p, d = p[ok], d[ok]
        cases.append(
            {
                "kind": kind,
                "months": n,
                "freq": freq,
                "lead_months": lead,
                "pairs": int(len(p)),
                "p_below_05": float(np.mean(p < 0.05)),
                "p_below_05_says_attention_first": float(np.mean((p < 0.05) & (d > 0))),
                "p_below_05_says_official_first": float(np.mean((p < 0.05) & (d < 0))),
                "p_below_01": float(np.mean(p < 0.01)),
                "p_below_002": float(np.mean(p < 0.002)),
                "median_score": float(np.median(d)),
            }
        )
    fams = []
    for c, (kind, n, lead) in enumerate(FAMILY_CASES):
        rows = fam_out[c * families : (c + 1) * families]
        pj = np.array([r["joint"]["p"] for r in rows])
        ps = np.array([r["separate"]["p"] for r in rows])
        mj = np.array([r["joint"]["mean"] for r in rows])
        fams.append(
            {
                "kind": kind,
                "months": n,
                "lead_months": lead,
                "families": families,
                "pairs": 30,
                "joint_p_below_05": float(np.mean(pj < 0.05)),
                "joint_p_below_01": float(np.mean(pj < 0.01)),
                "separate_p_below_05": float(np.mean(ps < 0.05)),
                "median_pooled_score": float(np.median(mj)),
            }
        )
    return {
        "what": "Lead-lag test on made-up series (v3/docs/explore/lead-lag.md).",
        "draws": draws,
        "pair_cases": cases,
        "family_cases": fams,
        "standard_error_at_5pct": math.sqrt(0.05 * 0.95 / pairs_per_case),
    }


def main() -> int:
    args = sys.argv[1:]
    quick = "--quick" in args
    res = run(
        pairs_per_case=40 if quick else 400,
        families=10 if quick else 100,
        draws=300 if quick else 1000,
    )
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, indent=1) + "\n")
    for c in res["pair_cases"]:
        print(c)
    for f in res["family_cases"]:
        print(f)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
