"""Steps of the Jev tuning (DECISIONS.md, "Jev tuning (2026-12-14)"). Report only.

* ``jev-diagnose`` (step 1, free): confusion pairs per language group from the pilot's stored
  full-text answers, agreement above and below Jev's 0.8 top probability, and the seeded
  draw of disagreements to read. The reading sheet holds article text, so it stays in
  ``work/news/jev/tune``; the verdicts are typed into ``docs/news/jev_tuning_reading.csv``
  and summarised by the same step when that file exists.

The aggregate report is ``v3/docs/news/jev_tuning.json`` and ``JEV_TUNING.md``.
"""

from __future__ import annotations

import csv
import json
import math
import re
from collections import Counter
from collections.abc import Mapping

from ..jsonio import dumps
from . import jev_tune as T
from . import run as R
from . import run_jev as J

TUNE_DIR = J.JEV_DIR / "tune"
REPORT = R.DOCS / "jev_tuning.json"
READING = R.DOCS / "jev_tuning_reading.csv"
PAGE = R.DOCS / "JEV_TUNING.md"
SEED = 20261214
READING_FIELDS = (
    "item_id",
    "city",
    "lang_group",
    "coders",
    "jev",
    "verdict",
    "full_text_differs",
    "note",
)


def _report() -> dict:
    return json.loads(REPORT.read_text(encoding="utf-8")) if REPORT.exists() else {}


def _write_report(rep: dict) -> None:
    REPORT.write_text(dumps(rep) + "\n", encoding="utf-8")
    PAGE.write_text(T.render(rep), encoding="utf-8")


def coded_rows(arm: str = "B") -> tuple[list[dict], int, list[dict]]:
    """(rows, answered items with no coders' majority, the coded items) for one arm's stored
    answers."""
    items = R.read_jsonl(J.JEV_DIR / "items_A.jsonl")
    if not items:
        raise SystemExit(
            "no pilot items in work/news/jev: run `news sync` first. Nothing was written."
        )
    answers = {r["item_id"]: r for r in J._rows(J.JEV_DIR / f"answers_{arm}.jsonl")}
    rs, no_ref = T.rows(items, answers)
    return rs, no_ref, items


def read_verdicts(path=None) -> list[dict]:
    path = READING if path is None else path
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as fh:
        out = []
        for r in csv.DictReader(fh):
            r["full_text_differs"] = str(r.get("full_text_differs", "")).strip().lower() in (
                "1",
                "true",
                "yes",
            )
            out.append(r)
    return out


def step_jev_diagnose(args) -> None:
    rs, no_ref, items = coded_rows("B")
    rs13 = [{**r, "ref": r["ref13"], "jev": r["jev13"]} for r in rs if r["ref13"] is not None]
    draw = T.draw_disagreements(rs, seed=SEED)
    # The reading sheet: what the coders read and the start of what Jev read. Private.
    pages = {r["item_id"]: r for r in J._rows(J.JEV_DIR / "pages_full.jsonl")}
    by_id = {x["item_id"]: x for x in items}
    TUNE_DIR.mkdir(parents=True, exist_ok=True)
    with (TUNE_DIR / "reading.jsonl").open("w", encoding="utf-8") as fh:
        for r in draw:
            it, p = by_id[r["item_id"]], pages.get(r["item_id"]) or {}
            fh.write(
                json.dumps(
                    {
                        **r,
                        "coders_each": [it.get(f"{c}_category") for c in T.CODERS],
                        "headline": it.get("page_title") or "",
                        "coders_read": it.get("opening") or "",
                        "jev_read": T.first_words(p.get("opening") or "", 300),
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
    verdicts = read_verdicts()
    drawn = {r["item_id"] for r in draw}
    stray = [v["item_id"] for v in verdicts if v["item_id"] not in drawn]
    if stray:
        raise SystemExit(
            f"{READING.name} has items that are not in the draw: {stray[:5]}. Nothing was written."
        )
    # A verdict typed twice would be counted twice; one typed under another pair of labels
    # would be summed under the wrong pair (break pass, 2026-12-14).
    twice = sorted(i for i, n in Counter(v["item_id"] for v in verdicts).items() if n > 1)
    if twice:
        raise SystemExit(f"{READING.name} has items typed twice: {twice[:5]}. Nothing was written.")
    by_draw = {r["item_id"]: r for r in draw}
    off = [
        v["item_id"]
        for v in verdicts
        if (v.get("coders"), v.get("jev"))
        != (by_draw[v["item_id"]]["ref"], by_draw[v["item_id"]]["jev"])
    ]
    if off:
        raise SystemExit(
            f"{READING.name}: the labels typed for {off[:5]} are not the drawn pair (coders' "
            "majority, Jev). Nothing was written."
        )
    rep = _report()
    rep["diagnosis"] = {
        "rule": "DECISIONS.md, Jev tuning, 2026-12-14: Step 1 rule",
        "arm": "B (full text, up to 1,000 words), pilot coded items, all ten cities",
        "answered_with_no_coders_majority": no_ref,
        "labels": "cut: nine issues, other_civic, not_civic",
        "confusion": T.confusion(rs),
        "confusion_13_labels": T.confusion(rs13),
        "confidence": T.confidence_split(rs),
        "confidence_13_labels": T.confidence_split(rs13),
        "reading_draw": {
            "seed": SEED,
            "items": len(draw),
            "focus_labels": list(T.FOCUS),
            "item_ids": [r["item_id"] for r in draw],
        },
        "reading": T.reading_summary(verdicts) if verdicts else None,
    }
    _write_report(rep)
    print(
        dumps({"rows": len(rs), "no_majority": no_ref, "drawn": len(draw), "read": len(verdicts)})
    )


# -- step 3: the tuned re-run -------------------------------------------------------------------
TUNE_LOCK = "tune_label.lock"
# Replies take several seconds each, so four workers sent about 30 requests a minute. Twelve
# stay under the role's 120 a minute, which the client enforces.
TUNE_WORKERS = 12


def _tcfg() -> dict:
    return R.cfg()["jev_tuning"]


_ARM_NAME = re.compile(r"[A-Za-z0-9]{1,16}")


def check_arms(arms: object) -> dict[str, int]:
    """arm -> words, after checking ``jev_tuning.arms`` (break pass, 2026-12-14). At least one
    arm; each name a short plain word (it goes into file names) other than ``B``, the report's
    name for the pilot's own run; each with a whole number of words, 1 or more. ``words: 0``
    would send every article with an empty text and still pay for it."""
    if not isinstance(arms, Mapping) or not arms:
        raise SystemExit("jev_tuning.arms must name at least one arm. Nothing sent.")
    out = {}
    for name, a in arms.items():
        if not isinstance(name, str) or not _ARM_NAME.fullmatch(name) or name in RUNS[:1]:
            raise SystemExit(
                f"jev_tuning.arms: {name!r} cannot name an arm (letters and digits only, not "
                f"{RUNS[0]!r}, the pilot's own run). Nothing sent."
            )
        w = a.get("words") if isinstance(a, Mapping) else None
        if isinstance(w, bool) or not isinstance(w, int) or w < 1:
            raise SystemExit(
                f"jev_tuning.arms.{name}.words must be a whole number of words, 1 or more, not "
                f"{w!r}. Nothing sent."
            )
        out[name] = w
    return out


OPTION_SETS = ("v1", "v2")


def option_sets(t: Mapping) -> dict[str, dict]:
    """set name -> the options asked. v1 is ``options``; v2 is ``options`` with
    ``options_v2`` laid over it (DECISIONS.md, Jev tuning, "Round 2 rule"). Each set is
    checked whole, so an override cannot drop or rename a label."""
    v1 = dict(t["options"])
    over = t.get("options_v2") or {}
    if not isinstance(over, Mapping):
        raise SystemExit("jev_tuning.options_v2 must map labels to options. Nothing sent.")
    stray = sorted(set(over) - set(v1))
    if stray:
        raise SystemExit(
            f"jev_tuning.options_v2 names labels v1 does not have: {stray}. Nothing sent."
        )
    sets = {"v1": v1, "v2": {**v1, **over}}
    for opts in sets.values():
        T.check_tuned_options(opts)
    return sets


def arm_sets(t: Mapping) -> dict[str, str]:
    """arm -> option set name (``set`` in the arm, v1 when absent)."""
    out = {}
    for arm in check_arms(t["arms"]):
        name = t["arms"][arm].get("set", "v1")
        if name not in OPTION_SETS:
            raise SystemExit(
                f"jev_tuning.arms.{arm}.set must be one of {OPTION_SETS}, not {name!r}. "
                "Nothing sent."
            )
        out[arm] = name
    return out


def tune_items(arm: str) -> list[dict]:
    """The readable coded items (what arm B was asked about), with the text arm ``arm``
    reads: the stored full text (T1, already cut at 1,000 words) or its first words, and
    the option set it is asked with (``option_set``)."""
    t = _tcfg()
    words = check_arms(t["arms"])[arm]
    oset = arm_sets(t)[arm]
    out = []
    for it in J._with_text("B"):
        out.append({**it, "text": T.first_words(it.get("text") or "", words), "option_set": oset})
    return out


def tune_plan() -> J.LabelPlan:
    t, j = _tcfg(), J._cfg()
    from . import jev  # noqa: PLC0415

    book = jev.codebook((R.PIPELINE / R.cfg()["validation"]["prompt"]).read_text("utf-8"))
    arms = tuple(check_arms(t["arms"]))
    arm_sets(t)
    sets = option_sets(t)
    names = {k: T.check_tuned_options(v) for k, v in sets.items()}
    _, price_in, price_out = J._prices()
    cpt = float(j["chars_per_token"])

    def _set(it: dict) -> str:
        # An item without a set name would be asked with whichever set came first; stop
        # instead, so an answer can never be filed under the wrong question set.
        k = it.get("option_set")
        if k not in sets:
            raise SystemExit(f"item {it.get('item_id')} has no option set. Nothing sent.")
        return k

    def questions(it: dict) -> dict:
        pilot = jev.questions(it["city_name"], j["options"], j["tones"], book)
        return T.tuned_questions(pilot, sets[_set(it)], t["rules"], jev.DATA_RULE)

    def estimate(todo: dict[str, list[dict]]) -> dict:
        """Input tokens from the text each item will send, plus the questions as sent."""
        out = {}
        for arm, items in todo.items():
            chars = sum(
                len(json.dumps(questions(it), ensure_ascii=False))
                + len(json.dumps(jev.state(it, text_field="text"), ensure_ascii=False))
                for it in items
            )
            tok_in, tok_out = int(chars / cpt), 80 * len(items)
            out[arm] = {
                "items": len(items),
                "input_tokens": tok_in,
                "usd": round(tok_in / 1e6 * price_in + tok_out / 1e6 * price_out, 4),
            }
        out["total_usd"] = round(sum(v["usd"] for v in out.values()), 4)
        return out

    def check() -> None:
        if not R.read_jsonl(J.JEV_DIR / "items_B.jsonl"):
            raise SystemExit("no pilot items in work/news/jev: run `news sync` first; nothing sent")

    TUNE_DIR.mkdir(parents=True, exist_ok=True)
    return J.LabelPlan(
        folder=TUNE_DIR,
        arms=arms,
        items=tune_items,
        questions=questions,
        state=lambda it, arm: jev.state(it, text_field="text"),
        parse=lambda answers, it: jev.parse(answers, it["city_name"], names[_set(it)], j["tones"]),
        estimate=estimate,
        check=check,
        task="tuning",
        step="jev-tune-label",
        workers=TUNE_WORKERS,
    )


def _limit(args) -> float:
    approved = getattr(args, "approved_usd", None)
    if approved is None:
        raise SystemExit(
            "jev-tune-label spends money: give --approved-usd (the amount Cayden approved)"
        )
    if isinstance(approved, bool) or not math.isfinite(float(approved)) or float(approved) <= 0:
        raise SystemExit(
            f"--approved-usd must be a positive number of dollars, not {approved!r}. Nothing sent."
        )
    cap = float(_tcfg()["cap_usd"])
    if not math.isfinite(cap) or cap <= 0:
        raise SystemExit("jev_tuning.cap_usd must be a positive number. Nothing sent.")
    return min(float(approved), cap)


def step_jev_tune_estimate(args) -> None:
    plan = tune_plan()
    plan.check()
    _, price_in, price_out = J._prices()
    todo = {}
    for arm in plan.arms:
        done = {r["item_id"] for r in J._rows(TUNE_DIR / f"answers_{arm}.jsonl")}
        done |= {r["item_id"] for r in J._rows(TUNE_DIR / f"failed_{arm}.jsonl")}
        todo[arm] = [it for it in plan.items(arm) if it["item_id"] not in done]
    est = plan.estimate(todo)
    est["spent_so_far_usd"] = round(
        J.spent_so_far(price_in, price_out, TUNE_DIR, plan.arms, plan.task), 4
    )
    est["cap_usd"] = float(_tcfg()["cap_usd"])
    print(dumps(est))


def step_jev_tune_label(args) -> None:
    limit = _limit(args)
    with J._one_run(TUNE_LOCK, "jev-tune-label"):
        J._label(limit, tune_plan())


# -- step 3 and 4 report ------------------------------------------------------------------------
# The pilot's full-text run, then the tuned runs, dearest first. T3 is listed after T4 so
# it wins an exact tie (DECISIONS.md, "Round 2 rule": T3 was measured first).
RUNS = ("B", "T1", "T4", "T3")


def _answers(folder, arm: str) -> dict[str, dict]:
    return {r["item_id"]: r for r in J._rows(folder / f"answers_{arm}.jsonl")}


def step_jev_tune_report(args) -> None:
    from ..agreement import rake_weights  # noqa: PLC0415
    from . import validation  # noqa: PLC0415

    j, v, t = J._cfg(), R.cfg()["validation"], _tcfg()
    min_kappa = R.config.load("gates")["news"]["min_kappa"]
    rep = _report()
    diag = rep.get("diagnosis")
    if not diag:
        raise SystemExit(
            "run `news jev-diagnose` first: step 3 leaves out the items it read. "
            "Nothing was written."
        )
    leave_out = set(diag["reading_draw"]["item_ids"])
    items = R.read_jsonl(J.JEV_DIR / "items_A.jsonl")
    arms = tuple(check_arms(t["arms"]))
    runs = {"B": _answers(J.JEV_DIR, "B"), **{a: _answers(TUNE_DIR, a) for a in arms}}
    names = tuple(runs)
    readable = {x["item_id"] for x in J._with_text("B")}
    # An unusable reply was paid once and set aside; the labeler never asks it again, so the
    # report does not wait for it (break pass, 2026-12-14). It is among the items counted
    # as not answered in every run.
    set_aside = {a: {r["item_id"] for r in J._rows(TUNE_DIR / f"failed_{a}.jsonl")} for a in arms}
    unanswered = {
        a: sum(i not in runs[a] and i not in set_aside[a] for i in readable) for a in arms
    }
    if any(unanswered.values()):
        raise SystemExit(
            f"the tuned runs have not answered every readable item ({unanswered}): run "
            "`news jev-tune-label` until it is done. Nothing was written."
        )
    cities = list(j["cities"])
    labeled = {
        tag: [x for x in R._labeled(tag, cities) if x["city"] in cities]
        for tag in sorted({J._tag(x) for x in cities})
    }
    all_rows, counts = T.compare_rows(items, runs, leave_out)
    table = T.issue_table(all_rows, names)
    conf = T.confidence_by_run(all_rows, names)
    by_city, groups_used = {}, []
    for city in cities:
        pool = [x for x in labeled[J._tag(city)] if x["city"] == city]
        lang_of = validation.language_groups(pool, v["min_language_items"])
        lang_n = Counter(lang_of[x["lang"]] for x in pool)
        deciding = {g for g, n in lang_n.items() if n >= v["min_language_items"]}
        rows = [
            {**r, "lang_group": lang_of.get(r["lang"], validation.OTHER_LANGUAGE)}
            for r in all_rows
            if r["city"] == city
        ]
        block = {}
        for g in sorted(deciding | {r["lang_group"] for r in rows}):
            lp = [x for x in pool if lang_of[x["lang"]] == g]
            sub = [r for r in rows if r["lang_group"] == g]
            fig = T.group_figures(
                sub,
                names,
                pool_category_counts=Counter(x["category"] for x in lp),
                pool_outlet_counts=Counter(x["outlet"] for x in lp),
                min_kappa=min_kappa,
            )
            fig["decides"] = g in deciding
            block[g] = fig
            if g in deciding and sub:
                w = rake_weights(
                    [r["category"] for r in sub],
                    Counter(x["category"] for x in lp),
                    [r["outlet"] for r in sub],
                    Counter(x["outlet"] for x in lp),
                )
                groups_used.append((city, g, sub, list(map(float, w))))
        dec = [block[g] for g in block if block[g]["decides"]]
        by_city[city] = {
            "groups": block,
            **{
                name: {
                    "passes_kappa": bool(dec) and all(b[name]["passes_kappa"] for b in dec),
                    "passes_with_about": bool(dec)
                    and all(b[name]["passes_with_about"] for b in dec),
                }
                for name in names
            },
        }
    best = T.best_run(by_city, table, names, RUNS)
    passing = {
        name: {
            "kappa_only": sum(c[name]["passes_kappa"] for c in by_city.values()),
            "with_about_city": sum(c[name]["passes_with_about"] for c in by_city.values()),
        }
        for name in names
    }
    # Step 4: the price of one check of the best version with active sampling.
    p = t["price"]
    rates = T.band_error_rates(all_rows, best)
    price_groups, totals = [], {"random": {}, "active": {}}
    for city, g, sub, w in groups_used:
        a = T.active_size(sub, best, rates, w, random_n=int(p["random_n"]))
        a.update(city=city, language_group=g)
        price_groups.append(a)
    for d in p["differ"]:
        key = f"{round(d * 100)}%"
        totals["random"][key] = round(
            sum(T.group_cost_usd(int(p["random_n"]), d, p)["usd"] for _ in price_groups), 2
        )
        totals["active"][key] = round(
            sum(
                T.group_cost_usd(a["active_n"], d * a["coders_split_ratio_active"], p)["usd"]
                for a in price_groups
            ),
            2,
        )
    rep["tuned_rerun"] = {
        "rule": "DECISIONS.md, Jev tuning, 2026-12-14: Step 3 rule",
        "runs": {
            "B": "pilot questions, full text up to 1,000 words (2026-12-13)",
            **{
                a: f"tuned questions {arm_sets(t)[a]}, {t['arms'][a]['words']} words"
                for a in t["arms"]
            },
        },
        "counts": counts,
        "issues": table,
        "confidence": conf,
        "cities_passing": passing,
        "cities": {
            c: {name: b[name] for name in names} | {"groups": b["groups"]}
            for c, b in by_city.items()
        },
        "best": best,
        "reading_check": T.reading_check(read_verdicts(), runs),
    }
    rep["active_sampling_price"] = {
        "rule": "DECISIONS.md, Jev tuning, 2026-12-14: Step 4 rule",
        "version": best,
        "band_edges": list(T.BANDS),
        "band_disagreement_rates": [round(x, 4) for x in rates],
        "groups": price_groups,
        "items_random": int(p["random_n"]) * len(price_groups),
        "items_active": sum(a["active_n"] for a in price_groups),
        "usd": totals,
    }
    _write_report(rep)
    print(dumps({"best": best, "cities_passing": passing, "usd": totals}))


STEPS = {
    "jev-tune-report": step_jev_tune_report,
    "jev-diagnose": step_jev_diagnose,
    "jev-tune-estimate": step_jev_tune_estimate,
    "jev-tune-label": step_jev_tune_label,
}
