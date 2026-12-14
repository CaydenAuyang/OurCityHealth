"""One check of the tuned Jev against the model panel (DECISIONS.md, "One check of the tuned
Jev (2026-12-14)"; config/news_spec.yml ``jev_check``).

Everything here was written before any panel answer, and before any answer of the tuned Jev,
existed on an item of the check's sample. Pure functions: no model call, no file or network
access. The steps that read the pool, fetch pages and write files are in ``run_jev_check.py``.

1. **The version under check** is frozen by a fingerprint: the sha256 of the questions as
   sent, the rule for what the model reads, and the model. ``fingerprint`` gives it;
   the steps refuse to go on when the config no longer gives the committed one.
2. **The sample.** Per city and language group, a fixed line of draws. Each draw picks a
   month, then one of the outlets present that month, then one of that outlet's articles of
   that month, each at random from a hash of the seed, the group and the draw's number. That
   is how the site's line weights articles (every outlet present counts the same within a
   month, every month the same), so each draw counts the same in every figure and no weights
   are estimated afterwards. The sample is the first ``need`` different readable articles in
   the line; an article drawn again before the sample is full counts as often as it was
   drawn (``hits``).
3. **The pass line**: ``group_result``, ``city_passes`` and ``check_passes``.
   ``stage_one`` and ``stop_decision``: the same line read after the first of two stages,
   to see whether the check can still pass before the tie-breaker is paid for.
4. **What the line can show** at a given sample size: ``power``.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
from collections import Counter, defaultdict
from collections.abc import Hashable, Iterable, Mapping, Sequence

import numpy as np

from . import reference as REF
from . import tiebreak
from .jev_tune import CUT_LABELS, ISSUES, cut
from .panel import CHOICES as PANEL_CHOICES

READABLE = "readable"
# What Jev's about-city answers are called once parsed (``jev.parse``): "yes" is "mainly
# about the city". The panel's levels are in news_spec.yml reference.about_city_levels.
JEV_MAINLY = ("yes",)
PANEL_MAINLY = ("mainly",)
NO_ANSWER = "(no usable answer)"


# -- (1) the version under check -------------------------------------------------------------
def fingerprint(parts: object) -> str:
    """sha256 of ``parts`` written as JSON with sorted keys and no spacing, so the same
    content gives the same fingerprint on every machine."""
    text = json.dumps(parts, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def version_parts(
    *, questions: Mapping, words: int, input_fields: Sequence[str], model: Mapping
) -> dict:
    """What makes the version: the three questions as the API takes them (built with
    ``{city}`` in place of the city's name), what the model reads about an article, and the
    model. A change to any of them changes the fingerprint."""
    if isinstance(words, bool) or not isinstance(words, int) or words < 1:
        raise ValueError("the version reads a whole number of words, 1 or more")
    return {
        "questions": questions,
        "input": {
            "fields": list(input_fields),
            "text": "the page's text from its start, cut at `words` words; two CJK "
            "characters count as one word",
            "words": words,
        },
        "model": {k: model[k] for k in ("role", "api", "endpoint", "model")},
    }


# -- (2) the sample ----------------------------------------------------------------------------
def group_key(city: str, lang_group: str) -> str:
    return f"{city}|{lang_group}"


def _pick(seed: str, group: str, t: int, what: str, n: int) -> int:
    """A place in a list of ``n``, from the seed, the group, the draw's number and which
    choice this is. A 256-bit hash taken modulo ``n``: with lists of at most a few hundred
    thousand entries the chances differ from equal by less than 1 in 10^70."""
    h = hashlib.sha256(f"{seed}|{group}|{t}|{what}".encode()).digest()
    return int.from_bytes(h, "big") % n


def draw_order(
    pool: Iterable[Mapping],
    eligible: Iterable[Hashable],
    *,
    seed: str,
    group: str,
    draws: int,
) -> list[dict]:
    """The group's line of draws. ``pool``: every labeled item of the group (``item_id``,
    ``outlet``, ``month``); ``eligible``: the ids that may be sampled (the pool without the
    items an earlier run used). Months and the outlets present in each come from the whole
    pool, so an outlet-month keeps its place in the line even when some of its articles were
    used before; a draw that lands on an outlet-month with no eligible article left is void
    (``item_id`` None) and is counted.

    The line depends only on the seed, the group's name and the pool: the same files give
    the same line on any machine and any Python."""
    if isinstance(draws, bool) or not isinstance(draws, int) or draws < 1:
        raise ValueError("draws must be a whole number, 1 or more")
    if not str(seed).strip():
        raise ValueError("the sample seed is empty")
    ok = set(eligible)
    present: dict[str, set] = defaultdict(set)
    cell: dict[tuple, list] = defaultdict(list)
    seen: set = set()
    for it in pool:
        i, o, m = it["item_id"], str(it["outlet"]), str(it["month"])
        if i in seen:
            raise ValueError(f"item {i!r} is in the pool twice")
        seen.add(i)
        present[m].add(o)
        if i in ok:
            cell[(m, o)].append(i)
    if not present:
        raise ValueError(f"group {group!r} has no pool items")
    months = sorted(present)
    outlets = {m: sorted(present[m]) for m in months}
    for ids in cell.values():
        ids.sort(key=str)
    rows = []
    for t in range(draws):
        m = months[_pick(seed, group, t, "month", len(months))]
        o = outlets[m][_pick(seed, group, t, "outlet", len(outlets[m]))]
        ids = cell.get((m, o)) or []
        i = ids[_pick(seed, group, t, "article", len(ids))] if ids else None
        rows.append({"group": group, "t": t, "month": m, "outlet": o, "item_id": i})
    return rows


def plain_effective_share(pool: Iterable[Mapping], eligible: Iterable[Hashable]) -> float | None:
    """What a plain random sample of the group's eligible articles would be worth once it is
    weighted to the site's line: the share of its articles that its weighted figures would
    effectively rest on (Kish: 1 / (1 + the squared relative spread of the weights)). Each
    article's weight is 1 / (eligible articles of its outlet-month x outlets present that
    month); months count the same. 1.0 when every article would weigh the same."""
    ok = set(eligible)
    present: dict[str, set] = defaultdict(set)
    cell: Counter = Counter()
    for it in pool:
        present[str(it["month"])].add(str(it["outlet"]))
        if it["item_id"] in ok:
            cell[(str(it["month"]), str(it["outlet"]))] += 1
    n = sum(cell.values())
    if not n:
        return None
    # Every article of a cell has the weight 1 / (k x outlets): k articles add 1 / outlets to
    # the sum of weights and 1 / (k x outlets^2) to the sum of their squares.
    s1 = sum(1.0 / len(present[m]) for (m, _o) in cell)
    s2 = sum(1.0 / (k * len(present[m]) ** 2) for (m, _o), k in cell.items())
    return s1 * s1 / (n * s2)


def order_hash(rows: Iterable[Mapping]) -> str:
    """sha256 over the draws of every group (group, number, month, outlet, article), in
    group and draw order. It names the frozen line without showing an article."""
    h = hashlib.sha256()
    for r in sorted(rows, key=lambda r: (str(r["group"]), int(r["t"]))):
        h.update(
            f"{r['group']}\t{r['t']}\t{r['month']}\t{r['outlet']}\t{r['item_id'] or ''}\n".encode()
        )
    return h.hexdigest()


def _checked_line(order: Sequence[Mapping]) -> None:
    for k, r in enumerate(order):
        if int(r["t"]) != k:
            raise ValueError("the draws of a group must be given whole and in order, from 0")


def to_fetch(
    order: Sequence[Mapping],
    state: Mapping[Hashable, str],
    *,
    need: int,
    assumed_readable: float,
) -> list:
    """The articles to ask for next, in the line's order. ``state``: article -> ``READABLE``
    or the reason it is not (an article with no entry has not been asked for yet).

    Walks the line until the readable articles found so far, plus ``assumed_readable`` of
    those not asked for yet, reach ``need``. Asking for a few more than turn out to be needed
    is harmless: the sample is the first ``need`` readable in the line whatever was fetched
    beyond them. Empty when the sample is already settled or the line has run out."""
    if not (0 < assumed_readable <= 1):
        raise ValueError("assumed_readable must be above 0 and at most 1")
    _checked_line(order)
    got: set = set()
    unknown: list = []
    seen_unknown: set = set()
    for r in order:
        i = r["item_id"]
        if i is None:
            continue
        s = state.get(i)
        if s is None:
            if i not in seen_unknown:
                seen_unknown.add(i)
                unknown.append(i)
        elif s == READABLE:
            got.add(i)
            if len(got) >= need and not unknown:
                return []
        if unknown and len(got) + assumed_readable * len(unknown) >= need:
            break
    return unknown


def take(order: Sequence[Mapping], state: Mapping[Hashable, str], *, need: int) -> dict:
    """The group's sample from its line and what the fetch found.

    Walks the line. A void draw and a draw of an unreadable article are counted and passed
    over. The walk ends at the draw where the ``need``-th different readable article first
    appears. ``hits`` counts how often each sampled article was drawn up to there: every draw
    is one unit of the site's weighting, so an article drawn twice counts twice.

    ``complete`` is False when the line ran out first (``short``: how many are missing) or
    when the walk met an article that has not been asked for yet (``waiting``: those met
    before the sample could be settled); nothing may be frozen then."""
    if isinstance(need, bool) or not isinstance(need, int) or need < 1:
        raise ValueError("need must be a whole number, 1 or more")
    _checked_line(order)
    hits: Counter = Counter()
    first: dict = {}
    reasons: Counter = Counter()
    unreadable: set = set()
    void = used = 0
    waiting: list = []
    done = False
    for r in order:
        used = int(r["t"]) + 1
        i = r["item_id"]
        if i is None:
            void += 1
            continue
        s = state.get(i)
        if s is None:
            if i not in waiting:
                waiting.append(i)
            continue
        if s != READABLE:
            reasons[s] += 1
            unreadable.add(i)
            continue
        hits[i] += 1
        first.setdefault(i, int(r["t"]))
        if len(hits) >= need:
            done = True
            break
    complete = done and not waiting
    readable_draws = sum(hits.values())
    return {
        "complete": complete,
        "hits": dict(hits),
        "first_draw": first,
        "draws_used": used,
        "void_draws": void,
        "unreadable_draws": dict(sorted(reasons.items())),
        "unreadable_articles": len(unreadable),
        "readable_draws": readable_draws,
        "repeat_draws": readable_draws - len(hits),
        "kish_n": tiebreak.kish_n(hits.values()) if hits else None,
        "short": 0 if done else need - len(hits),
        "waiting": waiting,
    }


def text_hash(title: str, summary: str, text: str) -> str:
    """sha256 of what was read from one page: its title, its own summary line and its text."""
    h = hashlib.sha256()
    for part in (title, summary, text):
        b = (part or "").encode("utf-8")
        h.update(len(b).to_bytes(8, "big"))
        h.update(b)
    return h.hexdigest()


def sample_hash(rows: Iterable[Mapping]) -> str:
    """sha256 over the frozen sample: every article's group, id, hits and text hash, sorted.
    A sample with one article swapped, one count changed or one page fetched again with
    other text gives another hash."""
    h = hashlib.sha256()
    for r in sorted(rows, key=lambda r: (str(r["group"]), str(r["item_id"]))):
        h.update(f"{r['group']}\t{r['item_id']}\t{int(r['hits'])}\t{r['text_sha256']}\n".encode())
    return h.hexdigest()


def mix(rows: Iterable[tuple[str, float]], labels: Sequence[str] = CUT_LABELS) -> dict[str, float]:
    """Shares of ``labels`` over (label, weight) rows; labels outside the list are refused."""
    tot: Counter = Counter()
    for lab, w in rows:
        if lab not in labels:
            raise ValueError(f"unknown label {lab!r}")
        tot[lab] += float(w)
    s = sum(tot.values())
    return {lab: (tot[lab] / s if s else 0.0) for lab in labels}


# -- (3) the pass line -------------------------------------------------------------------------
def cut_panel(panel: Mapping[Hashable, Mapping[str, Mapping | None]]) -> dict:
    """The panel's answers with the category cut to the site's labels (the 13 codebook labels
    to the nine published issues, ``other_civic`` and ``not_civic``), before any majority. A
    category outside the codebook stays as it is, so it counts as no answer downstream."""
    out: dict = {}
    for item, by_role in panel.items():
        out[item] = {}
        for role, row in by_role.items():
            if not row:
                out[item][role] = row
                continue
            try:
                c = cut(row.get("category"))
            except ValueError:
                c = row.get("category")
            out[item][role] = {**row, "category": c}
    return out


def _interval(values: list, level: float, draws: int) -> list | None:
    """Percentile interval; none when the figure was undefined in more than half the draws."""
    if not values or len(values) < draws / 2:
        return None
    values = sorted(values)
    last = len(values) - 1
    return [
        values[math.floor((1 - level) / 2 * last)],
        values[math.ceil((1 + level) / 2 * last)],
    ]


def _reading(value: float | None, interval: list | None, line: float) -> str:
    """How a figure stands against its line once its interval is looked at: ``clear pass``
    (the whole interval at or over the line), ``clear fail`` (the whole interval under it),
    else ``within noise``. The verdict itself uses the figure alone, as every gate does."""
    if value is None or interval is None:
        return "not measured"
    if interval[0] >= line:
        return "clear pass"
    if interval[1] < line:
        return "clear fail"
    return "within noise"


def _usable(row: Mapping | None, field: str, ok: Sequence[str]):
    """A panel model's answer on ``field`` when it is one of the field's labels, else None."""
    v = (row or {}).get(field)
    return v if v in ok else None


def _jev_scores(hits, jev, ref, rules) -> dict:
    """Jev against the reference on one list of articles with their hits as weights."""
    w = {i: float(h) for i, h in hits.items()}
    about = REF.about_city_scores(
        {i: (jev.get(i) or {}).get("about_city") for i in hits},
        {i: ref[i]["about_city"] for i in hits},
        positive_pred=JEV_MAINLY,
        positive_ref=PANEL_MAINLY,
        weights=w,
    )
    cat = REF.category_scores(
        {i: (jev.get(i) or {}).get("category") for i in hits},
        {i: ref[i]["category"] for i in hits},
        CUT_LABELS,
        rules["category"],
        weights=w,
    )
    return {"about_city": about, "category": cat}


def group_result(
    *,
    hits: Mapping[Hashable, int],
    jev: Mapping[Hashable, Mapping | None],
    panel: Mapping[Hashable, Mapping[str, Mapping | None]],
    read: Iterable[Hashable],
    chance: Mapping[Hashable, float],
    spec: Mapping,
    group: str = "",
) -> dict:
    """One city-language group against the pass line (DECISIONS.md, "The pass line").

    ``hits``: the group's frozen sample, article -> times drawn. ``jev``: article -> the
    tuned Jev's parsed answer (``category`` on the site's 11 labels, ``about_city`` as
    ``jev.parse`` gives it); an article whose reply could not be used has a row with
    ``category`` and ``about_city`` set to ``NO_ANSWER``; an article with no row has not been
    asked yet. ``panel``: article -> role -> the panel model's answer row; a role has an
    entry for every article it was asked about (None where it gave no usable reply) and none
    for an article it was not asked about. ``read`` and ``chance``: which articles the
    tie-breaker was asked about and each article's chance of that (``tiebreak.audit``).

    Which articles the tie-breaker has to read is worked out here, from the answers of the
    two models that read everything and the design's own audit order: the ones where those
    two do not give the same usable answer on a trigger field (on the labels as given, before
    the cut), and the audit's. Once all of them have been asked, ``read`` and ``chance`` must
    be what the design gives for these answers, or the call is refused: every figure with the
    tie-breaker in it is weighted by them. Entries for articles of other groups are ignored.

    The group passes when all of these hold:

    - it is finished: every sampled article has a Jev row, the two models that read
      everything were asked about it, and the tie-breaker was asked about every article the
      design gives it (break pass, 2026-12-14: an article the two differ on has no reference
      until the third has read it and drops out of Jev's figures, so a group judged before
      then is judged on its easy articles);
    - the panel is trusted there on about-city and on category (D4: every pair of panel
      models at kappa ``min_pair_kappa`` or more on at least ``min_pair_items`` articles both
      answered), with the category on the site's 11 labels;
    - Jev's "mainly about the city" has precision and recall of ``checks.about_city`` or
      more against the panel's reference;
    - every published issue with at least ``min_reference_items`` reference articles has a
      one-against-the-rest kappa of ``min_kappa`` or more, and at least one issue is judged.

    Each figure also carries a bootstrap interval (articles resampled with their hits and
    their panel answers) and how it reads against its line. Those do not decide."""
    jc = spec["jev_check"]
    roles = [*spec["tie_break"]["always"], *spec["tie_break"]["tie_breaker"]]
    rules = spec["checks"]
    ids = sorted(hits, key=str)
    if not ids:
        raise ValueError(f"group {group!r} has no sample")
    cutp = cut_panel({i: panel.get(i) or {} for i in ids})
    unasked = [i for i in ids if jev.get(i) is None]
    unread = [i for i in ids if any(r not in (panel.get(i) or {}) for r in roles[:2])]
    tb = tiebreak.check_design(spec)
    first, second, third = roles
    trig = tiebreak.triggered(
        {i: (panel.get(i) or {}).get(first) for i in ids},
        {i: (panel.get(i) or {}).get(second) for i in ids},
        tb["trigger_fields"],
        PANEL_CHOICES,
        items=ids,
    )
    design = tiebreak.audit(
        {group: ids},
        trig,
        rate=float(tb["audit"]["rate"]),
        min_reads=int(tb["audit"]["min_reads_per_group"]),
        seed=str(tb["audit"]["seed"]),
    )
    waiting = [i for i in ids if i in design["read"] and third not in (panel.get(i) or {})]
    if not unread and not waiting:
        same = set(read) & set(ids) == design["read"] and all(
            i in chance and math.isclose(float(chance[i]), design["chance"][i], abs_tol=1e-12)
            for i in ids
        )
        if not same:
            raise ValueError(
                f"group {group!r}: the tie-breaker's articles and chances passed in are not "
                "the ones the design gives for these answers (tiebreak.triggered with every "
                "article of the group, then tiebreak.audit on the group alone)"
            )
    read, chance = design["read"], design["chance"]
    levels = spec["reference"]["about_city_levels"]
    allowed = {"about_city": levels, "category": CUT_LABELS}
    ref = REF.reference(cutp, roles, ["about_city", "category"], allowed=allowed)
    w = {i: float(hits[i]) for i in ids}
    b = jc["pass"]["bootstrap"]
    trust = {}
    for field in ("about_city", "category"):
        ans = {i: {r: _usable(cutp[i].get(r), field, allowed[field]) for r in roles} for i in ids}
        agr = tiebreak.agreement(
            ans,
            roles,
            read=read,
            chance=chance,
            groups={i: group for i in ids},
            pool=w,
            draws=int(b["draws"]),
            level=float(b["level"]),
            seed=f"{b['seed']}|{group}|{field}|panel",
        )
        ok, why = REF.field_trusted(agr, spec["reference"])
        trust[field] = {"trusted": ok, "why": why, "pairs": agr["pairs"]}
    scores = _jev_scores(hits, jev, ref, rules)
    # Intervals: resample articles with replacement; each keeps its hits and its answers.
    rng = random.Random(f"{b['seed']}|{group}|jev")
    boot: dict[str, list] = defaultdict(list)
    for _ in range(int(b["draws"])):
        pick = Counter(rng.choices(ids, k=len(ids)))
        s = _jev_scores({i: hits[i] * k for i, k in pick.items()}, jev, ref, rules)
        for k in ("precision", "recall"):
            if s["about_city"][k] is not None:
                boot[k].append(s["about_city"][k])
        for lab, v in s["category"]["by_category"].items():
            if v["kappa"] is not None:
                boot[lab].append(v["kappa"])
    level, draws = float(b["level"]), int(b["draws"])
    a = scores["about_city"]
    about = {}
    for k in ("precision", "recall"):
        ci, at = _interval(boot[k], level, draws), float(rules["about_city"][f"min_{k}"])
        about[k] = {"value": a[k], "interval": ci, "line": at, "reading": _reading(a[k], ci, at)}
    about_ok = REF.about_city_passes(a, rules["about_city"])
    line = float(rules["category"]["min_kappa"])
    issues = {}
    for lab in ISSUES:
        v = scores["category"]["by_category"].get(lab)
        if v is None:
            continue  # under min_reference_items reference articles: not judged, reported so
        ci = _interval(boot[lab], level, draws)
        issues[lab] = {
            "reference_items": v["reference_items"],
            "kappa": v["kappa"],
            "interval": ci,
            "passes": v["kappa"] is not None and v["kappa"] >= line,
            "reading": _reading(v["kappa"], ci, line),
        }
    issues_ok = bool(issues) and all(v["passes"] for v in issues.values())
    finished = not unasked and not unread and not waiting
    trusted = trust["about_city"]["trusted"] and trust["category"]["trusted"]
    return {
        "group": group,
        "articles": len(ids),
        "draws": int(sum(hits.values())),
        "kish_n": tiebreak.kish_n(hits.values()),
        "finished": finished,
        "jev_not_asked": len(unasked),
        "panel_not_asked": len(unread),
        "tie_breaker_not_asked": len(waiting),
        "jev_unusable_replies": sum(
            1 for i in ids if (jev.get(i) or {}).get("category") == NO_ANSWER
        ),
        "tie_breaker_read": len(read) - len(waiting),
        "panel_trust": trust,
        "panel_trusted": trusted,
        "about_city": {
            **about,
            "passes": about_ok,
            "counts": {k: a[k] for k in ("items", "unclear_reference", "tp", "fp", "fn", "tn")},
        },
        "issues": issues,
        "issues_not_judged": [lab for lab in ISSUES if lab not in issues],
        "issues_pass": issues_ok,
        "category_kappa_all_labels": scores["category"]["kappa"],
        "category_unclear_reference": scores["category"]["unclear_reference"],
        "judged": finished and trusted,
        "passes": finished and trusted and about_ok and issues_ok,
    }


def city_passes(groups: Sequence[Mapping]) -> bool:
    """A city passes when it has at least one deciding language group and every one of them
    passes. ``groups``: the ``group_result`` of each deciding group of the city."""
    return bool(groups) and all(g["passes"] for g in groups)


def check_passes(
    by_city: Mapping[str, Sequence[Mapping]],
    min_cities: int,
    deciding: Mapping[str, Sequence[str]],
    set_aside: Iterable[str] = (),
) -> dict:
    """The check's line: at least ``min_cities`` cities pass. ``by_city``: city -> the
    ``group_result`` of its groups, as far as there are any yet. ``deciding``: city -> the
    names of the language groups that decide it, from the frozen line
    (``run_jev_check.deciding_groups``).

    The verdict is read against the frozen list, not against whatever results were handed
    in (break pass, 2026-12-14): a city passes only with a passing result for every one of
    its deciding groups, and a city or group with no result yet is unfinished, so it keeps
    the verdict open and is never counted as failed. A result for a city or a group that is
    not in the frozen list, or two results for one group, is refused.

    ``set_aside``: deciding groups that are not in the sample because their pages could not
    be read (``run_jev_check.set_aside_groups``). The pass line asks for every deciding
    group, so a city with such a group cannot pass. It is listed under ``not_sampled`` and
    is never unfinished: nothing that is still to come could change it. Its other groups
    are run and reported like any others.

    ``verdict`` is None while cities that are not finished could still decide it either way.
    A city whose panel is not trusted in a group is not judged; it does not count as passing
    and is listed apart, so a failed reference is not read as a failed labeler."""
    stray = sorted(set(by_city) - set(deciding))
    if stray:
        raise ValueError(f"{stray[0]!r} is not a city of the frozen sample")
    aside = _aside(deciding, set_aside)
    results: dict[str, list] = {}
    whole: dict[str, bool] = {}
    for c, want in deciding.items():
        run = set(want) - aside
        got = list(by_city.get(c) or [])
        names = [g.get("group") for g in got]
        if len(set(names)) != len(names) or not set(names) <= run:
            raise ValueError(
                f"{c!r}: the results handed in are not of its sampled deciding groups, one "
                f"for each ({', '.join(sorted(run))})"
            )
        results[c] = got
        whole[c] = len(names) == len(run)
    not_sampled = sorted(c for c, want in deciding.items() if aside & set(want))
    passing = sorted(
        c for c, gs in results.items() if c not in not_sampled and whole[c] and city_passes(gs)
    )
    open_ = sorted(
        c
        for c, gs in results.items()
        if c not in passing
        and c not in not_sampled
        and (not whole[c] or any(not g["finished"] for g in gs))
    )
    not_judged = sorted(
        c
        for c, gs in results.items()
        if c not in passing
        and c not in open_
        and c not in not_sampled
        and any(not g["panel_trusted"] for g in gs)
    )
    if len(passing) >= min_cities:
        verdict: bool | None = True
    elif len(passing) + len(open_) >= min_cities:
        verdict = None
    else:
        verdict = False
    return {
        "cities": len(deciding),
        "min_cities": int(min_cities),
        "passing": passing,
        "unfinished": open_,
        "not_judged": not_judged,
        "not_sampled": not_sampled,
        "verdict": verdict,
    }


def _aside(deciding: Mapping[str, Sequence[str]], set_aside: Iterable[str]) -> set:
    aside = set(set_aside)
    stray = sorted(aside - {g for want in deciding.values() for g in want})
    if stray:
        raise ValueError(f"{stray[0]!r} is set aside but is not a deciding group")
    return aside


# -- (3b) two stages: what the first one settles, and the stop rule ----------------------------
def _open_or_settled(row_a, row_b, field: str, ok: Sequence[str]) -> tuple[str | None, tuple]:
    """One article and field after the two models that read everything have answered:
    (the settled reference label or None, the usable labels the two gave).

    Settled when both give the same usable label: ``reference.majority`` then returns it
    whatever a third model answers. Otherwise the reference is still open, and a third answer
    can only make it one of the labels given here, or leave it unclear."""
    a, b = _usable(row_a, field, ok), _usable(row_b, field, ok)
    if a is not None and a == b:
        return a, (a,)
    return None, tuple(x for x in dict.fromkeys((a, b)) if x is not None)


def stage_one(
    *,
    hits: Mapping[Hashable, int],
    jev: Mapping[Hashable, Mapping | None],
    panel: Mapping[Hashable, Mapping[str, Mapping | None]],
    spec: Mapping,
    group: str = "",
) -> dict:
    """One group after stage 1 (the tuned Jev and the two models that read everything have
    answered; the tie-breaker has not): can it still pass, whatever the tie-breaker answers?
    DECISIONS.md, "A two-stage run with a stop rule". Arguments as for ``group_result``; any
    answer of the tie-breaker in ``panel`` is ignored.

    Each of Jev's figures is taken at the highest value any answers of the tie-breaker could
    give it. The best case is built as a reference the tie-breaker could really produce, and
    scored by the functions the pass line uses:

    - about-city: an open article Jev keeps becomes "mainly" when one of the two models said
      so; every other open article stays unclear, which leaves it out;
    - an issue: an open article becomes the issue when Jev names it and one of the two did,
      becomes another label one of the two gave when Jev names something else, and stays
      unclear otherwise.

    ``can_still_pass`` is False only when no answers of the tie-breaker could make the
    group pass; ``why_not`` then says which part of the line is out of reach. True says
    nothing about how likely a pass is. ``on_settled_articles`` are Jev's figures on the
    articles whose reference is already final. Those are the easier articles: the figures
    are not ones to hold against the pass line, and no group passes on them."""
    roles = [*spec["tie_break"]["always"], *spec["tie_break"]["tie_breaker"]]
    first, second, _third = roles
    rules = spec["checks"]
    ids = sorted(hits, key=str)
    if not ids:
        raise ValueError(f"group {group!r} has no sample")
    unasked = [i for i in ids if jev.get(i) is None]
    unread = [i for i in ids if any(r not in (panel.get(i) or {}) for r in (first, second))]
    out: dict = {
        "group": group,
        "articles": len(ids),
        "ready": not unasked and not unread,
        "jev_not_asked": len(unasked),
        "panel_not_asked": len(unread),
    }
    if not out["ready"]:
        return out
    two = cut_panel({i: {r: (panel.get(i) or {}).get(r) for r in (first, second)} for i in ids})
    allowed = {"about_city": spec["reference"]["about_city_levels"], "category": CUT_LABELS}
    w = {i: float(hits[i]) for i in ids}
    state = {
        f: {i: _open_or_settled(two[i].get(first), two[i].get(second), f, ok) for i in ids}
        for f, ok in allowed.items()
    }
    settled = {
        f: {i: (s if s is not None else REF.UNCLEAR) for i, (s, _) in by.items()}
        for f, by in state.items()
    }
    # 1. The two models' own agreement: final, and the same figure D4 holds this pair to.
    trust = {}
    for f, ok in allowed.items():
        k, n = REF.cohen_kappa(
            [_usable(two[i].get(first), f, ok) for i in ids],
            [_usable(two[i].get(second), f, ok) for i in ids],
            [w[i] for i in ids],
        )
        pair = {"pairs": {f"{first}|{second}": {"kappa": k, "items": n}}}
        good, why = REF.field_trusted(pair, spec["reference"])
        trust[f] = {"trusted": good, "why": why, "kappa": k, "items": n}
    # 2. About-city at its best.
    keeps = {i: (jev.get(i) or {}).get("about_city") for i in ids}
    best_about = dict(settled["about_city"])
    for i in ids:
        s, given = state["about_city"][i]
        if s is None and keeps[i] in JEV_MAINLY and any(x in PANEL_MAINLY for x in given):
            best_about[i] = PANEL_MAINLY[0]
    about = REF.about_city_scores(
        keeps, best_about, positive_pred=JEV_MAINLY, positive_ref=PANEL_MAINLY, weights=w
    )
    about_ok = REF.about_city_passes(about, rules["about_city"])
    # 3 and 4. Each published issue at its best.
    says = {i: (jev.get(i) or {}).get("category") for i in ids}
    need = int(rules["category"]["min_reference_items"])
    line = float(rules["category"]["min_kappa"])
    any_count = {**rules["category"], "min_reference_items": 1}
    issues = {}
    for lab in ISSUES:
        best = dict(settled["category"])
        for i in ids:
            s, given = state["category"][i]
            if s is not None:
                continue
            if says[i] == lab:
                if lab in given:
                    best[i] = lab
            else:
                other = [x for x in given if x != lab]
                if other:
                    best[i] = other[0]
        got = REF.category_scores(says, best, CUT_LABELS, any_count, weights=w)
        kappa = (got["by_category"].get(lab) or {}).get("kappa")
        have = sum(1 for i in ids if state["category"][i][0] == lab)
        most = have + sum(
            1 for i in ids if state["category"][i][0] is None and lab in state["category"][i][1]
        )
        reaches = kappa is not None and kappa >= line
        issues[lab] = {
            "settled_reference_items": have,
            "most_reference_items": most,
            "judged_for_certain": have >= need,
            "best_kappa": kappa,
            "out_of_reach": have >= need and not reaches,
            "can_be_judged_and_pass": most >= need and reaches,
        }
    why_not = [f"panel:{f}" for f, v in trust.items() if not v["trusted"]]
    if not about_ok:
        why_not.append("about_city")
    why_not += [f"issue:{lab}" for lab, v in issues.items() if v["out_of_reach"]]
    if not any(v["can_be_judged_and_pass"] for v in issues.values()):
        why_not.append("no_issue_can_be_judged_and_pass")
    # What stage 2 would read, and Jev on the settled articles alone.
    tb = tiebreak.check_design(spec)
    trig = tiebreak.triggered(
        {i: (panel.get(i) or {}).get(first) for i in ids},
        {i: (panel.get(i) or {}).get(second) for i in ids},
        tb["trigger_fields"],
        PANEL_CHOICES,
        items=ids,
    )
    design = tiebreak.audit(
        {group: ids},
        trig,
        rate=float(tb["audit"]["rate"]),
        min_reads=int(tb["audit"]["min_reads_per_group"]),
        seed=str(tb["audit"]["seed"]),
    )
    easy = _jev_scores(hits, jev, {i: {f: settled[f][i] for f in allowed} for i in ids}, rules)
    out.update(
        {
            "can_still_pass": not why_not,
            "why_not": why_not,
            "panel_first_pair": trust,
            "open_articles": {
                f: sum(1 for s, _ in by.values() if s is None) for f, by in state.items()
            },
            "stage_two_reads": len(design["read"]),
            "best_case": {
                "about_city": {
                    "precision": about["precision"],
                    "recall": about["recall"],
                    "passes": about_ok,
                },
                "issues": issues,
            },
            "on_settled_articles": {
                "about_city": {
                    k: easy["about_city"][k]
                    for k in ("items", "precision", "recall", "tp", "fp", "fn", "tn")
                },
                "issues": {
                    lab: easy["category"]["by_category"][lab]
                    for lab in ISSUES
                    if lab in easy["category"]["by_category"]
                },
                "category_items": easy["category"]["items"],
            },
        }
    )
    return out


def stop_decision(
    stage: Mapping[str, Mapping],
    min_cities: int,
    deciding: Mapping[str, Sequence[str]],
    set_aside: Iterable[str] = (),
) -> dict:
    """The stop rule, applied once when stage 1 is complete: stop when fewer than
    ``min_cities`` cities can still pass. ``stage``: group -> its ``stage_one``, for every
    sampled deciding group. ``deciding`` and ``set_aside`` as for ``check_passes``.

    A city can still pass when none of its deciding groups is set aside and every one of
    them can still pass. ``stop`` True means the check has failed whatever the tie-breaker
    would answer, so ``verdict`` is False; otherwise the verdict is open and stage 2 runs
    for every group. A group with no stage-1 result, or one whose stage 1 is not complete,
    is refused: the rule is not applied to part of a run. So is a result filed under a
    name that is not the one it carries (``stage_one(..., group=)``)."""
    aside = _aside(deciding, set_aside)
    want = {g for groups in deciding.values() for g in groups} - aside
    stray = sorted(set(stage) - want)
    if stray:
        raise ValueError(f"{stray[0]!r} is not a sampled deciding group")
    wrong = sorted(g for g in want if g in stage and stage[g].get("group") != g)
    if wrong:
        # Break pass, 2026-12-14: as ``check_passes`` does, read each result's own name. Two
        # results swapped, or one built without its group's name, would otherwise decide
        # the stop for the wrong cities.
        raise ValueError(
            f"the stage-1 result filed under {wrong[0]!r} carries the name "
            f"{stage[wrong[0]].get('group')!r}: each result must be its own group's"
        )
    waiting = sorted(g for g in want if g not in stage or not stage[g].get("ready"))
    if waiting:
        raise ValueError(
            f"stage 1 is not complete for {', '.join(waiting)}: the stop rule is applied "
            "once, to the whole run"
        )
    can, cannot, not_sampled = [], {}, []
    for c, groups in sorted(deciding.items()):
        if aside & set(groups):
            not_sampled.append(c)
            continue
        why = {g: list(stage[g]["why_not"]) for g in groups if not stage[g]["can_still_pass"]}
        if why:
            cannot[c] = why
        else:
            can.append(c)
    stop = len(can) < int(min_cities)
    return {
        "cities": len(deciding),
        "min_cities": int(min_cities),
        "can_still_pass": can,
        "cannot_pass": cannot,
        "not_sampled": not_sampled,
        "stop": stop,
        "verdict": False if stop else None,
    }


# -- (4) what the line can show ----------------------------------------------------------------
def _kappa_rows(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Cohen's kappa of two yes/no answers, one figure per row (a simulated sample); NaN
    where it is undefined (both always the same answer)."""
    po = (a == b).mean(axis=1)
    pa, pb = a.mean(axis=1), b.mean(axis=1)
    pe = pa * pb + (1 - pa) * (1 - pb)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(pe < 1, (po - pe) / (1 - pe), np.nan)


def power(
    mixes: Mapping[str, Mapping[str, float]],
    cities: Mapping[str, Sequence[str]],
    *,
    kappa: float,
    items: int,
    rule: Mapping,
    min_cities: int,
    sims: int,
    seed: str,
) -> dict:
    """How often a labeler of a known quality would pass the category part of the line.

    ``mixes``: group -> the share of each of the site's 11 labels among its articles.
    ``cities``: city -> its deciding groups. In each simulated sample of ``items`` articles a
    group, the reference labels are drawn from the group's mix, and the labeler gives the
    reference label with probability ``kappa`` and otherwise a label drawn from the same mix.
    Such a labeler's true one-against-the-rest kappa is ``kappa`` on every label. The line is
    then applied as written: every published issue with at least ``min_reference_items``
    reference articles at ``min_kappa`` or more, every deciding group of a city, at least
    ``min_cities`` cities.

    About-city and the panel's own agreement are left out (taken as passed), so the real
    chances of passing are lower than these."""
    if not (0 <= kappa <= 1):
        raise ValueError("kappa must be between 0 and 1")
    if items < 1 or sims < 1:
        raise ValueError("items and sims must be 1 or more")
    labels = list(CUT_LABELS)
    line, floor = float(rule["min_kappa"]), int(rule["min_reference_items"])
    ok: dict[str, np.ndarray] = {}
    judged: dict[str, float] = {}
    for g in sorted(mixes):
        p = np.array([float(mixes[g].get(lab, 0.0)) for lab in labels])
        if p.sum() <= 0 or np.any(p < 0):
            raise ValueError(f"group {g!r}: the label mix must be shares that sum above zero")
        p = p / p.sum()
        key = hashlib.sha256(f"{seed}|{kappa}|{items}|{g}".encode()).digest()
        rng = np.random.default_rng(int.from_bytes(key[:8], "big"))
        ref = rng.choice(len(labels), size=(sims, items), p=p)
        other = rng.choice(len(labels), size=(sims, items), p=p)
        got = np.where(rng.random((sims, items)) < kappa, ref, other)
        good = np.ones(sims, dtype=bool)
        n_judged = np.zeros(sims)
        for lab in ISSUES:
            k = labels.index(lab)
            b = ref == k
            counts = b.sum(axis=1) >= floor
            kap = _kappa_rows(got == k, b)
            good &= ~counts | (np.nan_to_num(kap, nan=-1.0) >= line)
            n_judged += counts
        ok[g] = good & (n_judged > 0)
        judged[g] = float(n_judged.mean())
    n_city = np.zeros(sims)
    city_share = {}
    for c, gs in cities.items():
        if not gs:
            city_share[c] = 0.0
            continue
        both = np.ones(sims, dtype=bool)
        for g in gs:
            both &= ok[g]
        city_share[c] = float(both.mean())
        n_city += both
    return {
        "kappa": kappa,
        "items_per_group": items,
        "sims": sims,
        "check_passes": float((n_city >= min_cities).mean()),
        "mean_cities_passing": float(n_city.mean()),
        "group_passes": {g: float(v.mean()) for g, v in ok.items()},
        "city_passes": city_share,
        "mean_issues_judged": judged,
    }


# -- (5) the quote -----------------------------------------------------------------------------
def audit_count(n: int, t: int, rate: float, min_reads: int) -> int:
    """How many of a group's ``n - t`` items that did not trigger the audit reads
    (``tiebreak.audit``'s own count)."""
    u = n - t
    return min(u, max(math.ceil(rate * u - 1e-9), min_reads - t, 0))


def _trial_rates(rows: Sequence[Mapping], roles: Sequence[str], third: str) -> dict:
    """What the trial measured, as the quote uses it: input tokens per byte sent for each
    role, its mean output tokens an item, and for the tie-breaker the mean output on items
    that triggered and on the rest (the whole mean where the rows hold none of a kind)."""
    sent = sum(r["bytes"] for r in rows)
    out = {}
    for role in roles:
        tin = sum(r["tokens"][role][0] for r in rows)
        outs = [r["tokens"][role][1] for r in rows]
        mean = sum(outs) / len(outs)
        out[role] = {"tokens_per_byte": tin / sent, "out": mean}
        if role == third:
            hard = [r["tokens"][role][1] for r in rows if r["triggered"]]
            easy = [r["tokens"][role][1] for r in rows if not r["triggered"]]
            out[role]["out_hard"] = sum(hard) / len(hard) if hard else mean
            out[role]["out_easy"] = sum(easy) / len(easy) if easy else mean
    return out


def _panel_cost(
    rates: Mapping,
    groups: Mapping[str, Sequence[int]],
    always: Sequence[str],
    third: str,
    differ: float,
    rate: float,
    min_reads: int,
    cost,
) -> dict:
    """role -> requests, tokens and list-price cost (standard and batch) at one share of
    disagreement. ``cost(role, input_tokens, output_tokens, batch)`` prices a role."""
    res = {}
    n = sum(len(b) for b in groups.values())
    sent = sum(sum(b) for b in groups.values())
    for role in always:
        tin, tout = sent * rates[role]["tokens_per_byte"], n * rates[role]["out"]
        res[role] = {"requests": n, "input_tokens": tin, "output_tokens": tout}
    reads = tin = tout = 0.0
    for sizes in groups.values():
        k = len(sizes)
        t = min(k, round(differ * k))
        a = audit_count(k, t, rate, min_reads)
        mean_bytes = sum(sizes) / k
        reads += t + a
        tin += (t + a) * mean_bytes * rates[third]["tokens_per_byte"]
        tout += t * rates[third]["out_hard"] + a * rates[third]["out_easy"]
    res[third] = {"requests": int(reads), "input_tokens": tin, "output_tokens": tout}
    for role, r in res.items():
        r["standard_usd"] = cost(role, r["input_tokens"], r["output_tokens"], False)
        r["batch_usd"] = cost(role, r["input_tokens"], r["output_tokens"], True)
    return res


def panel_quote(
    trial: Sequence[Mapping],
    groups: Mapping[str, Sequence[int]],
    *,
    always: Sequence[str],
    third: str,
    cost,
    differ: Sequence[float],
    rate: float,
    min_reads: int,
    level: float,
    draws: int,
    seed: str,
) -> dict:
    """The panel's cost for a sample under the tie-break design, from the trial's own token
    counts. ``trial``: one row a trial item, {"bytes" sent, "triggered", "tokens": {role:
    (input, output)}}. ``groups``: group -> the bytes each of its articles would send.

    Input tokens are the bytes to send times the trial's tokens per byte for that model;
    output tokens are the trial's mean an item (for the tie-breaker, its mean on triggered
    items for the triggered reads and on the others for the audit reads). ``*_upper`` is the
    ``level`` quantile of the same sum over ``draws`` resamples of the trial's items.

    Beside the roles each share carries ``total`` (every model) and ``stage_one`` (the models
    that read every article), each with its own bound."""
    if not trial:
        raise ValueError("no trial rows to price from")
    roles = [*always, third]
    rng = random.Random(seed)
    resamples = [[rng.choice(trial) for _ in trial] for _ in range(draws)]
    out = {}
    for d in differ:
        point = _panel_cost(
            _trial_rates(trial, roles, third), groups, always, third, d, rate, min_reads, cost
        )
        boots = [
            _panel_cost(
                _trial_rates(rows, roles, third), groups, always, third, d, rate, min_reads, cost
            )
            for rows in resamples
        ]
        at = min(draws - 1, int(level * draws))
        for kind in ("standard_usd", "batch_usd"):
            for role in roles:
                vals = sorted(b[role][kind] for b in boots)
                point[role][f"{kind}_upper"] = vals[at]
            totals = sorted(sum(b[r][kind] for r in roles) for b in boots)
            point.setdefault("total", {})[kind] = sum(point[r][kind] for r in roles)
            point["total"][f"{kind}_upper"] = totals[at]
            # Stage 1 of a two-stage run: the models that read every article. It does not
            # depend on how often they differ; stage 2 is the tie-breaker's own line.
            first = sorted(sum(b[r][kind] for r in always) for b in boots)
            point.setdefault("stage_one", {})[kind] = sum(point[r][kind] for r in always)
            point["stage_one"][f"{kind}_upper"] = first[at]
        out[f"{d:.2f}"] = point
    return out
