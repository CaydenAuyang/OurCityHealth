"""What the Jev pilot's answers would mean at scale (DECISIONS.md, News, 2026-12-13: "Jev pilot
changes from Cayden"). Report only: nothing here reaches the site or moves a gate.

Two pipelines side by side, per pilot city:

- ``jev_alone``: every labeled article is read, and only those Jev calls mainly about the
  city build the news line;
- ``d1_then_jev``: the same among the articles rule D1 keeps.

Also: arms D (what D1 drops) and R (articles GDELT never placed in the city) as shares Jev
calls mainly about the city, whether unreadable pages differ from readable ones, the cost and
time of either pipeline on every coded city, and a range for how many cities could show news.
Counts and shares only; no article text.
"""

from __future__ import annotations

import math
import statistics
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence

from . import pilot

PIPELINES = ("jev_alone", "d1_then_jev")
# An outlet's own keep rate is used when it has at least this many answered items in the
# arm; otherwise the city's rate for that arm.
MIN_OUTLET_ITEMS = 20
MAINLY = "yes"


def about_counts(answered: Iterable[Mapping]) -> dict:
    """How many answers said mainly about the city, somewhere else, or unclear."""
    n = Counter(str(a.get("about_city")) for a in answered)
    total = sum(n.values())
    return {
        "answered": total,
        "mainly_about_city": n.get(MAINLY, 0),
        "somewhere_else": n.get("no", 0),
        "unclear": n.get("unclear", 0),
        "share_mainly_about_city": round(n.get(MAINLY, 0) / total, 6) if total else None,
    }


def keep_rates(
    items: Sequence[Mapping], answers: Mapping[str, Mapping]
) -> tuple[float | None, dict[str, float]]:
    """The share of answered ``items`` Jev calls mainly about the city, for the city and per
    outlet (outlets with at least ``MIN_OUTLET_ITEMS`` answers)."""
    got = [
        (x["outlet"], answers[x["item_id"]]["about_city"] == MAINLY)
        for x in items
        if x["item_id"] in answers
    ]
    if not got:
        return None, {}
    city = sum(k for _, k in got) / len(got)
    per: dict[str, list[bool]] = defaultdict(list)
    for o, k in got:
        per[o].append(k)
    return city, {o: sum(v) / len(v) for o, v in per.items() if len(v) >= MIN_OUTLET_ITEMS}


def kept_shares(d1_share: float, rate_kept: float | None, rate_dropped: float | None) -> dict:
    """Share of the labeled pool each pipeline keeps, among pages Jev can read."""
    out = {"d1_alone": round(d1_share, 6)}
    out["d1_then_jev"] = None if rate_kept is None else round(d1_share * rate_kept, 6)
    out["jev_alone"] = (
        None
        if rate_kept is None or rate_dropped is None
        else round(d1_share * rate_kept + (1 - d1_share) * rate_dropped, 6)
    )
    return out


def checks(
    rows: Sequence[Mapping],
    w,
    jev_mainly: Sequence[bool],
    d1_kept: Sequence[bool],
    coders: Sequence[str],
    limits: Mapping[str, float],
) -> dict:
    """``news pilot``'s first and second checks for each pipeline (and D1 alone, the old
    design), on coded rows read in full text, the coders' majority as the reference."""
    masks = {
        "jev_alone": list(jev_mainly),
        "d1_then_jev": [a and b for a, b in zip(jev_mainly, d1_kept, strict=True)],
        "d1_alone": list(d1_kept),
    }
    out = {}
    for name, kept in masks.items():
        r = pilot.evaluate(rows, w, kept, coders, **limits)
        out[name] = {
            k: r[k]
            for k in (
                "n_items",
                "n_kept",
                "share_kept",
                "share_about_kept",
                "share_about_dropped",
                "recall_about",
                "tvd",
                "max_issue_diff",
                "issues_over_limit",
                "small_categories",
                "passes_first",
                "passes_second",
            )
        }
    return out


def count_checks(
    pool: Sequence[Mapping],
    d1_keep: set[str],
    rates: Mapping[str, tuple[float | None, Mapping[str, float]]],
    readable: Mapping[str, float],
    readable_city: float,
    available: Mapping[tuple[str, str], int],
    cap: int,
    months: Sequence[str],
    since: str,
) -> dict:
    """The gate's two count measures (fewest outlets in a month, median items a month) on the
    items each pipeline would keep, projected per outlet and month: the labeled items of the
    outlet-month times the outlet's keep rate (arm C for items D1 keeps, arm D for items it
    drops) times the outlet's readable share, refilled to the cap as ``news pilot`` does.
    ``rates``: arm -> (city rate, per-outlet rates); ``available``: (outlet, month) -> items
    after today's filter."""
    from . import build as B  # noqa: PLC0415

    per: dict[tuple[str, str], list[int]] = defaultdict(lambda: [0, 0])
    for x in pool:
        per[(x["outlet"], x["month"])][0 if x["item_id"] in d1_keep else 1] += 1

    def rate(arm: str, outlet: str) -> float:
        city, by = rates[arm]
        return by.get(outlet, city or 0.0)

    out = {}
    for name in ("now", *PIPELINES):
        series = {}
        for (outlet, month), (nk, nd) in per.items():
            n0 = nk + nd
            r_read = readable.get(outlet, readable_city)
            if name == "now":
                kept = n0
            else:
                kept_k = nk * rate("C", outlet)
                kept_d = nd * rate("D", outlet) if name == "jev_alone" else 0.0
                kept = math.floor((kept_k + kept_d) * r_read + 0.5)
                kept = pilot.refill(available.get((outlet, month), n0), n0, kept, cap)
            series[(outlet, month)] = kept
        per_month = B.monthly_panel({k: {"n": v} for k, v in series.items()}, [], months)
        m = B.gate_measures(per_month, since, 0)
        out[name] = {
            "fewest_outlets_in_a_month": m["min_outlets"] or 0,
            "median_items_a_month": m["median_items"] or 0,
        }
    return out


def tvd_counts(a: Counter, b: Counter) -> float | None:
    ta, tb = sum(a.values()), sum(b.values())
    if not ta or not tb:
        return None
    keys = set(a) | set(b)
    return round(0.5 * sum(abs(a[k] / ta - b[k] / tb) for k in keys), 6)


def readability(items: Sequence[Mapping], is_readable: Mapping[str, bool]) -> dict:
    """Readable against unreadable pages among the pages asked for (robots.txt refusals
    included as unreadable), by outlet and by the headline labeler's category."""
    asked = [x for x in items if x["item_id"] in is_readable]
    r = [x for x in asked if is_readable[x["item_id"]]]
    u = [x for x in asked if not is_readable[x["item_id"]]]
    by_outlet: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for x in asked:
        by_outlet[x["outlet"]][0 if is_readable[x["item_id"]] else 1] += 1
    labeled_r = [x for x in r if x.get("category")]
    labeled_u = [x for x in u if x.get("category")]
    mix_r = Counter(pilot.mix_label(x["category"]) for x in labeled_r)
    mix_u = Counter(pilot.mix_label(x["category"]) for x in labeled_u)
    diffs = {}
    if labeled_r and labeled_u:
        for k in pilot.MIX:
            diffs[k] = round(mix_u[k] / len(labeled_u) - mix_r[k] / len(labeled_r), 6)
    return {
        "pages_asked": len(asked),
        "readable": len(r),
        "readable_share": round(len(r) / len(asked), 6) if asked else None,
        "outlet_mix_distance": tvd_counts(
            Counter(x["outlet"] for x in r), Counter(x["outlet"] for x in u)
        ),
        "topic_mix_distance": tvd_counts(mix_r, mix_u),
        "topic_diff_unreadable_minus_readable": diffs,
        "outlets_reading_nothing": sorted(
            o for o, (nr, nu) in by_outlet.items() if nr == 0 and nu >= 10
        ),
        "readable_share_by_outlet": {
            o: round(nr / (nr + nu), 4) for o, (nr, nu) in sorted(by_outlet.items())
        },
    }


def scale(
    pools: Mapping[str, Mapping[str, int]],
    *,
    pages_per_hour: float,
    readable_share: float,
    tokens_per_answer: float,
    price_per_mtok: float,
) -> dict:
    """Fetch days and Jev dollars to run each pipeline once on every coded city's labeled
    pool. ``pools``: city -> {"all": labeled items, "d1": items D1 keeps}."""
    out = {}
    for name, key in (("jev_alone", "all"), ("d1_then_jev", "d1")):
        pages = sum(p[key] for p in pools.values())
        answered = pages * readable_share
        out[name] = {
            "cities": len(pools),
            "pages_to_fetch": int(pages),
            "fetch_days": round(pages / pages_per_hour / 24, 2) if pages_per_hour else None,
            "pages_readable": int(answered),
            "jev_usd": round(answered * tokens_per_answer / 1e6 * price_per_mtok, 2),
        }
    return out


def city_range(
    counts: Mapping[str, Mapping[str, str]],
    coded: Iterable[str],
    keep_shares: Sequence[float],
    pilot_pass_share: float | None,
    three_voice_cap: set[str],
    *,
    min_outlets: int,
    min_median: int,
) -> dict:
    """A range for how many coded cities could show news under a pipeline whose kept share of
    the labeled pool falls within ``keep_shares`` (the pilot cities' spread). The count checks
    are approximated from today's figures: the median scales with the kept share and the
    fewest outlets in a month is taken as unchanged (an outlet-month keeps at least one item
    in all but the thinnest months). The low end also applies the share of pilot cities that
    passed the pilot's own line. All three voices is capped by the cities with both official
    and search figures."""
    coded = sorted(set(coded))
    if not keep_shares:
        return {}

    def passing(share: float) -> list[str]:
        out = []
        for c in coded:
            row = counts.get(c)
            if not row:
                continue
            o = float(row["outlets_min_now"])
            m = float(row["median_items_now"]) * share
            if o >= min_outlets and m >= min_median:
                out.append(c)
        return out

    lo_share, mid_share, hi_share = (
        min(keep_shares),
        statistics.median(keep_shares),
        max(keep_shares),
    )
    hi = passing(hi_share)
    mid = passing(mid_share)
    lo = passing(lo_share)
    factor = pilot_pass_share if pilot_pass_share is not None else 1.0
    return {
        "coded_cities": len(coded),
        "kept_share_low_mid_high": [round(lo_share, 4), round(mid_share, 4), round(hi_share, 4)],
        "count_checks_pass_at_low_mid_high": [len(lo), len(mid), len(hi)],
        "pilot_pass_share": factor,
        "news_cities_range": [int(len(lo) * factor), len(hi)],
        "three_voice_cap": len(three_voice_cap),
        "three_voice_cap_coded": len(three_voice_cap & set(coded)),
        "three_voices_range": [
            int(len(set(lo) & three_voice_cap) * factor),
            len(set(hi) & three_voice_cap),
        ],
    }
