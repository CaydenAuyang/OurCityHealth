"""Tuning how Jev is asked, before any panel spend (DECISIONS.md, "Jev tuning (2026-12-14)").

Report only. Pure functions; the steps that read files and call the model are in
``run_jev_tune.py``.

Labels are cut to what the site uses: the nine published issues, ``other_civic`` (culture,
technology and community, dropped from the site on 2026-12-07) and ``not_civic``.
"""

from __future__ import annotations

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
