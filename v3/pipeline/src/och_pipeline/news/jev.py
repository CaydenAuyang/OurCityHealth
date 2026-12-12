"""Pilot: labeling from article text with a typed decision model (DECISIONS.md, News,
2026-12-12, "Jev pilot").

Report only. Nothing here writes a published figure. Ten cities; the location rule D1 is
applied first, so only items whose first city-level place in GDELT's reading is inside the
city take part. Three arms:

* A: the coded validation items, read as the coders read them (headline, summary line,
  opening). Isolates the model.
* B: the same items, read in full text (up to ``full_text_words``). Isolates the text.
* C: a fresh random draw of labeled items a city, full text. Measures the about-city share
  and the topic mix against today's labels.

Each item is one request with three typed questions: the codebook category, the tone and
whether the article is mainly about the city. Option names are descriptive phrases from
config; answers are mapped back to codebook labels by code.
"""

from __future__ import annotations

import json
import random
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

import numpy as np

from . import validation
from .coding import ABOUT, LABELS, TONES

ARMS = ("A", "B", "C")
ABOUT_KEYS = ("yes", "no", "unclear")


# -- questions --------------------------------------------------------------------------------
def codebook(prompt_text: str) -> dict[str, dict]:
    """label -> {covers, not_for} from the coders' codebook table, so the pilot reads the
    same definitions the coders do."""
    out: dict[str, dict] = {}
    for line in prompt_text.splitlines():
        m = re.match(r"^([a-z_]+) \| ([^|]+)\|?(.*)$", line.strip())
        if m and m.group(1) in LABELS:
            out[m.group(1)] = {
                "covers": m.group(2).strip(),
                "not_for": m.group(3).strip().strip("|").strip(),
            }
    out.setdefault(
        "not_civic",
        {
            "covers": "Anything that does not describe a problem in the other categories: "
            "sports, entertainment, celebrity news, event listings and reviews, tech industry "
            "and startup news",
            "not_for": "",
        },
    )
    missing = [k for k in LABELS if k not in out]
    if missing:
        raise ValueError(f"codebook has no row for {missing}")
    return out


def check_options(options: Mapping[str, str], tones: Mapping[str, str]) -> None:
    if set(options) != set(LABELS):
        raise ValueError(f"jev_pilot.options must name every label {LABELS}")
    if set(tones) != set(TONES):
        raise ValueError(f"jev_pilot.tones must name every tone {TONES}")
    for names in (options, tones):
        if len(set(names.values())) != len(names):
            raise ValueError("two labels share an option name")


def questions(city_name: str, options: Mapping[str, str], tones: Mapping[str, str], book) -> dict:
    """The three typed questions, as the API takes them. Question ids are not shown to the
    model; option names and descriptions are."""
    check_options(options, tones)
    crit = {}
    for label in LABELS:
        d = {"covers": book[label]["covers"]}
        if book[label]["not_for"]:
            d["goes_elsewhere"] = book[label]["not_for"]
        crit[options[label]] = d
    return {
        "category": {
            "type": "choice",
            "instructions": {
                "question": "Which problem does the article in `text` mainly describe?",
                "rules": [
                    "Label the problem the article describes, not every topic it mentions.",
                    "A protest is government conduct when the story is the policy, and crime "
                    "and safety when the story is violence.",
                    "Immigration goes where the problem lands: shelter shortages under "
                    "housing, policy disputes under government conduct.",
                    "Label the problem even if it happened somewhere other than the city.",
                ],
            },
            "criteria": crit,
        },
        "tone": {
            "type": "choice",
            "instructions": "How does the article present the problem it describes? "
            "Articles that are not about a civic problem are neutral.",
            "criteria": {tones[t]: None for t in TONES},
        },
        "about_city": {
            "type": "choice",
            "instructions": f"Is the article in `text` mainly about {city_name}?",
            "criteria": {
                f"mainly about {city_name}": (
                    "The events or issue are in the city or its metro area."
                ),
                "mainly about somewhere else": "Another city, another country, or national "
                "news with no local angle.",
                "unclear": "The text does not say where.",
            },
        },
    }


def state(item: Mapping, *, text_field: str) -> dict:
    """What the model reads about one article. ``text_field`` is ``opening`` (arm A) or
    ``text`` (arms B and C)."""
    return {
        "city": item["city_name"],
        "outlet": item.get("outlet_name") or item.get("outlet"),
        "headline": item.get("page_title") or item.get("title") or "",
        "summary": item.get("summary") or "",
        "text": item.get(text_field) or "",
    }


def parse(decision_answers: Mapping, city_name: str, options, tones) -> dict:
    """Typed answers back to codebook labels, with the probabilities kept."""
    by_option = {v: k for k, v in options.items()}
    by_tone = {v: k for k, v in tones.items()}
    about_map = {
        f"mainly about {city_name}": "yes",
        "mainly about somewhere else": "no",
        "unclear": "unclear",
    }
    c, t, a = (decision_answers[k] for k in ("category", "tone", "about_city"))
    for ans, known in ((c, by_option), (t, by_tone), (a, about_map)):
        if ans.get("type") != "choice" or ans.get("choice") not in known:
            raise ValueError(f"unexpected answer {str(ans)[:200]}")
    return {
        "category": by_option[c["choice"]],
        "category_confidence": c.get("confidence"),
        "category_probs": {by_option[k]: v for k, v in (c.get("probabilities") or {}).items()},
        "tone": by_tone[t["choice"]],
        "about_city": about_map[a["choice"]],
        "about_city_probs": {
            about_map[k]: v for k, v in (a.get("probabilities") or {}).items() if k in about_map
        },
    }


# -- selection --------------------------------------------------------------------------------
def select(
    *,
    cities: Sequence[str],
    validation_rows: Iterable[Mapping],
    labeled: Iterable[Mapping],
    d1_keep: set[str],
    fresh_per_city: int,
    seed: int,
) -> dict[str, list[dict]]:
    """Items per arm. Only items D1 keeps take part. Arms A and B are the coded validation
    items; arm C is a seeded random draw of other labeled items."""
    want = set(cities)
    val = [dict(r) for r in validation_rows if r["city"] in want and r["item_id"] in d1_keep]
    val_ids = {r["item_id"] for r in val}
    pool: dict[str, list[dict]] = defaultdict(list)
    for r in labeled:
        if r["city"] in want and r["item_id"] in d1_keep and r["item_id"] not in val_ids:
            pool[r["city"]].append(dict(r))
    fresh = []
    for city in sorted(pool):
        items = sorted(pool[city], key=lambda x: x["item_id"])
        rng = random.Random(f"{seed}|{city}")
        fresh += rng.sample(items, min(fresh_per_city, len(items)))
    return {"A": val, "B": [dict(r) for r in val], "C": fresh}


# -- money ------------------------------------------------------------------------------------
def estimate(
    arms: Mapping[str, Sequence[Mapping]],
    *,
    price_in: float,
    price_out: float,
    chars_per_token: float,
    question_tokens: int,
    full_text_chars: int,
    output_tokens: int = 80,
) -> dict:
    """Input tokens before any call. Arm A reads the stored opening; arms B and C are
    priced at the full-text cap, since their text is not fetched yet."""
    out = {}
    for arm, items in arms.items():
        chars = 0
        for it in items:
            head = len(it.get("page_title") or "") + len(it.get("summary") or "")
            body = len(it.get("opening") or "") if arm == "A" else full_text_chars
            chars += head + body + 60
        tok_in = int(chars / chars_per_token) + question_tokens * len(items)
        tok_out = output_tokens * len(items)
        out[arm] = {
            "items": len(items),
            "input_tokens": tok_in,
            "usd": round(tok_in / 1e6 * price_in + tok_out / 1e6 * price_out, 4),
        }
    out["total_usd"] = round(sum(v["usd"] for v in out.values()), 4)
    return out


# -- report -----------------------------------------------------------------------------------
def tvd(a: Counter, b: Counter, labels: Sequence[str] = LABELS) -> tuple[float, str, float]:
    """Total-variation distance between two label mixes, the label that moves most, and by
    how much (share points)."""
    na, nb = sum(a.values()), sum(b.values())
    if not na or not nb:
        return float("nan"), "", float("nan")
    diffs = {k: a[k] / na - b[k] / nb for k in labels}
    worst = max(diffs, key=lambda k: abs(diffs[k]))
    return round(0.5 * sum(abs(v) for v in diffs.values()), 6), worst, round(diffs[worst], 6)


def calibration(probs: Sequence[float], hits: Sequence[bool], bins: int = 5) -> dict:
    """Brier score and a reliability table for the model's probability of its own choice."""
    p = np.asarray(probs, dtype=float)
    y = np.asarray(hits, dtype=float)
    if not len(p):
        return {"n": 0, "brier": None, "bins": []}
    edges = np.linspace(0, 1, bins + 1)
    table = []
    for i in range(bins):
        m = (p >= edges[i]) & ((p < edges[i + 1]) if i < bins - 1 else (p <= 1))
        if m.any():
            table.append(
                {
                    "from": round(float(edges[i]), 2),
                    "to": round(float(edges[i + 1]), 2),
                    "n": int(m.sum()),
                    "mean_probability": round(float(p[m].mean()), 4),
                    "share_right": round(float(y[m].mean()), 4),
                }
            )
    return {"n": int(len(p)), "brier": round(float(((p - y) ** 2).mean()), 6), "bins": table}


def report_group(
    *,
    val_rows: Sequence[Mapping],
    answers: Mapping[str, Mapping[str, Mapping]],
    pool_category_counts: Mapping[str, int],
    pool_outlet_counts: Mapping[str, int],
    min_kappa: float,
    coders: Sequence[str],
    seed: int,
) -> dict:
    """Arms A and B for one city and language group, weighted like the labeler's own
    validation. ``val_rows`` carry each coder's category and about_city;
    ``answers[arm][item_id]`` are parsed model answers."""
    out: dict = {}
    for arm in ("A", "B"):
        got = answers.get(arm, {})
        rows = [
            {**r, "category": got[r["item_id"]]["category"]}
            for r in val_rows
            if r["item_id"] in got
        ]
        res = validation.score(
            rows,
            pool_category_counts=pool_category_counts,
            pool_outlet_counts=pool_outlet_counts,
            min_kappa=min_kappa,
            coders=coders,
            seed=seed,
        )
        # about the city: the model against the coders' majority, and the coders with each
        # other, on the same items
        pairs, agree, conf, hit = [], [], [], []
        for r in val_rows:
            if r["item_id"] not in got:
                continue
            ref = validation.majority([r.get(f"{c}_about_city") for c in coders])
            g = got[r["item_id"]]
            if ref is not None:
                agree.append(g["about_city"] == ref)
            cref = validation.majority([r.get(f"{c}_category") for c in coders])
            if cref is not None:
                conf.append(float(g.get("category_confidence") or 0))
                hit.append(g["category"] == cref)
            ab = [r.get(f"{c}_about_city") for c in coders]
            pairs += [ab[i] == ab[j] for i in range(len(ab)) for j in range(i + 1, len(ab))]
        out[arm] = {
            "items": len(rows),
            "overall_kappa": res.get("overall_kappa"),
            "categories": {
                k: {"kappa": v["kappa"], "n_reference": v["n_reference"], "passes": v["passes"]}
                for k, v in (res.get("categories") or {}).items()
            },
            "share_about_city_coders": res.get("share_about_city"),
            "share_about_city_model": (
                round(
                    sum(
                        got[r["item_id"]]["about_city"] != "no"
                        for r in val_rows
                        if r["item_id"] in got
                    )
                    / len(rows),
                    6,
                )
                if rows
                else None
            ),
            "about_city_agreement_with_coders": round(sum(agree) / len(agree), 6)
            if agree
            else None,
            "about_city_agreement_coders_pairwise": round(sum(pairs) / len(pairs), 6)
            if pairs
            else None,
            "calibration": calibration(conf, hit),
        }
    return out


def report_fresh(fresh: Sequence[Mapping], got_c: Mapping[str, Mapping]) -> dict:
    """Arm C for one city: the model's topic mix against today's labels on the same items."""
    done = [r for r in fresh if r["item_id"] in got_c]
    d, worst, shift = tvd(
        Counter(got_c[r["item_id"]]["category"] for r in done),
        Counter(r["category"] for r in done),
    )
    return {
        "items": len(done),
        "readable": sum(bool(r.get("text")) for r in done),
        "share_about_city_model": (
            round(sum(got_c[r["item_id"]]["about_city"] != "no" for r in done) / len(done), 6)
            if done
            else None
        ),
        "topic_mix_distance_vs_labeler": d,
        "largest_shift": {"label": worst, "points": shift},
    }


def group_passes(group: Mapping) -> bool:
    """One language group's line on full text (arm B): every category with at least 10
    reference items has kappa of 0.61 or more, and about-city agreement with the coders'
    majority is at least the coders' own pairwise agreement."""
    b = group.get("B") or {}
    cats = [v for v in (b.get("categories") or {}).values() if (v.get("n_reference") or 0) >= 10]
    if not cats or any(not v["passes"] for v in cats):
        return False
    a, p = b.get("about_city_agreement_with_coders"), b.get("about_city_agreement_coders_pairwise")
    return a is not None and p is not None and a >= p


def passes(by_language: Mapping[str, Mapping]) -> bool:
    """The pilot's per-city line (DECISIONS.md, written before any result): every language
    group that decides the city passes ``group_passes``. A city with no deciding group does
    not pass."""
    deciding = [g for g in by_language.values() if g.get("decides")]
    return bool(deciding) and all(group_passes(g) for g in deciding)


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as fh:
        return [json.loads(x) for x in fh if x.strip()]


__all__ = [
    "ABOUT",
    "ARMS",
    "calibration",
    "codebook",
    "estimate",
    "parse",
    "passes",
    "questions",
    "group_passes",
    "report_fresh",
    "report_group",
    "select",
    "state",
    "tvd",
]
