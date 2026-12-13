"""The jump screen: a large move between neighbouring figures must be explained before it shows.

The site compares figures across time, and the official gate's "breaks" check says breaks in a
series have been looked for and marked. A figure that moves much further than the series
usually moves, with no break marked, is either the world (a pandemic month), a change at the
publisher (a new definition, a new scale) or a fault (a part year, a part month). Nobody can
tell which from the numbers, so the screen does not guess. It flags the move, and a person or
thread checks it at the source and writes a verdict in ``config/official/jumps.yml``:

- ``real``: the move is what happened. Nothing changes.
- ``definition`` or ``method``: the publisher changed what or how it counts. A break of that
  kind is marked from that period, and the site does not compare across it.
- ``series``: the publisher flags a break. Marked, and the site says so beside the answer.
- ``drop``: the value is not on the series' own scale or covers only part of the period. It is
  left out, with the reason in the series' caveats.

A flagged move with no verdict means the breaks have not all been looked for, so the series
fails the existing "breaks" check and stays hidden until someone writes one. The gate itself is
not changed. ``python -m och_pipeline official jumps`` writes every flag and its verdict to
``runs/official/jumps.json`` and ``docs/feasibility/jumps.md``.

The tests, with the thresholds in ``config/official/jumps.yml`` (``rule``):

1. Neighbours. Two neighbouring values of a level series (change rule ``pct_log``) are flagged
   when one is ``ratio`` times the other or more, or when the move is ``usual_multiple`` times
   the series' median move and at least ``min_ratio``. A rate series (``points``) is flagged
   when the move is at least ``points`` points, or at least ``min_points`` points and
   ``usual_multiple`` times its median move.
2. Small counts. For a series of counts, a move within ``poisson_z`` standard deviations of
   chance (counts a and b differ by no more than z times the square root of a plus b) is not
   flagged: Genoa's murders going from 1 to 8 is noise, Amsterdam's going from 12 to 305 is not.
3. Whole years. For a monthly or quarterly series, the totals of complete calendar years are
   compared by test 1, so a level shift spread over a year is seen too.
4. Flat counts. A count that repeats the same value, above zero, for ``flat_min_run`` periods
   or more is flagged from the run's first period to its last, where a chance count would
   show such a run anywhere in a series this long less than ``flat_chance`` of the time: v
   repeating k times among n figures has at most (n - k + 1) x P(v)^k of chance, P(v) being a
   Poisson count's chance of exactly v at its likeliest (a mean of v). Sofia's murders,
   exactly 1 in each of 16 years in a city that reported 80 in 2001, are a placeholder or
   another measure, not a count that held still. Five 3s in a row somewhere in 300 months of
   deaths are what chance gives, and are not flagged.

A unit that says "per" or "percent" is a rate whatever it counts ("percent of student days"):
tests 2 and 4 do not apply to it.
"""

from __future__ import annotations

import fnmatch
import math
import statistics
from dataclasses import dataclass
from functools import cache

import yaml

from .. import config

COUNT_WORDS = ("number", "offenses", "accidents", "notifications", "deaths", "days", "cases")


@cache
def cfg() -> dict:
    path = config.CONFIG_DIR / "official" / "jumps.yml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))


@dataclass(frozen=True)
class Flag:
    series: str
    component: str
    test: str  # "neighbours", "years" or "flat"
    before_period: str
    period: str
    before: float
    value: float

    def text(self) -> str:
        if self.test == "flat":
            return f"{self.value:g} every period from {self.before_period} to {self.period}"
        return f"{self.before:g} in {self.before_period}, then {self.value:g} in {self.period}"


def _is_count(unit: str) -> bool:
    u = (unit or "").lower()
    return any(w in u for w in COUNT_WORDS) and not any(w in u for w in ("per ", "%", "percent"))


def _moves(values: list[float], rule: str) -> list[float]:
    out = []
    for a, b in zip(values, values[1:], strict=False):
        if rule == "points":
            out.append(abs(b - a))
        elif a > 0 and b > 0:
            out.append(abs(math.log(b / a)))
    return out


def _pairs(points: list[tuple[str, float]], rule: str, unit: str) -> list[tuple[int, str]]:
    """Indices i where the move from points[i-1] to points[i] is flagged."""
    r = cfg()["rule"]
    vals = [v for _, v in points]
    moves = _moves(vals, rule)
    usual = statistics.median(moves) if moves else 0.0
    out = []
    for i in range(1, len(points)):
        a, b = vals[i - 1], vals[i]
        if rule == "points":
            d = abs(b - a)
            hit = d >= r["points"] or (
                d >= r["min_points"] and usual > 0 and d >= r["usual_multiple"] * usual
            )
        else:
            if a <= 0 or b <= 0:
                continue
            lr = abs(math.log(b / a))
            hit = lr >= math.log(r["ratio"]) or (
                lr >= math.log(r["min_ratio"]) and usual > 0 and lr >= r["usual_multiple"] * usual
            )
        if hit and _is_count(unit) and abs(b - a) <= r["poisson_z"] * math.sqrt(a + b):
            hit = False
        if hit:
            out.append((i, "neighbours"))
    return out


def _flat(points: list[tuple[str, float]], unit: str) -> list[tuple[int, int]]:
    """(first, last) indices of runs of one repeated count too long to be chance."""
    if not _is_count(unit):
        return []
    r = cfg()["rule"]
    out, i = [], 0
    while i < len(points):
        j = i
        while j + 1 < len(points) and points[j + 1][1] == points[i][1]:
            j += 1
        v, k = points[i][1], j - i + 1
        if v > 0 and k >= r["flat_min_run"]:
            # log of the Poisson probability of exactly v when v is expected, the mean that
            # makes v likeliest; the run could have started at any of n - k + 1 places
            lp = -v + v * math.log(v) - math.lgamma(v + 1)
            if k * lp + math.log(len(points) - k + 1) < math.log(r["flat_chance"]):
                out.append((i, j))
        i = j + 1
    return out


def _years(points: list[tuple[str, float]], frequency: str) -> list[list[tuple[str, float]]]:
    """Means of complete calendar years, in runs of consecutive years."""
    per = {"M": 12, "Q": 4}.get(frequency)
    if per is None:
        return []
    by: dict[str, list[float]] = {}
    for p, v in points:
        if p[:4].isdigit():
            by.setdefault(p[:4], []).append(v)
    full = [(y, sum(v) / len(v)) for y, v in sorted(by.items()) if len(v) == per]
    runs: list[list[tuple[str, float]]] = []
    for y, v in full:
        if runs and int(runs[-1][-1][0]) == int(y) - 1:
            runs[-1].append((y, v))
        else:
            runs.append([(y, v)])
    return runs


def screen(
    series: str, unit: str, rule: str, frequency: str, comps: dict[str, list[tuple[str, float]]]
) -> list[Flag]:
    flags = []
    for comp, pts in comps.items():
        pts = [(p, v) for p, v in pts if v is not None]
        for i, test in _pairs(pts, rule, unit):
            flags.append(
                Flag(series, comp, test, pts[i - 1][0], pts[i][0], pts[i - 1][1], pts[i][1])
            )
        for i, j in _flat(pts, unit):
            flags.append(Flag(series, comp, "flat", pts[i][0], pts[j][0], pts[i][1], pts[j][1]))
        for yrs in _years(pts, frequency):
            for i, _ in _pairs(yrs, rule, ""):
                a, b = yrs[i - 1], yrs[i]
                flags.append(
                    Flag(series, comp, "years", a[0], b[0], round(a[1], 2), round(b[1], 2))
                )
    return flags


def verdict(f: Flag) -> dict | None:
    for v in cfg().get("reviewed") or []:
        if not fnmatch.fnmatchcase(f.series, v["series"]):
            continue
        if not any(fnmatch.fnmatchcase(f.period, p) for p in v["periods"]):
            continue
        if v.get("test") and v["test"] != f.test:
            continue
        return v
    return None


@dataclass
class Result:
    drop: set[tuple[str, str]]  # (component, period)
    breaks: list[dict]
    flags: list[tuple[Flag, dict | None]]  # after drops, each with its verdict
    drop_notes: set[str]

    @property
    def unreviewed(self) -> list[Flag]:
        """Flags with no verdict from the review window on (rule.review_from): these hold the
        series back. Older ones are listed in the report but do not."""
        start = str(cfg()["rule"]["review_from"])
        return [f for f, v in self.flags if v is None and f.period[:4] >= start]

    def caveat(self) -> str:
        """The notes of what was left out, for the series' caveats."""
        return " ".join(" ".join(n.split()) for n in sorted(self.drop_notes))


def review(
    series: str,
    unit: str,
    rule: str,
    frequency: str,
    comps: dict[str, list[tuple[str, float]]],
    marked: set[str] | None = None,
) -> Result:
    """Screen a series, apply the verdicts, and screen again without the dropped values.
    ``marked`` holds the starts of breaks already marked: a move there is explained by them."""
    first = screen(series, unit, rule, frequency, comps)
    # A drop verdict that matches a flag here drops every value it names, not only the flagged
    # one (Lisbon's three monthly-scale years flag once, where the scale changes).
    hits = []
    for f in first:
        v = verdict(f)
        if v and v["verdict"] == "drop" and f.test in ("neighbours", "flat") and v not in hits:
            hits.append(v)
    drop = {
        (c, p)
        for c, pts in comps.items()
        for p, _ in pts
        for v in hits
        if any(fnmatch.fnmatchcase(p, pat) for pat in v["periods"])
    }
    drop_notes = {v["note"] for v in hits}
    kept = {c: [(p, x) for p, x in pts if (c, p) not in drop] for c, pts in comps.items()}
    flags = []
    for f in screen(series, unit, rule, frequency, kept):
        v = verdict(f)
        if v is None and f.period in (marked or set()):
            v = {"verdict": "marked", "note": "A break is marked here."}
        if not (v and v["verdict"] == "drop"):
            flags.append((f, v))
    breaks, seen = [], set()
    for f, v in flags:
        if v and v["verdict"] in ("definition", "method", "series") and f.period not in seen:
            seen.add(f.period)
            breaks.append(
                {
                    "start": f.period,
                    "end": None,
                    "kind": v["verdict"],
                    "note": " ".join(v["note"].split()),
                }
            )
    return Result(drop=drop, breaks=breaks, flags=flags, drop_notes=drop_notes)


def report() -> dict:
    """Screen every built official file (main and backup) and list each flag with its verdict.
    The files already hold what the verdicts dropped, so what is listed is what still moves."""
    import datetime as dt
    import json

    from .check import DATA

    rows = []
    for p in sorted((DATA / "official").glob("*/*.json")):
        doc = json.loads(p.read_text(encoding="utf-8"))
        for role, b in (("main", doc), ("backup", doc.get("backup") or {})):
            if not b or not b.get("components"):
                continue
            i = b["indicator"]
            comps = {
                c["id"]: [(v["period"], v["value"]) for v in c["values"]] for c in b["components"]
            }
            marked = {x["start"] for x in b.get("breaks") or []}
            for f in screen(i["id"], i["unit"], i["change_rule"], i["frequency"], comps):
                v = verdict(f)
                if v is None and f.period in marked:
                    v = {"verdict": "marked", "note": "A break is marked here."}
                rows.append(
                    {
                        "file": p.relative_to(DATA).as_posix(),
                        "role": role,
                        "series": f.series,
                        "component": f.component,
                        "test": f.test,
                        "move": f.text(),
                        "verdict": v["verdict"] if v else None,
                        "holds_back": v is None
                        and f.period[:4] >= str(cfg()["rule"]["review_from"]),
                        "note": " ".join(v["note"].split()) if v else None,
                        "shown": bool(b["gate"]["passes"]),
                        "fails_only_breaks": [
                            c["id"] for c in b["gate"]["checks"] if not c["passes"]
                        ]
                        == ["breaks"],
                    }
                )
    dropped = [
        {"series": v["series"], "periods": v["periods"], "note": " ".join(v["note"].split())}
        for v in cfg().get("reviewed") or []
        if v["verdict"] == "drop"
    ]
    return {
        "run_utc": dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "rule": cfg()["rule"],
        "flags": rows,
        "unreviewed": sum(r["verdict"] is None for r in rows),
        "holding_back": sum(r["holds_back"] for r in rows),
        "dropped": dropped,
    }


def main() -> int:
    import json

    from .check import PIPELINE

    out = report()
    (PIPELINE / "runs" / "official" / "jumps.json").write_text(
        json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    doc = PIPELINE.parent / "docs" / "feasibility" / "jumps.md"
    doc.write_text(render(out), encoding="utf-8")
    print(
        f"{len(out['flags'])} flagged moves, {out['unreviewed']} without a verdict, "
        f"{out['holding_back']} of them holding a series back; wrote {doc}"
    )
    return 0


def render(out: dict) -> str:
    lines = [
        "# Jumps in official series",
        "",
        "Generated by `python -m och_pipeline official jumps` on "
        f"{out['run_utc'][:10]}. Do not edit by hand. Method and verdicts: "
        "`src/och_pipeline/official/jumps.py` and `config/official/jumps.yml`.",
        "",
        "A move between neighbouring figures that is far larger than the series usually moves "
        "is flagged. Each flag needs a verdict written after checking the source. A series "
        "with a flag and no verdict fails the breaks check and is not shown.",
        "",
        f"Flagged moves still in the data: {len(out['flags'])}. Without a verdict: "
        f"{out['unreviewed']}, of which {out['holding_back']} are from "
        f"{out['rule']['review_from']} on and hold their series back (older ones are listed "
        "only).",
        "",
        "## Values left out",
        "",
    ]
    lines += [
        f"- `{d['series']}` {', '.join(d['periods'])}: {d['note']}" for d in out["dropped"]
    ] or ["None."]
    lines += [
        "",
        "## Flagged moves",
        "",
        "| File | Series | Move | Verdict | Shown |",
        "| :-- | :-- | :-- | :-- | :-- |",
    ]
    for r in out["flags"]:
        comp = "" if r["component"] in ("value", "") else f" {r['component']}"
        verdict_text = r["verdict"] or "**none**"
        shown = "yes" if r["shown"] else "no"
        lines.append(
            f"| {r['file']} ({r['role']}) | `{r['series']}`{comp} ({r['test']}) | {r['move']} "
            f"| {verdict_text} | {shown} |"
        )
    notes = sorted({(r["verdict"], r["note"]) for r in out["flags"] if r["note"]})
    if notes:
        lines += ["", "## Verdict notes", ""]
        lines += [f"- {v}: {n}" for v, n in notes]
    return "\n".join(lines) + "\n"
