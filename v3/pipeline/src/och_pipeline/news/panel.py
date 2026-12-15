"""The reference panel's trial and the quote built from it (news method spec D; DECISIONS.md,
News method spec, "Panel trial at High and Extra").

Three models, one per company, read the same articles at two effort levels. This module holds
the parts with no network and no files: which items the trial reads, what each model is sent,
how a reply is read, what a request may cost at most, how High is compared with Extra, and
how the measured cost per item turns into a quote. ``run_panel`` runs it.
"""

from __future__ import annotations

import json
import random
import re
import statistics
import threading
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence

from . import models
from .coding import LABELS, TONES

FIELDS = ("about_city", "category", "tone")
ABOUT_LEVELS = ("mainly", "partly", "not")
CHOICES = {"about_city": ABOUT_LEVELS, "category": tuple(LABELS), "tone": tuple(TONES)}
# Language groups that never decide a city (news.yml validation: everything outside a city's
# deciding languages is pooled as "other").
NOT_DECIDING = ("other",)


# -- which items ----------
def select_trial(
    items: Iterable[Mapping],
    pages: Mapping[str, Mapping],
    *,
    per_city: int,
    seed: str,
    readable: Callable[[Mapping], bool],
) -> list[dict]:
    """``per_city`` coded items a city, drawn at random with a fixed seed from the items whose
    full-text page could be read, in language groups that decide the city. Every model and
    effort reads the same items. Each row carries what the model is sent (no coder label)."""
    by_city: dict[str, list[dict]] = defaultdict(list)
    seen: set[str] = set()
    for it in items:
        iid = str(it["item_id"])
        if iid in seen or it.get("lang_group") in NOT_DECIDING:
            continue
        page = pages.get(iid)
        if not page or not readable(page):
            continue
        seen.add(iid)
        by_city[str(it["city"])].append(
            {
                "item_id": iid,
                "city": str(it["city"]),
                "city_name": str(it.get("city_name") or it["city"]),
                "outlet_name": str(it.get("outlet_name") or it.get("outlet") or ""),
                "lang_group": str(it.get("lang_group") or ""),
                "headline": str(page.get("title") or ""),
                "text": str(page.get("opening") or ""),
            }
        )
    out: list[dict] = []
    for city in sorted(by_city):
        pool = sorted(by_city[city], key=lambda r: r["item_id"])
        rng = random.Random(f"{seed}|{city}")
        out += sorted(rng.sample(pool, min(per_city, len(pool))), key=lambda r: r["item_id"])
    return out


# -- what is sent, what comes back ----------
def user_message(item: Mapping) -> str:
    """The article as one JSON object: the prompt tells the model which fields are the
    article, so text in them that looks like an instruction stays part of the article."""
    return json.dumps(
        {
            "city": item["city_name"],
            "outlet": item["outlet_name"],
            "headline": item["headline"],
            "text": item["text"],
        },
        ensure_ascii=False,
    )


def parse(text: str) -> dict:
    """The three answers from a reply: one JSON object with ``about_city``, ``category`` and
    ``tone``, each one of the allowed labels (case and spaces ignored). Anything else is a
    reply that cannot be used and raises ``ValueError``. The error never quotes the reply: a
    reply can repeat the article, and the reason is stored and counted in the report."""
    if not isinstance(text, str):
        raise ValueError("reply has no text")
    a, b = text.find("{"), text.rfind("}")
    if a < 0 or b <= a:
        raise ValueError("no JSON object in reply")
    try:
        obj = json.loads(text[a : b + 1])
    except (ValueError, RecursionError) as e:
        raise ValueError("reply is not JSON") from e
    if not isinstance(obj, dict):
        raise ValueError("reply is not a JSON object")
    out = {}
    for field in FIELDS:
        v = obj.get(field)
        v = v.strip().lower().replace(" ", "_") if isinstance(v, str) else v
        if field != "category" and isinstance(v, str):
            v = v.replace("_", " ")
        if v not in CHOICES[field]:
            raise ValueError(f"{field}: not one of the allowed answers")
        out[field] = v
    return out


# The kinds of failure the report may name. A stored reason can hold a provider's error text;
# the public report gets only one of these words, written by this code.
_PARSE_KINDS = (
    "reply has no text",
    "no JSON object in reply",
    "reply is not JSON",
    "reply is not a JSON object",
    *(f"{f}: not one of the allowed answers" for f in FIELDS),
)


def reason_kind(reason: object) -> str:
    """The kind of a stored failure reason, safe for the public report."""
    r = str(reason or "")
    if r.startswith("HTTP 200"):
        return "reply could not be read"
    m = re.match(r"(?:no reply: )?HTTP (\d{3})\b", r)
    if m:
        return ("no reply: HTTP " if r.startswith("no reply") else "HTTP ") + m.group(1)
    m = re.fullmatch(r"no reply: ([A-Za-z][A-Za-z0-9_]{0,40})", r)
    if m:
        return f"no reply: {m.group(1)}"
    if r.startswith("rate limited"):
        return "rate limited"
    for kind in _PARSE_KINDS:
        if r == kind:
            return kind
    return "other"


# -- money ----------
def price(cfg: Mapping) -> tuple[float, float]:
    p = cfg.get("price_per_mtok") or {}
    return float(p.get("input", 0)), float(p.get("output", 0))


def cost_usd(
    cfg: Mapping,
    input_tokens: int,
    output_tokens: int,
    *,
    batch: bool = False,
    cache_write_tokens: int | None = 0,
) -> float:
    """List price of one request; ``batch`` applies the role's batch discount. Input tokens
    billed as a cache write are priced as ``models.cost_usd`` says."""
    return models.cost_usd(
        cfg, input_tokens, output_tokens, batch=batch, cache_write_tokens=cache_write_tokens
    )


def worst_case_usd(cfg: Mapping, system: str, user: str, *, batch: bool = False) -> float:
    """The most one request can cost: every byte sent as an input token (a token is at least
    one byte) at the dearest input price the role has, and the reply at the role's output
    limit (thinking counts as output at all three companies, and the limit covers it).
    ``batch`` applies the role's batch discount."""
    _, pout = price(cfg)
    sent = len(system.encode("utf-8")) + len(user.encode("utf-8"))
    usd = (
        sent / 1e6 * models.input_price(cfg)
        + int(cfg.get("max_output_tokens") or 8000) / 1e6 * pout
    )
    return usd * float(cfg.get("batch_discount") or 1.0) if batch else usd


class Budget:
    """One spending line for a run across threads. A request reserves its worst case before
    it is sent and settles to what it cost when it comes back, so the line holds while
    requests are in flight. ``reserve`` returns False only when even with nothing in flight
    the request would cross the line; otherwise it waits for room."""

    def __init__(self, cap_usd: float, spent_usd: float = 0.0):
        self.cap = float(cap_usd)
        self.spent = float(spent_usd)
        self.held = 0.0
        self._cv = threading.Condition()

    def reserve(self, worst: float) -> bool:
        with self._cv:
            while True:
                if self.spent + worst > self.cap:
                    return False
                if self.spent + self.held + worst <= self.cap:
                    self.held += worst
                    return True
                self._cv.wait(timeout=5)

    def settle(self, worst: float, actual: float) -> None:
        with self._cv:
            self.held = max(0.0, self.held - worst)
            self.spent += actual
            self._cv.notify_all()


class SharedBudget:
    """A run's spending on a line every machine shares (``ledger.SharedLine``). Like
    ``Budget``, a request reserves its worst case before it is sent and settles to its cost;
    the room comes from this run's lease on the line, which grows a block at a time (at least
    ``step_usd``, or just what is missing when a full block will not fit). ``reserve`` returns
    False when the line has no room for the request and nothing of this run is in flight;
    with requests in flight it waits for them to settle."""

    def __init__(self, line, lease_id: str, step_usd: float):
        self.line, self.lease, self.step = line, lease_id, float(step_usd)
        self.leased = 0.0
        self.spent = 0.0
        self.held = 0.0
        self.closed = False
        self._cv = threading.Condition()

    def reserve(self, worst: float) -> bool:
        with self._cv:
            while True:
                if self.closed:
                    return False
                if self.spent + self.held + worst <= self.leased + 1e-9:
                    self.held += worst
                    return True
                need = self.spent + self.held + worst - self.leased
                for ask in dict.fromkeys((max(need, self.step), need)):
                    if self.line.grow(self.lease, ask):
                        self.leased += ask
                        break
                else:
                    if self.held <= 1e-12:
                        return False
                    self._cv.wait(timeout=5)

    def settle(self, worst: float, actual: float) -> None:
        with self._cv:
            self.held = max(0.0, self.held - worst)
            self.spent += actual
            self._cv.notify_all()

    def close(self) -> None:
        """Write this run's spend to the line, which gives the rest of its lease back. A
        request still in flight counts at its worst case. Once only."""
        with self._cv:
            if self.closed:
                return
            self.closed = True
            self._cv.notify_all()
            self.line.close(self.lease, self.spent + self.held)


def lease_spend(rows: Iterable[Mapping], lease_id: str) -> float:
    """What a run spent on one lease, from its folder's journal: each request booked on the
    lease at what it settled to, or at its worst case when it never settled (the run died
    with it in flight)."""
    sent: dict[str, float] = {}
    settled: dict[str, float] = {}
    for r in rows:
        rid = str(r.get("id"))
        if r.get("state") == "sent" and r.get("lease") == lease_id:
            sent[rid] = float(r.get("usd") or 0)
        elif r.get("state") == "settled":
            settled[rid] = float(r.get("usd") or 0)
    return sum(settled.get(rid, worst) for rid, worst in sent.items())


# -- High against Extra ----------
def same_answers(rows: Iterable[Mapping], low: str, high: str) -> dict:
    """For each role and field: items answered at both efforts, and how many of them got the
    same answer."""
    got: dict[tuple, dict] = {}
    for r in rows:
        got[(r["role"], r["effort"], r["item_id"])] = r
    roles = sorted({k[0] for k in got})
    out: dict[str, dict] = {}
    for role in roles:
        ids = sorted({k[2] for k in got if k[0] == role})
        res = {}
        for field in FIELDS:
            both = same = 0
            for iid in ids:
                a, b = got.get((role, low, iid)), got.get((role, high, iid))
                if a and b:
                    both += 1
                    same += a[field] == b[field]
            res[field] = {
                "both": both,
                "same": same,
                "share": round(same / both, 6) if both else None,
            }
        out[role] = res
    return out


def lower_effort_holds(
    agreement: Mapping, *, fields: Sequence[str], min_share: float, min_both: int
) -> bool | None:
    """True when the lower effort gives the higher one's answer often enough on every field
    that decides (the rule fixed before the trial); None when too few items were answered at
    both to tell."""
    if any((agreement[f]["both"] or 0) < min_both for f in fields):
        return None
    return all(agreement[f]["share"] >= min_share for f in fields)


# -- per item cost and the quote ----------
def per_item_costs(
    rows: Iterable[Mapping], failed: Iterable[Mapping], cfgs: Mapping[str, Mapping]
) -> dict:
    """Cost per answered item for each role and effort, at the price paid (standard) and at the
    batch price, with the token counts behind it. A failed request that was billed counts
    toward the cost of the items that were answered."""
    acc: dict[tuple, dict] = defaultdict(
        lambda: {
            "answered": 0,
            "failed": 0,
            "usd": 0.0,
            "tin": [],
            "tout": [],
            "secs": [],
            "items": [],
        }
    )
    for r in rows:
        a = acc[(r["role"], r["effort"])]
        a["answered"] += 1
        a["usd"] += float(r["cost_usd"])
        a["tin"].append(int(r["input_tokens"]))
        a["tout"].append(int(r["output_tokens"]))
        a["secs"].append(float(r.get("seconds") or 0))
        a["items"].append(float(r["cost_usd"]))
    for r in failed:
        a = acc[(r["role"], r["effort"])]
        a["failed"] += 1
        a["usd"] += float(r.get("cost_usd") or 0)
    out: dict[str, dict] = defaultdict(dict)
    for (role, effort), a in sorted(acc.items()):
        cfg = cfgs[role]
        n = a["answered"]
        disc = float(cfg.get("batch_discount") or 1.0)
        per = a["usd"] / n if n else None
        out[role][effort] = {
            "answered": n,
            "failed": a["failed"],
            "usd_spent": round(a["usd"], 6),
            "usd_per_item": round(per, 6) if per is not None else None,
            "usd_per_item_batch": round(per * disc, 6) if per is not None else None,
            "mean_input_tokens": round(statistics.mean(a["tin"]), 1) if n else None,
            "mean_output_tokens": round(statistics.mean(a["tout"]), 1) if n else None,
            "max_output_tokens_seen": max(a["tout"]) if n else None,
            "median_seconds": round(statistics.median(a["secs"]), 1) if n else None,
            "item_costs": a["items"],
        }
    return out


def mean_upper(values: Sequence[float], *, level: float, draws: int, seed: str) -> float:
    """An upper bound for the mean cost per item: the ``level`` quantile of the bootstrap
    distribution of the mean (seeded, so the quote can be rebuilt)."""
    if not values:
        raise ValueError("no costs")
    rng = random.Random(seed)
    n = len(values)
    means = sorted(sum(rng.choice(values) for _ in range(n)) / n for _ in range(draws))
    return means[min(draws - 1, int(level * draws))]


def quote(
    costs: Mapping[str, Mapping],
    plan: Mapping[str, str],
    items: int,
    *,
    level: float,
    draws: int,
    seed: str,
) -> dict:
    """Panel cost for ``items`` items: every role at the effort ``plan`` names, at the batch
    price. ``usd`` uses the measured mean cost per item, ``usd_upper`` the bootstrap bound.
    Roles with no measured cost are listed in ``missing`` and left out of both sums."""
    usd = upper = 0.0
    missing = []
    for role, effort in sorted(plan.items()):
        c = (costs.get(role) or {}).get(effort)
        if not c or not c["answered"]:
            missing.append(role)
            continue
        ratio = c["usd_per_item_batch"] / c["usd_per_item"] if c["usd_per_item"] else 0.0
        # The failed requests' cost spread over the answered items, as in usd_per_item.
        overhead = c["usd_spent"] / sum(c["item_costs"]) if sum(c["item_costs"]) else 1.0
        usd += c["usd_per_item_batch"] * items
        upper += (
            mean_upper(c["item_costs"], level=level, draws=draws, seed=f"{seed}|{role}|{effort}")
            * overhead
            * ratio
            * items
        )
    return {"items": items, "usd": round(usd, 2), "usd_upper": round(upper, 2), "missing": missing}
