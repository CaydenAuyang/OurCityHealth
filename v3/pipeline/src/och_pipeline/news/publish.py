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
import os
import random
import shutil
import tempfile
from collections import Counter, defaultdict
from functools import cache
from pathlib import Path

from .. import config, gates
from ..jsonio import dumps
from . import build as B
from . import cities as C
from .coding import LABELS
from .panels import domain, months_between

PIPELINE = Path(__file__).resolve().parents[3]
INPUTS = PIPELINE / "inputs" / "news"


# -- reading what is kept -------------------------------------------------------------------------
def _read_gz(path: Path) -> list[dict]:
    with gzip.open(path, "rt", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def available() -> bool:
    return (INPUTS / "meta.json").exists()


# The kept files are read once for a whole build, not once per city: the data build asks for
# every labeled city, and the counts file alone has over a million rows.
@cache
def _json(name: str) -> dict:
    return json.loads((INPUTS / name).read_text(encoding="utf-8"))


@cache
def _counts_by_city() -> dict[str, dict[tuple[str, str], Counter]]:
    out: dict[str, dict[tuple[str, str], Counter]] = defaultdict(lambda: defaultdict(Counter))
    for r in _read_gz(INPUTS / "counts.csv.gz"):
        out[r["city"]][(r["outlet"], r["month"])][r["category"]] += int(r["n"])
    return out


@cache
def _volume_by_city() -> dict[str, dict[tuple[str, str], int]]:
    out: dict[str, dict[tuple[str, str], int]] = defaultdict(dict)
    for r in _read_gz(INPUTS / "volume.csv.gz"):
        out[r["city"]][(r["outlet"], r["month"])] = int(r["n_after_filter"])
    return out


@cache
def _validation_rows_by_city() -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = defaultdict(list)
    for r in _json("meta.json")["validation_rows"]:
        out[r["city"]].append(r)
    return out


@cache
def _audit_by_city() -> dict[str, int]:
    return Counter(r["city"] for r in _read_audit())


def clear_cache() -> None:
    """Forget what was read, so the next call reads the kept files again."""
    for fn in (_json, _counts_by_city, _volume_by_city, _validation_rows_by_city, _audit_by_city):
        fn.cache_clear()


def labeled_cities() -> list[str]:
    """Every city the kept pull labeled, once each, in the pull's own order. Empty with no
    pull."""
    return list(dict.fromkeys(_json("meta.json")["cities_labeled"])) if available() else []


def _whole(city_id: str, counts: dict, volume: dict, city_val: dict | None) -> None:
    """Stop on a kept pull that is not whole for a city it says it labeled.

    A counts or volume file that was created and never filled reads as a good file with no
    rows: every city would fail its gate and the build would quietly take all news away. And
    the gate asks only whether the share about the city reaches its line, so a value that
    cannot be a share has to be turned away here, before the gate sees it.
    """
    for name, rows in (("counts.csv.gz", counts), ("volume.csv.gz", volume)):
        if not rows:
            raise SystemExit(
                f"news inputs: meta.json lists {city_id} as labeled, but {name} has no rows "
                "for it. The kept pull is not whole (an empty or cut-off file?). Restore "
                "inputs/news/ from the last commit or run `news build` again."
            )
    share = (city_val or {}).get("share_about_city")
    is_number = isinstance(share, int | float) and not isinstance(share, bool)
    if share is not None and not (is_number and 0 <= share <= 1):
        raise SystemExit(
            f"news inputs: scores.json gives {city_id} a share_about_city of {share!r}, which "
            "is not a share between 0 and 1. Run `news score` again."
        )


def load_city(city_id: str, contract_version: str) -> dict[str, dict] | None:
    """``{"news": doc, "validation": doc}`` for a city in the kept pull, else None."""
    if not available():
        return None
    meta = _json("meta.json")
    panels = _json("panels.json")
    scores = _json("scores.json")
    if city_id not in meta["cities_labeled"]:
        return None
    counts = _counts_by_city().get(city_id, {})
    volume = _volume_by_city().get(city_id, {})
    gcfg = config.load("gates")
    issues = config.issues()
    city_val = scores.get(city_id)
    _whole(city_id, counts, volume, city_val)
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
        out["validation"] = B.build_validation(
            city_id=city_id,
            contract_version=contract_version,
            threshold=gcfg["news"]["min_kappa"],
            city_val=city_val,
            coders=meta["coders"],
            sample_rows=_validation_rows_by_city().get(city_id, []),
            sections=city_val.get("sections"),
            audit={
                "n_items": _audit_by_city().get(city_id, 0),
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
KEPT = (
    "counts.csv.gz",
    "volume.csv.gz",
    "panels.json",
    "scores.json",
    "audit_sample.csv",
    "meta.json",
)


def step_build(args) -> None:
    """Build everything in a staging folder first. The kept files change only once every one
    of them and both reports exist, so a build that stops halfway leaves them as they were."""
    from . import run as R  # noqa: PLC0415

    INPUTS.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".news-build-", dir=INPUTS.parent))
    try:
        gates_text, validation_text, n_cities = _build(args.tag, stage)
        INPUTS.mkdir(parents=True, exist_ok=True)
        for name in KEPT:
            os.replace(stage / name, INPUTS / name)
        clear_cache()  # the kept files just changed
        R.DOCS.mkdir(parents=True, exist_ok=True)
        (R.DOCS / "GATES.md").write_text(gates_text, encoding="utf-8")
        (R.DOCS / "VALIDATION.md").write_text(validation_text, encoding="utf-8")
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    print(f"kept aggregates for {n_cities} cities; wrote GATES.md and VALIDATION.md")


def _build(tag: str, out: Path) -> tuple[str, str, int]:
    """Write the kept files for one pull into ``out``; return the two reports and the number
    of cities with counts."""
    from . import run as R  # noqa: PLC0415

    c = R.cfg()
    roles = c["validation"]["roles"]
    gcfg = config.load("gates")
    first, last = R.window(c)
    months = months_between(first, last)
    # Stops if `news prune` has not applied the panel review to the working panels.
    panels = R.working_panels(c)
    meta_s = json.loads((R.WORK / f"sample_{tag}.json").read_text(encoding="utf-8"))
    labeled = R._labeled(tag)
    scores = json.loads((R.WORK / f"scores_{tag}.json").read_text(encoding="utf-8"))
    # A city scored on outlets that have since left its panel is pending: its validation was
    # of other news, so it keeps no score until `news score` runs again (DECISIONS.md, News,
    # 2026-12-12). Scores from before the score step recorded its outlets are checked against
    # the outlets of the drawn validation items.
    current = R.panel_outlets(panels)
    cand_path = R.WORK / f"validation_candidates_{tag}.json"
    drawn: dict[str, set[str]] = defaultdict(set)
    if cand_path.exists():
        for x in json.loads(cand_path.read_text(encoding="utf-8")):
            drawn[x["city"]].add(x["outlet"])
    held = sorted(
        cid
        for cid, sc in scores.items()
        if set(sc.get("outlets") or drawn.get(cid, ())) - current.get(cid, set())
    )
    for cid in held:
        del scores[cid]
    if held:
        print(f"validation pending, panel changed since scoring: {', '.join(held)}")
    # The test cities were validated in the test run, and the all-cities draw skips them.
    # A test city this run did not score is carried from that run whole: its scores, its
    # counts, volume and panel, and its audit and validation rows, so its published figures
    # stay matched to the items it was validated on. The test run's kept inputs are copied
    # to work/news/inputs_test/ (DECISIONS.md, News, 2026-12-11). A test city this run did
    # score takes everything from this run. One decision per city, used for every file.
    carry: set[str] = set()
    carried_panels: dict = {}
    kept_test = R.WORK / "inputs_test"
    if tag != "test":
        path = R.WORK / "scores_test.json"
        test_scores = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        carry = {cid for cid in R.TEST_CITIES if cid in test_scores and cid not in scores}
        unscored = sorted(set(R.TEST_CITIES) - carry - set(scores))
        if unscored:
            print(f"no validation scores in either run for {', '.join(unscored)}: not published")
    if carry:
        needed = [kept_test / n for n in ("counts.csv.gz", "volume.csv.gz", "panels.json")]
        needed += [R.WORK / "validation_candidates_test.json", R.WORK / "pages_test.jsonl"]
        needed += [R.WORK / f"coder_{role}_test.jsonl" for role in roles]
        missing = [str(p.relative_to(R.WORK)) for p in needed if not p.exists()]
        if missing:
            # Scores from one run with counts from another would publish figures for items
            # the scores were never checked on. Stop before anything is written.
            raise SystemExit(
                f"cannot carry {', '.join(sorted(carry))} from the test run: "
                f"{', '.join(missing)} missing under {R.WORK}. Nothing was written."
            )
        carried_panels = {
            k: v
            for k, v in json.loads((kept_test / "panels.json").read_text("utf-8")).items()
            if k in carry
        }
        R.check_reviewed(
            carried_panels,
            R.panel_review(c),
            where="inputs_test/panels.json (the test run's kept panels)",
            fix=(
                "A test city is carried whole from the test run, so a decision against one of "
                "its outlets cannot be applied by carrying: run the test cities again without "
                "the outlet, or take the decision out of the review."
            ),
        )
        no_panel = sorted(carry - set(carried_panels))
        if no_panel:
            raise SystemExit(
                f"inputs_test/panels.json has no panel for {', '.join(no_panel)}. "
                "Nothing was written."
            )
        for cid in R.TEST_CITIES:  # in a fixed order, after this run's cities
            if cid in carry:
                scores[cid] = test_scores[cid]
        panels = {**panels, **carried_panels}

    # label counts and outlet volumes
    counts: dict[str, dict] = defaultdict(lambda: defaultdict(Counter))
    for it in labeled:
        if it["city"] not in carry:
            counts[it["city"]][(it["outlet"], it["month"])][it["category"]] += 1
    if carry:
        for r in _read_gz(kept_test / "counts.csv.gz"):
            if r["city"] in carry:
                counts[r["city"]][(r["outlet"], r["month"])][r["category"]] += int(r["n"])
    with gzip.open(out / "counts.csv.gz", "wt", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["city", "outlet", "month", "category", "n"])
        for cid in sorted(counts):
            for (o, m), cc in sorted(counts[cid].items()):
                for k in LABELS:
                    if cc.get(k):
                        w.writerow([cid, o, m, k, cc[k]])
    vol = [
        r
        for r in R.read_csv_gz(R.WORK / f"monthly_{tag}.csv.gz")
        if r["outlet"] in current.get(r["city"], ())
    ]
    if carry:
        vol = [r for r in vol if r["city"] not in carry] + [
            r for r in _read_gz(kept_test / "volume.csv.gz") if r["city"] in carry
        ]
    with gzip.open(out / "volume.csv.gz", "wt", encoding="utf-8", newline="") as fh:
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
    (out / "panels.json").write_text(dumps(kept_panels), encoding="utf-8")
    (out / "scores.json").write_text(dumps(scores), encoding="utf-8")

    # public audit sample: up to N validation items per city, seeded
    sample = R._validation_sample(tag)
    coder = {
        role: {r["item_id"]: r for r in R.read_jsonl(R.WORK / f"coder_{role}_{tag}.jsonl")}
        for role in roles
    }
    coder_files = {role: [R.WORK / f"coder_{role}_{tag}.jsonl"] for role in coder}
    if carry:
        test_rows = [
            x
            for x in R._validation_sample("test", outlets=R.panel_outlets(carried_panels))
            if x["city"] in carry
        ]
        test_ids = {x["item_id"] for x in test_rows}
        sample = test_rows + [x for x in sample if x["city"] not in carry]
        for role in coder:
            path = R.WORK / f"coder_{role}_test.jsonl"
            coder[role] = {
                **coder[role],
                **{r["item_id"]: r for r in R.read_jsonl(path) if r["item_id"] in test_ids},
            }
            coder_files[role].insert(0, path)
    # One seeded sequence per run, in city order. Carried test cities get their own sequence,
    # so their audit rows are exactly the test run's.
    rngs = {
        True: random.Random(c["validation"]["seed"]),
        False: random.Random(c["validation"]["seed"]),
    }
    with (out / "audit_sample.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["city", "language", "outlet", "month", "url", "labeler", *roles])
        for cid in sorted({x["city"] for x in sample}):
            sub = [x for x in sample if x["city"] == cid]
            rngs[cid in carry].shuffle(sub)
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
            # The items behind the kept counts (a carried city's are the test run's).
            "items_labeled": sum(sum(cc.values()) for cm in counts.values() for cc in cm.values()),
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
            for r in roles
        ],
        "min_kappa": gcfg["news"]["min_kappa"],
        "validation_rows": [
            {
                "city": x["city"],
                "outlet": x["outlet"],
                "period": x["month"][:4],
                "not_about_city": _not_about(x, coder, roles),
            }
            for x in sample
        ],
    }
    (out / "meta.json").write_text(dumps(meta), encoding="utf-8")

    names = {i["id"]: i["name"] for i in config.issues()}
    rows = gate_rows(
        panels=panels,
        tried=sorted(set(panels) | {x.id for x in C.load() if x.id in meta_s["cities"]}),
        labeled_counts=counts,
        months=months,
        scores=scores,
        gcfg=gcfg,
    )
    return (
        gates_markdown(rows, gcfg, names),
        validation_markdown(scores, meta, names, rows),
        len(counts),
    )


def hold_inputs(inputs: Path, excludes: dict[str, set[str]]) -> list[str]:
    """Apply panel-review exclusions (city -> sites) to the kept files without the working
    files: drop the outlets from the panel, their counts, volume and audit rows, and the
    changed cities' scores, so their news waits for `news score` and `news build` on the
    working files. Returns the cities changed; a second run changes nothing.

    The panel is what says an outlet is still to be taken out, so it is rewritten last: a
    run stopped anywhere before that is done again in full by the next one.

    The files are left as the build would write them for the same panels. The build lists a
    city as labeled only while it has counts, so a city whose every outlet is gone leaves
    that list; the data build reads a labeled city with no rows as a pull that is not whole.
    That part is checked on every run, so files an earlier hold left are put right."""
    panels = json.loads((inputs / "panels.json").read_text(encoding="utf-8"))
    gone: dict[str, set[str]] = {}
    for city, hosts in excludes.items():
        sites = {domain(h) for h in hosts}
        outs = panels.get(city, [])
        ids = {o["id"] for o in outs if domain(o["host"]) in sites}
        if ids:
            gone[city] = ids
            panels[city] = [o for o in outs if o["id"] not in ids]

    def keep(r: dict) -> bool:
        return r["outlet"] not in gone.get(r["city"], ())

    counts = [r for r in _read_gz(inputs / "counts.csv.gz") if keep(r)]
    meta = json.loads((inputs / "meta.json").read_text(encoding="utf-8"))
    with_counts = {r["city"] for r in counts}
    labeled = [c for c in meta["cities_labeled"] if c in with_counts]
    if not gone:
        if labeled != meta["cities_labeled"]:
            meta["cities_labeled"] = labeled
            (inputs / "meta.json").write_text(dumps(meta), encoding="utf-8")
        return []

    volume = [r for r in _read_gz(inputs / "volume.csv.gz") if keep(r)]
    for name, header, rows in (
        ("counts.csv.gz", ["city", "outlet", "month", "category", "n"], counts),
        ("volume.csv.gz", ["city", "outlet", "month", "n_pulled", "n_after_filter"], volume),
    ):
        with gzip.open(inputs / name, "wt", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(header)
            w.writerows([r[k] for k in header] for r in rows)
    audit = inputs / "audit_sample.csv"
    if audit.exists():  # the one kept file a pull may lack
        with audit.open(encoding="utf-8", newline="") as fh:
            rd = csv.DictReader(fh)
            header, rows = rd.fieldnames, [r for r in rd if keep(r)]
        with audit.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=header)
            w.writeheader()
            w.writerows(rows)
    scores = json.loads((inputs / "scores.json").read_text(encoding="utf-8"))
    for city in gone:
        scores.pop(city, None)
    meta["cities_labeled"] = labeled
    meta["labeling"]["items_labeled"] = sum(int(r["n"]) for r in counts)
    meta["validation_rows"] = [r for r in meta.get("validation_rows", []) if keep(r)]
    (inputs / "scores.json").write_text(dumps(scores), encoding="utf-8")
    (inputs / "meta.json").write_text(dumps(meta), encoding="utf-8")
    (inputs / "panels.json").write_text(dumps(panels), encoding="utf-8")
    return sorted(gone)


def _not_about(x: dict, coder: dict, roles: list[str]) -> bool:
    from .validation import majority  # noqa: PLC0415

    return majority([coder[r].get(x["item_id"], {}).get("about_city") for r in roles]) == "no"
