"""Steps of the Jev pilot (``news jev-select``, ``jev-fetch``, ``jev-estimate``, ``jev-label``,
``jev-report``). Method and pass lines: DECISIONS.md, News, 2026-12-12, "Jev pilot".

Every file the pilot writes is under ``work/news/jev`` (article text never goes in the
repo), except the aggregate report ``v3/docs/news/jev_pilot.json``. Nothing is published.

Money: ``jev-label`` is the only step that pays a model. Its limit is one amount for the whole
pilot (the smaller of ``--approved-usd`` and ``jev_pilot.cap_usd``). What earlier runs spent
is read back from ``spend.jsonl`` and from the stored answers before anything is sent, a lock
file keeps two runs on one folder from each counting alone, and a reply with no token count
ends the run, because spend that cannot be counted cannot be capped.
"""

from __future__ import annotations

import concurrent.futures as cf
import contextlib
import csv
import dataclasses
import datetime as dt
import fcntl
import gzip
import json
import math
import statistics
import uuid
from collections import Counter, defaultdict
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from ..jsonio import dumps
from . import jev, validation
from . import run as R
from .textprep import item_id

JEV_DIR = R.WORK / "jev"
REPORT = R.DOCS / "jev_pilot.json"
LOCK = "label.lock"
FETCH_LOCK = "fetch.lock"
# One line per jev-fetch run: when it started and ended and how many page rows it wrote, so
# the fetch rate behind the projection's days is a record, not a number typed in afterwards.
FETCH_RUNS = "fetch_runs.jsonl"
SPEND = "spend.jsonl"
# Requests in flight at once, and requests between two looks at the budget. The first request
# of a run goes alone: a reply shape the client cannot read, or a reply with no token count,
# then costs one request and not forty.
WORKERS = 4
# Output tokens booked for each request before any reply has shown more.
OUTPUT_BOOKED = 200
BATCH = 40
# A run ends when more replies than this could not be used: a few odd articles are set aside,
# a provider that answers in another shape is not paid to do it thousands of times.
FAILED_FLOOR = 3
FAILED_SHARE = 0.1


def _cfg() -> dict:
    return R.cfg()["jev_pilot"]


def _cities(args) -> list[str]:
    j = _cfg()
    named = getattr(args, "cities", None) or j["cities"]
    unknown = sorted(set(named) - set(j["cities"]))
    if unknown:
        raise SystemExit(f"--cities: not pilot cities: {', '.join(unknown)}")
    return list(named)


def _tag(city: str) -> str:
    return "test" if city in R.TEST_CITIES else "all"


def _write_jsonl(path, rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    tmp.replace(path)


def _rows(path) -> list[dict]:
    """A file this pilot appends to. A run killed while writing leaves half a line at the
    end: it is cut off first, so the file reads and the next line is not glued to it."""
    from .coding import drop_half_line  # noqa: PLC0415

    if drop_half_line(path):
        print(f"{path.name}: dropped a half-written last line")
    return R.read_jsonl(path)


# -- select -----------------------------------------------------------------------------------
def _flag_rows(path) -> list[dict] | None:
    """The downloaded flag rows, or None when the file is missing or cut off."""
    if not path.exists():
        return None
    try:
        with gzip.open(path, "rt", encoding="utf-8", newline="") as fh:
            return list(csv.DictReader(fh))
    except (OSError, EOFError, csv.Error):
        return None


def d1_flags(cities: list[str], client=None) -> dict[str, bool]:
    """Item id -> whether the location rule keeps it, for every flagged item of ``cities``,
    from the pilot_d flag tables.

    The flags are downloaded once (a small guarded query) and kept in work/news/jev. A
    download always covers every pilot city of its run, whatever ``cities`` names: a file
    made by a one-city run would otherwise answer "not kept" for every other city from then
    on. A kept file that does not cover them all (or was cut off) is downloaded again."""
    c = R.cfg()
    j = _cfg()
    rule = j["location_rule"]
    if rule not in ("d1", "d2"):
        raise SystemExit(f"jev_pilot.location_rule must be d1 or d2, not {rule!r}")
    out: dict[str, bool] = {}
    for tag in sorted({_tag(x) for x in cities}):
        path = JEV_DIR / f"flags_{tag}.csv.gz"
        pilot = sorted(x for x in j["cities"] if _tag(x) == tag)
        rows = _flag_rows(path)
        if rows is None or not set(pilot) <= {r["city"] for r in rows}:
            client = client or R.bq_client(c)
            dest = R.table(c, f"jev_flags_{tag}")
            listed = ", ".join(f"'{x}'" for x in pilot)
            sql = (
                f"CREATE OR REPLACE TABLE `{dest}` AS "
                f"SELECT city, akey, d1, d2 FROM `{R.table(c, f'pilot_d_flags_{tag}')}` "
                f"WHERE city IN ({listed})"
            )
            R.guarded(client, sql, f"jev pilot: {rule} flags ({tag})", c, cap_usd=0.05)
            tmp = path.with_name(path.name + ".tmp")
            tmp.parent.mkdir(parents=True, exist_ok=True)
            client.download(dest, tmp)
            tmp.replace(path)
            rows = _flag_rows(path) or []
            missing = sorted(set(pilot) - {r["city"] for r in rows})
            if missing:
                raise SystemExit(
                    f"the pilot_d_flags_{tag} table has no rows for: {', '.join(missing)}. "
                    "Nothing was selected."
                )
        for r in rows:
            if r["city"] in cities:
                out[item_id(f"{r['city']}|{r['akey']}")] = str(r[rule]).lower() == "true"
    return out


def d1_keep(cities: list[str], client=None) -> set[str]:
    """Item ids the location rule keeps in ``cities``."""
    return {k for k, kept in d1_flags(cities, client).items() if kept}


def _coded_validation(tag: str, cities: list[str]) -> list[dict]:
    """Readable validation items with every coder's answers, as ``news score`` reads them."""
    v = R.cfg()["validation"]
    sample = [x for x in R._validation_sample(tag) if x["city"] in cities]
    coder_rows = {
        role: {r["item_id"]: r for r in R.read_jsonl(R.WORK / f"coder_{role}_{tag}.jsonl")}
        for role in v["roles"]
    }
    out = []
    for row in sample:
        got = {role: rows.get(row["item_id"]) for role, rows in coder_rows.items()}
        if not all(g and g.get("category") for g in got.values()):
            continue
        for role, g in got.items():
            row[f"{role}_category"] = g["category"]
            row[f"{role}_about_city"] = g.get("about_city")
        out.append(row)
    return out


def local_outlets(city: str, panels: dict, min_home_share: float) -> list[str]:
    """Outlet ids of ``city``'s panel that place at least ``min_home_share`` of their
    GDELT-located items in the city (``home_share`` in panels.json, from discovery)."""
    return sorted(
        o["id"] for o in panels.get(city, []) if float(o.get("home_share") or 0) >= min_home_share
    )


RECALL_LABEL = "jev pilot: recall draw ("


def _billed_usd(c: dict, label_prefix: str) -> float:
    """List-price dollars billed so far for queries whose cost-log label starts with
    ``label_prefix`` (refused and dry-run rows bill nothing)."""
    from .. import bq  # noqa: PLC0415

    b = c["bigquery"]
    log = R.V3.parent / b["cost_log"]
    if not log.exists():
        return 0.0
    with log.open(encoding="utf-8", newline="") as fh:
        n = sum(
            int(r.get("billed_bytes") or 0)
            for r in csv.DictReader(fh)
            if str(r.get("label", "")).startswith(label_prefix)
        )
    return bq.usd(n, b["usd_per_tib"])


def recall_items(tag: str, cities: list[str], j: dict, client=None) -> list[dict]:
    """Arm R: up to ``recall_items_per_city`` articles a city from its local outlets that
    the city filter did not keep (GDELT never placed them in the city). One guarded query
    per tag, kept in work/news/jev as a file. DECISIONS.md, News, 2026-12-13.

    Money (break pass, 2026-12-13: the 40 GB draw was bought ten times). ``recall_cap_usd``
    is one amount for every recall draw of the pilot, read back from the cost log, so a
    rerun can never buy it again past the approval. A draw already paid for left its table
    in BigQuery: when the local file is missing or does not cover the cities, that table is
    read back first (reading a table is not billed), and a new query is the last resort."""
    from . import sql as S  # noqa: PLC0415
    from .textprep import headline_words  # noqa: PLC0415

    n = int(j.get("recall_items_per_city") or 0)
    if n <= 0:
        return []
    c = R.cfg()
    panels = json.loads((R.WORK / "panels.json").read_text(encoding="utf-8"))
    pilot = sorted(x for x in j["cities"] if _tag(x) == tag)
    local = {x: local_outlets(x, panels, float(j["recall_min_home_share"])) for x in pilot}
    need = {x for x in pilot if local[x]}
    path = JEV_DIR / f"recall_{tag}.csv.gz"
    rows = _flag_rows(path)
    if rows is None or not need <= {r["city"] for r in rows}:
        client = client or R.bq_client(c)
        dest = R.table(c, f"jev_recall_{tag}")
        tmp = path.with_name(path.name + ".tmp")
        tmp.parent.mkdir(parents=True, exist_ok=True)
        label = f"{RECALL_LABEL}{tag})"
        if _billed_usd(c, label) > 0:
            try:
                client.download(dest, tmp)
                tmp.replace(path)
                rows = _flag_rows(path)
            except Exception as e:  # any failure (table gone, no access): no usable paid table
                print(f"the recall table of the paid draw could not be read back ({e!s:.200})")
                rows = None
        if rows is None or not need <= {r["city"] for r in rows}:
            cap = float(j["recall_cap_usd"])
            spent = _billed_usd(c, RECALL_LABEL)
            if spent >= cap:
                raise SystemExit(
                    f"the recall draw's approved ${cap:.2f} (every recall query of the pilot "
                    f"together) is spent: ${spent:.4f} billed so far at list price. A new draw "
                    "needs a new approval from Cayden. Nothing was selected."
                )
            q = S.recall_sql(
                extract_table=R.table(c, f"extract_{tag}"),
                articles_table=R.table(c, f"articles_{tag}"),
                local=local,
                per_city=n,
                seed=str(j["seed"]),
            )
            R.guarded(
                client,
                f"CREATE OR REPLACE TABLE `{dest}` AS {q}",
                label,
                c,
                cap_usd=cap - spent,
            )
            client.download(dest, tmp)
            tmp.replace(path)
            rows = _flag_rows(path) or []
    names = {(k, o["id"]): o["name"] for k, v in panels.items() for o in v}
    city_names = {x.id: x.name for x in R.C.load()}
    out = []
    for r in rows:
        if r["city"] not in cities:
            continue
        out.append(
            {
                "item_id": item_id(f"{r['city']}|{r['akey']}"),
                "city": r["city"],
                "city_name": city_names.get(r["city"], r["city"]),
                "outlet": r["outlet"],
                "outlet_name": names.get((r["city"], r["outlet"]), r["outlet"]),
                "month": r["month"],
                "pdate": r["pdate"],
                "url": r["url"],
                "lang": r["lang"],
                "headline": headline_words(r["url"]),
                "d1_kept": False,
                "geotagged_in_city": False,
            }
        )
    return out


def step_jev_select(args) -> None:
    j = _cfg()
    cities = _cities(args)
    flags = d1_flags(cities)
    keep = {k for k, kept in flags.items() if kept}
    arms: dict[str, list[dict]] = {a: [] for a in jev.ARMS}
    summary = {}
    unflagged = []
    for tag in sorted({_tag(x) for x in cities}):
        names = [x for x in cities if _tag(x) == tag]
        val = _coded_validation(tag, names)
        labeled = [x for x in R._labeled(tag, names) if x["city"] in names]
        # An item with no flag row would count as "not kept" without a word. The tables hold
        # a row for every sampled item, so a missing one means the files do not belong together.
        unflagged += [x for x in val + labeled if x["item_id"] not in flags]
        got = jev.select(
            cities=names,
            validation_rows=val,
            labeled=labeled,
            d1_keep=keep,
            fresh_per_city=j["fresh_items_per_city"],
            seed=j["seed"],
            dropped_per_city=int(j.get("dropped_items_per_city") or 0),
        )
        got["R"] = recall_items(tag, names, j)
        for a in jev.ARMS:
            arms[a] += got[a]
        for city in names:
            n_val = sum(x["city"] == city for x in val)
            n_lab = sum(x["city"] == city for x in labeled)
            summary[city] = {
                "validation_items_coded": n_val,
                "validation_items_kept_by_rule": sum(
                    x["city"] == city and x["d1_kept"] for x in got["A"]
                ),
                "validation_items_dropped_by_rule": sum(
                    x["city"] == city and not x["d1_kept"] for x in got["A"]
                ),
                "labeled_items": n_lab,
                "labeled_items_kept_by_rule": sum(
                    x["city"] == city and x["item_id"] in keep for x in labeled
                ),
                "fresh_items": sum(x["city"] == city for x in got["C"]),
                "dropped_items": sum(x["city"] == city for x in got["D"]),
                "recall_items": sum(x["city"] == city for x in got["R"]),
            }
    if unflagged:
        some = ", ".join(sorted({f"{x['city']} {x['item_id']}" for x in unflagged})[:5])
        raise SystemExit(
            f"{len(unflagged)} items have no location flag in the pilot_d tables ({some}). "
            "The flags, the labels and the panels must come from the same pull. "
            "Nothing was written."
        )
    missing = [
        x
        for x in cities
        if not (summary.get(x, {}).get("validation_items_kept_by_rule") or 0)
        + (summary.get(x, {}).get("validation_items_dropped_by_rule") or 0)
    ]
    # A run for some cities replaces those cities' items and leaves the others as they were.
    for a in jev.ARMS:
        path = JEV_DIR / f"items_{a}.jsonl"
        others = [r for r in R.read_jsonl(path) if r["city"] not in cities]
        _write_jsonl(path, others + arms[a])
    sel = JEV_DIR / "selection.json"
    old = json.loads(sel.read_text(encoding="utf-8")) if sel.exists() else {}
    summary = {**{k: v for k, v in old.items() if k not in cities}, **summary}
    sel.write_text(dumps(summary), encoding="utf-8")
    print(dumps(summary))
    if missing:
        print(f"no coded validation items in: {', '.join(missing)}")


# -- fetch ------------------------------------------------------------------------------------
# The pilot's pages are read only by a fetcher that asks each site's robots.txt first and
# keeps the crawl delay it names (DECISIONS.md, News, 2026-12-13).
FETCH_STATES = (
    "readable_live",
    "readable_archive",
    "not_readable",
    "robots_disallowed",
    "robots_rules_unreadable",
    "robots_delay_over_limit",
    "not_tried",
)


def fetch_counts(ids, pages: dict | None = None) -> dict:
    """Where the full-text fetch stands for the items ``ids``: how many pages were read (live
    or from the Internet Archive), how many were asked for and could not be read, how many
    were not asked for because of a robots.txt (three reasons, each counted alone), and how
    many the fetch has not come to yet. ``pages``: the pages file's rows by item, read from
    the folder when not given."""
    from . import robots as RB  # noqa: PLC0415
    from .fetch import readable  # noqa: PLC0415

    skipped = {
        RB.DISALLOWED: "robots_disallowed",
        RB.UNREADABLE: "robots_rules_unreadable",
        RB.TOO_SLOW: "robots_delay_over_limit",
    }
    if pages is None:
        pages = {r["item_id"]: r for r in _rows(JEV_DIR / "pages_full.jsonl")}
    n: Counter = Counter()
    for i in ids:
        p = pages.get(i)
        if p is None:
            n["not_tried"] += 1
        elif readable(p):
            n["readable_archive" if p.get("source") == "archive" else "readable_live"] += 1
        else:
            n[skipped.get(p.get("skipped"), "not_readable")] += 1
    return {"items": len(ids), **{k: n[k] for k in FETCH_STATES}}


def _fetch_items() -> list[dict]:
    seen, items = set(), []
    for a in ("B", "C", "D", "R"):
        for it in R.read_jsonl(JEV_DIR / f"items_{a}.jsonl"):
            if it["item_id"] not in seen and it.get("url"):
                seen.add(it["item_id"])
                items.append({"item_id": it["item_id"], "url": it["url"], "pdate": it["pdate"]})
    return items


def step_jev_fetch(args) -> None:
    from .fetch import fetch_all  # noqa: PLC0415
    from .robots import Robots  # noqa: PLC0415

    j = _cfg()
    items = _fetch_items()
    if not items:
        raise SystemExit("no pilot items: run `news jev-select` first")
    with _one_run(FETCH_LOCK, "jev-fetch", "Nothing was fetched."):
        start = dt.datetime.now(dt.UTC)
        n = 0
        try:
            n = fetch_all(
                items,
                JEV_DIR / "pages_full.jsonl",
                workers=args.workers,
                words=int(j["full_text_words"]),
                robots=Robots(max_delay=float(j["max_crawl_delay_seconds"])),
            )
        finally:
            # A run that stops halfway still recorded its rows; its time counts too. (A run
            # killed outright writes no line, so the rate can only come out low, never high.)
            end = dt.datetime.now(dt.UTC)
            with (JEV_DIR / FETCH_RUNS).open("a", encoding="utf-8") as fh:
                fh.write(
                    json.dumps(
                        {
                            "started_utc": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
                            "ended_utc": end.strftime("%Y-%m-%dT%H:%M:%SZ"),
                            "seconds": round((end - start).total_seconds(), 1),
                            "pages": int(n or 0),
                            "workers": int(args.workers),
                        }
                    )
                    + "\n"
                )
    print(f"fetched {n} pages of {len(items)}; run again to resume")
    print(dumps(fetch_counts([x["item_id"] for x in items])))


def _with_text(arm: str) -> list[dict]:
    """The arm's items with what the model reads. Arms B and C take the full-text page;
    an item whose page could not be read is left out and counted in the report."""
    from .fetch import readable  # noqa: PLC0415

    items = R.read_jsonl(JEV_DIR / f"items_{arm}.jsonl")
    if arm == "A":
        return items
    pages = {r["item_id"]: r for r in _rows(JEV_DIR / "pages_full.jsonl")}
    out = []
    for it in items:
        p = pages.get(it["item_id"])
        if p and readable(p):
            out.append(
                {
                    **it,
                    "page_title": p["title"],
                    "summary": p["summary"],
                    "text": p["opening"],
                    "page_source": p["source"],
                }
            )
    return out


# -- estimate and label -----------------------------------------------------------------------
def _prices() -> tuple[dict, float, float]:
    from .models import role  # noqa: PLC0415

    r = role(_cfg()["role"])
    p = r["price_per_mtok"]
    return r, float(p["input"]), float(p.get("output") or 0)


def _estimate(arms: dict[str, list[dict]] | None = None) -> dict:
    """The cost estimate for ``arms`` (default: every selected item, as ``jev-estimate``
    shows it before anything is fetched)."""
    j = _cfg()
    _, price_in, price_out = _prices()
    if arms is None:
        arms = {a: R.read_jsonl(JEV_DIR / f"items_{a}.jsonl") for a in jev.ARMS}
        if not any(arms.values()):
            raise SystemExit("no pilot items: run `news jev-select` first")
    words = int(j["full_text_words"])
    return jev.estimate(
        arms,
        price_in=price_in,
        price_out=price_out,
        chars_per_token=float(j["chars_per_token"]),
        question_tokens=int(j["question_tokens"]),
        full_text_chars=words * 6,
    )


def step_jev_estimate(args) -> None:
    est = _estimate()
    (JEV_DIR / "estimate.json").write_text(dumps(est), encoding="utf-8")
    print(dumps(est))


# The committed cost log. Every labeling run adds one row when it ends (``job`` jev_pilot,
# ``tag`` the plan's task). It is in git, so it outlives a work folder that was lost, tidied
# up or not brought by a sync (break pass, 2026-12-14).
COST_LOG = R.PIPELINE / "logs" / "model_costs.csv"
COST_JOB = "jev_pilot"


def logged_usd(task: str) -> float:
    """Dollars the committed cost log records for this job and ``task``. A row whose amount is
    not a number of dollars stops the run: a cap read from it would be no cap."""
    if not COST_LOG.exists():
        return 0.0
    total = 0.0
    with COST_LOG.open(encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            if r.get("job") != COST_JOB or r.get("tag") != task:
                continue
            try:
                usd = float(r.get("usd") or 0)
            except ValueError:
                usd = float("nan")
            if not math.isfinite(usd) or usd < 0:
                raise SystemExit(
                    f"{COST_LOG.name}: a {COST_JOB}/{task} row has no usable amount "
                    f"({r.get('usd')!r}). Nothing sent."
                )
            total += usd
    return total


def spent_so_far(
    price_in: float, price_out: float, folder=None, arms=None, task: str | None = None
) -> float:
    """Dollars the folder's model calls have cost in every run so far. The largest of three
    counts: the spend file, written after every batch of requests; the token counts kept
    with the stored answers; and, given ``task``, the committed cost log's rows for it. Any
    one can be behind the others (a run killed between two writes, a spend file that was not
    synced, a folder that is gone), and the cap has to hold in each case."""
    # A batch is booked at the most it can cost when it is sent and settled at what it cost
    # when it is back. One that was never settled (the run died) counts at its booking.
    booked: dict[str, float] = {}
    settled: dict[str, float] = {}
    ledger = 0.0
    folder = JEV_DIR if folder is None else folder
    for r in _rows(folder / SPEND):
        usd, batch = float(r.get("usd") or 0), r.get("batch")
        if batch is None:
            ledger += usd
        elif r.get("state") == "done":
            settled[batch] = usd
        else:
            booked[batch] = usd
    ledger += sum(settled.get(b, usd) for b, usd in booked.items())
    ledger += sum(usd for b, usd in settled.items() if b not in booked)
    tok_in = tok_out = 0
    for arm in jev.ARMS if arms is None else arms:
        for name in (f"answers_{arm}.jsonl", f"failed_{arm}.jsonl"):
            for r in _rows(folder / name):
                tok_in += int(r.get("input_tokens") or 0)
                tok_out += int(r.get("output_tokens") or 0)
    logged = logged_usd(task) if task is not None else 0.0
    return max(ledger, tok_in / 1e6 * price_in + tok_out / 1e6 * price_out, logged)


@contextlib.contextmanager
def _one_run(lock: str = LOCK, step: str = "jev-label", nothing: str = "Nothing sent."):
    """Hold one of the pilot folder's locks for a run. A second labeling run on the same
    folder would start its own count of the spend and send the same items again; a second
    fetch would ask every site twice as often as the first one promised. It is refused. The
    lock is the operating system's, so it goes when the run does, however the run ends. It
    does not reach another machine working on its own copy of the folder."""
    JEV_DIR.mkdir(parents=True, exist_ok=True)
    with (JEV_DIR / lock).open("w") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise SystemExit(
                f"{step} is already running on this folder (work/news/jev/{lock} is "
                f"held). {nothing}"
            ) from None
        yield


JEV_STOP_ADVICE = {
    "budget reached": "The approved amount for the pilot is used up. A larger one is Cayden's "
    "to approve.",
    "no token count": "A reply carried no token count the client could use, so spend cannot "
    "be counted against the cap. Nothing more is sent until the client reads the provider's "
    "usage figure (models.py, `decide`).",
    "replies could not be used": "The reasons are in work/news/jev/failed_*.jsonl. Fix the "
    "request or the parser before running again.",
    "requests got no reply": "Requests are timing out or being cut off. Each one is counted "
    "against the cap at the most it can have cost. Check the endpoint and run again.",
    "rate limited": "Run again later.",
}


def step_jev_label(args) -> None:
    j = _cfg()
    approved = args.approved_usd
    if approved is None:
        raise SystemExit("jev-label spends money: give --approved-usd (the amount Cayden approved)")
    # `nan` compares false with everything, so as a limit it would be no limit at all.
    if isinstance(approved, bool) or not math.isfinite(float(approved)) or float(approved) <= 0:
        raise SystemExit(
            f"--approved-usd must be a positive number of dollars, not {approved!r}: the "
            "amount Cayden approved. Nothing sent."
        )
    cap = float(j["cap_usd"])
    if not math.isfinite(cap) or cap <= 0:
        raise SystemExit("jev_pilot.cap_usd must be a positive number. Nothing sent.")
    with _one_run():
        _label(min(float(approved), cap))


@dataclasses.dataclass
class LabelPlan:
    """What one labeling run asks and where it keeps it. The pilot's plan is ``_pilot_plan``;
    the tuning (``run_jev_tune``) brings its own questions, text and folder. Everything about
    money (one budget per folder, booking before a batch, the stops) is the same for both."""

    folder: Path
    arms: Sequence[str]
    items: Callable[[str], list[dict]]  # arm -> the items with what the model reads
    questions: Callable[[dict], dict]
    state: Callable[[dict, str], dict]
    parse: Callable[[Mapping, dict], dict]
    estimate: Callable[[dict[str, list[dict]]], dict]
    check: Callable[[], None]
    task: str = "pilot"
    step: str = "jev-label"
    # Requests in flight at once. The client still paces requests to the role's
    # requests_per_minute, so more workers only fill the time spent waiting for replies.
    workers: int = WORKERS


def _pilot_plan() -> LabelPlan:
    j = _cfg()
    book = jev.codebook((R.PIPELINE / R.cfg()["validation"]["prompt"]).read_text("utf-8"))
    opts, tones = j["options"], j["tones"]

    def check() -> None:
        if not any(R.read_jsonl(JEV_DIR / f"items_{a}.jsonl") for a in jev.ARMS):
            raise SystemExit("no pilot items: run `news jev-select` first; nothing sent")

    return LabelPlan(
        folder=JEV_DIR,
        arms=jev.ARMS,
        items=lambda arm: _with_text(arm),
        questions=lambda it: jev.questions(it["city_name"], opts, tones, book),
        state=lambda it, arm: jev.state(it, text_field="opening" if arm == "A" else "text"),
        parse=lambda answers, it: jev.parse(answers, it["city_name"], opts, tones),
        estimate=lambda todo: _estimate(todo),
        check=check,
    )


def _label(limit: float, plan: LabelPlan | None = None) -> None:
    from .models import (  # noqa: PLC0415
        Client,
        DailyLimit,
        ModelError,
        OutOfCredit,
        RateLimited,
        Refused,
    )

    rcfg, price_in, price_out = _prices()
    plan = plan or _pilot_plan()
    plan.check()
    folder = plan.folder
    todo: dict[str, list[dict]] = {}
    for arm in plan.arms:
        done = {r["item_id"] for r in _rows(folder / f"answers_{arm}.jsonl")}
        # An article whose reply could not be used was paid for once and is not sent again.
        done |= {r["item_id"] for r in _rows(folder / f"failed_{arm}.jsonl")}
        todo[arm] = [it for it in plan.items(arm) if it["item_id"] not in done]
    # One budget for the whole folder: what every earlier run spent counts against it.
    before = spent_so_far(price_in, price_out, folder, plan.arms, plan.task)
    # The most output tokens a stored reply used. A batch books output at no less than this.
    seen_out = max(
        (
            int(r.get("output_tokens") or 0)
            for arm in plan.arms
            for r in _rows(folder / f"answers_{arm}.jsonl")
        ),
        default=0,
    )
    est = plan.estimate(todo)
    if before + est["total_usd"] > limit:
        raise SystemExit(
            f"${before:.2f} spent so far plus an estimated ${est['total_usd']:.2f} for what "
            f"is left is above the approved ${limit:.2f}; nothing sent"
        )
    if not any(todo.values()):
        print(dumps({"answered": 0, "usd": 0.0, "spent_so_far_usd": round(before, 4)}))
        print("nothing left to label")
        return
    client = Client(rcfg)

    def sent_bytes(qs, st) -> int:
        body = {"model": rcfg["model"], "state": st, "questions": qs}
        return len(json.dumps(body).encode("utf-8"))

    def ask(it, qs, st, arm):
        """One article. Returns the answer row; a row with ``error`` for a reply that cannot
        be used; a row with ``no_reply`` when no reply came back. Raises what ends a run."""
        row = {"item_id": it["item_id"], "arm": arm, "city": it["city"]}
        for _ in range(6):
            try:
                d = client.decide(st, qs)
                break
            except RateLimited as e:
                client.sleep(e.retry_after)
            except (OutOfCredit, DailyLimit, Refused):
                raise
            except ModelError as e:
                # The provider answered, or refused this one request (too large, not valid).
                # What an answered request cost is already in the client's count.
                return {**row, "error": str(e)[:300]}
            except Exception as e:
                # Sent, and no reply read (a timeout, a dropped connection). The provider
                # may have done the work and billed it, so it is counted at the most it can
                # have cost. The article is asked again on the next run.
                return {**row, "no_reply": type(e).__name__, "bytes": sent_bytes(qs, st)}
        else:
            raise RateLimited(0)
        row.update(
            model_version=d.model_version,
            input_tokens=d.input_tokens,
            output_tokens=d.output_tokens,
        )
        try:
            return {**row, **plan.parse(d.answers, it)}
        except ValueError as e:
            return {**row, "error": str(e)[:300]}

    # What the run has seen so far. ``lost_usd``: requests with no reply, at the most they
    # can have cost. ``peak``: the most input tokens one reply reported.
    # ``peak_out``: the most output tokens one reply used, here or in a stored answer.
    s = {
        "stopped": None,
        "done": 0,
        "failed": 0,
        "lost": 0,
        "lost_usd": 0.0,
        "peak": 0,
        "peak_out": seen_out,
    }

    def reserve(reqs) -> float:
        """The most a batch can cost. A token is at least one byte of what is sent, so the
        bytes bound it; if a reply ever reported more tokens than that, its count is used.
        Output is booked at 200 tokens a request or the most a reply has used, if more: the
        pilot's replies averaged 266 (break pass, 2026-12-14). Output is free on the role
        today, so this only matters if its price changes."""
        tokens = sum(max(sent_bytes(qs, st), s["peak"]) for _, qs, st in reqs)
        out = max(OUTPUT_BOOKED, s["peak_out"])
        return tokens / 1e6 * price_in + len(reqs) * out / 1e6 * price_out

    def now() -> str:
        return dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

    def line(fh, row) -> None:
        # On disk at once: a run stopped from outside keeps every answer that had arrived.
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        fh.flush()

    def take(f, fh, fb) -> None:
        """Store one request's outcome, or note why the run has to stop."""
        try:
            row = f.result()
        except OutOfCredit:
            s["stopped"] = s["stopped"] or "out of credit"
        except DailyLimit:
            s["stopped"] = s["stopped"] or "daily limit"
        except Refused:
            s["stopped"] = s["stopped"] or "request refused"
        except RateLimited:
            s["stopped"] = s["stopped"] or "rate limited"
        else:
            if "no_reply" in row:
                s["lost"] += 1
                s["lost_usd"] += row["bytes"] / 1e6 * price_in
            elif "error" in row:
                line(fb, row)
                s["failed"] += 1
            else:
                line(fh, row)
                s["done"] += 1
                s["peak"] = max(s["peak"], int(row["input_tokens"]))
                s["peak_out"] = max(s["peak_out"], int(row.get("output_tokens") or 0))

    try:
        for arm in plan.arms:
            items = todo[arm]
            good, bad = (folder / f"{k}_{arm}.jsonl" for k in ("answers", "failed"))
            pos = 0
            with (
                good.open("a", encoding="utf-8") as fh,
                bad.open("a", encoding="utf-8") as fb,
                (folder / SPEND).open("a", encoding="utf-8") as spend,
                cf.ThreadPoolExecutor(plan.workers) as ex,
            ):
                while pos < len(items) and not s["stopped"]:
                    # The first request of a run goes alone.
                    size = 1 if client.usage["requests"] + s["lost"] == 0 else BATCH
                    reqs = [
                        (
                            it,
                            plan.questions(it),
                            plan.state(it, arm),
                        )
                        for it in items[pos : pos + size]
                    ]
                    # Checked before a batch is sent, not after: the run stops while what
                    # is spent plus the most the batch can cost is still inside the limit.
                    booked = reserve(reqs)
                    if before + client.cost_usd() + s["lost_usd"] + booked > limit:
                        s["stopped"] = "budget reached"
                        break
                    # The batch is booked at the most it can cost before it is sent, and
                    # settled at what it cost when it is back. A run that dies in between
                    # leaves the booking, so the next run never counts it short.
                    batch = uuid.uuid4().hex[:12]
                    head = {"arm": arm, "batch": batch, "requests_sent": len(reqs)}
                    line(spend, {"when_utc": now(), **head, "state": "sent", "usd": booked})
                    was, lost_was = dict(client.usage), s["lost_usd"]
                    futures = [ex.submit(ask, it, qs, st, arm) for it, qs, st in reqs]
                    taken = set()
                    try:
                        for f in cf.as_completed(futures):
                            taken.add(f)
                            take(f, fh, fb)
                    except BaseException:
                        # Stopped by hand, or a fault in one request. Nothing more is
                        # started, and what the provider had already answered is written.
                        for f in futures:
                            f.cancel()
                        for f in futures:
                            if f in taken or f.cancelled():
                                continue
                            with contextlib.suppress(BaseException):
                                f.exception()  # waits for a request that is in flight
                                take(f, fh, fb)
                        raise
                    lost_batch = s["lost_usd"] - lost_was
                    used = {k: client.usage[k] - was[k] for k in was}
                    line(
                        spend,
                        {
                            "when_utc": now(),
                            **head,
                            "state": "done",
                            **used,
                            "no_reply_usd": round(lost_batch, 6),
                            "usd": used["input_tokens"] / 1e6 * price_in
                            + used["output_tokens"] / 1e6 * price_out
                            + lost_batch,
                        },
                    )
                    pos += size
                    asked = s["done"] + s["failed"] + s["lost"]
                    most = max(FAILED_FLOOR, FAILED_SHARE * asked)
                    if client.unmetered:
                        s["stopped"] = s["stopped"] or "no token count"
                    elif s["failed"] and (s["done"] == 0 or s["failed"] > most):
                        s["stopped"] = s["stopped"] or "replies could not be used"
                    elif s["lost"] and (s["done"] == 0 or s["lost"] > most):
                        s["stopped"] = s["stopped"] or "requests got no reply"
            if s["stopped"]:
                break
    finally:
        if client.usage["requests"]:
            R._log_model_cost(
                "jev_pilot",
                plan.task,
                client.cfg,
                {**client.usage, "labeled": s["done"], "cost_usd": client.cost_usd()},
            )
    stopped, n_done, n_failed, n_lost, lost_usd = (
        s["stopped"],
        s["done"],
        s["failed"],
        s["lost"],
        s["lost_usd"],
    )
    print(
        dumps(
            {
                "answered": n_done,
                "could_not_be_used": n_failed,
                "no_reply": n_lost,
                "usd": client.cost_usd(),
                "spent_so_far_usd": round(before + client.cost_usd() + lost_usd, 4),
                "stopped": stopped,
            }
        )
    )
    if stopped:
        advice = JEV_STOP_ADVICE.get(stopped) or R.STOP_ADVICE.get(stopped, "Run again.")
        raise SystemExit(f"{plan.step} stopped: {stopped}. {advice}")


# -- report -----------------------------------------------------------------------------------
def step_jev_report(args) -> None:
    j = _cfg()
    v = R.cfg()["validation"]
    min_kappa = R.config.load("gates")["news"]["min_kappa"]
    if getattr(args, "cities", None):
        # The pass line is cities out of the ten. A report on eight chosen cities would say
        # "8 of 8 pass" and replace the file that says what the pilot found.
        raise SystemExit(
            "jev-report covers the whole pilot and takes no --cities: its pass line counts "
            "cities out of all ten. Nothing was written."
        )
    cities = list(j["cities"])
    items = {a: R.read_jsonl(JEV_DIR / f"items_{a}.jsonl") for a in jev.ARMS}
    if not items["A"]:
        raise SystemExit("no pilot items: run `news jev-select` first. Nothing was written.")
    keep = d1_keep(cities)
    answers = {
        a: {r["item_id"]: r for r in _rows(JEV_DIR / f"answers_{a}.jsonl")} for a in jev.ARMS
    }
    unusable = {
        a: {r["item_id"] for r in _rows(JEV_DIR / f"failed_{a}.jsonl")} - set(answers[a])
        for a in jev.ARMS
    }
    readable_b = {x["item_id"] for x in _with_text("B")}
    # A page the fetch tried and could not read is left out and counted. A page it has not
    # tried yet is neither: the city is not finished.
    pages = {r["item_id"]: r for r in _rows(JEV_DIR / "pages_full.jsonl")}
    tried = set(pages)
    expected = {"A": {x["item_id"] for x in items["A"]}, "B": readable_b}
    fresh_text = {x["item_id"]: x for x in _with_text("C")}
    labeled = {
        tag: [x for x in R._labeled(tag, cities) if x["city"] in cities]
        for tag in sorted({_tag(x) for x in cities})
    }
    # A validation row is weighted back to the labeled items of its language group, so it
    # has to be one of them (as in `news score`).
    known = {x["item_id"] for rows in labeled.values() for x in rows}
    stray = Counter(x["city"] for x in items["A"] if x["item_id"] not in known)
    if stray:
        which = "; ".join(f"{city} ({n} items)" for city, n in sorted(stray.items()))
        raise SystemExit(
            f"the pilot's validation items are not among the labeled items: {which}. The "
            "selection and the labels must come from the same pull. Nothing was written."
        )

    def city_block(city: str, d1_only: bool) -> dict:
        """One city's figures. ``d1_only``: the comparison of 2026-12-12 (coded items D1
        keeps, weighted to the labeled items D1 keeps). Otherwise every coded item, weighted
        to every labeled item: D1 is a comparison, not a filter (2026-12-13)."""
        pool = [x for x in labeled[_tag(city)] if x["city"] == city]
        groups = validation.language_groups(pool, v["min_language_items"])
        lang_n = Counter(groups[x["lang"]] for x in pool)
        weight_pool = [x for x in pool if x["item_id"] in keep] if d1_only else pool
        # Rows are grouped by the languages of the labeled items as they are now, not by the
        # group stored at the draw: a language the panel review took below the minimum folds
        # into the small-language group, as in `news score` (DECISIONS.md, 2026-12-12).
        val = [
            {**x, "lang_group": groups.get(x["lang"], validation.OTHER_LANGUAGE)}
            for x in items["A"]
            if x["city"] == city and (not d1_only or x["item_id"] in keep)
        ]
        # Every language group that decides the city is listed, with or without validation
        # items: one that has none left fails the city, it does not vanish.
        deciding = {g for g, n in lang_n.items() if n >= v["min_language_items"]}
        by_lang = {}
        for lang in sorted({x["lang_group"] for x in val} | deciding):
            lp = [x for x in weight_pool if groups[x["lang"]] == lang]
            g = jev.report_group(
                val_rows=[x for x in val if x["lang_group"] == lang],
                answers=answers,
                pool_category_counts=Counter(x["category"] for x in lp),
                pool_outlet_counts=Counter(x["outlet"] for x in lp),
                min_kappa=min_kappa,
                coders=v["roles"],
                seed=v["seed"],
                expected=expected,
                unusable=unusable,
            )
            g["pool_items"] = lang_n[lang]
            g["pool_items_weighted_to"] = len(lp)
            g["decides"] = lang in deciding
            g["passes"] = jev.group_passes(g)
            by_lang[lang] = g
        not_fetched = sum(x["item_id"] not in tried for x in val)
        fetched = fetch_counts([x["item_id"] for x in val], pages)
        return {
            "validation_items": len(val),
            "full_text_readable": sum(x["item_id"] in readable_b for x in val),
            "full_text_not_fetched": not_fetched,
            # pages not asked for because of a robots.txt: left out like any page that could
            # not be read, and counted on their own
            "full_text_skipped_for_robots": {
                k: fetched[k] for k in FETCH_STATES if k.startswith("robots_")
            },
            "full_text_unanswered": jev.unfinished(by_lang),
            "by_language": by_lang,
            "passes": jev.passes(by_lang) and not not_fetched,
        }

    out = {}
    for city in cities:
        fresh = [fresh_text.get(x["item_id"], x) for x in items["C"] if x["city"] == city]
        out[city] = {
            **city_block(city, d1_only=False),
            "fresh": jev.report_fresh(fresh, answers["C"]),
            "d1_comparison": city_block(city, d1_only=True),
        }
    versions = sorted(
        {str(r.get("model_version", ""))[:100] for a in answers.values() for r in a.values()}
    )
    passing = {c: r["passes"] for c, r in out.items()}
    open_items = {c: r["full_text_unanswered"] + r["full_text_not_fetched"] for c, r in out.items()}
    report = {
        "method": (
            "DECISIONS.md, News, 2026-12-12: Jev pilot; 2026-12-13: Jev pilot changes from Cayden"
        ),
        "design": {
            "cities": cities,
            "location_rule": j["location_rule"],
            "seed": j["seed"],
            "fresh_items_per_city": j["fresh_items_per_city"],
            "dropped_items_per_city": j.get("dropped_items_per_city"),
            "recall_items_per_city": j.get("recall_items_per_city"),
            "location_rule_use": "comparison only",
            "full_text_words": j["full_text_words"],
            "min_kappa": min_kappa,
            "min_reference_items": jev.MIN_REFERENCE_ITEMS,
            "min_language_items": v["min_language_items"],
            "min_cities_passing": jev.MIN_CITIES_PASSING,
            "max_crawl_delay_seconds": j["max_crawl_delay_seconds"],
        },
        # every item of arms B and C, validation and fresh
        "full_text_fetch": fetch_counts([x["item_id"] for x in _fetch_items()], pages),
        "model_versions": versions,
        "location_rule": j["location_rule"],
        # counted in arms A and B as answers that agree with nobody (jev.NO_ANSWER)
        "replies_that_could_not_be_used": {a: len(ids) for a, ids in unusable.items()},
        "cities_passing": sorted(c for c, ok in passing.items() if ok),
        "cities_not_finished": sorted(c for c, n in open_items.items() if n),
        # None while unfinished cities could still decide it either way.
        "pilot_passes": jev.pilot_verdict(passing, open_items),
        "cities": out,
    }
    tmp = REPORT.with_name(REPORT.name + ".tmp")
    tmp.write_text(dumps(report), encoding="utf-8")
    tmp.replace(REPORT)
    print(
        f"wrote {REPORT}; {len(report['cities_passing'])} of {len(out)} cities pass, "
        f"{len(report['cities_not_finished'])} not finished"
    )


def _projection(cities, items, answers, pages, labeled, keep, passing) -> dict:
    """The additions of 2026-12-13 (DECISIONS.md, News, "Jev pilot changes from Cayden"):
    arms D and R, the two pipelines side by side, readability, scale and the city range."""
    from . import jev_project as P  # noqa: PLC0415
    from . import panels as PN  # noqa: PLC0415
    from . import pilot  # noqa: PLC0415
    from .fetch import readable  # noqa: PLC0415

    v = R.cfg()["validation"]
    g = R.config.load("gates")["news"]
    limits = {"min_share": g["min_share_about_city"], "max_tvd": 0.10, "max_issue_diff": 0.05}
    all_pages = list(pages.values())
    mac_pages = [r for t in ("all", "test") for r in R.iter_jsonl(R.WORK / f"pages_{t}.jsonl")]
    is_readable = {
        i: readable(p) for i, p in pages.items() if not p.get("skipped") == "robots_unreachable"
    }
    readable_by_city = {}
    per_city: dict[str, dict] = {}
    meta, available, caps, months = {}, {}, {}, {}
    # Every coded city's monthly counts, for the city range (each city from its own pull).
    coded = set()
    for tag in ("all", "test"):
        path = R.WORK / f"scores_{tag}.json"
        if path.exists():
            coded |= set(json.loads(path.read_text(encoding="utf-8")))
    panel_outlets = {
        cc: {o["id"] for o in outs}
        for cc, outs in json.loads((R.WORK / "panels.json").read_text(encoding="utf-8")).items()
    }
    city_avail: dict[str, dict[tuple[str, str], int]] = defaultdict(dict)
    city_cap: dict[str, int] = {}
    for tag in sorted({_tag(x) for x in cities} | {_tag(x) for x in coded}):
        meta = json.loads((R.WORK / f"sample_{tag}.json").read_text(encoding="utf-8"))
        rows = R.read_csv_gz(R.WORK / f"monthly_{tag}.csv.gz")
        for r in rows:
            if _tag(r["city"]) != tag:
                continue
            if r["city"] in cities:
                available[(r["city"], r["outlet"], r["month"])] = int(r["n_after_filter"])
            # an outlet that left the panel after the pull has no labeled items (as today)
            if r["outlet"] in panel_outlets.get(r["city"], ()):
                city_avail[r["city"]][(r["outlet"], r["month"])] = int(r["n_after_filter"])
        for cc, cap in meta.get("caps", {}).items():
            if _tag(cc) == tag:
                caps[cc] = cap
                city_cap[cc] = int(cap)
        first, last = meta.get("window") or (
            min(r["month"] for r in rows),
            max(r["month"] for r in rows),
        )
        months[tag] = PN.months_between(first, last)
    for city in cities:
        pool = [x for x in labeled[_tag(city)] if x["city"] == city]
        d1_share = sum(x["item_id"] in keep for x in pool) / len(pool) if pool else 0.0
        arm = {a: [x for x in items[a] if x["city"] == city] for a in ("B", "C", "D", "R")}
        rate_c = P.keep_rates(arm["C"], answers["C"])
        rate_d = P.keep_rates(arm["D"], answers["D"])
        asked = [x for a in ("C", "D") for x in arm[a] if x["item_id"] in is_readable]
        rd = [is_readable[x["item_id"]] for x in asked]
        readable_city = sum(rd) / len(rd) if rd else 0.0
        readable_by_city[city] = readable_city
        by_outlet: dict[str, list[bool]] = defaultdict(list)
        for x, ok in zip(asked, rd, strict=True):
            by_outlet[x["outlet"]].append(ok)
        readable_outlet = {o: sum(k) / len(k) for o, k in by_outlet.items() if len(k) >= 20}
        # the checks, on coded items read in full text and answered
        groups = validation.language_groups(pool, v["min_language_items"])
        sub = [
            {**x, "lang_group": groups.get(x["lang"], validation.OTHER_LANGUAGE)}
            for x in items["A"]
            if x["city"] == city and x["item_id"] in answers["B"]
        ]
        rows, w = pilot.city_rows(sub, pool, groups, v["roles"])
        ck = (
            P.checks(
                rows,
                w,
                [answers["B"][r["item_id"]]["about_city"] == P.MAINLY for r in rows],
                [r["item_id"] in keep for r in rows],
                v["roles"],
                limits,
            )
            if rows
            else {}
        )
        av = {(o, m): n for (cc, o, m), n in available.items() if cc == city}
        counts = P.count_checks(
            pool,
            keep,
            {"C": rate_c, "D": rate_d},
            readable_outlet,
            readable_city,
            av,
            int(caps.get(city, 0)),
            months[_tag(city)],
            g["outlets_since"],
        )
        shares = P.kept_shares(d1_share, rate_c[0], rate_d[0])
        pipelines = {}
        for name in P.PIPELINES:
            cnt = counts[name] or {"fewest_outlets_in_a_month": None, "median_items_a_month": None}
            ok_counts = (
                None
                if counts[name] is None
                else (
                    cnt["fewest_outlets_in_a_month"] >= g["min_outlets_every_month"]
                    and cnt["median_items_a_month"] >= g["min_median_items_per_month"]
                )
            )
            k = ck.get(name, {})
            pipelines[name] = {
                "share_of_pool_kept_among_readable": shares[name],
                "share_of_pool_kept_and_readable": None
                if shares[name] is None
                else round(shares[name] * readable_city, 6),
                "check_85": k.get("passes_first"),
                "share_about_city_of_kept_coders": k.get("share_about_kept"),
                "share_about_city_items_dropped_coders": k.get("share_about_dropped"),
                "recall_of_about_city_items_coders": k.get("recall_about"),
                "topic_mix_check": k.get("passes_second"),
                "topic_mix_distance": k.get("tvd"),
                "largest_issue_shift": k.get("max_issue_diff"),
                "issues_over_limit": k.get("issues_over_limit"),
                "count_checks": {**cnt, "pass": ok_counts},
            }
        per_city[city] = {
            "arm_d_dropped_by_d1": P.about_counts(
                answers["D"][x["item_id"]] for x in arm["D"] if x["item_id"] in answers["D"]
            ),
            "arm_r_recall": P.about_counts(
                answers["R"][x["item_id"]] for x in arm["R"] if x["item_id"] in answers["R"]
            ),
            "arm_r_items_drawn": len(arm["R"]),
            "projection": {
                "d1_share_of_pool": round(d1_share, 6),
                "readable_share": round(readable_city, 6),
                "checks_d1_alone": ck.get("d1_alone"),
                "count_checks_today": counts["now"],
                **pipelines,
            },
            "readability": P.readability(
                [x for a in ("B", "C", "D") for x in arm[a]],
                is_readable,
            ),
        }
    # Scale: every coded city's labeled pool, at this run's measured fetch rate, readable
    # share and tokens per full-text answer.
    _, price_in, _ = _prices()
    toks = [
        int(r["input_tokens"])
        for a in ("B", "C", "D", "R")
        for r in answers[a].values()
        if r.get("input_tokens")
    ]
    timing_path = JEV_DIR / "fetch_timing.json"
    timing = json.loads(timing_path.read_text("utf-8")) if timing_path.exists() else {}
    runs = R.read_jsonl(JEV_DIR / FETCH_RUNS)
    measured = P.fetch_rate(runs)
    if measured:
        pph = measured
        pph_source = f"{FETCH_RUNS}, {len(runs)} recorded run(s)"
    else:
        pph = float(timing.get("pages_per_hour") or 0)
        pph_source = (
            "typed by hand in fetch_timing.json; no stored record" if pph else "not recorded"
        )
    counts_csv = {
        r["city"]: r for r in csv.DictReader((R.DOCS / "pilot_d_counts.csv").open(encoding="utf-8"))
    }
    pools = {
        cc: {"all": int(counts_csv[cc]["items_now"]), "d1": int(counts_csv[cc]["items_d1_sample"])}
        for cc in sorted(coded)
        if cc in counts_csv
    }
    all_read = [k for k in is_readable.values()]
    readable_share = sum(all_read) / len(all_read) if all_read else 0.0
    n_read = sum(readable(p) for p in all_pages)
    readable_share_all = n_read / len(all_pages) if all_pages else 0.0
    scale = P.scale(
        pools,
        pages_per_hour=pph,
        readable_share=readable_share,
        pages_per_hour_fast=0.0 if measured else float(timing.get("pages_per_hour_fast") or 0),
        tokens_per_answer=statistics.mean(toks) if toks else 0.0,
        price_per_mtok=price_in,
    )
    scale["inputs"] = {
        "pages_per_hour_cloud": pph,
        "pages_per_hour_cloud_fast": None if measured else timing.get("pages_per_hour_fast"),
        "pages_per_hour_note": None if measured else timing.get("note"),
        "pages_per_hour_source": pph_source,
        "readable_share_cloud": round(readable_share, 6),
        "readable_share_cloud_note": "of pages whose robots.txt could be read",
        "readable_share_cloud_all_asked": round(readable_share_all, 6),
        "tokens_per_full_text_answer": round(statistics.mean(toks)) if toks else None,
        "price_per_mtok_input": price_in,
    }
    cities_json = json.loads((R.V3 / "data" / "cities.json").read_text(encoding="utf-8"))
    three = {
        x["id"]
        for x in cities_json["cities"]
        if x["voices"]["official"]["published"] and x["voices"].get("search", {}).get("published")
    }
    shares = [
        per_city[cc]["projection"]["jev_alone"]["share_of_pool_kept_and_readable"]
        for cc in cities
        if per_city[cc]["projection"]["jev_alone"]["share_of_pool_kept_and_readable"] is not None
    ]
    shares_d1 = [
        per_city[cc]["projection"]["d1_then_jev"]["share_of_pool_kept_and_readable"]
        for cc in cities
        if per_city[cc]["projection"]["d1_then_jev"]["share_of_pool_kept_and_readable"] is not None
    ]
    pass_share = sum(bool(x) for x in passing.values()) / len(passing) if passing else None

    def measure(city: str, share: float):
        if city not in city_avail or city not in city_cap:
            return None
        return P.uniform_counts(
            city_avail[city], city_cap[city], months[_tag(city)], g["outlets_since"], share
        )

    rng = {
        name: P.city_range(
            measure,
            coded,
            sh,
            pass_share,
            three,
            min_outlets=g["min_outlets_every_month"],
            min_median=g["min_median_items_per_month"],
        )
        for name, sh in (("jev_alone", shares), ("d1_then_jev", shares_d1))
    }
    return {
        "cities": per_city,
        "scale": scale,
        "city_range": rng,
        "readability_all": P.readability(
            [x for a in ("B", "C", "D") for x in items[a]], is_readable
        ),
        # The Mac's validation fetch (work/news/pages_{tag}.jsonl), when this folder has it.
        "fetch_comparison": P.fetch_comparison(mac_pages, all_pages) if mac_pages else None,
    }


PROJECTION = R.DOCS / "jev_projection.json"


def step_jev_project(args) -> None:
    """The projection of 2026-12-13, from the pilot's files and ``jev-report``'s verdicts.
    Writes ``docs/news/jev_projection.json``. Report only."""
    if getattr(args, "cities", None):
        raise SystemExit("jev-project covers the whole pilot and takes no --cities.")
    if not REPORT.exists():
        raise SystemExit("run `news jev-report` first: the projection uses its verdicts.")
    from .fetch import readable  # noqa: PLC0415

    rep = json.loads(REPORT.read_text(encoding="utf-8"))
    cities = list(_cfg()["cities"])
    items = {a: R.read_jsonl(JEV_DIR / f"items_{a}.jsonl") for a in jev.ARMS}
    answers = {
        a: {r["item_id"]: r for r in _rows(JEV_DIR / f"answers_{a}.jsonl")} for a in jev.ARMS
    }
    pages = {r["item_id"]: r for r in _rows(JEV_DIR / "pages_full.jsonl")}
    # The projection reads keep rates from arms C and D and the checks from arm B. On a pilot
    # whose labeling is not finished (arm C goes last) a missing answer would read as "not
    # about the city" (break pass, 2026-12-13). An unusable reply was asked and is not waited
    # for; a page not fetched yet is the fetch's business, and jev-report says so.
    failed = {a: {r["item_id"] for r in _rows(JEV_DIR / f"failed_{a}.jsonl")} for a in jev.ARMS}
    for a in ("B", "C", "D", "R"):
        open_n = sum(
            1
            for x in items[a]
            if x["item_id"] in pages
            and readable(pages[x["item_id"]])
            and x["item_id"] not in answers[a]
            and x["item_id"] not in failed[a]
        )
        if open_n:
            raise SystemExit(
                f"arm {a} has {open_n} readable page(s) with no answer yet: run "
                "`news jev-label` until it finishes, then `news jev-report`. Nothing was written."
            )
    labeled = {
        tag: [x for x in R._labeled(tag, cities) if x["city"] in cities]
        for tag in sorted({_tag(x) for x in cities})
    }
    passing = {c: bool(r["passes"]) for c, r in rep["cities"].items()}
    out = _projection(cities, items, answers, pages, labeled, d1_keep(cities), passing)
    out = {
        "method": "DECISIONS.md, News, 2026-12-13: Jev pilot changes from Cayden (projection)",
        "pilot_report_cities_passing": rep.get("cities_passing"),
        "pilot_report_cities_not_finished": rep.get("cities_not_finished"),
        **out,
    }
    from . import jev_project  # noqa: PLC0415

    # The page is made before either file is replaced, so a failure leaves both as they were.
    page = jev_project.render(rep, out)
    summary = R.DOCS / "JEV_PILOT.md"
    for path, text in ((PROJECTION, dumps(out)), (summary, page)):
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(path)
    print(f"wrote {PROJECTION} and JEV_PILOT.md")


STEPS = {
    "jev-select": step_jev_select,
    "jev-fetch": step_jev_fetch,
    "jev-estimate": step_jev_estimate,
    "jev-label": step_jev_label,
    "jev-report": step_jev_report,
    "jev-project": step_jev_project,
}

__all__ = ["STEPS"]
