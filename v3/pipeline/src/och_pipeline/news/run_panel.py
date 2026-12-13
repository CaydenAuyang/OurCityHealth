"""Steps for the reference panel's trial (news method spec D; DECISIONS.md, News method spec,
"Panel trial at High and Extra", written before any panel answer existed).

``news panel-trial --approved-usd N``: each panel model (models.yml ``ref_a``, ``ref_b``,
``ref_c``) reads the same trial items once at each effort in news_spec.yml ``trial.efforts``.
Items: ``trial.items_per_city`` coded items a pilot city, drawn with a fixed seed from those
whose full text the Jev pilot could read (``work/news/jev/items_B.jsonl`` and
``pages_full.jsonl``, pulled from the private bucket). Spend: one line for the whole trial,
the smaller of ``--approved-usd`` and ``trial.max_usd``, read back from what earlier runs
stored before anything is sent. Each request holds its worst case against the line while it
is in flight. A run that stops can be started again: items already answered or already
failed are not asked again. Answers and failures go to ``work/news/panel/`` (git-ignored);
they hold labels and token counts, never article text.

``news panel-trial-report``: aggregates only, no model call. Cost per item for each model
and effort (paid and at batch price), how often High gives Extra's answer, which effort the
rule picks for each model, and the panel quotes in news_spec.yml ``quote``. Writes
``docs/news/panel_trial.json``.
"""

from __future__ import annotations

import concurrent.futures as cf
import contextlib
import fcntl
import json
import threading
import time
from collections import Counter

from .. import config
from ..jsonio import dumps
from . import panel as P
from . import run as R
from .models import (
    Client,
    DailyLimit,
    ModelError,
    OutOfCredit,
    RateLimited,
    Refused,
    role,
)

PANEL_DIR = R.WORK / "panel"
JEV_DIR = R.WORK / "jev"
ITEMS = PANEL_DIR / "trial_items.jsonl"
ANSWERS = PANEL_DIR / "trial_answers.jsonl"
FAILED = PANEL_DIR / "trial_failed.jsonl"
LOCK = PANEL_DIR / "trial.lock"
PROMPT = R.PIPELINE / "config" / "prompts" / "panel.txt"
REPORT = R.DOCS / "panel_trial.json"
# A rate-limited request is tried again this many times before it counts as failed.
RATE_LIMIT_TRIES = 6
# Reasons that stop every remaining request of a role: retrying cannot help.
STOPS_ROLE = (OutOfCredit, Refused, DailyLimit)


def trial_cfg() -> dict:
    return dict(config.load("news_spec")["trial"])


def _roles(args) -> list[str]:
    roles = list(config.load("news_spec")["reference"]["roles"])
    if getattr(args, "role", None):
        want = [r.strip() for r in str(args.role).split(",") if r.strip()]
        unknown = sorted(set(want) - set(roles))
        if unknown:
            raise SystemExit(f"--role: not a panel role: {', '.join(unknown)}")
        roles = [r for r in roles if r in want]
    return roles


@contextlib.contextmanager
def _one_run():
    """One trial run per folder: a second would count the spend on its own and send the same
    items again. The lock is the operating system's, so it goes when the run does."""
    PANEL_DIR.mkdir(parents=True, exist_ok=True)
    with LOCK.open("w") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise SystemExit(
                "panel-trial is already running on this folder (work/news/panel/trial.lock "
                "is held). Nothing sent."
            ) from None
        yield


def trial_items(t: dict) -> list[dict]:
    """The trial's items. Built from the Jev pilot's files the first time and stored, so a
    later run reads the same items even if the pilot's files change; a stored set that no
    longer matches the rule's draw from the current files stops the run."""
    from .fetch import readable  # noqa: PLC0415

    stored = R.read_jsonl(ITEMS)
    src = JEV_DIR / "items_B.jsonl"
    if not src.exists() or not (JEV_DIR / "pages_full.jsonl").exists():
        if stored:
            return stored
        raise SystemExit(
            "panel-trial: work/news/jev/items_B.jsonl and pages_full.jsonl are missing. Pull "
            "them from the private bucket first (news sync). Nothing sent."
        )
    pages = {r["item_id"]: r for r in R.read_jsonl(JEV_DIR / "pages_full.jsonl")}
    drawn = P.select_trial(
        R.read_jsonl(src),
        pages,
        per_city=int(t["items_per_city"]),
        seed=str(t["seed"]),
        readable=readable,
    )
    if stored and [r["item_id"] for r in stored] != [r["item_id"] for r in drawn]:
        # A page that became readable later can change the draw. The trial keeps the items
        # it started with; say so rather than mixing two draws.
        print(
            "panel-trial: the draw from today's pilot files differs from the stored trial "
            "items; keeping the stored items (work/news/panel/trial_items.jsonl)."
        )
        return stored
    if not stored:
        ITEMS.parent.mkdir(parents=True, exist_ok=True)
        tmp = ITEMS.with_name(ITEMS.name + ".tmp")
        tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in drawn), "utf-8")
        tmp.replace(ITEMS)
    return drawn


def _spent(rows) -> float:
    return sum(float(r.get("cost_usd") or 0) for r in rows)


class _Writer:
    def __init__(self):
        self.lock = threading.Lock()

    def add(self, path, row: dict) -> None:
        with self.lock, path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            fh.flush()


def step_panel_trial(args) -> None:
    t = trial_cfg()
    if args.approved_usd is None or args.approved_usd <= 0:
        raise SystemExit(
            "panel-trial needs --approved-usd (dollars Cayden approved). Nothing sent."
        )
    cap = min(float(args.approved_usd), float(t["max_usd"]))
    roles = _roles(args)
    efforts = [str(e) for e in t["efforts"]]
    system = PROMPT.read_text("utf-8")
    timeout = float(t.get("timeout_s") or 600)
    with _one_run():
        items = trial_items(t)
        answers, failed = R.read_jsonl(ANSWERS), R.read_jsonl(FAILED)
        done = {(r["role"], r["effort"], r["item_id"]) for r in answers + failed}
        budget = P.Budget(cap, _spent(answers + failed))
        clients: dict[tuple, Client] = {}
        stopped: dict[str, str] = {}
        for r in roles:
            cfg = role(r)
            for e in efforts:
                try:
                    clients[(r, e)] = Client(cfg, effort=e)
                except ModelError as err:
                    stopped[r] = str(err)
        todo = [
            (r, e, it)
            for it in items
            for r in roles
            for e in efforts
            if r not in stopped and (r, e, it["item_id"]) not in done
        ]
        print(
            f"panel-trial: {len(items)} items, roles {', '.join(roles)}, efforts "
            f"{', '.join(efforts)}; {len(todo)} requests to send; spent so far "
            f"${budget.spent:.4f} of ${cap:.2f}"
        )
        for r, why in stopped.items():
            print(f"  {r}: not run ({why})")
        out = _Writer()
        flags = {"budget": False}
        stop_lock = threading.Lock()

        def one(r: str, e: str, it: dict) -> None:
            with stop_lock:
                if r in stopped or flags["budget"]:
                    return
            client = clients[(r, e)]
            user = P.user_message(it)
            worst = P.worst_case_usd(client.cfg, system, user)
            if not budget.reserve(worst):
                with stop_lock:
                    flags["budget"] = True
                return
            base = {
                "item_id": it["item_id"],
                "city": it["city"],
                "lang_group": it["lang_group"],
                "role": r,
                "effort": e,
            }
            cost = 0.0
            try:
                for attempt in range(RATE_LIMIT_TRIES):
                    t0 = time.monotonic()
                    try:
                        reply = client.complete(system, user, timeout=timeout)
                        break
                    except RateLimited as rl:
                        if attempt == RATE_LIMIT_TRIES - 1:
                            raise
                        time.sleep(rl.retry_after)
                secs = round(time.monotonic() - t0, 2)
                metered = reply.input_tokens > 0
                # No token count: the request is counted at its worst case so the line holds.
                cost = (
                    P.cost_usd(client.cfg, reply.input_tokens, reply.output_tokens)
                    if metered
                    else worst
                )
                row = {
                    **base,
                    "model_version": str(reply.model_version)[:100],
                    "input_tokens": reply.input_tokens,
                    "output_tokens": reply.output_tokens,
                    "metered": metered,
                    "cost_usd": round(cost, 6),
                    "seconds": secs,
                    "stop": str(reply.stop)[:40],
                }
                try:
                    out.add(ANSWERS, {**row, **P.parse(reply.text)})
                except ValueError as bad:
                    out.add(FAILED, {**row, "reason": str(bad)[:200]})
            except STOPS_ROLE as err:
                with stop_lock:
                    stopped.setdefault(r, f"{type(err).__name__}: {str(err)[:200]}")
            except ModelError as err:
                # A 200 whose body could not be read was billed; anything else was refused
                # before it was answered and costs nothing.
                cost = worst if str(err).startswith("HTTP 200") else 0.0
                out.add(FAILED, {**base, "cost_usd": round(cost, 6), "reason": str(err)[:200]})
            except OSError as err:
                # No reply (timeout, connection reset): it may have been answered and billed.
                cost = worst
                out.add(
                    FAILED,
                    {
                        **base,
                        "cost_usd": round(cost, 6),
                        "reason": f"no reply: {type(err).__name__}",
                    },
                )
            finally:
                budget.settle(worst, cost)

        with cf.ThreadPoolExecutor(max_workers=int(t.get("workers") or 6)) as pool:
            for f in cf.as_completed([pool.submit(one, *task) for task in todo]):
                f.result()
        answers, failed = R.read_jsonl(ANSWERS), R.read_jsonl(FAILED)
        got = Counter((r["role"], r["effort"]) for r in answers)
        bad = Counter((r["role"], r["effort"]) for r in failed)
        for r in roles:
            for e in efforts:
                print(f"  {r} {e}: {got[(r, e)]} answered, {bad[(r, e)]} failed")
        for r, why in stopped.items():
            print(f"  {r}: stopped ({why})")
        print(f"spent ${_spent(answers + failed):.4f} of ${cap:.2f}")
        if flags["budget"]:
            print("stopped: budget reached. A larger amount is Cayden's to approve.")


def quote_inputs() -> dict:
    """What the quotes multiply: language groups per scenario and, for the rebuild, the
    articles Jev would read at the draw size. Built from the stored data, not typed in."""
    from . import run_spec as S  # noqa: PLC0415

    q = config.load("news_spec")["quote"]
    scores: dict = {}
    for tag in ("all", "test"):
        p = R.WORK / f"scores_{tag}.json"
        if p.exists():
            scores.update(json.loads(p.read_text("utf-8")))
    cities = json.loads((R.V3 / "data" / "cities.json").read_text("utf-8"))["cities"]

    def groups(city_id: str, country: str, same_country: dict) -> tuple[int, bool]:
        s = scores.get(city_id)
        if s:
            return sum(1 for g in s["by_language"].values() if g.get("decides")), True
        # Not scored yet: the median of scored cities in the same country, else one group for
        # an English-speaking country and two (local language and English) elsewhere.
        seen = same_country.get(country)
        if seen:
            return int(round(sorted(seen)[len(seen) // 2])), False
        return (1 if country in q["english_countries"] else 2), False

    both = [
        c
        for c in cities
        if (c["voices"].get("official") or {}).get("issues_with_data")
        and (c["voices"].get("search") or {}).get("issues_with_data")
    ]
    same_country: dict[str, list[int]] = {}
    for c in cities:
        s = scores.get(c["id"])
        if s:
            same_country.setdefault(c["country"]["code"], []).append(
                sum(1 for g in s["by_language"].values() if g.get("decides"))
            )
    # A city needs this many panel outlets in every month to publish news at all (gates.yml),
    # so the rebuild is quoted for the cities that have them and, separately, for all 55.
    min_outlets = int(config.load("gates")["news"]["min_outlets_every_month"])
    outlets = R.panel_outlets(R.working_panels())
    rebuild = {}
    for c in both:
        n, scored = groups(c["id"], c["country"]["code"], same_country)
        k = len(outlets.get(c["id"], ()))
        rebuild[c["id"]] = {
            "groups": n,
            "scored": scored,
            "outlets": k,
            "enough_outlets": k >= min_outlets,
        }
    pilot_ids = list(R.cfg()["jev_pilot"]["cities"])
    pilot = {}
    for cid in pilot_ids:
        country = next((c["country"]["code"] for c in cities if c["id"] == cid), "")
        n, scored = groups(cid, country, same_country)
        pilot[cid] = {"groups": n, "scored": scored}
    jev = {}
    vol = R.WORK / "build_all_dec11" / "volume.csv.gz"
    if vol.exists():
        _c, pile, panels, _s = S.load_inputs()
        size = int(q["draw_items_per_city_month"])
        jev = {
            "draw_items_per_city_month": size,
            "articles": S.jev_items(pile, panels, size, set(rebuild)),
            "cities_read": len({c for (c, _o, _m) in pile if c in rebuild}),
        }
    return {"pilot": pilot, "rebuild": rebuild, "jev": jev}


def step_panel_trial_report(args) -> None:
    t = trial_cfg()
    q = config.load("news_spec")["quote"]
    roles = list(config.load("news_spec")["reference"]["roles"])
    cfgs = {r: role(r) for r in roles}
    answers, failed = R.read_jsonl(ANSWERS), R.read_jsonl(FAILED)
    if not answers:
        raise SystemExit(
            "panel-trial-report: no trial answers in work/news/panel. Run panel-trial first."
        )
    low, high = (str(e) for e in t["efforts"])
    agreement = P.same_answers(answers, low, high)
    costs = P.per_item_costs(answers, failed, cfgs)
    picks = {}
    for r in roles:
        holds = (
            P.lower_effort_holds(
                agreement[r],
                fields=t["decide_fields"],
                min_share=float(t["same_answer_share"]),
                min_both=int(t["min_items_both"]),
            )
            if r in agreement
            else None
        )
        picks[r] = {"lower_effort_holds": holds, "effort": low if holds else high}
    inputs = quote_inputs()
    seed = str(t["seed"])
    plans = {
        "rule": {r: picks[r]["effort"] for r in roles},
        f"all_{low}": dict.fromkeys(roles, low),
        f"all_{high}": dict.fromkeys(roles, high),
    }
    quotes = {}
    scenarios = (
        ("pilot", inputs["pilot"]),
        ("rebuild", {k: v for k, v in inputs["rebuild"].items() if v["enough_outlets"]}),
        ("rebuild_all_55", inputs["rebuild"]),
    )
    for scen, rows in scenarios:
        n_groups = sum(v["groups"] for v in rows.values())
        quotes[scen] = {
            "cities": len(rows),
            "groups": n_groups,
            "groups_from_scores": sum(v["groups"] for v in rows.values() if v["scored"]),
            "cities_scored": sum(1 for v in rows.values() if v["scored"]),
            "by_items_per_group": {
                str(k): {
                    name: P.quote(
                        costs,
                        plan,
                        n_groups * int(k),
                        level=float(q["upper_level"]),
                        draws=int(q["bootstrap_draws"]),
                        seed=seed,
                    )
                    for name, plan in plans.items()
                }
                for k in q["items_per_group"]
            },
        }
    if inputs["jev"]:
        jcfg = role("jev")
        tok = float(q["jev_tokens_per_item"])
        arts = inputs["jev"]["articles"]
        quotes["rebuild"]["jev"] = {
            **inputs["jev"],
            "tokens_per_item": tok,
            "usd": round(arts * tok * P.price(jcfg)[0] / 1e6, 2),
            "fetch_days": {
                k: round(arts / v / 24, 1) for k, v in q["fetch_pages_per_hour"].items()
            },
        }
    versions = sorted({(r["role"], r["effort"], r.get("model_version", "")) for r in answers})
    report = {
        "trial": {
            "items": len(R.read_jsonl(ITEMS)),
            "items_per_city": t["items_per_city"],
            "seed": seed,
            "efforts": [low, high],
            "rule": {
                "fields": t["decide_fields"],
                "same_answer_share": t["same_answer_share"],
                "min_items_both": t["min_items_both"],
            },
            "model_versions": [
                {"role": a, "effort": b, "model_version": c} for a, b, c in versions
            ],
            "failed_reasons": [
                {"role": a, "effort": b, "reason": c, "n": n}
                for (a, b, c), n in Counter(
                    (r["role"], r["effort"], str(r.get("reason", ""))[:60]) for r in failed
                ).most_common(20)
            ],
        },
        "cost": {
            r: {e: {k: v for k, v in c.items() if k != "item_costs"} for e, c in by.items()}
            for r, by in costs.items()
        },
        "same_answer": agreement,
        "effort_picked": picks,
        "quotes": quotes,
        "prices_per_mtok": {r: cfgs[r]["price_per_mtok"] for r in roles},
    }
    REPORT.write_text(dumps(report), encoding="utf-8")
    print(dumps({k: report[k] for k in ("cost", "same_answer", "effort_picked")}))
    print(dumps(quotes))


STEPS = {"panel-trial": step_panel_trial, "panel-trial-report": step_panel_trial_report}
