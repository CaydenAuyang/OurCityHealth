"""Steps for the reference panel's trial (news method spec D; DECISIONS.md, News method spec,
"Panel trial at High and Extra", written before any panel answer existed).

``news panel-trial --approved-usd N --line NAME``: each panel model (models.yml ``ref_a``,
``ref_b``, ``ref_c``) reads the same trial items once at each effort in news_spec.yml
``trial.efforts``.
Items: ``trial.items_per_city`` coded items a pilot city, drawn with a fixed seed from those
whose full text the Jev pilot could read (``work/news/jev/items_B.jsonl`` and
``pages_full.jsonl``, pulled from the private bucket). Spend: one line, the smaller of
``--approved-usd`` and ``trial.max_usd``, kept in the private bucket under ``--line`` and
shared by every machine that runs with that name (``ledger``), so the cap counts spend on all
of them. A run leases blocks of the line and books each request against its lease at its worst
case in ``trial_spend.jsonl`` before it is sent; the booking is settled to what the request
cost once its outcome is stored, so a run that dies with requests in flight leaves them
counted at their worst case. When a run ends it writes what it spent, which gives the rest of
its lease back; a lease left open by a run that died stays counted at its whole block (the
next run on the same folder marks it closed at that block). A run stopped halfway (Ctrl-C, an
error) sends no request that had not started. A run that stops can be started again: items already
answered, or failed at a cost, are not asked again; a failure that cost nothing (a refused
request, a rate limit) is. Spend from runs that used no line (before 2026-12-14) is on no
line: a line starts at zero.
Answers and failures go to ``work/news/panel/`` (git-ignored); they hold labels, token counts
and failure reasons, never article or reply text. ``trial_items.jsonl`` there holds the
articles sent.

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
import math
import threading
import time
import uuid
from collections import Counter

from .. import config
from ..jsonio import dumps
from . import ledger as L
from . import panel as P
from . import run as R
from .models import (
    GATEWAY_TIMEOUTS,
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
SPEND = PANEL_DIR / "trial_spend.jsonl"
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


def _rows(path) -> list[dict]:
    """A jsonl file of this step. A last line cut off by a run that died while writing it is
    left out (``_repair`` removes it before the next run appends); any other bad line stops."""
    if not path.exists():
        return []
    text = path.read_text("utf-8")
    lines = text.split("\n")
    cut = lines.pop() if not text.endswith("\n") else ""
    rows = [json.loads(x) for x in lines if x.strip()]
    if cut.strip():
        try:
            rows.append(json.loads(cut))
        except ValueError:
            pass
    return rows


def _repair(path) -> None:
    """Remove a last line cut off by a run that died while writing it, so the next line
    appended starts on a line of its own. Its request is still booked (``open_bookings``)."""
    if not path.exists():
        return
    data = path.read_bytes()
    if not data or data.endswith(b"\n"):
        return
    keep = data[: data.rfind(b"\n") + 1]
    print(f"panel-trial: {path.name} ended in a cut-off line (a run died writing it); removed it")
    path.write_bytes(keep)


def open_bookings(rows) -> tuple[int, float]:
    """Requests booked before they were sent whose outcome was never stored: the run died
    with them in flight. Each may have been answered and billed, so it counts at the worst
    case it was booked at."""
    sent: dict[str, float] = {}
    for r in rows:
        if r.get("state") == "sent":
            sent[str(r.get("id"))] = float(r.get("usd") or 0)
        elif r.get("state") == "settled":
            sent.pop(str(r.get("id")), None)
    return len(sent), sum(sent.values())


def _amount(value) -> float:
    """The approved amount as a number of dollars. ``nan`` compares false with everything, so
    as a line it would hold nothing back (the run would wait forever); ``inf`` is no amount."""
    if value is None or isinstance(value, bool):
        raise SystemExit(
            "panel-trial needs --approved-usd (dollars Cayden approved). Nothing sent."
        )
    try:
        usd = float(value)
    except (TypeError, ValueError):
        usd = float("nan")
    if not math.isfinite(usd) or usd <= 0:
        raise SystemExit(
            f"--approved-usd must be a positive number of dollars, not {value!r}: the amount "
            "Cayden approved. Nothing sent."
        )
    return usd


class _Writer:
    def __init__(self):
        self.lock = threading.Lock()

    def add(self, path, row: dict) -> None:
        with self.lock, path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            fh.flush()


def _line_store(name: str):
    """The shared spending line's object in the private bucket (tests put a fake here)."""
    return L.bucket_store(name)


# A run's lease on the shared line grows by this share of the line's cap at a time: small
# enough that an idle block held by one machine does not stop another for long, large enough
# that the line's object is written a few dozen times a run, not once per request.
LEASE_SHARE = 0.05


def close_dead_leases(line, spend_rows) -> list[tuple[str, float]]:
    """Close this folder's leases left open by runs that died, each at its whole block, or at
    what this folder's journal says it spent if that is more.

    Not at the journal's figure alone (break pass, 2026-12-13): the journal is a local file
    that can lose rows the line never saw. It can be deleted while the hidden folder id stays
    (``rm work/news/panel/*``), put back from an older copy by ``news sync --pull``, or belong
    to a copied folder that kept the same id while the first folder's run is still spending
    inside its block. Closed from such a journal, a lease would hand back dollars that were
    spent. A run never spends past its block without a grow the line granted, so the whole
    block is always at least what it spent. The cost: a run killed outright leaves the unused
    part of its block counted: at most one step of the line (``LEASE_SHARE`` of the cap) plus
    the worst cases of about one request per worker."""
    state = line.state()
    out = []
    for lease in state["leases"]:
        if lease["folder"] != line.folder or lease.get("spent") is not None:
            continue
        usd = max(float(lease["usd"]), P.lease_spend(spend_rows, lease["id"]))
        line.close(lease["id"], usd)
        out.append((lease["id"], usd))
    return out


def step_panel_trial(args) -> None:
    t = trial_cfg()
    approved = _amount(args.approved_usd)
    line_name = getattr(args, "line", None)
    if not line_name:
        raise SystemExit(
            "panel-trial needs --line NAME: the spending line in the private bucket that every "
            "machine on this approval shares, so the cap counts spend on all of them. Nothing "
            "sent."
        )
    max_usd = float(t["max_usd"])
    if not math.isfinite(max_usd) or max_usd <= 0:
        raise SystemExit("news_spec.yml trial.max_usd must be a positive number. Nothing sent.")
    cap = min(approved, max_usd)
    roles = _roles(args)
    efforts = [str(e) for e in t["efforts"]]
    system = PROMPT.read_text("utf-8")
    timeout = float(t.get("timeout_s") or 600)
    with _one_run():
        for path in (ANSWERS, FAILED, SPEND):
            _repair(path)
        items = trial_items(t)
        answers, failed = _rows(ANSWERS), _rows(FAILED)
        line = L.SharedLine(_line_store(line_name), line_name, cap, L.folder_id(PANEL_DIR))
        for lease, usd in close_dead_leases(line, _rows(SPEND)):
            print(f"  closed lease {lease[:8]} of a run on this folder that died: ${usd:.4f}")
        # A failure that cost nothing (refused before it was answered) is asked again.
        done = {(r["role"], r["effort"], r["item_id"]) for r in answers}
        done |= {
            (r["role"], r["effort"], r["item_id"])
            for r in failed
            if float(r.get("cost_usd") or 0) > 0
        }
        lost_n, lost_usd = open_bookings(_rows(SPEND))
        state = line.state()
        budget = P.SharedBudget(line, uuid.uuid4().hex, LEASE_SHARE * cap)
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
        others = sum(
            float(x["usd"])
            for x in state["leases"]
            if x.get("spent") is None and x["folder"] != line.folder
        )
        print(
            f"panel-trial: {len(items)} items, roles {', '.join(roles)}, efforts "
            f"{', '.join(efforts)}; {len(todo)} requests to send; line {line_name}: "
            f"${state['committed_usd']:.4f} of ${cap:.2f} committed on every machine"
            + (f" (${others:.4f} held by runs on other folders)" if others else "")
        )
        if lost_n:
            print(
                f"  {lost_n} request(s) from a run that died in flight are counted at their "
                f"worst case, ${lost_usd:.4f}"
            )
        for r, why in stopped.items():
            print(f"  {r}: not run ({why})")
        out = _Writer()
        flags = {"budget": False}
        stop_lock = threading.Lock()
        # Set when the run stops halfway (Ctrl-C, or an error in any request): no request that
        # has not started is sent after it (break pass, 2026-12-13).
        halt = threading.Event()

        def one(r: str, e: str, it: dict) -> None:
            with stop_lock:
                if r in stopped or flags["budget"] or halt.is_set():
                    return
            client = clients[(r, e)]
            user = P.user_message(it)
            worst = P.worst_case_usd(client.cfg, system, user)
            if not budget.reserve(worst):
                with stop_lock:
                    flags["budget"] = True
                return
            if halt.is_set():
                budget.settle(worst, 0.0)
                return
            base = {
                "item_id": it["item_id"],
                "city": it["city"],
                "lang_group": it["lang_group"],
                "role": r,
                "effort": e,
            }
            # Booked at its worst case before it is sent. Until its outcome is stored the
            # request counts at that worst case, here and in any later run.
            booking = uuid.uuid4().hex
            try:
                out.add(
                    SPEND,
                    {
                        "id": booking,
                        "state": "sent",
                        **base,
                        "usd": round(worst, 6),
                        "line": line_name,
                        "lease": budget.lease,
                    },
                )
            except BaseException:
                # Not booked, so not sent: give the reservation back, or the other requests
                # would wait for it forever.
                budget.settle(worst, 0.0)
                raise
            cost, stored = worst, False

            def failed_row(cost_usd: float, reason: str) -> None:
                out.add(FAILED, {**base, "cost_usd": round(cost_usd, 6), "reason": reason[:200]})

            try:
                for attempt in range(RATE_LIMIT_TRIES):
                    t0 = time.monotonic()
                    try:
                        reply = client.complete(system, user, timeout=timeout)
                        break
                    except RateLimited as rl:
                        # A gateway timeout may have been answered and billed: not sent again.
                        if rl.status in GATEWAY_TIMEOUTS or attempt == RATE_LIMIT_TRIES - 1:
                            raise
                        time.sleep(rl.retry_after)
                secs = round(time.monotonic() - t0, 2)
                # Priced from its token counts only when they are whole numbers and both are
                # there (an answer has output); otherwise at its worst case, so the line holds.
                metered = bool(reply.metered and reply.input_tokens > 0 and reply.output_tokens > 0)
                cost = (
                    P.cost_usd(
                        client.cfg,
                        reply.input_tokens,
                        reply.output_tokens,
                        cache_write_tokens=reply.cache_write_tokens,
                    )
                    if metered
                    else worst
                )
                row = {
                    **base,
                    "model_version": str(reply.model_version)[:100],
                    "input_tokens": reply.input_tokens,
                    "output_tokens": reply.output_tokens,
                    **(
                        {"cache_write_tokens": reply.cache_write_tokens}
                        if reply.cache_write_tokens is not None
                        else {}
                    ),
                    "metered": metered,
                    "cost_usd": round(cost, 6),
                    "seconds": secs,
                    "stop": str(reply.stop)[:40],
                }
                try:
                    parsed = P.parse(reply.text)
                except ValueError as bad:
                    out.add(FAILED, {**row, "reason": str(bad)[:200]})
                else:
                    out.add(ANSWERS, {**row, **parsed})
                stored = True
            except STOPS_ROLE as err:
                # Refused before it was answered: costs nothing, and the item is asked again
                # on a later run.
                cost, stored = 0.0, True
                with stop_lock:
                    stopped.setdefault(r, f"{type(err).__name__}: {str(err)[:200]}")
            except RateLimited as err:
                if err.status in GATEWAY_TIMEOUTS:
                    cost = worst
                    failed_row(cost, f"no reply: HTTP {err.status}")
                else:
                    cost = 0.0
                    failed_row(cost, "rate limited")
                stored = True
            except ModelError as err:
                # A 200 whose body could not be read was billed; anything else was refused
                # before it was answered and costs nothing.
                cost = worst if str(err).startswith("HTTP 200") else 0.0
                failed_row(cost, str(err))
                stored = True
            except Exception as err:  # noqa: BLE001
                # Sent and no reply read: a timeout, a dropped connection, a body cut off
                # halfway. It may have been answered and billed, so it counts at its worst
                # case. Only the error's name is kept: its text can hold the request.
                cost = worst
                failed_row(cost, f"no reply: {type(err).__name__}")
                stored = True
            finally:
                # A run that dies here (a kill) leaves the booking open at its worst case.
                if stored:
                    out.add(SPEND, {"id": booking, "state": "settled", "usd": round(cost, 6)})
                budget.settle(worst, cost)

        pool = cf.ThreadPoolExecutor(max_workers=int(t.get("workers") or 6))
        try:
            try:
                for f in cf.as_completed([pool.submit(one, *task) for task in todo]):
                    f.result()
            except BaseException:
                # Stopped halfway: requests not started are dropped; those already sent finish
                # and are booked. Leaving the pool without this would send every queued one.
                halt.set()
                pool.shutdown(wait=True, cancel_futures=True)
                raise
            pool.shutdown(wait=True)
        finally:
            # Gives the unused part of this run's lease back to the line. If this write fails
            # the lease stays open at its whole block until the next run on this folder.
            budget.close()
        answers, failed = _rows(ANSWERS), _rows(FAILED)
        got = Counter((r["role"], r["effort"]) for r in answers)
        bad = Counter((r["role"], r["effort"]) for r in failed)
        for r in roles:
            for e in efforts:
                print(f"  {r} {e}: {got[(r, e)]} answered, {bad[(r, e)]} failed")
        for r, why in stopped.items():
            print(f"  {r}: stopped ({why})")
        after = line.state()
        print(
            f"this run spent ${budget.spent:.4f}; line {line_name}: "
            f"${after['committed_usd']:.4f} of ${cap:.2f} committed on every machine"
        )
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
    answers, failed = _rows(ANSWERS), _rows(FAILED)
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
            "items": len(_rows(ITEMS)),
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
            # Kinds only, in words this code wrote: a stored reason can hold provider text.
            "failed_reasons": [
                {"role": a, "effort": b, "reason": c, "n": n}
                for (a, b, c), n in Counter(
                    (r["role"], r["effort"], P.reason_kind(r.get("reason"))) for r in failed
                ).most_common(20)
            ],
            "unsettled_requests": dict(
                zip(("n", "usd_at_worst_case"), open_bookings(_rows(SPEND)), strict=True)
            ),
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
