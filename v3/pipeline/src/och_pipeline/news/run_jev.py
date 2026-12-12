"""Steps of the Jev pilot (``news jev-select``, ``jev-fetch``, ``jev-estimate``, ``jev-label``,
``jev-report``). Method and pass lines: DECISIONS.md, News, 2026-12-12, "Jev pilot".

Every file the pilot writes is under ``work/news/jev`` (article text never goes in the
repo), except the aggregate report ``v3/docs/news/jev_pilot.json``. Nothing is published.
"""

from __future__ import annotations

import concurrent.futures as cf
import csv
import gzip
import json
import time
from collections import Counter

from ..jsonio import dumps
from . import jev, validation
from . import run as R
from .textprep import item_id

JEV_DIR = R.WORK / "jev"
REPORT = R.DOCS / "jev_pilot.json"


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


# -- select -----------------------------------------------------------------------------------
def d1_keep(cities: list[str], client=None) -> set[str]:
    """Item ids rule D1 keeps in the pilot cities, from the pilot_d flag tables. The flags
    are downloaded once (a small guarded query) and kept in work/news/jev."""
    c = R.cfg()
    rule = _cfg()["location_rule"]
    if rule not in ("d1", "d2"):
        raise SystemExit(f"jev_pilot.location_rule must be d1 or d2, not {rule!r}")
    out: set[str] = set()
    for tag in sorted({_tag(x) for x in cities}):
        path = JEV_DIR / f"flags_{tag}.csv.gz"
        if not path.exists():
            client = client or R.bq_client(c)
            names = sorted({x for x in cities if _tag(x) == tag})
            dest = R.table(c, f"jev_flags_{tag}")
            listed = ", ".join(f"'{x}'" for x in names)
            sql = (
                f"CREATE OR REPLACE TABLE `{dest}` AS "
                f"SELECT city, akey, d1, d2 FROM `{R.table(c, f'pilot_d_flags_{tag}')}` "
                f"WHERE city IN ({listed})"
            )
            R.guarded(client, sql, f"jev pilot: {rule} flags ({tag})", c, cap_usd=0.05)
            client.download(dest, path)
        with gzip.open(path, "rt", encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                if r["city"] in cities and str(r[rule]).lower() == "true":
                    out.add(item_id(f"{r['city']}|{r['akey']}"))
    return out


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


def step_jev_select(args) -> None:
    j = _cfg()
    cities = _cities(args)
    keep = d1_keep(cities)
    arms: dict[str, list[dict]] = {a: [] for a in jev.ARMS}
    summary = {}
    for tag in sorted({_tag(x) for x in cities}):
        names = [x for x in cities if _tag(x) == tag]
        val = _coded_validation(tag, names)
        labeled = [x for x in R._labeled(tag) if x["city"] in names]
        got = jev.select(
            cities=names,
            validation_rows=val,
            labeled=labeled,
            d1_keep=keep,
            fresh_per_city=j["fresh_items_per_city"],
            seed=j["seed"],
        )
        for a in jev.ARMS:
            arms[a] += got[a]
        for city in names:
            n_val = sum(x["city"] == city for x in val)
            n_lab = sum(x["city"] == city for x in labeled)
            summary[city] = {
                "validation_items_coded": n_val,
                "validation_items_kept_by_rule": sum(x["city"] == city for x in got["A"]),
                "labeled_items": n_lab,
                "labeled_items_kept_by_rule": sum(
                    x["city"] == city and x["item_id"] in keep for x in labeled
                ),
                "fresh_items": sum(x["city"] == city for x in got["C"]),
            }
    missing = [x for x in cities if not summary.get(x, {}).get("validation_items_kept_by_rule")]
    for a in jev.ARMS:
        _write_jsonl(JEV_DIR / f"items_{a}.jsonl", arms[a])
    (JEV_DIR / "selection.json").write_text(dumps(summary), encoding="utf-8")
    print(dumps(summary))
    if missing:
        print(f"no coded validation items kept by the rule in: {', '.join(missing)}")


# -- fetch ------------------------------------------------------------------------------------
def step_jev_fetch(args) -> None:
    from .fetch import fetch_all  # noqa: PLC0415

    j = _cfg()
    seen, items = set(), []
    for a in ("B", "C"):
        for it in R.read_jsonl(JEV_DIR / f"items_{a}.jsonl"):
            if it["item_id"] not in seen and it.get("url"):
                seen.add(it["item_id"])
                items.append({"item_id": it["item_id"], "url": it["url"], "pdate": it["pdate"]})
    if not items:
        raise SystemExit("no pilot items: run `news jev-select` first")
    n = fetch_all(
        items,
        JEV_DIR / "pages_full.jsonl",
        workers=args.workers,
        words=int(j["full_text_words"]),
    )
    print(f"fetched {n} pages of {len(items)}; run again to resume")


def _with_text(arm: str) -> list[dict]:
    """The arm's items with what the model reads. Arms B and C take the full-text page;
    an item whose page could not be read is left out and counted in the report."""
    from .fetch import readable  # noqa: PLC0415

    items = R.read_jsonl(JEV_DIR / f"items_{arm}.jsonl")
    if arm == "A":
        return items
    pages = {r["item_id"]: r for r in R.read_jsonl(JEV_DIR / "pages_full.jsonl")}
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
def _estimate() -> dict:
    from .models import role  # noqa: PLC0415

    j = _cfg()
    r = role(j["role"])
    arms = {a: R.read_jsonl(JEV_DIR / f"items_{a}.jsonl") for a in jev.ARMS}
    if not any(arms.values()):
        raise SystemExit("no pilot items: run `news jev-select` first")
    p = r["price_per_mtok"]
    words = int(j["full_text_words"])
    return jev.estimate(
        arms,
        price_in=float(p["input"]),
        price_out=float(p.get("output") or 0),
        chars_per_token=float(j["chars_per_token"]),
        question_tokens=int(j["question_tokens"]),
        full_text_chars=words * 6,
    )


def step_jev_estimate(args) -> None:
    est = _estimate()
    (JEV_DIR / "estimate.json").write_text(dumps(est), encoding="utf-8")
    print(dumps(est))


def step_jev_label(args) -> None:
    from .models import (  # noqa: PLC0415
        Client,
        DailyLimit,
        ModelError,
        OutOfCredit,
        RateLimited,
        Refused,
        role,
    )

    j = _cfg()
    if args.approved_usd is None:
        raise SystemExit("jev-label spends money: give --approved-usd (the amount Cayden approved)")
    limit = min(float(args.approved_usd), float(j["cap_usd"]))
    est = _estimate()
    if est["total_usd"] > limit:
        raise SystemExit(
            f"estimated ${est['total_usd']:.2f} is above the approved ${limit:.2f}; nothing sent"
        )
    rcfg = role(j["role"])
    client = Client(rcfg)
    book = jev.codebook((R.PIPELINE / R.cfg()["validation"]["prompt"]).read_text("utf-8"))
    opts, tones = j["options"], j["tones"]
    stopped = None
    n_done = 0
    try:
        for arm in jev.ARMS:
            out = JEV_DIR / f"answers_{arm}.jsonl"
            done = {r["item_id"] for r in R.read_jsonl(out)}
            todo = [it for it in _with_text(arm) if it["item_id"] not in done]
            field = "opening" if arm == "A" else "text"

            def ask(it, field=field, arm=arm):
                qs = jev.questions(it["city_name"], opts, tones, book)
                st = jev.state(it, text_field=field)
                for _ in range(8):
                    try:
                        d = client.decide(st, qs)
                        break
                    except RateLimited as e:
                        time.sleep(e.retry_after)
                else:
                    raise ModelError("rate limited eight times in a row")
                return {
                    "item_id": it["item_id"],
                    "arm": arm,
                    "city": it["city"],
                    "model_version": d.model_version,
                    "input_tokens": d.input_tokens,
                    **jev.parse(d.answers, it["city_name"], opts, tones),
                }

            with out.open("a", encoding="utf-8") as fh, cf.ThreadPoolExecutor(4) as ex:
                for start in range(0, len(todo), 40):
                    if client.cost_usd() >= limit:
                        stopped = "budget reached"
                        break
                    for row in ex.map(ask, todo[start : start + 40]):
                        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                        n_done += 1
                    fh.flush()
            if stopped:
                break
    except OutOfCredit:
        stopped = "out of credit"
    except DailyLimit:
        stopped = "daily limit"
    except Refused:
        stopped = "request refused"
    finally:
        if client.usage["requests"]:
            R._log_model_cost(
                "jev_pilot",
                "pilot",
                client.cfg,
                {**client.usage, "items": n_done, "cost_usd": client.cost_usd()},
            )
    print(dumps({"answered": n_done, "usd": client.cost_usd(), "stopped": stopped}))
    if stopped:
        raise SystemExit(
            f"jev-label stopped: {stopped}. {R.STOP_ADVICE.get(stopped, 'Run again.')}"
        )


# -- report -----------------------------------------------------------------------------------
def step_jev_report(args) -> None:
    j = _cfg()
    v = R.cfg()["validation"]
    min_kappa = R.config.load("gates")["news"]["min_kappa"]
    answers = {
        a: {r["item_id"]: r for r in R.read_jsonl(JEV_DIR / f"answers_{a}.jsonl")} for a in jev.ARMS
    }
    items = {a: R.read_jsonl(JEV_DIR / f"items_{a}.jsonl") for a in jev.ARMS}
    readable_b = {x["item_id"] for x in _with_text("B")}
    fresh_text = {x["item_id"]: x for x in _with_text("C")}
    out = {}
    for city in _cities(args):
        tag = _tag(city)
        pool = [x for x in R._labeled(tag) if x["city"] == city]
        groups = validation.language_groups(pool, v["min_language_items"])
        lang_n = Counter(groups[x["lang"]] for x in pool)
        val = [x for x in items["A"] if x["city"] == city]
        by_lang = {}
        for lang in sorted({x["lang_group"] for x in val}):
            lp = [x for x in pool if groups[x["lang"]] == lang]
            g = jev.report_group(
                val_rows=[x for x in val if x["lang_group"] == lang],
                answers=answers,
                pool_category_counts=Counter(x["category"] for x in lp),
                pool_outlet_counts=Counter(x["outlet"] for x in lp),
                min_kappa=min_kappa,
                coders=v["roles"],
                seed=v["seed"],
            )
            g["pool_items"] = lang_n[lang]
            g["decides"] = lang_n[lang] >= v["min_language_items"]
            g["passes"] = jev.group_passes(g)
            by_lang[lang] = g
        fresh = [fresh_text.get(x["item_id"], x) for x in items["C"] if x["city"] == city]
        out[city] = {
            "validation_items": len(val),
            "full_text_readable": sum(x["item_id"] in readable_b for x in val),
            "by_language": by_lang,
            "fresh": jev.report_fresh(fresh, answers["C"]),
            "passes": jev.passes(by_lang),
        }
    versions = sorted({r["model_version"] for a in answers.values() for r in a.values()})
    report = {
        "method": "DECISIONS.md, News, 2026-12-12: Jev pilot",
        "model_versions": versions,
        "location_rule": j["location_rule"],
        "cities_passing": sorted(c for c, r in out.items() if r["passes"]),
        "pilot_passes": sum(r["passes"] for r in out.values()) >= 8,
        "cities": out,
    }
    REPORT.write_text(dumps(report), encoding="utf-8")
    print(f"wrote {REPORT}; {len(report['cities_passing'])} of {len(out)} cities pass")


STEPS = {
    "jev-select": step_jev_select,
    "jev-fetch": step_jev_fetch,
    "jev-estimate": step_jev_estimate,
    "jev-label": step_jev_label,
    "jev-report": step_jev_report,
}

__all__ = ["STEPS"]
