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

from ..jsonio import dumps
from . import jev_tune as T
from . import run as R
from . import run_jev as J

TUNE_DIR = J.JEV_DIR / "tune"
REPORT = R.DOCS / "jev_tuning.json"
READING = R.DOCS / "jev_tuning_reading.csv"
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


def read_verdicts(path=READING) -> list[dict]:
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


def tune_items(arm: str) -> list[dict]:
    """The readable coded items (what arm B was asked about), with the text arm ``arm``
    reads: the stored full text (T1, already cut at 1,000 words) or its first words."""
    words = int(_tcfg()["arms"][arm]["words"])
    out = []
    for it in J._with_text("B"):
        out.append({**it, "text": T.first_words(it.get("text") or "", words)})
    return out


def tune_plan() -> J.LabelPlan:
    t, j = _tcfg(), J._cfg()
    from . import jev  # noqa: PLC0415

    book = jev.codebook((R.PIPELINE / R.cfg()["validation"]["prompt"]).read_text("utf-8"))
    arms = tuple(t["arms"])
    names = T.check_tuned_options(t["options"])
    _, price_in, price_out = J._prices()
    cpt = float(j["chars_per_token"])

    def questions(it: dict) -> dict:
        pilot = jev.questions(it["city_name"], j["options"], j["tones"], book)
        return T.tuned_questions(pilot, t["options"], t["rules"], jev.DATA_RULE)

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
        parse=lambda answers, it: jev.parse(answers, it["city_name"], names, j["tones"]),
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
    est["spent_so_far_usd"] = round(J.spent_so_far(price_in, price_out, TUNE_DIR, plan.arms), 4)
    est["cap_usd"] = float(_tcfg()["cap_usd"])
    print(dumps(est))


def step_jev_tune_label(args) -> None:
    limit = _limit(args)
    with J._one_run(TUNE_LOCK, "jev-tune-label"):
        J._label(limit, tune_plan())


STEPS = {
    "jev-diagnose": step_jev_diagnose,
    "jev-tune-estimate": step_jev_tune_estimate,
    "jev-tune-label": step_jev_tune_label,
}
