"""The panel's tie-break design (DECISIONS.md, News method spec, "Tie-break design fixed
before any panel answer"; config/news_spec.yml ``tie_break``).

Two panel models read every item. The third reads an item only where the first two do not give
the same usable answer on a trigger field, plus an audit sample of the rest. The reference
(D1, ``reference.majority``) is then the one the full panel would give, item by item, because
two agreeing models already make the majority and a third answer can neither tie nor overturn
it. What changes is how agreement with the third model is measured: only on the items it read,
so those items are weighted by one over their chance of being read.

Pure functions: no model call, no file or network access.

- ``triggered``: the items the third model must read.
- ``audit``: the audit sample, drawn after the first two models answered, from an order fixed
  by the seed before any answer existed; each item's chance of being read.
- ``design_weights``: the weight of each item the third model read.
- ``agreement``: every pair's kappa, three-model alpha and the share where all three agree,
  each on its own items and weights, with intervals from a bootstrap within groups.
- ``check_design``: the rules ``news_spec.yml`` ``tie_break`` must keep.
"""

from __future__ import annotations

import hashlib
import math
import random
from collections.abc import Hashable, Iterable, Mapping, Sequence

from .reference import _given, cohen_kappa, krippendorff_alpha


def _usable(v, allowed: Iterable | None) -> bool:
    return _given(v) and (allowed is None or v in allowed)


def triggered(
    first: Mapping[Hashable, Mapping | None],
    second: Mapping[Hashable, Mapping | None],
    fields: Sequence[str],
    allowed: Mapping[str, Iterable] | None = None,
    items: Iterable[Hashable] = (),
) -> set:
    """Items where the two models that read everything do not give the same usable answer on
    any of ``fields``. A missing reply, a missing field, "unclear" or a label outside the
    field's list is not a usable answer, so it triggers: the third model must then decide, as
    it would in the full panel. ``first`` and ``second``: item -> answer row (or None). An
    item either model lacks entirely triggers too.

    ``items``: every item of the run. Pass it: an item that both models failed on has no row
    in either answer file, and without the list it would not trigger (break pass,
    2026-12-13)."""
    allowed = allowed or {}
    out = set()
    for item in set(first) | set(second) | set(items):
        a, b = first.get(item) or {}, second.get(item) or {}
        for f in fields:
            ok = None if allowed.get(f) is None else set(allowed[f])
            x, y = a.get(f), b.get(f)
            if not (_usable(x, ok) and _usable(y, ok) and x == y):
                out.add(item)
                break
    return out


def audit_rank(item: Hashable, seed: str) -> str:
    """An item's place in the audit order: fixed by the seed and the item's id alone, so the
    order exists before any model answers and no answer can move an item in it."""
    return hashlib.sha256(f"{seed}|{item}".encode()).hexdigest()


def audit(
    groups: Mapping[Hashable, Sequence[Hashable]],
    trig: Iterable[Hashable],
    *,
    rate: float,
    min_reads: int,
    seed: str,
) -> dict:
    """The audit sample and each item's chance of being read by the third model.

    In each group (a city-language), with T triggered items and U others, the audit takes
    ``a = min(U, max(ceil(rate * U), min_reads - T, 0))`` of the others: ``rate`` of them,
    raised so the group has at least ``min_reads`` items read by the third model (all of them
    when it has fewer). They are the first ``a`` of the others in the seed's order. Given the
    first two models' answers, that is a simple random sample of the others, so each has a
    chance of exactly a / U; a triggered item is read for certain.

    Returns ``audited`` (set), ``read`` (set: triggered or audited), ``chance`` (item -> its
    chance of being read; 0 for an item left unread in a group where a is 0) and ``groups``
    (group -> counts). An item listed in two groups is an error.
    """
    if not (0 <= rate <= 1) or not math.isfinite(rate):
        raise ValueError("audit rate must be between 0 and 1")
    if min_reads < 0:
        raise ValueError("min_reads must be zero or more")
    trig = set(trig)
    seen: set = set()
    audited: set = set()
    chance: dict = {}
    counts: dict = {}
    for g, members in groups.items():
        ids = list(dict.fromkeys(members))
        dup = seen.intersection(ids)
        if dup:
            raise ValueError(f"item {sorted(dup, key=str)[0]!r} is in two groups")
        seen.update(ids)
        t = [i for i in ids if i in trig]
        u = sorted((i for i in ids if i not in trig), key=lambda i: (audit_rank(i, seed), str(i)))
        # A float a hair over a whole number (0.1 * 150 = 15.000000000000002) is that number.
        a = min(len(u), max(math.ceil(rate * len(u) - 1e-9), min_reads - len(t), 0))
        take = u[:a]
        audited.update(take)
        for i in t:
            chance[i] = 1.0
        for i in u:
            chance[i] = a / len(u)
        counts[g] = {"items": len(ids), "triggered": len(t), "audited": a, "read": len(t) + a}
    return {
        "audited": audited,
        "read": audited | (trig & seen),
        "chance": chance,
        "groups": counts,
    }


def design_weights(
    read: Iterable[Hashable],
    chance: Mapping[Hashable, float],
    pool: Mapping[Hashable, float] | None = None,
) -> dict:
    """item -> weight for each item the third model read: its pool weight (1 without one)
    over its chance of being read. An item read with no chance recorded, or a chance of 0,
    is an error: it cannot have been read under the design."""
    out = {}
    for i in read:
        p = chance.get(i)
        if p is None or not (0 < p <= 1):
            raise ValueError(f"item {i!r} was read but its chance of being read is {p!r}")
        w = 1.0 if pool is None else float(pool[i])
        if not math.isfinite(w) or w < 0:
            raise ValueError("a pool weight is negative or not a number")
        out[i] = w / p
    return out


def kish_n(weights: Iterable[float]) -> float | None:
    """The effective number of items behind a weighted figure, (sum w)^2 / sum w^2 (Kish
    1965). It is below the count whenever the weights differ."""
    w = [float(x) for x in weights]
    s2 = sum(x * x for x in w)
    return (sum(w) ** 2 / s2) if s2 > 0 else None


def all_agree_share(
    rows: Sequence[Sequence], weights: Sequence[float] | None = None
) -> tuple[float | None, int]:
    """The weighted share of items where every model gave the same usable answer, over the
    items every model answered; and how many items those are."""
    w = [1.0] * len(rows) if weights is None else [float(x) for x in weights]
    tot = agree = 0.0
    n = 0
    for unit, wi in zip(rows, w, strict=True):
        if not unit or not all(_given(v) for v in unit):
            continue
        n += 1
        tot += wi
        agree += wi if len(set(unit)) == 1 else 0.0
    return (agree / tot if tot > 0 else None), n


def _stats(answers, roles, ids, w_all, w_read, read):
    """Every figure on one list of item ids (repeats allowed, as a bootstrap draws them).
    Pairs come back as (kappa, items both answered, their weights)."""
    out: dict = {}
    for i, r1 in enumerate(roles):
        for r2 in roles[i + 1 :]:
            on_read = roles[2] in (r1, r2)
            w = w_read if on_read else w_all
            both = [
                (answers[x].get(r1), answers[x].get(r2), w[x])
                for x in ids
                if (not on_read or x in read)
                and _given(answers[x].get(r1))
                and _given(answers[x].get(r2))
            ]
            k, n = cohen_kappa([b[0] for b in both], [b[1] for b in both], [b[2] for b in both])
            out[f"{r1}|{r2}"] = (k, n, [b[2] for b in both])
    sel = [x for x in ids if x in read]
    ws = [w_read[x] for x in sel]
    units = [[answers[x].get(r) for r in roles] for x in sel]
    out["alpha"] = krippendorff_alpha(units, ws)
    out["all_agree"] = all_agree_share(units, ws)[0]
    return out


def agreement(
    answers: Mapping[Hashable, Mapping[str, object]],
    roles: Sequence[str],
    *,
    read: Iterable[Hashable],
    chance: Mapping[Hashable, float],
    groups: Mapping[Hashable, Hashable],
    pool: Mapping[Hashable, float] | None = None,
    draws: int = 2000,
    level: float = 0.95,
    seed: str = "",
) -> dict:
    """Agreement on one field under the tie-break design.

    ``answers``: item -> role -> that model's answer on the field (None when it gave none).
    ``roles``: the two models that read everything, then the third. The first two models'
    kappa uses every item with its pool weight; the pairs with the third model, alpha and the
    all-agree share use the items it read, weighted by ``design_weights``.

    Intervals: percentile bootstrap, ``draws`` times, resampling items with replacement within
    each group (``groups``: item -> its city-language group, the strata the items were drawn
    in). Each item keeps whether it was triggered or audited and its weight, so a draw's mix
    of triggered and audited items varies as it would in another sample.

    Not within group x triggered (break pass, 2026-12-13): an item triggers when the first two
    models disagree, so splitting by it fixes their number of disagreements in every draw.
    Simulated (200 samples of 4 groups x 150 items), the first pair's 95% interval then held
    the true kappa 52% of the time and the other figures 90-93%; within groups, 93-97.5%.
    Item counts are counts; ``kish_n`` gives the effective number behind each weighted figure.
    """
    if len(roles) != 3:
        raise ValueError("the tie-break design has three roles: two that read all, then one")
    read = set(read)
    ids = sorted(answers, key=str)
    w_all = {i: (1.0 if pool is None else float(pool[i])) for i in ids}
    w_read = design_weights([i for i in ids if i in read], chance, pool)
    point = _stats(answers, roles, ids, w_all, w_read, read)
    by: dict = {}
    for i in ids:
        if i not in groups:
            raise ValueError(f"item {i!r} has no group")
        by.setdefault(groups[i], []).append(i)
    rng = random.Random(seed)
    boot: dict = {k: [] for k in point}
    for _ in range(draws):
        pick = [x for s in sorted(by, key=str) for x in rng.choices(by[s], k=len(by[s]))]
        st = _stats(answers, roles, pick, w_all, w_read, read)
        for k, v in st.items():
            val = v[0] if isinstance(v, tuple) else v
            if val is not None:
                boot[k].append(val)

    def ci(vals):
        # Undefined in more than half the draws (no variation, too few items): no interval.
        if not vals or len(vals) < draws / 2:
            return None
        vals = sorted(vals)
        last = len(vals) - 1
        return [vals[math.floor((1 - level) / 2 * last)], vals[math.ceil((1 + level) / 2 * last)]]

    out: dict = {"pairs": {}, "items": len(ids), "read": len(read & set(ids))}
    for k, v in point.items():
        if isinstance(v, tuple):
            kap, n, ws = v
            out["pairs"][k] = {
                "kappa": kap,
                "items": n,
                "kish_n": kish_n(ws),
                "interval": ci(boot[k]),
            }
    out["alpha"] = {"value": point["alpha"], "interval": ci(boot["alpha"])}
    out["all_agree"] = {"value": point["all_agree"], "interval": ci(boot["all_agree"])}
    return out


def check_design(spec: Mapping) -> dict:
    """news_spec.yml ``tie_break``, checked against the rules written beside it. Returns it.

    - The two models that read everything and the tie-breaker are the reference panel's three
      roles, each once.
    - The trigger fields are exactly the reference's fields: a field left out would leave a
      split unclear where the full panel breaks it.
    - The audit rate is a share, and the reads per group are at least D4's 50-item line.
    - Every effort is one the client knows.
    - The bootstrap resamples within groups, and has draws, a seed, and the reference interval
      level (``interval.level``).
    """
    from .models import EFFORTS  # noqa: PLC0415

    tb, ref = spec["tie_break"], spec["reference"]
    always, breaker = dict(tb["always"]), dict(tb["tie_breaker"])
    if len(always) != 2 or len(breaker) != 1:
        raise ValueError("tie_break: two roles read everything and one breaks ties")
    roles = list(always) + list(breaker)
    if sorted(roles) != sorted(ref["roles"]) or len(set(roles)) != 3:
        raise ValueError("tie_break: the three roles must be reference.roles, each once")
    if any(e not in EFFORTS for e in [*always.values(), *breaker.values()]):
        raise ValueError("tie_break: an effort the client does not know")
    if sorted(tb["trigger_fields"]) != sorted(ref["fields"]):
        raise ValueError(
            "tie_break.trigger_fields must be reference.fields: a field left out would stay "
            "unclear where the full panel breaks the tie"
        )
    a = tb["audit"]
    rate, reads = float(a["rate"]), int(a["min_reads_per_group"])
    if not (math.isfinite(rate) and 0 <= rate <= 1):
        raise ValueError("tie_break.audit.rate must be between 0 and 1")
    if reads < int(ref["min_pair_items"]):
        raise ValueError("tie_break.audit.min_reads_per_group is under reference.min_pair_items")
    if not str(a.get("seed") or "").strip():
        raise ValueError("tie_break.audit.seed is empty")
    bs = tb.get("bootstrap") or {}
    if bs.get("strata") != "group":
        raise ValueError(
            "tie_break.bootstrap.strata must be group: split by triggered, every draw would keep "
            "the first two models' disagreements fixed and the intervals would be too narrow"
        )
    draws = bs.get("draws")
    if isinstance(draws, bool) or not isinstance(draws, int) or draws < 1:
        raise ValueError("tie_break.bootstrap.draws must be a whole number of draws")
    if float(bs.get("level", float("nan"))) != float(spec["interval"]["level"]):
        raise ValueError("tie_break.bootstrap.level must be the reference interval level")
    if not str(bs.get("seed") or "").strip():
        raise ValueError("tie_break.bootstrap.seed is empty")
    return tb
