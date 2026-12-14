"""Scoring against the three-company reference panel (news method spec, sections D, E, F).

Pure functions: no model call, no file or network access. A step feeds them answer rows
already collected and writes what they return. Rules: ``docs/DECISIONS.md``, "News method
spec (2026-12-13)"; lines: ``config/news_spec.yml``.

Answer rows are mappings with the spec's fields: ``about_city`` (mainly / partly / not),
``category`` (the 13 codebook labels) and ``tone``. A missing or unusable answer is None.

What is here:

- ``majority`` and ``reference``: the panel's reference label, "unclear" without a majority.
- ``cohen_kappa``, ``krippendorff_alpha``, ``panel_agreement``, ``field_trusted``: how often
  the panel models agree per field, and whether a field is trusted (D4).
- ``about_city_scores``, ``category_scores``, ``dropped_share``: a labeler (Jev, the headline
  labeler, the old 90-word coders) scored against the reference (D2, F).
- ``section_agreement``: agreement with publishers' own sections (D3).
- ``pool_weights``, ``ppi_ratio``, ``dsl_ratio``, ``stable_error``, ``shown_interval``:
  bias-corrected shares with intervals and the NCHS check on whether a point is drawn (E).
- ``mix_shift``: the topic-mix line used for dropped items and unreadable pages (F).
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from collections.abc import Hashable, Iterable, Mapping, Sequence

import numpy as np

from . import intervals as IV
from .textprep import path_segments
from .validation import section_category

UNCLEAR = "unclear"
_MISSING = (None, "")


def _given(v) -> bool:
    """A usable answer: not missing, not "unclear" and not NaN (how numpy and pandas mark a
    missing value; two NaNs must never agree on a reference)."""
    if isinstance(v, float) and math.isnan(v):
        return False
    return v not in _MISSING and v != UNCLEAR


def _finite(name: str, *arrays) -> None:
    """Every value a number: None, NaN or an infinite value means an unclear or missing label
    reached an estimate, which must be decided before it (``news_spec.yml`` reference)."""
    for a in arrays:
        x = np.asarray(a, dtype=object)
        if any(v is None for v in x.ravel()) or not np.all(np.isfinite(x.astype(float))):
            raise ValueError(f"{name}: a value is missing or not a number")


def _item_weights(weights: Mapping[Hashable, float] | None, ids: Sequence) -> list[float]:
    """One weight per item (1 each when ``weights`` is None); finite and not negative."""
    if weights is None:
        return [1.0] * len(ids)
    w = [float(weights[i]) for i in ids]
    if any(not math.isfinite(v) or v < 0 for v in w):
        raise ValueError("a weight is negative or not a number")
    return w


# -- D1: the reference label ----------------------------------------------------------------------
def majority(answers: Iterable, need: int = 2, allowed: Iterable | None = None) -> str:
    """The answer at least ``need`` models give, if exactly one answer reaches the top count;
    else "unclear". Missing answers do not count, so two models agreeing still decide when the
    third failed, and one answer alone never decides. With ``allowed``, an answer outside it
    (a misspelt or made-up label: an unreadable reply, spec D1) counts as no answer."""
    ok = None if allowed is None else set(allowed)
    vals = [a for a in answers if _given(a) and (ok is None or a in ok)]
    if len(vals) < need:
        return UNCLEAR
    top = Counter(vals).most_common()
    value, n = top[0]
    if n < need or (len(top) > 1 and top[1][1] == n):
        return UNCLEAR
    return value


def reference(
    panel: Mapping[Hashable, Mapping[str, Mapping | None]],
    roles: Sequence[str],
    fields: Sequence[str],
    need: int = 2,
    allowed: Mapping[str, Iterable] | None = None,
) -> dict[Hashable, dict[str, str]]:
    """item -> field -> reference label. ``panel``: item -> role -> answer row (or None).
    ``allowed``: field -> its labels (about_city_levels in news_spec.yml, the codebook's
    categories and tones in news.yml). Pass it: an answer outside a field's labels then
    counts as that model giving no answer."""
    allowed = allowed or {}
    return {
        item: {
            f: majority([(by_role.get(r) or {}).get(f) for r in roles], need, allowed.get(f))
            for f in fields
        }
        for item, by_role in panel.items()
    }


def unclear_counts(ref: Mapping[Hashable, Mapping[str, str]], fields: Sequence[str]) -> dict:
    return {
        f: {"items": len(ref), "unclear": sum(1 for r in ref.values() if r.get(f) == UNCLEAR)}
        for f in fields
    }


# -- D4: agreement among the panel ----------------------------------------------------------------
def cohen_kappa(
    a: Sequence, b: Sequence, weights: Sequence[float] | None = None
) -> tuple[float | None, int]:
    """Cohen's kappa over the items both raters answered, and how many those are. None when no
    item is shared or neither rater ever varies (chance agreement 1: kappa is undefined).
    ``weights`` (one per item) weight the agreement and the chance agreement, as
    ``agreement.weighted_kappa`` does for the news gate; the count stays a count."""
    if len(a) != len(b):
        raise ValueError("kappa needs two answers per item")
    if weights is not None and len(weights) != len(a):
        raise ValueError("one weight per item")
    w = _item_weights(None if weights is None else dict(enumerate(weights)), range(len(a)))
    pairs = [(x, y, wi) for x, y, wi in zip(a, b, w, strict=True) if _given(x) and _given(y)]
    n = len(pairs)
    if n == 0:
        return None, 0
    tot = sum(wi for _, _, wi in pairs)
    if tot <= 0:
        return None, n
    po = sum(wi for x, y, wi in pairs if x == y) / tot
    ca: Counter = Counter()
    cb: Counter = Counter()
    for x, y, wi in pairs:
        ca[x] += wi
        cb[y] += wi
    pe = sum(ca[k] * cb.get(k, 0) for k in ca) / tot**2
    if pe >= 1 - 1e-12:
        return None, n
    return (po - pe) / (1 - pe), n


def krippendorff_alpha(
    units: Iterable[Sequence], weights: Sequence[float] | None = None
) -> float | None:
    """Krippendorff's alpha for nominal data (Krippendorff 2011, coincidence matrix). Each unit
    is the answers of every rater; missing answers are left out, units with fewer than two
    answers do not count. None when there is no variation to judge.

    ``weights`` (one per unit) weight each unit's pairs in the coincidence matrix, for a sample
    whose items were drawn with unequal chances (the tie-break design) or weighted to a pool.
    They are scaled to average 1 over the units that count, so equal weights give the
    unweighted alpha exactly and the small-sample term (n - 1) keeps its meaning; a unit of
    weight 0 is left out like a unit with one answer."""
    units = list(units)
    if weights is not None and len(weights) != len(units):
        raise ValueError("one weight per unit")
    w_in = [1.0] * len(units) if weights is None else [float(x) for x in weights]
    if any(not math.isfinite(x) or x < 0 for x in w_in):
        raise ValueError("a weight is negative or not a number")
    kept = []
    for unit, wu in zip(units, w_in, strict=True):
        vals = [v for v in unit if _given(v)]
        if len(vals) >= 2 and wu > 0:  # a unit of weight 0 is not in the sample
            kept.append((vals, wu))
    tot = sum(wu for _, wu in kept)
    if not kept or tot <= 0:
        return None
    scale = len(kept) / tot
    o: Counter = Counter()
    for vals, wu in kept:
        m = len(vals)
        cu = Counter(vals)
        for c, nc in cu.items():
            for k, nk in cu.items():
                pairs = nc * (nk - 1) if c == k else nc * nk
                if pairs:
                    o[(c, k)] += wu * scale * pairs / (m - 1)
    n_c: Counter = Counter()
    for (c, _k), v in o.items():
        n_c[c] += v
    n = sum(n_c.values())
    if n <= 1:
        return None
    d_o = sum(v for (c, k), v in o.items() if c != k)
    d_e = sum(n_c[c] * n_c[k] for c in n_c for k in n_c if c != k)
    if d_e == 0:
        return None
    return 1 - (n - 1) * d_o / d_e


def _answer(panel, item, role, field):
    return (panel[item].get(role) or {}).get(field)


def panel_agreement(
    panel: Mapping[Hashable, Mapping[str, Mapping | None]],
    roles: Sequence[str],
    field: str,
    items: Iterable[Hashable] | None = None,
    weights: Mapping[Hashable, float] | None = None,
) -> dict:
    """Pairwise Cohen's kappa for every pair of panel models, and Krippendorff's alpha over
    all three, on one field over ``items`` (default: every item; an item listed twice counts
    once). ``weights`` (item -> weight) weight each pair's kappa to the city's pool, as
    ``news_spec.yml`` reference.min_pair_kappa asks, and alpha the same way. When every model
    read every item; under the tie-break design use ``tiebreak.agreement``."""
    ids = sorted(set(panel if items is None else items), key=str)
    w = None if weights is None else _item_weights(weights, ids)
    pairs = {}
    for i, r1 in enumerate(roles):
        for r2 in roles[i + 1 :]:
            k, n = cohen_kappa(
                [_answer(panel, it, r1, field) for it in ids],
                [_answer(panel, it, r2, field) for it in ids],
                w,
            )
            pairs[f"{r1}|{r2}"] = {"kappa": k, "items": n}
    alpha = krippendorff_alpha([[_answer(panel, it, r, field) for r in roles] for it in ids], w)
    return {"field": field, "items": len(ids), "pairs": pairs, "alpha": alpha}


def field_trusted(agreement: Mapping, rule: Mapping) -> tuple[bool, str]:
    """D4: a field is trusted only when every pair of panel models has kappa at or over
    ``min_pair_kappa`` on at least ``min_pair_items`` items both answered."""
    for name, p in agreement["pairs"].items():
        if p["items"] < rule["min_pair_items"]:
            return (
                False,
                f"{name}: {p['items']} items both answered, under {rule['min_pair_items']}",
            )
        if p["kappa"] is None:
            return False, f"{name}: no variation, kappa undefined"
        if p["kappa"] < rule["min_pair_kappa"]:
            return False, f"{name}: kappa {p['kappa']:.3f} under {rule['min_pair_kappa']}"
    return True, "every pair at or over the line"


# -- D2 and F: a labeler against the reference ----------------------------------------------------
def about_city_scores(
    pred: Mapping[Hashable, object],
    ref: Mapping[Hashable, str],
    *,
    positive_pred: Iterable = ("mainly",),
    positive_ref: Iterable = ("mainly",),
    weights: Mapping[Hashable, float] | None = None,
) -> dict:
    """Precision and recall of a labeler's "about the city" against the reference, over items
    whose reference is not "unclear". A labeler with no usable answer on an item did not keep
    it (the line is built only from items it keeps), so a missing answer counts as not kept;
    how many there were is reported. ``weights`` (item -> weight) weight precision and recall
    to the city's pool (``news_spec.yml`` checks.about_city); the four counts stay counts."""
    pp, rp = set(positive_pred), set(positive_ref)
    tp = fp = fn = tn = 0
    wt = {"tp": 0.0, "fp": 0.0, "fn": 0.0, "tn": 0.0}
    unclear = missing = 0
    for item, r in ref.items():
        if not _given(r):
            unclear += 1
            continue
        p = pred.get(item)
        if not _given(p):
            missing += 1
        wi = _item_weights(weights, [item])[0]
        kept, truth = p in pp, r in rp
        if kept and truth:
            tp += 1
            wt["tp"] += wi
        elif kept:
            fp += 1
            wt["fp"] += wi
        elif truth:
            fn += 1
            wt["fn"] += wi
        else:
            tn += 1
            wt["tn"] += wi
    return {
        "items": tp + fp + fn + tn,
        "unclear_reference": unclear,
        "missing_answer": missing,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": wt["tp"] / (wt["tp"] + wt["fp"]) if wt["tp"] + wt["fp"] > 0 else None,
        "recall": wt["tp"] / (wt["tp"] + wt["fn"]) if wt["tp"] + wt["fn"] > 0 else None,
        "weighted": weights is not None,
        "weighted_counts": wt,
    }


def about_city_passes(scores: Mapping, rule: Mapping) -> bool:
    p, r = scores["precision"], scores["recall"]
    return (
        p is not None and r is not None and p >= rule["min_precision"] and r >= rule["min_recall"]
    )


def dropped_share(
    pred: Mapping[Hashable, object],
    ref: Mapping[Hashable, str],
    *,
    positive_pred: Iterable = ("mainly",),
    positive_ref: Iterable = ("mainly",),
    weights: Mapping[Hashable, float] | None = None,
) -> dict:
    """Of the items the labeler did not keep (clear reference only), the share the reference
    says are about the city: the dropped-items check (weighted with ``weights``)."""
    s = about_city_scores(
        pred, ref, positive_pred=positive_pred, positive_ref=positive_ref, weights=weights
    )
    w_fn, w_tn = s["weighted_counts"]["fn"], s["weighted_counts"]["tn"]
    return {
        "dropped": s["fn"] + s["tn"],
        "about_city": s["fn"],
        "share": w_fn / (w_fn + w_tn) if w_fn + w_tn > 0 else None,
    }


def category_scores(
    pred: Mapping[Hashable, object],
    ref: Mapping[Hashable, str],
    labels: Sequence[str],
    rule: Mapping,
    weights: Mapping[Hashable, float] | None = None,
) -> dict:
    """Overall Cohen's kappa of a labeler's category against the reference, and per category
    the one-against-the-rest kappa where the reference holds at least ``min_reference_items``
    of it. Passes when every such category is at or over ``min_kappa``. A missing answer
    counts as a disagreement (an answer outside the label list). ``weights`` (item -> weight)
    weight every kappa to the city's pool, as the news gate does; the reference count that
    decides whether a category is judged stays a count."""
    ids = [i for i, r in ref.items() if r in labels]
    got = [pred.get(i) if pred.get(i) in labels else "_none" for i in ids]
    want = [ref[i] for i in ids]
    w = None if weights is None else _item_weights(weights, ids)
    overall, n = cohen_kappa(got, want, w)
    per = {}
    for lab in labels:
        n_ref = sum(1 for x in want if x == lab)
        if n_ref < rule["min_reference_items"]:
            continue
        k, _ = cohen_kappa([g == lab for g in got], [x == lab for x in want], w)
        per[lab] = {"reference_items": n_ref, "kappa": k}
    passes = bool(per) and all(
        v["kappa"] is not None and v["kappa"] >= rule["min_kappa"] for v in per.values()
    )
    return {
        "items": n,
        "unclear_reference": sum(1 for r in ref.values() if r not in labels),
        "missing_answer": sum(1 for g in got if g == "_none"),
        "kappa": overall,
        "by_category": per,
        "passes": passes,
    }


# -- D3: publishers' own sections ------------------------------------------------------------------
def local_section(url: str, city: str, local: Iterable[str], city_id_counts: bool) -> bool:
    words = {w.lower().replace("_", "-") for w in local}
    if city_id_counts:
        words.add(city)
    return any(seg in words for seg in path_segments(url)[:-1])


def section_agreement(
    items: Sequence[Mapping],
    answers: Mapping[str, Mapping[Hashable, Mapping | None]],
    *,
    category_sections: Mapping[str, Sequence[str]],
    local: Iterable[str],
    city_id_counts: bool = True,
    positive: Iterable = ("mainly",),
) -> dict:
    """Per city-language and per source (``answers``: source -> item -> answer row): of the
    items filed under a category section, the share the source put in that category; of the
    items filed under a local section, the share it calls mainly about the city (and mainly or
    partly). ``items`` carry ``item_id``, ``url``, ``city`` and ``language``. Report only.
    An "unclear" answer (the panel without a majority) neither agrees nor disagrees with the
    section: it is left out of the share and counted, as in the other checks. A missing answer
    from a labeler counts as not agreeing (it did not put the item there)."""
    pos = set(positive)
    groups: dict[tuple, list[Mapping]] = defaultdict(list)
    for it in items:
        groups[(it["city"], it.get("language") or "und")].append(it)
    out = {}
    for (city, lang), its in sorted(groups.items()):
        cat_sec = {it["item_id"]: section_category(it["url"], category_sections) for it in its}
        loc = {it["item_id"] for it in its if local_section(it["url"], city, local, city_id_counts)}
        row = {
            "items": len(its),
            "in_category_section": sum(1 for v in cat_sec.values() if v),
            "in_local_section": len(loc),
            "sources": {},
        }
        for src, ans in answers.items():
            cats = [((ans.get(i) or {}).get("category"), s) for i, s in cat_sec.items() if s]
            cat_hits = [c == s for c, s in cats if c != UNCLEAR]
            about_all = [(ans.get(i) or {}).get("about_city") for i in loc]
            about = [a for a in about_all if a != UNCLEAR]
            row["sources"][src] = {
                "category_unclear": len(cats) - len(cat_hits),
                "local_unclear": len(about_all) - len(about),
                "category_agrees": sum(cat_hits) / len(cat_hits) if cat_hits else None,
                "local_mainly": sum(a in pos for a in about) / len(about) if about else None,
                "local_mainly_or_partly": (
                    sum(a in pos or a == "partly" for a in about) / len(about) if about else None
                ),
            }
        out[f"{city}|{lang}"] = row
    return out


# -- E: bias-corrected shares ----------------------------------------------------------------------
def pool_weights(keys: Sequence[tuple[str, str]]) -> np.ndarray:
    """Weights that make a weighted mean over items equal the site's published average: per
    item 1 / (items in its outlet-month x outlets present that month x months). ``keys`` are
    (outlet, month) per item. The weights sum to 1."""
    if not keys:
        return np.zeros(0)
    per_om = Counter(keys)
    outlets: dict[str, set] = defaultdict(set)
    for o, m in per_om:
        outlets[m].add(o)
    n_months = len(outlets)
    return np.array([1.0 / (per_om[(o, m)] * len(outlets[m]) * n_months) for o, m in keys])


def _norm(w, n) -> np.ndarray:
    w = np.ones(n) if w is None else np.asarray(w, dtype=float)
    if len(w) != n:
        raise ValueError("one weight per item")
    if not np.all(np.isfinite(w)) or np.any(w < 0):
        raise ValueError("a weight is negative or not a number")
    if n == 0 or w.sum() <= 0:
        raise ValueError("weights must sum to more than zero")
    return w / w.sum()


def _wmean_cov(x: np.ndarray, y: np.ndarray, w: np.ndarray) -> tuple[float, float, float]:
    """Weighted means of x and y and the linearized (Hajek) covariance of the two means."""
    mx, my = float(w @ x), float(w @ y)
    n = len(w)
    if n < 2:
        return mx, my, math.inf
    c = float(np.sum(w**2 * (x - mx) * (y - my))) * n / (n - 1)
    return mx, my, c


def _ratio(num: float, den: float, v_num: float, v_den: float, cov: float) -> dict:
    if den <= 0:
        return {"share": None, "variance": None, "numerator": num, "denominator": den}
    r = num / den
    var = (v_num - 2 * r * cov + r * r * v_den) / den**2
    return {
        "share": r,
        "variance": max(var, 0.0),
        "numerator": num,
        "denominator": den,
    }


def ppi_ratio(
    f_num: Sequence[float],
    f_den: Sequence[float],
    g_num: Sequence[float],
    g_den: Sequence[float],
    h_num: Sequence[float],
    h_den: Sequence[float],
    *,
    w_unlabeled: Sequence[float] | None = None,
    w_labeled: Sequence[float] | None = None,
) -> dict:
    """Prediction-powered inference (Angelopoulos et al. 2023) for a ratio of two means.

    Unlabeled set (Jev on the draw): ``f_num``, ``f_den`` per item, weights ``w_unlabeled``.
    Labeled set (the panel's reference sample): reference values ``g_num``, ``g_den`` and
    Jev's values ``h_num``, ``h_den`` on the same items, weights ``w_labeled``.
    Each mean is Jev's weighted mean on the draw plus the weighted mean of the reference minus
    Jev on the labeled set; the share is their ratio, its variance by the delta method. For a
    share of an issue among kept items: num = kept and in the issue, den = kept.
    """
    _finite("ppi_ratio", f_num, f_den, g_num, g_den, h_num, h_den)
    f_num, f_den = np.asarray(f_num, float), np.asarray(f_den, float)
    g_num, g_den = np.asarray(g_num, float), np.asarray(g_den, float)
    h_num, h_den = np.asarray(h_num, float), np.asarray(h_den, float)
    if not (len(f_num) == len(f_den) and len(g_num) == len(g_den) == len(h_num) == len(h_den)):
        raise ValueError("every value list of a set must have one value per item")
    wu = _norm(w_unlabeled, len(f_num))
    wl = _norm(w_labeled, len(g_num))
    fn_m, fd_m, c_u = _wmean_cov(f_num, f_den, wu)
    _, _, v_un = _wmean_cov(f_num, f_num, wu)
    _, _, v_ud = _wmean_cov(f_den, f_den, wu)
    rn, rd = g_num - h_num, g_den - h_den
    rn_m, rd_m, c_l = _wmean_cov(rn, rd, wl)
    _, _, v_ln = _wmean_cov(rn, rn, wl)
    _, _, v_ld = _wmean_cov(rd, rd, wl)
    out = _ratio(fn_m + rn_m, fd_m + rd_m, v_un + v_ln, v_ud + v_ld, c_u + c_l)
    out.update(
        method="ppi",
        unlabeled_items=len(f_num),
        labeled_items=len(g_num),
        uncorrected_share=fn_m / fd_m if fd_m > 0 else None,
        correction=(rn_m, rd_m),
    )
    return out


def dsl_ratio(
    f_num: Sequence[float],
    f_den: Sequence[float],
    g_num: Sequence[float | None],
    g_den: Sequence[float | None],
    in_reference: Sequence[bool],
    prob: Sequence[float],
    *,
    weights: Sequence[float] | None = None,
) -> dict:
    """Design-based supervised learning (Egami et al. 2023) for a ratio of two means, over
    the whole draw. Per item the pseudo-outcome is Jev's value plus, for items in the
    reference sample, (reference - Jev) / the item's known chance of being sampled. Valid
    when the reference sample's chances are known and above zero, whatever Jev's errors."""
    f_num, f_den = np.asarray(f_num, float), np.asarray(f_den, float)
    r = np.asarray(in_reference, bool)
    pi = np.asarray(prob, float)
    n = len(f_num)
    if not (len(f_den) == len(g_num) == len(g_den) == len(r) == len(pi) == n):
        raise ValueError("one value per item in every list")
    _finite("dsl_ratio", f_num, f_den)
    if np.any(r & ~((pi > 0) & (pi <= 1))):
        raise ValueError("an item in the reference sample has a sampling chance outside (0, 1]")
    if any(g_num[i] is None or g_den[i] is None for i in np.flatnonzero(r)):
        raise ValueError("an item in the reference sample has no reference value")
    _finite(
        "dsl_ratio reference",
        [g_num[i] for i in np.flatnonzero(r)],
        [g_den[i] for i in np.flatnonzero(r)],
    )
    gn = np.array([0.0 if v is None else v for v in g_num], float)
    gd = np.array([0.0 if v is None else v for v in g_den], float)
    safe = np.where(r, pi, 1.0)
    yn = f_num + r * (gn - f_num) / safe
    yd = f_den + r * (gd - f_den) / safe
    w = _norm(weights, n)
    mn, md, c = _wmean_cov(yn, yd, w)
    _, _, vn = _wmean_cov(yn, yn, w)
    _, _, vd = _wmean_cov(yd, yd, w)
    out = _ratio(mn, md, vn, vd, c)
    out.update(method="dsl", items=n, reference_items=int(r.sum()))
    return out


def holm(pvals: Mapping[str, float | None], alpha: float) -> list[str]:
    """Holm's step-down method: the keys rejected at family-wise level ``alpha``. Keys with
    no p-value are not tested."""
    tested = {k: p for k, p in pvals.items() if p is not None}
    if any(not (0.0 <= p <= 1.0) for p in tested.values()):
        # a NaN sorted among the p-values stops the step-down early and hides real rejections
        raise ValueError("a p-value is not a number between 0 and 1")
    order = sorted(tested, key=lambda k: tested[k])
    rejected = []
    for i, k in enumerate(order):
        if tested[k] <= alpha / (len(order) - i):
            rejected.append(k)
        else:
            break
    return rejected


def stable_error(rectifier_by_year: Mapping[str, Sequence[float]]) -> dict:
    """Does Jev's measured error (reference minus Jev, per labeled item) differ across years?
    One test per issue: the years' means against their pooled mean (Cochran's Q with the
    pooled within-year variance; chi-square with years - 1 degrees of freedom). Years with
    no item are left out. The p-values of one city-language's issues then go through ``holm``
    at the spec's 5%: an issue rejected there is not drawn (DECISIONS.md, "Intervals")."""
    years = {y: np.asarray(v, float) for y, v in sorted(rectifier_by_year.items()) if len(v)}
    if any(not np.all(np.isfinite(v)) for v in years.values()):
        raise ValueError("stable_error: an error value is missing or not a number")
    rows = {y: {"items": len(v), "mean": float(v.mean())} for y, v in years.items()}
    if len(years) < 2:
        return {"years": rows, "q": None, "df": 0, "p": None}
    n = np.array([len(v) for v in years.values()], float)
    m = np.array([v.mean() for v in years.values()])
    resid = sum(float(((v - v.mean()) ** 2).sum()) for v in years.values())
    dof = n.sum() - len(years)
    mu = float((n * m).sum() / n.sum())
    spread = float((n * (m - mu) ** 2).sum())
    if dof <= 0 or resid <= 0:
        q = 0.0 if spread <= 1e-15 else math.inf
    else:
        q = spread / (resid / dof)
    df = len(years) - 1
    return {"years": rows, "q": q, "df": df, "p": IV.chi2_sf(q, df)}


def shown_interval(
    share: float | None, variance: float | None, n_nominal: float, rule: Mapping
) -> dict:
    """Interval and the NCHS check (``news_spec.yml`` interval) for one corrected share. A
    corrected share can leave [0, 1]; it is clipped for the interval and that is reported."""
    if share is None or variance is None:
        return {"shown": False, "reason": "no estimate", "interval": None}
    if math.isnan(share) or math.isnan(variance):
        raise ValueError("shown_interval: the share or its variance is not a number")
    p = min(max(share, 0.0), 1.0)
    lo, hi = IV.korn_graubard(p, variance, n_nominal, rule["level"])
    n_eff = IV.effective_n(p, variance, n_nominal)
    shown, reason = IV.nchs_present(p, lo, hi, n_nominal, n_eff, rule)
    return {
        "share": p,
        "clipped": p != share,
        "interval": [lo, hi],
        "effective_items": n_eff,
        "shown": shown,
        "reason": reason,
    }


# -- F: topic-mix line ---------------------------------------------------------------------------
def mix_shift(a: Mapping[str, float], b: Mapping[str, float], rule: Mapping) -> dict:
    """Total variation distance between two topic mixes and the largest single move, against
    ``max_total_variation`` and ``max_issue_points`` (``news_spec.yml``; both are shares, so
    0.05 is 5 points)."""
    for mix in (a, b):
        if any(not math.isfinite(v) or v < 0 for v in mix.values()):
            raise ValueError("mix_shift: a count is negative or not a number")
    labels = sorted(set(a) | set(b))
    sa, sb = sum(a.values()), sum(b.values())
    if sa <= 0 or sb <= 0:
        return {"tvd": None, "max_move": None, "issue": None, "passes": False}
    moves = {k: b.get(k, 0) / sb - a.get(k, 0) / sa for k in labels}
    tvd = 0.5 * sum(abs(v) for v in moves.values())
    worst = max(moves, key=lambda k: abs(moves[k]))
    return {
        "tvd": tvd,
        "max_move": moves[worst],
        "issue": worst,
        "passes": tvd <= rule["max_total_variation"] + 1e-12
        and abs(moves[worst]) <= rule["max_issue_points"] + 1e-12,
    }


def site_mix(counts: Mapping[tuple[str, str], Mapping[str, int]]) -> dict[str, float]:
    """The published topic mix from label counts per (outlet, month): mean over months of the
    mean over present outlets of each outlet's label shares."""
    by_month: dict[str, list[Mapping[str, int]]] = defaultdict(list)
    for (_o, m), c in counts.items():
        if sum(c.values()) > 0:
            by_month[m].append(c)
    if not by_month:
        return {}
    total: Counter = Counter()
    for cs in by_month.values():
        for c in cs:
            n = sum(c.values())
            for k, v in c.items():
                total[k] += v / n / len(cs) / len(by_month)
    return dict(total)


def unreadable_shift(
    all_counts: Mapping[tuple[str, str], Mapping[str, int]],
    readable_counts: Mapping[tuple[str, str], Mapping[str, int]],
    rule: Mapping,
) -> dict:
    """Spec F: headline-label mix of every drawn item against the mix of readable items
    reweighted within outlet-month (each outlet-month keeps its place in the average however
    many of its pages were readable). Outlet-months with no readable page drop out and are
    counted. Readable pages are a part of the drawn ones: an outlet-month not in the draw, or
    more readable pages of a label than were drawn, is an error in the input."""
    for k, c in readable_counts.items():
        if sum(c.values()) and k not in all_counts:
            raise ValueError(f"unreadable_shift: readable pages for {k}, which is not in the draw")
        drawn = all_counts.get(k, {})
        over = [lab for lab, v in c.items() if v > drawn.get(lab, 0)]
        if over:
            raise ValueError(f"unreadable_shift: more readable pages than drawn for {k}: {over}")
    lost = sum(
        1
        for k, c in all_counts.items()
        if sum(c.values()) and not sum(readable_counts.get(k, {}).values())
    )
    res = mix_shift(site_mix(all_counts), site_mix(readable_counts), rule)
    res["outlet_months_without_readable_page"] = lost
    return res
