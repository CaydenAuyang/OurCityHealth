"""Build ``alignment.json`` and ``gaps/{city}.json`` from the voice files.

The input is the set of voice documents the build has already made, so a pair is computed
from exactly the figures the pages show. Order of work:

1. Every pair: matched yearly changes, correlation with its interval, reliability, band.
2. The gap test for every pair that has a second form of the attention measure.
3. False-discovery control across all pairs, then ranks and each city's own figure.
4. For each pair that passed its gate, the stretches in which the lines a page draws parted
   (``observations``): a description, never a test, and never called a gap.
"""

from __future__ import annotations

import math
import zlib
from collections.abc import Mapping

import numpy as np

from .. import gates
from ..jsonio import num
from ..periods import month_index, month_text
from . import core, rules

ATTENTION = ("news", "search")
NOTE = (
    "Computed by the v3 pipeline from the official, news and search files in this folder. "
    "No model was called."
)


# ------------------------------------------------------------------ reading the voice files
# The version of the gap rule in force. Version 1 (`gaps` in thresholds.yml) reads each
# period as published. Version 2 (`gaps_v2`) reads every yearly change averaged over 12
# months. v3/docs/ALIGNMENT.md says why there are two and in what order they were run.
GAP_RULE_VERSION = 2


def gap_rule(th: Mapping) -> Mapping:
    """The gap thresholds in force."""
    return th["gaps"] if GAP_RULE_VERSION == 1 else th[f"gaps_v{GAP_RULE_VERSION}"]


def settings(th: Mapping) -> core.Settings:
    g = gap_rule(th)
    return core.Settings(
        draws=int(th["interval"]["draws"]),
        max_draws=int(g["max_draws"]),
        enough_exceedances=int(g["enough_exceedances"]),
        seed=int(th["interval"]["seed"]),
        gap=core.GapRule(int(g["min_months"]), float(g["min_size"])),
        window_min_frac=float(th["matching"]["window_min_share"]),
        gap_smooth_months=int(g.get("smooth_months", 0)),
    )


def seed_key(*parts: str) -> int:
    """A stable number for a pair, so adding a city never changes another city's draws."""
    return zlib.crc32("|".join(parts).encode("utf-8"))


def _array(values) -> np.ndarray:
    return np.array([np.nan if v is None else float(v) for v in values], dtype=float)


def _usable(x: np.ndarray) -> bool:
    ok = x[~np.isnan(x)]
    return len(ok) >= 24 and float(ok.std()) > 0


def attention_forms(doc: Mapping, issue: str, voice: str, th: Mapping) -> dict | None:
    """The forms of one attention series, in the order primary, level, reported.

    Returns ``{"attention", "primary", "level", "names"}`` or None when the issue has no
    usable primary series. ``level`` is None when the file has no usable second form.
    """
    cat = (doc.get("categories") or {}).get(issue)
    if cat is None:
        return None
    spec = th["forms"][voice]
    forms: dict[str, np.ndarray] = {}

    def take(name: str) -> None:
        raw = cat.get(name)
        if raw is None and name == "log_ratio" and cat.get("share") is not None:
            raw = [
                None if s is None or not 0 < s < 1 else math.log(s / (1 - s)) for s in cat["share"]
            ]
        if raw is None:
            return
        x = _array(raw)
        if _usable(x):
            forms[name] = x

    take(spec["primary"])
    if spec["primary"] not in forms:
        return None
    take(spec["level"])
    for name in spec["reported"]:
        take(name)
    return {
        "attention": core.Attention(first=month_index(doc["months"][0]), forms=forms),
        "primary": spec["primary"],
        "level": spec["level"] if spec["level"] in forms else None,
        "names": list(forms),
    }


def official_change(ind: Mapping | None) -> core.Official | None:
    """The yearly changes of one official indicator, without its marked break periods.

    A change measured across a break compares two different counts, so it is left out of the
    correlation and ends any run of gap periods.
    """
    if not ind or not ind.get("yearly_change"):
        return None
    freq = ind["indicator"]["frequency"]
    rows = [
        (month_index(y["month"]), float(y["value"]))
        for y in ind["yearly_change"]
        if not y["break"] and y["value"] is not None
    ]
    if not rows:
        return None
    rows.sort()
    return core.Official(
        ends=np.array([r[0] for r in rows], dtype=np.int64),
        change=np.array([r[1] for r in rows], dtype=float),
        step=core.STEP_MONTHS[freq],
        window=int(ind["indicator"]["window_months"]),
    )


def attention_as_fixed(doc: Mapping, issue: str, th: Mapping) -> core.Official | None:
    """A monthly attention series standing where the official one does (news with search)."""
    cat = (doc.get("categories") or {}).get(issue)
    primary = th["forms"]["search"]["primary"]
    if cat is None or cat.get(primary) is None:
        return None
    x = _array(cat[primary])
    if not _usable(x):
        return None
    d = core.yearly_change(x)
    ok = ~np.isnan(d)
    first = month_index(doc["months"][0])
    return core.Official(ends=first + np.flatnonzero(ok), change=d[ok], step=1, window=1)


# ------------------------------------------------------------------ one pair
def _r4(x: float | None) -> float | None:
    """Figures that rest on random draws are kept to four decimals."""
    return num(x, 4)


def _p(x: float | None) -> float | None:
    """A p-value to three significant figures."""
    if x is None or not math.isfinite(x):
        return None
    return float(f"{x:.3g}")


def _stored(f: Mapping) -> dict:
    """A form's interval and reliability as they are written to the file. Bands and ranks are
    read off these stored values, so a reader who applies the rules to the file gets the same
    answer."""
    return {
        "ci_low": _r4(f["ci_low"]),
        "ci_high": _r4(f["ci_high"]),
        "reliability": _r4(f["reliability"]),
    }


def _form_block(f: Mapping, th: Mapping) -> dict:
    s = _stored(f)
    return {
        "r": num(f["r"]),
        "r_ci_low": s["ci_low"],
        "r_ci_high": s["ci_high"],
        "band": rules.band_from_interval(s["ci_low"], s["ci_high"], th["bands"]["strong"]),
        "reliability": s["reliability"],
    }


def _empty(gate: dict, excluded: str, name, ind_id, freq, n=None, first=None, last=None) -> dict:
    return {
        "published": False,
        "gate": gate,
        "excluded": excluded,
        "indicator": name,
        "indicator_id": ind_id,
        "frequency": freq,
        "n": n,
        "n_eff": None,
        "n_eff_years": None,
        "first": first,
        "last": last,
        "r": None,
        "r_ci_low": None,
        "r_ci_high": None,
        "slope": None,
        "p": None,
        "p_adjusted": None,
        "opposite_share": None,
        "opposite_n": None,
        "band": None,
        "band_reason": None,
        "single_form": None,
        "reliability": None,
        "reliability_class": None,
        "forms": {},
        "rank": None,
        "gap_test": None,
        "backup": None,
    }


def pair_entry(
    *,
    official: core.Official | None,
    forms: Mapping | None,
    name: str | None,
    ind_id: str | None,
    freq: str | None,
    th: Mapping,
    gates_cfg: Mapping,
    key: int,
    with_gaps: bool,
) -> tuple[dict, dict | None]:
    """The alignment entry for one pair, and the raw result kept for the later steps."""
    no_gate = gates.alignment_gate(None, None, gates_cfg)
    if official is None:
        return _empty(no_gate, "no official series", name, ind_id, freq), None
    if forms is None:
        return _empty(no_gate, "no attention series", name, ind_id, freq), None
    cfg = settings(th)
    m = core.match(official, forms["attention"], cfg.window_min_frac)
    gate = gates.alignment_gate(m.n, m.months_covered, gates_cfg)
    first = month_text(int(m.ends[0])) if m.n else None
    last = month_text(int(m.ends[-1])) if m.n else None
    if not gate["passes"]:
        return _empty(gate, "too few matched periods", name, ind_id, freq, m.n, first, last), None
    primary, level = forms["primary"], forms["level"]
    res = core.analyse(
        official,
        forms["attention"],
        primary=primary,
        level=level if with_gaps else None,
        settings=cfg,
        seed_key=key,
    )
    f = res["forms"].get(primary)
    if f is None or math.isnan(f["r"]):
        return _empty(gate, "no variation", name, ind_id, freq, m.n, first, last), None
    if f["ci_low"] is None:
        return _empty(gate, "too few months to redraw", name, ind_id, freq, m.n, first, last), None
    lf = res["forms"].get(level) if level else None
    if lf is not None and lf["ci_low"] is None:
        lf = None
    fs = _stored(f)
    band, reason = rules.pair_band(
        fs,
        _stored(lf) if lf is not None else None,
        strong=th["bands"]["strong"],
        min_reliability_for_low=th["bands"]["min_reliability_for_low"],
    )
    a, o = m.a[primary], m.o
    moving = (a != 0) & (o != 0)
    entry = {
        "published": False,  # set by the caller, which knows whether both voices are shown
        "gate": gate,
        "excluded": None,
        "indicator": name,
        "indicator_id": ind_id,
        "frequency": freq,
        "n": m.n,
        "n_eff": num(f["n_eff"], 1),
        "n_eff_years": num(m.months_covered / 12, 1),
        "first": first,
        "last": last,
        "r": num(f["r"]),
        "r_ci_low": fs["ci_low"],
        "r_ci_high": fs["ci_high"],
        "slope": num(f["r"]),
        "p": _p(f["p"]),
        "p_adjusted": None,
        "opposite_share": num(float((np.sign(a[moving]) != np.sign(o[moving])).mean()))
        if moving.any()
        else None,
        "opposite_n": int(moving.sum()),
        "band": band,
        "band_reason": reason,
        "single_form": lf is None,
        "reliability": fs["reliability"],
        "reliability_class": rules.reliability_class(fs["reliability"], th["reliability"]),
        "forms": {
            k: _form_block(v, th) for k, v in res["forms"].items() if v["ci_low"] is not None
        },
        "rank": None,
        "gap_test": None,
        "backup": None,
    }
    return entry, {"p": f["p"], "ci": (fs["ci_low"], fs["ci_high"]), **res}


def backup_block(entry: dict) -> dict | None:
    """What is kept of the same figures on the backup indicator."""
    keep = (
        "excluded",
        "indicator",
        "indicator_id",
        "frequency",
        "n",
        "n_eff",
        "first",
        "last",
        "r",
        "r_ci_low",
        "r_ci_high",
        "band",
        "band_reason",
    )
    return {k: entry[k] for k in keep}


def _run_row(m: core.Matched, g: Mapping, run: Mapping, primary: str) -> dict:
    """One opposite-direction run as the gaps file states it."""
    i, j = run["first"], run["last"] + 1
    o_mean = float(g["o"][i:j].mean())
    a_mean = float(g["a"][primary][i:j].mean())
    return {
        # A period's value covers `window` months, so the run starts where the first one does.
        # Under version 2 the periods are the ones the averaged series has.
        "start": month_text(int(g["ends"][i]) - m.window + 1),
        "end": month_text(int(g["ends"][j - 1])),
        "months": run["months"],
        "periods": run["periods"],
        "official_direction": "worsening" if o_mean > 0 else "improving",
        "attention_direction": "rising" if a_mean > 0 else "falling",
        "mean_official_change_sd": num(o_mean),
        "mean_attention_change_sd": num(a_mean),
        "size": num(run["size"]),
        "score": num(run["score"]),
        "p": num(run["p"]),
    }


def observations(official: core.Official | None, forms: Mapping | None, th: Mapping) -> list[dict]:
    """Stretches in which the drawn lines of one pair parted, as a gaps file states them.

    The same months, size and averaging as the gap rule in force, read on the one form a page
    draws, with no redraws and no p-value. A page may describe these in words; only a row
    under ``gaps`` was confirmed.
    """
    if official is None or forms is None:
        return []
    g = gap_rule(th)
    res = core.parted_runs(
        official,
        forms["attention"].forms[forms["primary"]],
        forms["attention"].first,
        smooth_months=int(g.get("smooth_months", 0)),
        rule=core.GapRule(min_months=int(g["min_months"]), min_size=float(g["min_size"])),
        min_frac=settings(th).window_min_frac,
    )
    rows = []
    for run in (res or {}).get("runs", []):
        i, j = run["first"], run["last"] + 1
        o_mean = float(res["o"][i:j].mean())
        a_mean = float(res["a"][i:j].mean())
        rows.append(
            {
                # Where the lines are drawn: from the first month of the first period (a
                # month, a quarter or a year), so two stretches never share a month.
                "start": month_text(int(res["ends"][i]) - official.step + 1),
                "end": month_text(int(res["ends"][j - 1])),
                "months": run["months"],
                "periods": run["periods"],
                "official_direction": "worsening" if o_mean > 0 else "improving",
                "attention_direction": "rising" if a_mean > 0 else "falling",
                "mean_official_change_sd": num(o_mean),
                "mean_attention_change_sd": num(a_mean),
                "size": num(run["size"]),
            }
        )
    return rows


def _overlaps(a: Mapping, b: Mapping) -> bool:
    return a["start"] <= b["end"] and b["start"] <= a["end"]


# ------------------------------------------------------------------ the whole build
def _comparable(ind: Mapping | None) -> tuple | None:
    """Two official indicators are the same measure from the same source when these match."""
    if not ind:
        return None
    i = ind["indicator"]
    return (i["short_title"], ind["source"]["publisher"], i["unit"], i["frequency"])


def _why_no_gap_test(entry: Mapping, res: Mapping | None, pairing: str, th: Mapping) -> str:
    """The reason a pair has no gap test, in words a page can print.

    A second form is needed and is not enough: the rule must also be readable at four or more
    periods. A pair with both forms that cannot be read says which figure fell short, and
    never that it has no second form.
    """
    if entry["excluded"]:
        return f"Not computed: {entry['excluded']}."
    # `gaps_unread` is set only where the file carries the second form and the rule was tried,
    # so it is read first: such a pair can still be marked single-form (a second form that
    # stands still over the matched periods gives no reading), and it has not "no second form".
    unread = (res or {}).get("gaps_unread")
    if entry["single_form"] and unread is None:
        level = th["forms"][pairing]["level"]
        return f"This series has no second form ({level}), and a gap must show in two."
    if unread == "official_average":
        months = settings(th).gap_smooth_months
        return (
            f"The gap rule reads {months}-month averages, and this official figure has too "
            "few months in each to make one."
        )
    if unread == "flat":
        return "One of the series does not move over the periods the gap rule reads."
    return "Fewer than four periods of this pair have every figure the gap rule reads."


def build(
    docs: Mapping[str, Mapping],
    city_ids: list[str],
    issues: list[Mapping],
    gates_cfg: Mapping,
    contract_version: str,
    th: Mapping | None = None,
) -> dict[str, dict]:
    """``{"alignment.json": doc, "gaps/<city>.json": doc, ...}`` for the given voice files.

    docs: every voice file built so far, keyed by its path under ``v3/data/``.
    A gaps file is made for each city that has a news or a search file.
    """
    th = th or rules.thresholds()
    official_issues = [i["id"] for i in issues if "official" in i["voices"]]
    cities: dict[str, dict] = {}
    raw: dict[tuple[str, str, str], dict] = {}
    groups: dict[tuple[str, str, str], tuple | None] = {}
    inputs: set[str] = set()
    obs_rows: dict[str, list[dict]] = {}

    for cid in city_ids:
        voice_docs = {v: docs.get(f"{v}/{cid}.json") for v in ATTENTION}
        if not any(voice_docs.values()):
            continue
        for issue in (i["id"] for i in issues):
            off = docs.get(f"official/{cid}/{issue}.json") if issue in official_issues else None
            forms = {
                v: attention_forms(d, issue, v, th) if d else None for v, d in voice_docs.items()
            }
            cell: dict[str, dict] = {}
            for voice in ATTENTION:
                d = voice_docs[voice]
                if d is None or issue not in (d.get("categories") or {}) or off is None:
                    continue
                inputs.update({f"official/{cid}/{issue}.json", f"{voice}/{cid}.json"})
                entry, res = pair_entry(
                    official=official_change(off),
                    forms=forms[voice],
                    name=off["indicator"]["name"],
                    ind_id=off["indicator"]["id"],
                    freq=off["indicator"]["frequency"],
                    th=th,
                    gates_cfg=gates_cfg,
                    key=seed_key(cid, issue, voice, "main"),
                    with_gaps=True,
                )
                shown = bool(off["published"] and d["categories"][issue]["published"])
                entry["published"] = bool(entry["excluded"] is None and shown)
                if off.get("backup") and off["backup"].get("yearly_change"):
                    b, _ = pair_entry(
                        official=official_change(off["backup"]),
                        forms=forms[voice],
                        name=off["backup"]["indicator"]["name"],
                        ind_id=off["backup"]["indicator"]["id"],
                        freq=off["backup"]["indicator"]["frequency"],
                        th=th,
                        gates_cfg=gates_cfg,
                        key=seed_key(cid, issue, voice, "backup"),
                        with_gaps=False,
                    )
                    entry["backup"] = backup_block(b)
                cell[voice] = entry
                if entry["excluded"] is None:
                    obs_rows.setdefault(cid, []).extend(
                        {"issue": issue, "voice": voice, "published": entry["published"], **row}
                        for row in observations(official_change(off), forms[voice], th)
                    )
                if res is not None:
                    raw[(cid, issue, voice)] = res
                    groups[(cid, issue, voice)] = _comparable(off)
            news, search = voice_docs["news"], voice_docs["search"]
            if news and search and forms["news"] and issue in (search.get("categories") or {}):
                inputs.update({f"news/{cid}.json", f"search/{cid}.json"})
                entry, res = pair_entry(
                    official=attention_as_fixed(search, issue, th),
                    forms=forms["news"],
                    name=None,
                    ind_id=None,
                    freq="M",
                    th=th,
                    gates_cfg=gates_cfg,
                    key=seed_key(cid, issue, "news_search", "main"),
                    with_gaps=False,
                )
                if entry["excluded"] == "no official series":
                    entry["excluded"] = "no search series"
                shown = bool(
                    news["categories"][issue]["published"]
                    and search["categories"][issue]["published"]
                )
                entry["published"] = bool(entry["excluded"] is None and shown)
                cell["news_search"] = entry
                if res is not None:
                    raw[(cid, issue, "news_search")] = res
                    # Outlets and term sets differ by city, so these are never ranked.
                    groups[(cid, issue, "news_search")] = None
            if cell:
                cities.setdefault(cid, {})[issue] = cell

    # -- false-discovery control for the correlations: every pair computed is in the family
    keys = sorted(raw)
    for k, adj in zip(keys, rules.adjust([raw[k]["p"] for k in keys]), strict=True):
        cities[k[0]][k[1]][k[2]]["p_adjusted"] = _p(adj)

    # -- gaps: one test per pair, false-discovery control across all pairs tested
    tested = [k for k in keys if raw[k].get("gaps") is not None]
    adj = dict(zip(tested, rules.adjust([raw[k]["gaps"]["p"] for k in tested]), strict=True))
    fdr = float(gap_rule(th)["fdr"])
    flagged = [k for k in tested if adj[k] is not None and adj[k] <= fdr]
    # A run is listed when its own score would have passed: the Benjamini-Hochberg cutoff.
    cutoff = fdr * len(flagged) / len(tested) if tested else 0.0
    gap_rows: dict[str, list[dict]] = {}
    test_rows: dict[str, list[dict]] = {}
    for cid, issue, pairing in (
        (c, i, v) for c, cells in cities.items() for i, cell in cells.items() for v in cell
    ):
        if pairing == "news_search":
            continue
        k = (cid, issue, pairing)
        entry = cities[cid][issue][pairing]
        g = raw[k].get("gaps") if k in raw else None
        runs: list[dict] = []
        if g is None:
            entry["gap_test"] = {
                "tested": False,
                "why_not": _why_no_gap_test(entry, raw.get(k), pairing, th),
                "forms": None,
                "p": None,
                "p_adjusted": None,
                "flagged": False,
                "draws": None,
                "runs_found": None,
            }
        else:
            entry["gap_test"] = {
                "tested": True,
                "why_not": None,
                "forms": list(g["a"]),
                "p": num(g["p"]),
                "p_adjusted": num(adj[k]),
                "flagged": k in flagged,
                "draws": g["draws"],
                "runs_found": len(g["runs"]),
            }
            runs = [
                _run_row(raw[k]["matched"], g, r, th["forms"][pairing]["primary"])
                for r in g["runs"]
            ]
        test_rows.setdefault(cid, []).append(
            {
                "issue": issue,
                "voice": pairing,
                "published": entry["published"],
                **entry["gap_test"],
                "runs": runs,
            }
        )
        if k not in flagged:
            continue
        # Of a flagged pair's runs, the ones whose own score would have passed are its gaps.
        for row in runs:
            if row["p"] <= cutoff:
                gap_rows.setdefault(cid, []).append(
                    {"issue": issue, "voice": pairing, **row, "published": entry["published"]}
                )

    # -- ranks: only among published pairs measured the same way and about as reliably
    by_group: dict[tuple, list[tuple]] = {}
    for k in keys:
        entry = cities[k[0]][k[1]][k[2]]
        rc = entry["reliability_class"]
        if not entry["published"] or groups[k] is None or rc not in ("moderate", "high"):
            continue
        by_group.setdefault((k[2], k[1], groups[k], rc), []).append(k)
    for (pairing, issue, same, rc), members in sorted(by_group.items(), key=lambda kv: str(kv[0])):
        if len(members) < 2:
            continue
        ranges = rules.rank_ranges([raw[k]["ci"] for k in members])
        for k, r in zip(members, ranges, strict=True):
            cities[k[0]][k[1]][k[2]]["rank"] = {
                **r,
                "among": {
                    "pairing": pairing,
                    "issue": issue,
                    "indicator": same[0],
                    "publisher": same[1],
                    "reliability_class": rc,
                },
            }

    alignment = {
        "contract_version": contract_version,
        "basis": "pipeline",
        "method": method_block(th, len(keys), len(tested)),
        "cities": cities,
        "city_level": city_level(cities, raw, docs, th),
        "provenance": {"basis": "pipeline", "note": NOTE, "inputs": sorted(inputs)},
    }
    out: dict[str, dict] = {"alignment.json": alignment}
    for cid in city_ids:
        used = sorted(p for p in inputs if p.split("/")[1].removesuffix(".json") == cid)
        if not any(docs.get(f"{v}/{cid}.json") for v in ATTENTION):
            continue
        rows = sorted(
            gap_rows.get(cid, []), key=lambda g: (g["issue"], g["voice"], g["start"], g["end"])
        )
        seen = [
            {
                **o,
                # Confirmed only where the gap test listed an overlapping stretch of the same pair.
                "confirmed": any(
                    g["issue"] == o["issue"] and g["voice"] == o["voice"] and _overlaps(g, o)
                    for g in rows
                ),
            }
            for o in sorted(
                obs_rows.get(cid, []), key=lambda r: (r["issue"], r["voice"], r["start"])
            )
        ]
        out[f"gaps/{cid}.json"] = {
            "contract_version": contract_version,
            "city": cid,
            "basis": "pipeline",
            "status": "final",
            "method": gaps_method(th, len(tested), len(flagged)),
            "tests": test_rows.get(cid, []),
            "gaps": rows,
            "observations": seen,
            "provenance": {"basis": "pipeline", "note": NOTE, "inputs": used},
        }
    return out


def city_level(cities: Mapping, raw: Mapping, docs: Mapping, th: Mapping) -> dict:
    """Each city's own figure per attention voice: the mean across its published pairs.

    The pairs of one city are not independent (one loud month moves every share), so the
    interval comes from surrogates that give every issue of the city the same random phases.
    """
    cfg = settings(th)
    out: dict[str, dict] = {}
    for cid in cities:
        for voice in ATTENTION:
            members = [
                (issue, cell[voice])
                for issue, cell in cities[cid].items()
                if voice in cell and cell[voice]["published"]
            ]
            if not members:
                continue
            block = {
                "published": False,
                "excluded": None,
                "issues": [i for i, _ in members],
                "n_pairs": len(members),
                "r_mean": None,
                "r_ci_low": None,
                "r_ci_high": None,
                "band": None,
                "reliability_mean": None,
            }
            out.setdefault(cid, {})[voice] = block
            if len(members) < int(th["city_level"]["min_pairs"]):
                block["excluded"] = "fewer than three published pairs"
                continue
            primary = th["forms"][voice]["primary"]
            res = core.joint_mean(
                [raw[(cid, issue, voice)]["matched"] for issue, _ in members],
                [
                    _array(docs[f"{voice}/{cid}.json"]["categories"][issue][primary])
                    for issue, _ in members
                ],
                primary,
                cfg,
                seed_key(cid, voice, "city"),
            )
            if res is None:
                block["excluded"] = "no common months"
                continue
            rel = [e["reliability"] for _, e in members if e["reliability"] is not None]
            low, high = _r4(res["ci_low"]), _r4(res["ci_high"])
            block.update(
                {
                    "published": True,
                    "r_mean": num(res["r"]),
                    "r_ci_low": low,
                    "r_ci_high": high,
                    "band": rules.band_from_interval(low, high, th["bands"]["strong"]),
                    "reliability_mean": _r4(float(np.mean(rel))) if rel else None,
                }
            )
    return out


def interval_caution(th: Mapping) -> str:
    """What the made-up series showed, in a sentence. The figures are read from the stored
    calibration results (inputs/alignment/calibration.json), never typed."""
    from . import calibrate

    s = calibrate.load()["summary"]
    ours, block = s["interval_excludes_zero"], s["block_bootstrap_excludes_zero"]
    level = float(th["interval"]["level"])
    return (
        f"Across {s['unrelated_cases']} sets of unrelated made-up series this interval wrongly "
        f"excluded zero {ours['mean']:.1%} of the time on average ({ours['min']:.1%} to "
        f"{ours['max']:.1%}), where a {level:.0%} interval should do so {1 - level:.0%} of the "
        f"time. The block bootstrap the fall study used did so {block['mean']:.1%} of the time "
        "on the same series. It is still an approximation on short series."
    )


def method_block(th: Mapping, n_pairs: int, n_gap_tests: int) -> dict:
    b = th["bands"]
    level = float(th["interval"]["level"])
    return {
        "summary": (
            "For each city, issue and attention voice: the yearly change in the official "
            "indicator, signed so that positive means worse, against the yearly change in "
            "attention over the same months. r is their correlation. A positive r means "
            "attention rose when the official figure got worse. A third pairing compares "
            "news with search directly."
        ),
        "interval": (
            f"The {level:.0%} interval comes from surrogates: the attention series is redrawn "
            "with the same persistence and noise and with its timing shuffled, and the spread "
            "of the correlation across the redraws is how far chance alone carries it. The "
            "interval is never narrower than it would be for the same number of independent "
            "points."
        ),
        "interval_caution": interval_caution(th),
        "draws": int(th["interval"]["draws"]),
        "bands": (
            f"Read off the interval. high: all of it at or above {b['strong']}. middle: all of "
            f"it above zero. low: it includes zero and lies inside minus {b['strong']} to plus "
            f"{b['strong']}, and the attention series is reliable enough "
            f"({b['min_reliability_for_low']} or more). opposite: all of it below zero. "
            "unclear: anything else. Where a second form of the attention measure exists and "
            "reads differently, the band is unclear."
        ),
        "reliability": (
            "The share of the movement in the attention series' yearly change that carries "
            "from one month to the next, as against month-to-month jitter. Noise weakens a "
            "correlation, so a weak link in a noisy series is not evidence of no link."
        ),
        "ranks": (
            "A pair has a rank only among published pairs for the same issue, measured by the "
            "same indicator from the same source, in the same reliability class, and only "
            "when its whole interval is above or below every other's."
        ),
        "city_level": (
            "A city's own figure for a voice is the mean correlation across its published "
            "pairs, with an interval that allows for the issues sharing their months. It needs "
            f"{int(th['city_level']['min_pairs'])} or more published pairs."
        ),
        "pairs_computed": n_pairs,
        "gap_tests": n_gap_tests,
        "thresholds_file": "v3/pipeline/config/thresholds.yml",
        "thresholds_sha256": rules.thresholds_sha256(),
        "thresholds_committed": str(th["committed"]),
    }


def gaps_method(th: Mapping, n_tested: int, n_flagged: int) -> dict:
    g = gap_rule(th)
    smooth = int(g.get("smooth_months", 0))
    reads = (
        f"the {smooth}-month average of the official figure moved one way over a year and the "
        f"{smooth}-month average of attention moved the other"
        if smooth
        else "the official figure moved one way and attention moved the other"
    )
    return {
        "name": "v3_gap_rule",
        "version": GAP_RULE_VERSION,
        "summary": (
            f"A gap is a run of {g['min_months']} or more months in a row in which {reads}, "
            "in both forms of the attention measure, each by at least "
            f"{g['min_size']} of its own usual yearly swing on average. A pair's gaps are "
            "listed only if unrelated series with the same rhythm rarely produce a run as "
            f"large, after holding false discoveries to {100 * g['fdr']:g}% across every pair "
            "tested. A gap describes what moved. It says nothing about why."
        ),
        "caution": (
            "An empty list means no gap could be confirmed. It does not mean the voices "
            "agree. Two unrelated slow-moving series often move apart for a year or two, so a "
            "short history cannot tell a gap from chance."
        ),
        "history": (
            "This is the second version of the rule. The first read each period as "
            "published, without the average, and was run first. It confirmed no gap. The "
            "second was committed before it was run, at half the first's false-discovery "
            "rate. On its first run a fault in the code flagged one pair wrongly. The fault "
            "was fixed with no change to the rule, and v3/docs/ALIGNMENT.md says what "
            "happened."
            if GAP_RULE_VERSION == 2
            else "This is the first version of the rule."
        ),
        "thresholds_committed": True,
        "thresholds_file": "v3/pipeline/config/thresholds.yml",
        "thresholds_sha256": rules.thresholds_sha256(),
        "min_months": int(g["min_months"]),
        "min_size": float(g["min_size"]),
        "smooth_months": smooth,
        "fdr": float(g["fdr"]),
        "pairs_tested": n_tested,
        "pairs_flagged": n_flagged,
        "observations": (
            f"Where the lines a page draws moved apart for {g['min_months']} months or more "
            f"(the {smooth}-month averages, each by at least {g['min_size']} of its own usual "
            "yearly swing), the stretch is listed under observations so a page can describe "
            "it. This is a description of the lines, not a test. Over this much history a "
            "split like this can happen by chance, and only a stretch the gap test confirmed "
            "is marked confirmed."
            if smooth
            else f"Where the lines a page draws moved apart for {g['min_months']} months or "
            "more, the stretch is listed under observations. This is a description, not a "
            "test, and a split like this can happen by chance."
        ),
    }
