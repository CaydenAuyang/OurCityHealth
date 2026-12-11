"""From the working files of a pull to what the repo keeps.

``step_build`` writes:

* ``v3/pipeline/inputs/news/``: aggregates only (label counts per city, outlet and month;
  items per outlet and month; panels; validation scores; a public audit sample; run
  metadata). No article text. ``och_pipeline build`` reads these to write ``v3/data/``.
* ``v3/docs/news/GATES.md``: every city tried, what was measured and whether it passes.
* ``v3/docs/news/VALIDATION.md``: agreement per city, language and category.

``load_city`` is what the data build calls.
"""

from __future__ import annotations

import csv
import gzip
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

from .. import config, gates
from ..jsonio import dumps
from . import build as B
from . import cities as C
from .coding import LABELS
from .panels import months_between

PIPELINE = Path(__file__).resolve().parents[3]
INPUTS = PIPELINE / "inputs" / "news"


# -- reading what is kept -------------------------------------------------------------------------
def _read_gz(path: Path) -> list[dict]:
    with gzip.open(path, "rt", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def available() -> bool:
    return (INPUTS / "meta.json").exists()


def load_city(city_id: str, contract_version: str) -> dict[str, dict] | None:
    """``{"news": doc, "validation": doc}`` for a city in the kept pull, else None."""
    if not available():
        return None
    meta = json.loads((INPUTS / "meta.json").read_text(encoding="utf-8"))
    panels = json.loads((INPUTS / "panels.json").read_text(encoding="utf-8"))
    scores = json.loads((INPUTS / "scores.json").read_text(encoding="utf-8"))
    if city_id not in meta["cities_labeled"]:
        return None
    counts: dict[tuple[str, str], Counter] = defaultdict(Counter)
    for r in _read_gz(INPUTS / "counts.csv.gz"):
        if r["city"] == city_id:
            counts[(r["outlet"], r["month"])][r["category"]] += int(r["n"])
    volume = {
        (r["outlet"], r["month"]): int(r["n_after_filter"])
        for r in _read_gz(INPUTS / "volume.csv.gz")
        if r["city"] == city_id
    }
    gcfg = config.load("gates")
    issues = config.issues()
    city_val = scores.get(city_id)
    news = B.build_news(
        city_id=city_id,
        contract_version=contract_version,
        issues=issues,
        gates_cfg=gcfg,
        panel=panels[city_id],
        counts=counts,
        outlet_volume=volume,
        months=meta["months"],
        city_val=city_val,
        retrieved_between=meta["retrieved_between"],
        # The pull's labeling record, with this city's own count (the pull's total is in meta).
        labeling={
            **meta["labeling"],
            "items_labeled": sum(sum(c.values()) for c in counts.values()),
        },
        city_filter=meta["city_filter"],
    )
    out = {"news": news}
    if city_val:
        audit = [r for r in _read_audit() if r["city"] == city_id]
        out["validation"] = B.build_validation(
            city_id=city_id,
            contract_version=contract_version,
            threshold=gcfg["news"]["min_kappa"],
            city_val=city_val,
            coders=meta["coders"],
            sample_rows=[r for r in meta["validation_rows"] if r["city"] == city_id],
            sections=city_val.get("sections"),
            audit={
                "n_items": len(audit),
                "file": "v3/pipeline/inputs/news/audit_sample.csv",
                "how_to_flag": (
                    "Open an issue on the repository with the item's address and the label you "
                    "think is right."
                ),
            },
            issues=[i["id"] for i in issues if "news" in i["voices"]],
            stability=B.stable_panel_check(
                counts,
                outlets=[o["id"] for o in panels[city_id]],
                months=meta["months"],
                issues=[i["id"] for i in issues if "news" in i["voices"]],
                rule=gcfg["news"]["stable_panel"],
            ),
        )
    return out


def _read_audit() -> list[dict]:
    path = INPUTS / "audit_sample.csv"
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


# -- the gates table ------------------------------------------------------------------------------
def gate_rows(
    *,
    panels: dict[str, list],
    tried: list[str],
    labeled_counts: dict[str, dict],
    months: list[str],
    scores: dict[str, dict],
    gcfg: dict,
) -> list[dict]:
    """One row per city tried: the news gate's checks and the categories that pass."""
    n = gcfg["news"]
    rows = []
    for cid in tried:
        panel = panels.get(cid, [])
        if cid not in labeled_counts:
            g = gates.news_gate(
                min_outlets=len(panel),
                months_below=None,
                median_items=None,
                share_about_city=None,
                cfg=gcfg,
            )
            rows.append(
                {"city": cid, "outlets": len(panel), "gate": g, "stage": "panel", "kept": []}
            )
            continue
        per_month = B.monthly_panel(labeled_counts[cid], [o["id"] for o in panel], months)
        meas = B.gate_measures(per_month, n["outlets_since"], n["min_outlets_every_month"])
        sv = scores.get(cid)
        g = gates.news_gate(
            min_outlets=meas["min_outlets"],
            months_below=meas["months_below"],
            median_items=meas["median_items"],
            share_about_city=None if not sv else sv.get("share_about_city"),
            cfg=gcfg,
        )
        issue_ids = [i["id"] for i in config.issues() if "news" in i["voices"]]
        stab = B.stable_panel_check(
            labeled_counts[cid],
            outlets=[o["id"] for o in panel],
            months=months,
            issues=issue_ids,
            rule=n["stable_panel"],
        )
        kept = [
            k
            for k, ok in (sv or {}).get("decision", {}).items()
            if ok and k in issue_ids and stab["issues"][k]["agrees"]
        ]
        rows.append(
            {
                "city": cid,
                "outlets": len(panel),
                "gate": g,
                "stage": "validated" if sv else "labeled",
                "kept": kept,
                "stability": stab,
            }
        )
    return rows


def _fmt_check(check: dict) -> str:
    m = check["measured"]
    if check["id"] == "outlets":
        if isinstance(m, dict):
            low, below = m.get("fewest_outlets_in_a_month"), m.get("months_below")
            if below is None:
                text = f"{low} in panel"
            else:
                text = f"{low}" + (f" ({below} months below)" if below else "")
        else:
            text = f"{m} in panel"
    elif check["id"] == "about_city":
        text = "not measured" if m is None else f"{m * 100:.1f}%"
    elif check["id"] == "items":
        text = "not measured" if m is None else f"{m:g}"
    else:
        text = str(m)
    return ("pass " if check["passes"] else "fail ") + text


def gates_markdown(rows: list[dict], gcfg: dict, issue_names: dict[str, str]) -> str:
    n = gcfg["news"]
    passing = [r for r in rows if r["gate"]["passes"] and r["kept"]]
    lines = [
        "# News gates",
        "",
        "Generated by `python -m och_pipeline news build`. Do not edit by hand.",
        "",
        "Gates from `v3/pipeline/config/gates.yml`"
        f" (news frozen: {str(bool(n.get('frozen'))).lower()}):"
        f" {n['min_outlets_every_month']} or more outlets present every month since"
        f" {n['outlets_since']}, a median of {n['min_median_items_per_month']} or more labeled"
        f" items a month, {n['min_share_about_city']:.0%} or more of sampled items about the"
        f" city, and a category is shown only at kappa {n['min_kappa']} or higher.",
        "",
        f"Cities tried: {len(rows)}. Passing the news gate with at least one category:"
        f" {len(passing)}.",
        "",
        "| City | Panel outlets | Outlets every month | Median items a month | About the city"
        " | Categories kept | News published |",
        "| :-- | --: | :-- | :-- | :-- | :-- | :-- |",
    ]
    for r in sorted(rows, key=lambda r: (not (r["gate"]["passes"] and r["kept"]), r["city"])):
        ch = {c["id"]: c for c in r["gate"]["checks"]}
        kept = ", ".join(issue_names.get(k, k) for k in r["kept"]) or "none"
        lines.append(
            f"| {r['city']} | {r['outlets']} | {_fmt_check(ch['outlets'])} | "
            f"{_fmt_check(ch['items'])} | {_fmt_check(ch['about_city'])} | {kept} | "
            f"{'yes' if r['gate']['passes'] and r['kept'] else 'no'} |"
        )
    return "\n".join(lines) + "\n"


def stability_markdown(rows: list[dict], issue_names: dict[str, str]) -> list[str]:
    """The panel-stability comparison, for the validation report."""
    out = [
        "## Panel stability",
        "",
        "GDELT does not read every outlet every month, so the outlets behind a month's share"
        " change. For each city and issue the published share is compared with one built only"
        " from outlets present in nearly every month. A category is shown only where the two"
        " agree (rule in `config/gates.yml`, news.stable_panel).",
        "",
    ]
    for r in rows:
        st = r.get("stability")
        if not st:
            continue
        out += [
            f"### {r['city']}",
            "",
            f"Steady outlets: {', '.join(st['stable_outlets']) or 'none'}.",
        ]
        if not st["checkable"]:
            out += ["", st["note"], ""]
            continue
        out += [
            "",
            "| Issue | Rolling correlation | Change, published | Change, steady outlets | Agree |",
            "| :-- | --: | --: | --: | :-- |",
        ]
        for k, v in st["issues"].items():
            out.append(
                f"| {issue_names.get(k, k)} | {v['rolling_corr']} | {v['change_published']} | "
                f"{v['change_stable']} | {'yes' if v['agrees'] else 'no'} |"
            )
        out.append("")
    return out


def validation_markdown(
    scores: dict, meta: dict, issue_names: dict[str, str], rows: list[dict] | None = None
) -> str:
    lines = [
        "# News validation",
        "",
        "Generated by `python -m och_pipeline news build`. Do not edit by hand.",
        "",
        "Checked by three independent models and against publishers' own sections.",
        "",
        f"The labeler ({meta['labeling']['model']}) read only the headline words in each web"
        " address and GDELT's topic tags. Three coders from different model families read the"
        " real headline and opening lines, blind to every other label: "
        + ", ".join(f"{c['role']} {c['model']}" for c in meta["coders"])
        + ". The reference label is the one at least two of the three gave. Kappa compares the"
        " labeler with that reference, weighted back to the full labeled sample. A category is"
        f" shown in a city only at kappa {meta['min_kappa']} or higher in every language.",
        "",
    ]
    for city, sv in sorted(scores.items()):
        lines += [f"## {city}", ""]
        about = sv.get("share_about_city")
        lines.append(
            f"About the city: {'not measured' if about is None else f'{about * 100:.1f}%'}."
        )
        lines.append("")
        for lang, v in sorted(sv["by_language"].items()):
            pk = v.get("coder_pair_kappa") or {}
            lines += [
                f"### {city}, language {lang}",
                "",
                f"Items: {v['n_items']} ({v['n_no_majority']} with no majority, left out)."
                f" Overall kappa {v['overall_kappa']}."
                + (
                    ""
                    if v.get("decides", True)
                    else f" Only {v.get('pool_items')} labeled items in this group, too few to"
                    " sample, so it is reported here and does not decide the city."
                )
                + (
                    " Coders with each other: "
                    + ", ".join(f"{k.replace('|', ' and ')} {x}" for k, x in pk.items())
                    + "."
                    if pk
                    else ""
                ),
                "",
                "| Category | Reference items | Kappa | Interval | Precision | Recall | Kept |",
                "| :-- | --: | --: | :-- | --: | --: | :-- |",
            ]
            for k in LABELS:
                c = v["categories"].get(k)
                if not c:
                    continue
                iv = c["kappa_interval"]
                lines.append(
                    f"| {issue_names.get(k, k)} | {c['n_reference']} | {c['kappa']} | "
                    f"{'' if not iv else f'{iv[0]} to {iv[1]}'} | {c['precision']} | "
                    f"{c['recall']} | {'yes' if c['passes'] else 'no'} |"
                )
            lines.append("")
        sec = sv.get("sections") or {}
        if sec.get("n_with_section"):
            lines += [
                f"Publishers' sections: {sec['n_with_section']} of {sec['n_items']} labeled items"
                " sit in a section named in `config/news_sections.yml`.",
                "",
                "| Section category | Items in section | Labeled as that category |",
                "| :-- | --: | --: |",
            ]
            for k, s in sec["categories"].items():
                if s["n_in_section"]:
                    lines.append(
                        f"| {issue_names.get(k, k)} | {s['n_in_section']} | "
                        f"{s['labeled_as_section']} |"
                    )
            lines.append("")
    lines += stability_markdown(rows or [], issue_names)
    return "\n".join(lines) + "\n"


# -- the build step -------------------------------------------------------------------------------
def step_build(args) -> None:
    from . import run as R  # noqa: PLC0415

    tag = args.tag
    c = R.cfg()
    gcfg = config.load("gates")
    first, last = R.window(c)
    months = months_between(first, last)
    panels = json.loads((R.WORK / "panels.json").read_text(encoding="utf-8"))
    meta_s = json.loads((R.WORK / f"sample_{tag}.json").read_text(encoding="utf-8"))
    labeled = R._labeled(tag)
    scores = json.loads((R.WORK / f"scores_{tag}.json").read_text(encoding="utf-8"))
    # The test cities were validated in the test run, and the all-cities draw skips them.
    # Their scores, audit rows and validation rows carry over from that run unchanged
    # (DECISIONS.md, News, 2026-12-11).
    carried = tag != "test" and (R.WORK / "scores_test.json").exists()
    if carried:
        test_scores = json.loads((R.WORK / "scores_test.json").read_text(encoding="utf-8"))
        for cid in R.TEST_CITIES:
            if cid in test_scores and cid not in scores:
                scores[cid] = test_scores[cid]
    INPUTS.mkdir(parents=True, exist_ok=True)

    # label counts and outlet volumes
    counts: dict[str, dict] = defaultdict(lambda: defaultdict(Counter))
    for it in labeled:
        counts[it["city"]][(it["outlet"], it["month"])][it["category"]] += 1
    # Carried test cities keep the test run's counts, volume and panel too, so their published
    # figures stay matched to the items they were validated on. The test run's kept inputs are
    # copied to work/news/inputs_test/ (DECISIONS.md, News, 2026-12-11).
    kept_test = R.WORK / "inputs_test"
    carried_inputs = carried and (kept_test / "counts.csv.gz").exists()
    carried_panels: dict = {}
    if carried_inputs:
        for cid in R.TEST_CITIES:
            counts.pop(cid, None)
        for r in _read_gz(kept_test / "counts.csv.gz"):
            if r["city"] in R.TEST_CITIES:
                counts[r["city"]][(r["outlet"], r["month"])][r["category"]] += int(r["n"])
        carried_panels = {
            k: v
            for k, v in json.loads((kept_test / "panels.json").read_text("utf-8")).items()
            if k in R.TEST_CITIES
        }
        panels = {**panels, **carried_panels}
    with gzip.open(INPUTS / "counts.csv.gz", "wt", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["city", "outlet", "month", "category", "n"])
        for cid in sorted(counts):
            for (o, m), cc in sorted(counts[cid].items()):
                for k in LABELS:
                    if cc.get(k):
                        w.writerow([cid, o, m, k, cc[k]])
    vol = R.read_csv_gz(R.WORK / f"monthly_{tag}.csv.gz")
    if carried_inputs:
        vol = [r for r in vol if r["city"] not in R.TEST_CITIES] + [
            r for r in _read_gz(kept_test / "volume.csv.gz") if r["city"] in R.TEST_CITIES
        ]
    with gzip.open(INPUTS / "volume.csv.gz", "wt", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["city", "outlet", "month", "n_pulled", "n_after_filter"])
        for r in sorted(vol, key=lambda r: (r["city"], r["outlet"], r["month"])):
            w.writerow([r["city"], r["outlet"], r["month"], r["n_pulled"], r["n_after_filter"]])

    # panels, with the share of addresses that carry no headline words
    no_words: dict[tuple[str, str], list[bool]] = defaultdict(list)
    for it in labeled:
        no_words[(it["city"], it["outlet"])].append(not it["headline"])
    kept_panels = {}
    for cid in meta_s["cities"]:
        if cid in carried_panels:
            kept_panels[cid] = carried_panels[cid]
            continue
        kept_panels[cid] = [
            {
                **o,
                "number_only_addresses": (
                    sum(no_words[(cid, o["id"])]) / len(no_words[(cid, o["id"])]) >= 0.9
                    if no_words[(cid, o["id"])]
                    else False
                ),
            }
            for o in panels[cid]
        ]
    (INPUTS / "panels.json").write_text(dumps(kept_panels), encoding="utf-8")
    (INPUTS / "scores.json").write_text(dumps(scores), encoding="utf-8")

    # public audit sample: up to N validation items per city, seeded
    sample = R._validation_sample(tag)
    coder = {
        role: {r["item_id"]: r for r in R.read_jsonl(R.WORK / f"coder_{role}_{tag}.jsonl")}
        for role in c["validation"]["roles"]
    }
    coder_files = {role: [R.WORK / f"coder_{role}_{tag}.jsonl"] for role in coder}
    if carried:
        have = {x["city"] for x in sample}
        sample = [
            x
            for x in R._validation_sample("test")
            if x["city"] in R.TEST_CITIES and x["city"] not in have
        ] + sample
        for role in coder:
            path = R.WORK / f"coder_{role}_test.jsonl"
            coder[role] = {**{r["item_id"]: r for r in R.read_jsonl(path)}, **coder[role]}
            coder_files[role].insert(0, path)
    # One seeded sequence per run, in city order. Carried test cities get their own sequence,
    # so their audit rows are exactly the test run's.
    test_set = set(R.TEST_CITIES) if carried else set()
    rngs = {
        True: random.Random(c["validation"]["seed"]),
        False: random.Random(c["validation"]["seed"]),
    }
    with (INPUTS / "audit_sample.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        roles = c["validation"]["roles"]
        w.writerow(["city", "language", "outlet", "month", "url", "labeler", *roles])
        for cid in sorted({x["city"] for x in sample}):
            sub = [x for x in sample if x["city"] == cid]
            rngs[cid in test_set].shuffle(sub)
            for x in sorted(
                sub[: c["validation"]["audit_sample_per_city"]], key=lambda x: x["url"]
            ):
                w.writerow(
                    [cid, x["lang_group"], x["outlet"], x["month"], x["url"], x["category"]]
                    + [coder[r].get(x["item_id"], {}).get("category", "") for r in roles]
                )

    from .models import role as model_role  # noqa: PLC0415

    def versions(path: Path) -> list[str]:
        return sorted({r.get("model_version", "") for r in R.read_jsonl(path)} - {""})

    lab = c["labeling"]
    meta = {
        "window": [first, last],
        "months": months,
        "retrieved_between": [meta_s["retrieved"], meta_s["retrieved"]],
        "cities_tried": sorted(panels),
        "cities_extracted": meta_s["cities"],
        "cities_labeled": sorted(counts),
        "city_filter": (
            "An item counts for a city when GDELT places it within the city's radius "
            "(config/news.yml city_match). Pages that are not articles and repeated addresses "
            "are dropped."
        ),
        "labeling": {
            "model": model_role(lab["role"])["model"],
            "model_details": {
                "listed_name": None,
                "version": ", ".join(versions(R.WORK / f"labels_{tag}.jsonl")) or None,
                "listed_on": meta_s["retrieved"],
            },
            "prompt_version": lab["prompt_version"],
            "labels": len(LABELS),
            "reads": "The headline words in each article's web address plus GDELT's theme tags.",
            "items_labeled": len(labeled),
        },
        "coders": [
            {
                "role": r,
                "model": model_role(r)["model"],
                "model_details": {
                    "listed_name": None,
                    "version": ", ".join(
                        sorted({v for path in coder_files[r] for v in versions(path)})
                    )
                    or None,
                    "listed_on": meta_s["retrieved"],
                },
                "reads": "The article's real headline and opening lines, from the live page "
                "or the Internet Archive.",
            }
            for r in c["validation"]["roles"]
        ],
        "min_kappa": gcfg["news"]["min_kappa"],
        "validation_rows": [
            {
                "city": x["city"],
                "outlet": x["outlet"],
                "period": x["month"][:4],
                "not_about_city": _not_about(x, coder, c["validation"]["roles"]),
            }
            for x in sample
        ],
    }
    (INPUTS / "meta.json").write_text(dumps(meta), encoding="utf-8")

    names = {i["id"]: i["name"] for i in config.issues()}
    rows = gate_rows(
        panels=panels,
        tried=sorted(set(panels) | {x.id for x in C.load() if x.id in meta_s["cities"]}),
        labeled_counts=counts,
        months=months,
        scores=scores,
        gcfg=gcfg,
    )
    R.DOCS.mkdir(parents=True, exist_ok=True)
    (R.DOCS / "GATES.md").write_text(gates_markdown(rows, gcfg, names), encoding="utf-8")
    (R.DOCS / "VALIDATION.md").write_text(
        validation_markdown(scores, meta, names, rows), encoding="utf-8"
    )
    print(f"kept aggregates for {len(counts)} cities; wrote GATES.md and VALIDATION.md")


def _not_about(x: dict, coder: dict, roles: list[str]) -> bool:
    from .validation import majority  # noqa: PLC0415

    return majority([coder[r].get(x["item_id"], {}).get("about_city") for r in roles]) == "no"
