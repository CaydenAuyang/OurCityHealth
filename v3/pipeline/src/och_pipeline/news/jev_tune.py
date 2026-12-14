"""Tuning how Jev is asked, before any panel spend (DECISIONS.md, "Jev tuning (2026-12-14)").

Report only. Pure functions; the steps that read files and call the model are in
``run_jev_tune.py``.

Labels are cut to what the site uses: the nine published issues, ``other_civic`` (culture,
technology and community, dropped from the site on 2026-12-07) and ``not_civic``.
"""

from __future__ import annotations

import math
import random
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence

from . import validation

ISSUES = (
    "safety",
    "economy",
    "housing",
    "transport",
    "environment",
    "health",
    "education",
    "cost_of_living",
    "governance",
)
OTHER_CIVIC = "other_civic"
NOT_CIVIC = "not_civic"
CUT_LABELS = (*ISSUES, OTHER_CIVIC, NOT_CIVIC)
DROPPED = ("culture", "technology", "community")
# The four boundaries step 2 writes rules for, and so the focus of the reading in step 1.
FOCUS = ("economy", "cost_of_living", "governance", "housing")
CONFIDENT = 0.8
CODERS = ("coder_a", "coder_b", "coder_c")


def cut(label: str | None) -> str | None:
    """A 13-label codebook answer as the site's labels. Unknown labels are refused, so a
    typo cannot become a silent disagreement."""
    if label is None:
        return None
    if label in DROPPED:
        return OTHER_CIVIC
    if label in CUT_LABELS:
        return label
    raise ValueError(f"unknown category {label!r}")


def reference(item: Mapping, coders: Sequence[str] = CODERS) -> str | None:
    """The coders' majority on the cut labels (two of three), else None. The labels are cut
    first, so a culture, a technology and a not_civic answer have no majority, while a
    culture and a community answer agree on ``other_civic``."""
    return validation.majority([cut(item.get(f"{c}_category")) for c in coders])


def rows(items: Iterable[Mapping], answers: Mapping[str, Mapping]) -> tuple[list[dict], int]:
    """(rows with a reference and an answer, items answered with no reference). Each row
    carries ``ref`` and ``jev`` on the cut labels and Jev's top probability."""
    out, no_ref = [], 0
    for it in items:
        a = answers.get(it["item_id"])
        if not a:
            continue
        ref = reference(it)
        if ref is None:
            no_ref += 1
            continue
        conf = a.get("category_confidence")
        out.append(
            {
                "item_id": it["item_id"],
                "city": it["city"],
                "lang_group": it.get("lang_group") or it.get("lang") or "?",
                "ref": ref,
                "ref13": validation.majority([it.get(f"{c}_category") for c in CODERS]),
                "jev": cut(a["category"]),
                "jev13": a["category"],
                "confidence": None if conf is None else float(conf),
            }
        )
    return out, no_ref


def confusion(rs: Sequence[Mapping], top: int = 5) -> dict:
    """Disagreement pairs (coders' majority, Jev), counted, by language group and over all."""

    def block(sub: Sequence[Mapping]) -> dict:
        pairs = Counter((r["ref"], r["jev"]) for r in sub if r["ref"] != r["jev"])
        n_dis = sum(pairs.values())
        return {
            "items": len(sub),
            "agreement": round(1 - n_dis / len(sub), 4) if sub else None,
            "disagreements": n_dis,
            "top_pairs": [
                {
                    "coders": a,
                    "jev": b,
                    "items": n,
                    "share_of_disagreements": round(n / n_dis, 4),
                }
                for (a, b), n in pairs.most_common(top)
            ],
        }

    groups = defaultdict(list)
    for r in rs:
        groups[r["lang_group"]].append(r)
    return {
        "all": block(rs),
        "by_language_group": {g: block(sub) for g, sub in sorted(groups.items())},
    }


def confidence_split(rs: Sequence[Mapping], threshold: float = CONFIDENT) -> dict:
    """Agreement with the coders' majority at or above Jev's top probability ``threshold``
    and below it. An answer with no probability is counted apart."""
    hi = [r for r in rs if r["confidence"] is not None and r["confidence"] >= threshold]
    lo = [r for r in rs if r["confidence"] is not None and r["confidence"] < threshold]

    def agree(sub, key="jev", ref="ref"):
        return round(sum(r[key] == r[ref] for r in sub) / len(sub), 4) if sub else None

    n = len(hi) + len(lo)
    return {
        "threshold": threshold,
        "items": n,
        "no_probability": len(rs) - n,
        "share_at_or_above": round(len(hi) / n, 4) if n else None,
        "agreement_at_or_above": agree(hi),
        "agreement_below": agree(lo),
    }


def draw_disagreements(
    rs: Sequence[Mapping],
    *,
    seed: int,
    n_focus: int = 40,
    n_rest: int = 10,
    focus: Sequence[str] = FOCUS,
) -> list[dict]:
    """The reading sample: ``n_focus`` disagreements where either side is a focus label and
    ``n_rest`` from the others, each drawn with a seeded shuffle of rows in item-id order (the
    draw does not depend on file order). If one part has too few, it gives all it has."""
    dis = sorted((r for r in rs if r["ref"] != r["jev"]), key=lambda r: r["item_id"])
    f = [r for r in dis if r["ref"] in focus or r["jev"] in focus]
    o = [r for r in dis if not (r["ref"] in focus or r["jev"] in focus)]
    rng = random.Random(seed)
    rng.shuffle(f)
    rng.shuffle(o)
    return [{**r, "part": "focus"} for r in f[:n_focus]] + [
        {**r, "part": "rest"} for r in o[:n_rest]
    ]


VERDICTS = ("jev right", "coders right", "both defensible")


def reading_summary(verdicts: Sequence[Mapping]) -> dict:
    """Counts of the read verdicts, over all and by pair. Each row has ``verdict`` (one of
    ``VERDICTS``), ``coders``, ``jev`` and ``full_text_differs`` (true or false)."""
    bad = [v.get("verdict") for v in verdicts if v.get("verdict") not in VERDICTS]
    if bad:
        raise ValueError(f"verdicts must be one of {VERDICTS}, not {sorted(set(map(str, bad)))}")
    by_pair = defaultdict(Counter)
    for v in verdicts:
        by_pair[f"{v['coders']} -> {v['jev']}"][v["verdict"]] += 1
    return {
        "items": len(verdicts),
        "verdicts": dict(Counter(v["verdict"] for v in verdicts)),
        "full_text_shows_another_main_problem": sum(
            bool(v.get("full_text_differs")) for v in verdicts
        ),
        "by_pair": {
            k: dict(c) for k, c in sorted(by_pair.items(), key=lambda kv: -sum(kv[1].values()))
        },
    }


def reading_check(verdicts: Sequence[Mapping], runs: Mapping[str, Mapping[str, Mapping]]) -> dict:
    """For each run, how many of the read items get the label the reading judged right
    (DECISIONS.md, Jev tuning, "Round 2 rule"): the coders' majority where the coders were
    right, the pilot's label (``jev``, arm B) where Jev was right, either where both were
    defensible. Labels are cut. An item a run did not answer counts as not right."""
    reading_summary(verdicts)  # the same checks on the verdicts
    out = {}
    for name, ans in runs.items():
        right = Counter()
        for v in verdicts:
            a = ans.get(v["item_id"])
            got = cut(a["category"]) if a else None
            ok = {
                "coders right": {v["coders"]},
                "jev right": {v["jev"]},
                "both defensible": {v["coders"], v["jev"]},
            }[v["verdict"]]
            right[v["verdict"]] += got in ok
            right["unanswered"] += a is None
        out[name] = {
            "items": len(verdicts),
            "right": sum(right[k] for k in VERDICTS),
            "by_verdict": {k: right[k] for k in VERDICTS},
            "unanswered": right["unanswered"],
        }
    return out


_TOKEN = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af\uf900-\ufaff]|\S+|\s+")
_CJK = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af\uf900-\ufaff]")


def first_words(text: str, words: int) -> str:
    """The start of ``text`` up to ``words`` words, counted as the fetcher counts them (two
    CJK characters count as one word)."""
    if words <= 0:
        return ""
    out, have = [], 0.0
    for tok in _TOKEN.findall(text or ""):
        step = 0.5 if _CJK.fullmatch(tok) else (0 if tok.isspace() else 1)
        if have + step > words:
            break
        out.append(tok)
        have += step
    return "".join(out).strip()


# -- the tuned question set (step 2) ------------------------------------------------------------
def check_tuned_options(options: Mapping[str, Mapping]) -> dict[str, str]:
    """label -> option name, after checking the set: every cut label once, every option with
    a name, what it covers and what it is not for, and no two names alike."""
    if set(options) != set(CUT_LABELS):
        raise ValueError(f"jev_tuning.options must name exactly {list(CUT_LABELS)}")
    names = {}
    for label in CUT_LABELS:
        o = options[label]
        for k in ("name", "covers", "not_for"):
            if not isinstance(o.get(k), str) or not o[k].strip():
                raise ValueError(f"jev_tuning.options.{label}.{k} must be a non-empty string")
        names[label] = o["name"].strip()
    if len(set(names.values())) != len(names):
        raise ValueError("two tuned options share a name")
    return names


def tuned_questions(
    pilot_questions: Mapping, options: Mapping[str, Mapping], rules: Sequence[str], data_rule: str
) -> dict:
    """The pilot's three questions with the category question replaced by the tuned set. The
    tone and about-city questions are the pilot's own objects, so their wording cannot drift."""
    names = check_tuned_options(options)
    if not rules or not all(isinstance(r, str) and r.strip() for r in rules):
        raise ValueError("jev_tuning.rules must be a list of non-empty strings")
    crit = {
        names[label]: {"covers": options[label]["covers"], "not_for": options[label]["not_for"]}
        for label in CUT_LABELS
    }
    return {
        "category": {
            "type": "choice",
            "instructions": {
                "question": "Which problem does the article in `text` mainly describe?",
                "rules": [*rules, data_rule],
            },
            "criteria": crit,
        },
        "tone": pilot_questions["tone"],
        "about_city": pilot_questions["about_city"],
    }


# -- step 3: comparing runs against the coders ------------------------------------------------
def compare_rows(
    items: Iterable[Mapping],
    runs: Mapping[str, Mapping[str, Mapping]],
    leave_out: set[str] = frozenset(),
) -> tuple[list[dict], dict]:
    """Rows for the items answered in every run, with a coders' majority, not left out.
    Each row: the item's fields, ``ref`` (cut), ``about_ref`` and for each run
    ``{run}`` (cut label), ``{run}_p`` (top probability) and ``{run}_about``. The counts say
    what was dropped and why."""
    out = []
    counts = Counter()
    for it in items:
        i = it["item_id"]
        if i in leave_out:
            counts["left_out_read_in_step_1"] += 1
            continue
        got = {name: ans.get(i) for name, ans in runs.items()}
        if not all(got.values()):
            counts["not_answered_in_every_run"] += 1
            continue
        ref = reference(it)
        if ref is None:
            counts["no_coders_majority"] += 1
            continue
        row = {
            **it,
            "ref": ref,
            "about_ref": validation.majority([it.get(f"{c}_about_city") for c in CODERS]),
        }
        for name, a in got.items():
            row[name] = cut(a["category"])
            p = a.get("category_confidence")
            row[f"{name}_p"] = None if p is None else float(p)
            row[f"{name}_about"] = a.get("about_city")
        out.append(row)
    counts["compared"] = len(out)
    return out, dict(counts)


def issue_table(rs: Sequence[Mapping], runs: Sequence[str]) -> dict:
    """Per run: overall agreement on the cut labels, and per published issue the
    one-against-the-rest kappa over every compared item (unweighted), with the counts."""
    from ..agreement import category_kappa  # noqa: PLC0415

    ref = [r["ref"] for r in rs]
    out = {}
    for name in runs:
        got = [r[name] for r in rs]
        per = {}
        for k in ISSUES:
            n_ref, n_got = ref.count(k), got.count(k)
            kap = category_kappa(got, ref, None, k) if (n_ref or n_got) else float("nan")
            per[k] = {
                "kappa": None if math.isnan(kap) else round(float(kap), 4),
                "coders": n_ref,
                "jev": n_got,
            }
        out[name] = {
            "items": len(rs),
            "agreement": round(sum(a == b for a, b in zip(got, ref, strict=True)) / len(rs), 4)
            if rs
            else None,
            "issues": per,
        }
    return out


def confidence_by_run(
    rs: Sequence[Mapping], runs: Sequence[str], threshold: float = CONFIDENT
) -> dict:
    return {
        name: confidence_split(
            [{"ref": r["ref"], "jev": r[name], "confidence": r[f"{name}_p"]} for r in rs], threshold
        )
        for name in runs
    }


def group_figures(
    rs: Sequence[Mapping],
    runs: Sequence[str],
    *,
    pool_category_counts: Mapping[str, int],
    pool_outlet_counts: Mapping[str, int],
    min_kappa: float,
    min_reference: int = 10,
) -> dict:
    """One city and language group. Weights rake the rows to the labeled pool by the label
    each item was drawn under (``category``) and by outlet, as the pilot report does. For
    each run: weighted kappa per published issue, whether every issue with at least
    ``min_reference`` reference items reaches ``min_kappa``, and the about-city agreement
    against the coders' pairwise agreement."""
    from ..agreement import category_kappa, rake_weights  # noqa: PLC0415

    if not rs:
        return {
            "items": 0,
            **{name: {"passes_kappa": False, "passes_with_about": False} for name in runs},
        }
    w = rake_weights(
        [r["category"] for r in rs],
        pool_category_counts,
        [r["outlet"] for r in rs],
        pool_outlet_counts,
    )
    ref = [r["ref"] for r in rs]
    pairs = []
    for r in rs:
        ab = [r.get(f"{c}_about_city") for c in CODERS]
        pairs += [
            ab[i] == ab[j]
            for i in range(3)
            for j in range(i + 1, 3)
            if ab[i] is not None and ab[j] is not None
        ]
    pairwise = sum(pairs) / len(pairs) if pairs else None
    out: dict = {
        "items": len(rs),
        "about_city_coders_pairwise": None if pairwise is None else round(pairwise, 4),
    }
    for name in runs:
        got = [r[name] for r in rs]
        per, ok = {}, True
        judged = 0
        for k in ISSUES:
            n_ref = ref.count(k)
            if n_ref < min_reference:
                continue
            judged += 1
            kap = category_kappa(got, ref, w, k)
            kap = None if math.isnan(kap) else round(float(kap), 4)
            per[k] = {"kappa": kap, "coders": n_ref}
            ok = ok and kap is not None and kap >= min_kappa
        agree = [r[f"{name}_about"] == r["about_ref"] for r in rs if r["about_ref"] is not None]
        about = sum(agree) / len(agree) if agree else None
        passes_kappa = ok and judged > 0
        out[name] = {
            "issues_judged": per,
            "passes_kappa": passes_kappa,
            "about_city_agreement": None if about is None else round(about, 4),
            "passes_with_about": passes_kappa
            and about is not None
            and pairwise is not None
            and about >= pairwise,
        }
    return out


def best_run(
    cities: Mapping[str, Mapping],
    table: Mapping[str, Mapping],
    runs: Sequence[str],
    cheaper_last: Sequence[str],
) -> str:
    """Most cities passing on kappa alone; then the higher overall agreement; then the run
    listed later in ``cheaper_last`` (the cheaper one)."""

    def key(name):
        n = sum(bool(c[name]["passes_kappa"]) for c in cities.values())
        order = list(cheaper_last).index(name) if name in cheaper_last else -1
        return (n, table[name]["agreement"] or 0, order)

    return max(runs, key=key)


# -- step 4: pricing a check with active sampling ----------------------------------------------
BANDS = (0.5, 0.7, 0.8, 0.9)  # top-probability band edges: [0,.5) [.5,.7) [.7,.8) [.8,.9) [.9,1]
UNIFORM_SHARE = 0.2


def band(p: float | None) -> int:
    """The top-probability band of an answer (an answer with no probability is the lowest)."""
    if p is None:
        return 0
    return sum(p >= e for e in BANDS)


def band_error_rates(rs: Sequence[Mapping], run: str) -> list[float]:
    """Jev's chance of disagreeing with the reference in each band. A band with no items
    takes the overall rate."""
    n = [0] * (len(BANDS) + 1)
    wrong = [0] * (len(BANDS) + 1)
    for r in rs:
        b = band(r[f"{run}_p"])
        n[b] += 1
        wrong[b] += r[run] != r["ref"]
    overall = sum(wrong) / sum(n) if sum(n) else 0.0
    return [wrong[i] / n[i] if n[i] else overall for i in range(len(n))]


def density(
    scores: Sequence[float], weights: Sequence[float], uniform_share: float = UNIFORM_SHARE
) -> list[float]:
    """Each item's chance of being drawn relative to a random draw: (1 - u) x s_i / mean(s) +
    u, the mean taken with ``weights``. A group has thousands of items and draws a few
    hundred, so chances are far from 1 and no cap is needed (DECISIONS.md, step 4 rule)."""
    tw = sum(weights)
    mean_s = sum(w * s for w, s in zip(weights, scores, strict=True)) / tw if tw else 0.0
    return [(1 - uniform_share) * (s / mean_s if mean_s else 1.0) + uniform_share for s in scores]


def active_size(
    rs: Sequence[Mapping],
    run: str,
    rates: Sequence[float],
    weights: Sequence[float],
    *,
    random_n: int,
    issues: Sequence[str] = ISSUES,
) -> dict:
    """For one group: the expected sample size at which every published issue's corrected
    share is as tight as with ``random_n`` items drawn at random. With drawing density q_i,
    the variance of the correction is E[e^2 / q] / n against E[e^2] / n for a random draw, e
    being the reference's indicator minus Jev's. The rows, raked to the pool by ``weights``,
    stand in for the group's items, and their reference for the panel's."""
    if not rs:
        return {"items": 0, "active_n": None}
    s = [math.sqrt(rates[band(r[f"{run}_p"])]) for r in rs]
    q = density(s, weights)
    tw = sum(weights)
    per = {}
    for k in issues:
        e2 = [(float(r["ref"] == k) - float(r[run] == k)) ** 2 for r in rs]
        plain = sum(w * x for w, x in zip(weights, e2, strict=True)) / tw
        if plain == 0:
            continue
        active = sum(w * x / qi for w, x, qi in zip(weights, e2, q, strict=True)) / tw
        per[k] = round(active / plain, 4)
    ratio = max(per.values()) if per else 1.0
    split = [len({r.get(f"{c}_category") for c in CODERS}) > 1 for r in rs]
    base = sum(w for w, x in zip(weights, split, strict=True) if x) / tw
    drawn = sum(w * qi for w, qi, x in zip(weights, q, split, strict=True) if x) / tw
    return {
        "items": len(rs),
        "variance_ratio_by_issue": per,
        "worst_issue": max(per, key=per.get) if per else None,
        "active_n": math.ceil(random_n * ratio),
        "coders_split_share_random": round(base, 4),
        "coders_split_ratio_active": round(drawn / base, 4) if base else 1.0,
    }


def group_cost_usd(n: float, differ: float, cost: Mapping[str, float]) -> dict:
    """The panel for one group at the batch price: the first two readers on every item; the
    third on items where they differ, and on an audit of the rest (``audit_share``) topped
    up to ``audit_min`` items it reads."""
    differ = min(1.0, max(0.0, differ))
    triggered = n * differ
    rest = n - triggered
    audit = min(rest, max(cost["audit_share"] * rest, cost["audit_min"] - triggered))
    audit = max(0.0, audit)
    first_two = n * (cost["first_usd"] + cost["second_usd"])
    third = triggered * cost["third_hard_usd"] + audit * cost["third_easy_usd"]
    return {
        "items": round(n, 1),
        "third_reads": round(triggered + audit, 1),
        "usd": first_two + third,
    }


# -- the summary page ----------------------------------------------------------------------
def _pct(x: float | None) -> str:
    return "n/a" if x is None else f"{100 * x:.1f}%"


def render(rep: Mapping) -> str:  # noqa: PLR0912, PLR0915
    """``docs/news/JEV_TUNING.md`` from the report. Report only; nothing here is published."""
    out = [
        "# Jev tuning (2026-12-14)",
        "",
        "Report only. Rules: `v3/docs/DECISIONS.md`, 'Jev tuning (2026-12-14)', each written "
        "before its result. Figures: `jev_tuning.json`. Nothing here changes a published "
        "figure or a gate.",
        "",
    ]
    d = rep.get("diagnosis")
    if d:
        c = d["confusion"]["all"]
        k = d["confidence"]
        out += [
            "## 1. Where the pilot's full-text answers disagree with the coders",
            "",
            f"{c['items']:,} answers with a coders' majority "
            f"({d['answered_with_no_coders_majority']} had none). Agreement on the site's "
            f"labels: {_pct(c['agreement'])}. At a top "
            f"probability of 0.8 or more ({_pct(k['share_at_or_above'])} of items) Jev agrees "
            f"{_pct(k['agreement_at_or_above'])}; below, {_pct(k['agreement_below'])}.",
            "",
            "| Language group | Items | Agreement | Largest disagreements (coders -> Jev, items) |",
            "| :-- | --: | --: | :-- |",
        ]
        for g, b in d["confusion"]["by_language_group"].items():
            pairs = "; ".join(
                f"{p['coders']} -> {p['jev']} {p['items']}" for p in b["top_pairs"][:3]
            )
            out.append(f"| {g} | {b['items']} | {_pct(b['agreement'])} | {pairs} |")
        r = d.get("reading")
        if r:
            v = r["verdicts"]
            out += [
                "",
                f"Read: {r['items']} disagreements (40 on economy, cost of living, government "
                f"conduct or housing, 10 others), sorted by the coders' codebook by a language "
                f"model (the session doing this work), not a person. Coders right "
                f"{v.get('coders right', 0)}, "
                f"Jev right {v.get('jev right', 0)}, both defensible "
                f"{v.get('both defensible', 0)}. On {r['full_text_shows_another_main_problem']} "
                "the full text showed another main problem than the opening the coders read. "
                "Item by item: `jev_tuning_reading.csv`.",
                "",
            ]
    t = rep.get("tuned_rerun")
    if t:
        names = list(t["runs"])
        out += [
            "## 3. The tuned questions",
            "",
            *[f"- **{n}**: {t['runs'][n]}" for n in names],
            "",
            f"Compared on {t['counts'].get('compared', 0):,} items answered in every run, "
            "with a coders' majority, leaving out the 50 read in step 1.",
            "",
            "| | " + " | ".join(names) + " |",
            "| :-- | " + " | ".join("--:" for _ in names) + " |",
            "| Agreement with the coders | "
            + " | ".join(_pct(t["issues"][n]["agreement"]) for n in names)
            + " |",
            "| Cities passing, kappa only | "
            + " | ".join(str(t["cities_passing"][n]["kappa_only"]) for n in names)
            + " |",
            "| Cities passing, with about-city | "
            + " | ".join(str(t["cities_passing"][n]["with_about_city"]) for n in names)
            + " |",
            "| Share at top probability 0.8+ | "
            + " | ".join(_pct(t["confidence"][n]["share_at_or_above"]) for n in names)
            + " |",
            "| Agreement at 0.8+ | "
            + " | ".join(_pct(t["confidence"][n]["agreement_at_or_above"]) for n in names)
            + " |",
            "| Agreement below 0.8 | "
            + " | ".join(_pct(t["confidence"][n]["agreement_below"]) for n in names)
            + " |",
        ]
        for k in ISSUES:
            vals = []
            for n in names:
                x = t["issues"][n]["issues"][k]["kappa"]
                vals.append("n/a" if x is None else f"{x:.2f}")
            out.append(f"| Kappa, {k.replace('_', ' ')} | " + " | ".join(vals) + " |")
        out += ["", "Cities passing the pilot line cut to the nine issues (kappa only):", ""]
        for city, b in t["cities"].items():
            marks = ", ".join(f"{n} {'yes' if b[n]['passes_kappa'] else 'no'}" for n in names)
            out.append(f"- {city}: {marks}")
        rc = t.get("reading_check")
        if rc:
            out += [
                "",
                "The 50 items read in step 1 (in sample): how many get the label the reading "
                "judged right (coders' where coders right, the pilot's where Jev right, either "
                "where both defensible). The 50 were drawn where the pilot's run B and the "
                "coders disagree, so B gets none of the coders-right items by construction:",
                "",
            ]
            for n in names:
                if n in rc:
                    b = rc[n]["by_verdict"]
                    out.append(
                        f"- {n}: {rc[n]['right']} of {rc[n]['items']} (coders right "
                        f"{b['coders right']}, Jev right {b['jev right']}, both defensible "
                        f"{b['both defensible']})"
                    )
        out += ["", f"Best version by the rule: **{t['best']}**.", ""]
    a = rep.get("active_sampling_price")
    if a:
        out += [
            "## 4. One check of the best version with active sampling: price",
            "",
            f"Version {a['version']}. Expected reference items: {a['items_active']:,} against "
            f"{a['items_random']:,} drawn at random, for the same precision on every published "
            "share. Quote at the batch price: the panel's first two readers at High on every "
            "item and the third at Extra where they differ plus the audit; Jev extra in both:",
            "",
            "| First two readers differ (random draw) | Random | Active |",
            "| :-- | --: | --: |",
        ]
        for key in a["usd"]["random"]:
            r_usd, a_usd = a["usd"]["random"][key], a["usd"]["active"][key]
            out.append(f"| {key} | ${r_usd:,.0f} | ${a_usd:,.0f} |")
        out += [
            "",
            "The active draw reads more unsure items, where the first two readers differ more "
            "often, so its third-reader share is scaled up by how often the coders split on "
            "drawn items. No panel money was spent.",
            "",
        ]
    return "\n".join(out) + "\n"
