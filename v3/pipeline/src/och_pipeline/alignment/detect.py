"""How often the gap rule confirms a planted gap, by length of history.

``python -m och_pipeline alignment detect`` writes the numbers to
v3/pipeline/inputs/alignment/detection.json and the page v3/docs/alignment/detection.md.
It takes about an hour on four cores. Every series is made up (made_up.py) and the seeds are
fixed, so the same code gives the same table.

The question it answers: the gap test confirms nothing with 83 months of news. Would a longer
history change that, with the rule and its thresholds exactly as committed? Nothing here is
tuned. The rule is version 2 (``gaps_v2`` in config/thresholds.yml) with its committed
redraws and false-discovery rate.

A gap is confirmed only after false-discovery control across every pair tested, so how often
a planted gap is confirmed depends on how many other pairs are tested beside it. Each planted
pair's p-value is therefore put in made-up families of unrelated pairs of the same kind, and
the family goes through Benjamini-Hochberg as the build does it.
"""

from __future__ import annotations

import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from .. import jsonio
from ..periods import month_index
from ..stats import benjamini_hochberg
from . import build, calibrate, core, rules
from . import made_up as MU

OUT = Path(__file__).resolve().parents[4] / "docs" / "alignment" / "detection.md"
DATA = Path(__file__).resolve().parents[4] / "data"
STORE = Path(__file__).resolve().parents[3] / "inputs" / "alignment" / "detection.json"

# Months of attention history. 83: news as it stands (January 2020 to November 2026).
# 142: news from February 2015, where GDELT's article data starts. 274: search from January
# 2004, where Google Trends starts.
HISTORIES = (83, 142, 274)
# Month-to-month jitter in attention, in units of the series' usual yearly swing. The two
# values are the ones at which a made-up series is as jittery as the real ones: the monthly
# news shares of the three cities have a median reliability of 0.27 (made-up: 0.26 to 0.28
# at jitter 1.0) and the search shares 0.57 (made-up: 0.55 to 0.56 at jitter 0.5).
JITTERS = {"search": 0.5, "news": 1.0}
# A planted gap: months it lasts, and its size (the climb per year in units of each series'
# usual yearly swing). 2 is large, 3 very large, 4 and 6 larger than anything expected.
MONTHLY = [(24, 2.0), (24, 3.0), (36, 2.0), (36, 3.0), (36, 4.0), (36, 6.0)]
YEARLY = [(36, 2.0), (36, 3.0), (36, 6.0)]
# A yearly official figure has five periods against 83 months and fails the alignment gate.
YEARLY_HISTORIES = (142, 274)
# Families a planted pair is put in: pairs tested together, and how many of them are planted.
# 18 is what the three cities have today. About 1,000 is every official indicator against
# both attention voices once the other cities have them.
FAMILIES = [(18, 1), (200, 1), (1000, 1), (18, 2), (200, 20), (1000, 100)]
BELOW = (0.05, 0.01, 0.001, 0.0001)
CHUNKS = 4
# How steep a planted size is beside the real official series: the steepest stretch of this
# many months in each. Real series are read from January 2005, the first yearly change that
# search could be matched with, and need this many months without a break or a missing value.
STEEP_MONTHS = 24
STEEP_FROM = "2005-01"
STEEP_MIN_RUN = 120
STEEP_AT = (1.5, 1.75, 2.0)


def settings() -> core.Settings:
    """Version 2 of the gap rule exactly as committed, redraws included."""
    return calibrate.production(2, max_draws=int(rules.thresholds()["gaps_v2"]["max_draws"]))


def _pairs(job: tuple) -> dict:
    """One chunk of made-up pairs of one kind. ``size`` 0 plants nothing."""
    freq, months, length, size, jitter, trials, seed = job
    rng = np.random.default_rng(seed)
    cfg = settings()
    ps, placed = [], []
    for t in range(trials):
        # The stretch is placed anywhere it fits with the year its yearly change takes to end.
        start = int(rng.integers(24, months - max(length, 24) - 12 + 1))
        off, att = MU.with_planted_gap(
            months, start, length, rng, size=size, phi=0.9, jitter=jitter, freq=freq
        )
        res = core.analyse(off, att, primary="share", level="rate", settings=cfg, seed_key=t)
        g = res["gaps"]
        if g is None:
            ps.append(1.0)
            placed.append(False)
            continue
        ps.append(float(g["p"]))
        hit = False
        if g["runs"]:
            top = max(g["runs"], key=lambda r: r["score"])
            first = int(g["ends"][top["first"]]) - MU.FIRST - off.window + 1
            last = int(g["ends"][top["last"]]) - MU.FIRST
            # A yearly change trails the level by a year, and its 12-month average by another.
            hit = first < start + length + 24 and last >= start
        placed.append(hit)
    return {"key": job[:5], "p": ps, "placed": placed}


def confirmed(
    null_p: np.ndarray,
    planted_p: np.ndarray,
    pairs: int,
    planted: int,
    fdr: float,
    reps: int,
    rng: np.random.Generator,
) -> dict:
    """Made-up families of ``pairs`` p-values, ``planted`` of them from planted pairs and the
    rest from unrelated ones, each put through Benjamini-Hochberg at ``fdr``. Returns the
    share of planted pairs that were flagged.

    The families are drawn from a pool of unrelated pairs that is not much larger than the
    largest family, so they cannot say how often an unrelated pair is flagged: one very small
    p-value in the pool turns up in a large share of the families. ``bars`` is the check on
    the unrelated pairs.
    """
    hit = 0
    for _ in range(reps):
        p = np.concatenate([rng.choice(planted_p, planted), rng.choice(null_p, pairs - planted)])
        hit += int((benjamini_hochberg(p) <= fdr)[:planted].sum())
    return {"pairs": pairs, "planted": planted, "confirmed": hit / (reps * planted)}


def bars(unrelated_p: np.ndarray, fdr: float) -> list[dict]:
    """The check false-discovery control rests on: an unrelated pair's p-value should fall at
    or below a bar no more often than the bar itself. For the bar a lone gap must clear in
    each size of family: how many unrelated pairs were at or below it, and how many an exact
    test would give."""
    rows = []
    for pairs in sorted({f[0] for f in FAMILIES}):
        bar = fdr / pairs
        rows.append(
            {
                "pairs": pairs,
                "bar": bar,
                "unrelated": len(unrelated_p),
                "at_or_below": int((unrelated_p <= bar).sum()),
                "expected": _r(len(unrelated_p) * bar, 2),
            }
        )
    return rows


def steepest(change, months: int = STEEP_MONTHS) -> float | None:
    """How steep a series' steepest stretch is: the largest mean of ``months`` yearly changes
    in a row, in either direction, in units of the series' own standard deviation. A size the
    made-up series and the real ones can both be measured in."""
    x = np.asarray(change, dtype=float)
    if len(x) < months or not np.std(x) > 0:
        return None
    total = np.concatenate([[0.0], np.cumsum(x)])
    return float(np.max(np.abs(total[months:] - total[:-months])) / months / np.std(x))


def steepness_made_up(trials: int = 400) -> list[dict]:
    """The median steepest stretch of the made-up official series, by what was planted."""
    rows = []
    for i, (length, size) in enumerate([(0, 0.0), *MONTHLY]):
        row = {"length": length, "size": size, "median": {}}
        for months in YEARLY_HISTORIES:
            rng = np.random.default_rng(71000 + 10 * i + months)
            got = []
            for _ in range(trials):
                start = int(rng.integers(24, months - max(length, 24) - 12 + 1))
                off, _ = MU.with_planted_gap(months, start, length, rng, size=size, phi=0.9)
                got.append(steepest(off.change))
            row["median"][str(months)] = _r(np.median(got), 2)
        rows.append(row)
    return rows


def steepness_real(data: Path = DATA) -> dict:
    """The steepest stretch of every published monthly official series in ``data``, over its
    longest run of months since ``STEEP_FROM`` with no break and no missing value."""
    first = month_index(STEEP_FROM)
    got = []
    for path in sorted((data / "official").glob("*/*.json")):
        doc = jsonio.read(path)
        if not doc.get("published") or doc["indicator"]["frequency"] != "M":
            continue
        off = build.official_change(doc)
        if off is None:
            continue
        keep = off.ends >= first
        ends, change = off.ends[keep], off.change[keep]
        if not len(ends):
            continue
        # Split where a month is missing, and take the longest piece.
        pieces = np.split(np.arange(len(ends)), np.flatnonzero(np.diff(ends) != 1) + 1)
        longest = max(pieces, key=len)
        if len(longest) < STEEP_MIN_RUN:
            continue
        value = steepest(change[longest])
        if value is not None:
            got.append((value, doc["city"], doc["issue"]))
    values = np.array([g[0] for g in got])
    return {
        "data_version": jsonio.read(data / "manifest.json")["data_version"],
        "from": STEEP_FROM,
        "min_run": STEEP_MIN_RUN,
        "series": len(got),
        "cities": len({g[1] for g in got}),
        "min": _r(values.min(), 2),
        "median": _r(np.median(values), 2),
        "q75": _r(np.quantile(values, 0.75), 2),
        "max": _r(values.max(), 2),
        "at_or_above": {f"{a:g}": int((values >= a).sum()) for a in STEEP_AT},
        "steepest": [
            {"city": c, "issue": i, "value": _r(v, 2)} for v, c, i in sorted(got, reverse=True)[:3]
        ],
    }


def _keys() -> tuple[list[tuple], list[tuple]]:
    """The kinds of unrelated pair, and the planted cases of each kind."""
    kinds = [("M", m, j) for m in HISTORIES for j in JITTERS.values()]
    kinds += [("A", m, j) for m in YEARLY_HISTORIES for j in JITTERS.values()]
    cells = [(f, m, length, size, j) for f, m, j in kinds for length, size in _cases(f)]
    nulls = [(f, m, 0, 0.0, j) for f, m, j in kinds]
    return nulls, cells


def collect(
    trials: int = 400, null_trials: int = 2000, workers: int | None = None
) -> tuple[dict, dict]:
    """Every made-up pair's p-value, and whether its largest run was the planted one, by
    kind of pair. This is the slow part."""
    nulls, cells = _keys()
    jobs = []
    for i, key in enumerate(nulls + cells):
        n = (null_trials if key[3] == 0 else trials) // CHUNKS
        jobs += [(*key, n, 70000 + 100 * i + c) for c in range(CHUNKS)]
    # Long jobs first, so the workers stay busy to the end.
    jobs.sort(key=lambda j: (-j[1], -j[3]))
    with ProcessPoolExecutor(max_workers=workers or os.cpu_count()) as pool:
        done = list(pool.map(_pairs, jobs, chunksize=1))
    p_of: dict[tuple, list[float]] = {}
    placed_of: dict[tuple, list[bool]] = {}
    for d in sorted(done, key=lambda d: d["key"]):
        p_of.setdefault(d["key"], []).extend(d["p"])
        placed_of.setdefault(d["key"], []).extend(d["placed"])
    return p_of, placed_of


def summarize(p_of: dict, placed_of: dict, trials: int, null_trials: int) -> dict:
    """Every table, as plain rounded numbers that can be stored and read back."""
    nulls, cells = _keys()
    th = rules.thresholds()
    fdr = float(th["gaps_v2"]["fdr"])
    rng = np.random.default_rng(int(th["interval"]["seed"]))
    out_cells = []
    for key in cells:
        f, m, length, size, j = key
        p = np.array(p_of[key])
        null = np.array(p_of[(f, m, 0, 0.0, j)])
        out_cells.append(
            {
                "official": f,
                "months": m,
                "voice_like": _voice(j),
                "jitter": j,
                "length": length,
                "size": size,
                "pairs": len(p),
                "placed": _r(np.mean(placed_of[key])),
                "median_p": _r(np.median(p), 6),
                "below": {f"{b:g}": _r((p < b).mean()) for b in BELOW},
                "families": [
                    {k: (_r(v) if isinstance(v, float) else v) for k, v in fam.items()}
                    for fam in (
                        confirmed(null, p, pairs, planted, fdr, max(200, 200000 // pairs), rng)
                        for pairs, planted in FAMILIES
                    )
                ],
            }
        )
    out_nulls = []
    for key in nulls:
        f, m, _, _, j = key
        p = np.array(p_of[key])
        out_nulls.append(
            {
                "official": f,
                "months": m,
                "voice_like": _voice(j),
                "jitter": j,
                "pairs": len(p),
                "below": {f"{b:g}": _r((p < b).mean()) for b in BELOW},
            }
        )
    g = th["gaps_v2"]
    return {
        "note": (
            "Written by `python -m och_pipeline alignment detect` from made-up series. "
            "Do not edit by hand."
        ),
        "thresholds_values_sha256": rules.thresholds_values_sha256(),
        "rule": {
            "version": 2,
            "smooth_months": int(g["smooth_months"]),
            "min_months": int(g["min_months"]),
            "min_size": float(g["min_size"]),
            "fdr": fdr,
            "max_draws": int(g["max_draws"]),
        },
        "trials": trials,
        "null_trials": null_trials,
        "unrelated": out_nulls,
        "bars": bars(np.concatenate([np.array(p_of[key]) for key in nulls]), fdr),
        "planted": out_cells,
        "steepness": {
            "months": STEEP_MONTHS,
            "made_up": steepness_made_up(trials),
            "real": steepness_real(),
        },
    }


def run(trials: int = 400, null_trials: int = 2000, workers: int | None = None) -> dict:
    return summarize(*collect(trials, null_trials, workers), trials, null_trials)


def _cases(freq: str) -> list[tuple[int, float]]:
    return MONTHLY if freq == "M" else YEARLY


def _voice(jitter: float) -> str:
    return next(k for k, v in JITTERS.items() if v == jitter)


def _r(x, places: int = 4) -> float:
    return round(float(x), places)


def _pct(x: float) -> str:
    return f"{100 * x:.0f}%"


def _family(cell: dict, pairs: int, planted: int) -> dict:
    return next(f for f in cell["families"] if (f["pairs"], f["planted"]) == (pairs, planted))


def markdown(res: dict) -> str:
    """The page, written from the stored numbers."""
    rule = res["rule"]
    name = {"M": "Monthly", "A": "Yearly"}
    span = {83: "83 (news today)", 142: "142 (news from 2015)", 274: "274 (search from 2004)"}
    lines = [
        "# How often a planted gap is confirmed, by length of history",
        "",
        "Written by `python -m och_pipeline alignment detect` from the stored numbers in "
        "`v3/pipeline/inputs/alignment/detection.json`. Do not edit by hand. Every series is "
        "made up, so the right answer is known.",
        "",
        f"The rule is version {rule['version']} exactly as committed in "
        f"`v3/pipeline/config/thresholds.yml`: every yearly change averaged over "
        f"{rule['smooth_months']} months, {rule['min_months']} months in a row, a mean size of "
        f"{rule['min_size']:g}, up to {rule['max_draws']:,} redraws, and false discoveries held "
        f"to {100 * rule['fdr']:g}% across every pair tested. Nothing was changed for this run.",
        "",
        "## What was planted",
        "",
        "Two unrelated sluggish series, one for the official figure and one for attention, "
        "with one stretch in which the official figure worsens steadily while attention falls "
        "steadily, in both forms. Size is the climb per year in units of each series' own "
        "usual yearly swing: 2 is large, 3 is very large, 4 and 6 are larger than anything "
        "expected in a real series. The stretch sits at a random place in the series.",
        "",
        "Attention carries month-to-month jitter at two levels, chosen so that the made-up "
        "series are as jittery as the real ones. `news` is the level of the monthly news "
        f"shares of Hong Kong, New York and London (jitter {JITTERS['news']:g}). `search` is "
        f"the level of their search shares (jitter {JITTERS['search']:g}).",
        "",
        "## How to read the columns",
        "",
        "- **Placed**: the largest run the rule found overlaps the planted stretch.",
        "- **p below 0.05**: the pair's own p-value is small. This is not a confirmation. The "
        "rule confirms nothing on one pair's p-value alone.",
        "- **Confirmed, alone among N**: the planted pair is the only real gap among N pairs "
        "tested together, and it is flagged after false-discovery control. 18 pairs is what "
        "the three cities have today. About 1,000 is every official indicator against both "
        "attention voices.",
        "- **Confirmed, 1 in 10**: one pair in ten has a gap of this size. False-discovery "
        "control asks less of each gap when there are many.",
        "",
    ]
    for freq in ("M", "A"):
        rows = [c for c in res["planted"] if c["official"] == freq]
        lines += [
            f"## {name[freq]} official figure",
            "",
            f"{rows[0]['pairs']} planted pairs per row."
            + (
                " A yearly figure has five periods against 83 months of attention and fails "
                "the alignment gate, so that length is not shown."
                if freq == "A"
                else ""
            ),
            "",
            "| Jitter like | Planted months | Size | Months of history | Placed | "
            "p below 0.05 | Below 0.001 | Confirmed, alone among 18 | Among 200 | "
            "Among 1,000 | Confirmed, 1 in 10: of 200 | Of 1,000 |",
            "| :-- | --: | --: | :-- | --: | --: | --: | --: | --: | --: | --: | --: |",
        ]
        order = sorted(rows, key=lambda c: (-c["jitter"], c["length"], c["size"], c["months"]))
        for c in order:
            lines.append(
                f"| {c['voice_like']} | {c['length']} | {c['size']:g} | {span[c['months']]} | "
                f"{_pct(c['placed'])} | {_pct(c['below']['0.05'])} | "
                f"{_pct(c['below']['0.001'])} | {_pct(_family(c, 18, 1)['confirmed'])} | "
                f"{_pct(_family(c, 200, 1)['confirmed'])} | "
                f"{_pct(_family(c, 1000, 1)['confirmed'])} | "
                f"{_pct(_family(c, 200, 20)['confirmed'])} | "
                f"{_pct(_family(c, 1000, 100)['confirmed'])} |"
            )
        lines.append("")
    lines += [
        "## Unrelated pairs",
        "",
        f"{res['null_trials']:,} unrelated pairs of each kind, the pool the families above "
        "draw from. A p-value below 0.05 should come up about 5% of the time or less.",
        "",
        "| Official figure | Jitter like | Months of history | p below 0.05 | Below 0.01 | "
        "Below 0.001 | Below 0.0001 |",
        "| :-- | :-- | :-- | --: | --: | --: | --: |",
    ]
    for r in res["unrelated"]:
        lines.append(
            f"| {name[r['official']]} | {r['voice_like']} | {span[r['months']]} | "
            f"{100 * r['below']['0.05']:.1f}% | {100 * r['below']['0.01']:.2f}% | "
            f"{100 * r['below']['0.001']:.2f}% | {100 * r['below']['0.0001']:.2f}% |"
        )
    lines += [
        "",
        "False-discovery control rests on one thing: an unrelated pair's p-value falls at or "
        "below a bar no more often than the bar itself. The bar a lone gap must clear is the "
        f"rule's {100 * rule['fdr']:g}% divided by the number of pairs tested. Across all "
        f"{res['bars'][0]['unrelated']:,} unrelated pairs above:",
        "",
        "| Pairs tested together | Bar a lone gap must clear | Unrelated pairs at or below it "
        "| An exact test would give |",
        "| --: | --: | --: | --: |",
    ]
    for b in res["bars"]:
        lines.append(
            f"| {b['pairs']:,} | {b['bar']:.6f} | {b['at_or_below']} | {b['expected']:g} |"
        )
    lines += [
        "",
        "The first row can be checked: its count should be close to what an exact test would "
        f"give. The two smaller bars cannot be checked closely with "
        f"{res['bars'][0]['unrelated']:,} pairs. An exact test would put only a few pairs at "
        "or below them, and a count twice as large, or of none, would not be surprising. So "
        "this run cannot rule out a test that is a few times too generous at those bars. A "
        "p-value that small in a large family should have its redraws looked at before it is "
        "believed.",
        "",
        "One thing follows for the tables above. Each made-up family draws its unrelated "
        f"pairs from the {res['null_trials']:,} of one kind, so a single very small p-value "
        "among them turns up in many of the large families. Where it does, false-discovery "
        "control asks a little less of the planted pair. The columns for 200 and 1,000 pairs "
        "are, if anything, slightly high.",
        "",
        *_steepness_lines(res["steepness"]),
    ]
    return "\n".join(lines)


def _steepness_lines(st: dict) -> list[str]:
    """The planted sizes beside the real official series."""
    real = st["real"]
    lengths = list(st["made_up"][0]["median"])
    lines = [
        "## How steep the planted sizes are beside real official series",
        "",
        f"A size both can be measured in: a series' steepest stretch is the largest mean of "
        f"{st['months']} yearly changes in a row, in either direction, in units of the "
        "series' own standard deviation. The table gives the median for the made-up official "
        "series.",
        "",
        "| Planted | " + " | ".join(f"{m} months of history" for m in lengths) + " |",
        "| :-- | " + " | ".join("--:" for _ in lengths) + " |",
    ]
    for r in st["made_up"]:
        what = f"Size {r['size']:g} for {r['length']} months" if r["size"] else "Nothing"
        lines.append(f"| {what} | " + " | ".join(f"{r['median'][m]:.2f}" for m in lengths) + " |")
    above = real["at_or_above"]
    top = ", ".join(
        f"{t['city'].replace('-', ' ').title()} {t['issue'].replace('_', ' ')} {t['value']:.2f}"
        for t in real["steepest"]
    )
    lines += [
        "",
        f"The real ones: {real['series']} published monthly official series in "
        f"{real['cities']} cities have {real['min_run']} or more months in a row since "
        f"{real['from']} with no break and no missing value (`v3/data` version "
        f"{real['data_version']}). Their steepest stretch runs from {real['min']:.2f} to "
        f"{real['max']:.2f}, with a median of {real['median']:.2f} and three quarters at or "
        f"below {real['q75']:.2f}. "
        + ", ".join(f"{n} are at or above {a}" for a, n in above.items())
        + f". The steepest are {top}.",
        "",
        "A gap also needs attention to move the other way by as much over the same months, "
        "which this comparison does not count.",
        "",
    ]
    return lines


def main(trials: int = 400, out: Path = OUT) -> int:
    res = run(trials)
    jsonio.write(STORE, res)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(markdown(res), encoding="utf-8")
    print(f"wrote {STORE} and {out}")
    return 0
