"""The lead-lag test and the same-month angle on real cities.

Run with ``python -m och_pipeline.explore.real_leadlag --search-dir DIR`` where DIR holds the
search files for cities beyond the three in v3/data (built from the raw pulls on branch
``claude/search-pulls`` with ``och_pipeline.search.build.build_all``; see
v3/docs/explore/lead-lag.md for the commit). It writes v3/docs/explore/lead-lag-results.json.

The families, the rule for "convincing" and the made-up-series results were written down in
v3/docs/explore/lead-lag.md and committed before this was first run.
"""

from __future__ import annotations

import hashlib
import json
import os
import pickle
import sys
import zlib
from pathlib import Path

import numpy as np

from ..alignment import build as AB
from ..alignment import core, rules
from ..periods import month_index, month_text
from . import leadlag as L

V3 = Path(__file__).resolve().parents[4]
DATA = V3 / "data"
OUT = V3 / "docs" / "explore" / "lead-lag-results.json"
PANDEMIC = (month_index("2020-03"), month_index("2021-06"))
DRAWS = 4000
MIN_POOL = 5
ISSUES = (
    "safety",
    "economy",
    "housing",
    "transport",
    "environment",
    "health",
    "education",
    "cost_of_living",
)


def _load(path: Path) -> dict:
    return json.loads(path.read_text())


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _series(doc: dict, issue: str, first: int, m: int) -> np.ndarray | None:
    """A file's monthly share for an issue on the grid, as yearly changes."""
    cat = (doc.get("categories") or {}).get(issue)
    if not cat or not cat.get("published") or cat.get("share") is None:
        return None
    x = np.full(m, np.nan)
    f0 = month_index(doc["months"][0])
    v = AB._array(cat["share"])
    for j, val in enumerate(v):
        g = f0 + j - first
        if 0 <= g < m:
            x[g] = val
    if np.sum(~np.isnan(x)) < 36:
        return None
    return core.yearly_change(x)


def _fixed(ind: dict, first: int, m: int):
    off = AB.official_change(ind)
    if off is None:
        return None
    fixed = np.full(m, np.nan)
    pos = off.ends - first
    ok = (pos >= 0) & (pos < m)
    fixed[pos[ok]] = off.change[ok]
    if np.sum(~np.isnan(fixed)) < 8:
        return None
    return fixed, off.step, off.window


def search_docs(search_dir: Path | None) -> tuple[dict, dict]:
    docs, src = {}, {}
    for p in sorted((DATA / "search").glob("*.json")):
        docs[p.stem] = _load(p)
        src[p.stem] = {"file": f"v3/data/search/{p.name}", "sha256": _sha(p)}
    if search_dir:
        for p in sorted(Path(search_dir).glob("*.json")):
            if p.stem in docs:
                continue
            docs[p.stem] = _load(p)
            src[p.stem] = {"file": f"staged/search/{p.name}", "sha256": _sha(p)}
    return docs, src


def pairs_search_official(sdocs: dict, first: int, m: int) -> list[L.Pair]:
    out = []
    for city, doc in sorted(sdocs.items()):
        if not doc.get("published"):
            continue
        for issue in ISSUES:
            f = DATA / "official" / city / f"{issue}.json"
            if not f.exists():
                continue
            ind = _load(f)
            if not ind.get("published"):
                continue
            att = _series(doc, issue, first, m)
            fx = _fixed(ind, first, m)
            if att is None or fx is None:
                continue
            fixed, step, window = fx
            out.append(
                L.Pair(
                    key=(city, issue, "search"),
                    fixed=fixed,
                    att_change=att,
                    step=step,
                    window=window,
                    meta={
                        "indicator": ind["indicator"]["short_title"],
                        "series": ind["indicator"]["id"],
                        "freq": ind["indicator"]["frequency"],
                    },
                )
            )
    return out


def pairs_news(first: int, m: int, published_only: bool = True) -> tuple[list, list]:
    """News against official (monthly), and news against search (monthly)."""
    off, ns = [], []
    for p in sorted((DATA / "news").glob("*.json")):
        nd = _load(p)
        if published_only and not nd.get("published"):
            continue
        city = p.stem
        sd = _load(DATA / "search" / f"{city}.json")
        for issue in (*ISSUES, "governance"):
            cat = nd["categories"].get(issue)
            if not cat or (published_only and not cat.get("published")):
                continue
            if not published_only:
                cat = {**cat, "published": True}
                nd = {**nd, "categories": {**nd["categories"], issue: cat}}
            att = _series(nd, issue, first, m)
            if att is None:
                continue
            f = DATA / "official" / city / f"{issue}.json"
            if f.exists():
                ind = _load(f)
                fx = _fixed(ind, first, m) if ind.get("published") else None
                if fx is not None and fx[1] == 1:
                    off.append(
                        L.Pair(
                            key=(city, issue, "news"),
                            fixed=fx[0],
                            att_change=att,
                            step=1,
                            window=fx[2],
                            meta={"indicator": ind["indicator"]["short_title"]},
                        )
                    )
            sch = _series(sd, issue, first, m)
            if sch is not None and sd.get("published"):
                ns.append(
                    L.Pair(
                        key=(city, issue, "news_search"),
                        fixed=sch,
                        att_change=att,
                        step=1,
                        window=1,
                        meta={"indicator": "search share"},
                    )
                )
    return off, ns


def half_of(city: str) -> int:
    return zlib.crc32(city.encode()) % 2


def _summ(res: dict, members: np.ndarray, stat: str) -> dict:
    return L.pooled(res, members, stat)


def _mean_profile(res: dict, members, step_months: int) -> dict:
    profs = [
        res["observed"]["profile"][i]
        for i in members
        if res["observed"]["profile"][i] is not None and not np.isnan(res["observed"]["lead"][i])
    ]
    if not profs:
        return {}
    # Only pairs with the group's usual lags (the one quarterly pair sits with the yearly ones).
    usual = max({len(p) for p in profs}, key=[len(p) for p in profs].count)
    profs = [p for p in profs if len(p) == usual]
    # Sign each pair by its own relation, so a negative relation does not cancel a positive.
    signed = [p * (1 if np.nanmean(p) >= 0 else -1) for p in profs]
    z = np.tanh(np.nanmean(np.arctanh(np.clip(np.array(signed), -0.999, 0.999)), axis=0))
    k = (len(z) - 1) // 2
    lags = [int(j * step_months) for j in range(-k, k + 1)]
    return {
        "lag_months": lags,
        "mean_r": [round(float(x), 4) for x in z],
        "peak_lag_months": lags[int(np.argmax(z))],
    }


def run(search_dir: Path | None) -> dict:
    sdocs, src = search_docs(search_dir)
    first_s, last_s = month_index("2004-01"), month_index("2026-10")
    ms = last_s - first_s + 1
    sp = pairs_search_official(sdocs, first_s, ms)
    sp_m = [p for p in sp if p.step == 1]
    sp_y = [p for p in sp if p.step != 1]
    first_n = month_index("2020-01")
    mn = last_s - first_n + 1
    news_off, news_search = pairs_news(first_n, mn, True)
    news_off_all, news_search_all = pairs_news(first_n, mn, False)

    groups = {
        "search_official_monthly": (sp_m, first_s),
        "search_official_yearly": (sp_y, first_s),
        "news_official": (news_off, first_n),
        "news_search": (news_search, first_n),
        "news_official_gate_failed_included": (news_off_all, first_n),
        "news_search_gate_failed_included": (news_search_all, first_n),
    }
    results, results_drop = {}, {}
    cache = Path(os.environ["OCH_EXPLORE_CACHE"]) if os.environ.get("OCH_EXPLORE_CACHE") else None
    if cache and cache.exists():
        results, results_drop = pickle.loads(cache.read_bytes())
    for gi, (name, (pairs, first)) in enumerate(groups.items()):
        if name in results:
            continue
        if not pairs:
            continue
        opt = L.Options(draws=DRAWS, seed=20261209 + gi)
        print(name, len(pairs), flush=True)
        results[name] = L.run_group(pairs, first, opt)
        if name.startswith("search_official"):
            results_drop[name] = L.run_group(
                pairs, first, L.Options(draws=DRAWS, seed=20261309 + gi, drop=PANDEMIC)
            )

    if cache:
        cache.write_bytes(pickle.dumps((results, results_drop)))

    # ---- the primary family (Benjamini-Hochberg at 5% across all of it)
    family = []

    def add(test_id, angle, group, members, label, stat, min_n=MIN_POOL):
        res = results[group]
        s = _summ(res, np.asarray(members), stat)
        if s["n"] < min_n:
            return
        family.append(
            {
                "id": test_id,
                "angle": angle,
                "group": group,
                "label": label,
                "members": [list(res["keys"][i]) for i in members],
                **s,
            }
        )

    for group, step_label in (
        ("search_official_monthly", "monthly"),
        ("search_official_yearly", "yearly or quarterly"),
    ):
        if group not in results:
            continue
        keys = results[group]["keys"]
        add(
            f"lead:{group}:all",
            "lead",
            group,
            list(range(len(keys))),
            f"Search before official, all {step_label} pairs",
            "lead",
        )
        for issue in ISSUES:
            mem = [i for i, k in enumerate(keys) if k[1] == issue]
            if len(mem) >= MIN_POOL:
                add(
                    f"lead:{group}:{issue}",
                    "lead",
                    group,
                    mem,
                    f"Search before official, {issue}, {step_label}",
                    "lead",
                )
                add(
                    f"level:{group}:{issue}",
                    "same_month",
                    group,
                    mem,
                    f"Search moves with official in the same period, {issue}, {step_label}",
                    "level",
                )
    for group, label in (
        ("news_official", "News before official"),
        ("news_search", "News before search"),
    ):
        if group in results:
            add(
                f"lead:{group}:all",
                "lead",
                group,
                list(range(len(results[group]["keys"]))),
                label + " (published news only)",
                "lead",
                min_n=1,
            )

    adj = rules.adjust([t["p"] for t in family])
    for t, a in zip(family, adj, strict=True):
        t["p_adjusted"] = a
        t["passes_family"] = a is not None and a < 0.05

    # ---- robustness for every test that passes: without spring 2020 to mid 2021, and in each
    # half of the cities.
    for t in family:
        if not t["passes_family"]:
            continue
        res = results[t["group"]]
        idx = [i for i, k in enumerate(res["keys"]) if list(k) in t["members"]]
        stat = "lead" if t["angle"] == "lead" else "level"
        rob = {}
        if t["group"] in results_drop:
            rob["without_pandemic"] = _summ(results_drop[t["group"]], np.asarray(idx), stat)
        for h in (0, 1):
            mem = [i for i in idx if half_of(res["keys"][i][0]) == h]
            rob[f"half_{h}"] = _summ(res, np.asarray(mem), stat) if mem else {"n": 0}
        sign = np.sign(t["mean"])

        def holds(r, bar, sign=sign):
            return (
                r.get("n", 0) > 0
                and r.get("mean") is not None
                and np.sign(r["mean"]) == sign
                and r["p"] < bar
            )

        rob["convincing"] = (
            bool(
                holds(rob.get("without_pandemic", {"n": 0}), 0.05)
                and holds(rob["half_0"], 0.10)
                and holds(rob["half_1"], 0.10)
            )
            if "without_pandemic" in rob
            else False
        )
        t["robustness"] = rob

    # ---- after the run (decided after seeing the results, so it carries no weight): every
    # lead that passed, with spring 2020 to the end of 2023 left out, which also removes the
    # 2021 to 2023 rise in prices.
    after = (month_index("2020-03"), month_index("2023-12"))
    for t in family:
        if not (t["passes_family"] and t["angle"] == "lead"):
            continue
        if not t["group"].startswith("search_official"):
            continue
        pairs = groups[t["group"]][0]
        sub = [p for p in pairs if list(p.key) in t["members"]]
        r = L.run_group(sub, groups[t["group"]][1], L.Options(draws=DRAWS, seed=777, drop=after))
        t["after_run_without_2020_to_2023"] = _summ(r, np.arange(len(sub)), "lead")

    # ---- per pair, for the record (its own family, Benjamini-Hochberg at 5%)
    per_pair = []
    for group, res in results.items():
        if "gate_failed" in group:
            continue
        for i, key in enumerate(res["keys"]):
            obs = res["observed"]["lead"][i]
            if np.isnan(obs):
                continue
            prof = res["observed"]["profile"][i]
            k = (len(prof) - 1) // 2
            step = groups[group][0][i].step
            per_pair.append(
                {
                    "group": group,
                    "city": key[0],
                    "issue": key[1],
                    "indicator": groups[group][0][i].meta.get("indicator"),
                    "lead_score": round(float(obs), 4),
                    "p_lead": L.two_sided_p(obs, res["null"]["lead"][:, i]),
                    "r_same_period": round(float(res["observed"]["level"][i]), 4),
                    "p_same_period": L.two_sided_p(
                        res["observed"]["level"][i], res["null"]["level"][:, i]
                    ),
                    "peak_lag_months": int((int(np.nanargmax(np.abs(prof))) - k) * step),
                    "periods_per_lag": int(res["observed"]["counts"][i][k]),
                }
            )
    adj = rules.adjust([r["p_lead"] for r in per_pair])
    for r, a in zip(per_pair, adj, strict=True):
        r["p_lead_adjusted"] = a
    adj = rules.adjust([r["p_same_period"] for r in per_pair])
    for r, a in zip(per_pair, adj, strict=True):
        r["p_same_period_adjusted"] = a

    descriptive = {}
    for group, res in results.items():
        step = 1 if "monthly" in group or "news" in group else 12
        descriptive[group] = {
            "pairs": len(res["keys"]),
            "pooled_lead": _summ(res, np.arange(len(res["keys"])), "lead"),
            "pooled_same_period": _summ(res, np.arange(len(res["keys"])), "level"),
            "mean_profile": _mean_profile(res, range(len(res["keys"])), step),
        }
        if group in results_drop:
            rd = results_drop[group]
            descriptive[group]["pooled_lead_without_pandemic"] = _summ(
                rd, np.arange(len(rd["keys"])), "lead"
            )
    return {
        "what": "Lead-lag and same-period angles, exploratory (v3/docs/explore/lead-lag.md).",
        "draws": DRAWS,
        "search_grid": [month_text(first_s), month_text(last_s)],
        "news_grid": [month_text(first_n), month_text(last_s)],
        "pandemic_months_removed_in_check": [month_text(PANDEMIC[0]), month_text(PANDEMIC[1])],
        "family": family,
        "per_pair": per_pair,
        "descriptive": descriptive,
        "search_sources": src,
    }


def _clean(o):
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, list | tuple):
        return [_clean(v) for v in o]
    if isinstance(o, float | np.floating):
        return None if np.isnan(o) else round(float(o), 6)
    if isinstance(o, np.integer):
        return int(o)
    return o


def main() -> int:
    args = sys.argv[1:]
    sd = Path(args[args.index("--search-dir") + 1]) if "--search-dir" in args else None
    res = _clean(run(sd))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, indent=1) + "\n")
    for t in res["family"]:
        print(t["id"], t["n"], t["mean"], t["p"], t["p_adjusted"], t["passes_family"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
