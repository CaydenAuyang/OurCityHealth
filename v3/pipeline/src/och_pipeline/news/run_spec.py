"""Steps for the news method spec (``docs/news/METHOD_SPEC.md``).

``news draw-size``: the free draw-size test (spec A4). Reads stored label counts and piles
from ``work/news`` (a ``news sync`` pull; the all-cities counts are in ``build_all_dec11/``,
the test cities' in ``inputs_test/``), writes the aggregate report
``docs/news/draw_size.json``. No model call, no BigQuery. Rule: DECISIONS.md, "News method
spec (2026-12-13)".
"""

from __future__ import annotations

import csv
import gzip
import json
import math
import statistics
from collections import defaultdict

import numpy as np

from .. import config
from ..jsonio import dumps
from . import drawsize as DS
from . import run as R
from .coding import LABELS

REPORT = R.DOCS / "draw_size.json"
ROWS = R.DOCS / "draw_size_rows.csv"
ROW_FIELDS = [
    "city",
    "issue",
    "size",
    "reading",
    "interval_low",
    "interval_high",
    "change",
    "change_half_width",
    "a_line",
    "a_pass",
    "a_plain_pass",
    "stable_agrees",
    "b_flip",
    "c_inside",
    "c_shift",
    "noise_share",
]
KEEP = 2 / 3
EXTRA_SEEDS = 20
# Jev's cost per item until the pilot's measured figure is in (DECISIONS.md): full text up to
# 1,000 words at about 3.5 characters a token, plus the questions (news.yml jev_pilot).
JEV_TOKENS_PER_ITEM = 2800
# Fetch rates in pages an hour: the Mac's measured rate (news thread), and the cloud pilot's
# rate from its progress lines on 2026-12-13 (14,953 pages in about 33 minutes).
FETCH_PER_HOUR = {"mac": 11800, "cloud": 27000}


def _read_gz(path):
    with gzip.open(path, "rt", encoding="utf-8", newline="") as fh:
        yield from csv.DictReader(fh)


def load_inputs(work=R.WORK):
    """Counts (city -> (outlet, month) -> label counts), piles ((city, outlet, month) ->
    articles after the city filter), current panels and the coded cities' scores."""
    idx = {k: i for i, k in enumerate(LABELS)}
    counts: dict[str, dict] = defaultdict(lambda: defaultdict(lambda: np.zeros(len(LABELS), int)))
    pile: dict[tuple, int] = {}
    test = set(R.TEST_CITIES)
    for sub, keep_city in (("build_all_dec11", lambda c: c not in test), ("inputs_test", None)):
        for r in _read_gz(work / sub / "counts.csv.gz"):
            if keep_city is None or keep_city(r["city"]):
                counts[r["city"]][(r["outlet"], r["month"])][idx[r["category"]]] += int(r["n"])
        for r in _read_gz(work / sub / "volume.csv.gz"):
            if keep_city is None or keep_city(r["city"]):
                pile[(r["city"], r["outlet"], r["month"])] = int(r["n_after_filter"])
    panels = R.working_panels()
    scores = {}
    for tag in ("all", "test"):
        p = work / f"scores_{tag}.json"
        if p.exists():
            scores.update(json.loads(p.read_text("utf-8")))
    return counts, pile, panels, scores


def _months(first: str, last: str) -> list[str]:
    y, m = int(first[:4]), int(first[5:7])
    out = []
    while f"{y:04d}-{m:02d}" <= last:
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def jev_items(pile: dict, panels: dict, size: int, cities=None) -> int:
    """Articles Jev would read at ``size`` a city-month, from today's piles: per outlet-month
    min(ceil(size / outlets with articles that month), pile)."""
    allowed = R.panel_outlets(panels)
    by: dict[tuple, list[int]] = defaultdict(list)
    for (c, o, m), n in pile.items():
        if n > 0 and (cities is None or c in cities) and o in allowed.get(c, ()):
            by[(c, m)].append(n)
    return sum(sum(min(math.ceil(size / len(v)), n) for n in v) for v in by.values())


def pile_items(pile: dict, panels: dict, cities=None) -> int:
    """Every article after the city filter from current panel outlets: what Jev would read
    with no draw (the "Every article" row of DRAW_SIZE.md)."""
    allowed = R.panel_outlets(panels)
    return sum(
        n
        for (c, o, _m), n in pile.items()
        if n > 0 and (cities is None or c in cities) and o in allowed.get(c, ())
    )


def step_draw_size(args) -> None:
    ncfg = R.cfg()
    spec = config.load("news_spec")
    gates = config.load("gates")
    issues = [i["id"] for i in config.load("issues")["issues"] if "news" in i["voices"]]
    sizes = sorted(spec["draw"]["candidates"], reverse=True)
    base_size = max(sizes)
    seed = ncfg["sample"]["seed"]
    counts, pile, panels, scores = load_inputs()
    outlets_of = R.panel_outlets(panels)
    months_all = sorted({m for c in counts.values() for (_o, m) in c})
    months = _months(ncfg["window"]["first_month"], months_all[-1])
    cities = sorted(c for c in scores if outlets_of.get(c))
    rule = gates["news"]["stable_panel"]
    pile_of: dict[str, dict] = defaultdict(dict)
    for (c, o, m), n in pile.items():
        if o in outlets_of.get(c, ()):
            pile_of[c][(o, m)] = n

    def run(city, s):
        allowed = outlets_of[city]
        cc = {k: v for k, v in counts[city].items() if k[0] in allowed}
        pp = pile_of[city]
        sims = DS.simulate(cc, sizes, keep=KEEP, seed=s, city=city)
        return {
            n: DS.city_readings(
                sims[n], pp, months, issues, KEEP, outlets=sorted(allowed), stable_rule=rule
            )
            for n in sizes
        }

    rows = []
    base_by_city = {}
    for city in cities:
        res = run(city, seed)
        base_by_city[city] = res
        for k in issues:
            base = res[base_size][k]
            row = {"city": city, "issue": k, "reading_1000": base.get("reading")}
            for n in sizes:
                r = res[n][k]
                row[str(n)] = {
                    "reading": r.get("reading"),
                    "interval": r.get("interval"),
                    "change": r.get("change"),
                    "noise_share": r.get("noise_share"),
                    "stable_agrees": r["stable_agrees"],
                    **({} if n == base_size else DS.compare(base, r)),
                    "chance_outside": None if n == base_size else DS.expected_outside(base, r),
                }
                if n == base_size and r.get("change") is not None:
                    hw = DS.Z95 * math.sqrt(max(r["var_change"], 0.0))
                    row[str(n)].update(
                        a_line=DS.a_line(base["reading"]),
                        a_half_width=hw,
                        a_pass=hw <= DS.a_line(base["reading"]) + 1e-12,
                        a_plain_pass=hw <= DS.REF_CHANGE + 1e-12,
                    )
            rows.append(row)

    # Checks (b) and (c) again on more seeds. Not part of the decision (the rule uses the
    # spec seed): how often a reading leaves its interval by chance, how often (b) flips, and
    # how often (b) flips between two 1,000 draws that differ only in which third is removed.
    base_res = base_by_city
    extra = {str(n): 0 for n in sizes if n != base_size}
    extra_b = {str(n): 0 for n in sizes if n != base_size}
    floor_b = 0
    for i in range(EXTRA_SEEDS):
        print(f"extra seed {i + 1} of {EXTRA_SEEDS}", flush=True)
        s = f"{seed}|extra{i}"
        for city in cities:
            res = run(city, s)
            for k in issues:
                if (
                    res[base_size][k]["stable_agrees"]
                    != base_res[city][base_size][k]["stable_agrees"]
                ):
                    floor_b += 1
                for n in sizes:
                    if n == base_size:
                        continue
                    c = DS.compare(res[base_size][k], res[n][k])
                    if c.get("c_applies") and not c["c_inside"]:
                        extra[str(n)] += 1
                    if c["b_flip"]:
                        extra_b[str(n)] += 1

    summary = {}
    for n in sizes:
        if n == base_size:
            continue
        key = str(n)
        a_base = [r for r in rows if r[str(base_size)].get("a_pass")]
        a_lost = [f"{r['city']}/{r['issue']}" for r in a_base if not r[key].get("a_pass")]
        flips = [f"{r['city']}/{r['issue']}" for r in rows if r[key]["b_flip"]]
        outside = [
            {"city": r["city"], "issue": r["issue"], "shift": r[key]["c_shift"]}
            for r in rows
            if r[key].get("c_applies") and not r[key]["c_inside"]
        ]
        chance = sum(r[key]["chance_outside"] or 0 for r in rows)
        shifts = [abs(r[key]["c_shift"]) for r in rows if r[key].get("c_applies")]
        summary[key] = {
            "a_pass": sum(bool(r[key].get("a_pass")) for r in rows),
            "a_plain_pass": sum(bool(r[key].get("a_plain_pass")) for r in rows),
            "a_lost_vs_1000": a_lost,
            "b_flips": flips,
            "c_outside": outside,
            "c_outside_expected_by_chance": chance,
            "c_outside_mean_over_extra_seeds": extra[key] / EXTRA_SEEDS,
            "b_flips_mean_over_extra_seeds": extra_b[key] / EXTRA_SEEDS,
            "largest_shift_points": 100 * max(shifts) if shifts else None,
            "passes": not a_lost and not flips and not outside,
        }
    base_key = str(base_size)
    summary[base_key] = {
        "a_pass": sum(bool(r[base_key].get("a_pass")) for r in rows),
        "a_plain_pass": sum(bool(r[base_key].get("a_plain_pass")) for r in rows),
        "a_applies": sum(r[base_key].get("a_half_width") is not None for r in rows),
        "b_flips_1000_vs_1000_other_third_removed": floor_b / EXTRA_SEEDS,
    }
    noise = {}
    for n in sizes:
        vals = [r[str(n)]["noise_share"] for r in rows if r[str(n)]["noise_share"] is not None]
        noise[str(n)] = {
            "city_issues": len(vals),
            "median_noise_share": statistics.median(vals) if vals else None,
            "reliability_below_0_6": sum(1 - v < 0.6 for v in vals),
            "reliability_below_0_8": sum(1 - v < 0.8 for v in vals),
        }
    passing = [n for n in sizes if n != base_size and summary[str(n)]["passes"]]
    recommended = min(passing) if passing else base_size

    # Volume line restated (spec A3), with the coders' about-city share standing in for Jev's.
    vol = {}
    since = gates["news"]["outlets_since"]
    for city in cities:
        allowed = outlets_of[city]
        about = scores[city].get("share_about_city")
        per_m = defaultdict(int)
        drawn = defaultdict(int)
        for (_o, m), n in pile_of[city].items():
            if m >= since:
                per_m[m] += n
        for (o, m), v in counts[city].items():
            if o in allowed and m >= since:
                drawn[m] += int(v.sum())
        ms = [m for m in months if m >= since]
        kept = [per_m.get(m, 0) * (about or 0) for m in ms]
        vol[city] = {
            "about_city_share_coders": about,
            "median_kept_articles_in_pile": statistics.median(kept) if kept else None,
            "median_labeled_items_in_draw": statistics.median([drawn.get(m, 0) for m in ms]),
        }
    line = spec["checks"]["volume"]["min_median_kept_articles"]
    old_line = gates["news"]["min_median_items_per_month"]
    vol_summary = {
        "cities": len(vol),
        "pass_restated": sum(
            (v["median_kept_articles_in_pile"] or 0) >= line for v in vol.values()
        ),
        "pass_today": sum(v["median_labeled_items_in_draw"] >= old_line for v in vol.values()),
    }

    from .models import role  # noqa: PLC0415

    jev_price = float(role(ncfg["jev_pilot"]["role"])["price_per_mtok"]["input"])
    all_cities = sorted({c for (c, _o, _m) in pile if outlets_of.get(c)})
    cost = {}
    for n in sizes:
        items = jev_items(pile, panels, n, set(all_cities))
        cost[str(n)] = {
            "articles": items,
            "jev_usd": items * JEV_TOKENS_PER_ITEM * jev_price / 1e6,
            "fetch_days": {k: items / v / 24 for k, v in FETCH_PER_HOUR.items()},
        }
    every = pile_items(pile, panels, set(all_cities))
    cost["every_article"] = {
        "articles": every,
        "jev_usd": every * JEV_TOKENS_PER_ITEM * jev_price / 1e6,
        "fetch_days": {k: every / v / 24 for k, v in FETCH_PER_HOUR.items()},
    }
    report = {
        "rule": "DECISIONS.md, News method spec (2026-12-13), Draw-size test",
        "seed": seed,
        "keep": KEEP,
        "cities": len(cities),
        "city_issues": len(rows),
        "months": [months[0], months[-1]],
        "summary": summary,
        "alignment_noise": noise,
        "recommended": recommended,
        "volume": {"line": line, "summary": vol_summary, "cities": vol},
        "cost": {
            "cities_in_pull": len(all_cities),
            "jev_tokens_per_item": JEV_TOKENS_PER_ITEM,
            "fetch_pages_per_hour": FETCH_PER_HOUR,
            "by_size": cost,
        },
        "rows": rows,
    }
    write_report(report)
    print(dumps({k: v for k, v in report.items() if k not in ("rows", "volume")}))
    print(dumps(vol_summary))


def _r(v, nd=6):
    return "" if v is None else (int(v) if isinstance(v, bool) else round(float(v), nd))


def write_report(report: dict) -> None:
    """The summary as JSON, the per city-issue rows as CSV (one row per size)."""
    with ROWS.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(ROW_FIELDS)
        for row in report["rows"]:
            for size, r in sorted(
                ((k, v) for k, v in row.items() if k.isdigit()), key=lambda kv: -int(kv[0])
            ):
                lo, hi = r.get("interval") or (None, None)
                w.writerow(
                    [
                        row["city"],
                        row["issue"],
                        size,
                        _r(r.get("reading")),
                        _r(lo),
                        _r(hi),
                        _r(r.get("change")),
                        _r(r.get("a_half_width")),
                        _r(r.get("a_line")),
                        _r(r.get("a_pass")),
                        _r(r.get("a_plain_pass")),
                        _r(r.get("stable_agrees")),
                        _r(r.get("b_flip")),
                        _r(r.get("c_inside")),
                        _r(r.get("c_shift")),
                        _r(r.get("noise_share")),
                    ]
                )
    slim = {k: v for k, v in report.items() if k != "rows"}
    slim["rows_file"] = ROWS.name
    REPORT.write_text(dumps(slim), encoding="utf-8")


STEPS = {"draw-size": step_draw_size}
