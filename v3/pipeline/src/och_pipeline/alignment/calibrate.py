"""Score the alignment and gap code on made-up series and write the table.

``python -m och_pipeline alignment calibrate`` writes the numbers to
v3/pipeline/inputs/alignment/calibration.json and the page v3/docs/alignment/calibration.md.
It takes about twenty minutes on four cores. Every series is made up (made_up.py) and the
seeds are fixed, so the same code gives the same table.
"""

from __future__ import annotations

import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from .. import jsonio
from . import core, rules
from . import made_up as MU

OUT = Path(__file__).resolve().parents[4] / "docs" / "alignment" / "calibration.md"
STORE = Path(__file__).resolve().parents[3] / "inputs" / "alignment" / "calibration.json"
NULL_CASES = [("M", 83), ("M", 142), ("M", 274), ("Q", 83), ("Q", 274), ("A", 142), ("A", 274)]
COVER_CASES = [("M", 83), ("M", 274), ("Q", 142), ("A", 274)]
PLANTED = [
    # months of history, months of the planted stretch, its size, memory of the background
    (83, 18, 2.0, 0.9),
    (83, 24, 3.0, 0.9),
    (83, 36, 3.0, 0.9),
    (142, 24, 3.0, 0.9),
    (274, 24, 3.0, 0.9),
    (274, 36, 3.0, 0.9),
    (274, 24, 2.0, 0.5),
]
TAIL_CASES = [("walk", "M", 83), ("spiky", "M", 83), ("spiky", "M", 142)]
JITTER = [
    # months of history, months of the planted stretch, its size, month-to-month jitter
    (83, 24, 3.0, 1.0),
    (142, 24, 3.0, 1.0),
    (142, 24, 2.0, 0.5),
    (274, 24, 3.0, 1.0),
    (274, 24, 2.0, 1.0),
    (274, 24, 2.0, 0.5),
    # a moderate gap, where jitter matters most
    (274, 24, 1.0, 1.0),
    (274, 36, 1.0, 1.0),
]


def production(version: int = 1, max_draws: int | None = None) -> core.Settings:
    """The committed settings for one version of the gap rule, with the gap test's redraws
    held to one batch unless ``max_draws`` says otherwise."""
    th = rules.thresholds()
    g = th["gaps"] if version == 1 else th[f"gaps_v{version}"]
    return core.Settings(
        draws=int(th["interval"]["draws"]),
        max_draws=int(max_draws or th["interval"]["draws"]),
        enough_exceedances=int(g["enough_exceedances"]),
        seed=int(th["interval"]["seed"]),
        gap=core.GapRule(int(g["min_months"]), float(g["min_size"])),
        window_min_frac=float(th["matching"]["window_min_share"]),
        gap_smooth_months=int(g.get("smooth_months", 0)),
    )


BLOCK_REPS = 1000  # resamples for the study's block bootstrap, run on the same pairs


def _null(job: tuple) -> dict:
    kind, freq, months, trials, seed, block_reps = job
    r = MU.null_rates(kind, freq, months, trials, seed, production(), block_reps, production(2))
    p, p2 = r.pop("gap_p"), r.pop("gap2_p")
    r["gap_p_below_002"] = float((p < 0.002).mean())
    r["gap2_p_below_002"] = float((p2 < 0.002).mean())
    return r


def _jitter(job: tuple) -> dict:
    """A planted gap under month-to-month jitter, scored by both versions of the rule on the
    same series and the same redraws."""
    months, length, size, jitter, trials, seed = job
    rng = np.random.default_rng(seed)
    found: dict[int, list[float]] = {1: [], 2: []}
    for t in range(trials):
        off, att = MU.with_planted_gap(
            months, months // 2, length, rng, size=size, phi=0.9, jitter=jitter
        )
        for version in (1, 2):
            res = core.analyse(
                off,
                att,
                primary="share",
                level="rate",
                settings=production(version, max_draws=20000),
                seed_key=t,
            )
            found[version].append(res["gaps"]["p"])
    out = {"months": months, "length": length, "size": size, "jitter": jitter, "trials": trials}
    for version, ps in found.items():
        p = np.array(ps)
        out[f"v{version}_median_p"] = float(np.median(p))
        out[f"v{version}_below_05"] = float((p < 0.05).mean())
        out[f"v{version}_below_01"] = float((p < 0.01).mean())
        out[f"v{version}_below_001"] = float((p < 0.001).mean())
    return out


def _cover(job: tuple) -> dict:
    kind, freq, months, rho, trials, seed = job
    return MU.coverage(kind, freq, months, rho, trials, seed)


def _planted(job: tuple) -> dict:
    months, length, size, phi, trials, seed = job
    rng = np.random.default_rng(seed)
    th = rules.thresholds()
    cfg = core.Settings(
        draws=int(th["interval"]["draws"]),
        max_draws=20000,
        enough_exceedances=int(th["gaps"]["enough_exceedances"]),
        seed=int(th["interval"]["seed"]),
        gap=core.GapRule(int(th["gaps"]["min_months"]), float(th["gaps"]["min_size"])),
    )
    ps = []
    for t in range(trials):
        off, att = MU.with_planted_gap(months, months // 2, length, rng, size=size, phi=phi)
        res = core.analyse(off, att, primary="share", level="rate", settings=cfg, seed_key=t)
        ps.append(res["gaps"]["p"])
    p = np.array(ps)
    return {
        "months": months,
        "length": length,
        "size": size,
        "phi": phi,
        "trials": trials,
        "median_p": float(np.median(p)),
        "below_05": float((p < 0.05).mean()),
        "below_01": float((p < 0.01).mean()),
        "below_001": float((p < 0.001).mean()),
    }


def _rounded(row: dict) -> dict:
    return {k: round(v, 4) if isinstance(v, float) else v for k, v in row.items()}


def _span(values: list[float]) -> dict:
    return {
        "min": round(min(values), 4),
        "max": round(max(values), 4),
        "mean": round(float(np.mean(values)), 4),
    }


def run(trials: int = 400, workers: int | None = None) -> dict:
    """Every table, as plain rounded numbers that can be stored and read back."""
    null_jobs = [
        (kind, freq, months, trials, 1000 + i, BLOCK_REPS)
        for i, (kind, (freq, months)) in enumerate((k, c) for c in NULL_CASES for k in MU.KINDS)
    ]
    cover_jobs = [
        (kind, freq, months, rho, trials, 2000 + i)
        for i, (kind, (freq, months), rho) in enumerate(
            (k, c, rho)
            for c in COVER_CASES
            for k in ("ar9", "walk", "walk+noise")
            for rho in (0.3, 0.6)
        )
    ]
    planted_jobs = [(*p, max(20, trials // 10), 3000 + i) for i, p in enumerate(PLANTED)]
    tail_jobs = [(k, f, m, trials * 10, 4000 + i, None) for i, (k, f, m) in enumerate(TAIL_CASES)]
    jitter_jobs = [(*j, max(20, trials // 4), 5000 + i) for i, j in enumerate(JITTER)]
    with ProcessPoolExecutor(max_workers=workers or os.cpu_count()) as pool:
        tail = pool.map(_null, tail_jobs)
        null = pool.map(_null, null_jobs)
        cover = pool.map(_cover, cover_jobs)
        planted = pool.map(_planted, planted_jobs)
        jitter = pool.map(_jitter, jitter_jobs)
        null, cover, planted, tail, jitter = (
            [_rounded(r) for r in rows] for rows in (null, cover, planted, tail, jitter)
        )
    th = rules.thresholds()
    return {
        "note": (
            "Written by `python -m och_pipeline alignment calibrate` from made-up series. "
            "Do not edit by hand."
        ),
        "thresholds_values_sha256": rules.thresholds_values_sha256(),
        "draws": int(th["interval"]["draws"]),
        "block_reps": BLOCK_REPS,
        "trials": trials,
        "summary": {
            "unrelated_cases": len(null),
            "interval_excludes_zero": _span([r["interval_excludes_zero"] for r in null]),
            "block_bootstrap_excludes_zero": _span([r["block_excludes_zero"] for r in null]),
            "gap_p_below_05": _span([r["gap_p_below_05"] for r in null]),
            "gap_v2_p_below_05": _span([r["gap2_p_below_05"] for r in null]),
            "interval_holds_truth": _span([r["covers_truth"] for r in cover]),
        },
        "null": null,
        "tail": tail,
        "cover": cover,
        "planted": planted,
        "jitter": jitter,
    }


def load() -> dict:
    """The stored results of the last run."""
    return jsonio.read(STORE)


def _pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def markdown(res: dict) -> str:
    s = res["summary"]
    ours, block, gaps, gaps2 = (
        s["interval_excludes_zero"],
        s["block_bootstrap_excludes_zero"],
        s["gap_p_below_05"],
        s["gap_v2_p_below_05"],
    )
    lines = [
        "# Alignment and gaps on made-up series",
        "",
        "Written by `python -m och_pipeline alignment calibrate`. Do not edit by hand. Every "
        "series here is made up, so the right answer is known. The method is in "
        "`v3/docs/ALIGNMENT.md` and the settings are the committed ones in "
        f"`v3/pipeline/config/thresholds.yml` ({res['draws']} redraws). The numbers are stored "
        "in `v3/pipeline/inputs/alignment/calibration.json`, and a test fails if this page "
        "differs from them.",
        "",
        "## Unrelated series",
        "",
        f"{res['trials']} pairs per row. The two series have nothing to do with each other, so "
        "a 95% interval should exclude zero about 5% of the time and the gap test should give "
        "p below 0.05 about 5% of the time. With this many pairs a rate between about 3% and "
        "7% is what a true 5% looks like.",
        "",
        f"Across the {s['unrelated_cases']} rows the interval wrongly excluded zero "
        f"{_pct(ours['min'])} to {_pct(ours['max'])} of the time (mean {_pct(ours['mean'])}), "
        f"and the gap test gave p below 0.05 {_pct(gaps['min'])} to {_pct(gaps['max'])} of the "
        f"time (mean {_pct(gaps['mean'])}). The fall study's 12-month block bootstrap, run on "
        f"the same pairs ({res['block_reps']} resamples), excluded zero {_pct(block['min'])} to "
        f"{_pct(block['max'])} of the time (mean {_pct(block['mean'])}).",
        "",
        "The gap rule has two versions (`v3/docs/ALIGNMENT.md`). Version 1 reads each period "
        "as published. Version 2 reads every yearly change averaged over 12 months. Both were "
        "run on the same pairs and the same redraws. Version 2 gave p below 0.05 "
        f"{_pct(gaps2['min'])} to {_pct(gaps2['max'])} of the time (mean {_pct(gaps2['mean'])}). "
        "For a yearly official series the two versions are the same rule.",
        "",
        "| Official series | Months of attention | Matched periods | Kind of series | "
        "Interval excludes zero | Study's block bootstrap excludes zero | Gap p below 0.05 | "
        "Gap p below 0.01 | Version 2: gap p below 0.05 | Version 2: below 0.01 |",
        "| :-- | --: | --: | :-- | --: | --: | --: | --: | --: | --: |",
    ]
    name = {"M": "monthly", "Q": "quarterly", "A": "yearly"}
    for r in res["null"]:
        lines.append(
            f"| {name[r['freq']]} | {r['months']} | {r['periods']} | {r['kind']} | "
            f"{_pct(r['interval_excludes_zero'])} | {_pct(r['block_excludes_zero'])} | "
            f"{_pct(r['gap_p_below_05'])} | {_pct(r['gap_p_below_01'])} | "
            f"{_pct(r['gap2_p_below_05'])} | {_pct(r['gap2_p_below_01'])} |"
        )
    lines += [
        "",
        "Kinds: `white` has no memory; `ar5` and `ar9` have some and strong memory; `walk` is "
        "a random walk, the sluggish kind that fooled the fall study's intervals; `walk+noise` "
        "is a walk under heavy month-to-month noise; `spiky` is a walk with rare bursts that "
        "fade over about a year.",
        "",
        "## Small p-values",
        "",
        "False-discovery control leans on the small p-values, so the gap test is checked "
        f"further out on {res['tail'][0]['trials']} unrelated pairs per row.",
        "",
        "| Kind of series | Months | Gap p below 0.05 | Below 0.01 | Below 0.002 | "
        "Version 2: below 0.05 | Version 2: below 0.01 | Version 2: below 0.002 |",
        "| :-- | --: | --: | --: | --: | --: | --: | --: |",
    ]
    for r in res["tail"]:
        lines.append(
            f"| {r['kind']} | {r['months']} | {_pct(r['gap_p_below_05'])} | "
            f"{100 * r['gap_p_below_01']:.2f}% | {100 * r['gap_p_below_002']:.2f}% | "
            f"{_pct(r['gap2_p_below_05'])} | {100 * r['gap2_p_below_01']:.2f}% | "
            f"{100 * r['gap2_p_below_002']:.2f}% |"
        )
    lines += [
        "",
        "## Related series",
        "",
        f"{res['trials']} pairs per row, built so that the yearly changes correlate at the "
        "stated value. A 95% interval should hold the true value about 95% of the time.",
        "",
        "| Official series | Months | Kind | True correlation | Mean r found | "
        "Interval holds the truth | Interval clears zero |",
        "| :-- | --: | :-- | --: | --: | --: | --: |",
    ]
    for r in res["cover"]:
        lines.append(
            f"| {name[r['freq']]} | {r['months']} | {r['kind']} | {r['rho']} | "
            f"{r['mean_r']:.2f} | {_pct(r['covers_truth'])} | {_pct(r['clears_zero'])} |"
        )
    lines += [
        "",
        "## Planted gaps",
        "",
        "Two unrelated monthly series with one planted stretch in which the official figure "
        "worsens steadily while attention falls steadily, in both forms. Size is the climb per "
        "year in units of the series' own usual yearly swing. The table shows how often the "
        "gap test gives a small p-value.",
        "",
        "| Months of history | Planted months | Size | Background memory | Pairs | Median p | "
        "p below 0.05 | Below 0.01 | Below 0.001 |",
        "| --: | --: | --: | --: | --: | --: | --: | --: | --: |",
    ]
    for r in res["planted"]:
        lines.append(
            f"| {r['months']} | {r['length']} | {r['size']:g} | {r['phi']:g} | {r['trials']} | "
            f"{r['median_p']:.4f} | {_pct(r['below_05'])} | {_pct(r['below_01'])} | "
            f"{_pct(r['below_001'])} |"
        )
    lines += [
        "",
        "What this shows: seven years of attention (83 months, about the length of the news "
        "series in December 2026) is too short to tell even a large gap from chance. Two "
        "unrelated sluggish series move in opposite directions for a year or two quite often. "
        "With twelve years a large gap usually gives a p-value under 0.05, and with twenty-two "
        "it usually gives one under 0.01. False-discovery control across many pairs asks for "
        "smaller p-values still, so a gap is confirmed only with long histories.",
        "",
        "## Planted gaps under month-to-month jitter",
        "",
        "The same planted stretch, with month-to-month noise added to attention of the kind a "
        "monthly count has. Jitter is the noise in one month, in units of the series' usual "
        "yearly swing. Both versions of the gap rule read the same series and the same "
        "redraws. This table was made before version 2 was run on any city.",
        "",
        "| Months of history | Planted months | Size | Jitter | Pairs | Version 1: median p | "
        "p below 0.05 | Below 0.01 | Below 0.001 | Version 2: median p | p below 0.05 | "
        "Below 0.01 | Below 0.001 |",
        "| --: | --: | --: | --: | --: | --: | --: | --: | --: | --: | --: | --: | --: |",
    ]
    for r in res["jitter"]:
        lines.append(
            f"| {r['months']} | {r['length']} | {r['size']:g} | {r['jitter']:g} | {r['trials']} | "
            f"{r['v1_median_p']:.4f} | {_pct(r['v1_below_05'])} | {_pct(r['v1_below_01'])} | "
            f"{_pct(r['v1_below_001'])} | {r['v2_median_p']:.4f} | {_pct(r['v2_below_05'])} | "
            f"{_pct(r['v2_below_01'])} | {_pct(r['v2_below_001'])} |"
        )
    lines.append("")
    return "\n".join(lines)


def main(out: Path = OUT, trials: int = 400) -> int:
    res = run(trials)
    jsonio.write(STORE, res)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(markdown(res), encoding="utf-8")
    print(f"wrote {STORE} and {out}")
    return 0
