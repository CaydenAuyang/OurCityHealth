"""Checking the news labels (BRIEF.md section 5).

For each city and language:

1. **Draw** a stratified sample of labeled items: about 300, at least 20 per label, spread
   across outlets and years, in a fixed seeded order with spares for pages that cannot be read.
2. **Three coders** from different model families read each article's real headline and
   opening lines, blind to every other label (``coding.run`` with the validation prompt).
3. **Score.** The reference label is the majority of the three coders. The labeler's labels
   (which saw only the web address and GDELT's themes) are compared with it: kappa,
   precision and recall per category, weighted back to the full labeled sample. The coders'
   agreement with each other is reported too, as a check on the reference.
4. **Publishers' sections.** Where an address carries a section the editors chose (crime,
   business, property...), it is compared with the labels over the whole labeled sample.

A category is published in a city only when its kappa is at least the gate in
``config/gates.yml`` in every language of that city. No model writes a number here.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence

import numpy as np

from ..agreement import category_kappa, rake_weights, weighted_kappa
from .coding import LABELS
from .textprep import path_segments

OTHER_LANGUAGE = "other"


# -- strata ------------------------------------------------------------------------------------
def language_groups(items: Sequence[Mapping], min_items: int) -> dict[str, str]:
    """Language code -> group. Languages with fewer than min_items items become 'other'."""
    n = Counter(it["lang"] for it in items)
    return {lang: (lang if k >= min_items else OTHER_LANGUAGE) for lang, k in n.items()}


def period(month: str) -> str:
    y = int(month[:4])
    return "2020-2021" if y <= 2021 else ("2022-2023" if y <= 2023 else "2024-2026")


# -- 1. draw -------------------------------------------------------------------------------------
def draw(
    pool: Sequence[Mapping],
    *,
    total: int,
    floor: int,
    oversample: int,
    seed: int,
    labels: Sequence[str] = LABELS,
) -> list[dict]:
    """Candidates for one city and language, in the order they should be used.

    pool: labeled items with item_id, outlet, month and category (the labeler's).
    Each label needs ``floor`` items plus a share of the rest in proportion to its share of
    the pool. Candidates are listed round-robin over (outlet, period) cells in a seeded
    order, ``oversample`` times as many as needed, so an unreadable page is replaced by the
    next candidate of the same label.
    """
    if not pool:
        return []
    shares = Counter(it["category"] for it in pool)
    n_pool = len(pool)
    extra = max(0, total - floor * len(labels))
    need = {c: floor + int(round(extra * shares.get(c, 0) / n_pool)) for c in labels}
    rng = np.random.default_rng(seed)
    out = []
    for c in labels:
        cells: dict[tuple[str, str], list[Mapping]] = defaultdict(list)
        for it in pool:
            if it["category"] == c:
                cells[(it["outlet"], period(it["month"]))].append(it)
        keys = sorted(cells)
        for k in keys:
            lst = sorted(cells[k], key=lambda it: it["item_id"])
            rng.shuffle(lst)
            cells[k] = lst
        rng.shuffle(keys)
        order: list[Mapping] = []
        while any(cells[k] for k in keys) and len(order) < need[c] * oversample:
            for k in keys:
                if cells[k] and len(order) < need[c] * oversample:
                    order.append(cells[k].pop())
        for i, it in enumerate(order, start=1):
            out.append({**it, "order_in_category": i, "need": need[c]})
    return out


def take(candidates: Sequence[Mapping], readable: set[str]) -> list[dict]:
    """The first ``need`` readable candidates of each label."""
    got: Counter = Counter()
    out = []
    for c in candidates:
        if c["item_id"] in readable and got[c["category"]] < c["need"]:
            got[c["category"]] += 1
            out.append(dict(c))
    return out


# -- 3. score ------------------------------------------------------------------------------------
def majority(labels: Sequence[str | None]) -> str | None:
    """The label at least two of three coders gave, else None."""
    k = Counter(x for x in labels if x is not None).most_common(1)
    return k[0][0] if k and k[0][1] >= 2 else None


def _bootstrap_kappa(a, b, w, label, seed: int, reps: int = 400) -> list[float] | None:
    rng = np.random.default_rng(seed)
    n = len(a)
    vals = []
    for _ in range(reps):
        idx = rng.integers(0, n, n)
        k = category_kappa(a[idx], b[idx], w[idx], label)
        if not np.isnan(k):
            vals.append(k)
    if len(vals) < reps // 2:
        return None
    return [round(float(np.quantile(vals, 0.025)), 6), round(float(np.quantile(vals, 0.975)), 6)]


def _bootstrap_overall(a, b, w, labels, seed: int, reps: int = 400) -> list[float] | None:
    rng = np.random.default_rng(seed)
    n = len(a)
    vals = []
    for _ in range(reps):
        idx = rng.integers(0, n, n)
        k = weighted_kappa(a[idx], b[idx], w[idx], labels)
        if not np.isnan(k):
            vals.append(k)
    if len(vals) < reps // 2:
        return None
    return [round(float(np.quantile(vals, 0.025)), 6), round(float(np.quantile(vals, 0.975)), 6)]


def _weighted_pr(c1: np.ndarray, ref: np.ndarray, w: np.ndarray, label: str):
    tp = w[(c1 == label) & (ref == label)].sum()
    pred = w[c1 == label].sum()
    actual = w[ref == label].sum()
    precision = float(tp / pred) if pred > 0 else None
    recall = float(tp / actual) if actual > 0 else None
    return precision, recall


def score(
    sample: Sequence[Mapping],
    *,
    pool_category_counts: Mapping[str, int],
    pool_outlet_counts: Mapping[str, int],
    min_kappa: float,
    coders: Sequence[str] = ("coder_a", "coder_b", "coder_c"),
    labels: Sequence[str] = LABELS,
    seed: int = 0,
    label_key: str = "category",
) -> dict:
    """Score one city and language.

    sample rows: item_id, outlet, category (the labeler's), and for each coder role
    ``{role}_category`` and ``{role}_about_city``. Rows where a coder has no label are
    dropped.

    ``label_key`` names the label being checked against the coders. It is the labeler's own
    ``category`` unless another model is being checked on the labeler's sample: the weights
    always come from ``category``, the label each item was drawn under.
    """
    rows = [r for r in sample if all(r.get(f"{c}_category") for c in coders)]
    n_all = len(rows)
    refs = [majority([r[f"{c}_category"] for c in coders]) for r in rows]
    keep = [i for i, ref in enumerate(refs) if ref is not None]
    rows_k = [rows[i] for i in keep]
    ref = np.array([refs[i] for i in keep])
    c1 = np.array([r[label_key] for r in rows_k])
    out: dict = {
        "n_items": n_all,
        "n_with_reference": len(rows_k),
        "n_no_majority": n_all - len(rows_k),
    }
    if not rows_k:
        out.update({"overall_kappa": None, "categories": {}, "share_about_city": None})
        return out
    w = rake_weights(
        [r["category"] for r in rows_k],
        pool_category_counts,
        [r["outlet"] for r in rows_k],
        pool_outlet_counts,
    )
    kap_all = weighted_kappa(c1, ref, w, labels)
    out["overall_kappa"] = None if np.isnan(kap_all) else round(float(kap_all), 6)
    out["overall_kappa_interval"] = _bootstrap_overall(c1, ref, w, labels, seed)
    out["overall_agreement"] = round(float((w * (c1 == ref)).sum() / w.sum()), 6)

    # coders with each other, unweighted, over every row
    pairs = {}
    for i, a in enumerate(coders):
        for b in coders[i + 1 :]:
            xa = np.array([r[f"{a}_category"] for r in rows])
            xb = np.array([r[f"{b}_category"] for r in rows])
            kp = weighted_kappa(xa, xb, None, labels)
            pairs[f"{a}|{b}"] = None if np.isnan(kp) else round(float(kp), 6)
    out["coder_pair_kappa"] = pairs

    cats = {}
    for k in labels:
        n_ref = int((ref == k).sum())
        n_c1 = int((c1 == k).sum())
        kap = category_kappa(c1, ref, w, k) if (n_ref or n_c1) else float("nan")
        kap = None if np.isnan(kap) else round(float(kap), 6)
        p, rc = _weighted_pr(c1, ref, w, k)
        cats[k] = {
            "n_reference": n_ref,
            "n_labeler": n_c1,
            "kappa": kap,
            "kappa_interval": (
                _bootstrap_kappa(c1, ref, w, k, seed + LABELS.index(k)) if kap is not None else None
            ),
            "precision": None if p is None else round(p, 6),
            "recall": None if rc is None else round(rc, 6),
            "passes": kap is not None and kap >= min_kappa,
            "threshold": min_kappa,
        }
    out["categories"] = cats

    # about the city: majority of coders; 'no' only when at least two coders said no
    not_about = np.array(
        [majority([r.get(f"{c}_about_city") for c in coders]) == "no" for r in rows_k]
    )
    out["share_about_city"] = round(float(1 - (w * not_about).sum() / w.sum()), 6)
    out["share_about_city_unweighted"] = round(float(1 - not_about.mean()), 6)
    return out


def city_decision(by_language: Mapping[str, Mapping], labels: Sequence[str] = LABELS) -> dict:
    """A category passes in a city when it passes in every language scored there.

    A language group marked ``decides: False`` (fewer labeled items than a language needs to
    be its own group, so too few to sample) is reported but does not decide."""
    out = {}
    for k in labels:
        results = [
            v["categories"].get(k, {})
            for v in by_language.values()
            if v.get("categories") and v.get("decides", True)
        ]
        out[k] = bool(results) and all(r.get("passes") for r in results)
    return out


def share_about_city(
    by_language: Mapping[str, Mapping], weights: Mapping[str, int]
) -> float | None:
    """The city's share of items about the city: each language's share, weighted by its
    number of labeled items."""
    num = den = 0.0
    for lang, v in by_language.items():
        s = v.get("share_about_city")
        if s is None:
            continue
        num += s * weights.get(lang, 0)
        den += weights.get(lang, 0)
    return round(num / den, 6) if den else None


# -- 4. publishers' sections ---------------------------------------------------------------------
def section_category(url: str, sections: Mapping[str, Sequence[str]]) -> str | None:
    """The category of the first path segment that names a known section, else None."""
    lookup = {w: cat for cat, words in sections.items() for w in words}
    for seg in path_segments(url)[:-1]:  # the last segment is the article itself
        if seg in lookup:
            return lookup[seg]
    return None


def section_reference(items: Sequence[Mapping], sections: Mapping[str, Sequence[str]]) -> dict:
    """Over every labeled item whose address names a section: per category, how many items the
    section holds, the share of them the labeler put in that category (agreement with the
    editors), and the share of the labeler's items in that category that sit in its section."""
    sec = [(it, section_category(it["url"], sections)) for it in items]
    with_sec = [(it, s) for it, s in sec if s is not None]
    out = {"n_items": len(items), "n_with_section": len(with_sec), "categories": {}}
    for cat in sections:
        in_sec = [it for it, s in with_sec if s == cat]
        labeled = [(it, s) for it, s in with_sec if it["category"] == cat]
        agree = sum(1 for it in in_sec if it["category"] == cat)
        out["categories"][cat] = {
            "n_in_section": len(in_sec),
            "labeled_as_section": round(agree / len(in_sec), 6) if in_sec else None,
            "n_labeled_with_any_section": len(labeled),
            "labeled_in_section": (
                round(sum(1 for _, s in labeled if s == cat) / len(labeled), 6) if labeled else None
            ),
        }
    return out
