"""Add the months of news since the last pull, for every city already labeled (Thread 9).

The full pull (``python -m och_pipeline news ...``, Thread 5) builds a city's panel, labels its
whole history and validates the labels once. The monthly refresh only extends what exists:

1. For the new months only, run the same GDELT extract, city filter and seeded sample as the
   full pull, on the same kept panels (``inputs/news/panels.json``) and city areas
   (``inputs/news/city_areas.json``), into tables of their own (``*_refresh``) so the full
   pull's tables are never replaced.
2. Label the sample with the labeler role in ``models.yml`` through the batch endpoint, and
   wait for the batches.
3. Replace those months in ``inputs/news/counts.csv.gz`` and ``volume.csv.gz`` and extend the
   months in ``meta.json``. Validation (``scores.json``) is not redone: it measures the labeler
   and the panel, which have not changed.

Article-level files (addresses, headline words) stay in a temporary folder and are never
written to the repo. Money is capped per run by ``config/refresh.yml``. The labeler must be the
model that labeled the history (BRIEF.md rule 5); a different one stops the step.
"""

from __future__ import annotations

import csv
import datetime as dt
import gzip
import json
import math
import tempfile
import time
from collections import Counter, defaultdict
from collections.abc import Callable
from pathlib import Path

from .. import config
from ..jsonio import dumps
from ..news import batches, coding, panels, sql
from ..news import run as R
from ..news.publish import INPUTS

LABELS_FILE = "labels_refresh.jsonl"


class Skip(Exception):  # noqa: N818  (an outcome, not an error)
    """Nothing to do this run, with the reason."""


class Fail(RuntimeError):
    """The step failed; the message says what broke."""


def next_month(month: str) -> str:
    y, m = (int(x) for x in month.split("-"))
    return f"{y + (m == 12):04d}-{1 if m == 12 else m + 1:02d}"


def new_months(have: list[str], as_of: str) -> list[str]:
    """Months after the last one held, up to the last full month before ``as_of``."""
    last_full = R.last_full_month(dt.date.fromisoformat(as_of))
    first = next_month(have[-1])
    return panels.months_between(first, last_full) if first <= last_full else []


def _read_gz(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with gzip.open(path, "rt", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _write_gz(path: Path, header: list[str], rows: list[list]) -> None:
    with gzip.open(path, "wt", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)


def merge_into_inputs(
    labeled: list[dict], volume: list[dict], months: list[str], cities: list[str], today: str
) -> dict:
    """Replace ``months`` for ``cities`` in the kept news inputs. Returns what was added."""
    drop = set(months)
    keep_c = [
        r
        for r in _read_gz(INPUTS / "counts.csv.gz")
        if not (r["month"] in drop and r["city"] in cities)
    ]
    cnt: dict[tuple[str, str, str], Counter] = defaultdict(Counter)
    for it in labeled:
        cnt[(it["city"], it["outlet"], it["month"])][it["category"]] += 1
    rows = [[r["city"], r["outlet"], r["month"], r["category"], r["n"]] for r in keep_c]
    for (c, o, m), cc in cnt.items():
        rows += [[c, o, m, k, n] for k, n in sorted(cc.items()) if n]
    rows.sort(key=lambda r: (r[0], r[1], r[2], r[3]))
    _write_gz(INPUTS / "counts.csv.gz", ["city", "outlet", "month", "category", "n"], rows)

    keep_v = [
        r
        for r in _read_gz(INPUTS / "volume.csv.gz")
        if not (r["month"] in drop and r["city"] in cities)
    ]
    vrows = [
        [r["city"], r["outlet"], r["month"], r["n_pulled"], r["n_after_filter"]]
        for r in keep_v + [v for v in volume if v["city"] in cities and v["month"] in drop]
    ]
    vrows.sort(key=lambda r: (r[0], r[1], r[2]))
    _write_gz(
        INPUTS / "volume.csv.gz", ["city", "outlet", "month", "n_pulled", "n_after_filter"], vrows
    )

    meta_p = INPUTS / "meta.json"
    meta = json.loads(meta_p.read_text(encoding="utf-8"))
    all_months = sorted(set(meta["months"]) | drop)
    meta["months"] = all_months
    meta["window"] = [all_months[0], all_months[-1]]
    meta["retrieved_between"] = [meta["retrieved_between"][0], today]
    meta["labeling"]["items_labeled"] = int(meta["labeling"]["items_labeled"]) + len(labeled)
    meta_p.write_text(dumps(meta), encoding="utf-8")
    return {"months": months, "items": len(labeled), "cities": len(cities)}


KEYCHECK_TABLE = "keycheck_refresh"


def check_keys(*, client=None, http_fn: batches.Http = batches.http, key: str | None = None) -> str:
    """Prove both news secrets work, at no cost, on every run (also when no month is due).

    BigQuery: a dry run on GDELT (needs BigQuery Job User), then a one-row table written to,
    read from and dropped in the news dataset, as the monthly step does with its four tables
    (needs BigQuery Data Editor on that dataset). Labeling: the labeler's model is looked up
    with the labeling key. Raises Fail naming what is missing; returns a short summary.
    """
    import os  # noqa: PLC0415

    from ..news.models import role  # noqa: PLC0415

    c = R.cfg()
    b = c["bigquery"]
    try:
        client = client or R.bq_client(c)
        client.dry_run(
            f"SELECT 1 FROM `{b['gdelt_table']}` "
            "WHERE _PARTITIONTIME = TIMESTAMP('2026-01-01') LIMIT 1"
        )
    except Exception as e:  # noqa: BLE001
        raise Fail(
            f"keycheck: BigQuery refused the service account in OCH_GCP_SA_JSON for a dry run "
            f"(it needs BigQuery Job User on project {b['billing_project']}): "
            f"{type(e).__name__}: {e}"
        ) from e
    probe = R.table(c, KEYCHECK_TABLE)
    try:
        R.guarded(
            client,
            f"CREATE OR REPLACE TABLE `{probe}` AS SELECT 1 AS ok",
            "keycheck",
            c,
            cap_usd=0.01,
        )
        with tempfile.TemporaryDirectory() as d:
            rows = client.download(probe, Path(d) / "k.csv.gz")
        client.drop(probe)
    except Exception as e:  # noqa: BLE001
        raise Fail(
            f"keycheck: the service account cannot write tables in dataset {b['dataset']}: give "
            f"it BigQuery Data Editor (roles/bigquery.dataEditor) on that dataset. "
            f"{type(e).__name__}: {e}"
        ) from e
    if rows != 1:
        raise Fail(f"keycheck: wrote one row to {probe} and read back {rows}")

    r = role(c["labeling"]["role"])
    key = key if key is not None else os.environ.get(r.get("key_env") or "", "")
    if not key:
        raise Fail(f"no key: set {r.get('key_env')} in the environment")
    url = r["endpoint"].rsplit("/messages", 1)[0] + "/models/" + r["model"]
    status, body = http_fn("GET", url, batches._headers(r, key), None)
    if status != 200:
        raise Fail(
            f"keycheck: the labeling key was refused looking up {r['model']}: HTTP {status} "
            f"{body[:300].decode('utf-8', 'replace')}"
        )
    return "BigQuery and labeling keys work"


def run(
    as_of: str,
    *,
    client=None,
    http_fn: batches.Http = batches.http,
    sleep: Callable[[float], None] = time.sleep,
    work: Path | None = None,
) -> dict:
    """One monthly news step. Raises Skip or Fail; returns a summary when months were added."""
    rcfg = config.load("refresh")["news"]
    meta = json.loads((INPUTS / "meta.json").read_text(encoding="utf-8"))
    months = new_months(meta["months"], as_of)
    if not months:
        raise Skip(f"news already runs to {meta['months'][-1]}")
    kept = json.loads((INPUTS / "panels.json").read_text(encoding="utf-8"))
    # A city whose every outlet left its panel on review (Valencia, 2026-12-12) has nothing
    # to pull.
    cities = sorted(k for k in meta["cities_labeled"] if kept.get(k))
    areas_p = INPUTS / "city_areas.json"
    if not areas_p.exists():
        raise Fail("inputs/news/city_areas.json is missing")

    c = R.cfg()
    lab = c["labeling"]
    from ..news.models import role  # noqa: PLC0415

    r = role(lab["role"])
    if r["model"] != meta["labeling"]["model"] or lab["prompt_version"] != meta["labeling"].get(
        "prompt_version", lab["prompt_version"]
    ):
        raise Fail(
            f"labeler is {r['model']} / {lab['prompt_version']} but the history was labeled by "
            f"{meta['labeling']['model']} / {meta['labeling'].get('prompt_version')}: "
            "a model change needs a bridge sample (BRIEF.md rule 5)"
        )

    tmp = None
    if work is None:
        tmp = tempfile.TemporaryDirectory(prefix="och-news-refresh-")
        work = Path(tmp.name)
    old_work = R.WORK
    R.WORK = work  # _label_items and _labeled read the sample and labels from WORK
    try:
        work.mkdir(parents=True, exist_ok=True)
        (work / "panels.json").write_text(dumps({k: kept[k] for k in cities}), encoding="utf-8")
        areas = json.loads(areas_p.read_text(encoding="utf-8"))
        client = client or R.bq_client(c)
        budget = R.Budget(c, float(rcfg["max_bigquery_usd"]))
        first, last = months[0], months[-1]
        ext, art, smp, mon = (
            R.table(c, f"{n}_refresh") for n in ("extract", "articles", "sample", "monthly")
        )
        R.guarded(
            client,
            f"CREATE OR REPLACE TABLE `{ext}` AS "
            + sql.extract_sql(
                gdelt_table=c["bigquery"]["gdelt_table"],
                panels={k: kept[k] for k in cities},
                first_month=first,
                last_month=last,
            ),
            f"news refresh extract {first}..{last} ({len(cities)} cities)",
            c,
            cap_usd=budget.left(),
        )
        R.guarded(
            client,
            f"CREATE OR REPLACE TABLE `{art}` AS "
            + sql.articles_sql(
                extract_table=ext,
                cities=R.city_radii(c, cities),
                seed=c["sample"]["seed"],
                areas=areas,
                country_level=R.country_level(c),
                location_types=c["city_match"]["location_types"],
            ),
            "news refresh articles",
            c,
            cap_usd=budget.left(),
        )
        per_city = c["sample"]["items_per_city_month"]
        caps = {
            k: max(c["sample"]["min_items_per_outlet_month"], math.ceil(per_city / len(kept[k])))
            for k in cities
        }
        R.guarded(
            client,
            f"CREATE OR REPLACE TABLE `{smp}` AS " + sql.sample_sql(articles_table=art, caps=caps),
            "news refresh sample",
            c,
            cap_usd=budget.left(),
        )
        R.guarded(
            client,
            f"CREATE OR REPLACE TABLE `{mon}` AS "
            + sql.monthly_counts_sql(extract_table=ext, articles_table=art),
            "news refresh monthly counts",
            c,
            cap_usd=budget.left(),
        )
        client.download(smp, work / "sample_refresh.csv.gz")
        client.download(mon, work / "monthly_refresh.csv.gz")

        items = R._label_items("refresh")
        if not items:
            raise Fail(f"GDELT returned no items for {first}..{last}")
        system = (R.PIPELINE / lab["prompt"]).read_text(encoding="utf-8")
        est = R.estimate(items, r, system, lab["batch_items"])
        if est["usd_estimate"] > float(rcfg["max_label_usd"]):
            raise Fail(
                f"labeling estimate ${est['usd_estimate']:.2f} for {len(items)} items is above "
                f"the ${rcfg['max_label_usd']:.2f} cap in config/refresh.yml"
            )
        batches.submit(
            items,
            cfg=r,
            system=system,
            fmt=coding.fmt_label_item,
            per_request=lab["batch_items"],
            work=work,
            tag={"role": lab["role"], "prompt_version": lab["prompt_version"]},
            http_fn=http_fn,
        )
        deadline = float(rcfg["wait_hours"]) * 3600
        waited = 0.0
        totals = Counter()
        while True:
            s = batches.collect(
                cfg=r, parse=coding.parse_label, work=work, out=work / LABELS_FILE, http_fn=http_fn
            )
            for k in ("labeled", "input_tokens", "output_tokens", "failed_requests"):
                totals[k] += s[k]
            totals["usd"] += s["usd"]
            if s["first_error"] and not totals.get("first_error"):
                totals["first_error"] = s["first_error"]
            if not s["in_progress"]:
                break
            if waited >= deadline:
                raise Fail(f"labeling batches were not finished after {rcfg['wait_hours']} hours")
            sleep(float(rcfg["poll_seconds"]))
            waited += float(rcfg["poll_seconds"])
        R._log_model_cost(
            "label",
            "refresh",
            r,
            {
                "labeled": totals["labeled"],
                "input_tokens": totals["input_tokens"],
                "output_tokens": totals["output_tokens"],
                "cost_usd": round(totals["usd"], 4),
            },
        )
        labeled = R._labeled("refresh")
        share = len(labeled) / len(items)
        if share < float(rcfg["min_labeled_share"]):
            raise Fail(
                f"only {len(labeled)} of {len(items)} items came back labeled ({share:.0%}); "
                f"first error: {totals.get('first_error')}"
            )
        volume = R.read_csv_gz(work / "monthly_refresh.csv.gz")
        added = merge_into_inputs(labeled, volume, months, cities, as_of)
        return {
            **added,
            "bigquery_usd": round(budget.spent(), 4),
            "label_usd": round(totals["usd"], 4),
        }
    finally:
        R.WORK = old_work
        if tmp is not None:
            tmp.cleanup()
