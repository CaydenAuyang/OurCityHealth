"""The news pull, step by step. Runs where BigQuery and model keys exist (Cayden's Mac).

    python -m och_pipeline news discover   # BigQuery: which hosts write about which city
    python -m och_pipeline news publishers # read outlets' home pages for their publisher
    python -m och_pipeline news panels     # choose outlet panels (no network)
    python -m och_pipeline news prune      # after a pull: drop newly excluded outlets only
    python -m och_pipeline news extract    # BigQuery: panel items, city filter, sample
    python -m och_pipeline news estimate   # labeling cost estimate (no network)
    python -m och_pipeline news label --approved-usd N   # submits batches
    python -m och_pipeline news collect    # collects finished batches; rerun until done
    python -m och_pipeline news draw       # validation candidates (no network)
    python -m och_pipeline news fetch      # real headlines and opening lines
    python -m och_pipeline news code --role coder_a   (then coder_b, coder_c)
    python -m och_pipeline news score      # agreement, about-city share (no network)
    python -m och_pipeline news build       # v3/data/news, v3/data/validation, docs/news

``--cities`` limits a step to some cities. Until ``gates.yml`` says ``news: frozen: true``, steps
that cost money run only for the three test cities (BRIEF.md section 5: calibrate on them,
freeze, then run the rest).

Working files (article-level, not published) go to ``v3/pipeline/work/news/``. The BigQuery
cost log is ``v3/pipeline/logs/bigquery_costs.csv`` and the model cost log
``v3/pipeline/logs/model_costs.csv``; both are committed.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import gzip
import json
import math
import random
from collections import Counter, defaultdict
from collections.abc import Iterable
from pathlib import Path

import yaml

from .. import bq, config
from ..jsonio import dumps
from . import cities as C
from . import coding, panels, sql, validation
from .textprep import headline_words, item_id

PIPELINE = Path(__file__).resolve().parents[3]
V3 = PIPELINE.parent
WORK = PIPELINE / "work" / "news"
DATA = V3 / "data"
DOCS = V3 / "docs" / "news"
TEST_CITIES = ("hong-kong", "new-york", "london")
STUDY_USD_PER_ITEM = 0.0000627  # fall 2026 study, same labeler and prompt shape


# -- small helpers -------------------------------------------------------------------------------
def cfg() -> dict:
    return config.load("news")


def last_full_month(today: dt.date | None = None) -> str:
    t = today or dt.date.today()
    y, m = (t.year, t.month - 1) if t.month > 1 else (t.year - 1, 12)
    return f"{y:04d}-{m:02d}"


def window(c: dict) -> tuple[str, str]:
    return c["window"]["first_month"], c["window"]["last_month"] or last_full_month()


def read_csv_gz(path: Path) -> list[dict]:
    return list(iter_csv_gz(path))


def iter_csv_gz(path: Path):
    """The rows of a gzipped CSV one at a time (sample_all.csv.gz is about 1.3 GB packed)."""
    with gzip.open(path, "rt", encoding="utf-8", newline="") as fh:
        yield from csv.DictReader(fh)


def read_jsonl(path: Path) -> list[dict]:
    return list(iter_jsonl(path))


def iter_jsonl(path: Path):
    """The rows of a JSON-lines file one at a time, so a large file (labels_all.jsonl is
    about 1.9 GB) is never held whole in memory."""
    if not path.exists():
        return
    with path.open(encoding="utf-8") as fh:
        for x in fh:
            if x.strip():
                yield json.loads(x)


def exclude_hosts(c: dict) -> set[str]:
    path = PIPELINE / c["panel"]["exclude_hosts_file"]
    out = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        h = line.split("#", 1)[0].strip().lower()
        if h:
            out.add(h)
    return out


# `open` was a third decision until 2026-12-12. Cayden's rule: an outlet stays only if its
# newsroom is confirmed inside the city's metro area, so an unsettled entry is not a decision.
REVIEW_DECISIONS = ("exclude", "keep")


def panel_review(c: dict) -> dict[str, dict[str, dict]]:
    """City -> site -> decision, from the panel review file (DECISIONS.md, News, 2026-12-12).

    Only ``exclude`` takes an outlet out, and any entry at all counts as reviewed. So an entry
    that is not one of the two decisions (a misspelt word, an empty entry, one left open)
    would keep its outlet in and switch its flag off without a word: it stops the step
    instead."""
    f = c["panel"].get("review_file")
    if not f:
        return {}
    data = yaml.safe_load((PIPELINE / f).read_text(encoding="utf-8")) or {}
    cities = data.get("outlets") if isinstance(data, dict) else None
    if not isinstance(cities or {}, dict) or not isinstance(data, dict):
        raise SystemExit(f"{f}: expected `outlets:` with one entry per city. Nothing was changed.")
    out: dict[str, dict[str, dict]] = {}
    bad, twice = [], []
    for city, outs in (cities or {}).items():
        if not isinstance(outs or {}, dict):
            raise SystemExit(
                f"{f}: {city} must list its outlets as `host:` entries. Nothing was changed."
            )
        out[city] = {}
        for h, d in (outs or {}).items():
            site = panels.domain(str(h))
            if not isinstance(d, dict) or d.get("decision") not in REVIEW_DECISIONS:
                bad.append(f"{city} {h}")
            elif site in out[city]:
                twice.append(f"{city} {h}")
            else:
                out[city][site] = d
    if bad:
        raise SystemExit(
            f"{f}: each entry needs a decision of {' or '.join(REVIEW_DECISIONS)}. Not one: "
            + ", ".join(bad)
            + ". Nothing was changed."
        )
    if twice:
        # Entries are matched by site, so two hosts of one site are one outlet.
        raise SystemExit(
            f"{f}: more than one entry for the same site in a city: "
            + ", ".join(twice)
            + ". Nothing was changed."
        )
    return out


def excluded_on_review(review: dict, city: str, host: str) -> bool:
    """Whether the review takes this outlet out of this city's panel. Matched by the outlet's
    site, as the panel step matches it."""
    return ((review.get(city) or {}).get(panels.domain(host)) or {}).get("decision") == "exclude"


def check_reviewed(chosen: dict, review: dict, *, where: str, fix: str) -> None:
    """Stop when a panel holds an outlet the review excludes. The steps that score, code and
    build read a panel as the city's outlets; one the review has not been applied to would
    put an excluded outlet back and keep the score its city earned with it."""
    left = sorted(
        f"{city} {o['host']}"
        for city, outs in chosen.items()
        for o in outs
        if excluded_on_review(review, city, o["host"])
    )
    if left:
        raise SystemExit(
            f"{where} holds outlets the panel review excludes: {', '.join(left)}. {fix} "
            "Nothing was written."
        )


def working_panels(c: dict | None = None) -> dict:
    """The working panels, for a step that scores, codes or builds from them."""
    chosen = json.loads((WORK / "panels.json").read_text(encoding="utf-8"))
    check_reviewed(
        chosen,
        panel_review(c or cfg()),
        where="work/news/panels.json",
        fix="Run `news prune` first.",
    )
    return chosen


def section_outlets(c: dict) -> dict:
    return yaml.safe_load((PIPELINE / c["panel"]["sections_file"]).read_text(encoding="utf-8"))


def allowed_cities(requested: list[str] | None, all_ids: list[str]) -> list[str]:
    frozen = bool(config.load("gates")["news"].get("frozen"))
    ids = requested or all_ids
    if not frozen:
        outside = [i for i in ids if i not in TEST_CITIES]
        if outside and requested:
            raise SystemExit(
                "gates.yml is not frozen: only the three test cities may be pulled "
                f"(asked for {outside[:5]})"
            )
        ids = [i for i in ids if i in TEST_CITIES]
    return ids


def bq_client(c: dict):
    from .bqclient import BigQuery  # noqa: PLC0415  (Google libraries only when pulling)

    return BigQuery(c["bigquery"]["billing_project"])


def guarded(client, sqltext: str, label: str, c: dict, cap_usd: float | None = None):
    """``bq.run`` with this project's limits. ``cap_usd`` caps the bytes billed at that many
    list-price dollars (an amount Cayden approved)."""
    b = c["bigquery"]
    max_bytes = None if cap_usd is None else int(cap_usd / b["usd_per_tib"] * 1024**4)
    return bq.run(
        client,
        sqltext,
        label,
        log=V3.parent / b["cost_log"],
        usd_per_tib=b["usd_per_tib"],
        max_usd_per_query=b["max_usd_per_query"],
        max_usd_total=b["max_usd_total"],
        max_bytes=max_bytes,
    )


class Budget:
    """One approved amount for a whole step: each query is capped at what is left of it."""

    def __init__(self, c: dict, cap_usd: float | None):
        self.b = c["bigquery"]
        self.log = V3.parent / self.b["cost_log"]
        self.cap = cap_usd
        self.start = bq.billed_so_far(self.log)

    def spent(self) -> float:
        return bq.usd(bq.billed_so_far(self.log) - self.start, self.b["usd_per_tib"])

    def left(self) -> float | None:
        return None if self.cap is None else max(0.0, self.cap - self.spent())


def table(c: dict, name: str) -> str:
    return f"{c['bigquery']['billing_project']}.{c['bigquery']['dataset']}.{name}"


def city_parts(c: dict) -> dict[str, str]:
    """Gazetteer entries matched as another city (boroughs, districts): part id -> city id."""
    f = c["city_match"].get("parts_file")
    return yaml.safe_load((PIPELINE / f).read_text(encoding="utf-8")) or {} if f else {}


def city_radii(c: dict, ids: list[str] | None = None) -> list[tuple[C.City, float]]:
    """The cities news is matched to, with radii. Parts of another city are left out."""
    rule = c["city_match"]["radius_km"]
    parts = city_parts(c)
    return [
        (city, C.radius_km(city.population, rule))
        for city in C.load()
        if city.id not in parts and (ids is None or city.id in ids)
    ]


PUBLISHERS_DETECTED = DOCS / "publishers_detected.csv"


def publisher_map(c: dict) -> dict[str, list[str]]:
    """Publisher -> domains: the hand list plus what ``news publishers`` found."""
    cfg_p = yaml.safe_load((PIPELINE / c["panel"]["publishers_file"]).read_text(encoding="utf-8"))
    out: dict[str, list[str]] = defaultdict(list)
    for p, hosts in (cfg_p.get("domains") or {}).items():
        out[p] += [panels.domain(h) for h in hosts]
    if PUBLISHERS_DETECTED.exists():
        with PUBLISHERS_DETECTED.open(encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                if r["publisher"]:
                    out[r["publisher"]].append(r["host"])
    return {p: sorted(set(h)) for p, h in sorted(out.items())}


def step_publishers(args) -> None:
    """Read each eligible outlet's home page and record the publisher it names (no BigQuery)."""
    from . import fetch as F  # noqa: PLC0415

    c = cfg()
    first, last = window(c)
    rows = read_csv_gz(WORK / "discovery.csv.gz")
    rule = {**c["panel"]}
    cands = panels.candidates(
        rows,
        months=panels.months_between(first, last),
        rule=rule,
        exclude_hosts=exclude_hosts(c),
        city_countries=country_level(c),
        city_iso={x.id: x.country_code for x in C.load()},
    )
    hosts = sorted({x.host for x in cands if x.eligible})
    sigs = yaml.safe_load((PIPELINE / c["panel"]["publishers_file"]).read_text(encoding="utf-8"))[
        "signatures"
    ]
    today = str(dt.date.today())

    def read(h: str) -> dict:
        status, body = 0, ""
        for url in (f"https://www.{h}/", f"https://{h}/"):
            status, body = F.http_get(url)
            if status == 200 and body:
                break
        pub = panels.detect_publisher(body, sigs) or ""
        return {"host": h, "publisher": pub, "status": status, "read": today}

    from concurrent.futures import ThreadPoolExecutor  # noqa: PLC0415

    # One request per host at a time (each host is a different site), many hosts at once.
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        out = sorted(pool.map(read, hosts), key=lambda r: r["host"])
    DOCS.mkdir(parents=True, exist_ok=True)
    with PUBLISHERS_DETECTED.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["host", "publisher", "status", "read"])
        w.writeheader()
        w.writerows(out)
    found = Counter(r["publisher"] for r in out if r["publisher"])
    print(f"publishers: {len(out)} outlets read, {sum(found.values())} assigned: {dict(found)}")


def country_level(c: dict) -> dict[str, str]:
    return dict(c["city_match"].get("country_level") or {})


# -- steps ---------------------------------------------------------------------------------------
def step_discover(args) -> None:
    c = cfg()
    first, last = window(c)
    client = bq_client(c)
    client.ensure_dataset(c["bigquery"]["dataset"])
    body = sql.discovery_sql(
        gdelt_table=c["bigquery"]["gdelt_table"],
        cities=city_radii(c),
        first_month=first,
        last_month=last,
        location_types=c["city_match"]["location_types"],
        grid_degrees=c["city_match"]["grid_degrees"],
        country_level=country_level(c),
    )
    guarded(
        client,
        f"CREATE OR REPLACE TABLE `{table(c, 'discovery')}` AS {body}",
        f"news discovery {first}..{last}",
        c,
    )
    n = client.download(table(c, "discovery"), WORK / "discovery.csv.gz")
    print(f"discovery: {n} rows")


def step_panels(args) -> None:
    c = cfg()
    first, last = window(c)
    months = panels.months_between(first, last)
    rows = read_csv_gz(WORK / "discovery.csv.gz")
    review = panel_review(c)
    cands = panels.candidates(
        rows,
        months=months,
        rule=c["panel"],
        exclude_hosts=exclude_hosts(c),
        city_countries=country_level(c),
        city_iso={x.id: x.country_code for x in C.load()},
        review=review,
    )
    chosen = panels.select(
        cands,
        rule=c["panel"],
        section_outlets=section_outlets(c),
        publishers=publisher_map(c),
    )
    flagged = panels.unreviewed(chosen, cands, rule=c["panel"], review=review)
    if flagged:
        raise SystemExit(
            "panel outlets that name another country far more than the city's own, with no "
            f"decision in {c['panel']['review_file']}: "
            + ", ".join(f"{city} {host}" for city, host in flagged)
            + ". Nothing was written."
        )
    for outs in chosen.values():
        for o in outs:
            o["name"] = o.get("name") or o["host"]
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "panels.json").write_text(dumps(chosen), encoding="utf-8")
    areas = panels.split_rows(rows).areas
    (WORK / "city_areas.json").write_text(dumps(dict(sorted(areas.items()))), encoding="utf-8")
    DOCS.mkdir(parents=True, exist_ok=True)
    with (DOCS / "panel_candidates.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(
            [
                "city",
                "host",
                "items_about_city",
                "home_share",
                "home_rank",
                "home_country_share",
                "months_present",
                "months_in_window",
                "in_panel",
                "why_not",
            ]
        )
        in_panel = {(city, o["host"]) for city, outs in chosen.items() for o in outs}
        shown: Counter = Counter()
        for x in sorted(cands, key=lambda x: (x.city, -x.items, x.host)):
            if (x.city, x.host) not in in_panel:
                if x.items < c["panel"]["min_items_present"] * 12 or shown[x.city] >= 25:
                    continue  # keep the file to each city's 25 largest candidates and its panel
            shown[x.city] += 1
            w.writerow(
                [
                    x.city,
                    x.host,
                    x.items,
                    x.home_share,
                    x.home_rank,
                    "" if x.home_country_share is None else x.home_country_share,
                    x.months_present,
                    x.months_in_window,
                    (x.city, x.host) in in_panel,
                    "; ".join(x.reasons_out),
                ]
            )
    need = config.load("gates")["news"]["min_outlets_every_month"]
    ok = sum(1 for outs in chosen.values() if len(outs) >= need)
    print(f"panels: {len(chosen)} cities with any outlet, {ok} with {need} or more")


def step_prune(args) -> None:
    """Drop outlets that are now on the exclusion list from panels.json, adding none.

    For use after a pull: a fresh ``panels`` run would let new outlets in that were never
    extracted."""
    c = cfg()
    excluded = {panels.domain(h) for h in exclude_hosts(c)}
    review = panel_review(c)
    chosen = json.loads((WORK / "panels.json").read_text(encoding="utf-8"))
    dropped = {}
    for city, outs in chosen.items():
        # The exclusion list is general, so an outlet picked by hand for its city stays. A
        # review decision is about this outlet in this city, so it applies to every outlet.
        keep = [
            o
            for o in outs
            if not excluded_on_review(review, city, o["host"])
            and (o["selected_by"] == "hand" or panels.domain(o["host"]) not in excluded)
        ]
        if len(keep) != len(outs):
            dropped[city] = sorted({o["host"] for o in outs} - {o["host"] for o in keep})
        chosen[city] = keep
    (WORK / "panels.json").write_text(dumps(chosen), encoding="utf-8")
    print(f"pruned: {dropped or 'nothing'}")


def step_extract(args) -> None:
    c = cfg()
    first, last = window(c)
    chosen = json.loads((WORK / "panels.json").read_text(encoding="utf-8"))
    need = config.load("gates")["news"]["min_outlets_every_month"]
    ids = allowed_cities(args.cities, sorted(k for k, v in chosen.items() if len(v) >= need))
    if not ids:
        raise SystemExit("no city has enough panel outlets")
    pnl = {k: chosen[k] for k in ids}
    client = bq_client(c)
    # --cap-usd is the approved amount for the whole step, not for each query.
    budget = Budget(c, args.cap_usd)
    tag = "test" if set(ids) <= set(TEST_CITIES) else "all"
    ext, art, smp = (table(c, f"{n}_{tag}") for n in ("extract", "articles", "sample"))
    guarded(
        client,
        f"CREATE OR REPLACE TABLE `{ext}` AS "
        + sql.extract_sql(
            gdelt_table=c["bigquery"]["gdelt_table"], panels=pnl, first_month=first, last_month=last
        ),
        f"news extract ({len(ids)} cities)",
        c,
        cap_usd=budget.left(),
    )
    guarded(
        client,
        f"CREATE OR REPLACE TABLE `{art}` AS "
        + sql.articles_sql(
            extract_table=ext,
            cities=city_radii(c, ids),
            seed=c["sample"]["seed"],
            areas=json.loads((WORK / "city_areas.json").read_text(encoding="utf-8")),
            country_level=country_level(c),
            location_types=c["city_match"]["location_types"],
        ),
        "news articles: city filter, cleaning, duplicates",
        c,
        cap_usd=budget.left(),
    )
    per_city = c["sample"]["items_per_city_month"]
    caps = {
        k: max(c["sample"]["min_items_per_outlet_month"], math.ceil(per_city / len(v)))
        for k, v in pnl.items()
    }
    guarded(
        client,
        f"CREATE OR REPLACE TABLE `{smp}` AS " + sql.sample_sql(articles_table=art, caps=caps),
        "news sample: seeded draw per outlet per month",
        c,
        cap_usd=budget.left(),
    )
    guarded(
        client,
        f"CREATE OR REPLACE TABLE `{table(c, f'monthly_{tag}')}` AS "
        + sql.monthly_counts_sql(extract_table=ext, articles_table=art),
        "news monthly counts",
        c,
        cap_usd=budget.left(),
    )
    n = client.download(smp, WORK / f"sample_{tag}.csv.gz")
    client.download(table(c, f"monthly_{tag}"), WORK / f"monthly_{tag}.csv.gz")
    meta = {"cities": ids, "caps": caps, "window": [first, last], "retrieved": str(dt.date.today())}
    (WORK / f"sample_{tag}.json").write_text(dumps(meta), encoding="utf-8")
    print(f"sample: {n} items for {len(ids)} cities")


def _label_items(tag: str, cities: Iterable[str] | None = None) -> list[dict]:
    """The pulled items of the panels' outlets. ``cities``: only these cities' items (the
    same rows as filtering the whole list afterwards, without holding every city in memory)."""
    chosen = json.loads((WORK / "panels.json").read_text(encoding="utf-8"))
    names = {(k, o["id"]): o["name"] for k, v in chosen.items() for o in v}
    city_names = {x.id: x.name for x in C.load()}
    only = None if cities is None else set(cities)
    out = []
    for r in iter_csv_gz(WORK / f"sample_{tag}.csv.gz"):
        if only is not None and r["city"] not in only:
            continue
        if (r["city"], r["outlet"]) not in names:
            continue  # the outlet left the panel after the pull (panels.json is the record)
        out.append(
            {
                "item_id": item_id(f"{r['city']}|{r['akey']}"),
                "city": r["city"],
                "city_name": city_names.get(r["city"], r["city"]),
                "outlet": r["outlet"],
                "outlet_name": names[(r["city"], r["outlet"])],
                "month": r["month"],
                "pdate": r["pdate"],
                "url": r["url"],
                "lang": r["lang"],
                "headline": headline_words(r["url"]),
                "themes": r["themes40"],
            }
        )
    return out


def estimate(items: list[dict], role_cfg: dict, system: str, batch: int) -> dict:
    """Labeling cost from the items themselves: characters to tokens, plus the system prompt
    once per request. Characters / 3.5 for Latin script and one token per CJK character.
    Output is about 8 tokens an item. Also gives the study's measured cost per item."""

    def tokens(text: str) -> float:
        cjk = sum(1 for ch in text if "㐀" <= ch <= "鿿")
        return cjk + (len(text) - cjk) / 3.5

    n = len(items)
    item_tokens = sum(tokens(coding.fmt_label_item(1, it)) for it in items)
    requests = math.ceil(n / batch)
    tin = item_tokens + requests * tokens(system)
    tout = 8 * n
    p = role_cfg["price_per_mtok"]
    usd = (tin / 1e6 * p["input"] + tout / 1e6 * p["output"]) * float(
        role_cfg.get("batch_discount", 1.0)
    )
    return {
        "items": n,
        "requests": requests,
        "input_tokens": round(tin),
        "output_tokens": tout,
        "usd_from_tokens": round(usd, 2),
        "usd_at_study_rate": round(n * STUDY_USD_PER_ITEM, 2),
        # The study paid full price; batch labeling is billed at the discount.
        "usd_estimate": round(
            max(usd, n * STUDY_USD_PER_ITEM * float(role_cfg.get("batch_discount", 1.0))) * 1.15,
            2,
        ),
        "batch_discount": float(role_cfg.get("batch_discount", 1.0)),
        "model": role_cfg["model"],
        "by_city": dict(Counter(it["city"] for it in items)),
    }


def projection(c: dict, usd_per_item: float) -> dict:
    """What labeling every city whose panel has enough outlets would cost, from the discovery
    counts (items naming the city per outlet and month, before cleaning, so an upper bound)."""
    chosen = json.loads((WORK / "panels.json").read_text(encoding="utf-8"))
    need = config.load("gates")["news"]["min_outlets_every_month"]
    first, last = window(c)
    months = set(panels.months_between(first, last))
    ok = {k: v for k, v in chosen.items() if len(v) >= need}
    hosts = {(k, o["host"]) for k, v in ok.items() for o in v if o["selected_by"] == "rule"}
    avail: dict[tuple[str, str, str], int] = {}
    for r in read_csv_gz(WORK / "discovery.csv.gz"):
        if (r["city"], r["host"]) in hosts and r["month"] in months:
            avail[(r["city"], r["host"], r["month"])] = int(r["n_items"])
    per_city = c["sample"]["items_per_city_month"]
    total = 0
    for k, v in ok.items():
        cap = max(c["sample"]["min_items_per_outlet_month"], math.ceil(per_city / len(v)))
        for m in months:
            total += sum(min(cap, avail.get((k, o["host"], m), 0)) for o in v)
    return {
        "cities": len(ok),
        "items_upper_bound": total,
        "usd_upper_bound": round(total * usd_per_item, 2),
    }


def step_estimate(args) -> None:
    c = cfg()
    lab = c["labeling"]
    items = _label_items(args.tag)
    from .models import role  # noqa: PLC0415

    system = (PIPELINE / lab["prompt"]).read_text(encoding="utf-8")
    est = estimate(items, role(lab["role"]), system, lab["batch_items"])
    if items:
        per_item = est["usd_estimate"] / est["items"]
        est["projection_all_cities"] = projection(c, per_item)
    (WORK / f"estimate_{args.tag}.json").write_text(dumps(est), encoding="utf-8")
    print(json.dumps({k: v for k, v in est.items() if k != "by_city"}, indent=1))


def step_label(args) -> None:
    """Submit labeling. Needs --approved-usd: Cayden sees the estimate before any labeling.

    With a batch endpoint configured, whole cities are submitted largest first while the
    estimate fits the approved amount; the rest wait for the next run. Collect with
    ``news collect``. Without one, items are labeled one request at a time.
    """
    from . import batches  # noqa: PLC0415
    from .models import Client, role  # noqa: PLC0415

    c = cfg()
    lab = c["labeling"]
    if args.approved_usd is None:
        raise SystemExit("labeling needs --approved-usd: the amount Cayden approved")
    est = json.loads((WORK / f"estimate_{args.tag}.json").read_text(encoding="utf-8"))
    r = role(lab["role"])
    system = (PIPELINE / lab["prompt"]).read_text(encoding="utf-8")
    out = WORK / f"labels_{args.tag}.jsonl"
    all_items = _label_items(args.tag)
    if args.tag != "test":
        # The test cities' items were labeled already: the same seeded draw gives the same
        # item ids, so their labels carry over instead of being paid for twice.
        have = coding.done_ids(out)
        wanted = {it["item_id"] for it in all_items}
        carried = [
            r
            for r in read_jsonl(WORK / "labels_test.jsonl")
            if r["item_id"] in wanted and r["item_id"] not in have
        ]
        if carried:
            with out.open("a", encoding="utf-8") as fh:
                for row in carried:
                    fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            print(f"carried over {len(carried)} labels from the test run")
    pending = batches.pending_item_ids(WORK)
    skip = coding.done_ids(out) | pending
    items = [it for it in all_items if it["item_id"] not in skip]
    if args.cities:
        items = [it for it in items if it["city"] in set(args.cities)]
    if not items:
        print("nothing left to label")
        return
    per_item = est["usd_estimate"] / max(1, est["items"])
    tag = {"role": lab["role"], "prompt_version": lab["prompt_version"]}
    if r.get("batch_endpoint"):
        # Spent = labels already collected + batches still running (at the estimate), so a
        # second run against the same approved amount cannot spend it twice.
        spent = sum(float(x.get("usd") or 0) for x in _model_cost_rows() if x["job"] == "label")
        spent += len(pending) * per_item
        from .. import gazetteer  # noqa: PLC0415

        pop = {k: v.population for k, v in gazetteer.by_id().items()}
        todo, take, left = batches.plan_by_city(
            items, per_item, args.approved_usd - spent, population=pop
        )
        if not todo:
            raise SystemExit(f"the approved amount does not cover the next city ({left[:1]})")
        # One small synchronous request with the batch's exact body first, so a refused
        # setting fails here and not across the whole batch.
        probe = batches.requests_for(
            todo[:2], cfg=r, system=system, fmt=coding.fmt_label_item, per_request=2
        )[0][0]["params"]
        client = Client(r)
        reply = client.complete(probe["system"], probe["messages"][0]["content"])
        try:
            ok = len([coding.parse_label(x) for x in coding.parse_array(reply.text)]) == 2
        except ValueError:
            ok = False
        if not ok:
            raise SystemExit(f"probe request did not return two labels: {reply.text[:300]}")
        _log_model_cost(
            "label-probe",
            args.tag,
            r,
            {**client.usage, "labeled": 2, "cost_usd": client.cost_usd()},
        )
        ids = batches.submit(
            todo,
            cfg=r,
            system=system,
            fmt=coding.fmt_label_item,
            per_request=lab["batch_items"],
            work=WORK,
            tag=tag,
        )
        print(
            json.dumps(
                {
                    "submitted_batches": ids,
                    "items": len(todo),
                    "cities": take,
                    "left_for_later": left,
                },
                indent=1,
            )
        )
        return
    cap = min(args.approved_usd, max(est["usd_estimate"] * 1.3, 1))
    cl = Client(r)
    stats = coding.run(
        cl,
        items,
        system=system,
        fmt=coding.fmt_label_item,
        parse=coding.parse_label,
        out=out,
        batch=lab["batch_items"],
        max_usd=cap,
        tag=tag,
    )
    _log_model_cost("label", args.tag, cl.cfg, stats)
    print(json.dumps(stats, indent=1))


def step_collect(args) -> None:
    from . import batches  # noqa: PLC0415
    from .models import role  # noqa: PLC0415

    r = role(cfg()["labeling"]["role"])
    s = batches.collect(
        cfg=r, parse=coding.parse_label, work=WORK, out=WORK / f"labels_{args.tag}.jsonl"
    )
    if s["labeled"] or s["ended"]:
        _log_model_cost(
            "label",
            args.tag,
            r,
            {
                "labeled": s["labeled"],
                "requests": None,
                "input_tokens": s["input_tokens"],
                "output_tokens": s["output_tokens"],
                "cost_usd": s["usd"],
            },
        )
    print(json.dumps(s, indent=1))


def _model_cost_rows() -> list[dict]:
    path = PIPELINE / "logs" / "model_costs.csv"
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _log_model_cost(job: str, tag: str, role_cfg: dict, stats: dict) -> None:
    path = PIPELINE / "logs" / "model_costs.csv"
    new = not path.exists()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(
                [
                    "when_utc",
                    "job",
                    "tag",
                    "role",
                    "model",
                    "items",
                    "requests",
                    "input_tokens",
                    "output_tokens",
                    "usd",
                ]
            )
        w.writerow(
            [
                dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                job,
                tag,
                role_cfg["role"],
                role_cfg["model"],
                stats.get("labeled"),
                stats.get("requests"),
                stats.get("input_tokens"),
                stats.get("output_tokens"),
                stats.get("cost_usd"),
            ]
        )


def _labeled(tag: str, cities: Iterable[str] | None = None) -> list[dict]:
    """Labeled items with their label. ``cities``: only these cities' items, as
    ``_label_items`` takes them."""
    items = {it["item_id"]: it for it in _label_items(tag, cities)}
    out = []
    for r in iter_jsonl(WORK / f"labels_{tag}.jsonl"):
        if r["item_id"] in items:
            out.append({**items[r["item_id"]], "category": r["category"], "tone": r["tone"]})
    return out


def precheck(items: list[dict], panels_: dict, months: list[str], gcfg: dict) -> dict:
    """The two count checks of the news gate (outlets every month, median items) per labeled
    city. A city failing either cannot publish news, so it gets no validation sample."""
    from . import build as B  # noqa: PLC0415

    n = gcfg["news"]
    counts: dict[str, dict] = defaultdict(lambda: defaultdict(Counter))
    for it in items:
        counts[it["city"]][(it["outlet"], it["month"])][it["category"]] += 1
    out = {}
    for cid, cc in sorted(counts.items()):
        per_month = B.monthly_panel(cc, [o["id"] for o in panels_.get(cid, [])], months)
        m = B.gate_measures(per_month, n["outlets_since"], n["min_outlets_every_month"])
        ok_o = m["min_outlets"] is not None and m["min_outlets"] >= n["min_outlets_every_month"]
        ok_n = (
            m["median_items"] is not None and m["median_items"] >= n["min_median_items_per_month"]
        )
        out[cid] = {**m, "passes": ok_o and ok_n}
    return out


def step_draw(args) -> None:
    v = cfg()["validation"]
    items = _labeled(args.tag)
    if args.tag != "test":
        # Test cities were validated in the test run; cities that fail the count checks
        # cannot publish news, so validating them would spend money for nothing.
        first, last = window(cfg())
        pre = precheck(
            items,
            json.loads((WORK / "panels.json").read_text(encoding="utf-8")),
            panels.months_between(first, last),
            config.load("gates"),
        )
        (WORK / f"precheck_{args.tag}.json").write_text(dumps(pre), encoding="utf-8")
        keep = {c for c, r in pre.items() if r["passes"] and c not in TEST_CITIES}
        print(f"count checks: {len(keep)} of {len(pre)} labeled cities pass (test cities skipped)")
        items = [it for it in items if it["city"] in keep]
    by_city: dict[str, list] = defaultdict(list)
    for it in items:
        by_city[it["city"]].append(it)
    out = []
    for city, pool in sorted(by_city.items()):
        groups = validation.language_groups(pool, v["min_language_items"])
        by_lang: dict[str, list] = defaultdict(list)
        for it in pool:
            by_lang[groups[it["lang"]]].append(it)
        for lang, lp in sorted(by_lang.items()):
            seed = v["seed"] + sum(ord(ch) for ch in f"{city}|{lang}")
            for cand in validation.draw(
                lp,
                total=v["items_per_city_language"],
                floor=v["min_items_per_category"],
                oversample=v["oversample"],
                seed=seed,
            ):
                out.append({**cand, "lang_group": lang})
    (WORK / f"validation_candidates_{args.tag}.json").write_text(dumps(out), encoding="utf-8")
    print(f"validation candidates: {len(out)}")


def step_fetch(args) -> None:
    from .fetch import fetch_all, readable  # noqa: PLC0415

    cands = json.loads((WORK / f"validation_candidates_{args.tag}.json").read_text("utf-8"))
    pages = WORK / f"pages_{args.tag}.jsonl"
    if args.retry_unreadable and pages.exists():
        rows = read_jsonl(pages)
        keep = [r for r in rows if readable(r)]
        with pages.open("w", encoding="utf-8") as fh:
            for r in keep:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"retrying {len(rows) - len(keep)} unreadable pages")
    # Fetch in candidate order, only as far as each label still needs readable pages.
    got: Counter = Counter()
    have = {r["item_id"]: r for r in read_jsonl(pages)}
    queue = []
    for cnd in cands:
        key = (cnd["city"], cnd["lang_group"], cnd["category"])
        if got[key] >= cnd["need"]:
            continue
        if cnd["item_id"] in have:
            got[key] += readable(have[cnd["item_id"]])
            continue
        queue.append(cnd)
        got[key] += 1  # optimistic; a failed page is topped up on the next run
    n = fetch_all(queue, pages, workers=args.workers)
    print(f"fetched {n} pages; run again to top up labels whose pages could not be read")


def panel_outlets(chosen: dict) -> dict[str, set[str]]:
    return {city: {o["id"] for o in outs} for city, outs in chosen.items()}


def _validation_sample(tag: str, outlets: dict[str, set[str]] | None = None) -> list[dict]:
    """The readable validation items of outlets in the panel (``outlets``: city -> outlet ids;
    default the current ``panels.json``). An outlet that left the panel after the draw is not
    the city's news, so its items are not scored (DECISIONS.md, News, 2026-12-12)."""
    from .fetch import readable  # noqa: PLC0415

    if outlets is None:
        outlets = panel_outlets(working_panels())
    cands = [
        x
        for x in json.loads((WORK / f"validation_candidates_{tag}.json").read_text("utf-8"))
        if x["outlet"] in outlets.get(x["city"], ())
    ]
    pages = {r["item_id"]: r for r in read_jsonl(WORK / f"pages_{tag}.jsonl")}
    ok = {k for k, r in pages.items() if readable(r)}
    out = []
    for key in sorted({(x["city"], x["lang_group"]) for x in cands}):
        sub = [x for x in cands if (x["city"], x["lang_group"]) == key]
        for row in validation.take(sub, ok):
            p = pages[row["item_id"]]
            out.append(
                {**row, "page_title": p["title"], "summary": p["summary"], "opening": p["opening"]}
            )
    return out


def _only_cities(sample: list[dict], cities: list[str] | None, tag: str) -> list[dict]:
    """The sample's rows for the named cities. A name that is not in the sample is an error:
    a mistyped id (ids are lower case, like ``new-york``) must not turn into an empty run."""
    if not cities:
        return sample
    unknown = sorted(set(cities) - {x["city"] for x in sample})
    if unknown:
        raise SystemExit(f"--cities: not in the {tag} validation sample: {', '.join(unknown)}")
    return [x for x in sample if x["city"] in set(cities)]


# What to do about each reason a coder run can stop for.
STOP_ADVICE = {
    "out of credit": "Add balance, then run again.",
    "daily limit": "Run again after the limit resets.",
    "request refused": "Check the key and the model name in config/models.yml, then run again.",
}


def step_code(args) -> None:
    from .models import Client, role  # noqa: PLC0415

    v = cfg()["validation"]
    if args.role not in v["roles"]:
        raise SystemExit(f"--role must be one of {v['roles']}")
    # Code whole cities when the budget cannot cover the sample: a city is scored only once
    # all three coders have its items.
    sample = _only_cities(_validation_sample(args.tag), getattr(args, "cities", None), args.tag)
    r = role(args.role)
    cl = Client(r)
    system = (PIPELINE / v["prompt"]).read_text(encoding="utf-8")
    # Coders are blind: the item text carries no other label.
    blind = [
        {
            k: x[k]
            for k in ("item_id", "city_name", "outlet_name", "page_title", "summary", "opening")
        }
        for x in sample
    ]
    random.Random(v["seed"]).shuffle(blind)
    stats = None
    try:
        stats = coding.run(
            cl,
            blind,
            system=system,
            fmt=coding.fmt_validate_item,
            parse=coding.parse_validate,
            out=WORK / f"coder_{args.role}_{args.tag}.jsonl",
            batch=25,
            max_usd=args.max_usd,
            tag={"role": args.role, "prompt_version": v["prompt_version"]},
        )
    finally:
        # A run that ends on an error (a dropped connection, a full disk) has still spent
        # money: log what the client counted, with no item count.
        if stats is not None or cl.usage["requests"]:
            _log_model_cost(
                "validate", args.tag, cl.cfg, stats or {**cl.usage, "cost_usd": cl.cost_usd()}
            )
    print(json.dumps(stats, indent=1))
    if stats.get("stopped"):
        why = stats["stopped"]
        raise SystemExit(f"{args.role} stopped: {why}. {STOP_ADVICE.get(why, 'Run again.')}")


def step_score(args) -> None:
    v = cfg()["validation"]
    min_kappa = config.load("gates")["news"]["min_kappa"]
    named = getattr(args, "cities", None)
    sample = _only_cities(_validation_sample(args.tag), named, args.tag)
    coder_rows = {
        role: {r["item_id"]: r for r in read_jsonl(WORK / f"coder_{role}_{args.tag}.jsonl")}
        for role in v["roles"]
    }
    # Rows a coder has not coded are dropped by the scoring, so a half-coded city would be
    # scored on part of its sample. Only cities all three coders finished are scored.
    missing: dict[str, Counter] = defaultdict(Counter)
    for row in sample:
        for role, rows in coder_rows.items():
            got = rows.get(row["item_id"], {})
            row[f"{role}_category"] = got.get("category")
            row[f"{role}_about_city"] = got.get("about_city")
            if not got.get("category"):
                missing[row["city"]][role] += 1
    if missing:
        waiting = "; ".join(
            f"{city} ({', '.join(f'{role} lacks {n}' for role, n in sorted(k.items()))})"
            for city, k in sorted(missing.items())
        )
        if named:
            raise SystemExit(f"not scored, coding is unfinished: {waiting}")
        print(f"left out, coding is unfinished: {waiting}")
        sample = [x for x in sample if x["city"] not in missing]
    labeled = _labeled(args.tag)
    # A sample row is weighted back to the labeled items of its language group, so it has to
    # be one of them. A row that is not (the sample and the labels are not from the same
    # pull, or a label was lost) would be scored against items it was not drawn from.
    known = {x["item_id"] for x in labeled}
    stray = Counter(x["city"] for x in sample if x["item_id"] not in known)
    if stray:
        which = "; ".join(f"{city} ({n} items)" for city, n in sorted(stray.items()))
        if named:
            raise SystemExit(
                f"not scored, the sample holds items that are not among the labeled items: {which}"
            )
        print(f"left out, the sample holds items that are not among the labeled items: {which}")
        sample = [x for x in sample if x["city"] not in stray]
    out = {}
    for city in sorted({x["city"] for x in sample}):
        pool = [x for x in labeled if x["city"] == city]
        groups = validation.language_groups(pool, v["min_language_items"])
        lang_n = Counter(groups[x["lang"]] for x in pool)
        # Group the sample by the languages of the pool being scored, not the group stored
        # at the draw. A prune can take a language below min_language_items after the draw
        # (Madrid lost its English outlets); its items then fold into "other", as they would
        # in a fresh draw, instead of forming a group with no pool to weight against.
        rows = [
            {**x, "lang_group": groups.get(x["lang"], validation.OTHER_LANGUAGE)}
            for x in sample
            if x["city"] == city
        ]
        by_lang = {}
        for lang in sorted({x["lang_group"] for x in rows}):
            lp = [x for x in pool if groups[x["lang"]] == lang]
            by_lang[lang] = validation.score(
                [x for x in rows if x["lang_group"] == lang],
                pool_category_counts=Counter(x["category"] for x in lp),
                pool_outlet_counts=Counter(x["outlet"] for x in lp),
                min_kappa=min_kappa,
                coders=v["roles"],
                seed=v["seed"],
            )
            # A group smaller than one language's minimum is too small to sample; it is
            # reported but does not decide the city (DECISIONS.md, 2026-12-08).
            by_lang[lang]["pool_items"] = lang_n[lang]
            by_lang[lang]["decides"] = lang_n[lang] >= v["min_language_items"]
        sections = yaml.safe_load((PIPELINE / v["sections_file"]).read_text("utf-8"))["sections"]
        out[city] = {
            "outlets": sorted({x["outlet"] for x in sample if x["city"] == city}),
            "by_language": by_lang,
            "decision": validation.city_decision(by_lang),
            "share_about_city": validation.share_about_city(by_lang, lang_n),
            "sections": validation.section_reference(pool, sections),
        }
    path = WORK / f"scores_{args.tag}.json"
    if named and path.exists():
        # Named cities are scored again; every other city's scores stay as they were.
        kept = json.loads(path.read_text(encoding="utf-8"))
        print(f"scored {len(out)} cities; the other cities in {path.name} are unchanged")
        out = dict(sorted({**kept, **out}.items()))
    else:
        print(f"scored {len(out)} cities")
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(dumps(out), encoding="utf-8")
    tmp.replace(path)


def _fetch_once(c: dict, name: str) -> Path:
    """A BigQuery table as a file in the working folder, downloaded once (listing rows is not
    billed). It is written beside the final name and moved in when complete: a download that
    stops halfway closes its file cleanly, and part of a table must not pass for all of it."""
    path = WORK / f"{name}.csv.gz"
    if not path.exists():
        part = path.with_name(path.name + ".part")
        try:
            n = bq_client(c).download(table(c, name), part)
            part.replace(path)
        finally:
            part.unlink(missing_ok=True)
        print(f"downloaded {n} rows of {name}")
    return path


def _flag_rows(path: Path, flags: dict):
    """Reads a flag file row by row: fills ``flags`` with (D1, D2) per (city, item id) and
    yields each row's numbers for ``pilot.tally_flags``."""
    spelled = {"true": True, "1": True, "false": False, "0": False}
    for r in read_csv_gz(path):
        vals = []
        for col in ("d1", "d2", "no_match"):
            word = str(r[col]).strip().lower()
            if word not in spelled:
                raise SystemExit(
                    f"{path.name}: {col} is {r[col]!r} for {r['city']}; expected True or False"
                )
            vals.append(spelled[word])
        # Items are named by city and address, as step_extract names them.
        flags[(r["city"], item_id(f"{r['city']}|{r['akey']}"))] = (vals[0], vals[1])
        yield int(r["n_city_level"]), int(r["n_in_city"]), *vals


def _by_city(counter: Counter) -> str:
    return ", ".join(f"{city}: {n}" for city, n in sorted(counter.items()))


def step_pilot(args) -> None:
    """The location-rule pilot (DECISIONS.md, News, 2026-12-12): both checks for rules D1 and
    D2 on the coded validation sample, and the gate's count checks under each rule. Reads the
    flags BigQuery wrote (``pilot_d_flags_{tag}``) and the pull's monthly counts, each
    downloaded once, and the coders' answers in ``work/news``. Writes
    ``docs/news/pilot_d_{tag}.json``, this run's rows of ``pilot_d_counts.csv`` and the summary
    (counts only). Every input is checked before anything is written."""
    from . import pilot  # noqa: PLC0415

    c, v = cfg(), cfg()["validation"]
    g = config.load("gates")["news"]
    flags_path = _fetch_once(c, f"pilot_d_flags_{args.tag}")
    flags: dict = {}
    tally = pilot.tally_flags(_flag_rows(flags_path, flags))
    if tally["d1_without_in_city"] or tally["d2_not_as_written"]:
        raise SystemExit(
            f"{flags_path.name} does not follow the rules as written: "
            f"{tally['d2_not_as_written']} rows where d2 is not 'at least two in-city mentions "
            f"and at least half of the city-level mentions', {tally['d1_without_in_city']} rows "
            "where d1 is set without an in-city mention. Nothing was written."
        )
    sample = _validation_sample(args.tag)
    coder_rows = {
        role: {r["item_id"]: r for r in read_jsonl(WORK / f"coder_{role}_{args.tag}.jsonl")}
        for role in v["roles"]
    }
    # As in step_score: a city is measured only when all three coders have all of its items.
    unfinished: dict[str, Counter] = defaultdict(Counter)
    for row in sample:
        for role, rows in coder_rows.items():
            got = rows.get(row["item_id"], {})
            row[f"{role}_category"] = got.get("category")
            row[f"{role}_about_city"] = got.get("about_city")
            if not got.get("category"):
                unfinished[row["city"]][role] += 1
    if unfinished:
        waiting = "; ".join(
            f"{city} ({', '.join(f'{role} lacks {n}' for role, n in sorted(k.items()))})"
            for city, k in sorted(unfinished.items())
        )
        print(f"left out, coding is unfinished: {waiting}")
    # Every sampled item has a flag row, so a coded item without one means the join is wrong
    # or the flags file is incomplete. Counting it as dropped would bend every share.
    no_flag = Counter(
        x["city"]
        for x in sample
        if x["city"] not in unfinished and (x["city"], x["item_id"]) not in flags
    )
    if no_flag:
        raise SystemExit(
            f"coded items without a flag row ({_by_city(no_flag)}). "
            f"Check {flags_path.name}; nothing was written."
        )
    labeled = _labeled(args.tag)
    # The count checks, on the items the gate counts. The test cities' kept results come from
    # the test run (decision of 2026-12-11), so an all-cities run leaves their rows to it.
    counted = [x for x in labeled if args.tag == "test" or x["city"] not in TEST_CITIES]
    no_flag = Counter(x["city"] for x in counted if (x["city"], x["item_id"]) not in flags)
    if no_flag:
        raise SystemExit(
            f"labeled items without a flag row ({_by_city(no_flag)}). "
            f"Check {flags_path.name}; nothing was written."
        )
    meta_path = WORK / f"sample_{args.tag}.json"
    if not meta_path.exists():
        raise SystemExit(
            f"{meta_path.name} is missing: it records the caps and the months of the pull, which "
            "the count checks need. Nothing was written."
        )
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    available = {
        (r["city"], r["outlet"], r["month"]): int(r["n_after_filter"])
        for r in read_csv_gz(_fetch_once(c, f"monthly_{args.tag}"))
    }
    caps = meta.get("caps", {})
    # The pull's months: its own record, or else the months its monthly counts cover.
    first, last = meta.get("window") or (
        min(k[2] for k in available),
        max(k[2] for k in available),
    )
    no_cap = sorted({x["city"] for x in counted} - set(caps))
    no_volume = Counter(
        x["city"] for x in counted if (x["city"], x["outlet"], x["month"]) not in available
    )
    if no_cap or no_volume:
        raise SystemExit(
            f"the pull's record does not cover the labeled items: no cap for {no_cap}, items in "
            f"an outlet-month without a monthly count ({_by_city(no_volume)}). "
            "Nothing was written."
        )
    count_rows = pilot.count_checks(
        counted,
        flags,
        available,
        caps,
        panels.months_between(first, last),
        g["outlets_since"],
    )
    # As in step_score: a sample row is weighted back to the labeled items of its language
    # group, so it has to be one of them. A city whose sample holds other rows is left out
    # and named.
    known = {x["item_id"] for x in labeled}
    stray = Counter(
        x["city"] for x in sample if x["city"] not in unfinished and x["item_id"] not in known
    )
    if stray:
        which = "; ".join(f"{city} ({n} items)" for city, n in sorted(stray.items()))
        print(f"left out, the sample holds items that are not among the labeled items: {which}")
    coded = {x["city"] for x in sample} - set(unfinished) - set(stray)
    limits = {
        "min_share": g["min_share_about_city"],
        "max_tvd": 0.10,  # fixed before any result (DECISIONS.md, News, 2026-12-12)
        "max_issue_diff": 0.05,
    }
    out: dict = {"limits": limits, "flags": tally, "cities": {}}
    for city in sorted(coded):
        pool = [x for x in labeled if x["city"] == city]
        groups = validation.language_groups(pool, v["min_language_items"])
        # As in step_score: each row in the group its language has among the labeled items
        # now, not the group stored at the draw. A language a prune took below
        # min_language_items after the draw (Madrid's English) counts in "other".
        sub = [
            {**x, "lang_group": groups.get(x["lang"], validation.OTHER_LANGUAGE)}
            for x in sample
            if x["city"] == city
        ]
        rows, w = pilot.city_rows(sub, pool, groups, v["roles"])
        missing = sum(1 for r in rows if (city, r["item_id"]) not in flags)
        res = {"n_without_flags": missing}
        for i, rule in enumerate(("d1", "d2")):
            kept = [flags.get((city, r["item_id"]), (False, False))[i] for r in rows]
            res[rule] = pilot.evaluate(rows, w, kept, v["roles"], **limits)
        res["none"] = pilot.evaluate(rows, w, [True] * len(rows), v["roles"], **limits)
        out["cities"][city] = res
    DOCS.mkdir(parents=True, exist_ok=True)
    (DOCS / f"pilot_d_{args.tag}.json").write_text(dumps(out), encoding="utf-8")
    print(f"pilot: {len(out['cities'])} cities scored")
    # This run's count rows replace the rows of the cities its pull covers (the cities with a
    # cap in the pull's record; an all-cities run leaves the test cities to the test run).
    # Rows of other cities stay. A city of this pull with no labeled item left, because the
    # panel review took all its outlets, has nothing to count: its old row would describe a
    # panel that no longer exists, so it goes and the city is named.
    counts_file = DOCS / "pilot_d_counts.csv"
    counts: dict = {}
    if counts_file.exists():
        with counts_file.open(encoding="utf-8", newline="") as fh:
            counts = {r["city"]: r for r in csv.DictReader(fh)}
    mine = {city for city in caps if args.tag == "test" or city not in TEST_CITIES}
    gone = sorted(city for city in counts if city in mine and city not in count_rows)
    if gone:
        print(f"count rows removed, no labeled item left: {', '.join(gone)}")
    counts = {city: row for city, row in counts.items() if city not in gone}
    counts.update(count_rows)
    tmp = counts_file.with_name(counts_file.name + ".part")
    with tmp.open("w", encoding="utf-8", newline="") as fh:
        w_ = csv.DictWriter(fh, fieldnames=pilot.COUNT_FIELDS, extrasaction="ignore")
        w_.writeheader()
        w_.writerows(counts[city] for city in sorted(counts))
    tmp.replace(counts_file)
    print(f"count checks: {len(count_rows)} cities")
    merged: dict = {}
    tallies: dict = {}
    for f in sorted(DOCS.glob("pilot_d_*.json")):
        doc = json.loads(f.read_text(encoding="utf-8"))
        merged.update(doc["cities"])
        if "flags" in doc:
            tallies[f.stem.removeprefix("pilot_d_")] = doc["flags"]
    with counts_file.open(encoding="utf-8", newline="") as fh:
        counts = {r["city"]: r for r in csv.DictReader(fh)}
    (DOCS / "pilot_d_summary.md").write_text(
        pilot.report(
            merged,
            counts,
            flags=tallies,
            min_outlets=g["min_outlets_every_month"],
            min_median_items=g["min_median_items_per_month"],
        ),
        encoding="utf-8",
    )


def step_sync(args) -> None:
    """Download work/news from the private bucket (or upload it with --push), checked
    against its manifest. See ``store``."""
    from . import store  # noqa: PLC0415

    s = cfg()["store"]
    keep = list(getattr(args, "keep_local", None) or [])
    if getattr(args, "push", False):
        got = store.push(s["bucket"], s["prefix"], WORK, keep_local=keep)
    elif keep:
        raise SystemExit("--keep-local goes with --push")
    else:
        got = store.pull(s["bucket"], s["prefix"], WORK)
    print(dumps(got))


def step_hold(args) -> None:
    """Apply the panel review's exclusions to the committed files (``inputs/news``) without the
    working files: the changed cities keep no score, so their news waits for ``news prune``,
    ``news score`` and ``news build`` on the Mac (DECISIONS.md, News, 2026-12-12)."""
    from . import publish  # noqa: PLC0415

    excludes = {
        city: {h for h, d in outs.items() if d.get("decision") == "exclude"}
        for city, outs in panel_review(cfg()).items()
    }
    changed = publish.hold_inputs(publish.INPUTS, {k: v for k, v in excludes.items() if v})
    print(f"held for rescoring: {', '.join(changed) or 'nothing'}")


STEP_NAMES = [
    "discover",
    "publishers",
    "panels",
    "prune",
    "hold",
    "extract",
    "estimate",
    "label",
    "collect",
    "draw",
    "fetch",
    "code",
    "score",
    "build",
    "pilot",
    "sync",
    "jev-select",
    "jev-fetch",
    "jev-estimate",
    "jev-label",
    "jev-report",
    "jev-project",
    "draw-size",
    "panel-trial",
    "panel-trial-report",
    "jev-diagnose",
    "jev-tune-estimate",
    "jev-tune-label",
    "jev-tune-report",
    "jev-check-draw",
    "jev-check-fetch",
    "jev-check-freeze",
    "jev-check-power",
    "jev-check-quote",
]


def add_parser(sub) -> None:
    p = sub.add_parser("news", help="news at scale: GDELT pulls, labeling, validation")
    p.add_argument(
        "step",
        choices=STEP_NAMES,
    )
    p.add_argument("--cities", type=lambda s: s.split(","), default=None)
    p.add_argument("--tag", default="test", help="test (three test cities) or all")
    p.add_argument("--role", default=None)
    p.add_argument("--approved-usd", type=float, default=None)
    p.add_argument(
        "--line",
        default=None,
        help="panel-trial: the spending line in the private bucket that every machine on this "
        "approval shares (lower-case letters, digits, '-')",
    )
    p.add_argument("--max-usd", type=float, default=10.0)
    p.add_argument(
        "--cap-usd",
        type=float,
        default=None,
        help="extract: approved list-price dollars for the whole step (every query counts)",
    )
    p.add_argument(
        "--retry-unreadable", action="store_true", help="fetch: read unreadable pages again"
    )
    p.add_argument(
        "--push",
        action="store_true",
        help="sync: upload work/news to the private bucket (default: download it)",
    )
    p.add_argument(
        "--keep-local",
        nargs="+",
        default=None,
        metavar="PATH",
        help="sync --push: for these files (paths inside work/news) the local copy replaces "
        "the bucket's, though the bucket's copy changed too or the two have no shared history",
    )
    p.add_argument(
        "--again",
        nargs="+",
        default=None,
        metavar="GROUP",
        help="jev-check-fetch: ask once more, from this machine, for the unread articles of "
        "a group (city|language) whose line ran out on the first ask",
    )
    p.add_argument(
        "--workers",
        type=int,
        default=24,
        help="publishers, fetch: hosts read at once (each host still gets one request a second)",
    )


def main(args: argparse.Namespace) -> int:
    from . import publish  # noqa: PLC0415

    steps = {
        "discover": step_discover,
        "panels": step_panels,
        "prune": step_prune,
        "hold": step_hold,
        "publishers": step_publishers,
        "extract": step_extract,
        "estimate": step_estimate,
        "label": step_label,
        "collect": step_collect,
        "draw": step_draw,
        "fetch": step_fetch,
        "code": step_code,
        "score": step_score,
        "build": publish.step_build,
        "pilot": step_pilot,
    }
    from .run_jev import STEPS as JEV_STEPS  # noqa: PLC0415

    steps.update(JEV_STEPS)
    from .run_spec import STEPS as SPEC_STEPS  # noqa: PLC0415

    steps.update(SPEC_STEPS)
    from .run_panel import STEPS as PANEL_STEPS  # noqa: PLC0415

    steps.update(PANEL_STEPS)
    from .run_jev_tune import STEPS as TUNE_STEPS  # noqa: PLC0415

    steps.update(TUNE_STEPS)
    from .run_jev_check import STEPS as CHECK_STEPS  # noqa: PLC0415

    steps.update(CHECK_STEPS)
    steps["sync"] = step_sync
    assert set(steps) == set(STEP_NAMES)
    steps[args.step](args)
    return 0
