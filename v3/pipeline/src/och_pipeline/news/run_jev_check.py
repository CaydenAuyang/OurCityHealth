"""Steps that prepare one check of the tuned Jev against the model panel (DECISIONS.md, "One
check of the tuned Jev (2026-12-14)"; config/news_spec.yml ``jev_check``).

None of these steps calls a model or spends money. Asking Jev and the panel about the frozen
sample is a separate step that is not built yet and runs only on Cayden's word.

* ``jev-check-draw`` (free, needs the labeled pool from ``news sync``): the frozen line of
  draws for every deciding language group of the pilot cities. The line holds article
  addresses, so it stays in ``work/news/jev/check``; its hash and the counts go into
  ``docs/news/jev_check.json``. Once a hash is committed the step only rebuilds the same
  line and refuses any other.
* ``jev-check-fetch`` (free, meant for the Mac, which reads more pages than the cloud):
  fetches the articles the line needs, in order, honoring robots.txt, until every group has
  its articles or the line runs out. ``--again <group>`` (from the other machine) asks once
  more for the unread articles of a group whose line ran out; that second ask has its own
  file, so what the first ask found stays on record.
* ``jev-check-freeze`` (free): the sample (the first ``items_per_group`` different readable
  articles of each line), its hash, and what the fetch found on the way.
* ``jev-check-power`` (free): how often a labeler of a known quality would pass the category
  part of the line at 150 and 300 articles a group.
* ``jev-check-quote`` (free): what asking Jev and the panel about the frozen sample would
  cost, by company, at the batch and the standard price.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import statistics
from collections import Counter, defaultdict
from collections.abc import Mapping

from .. import config
from ..jsonio import dumps
from . import jev, tiebreak, validation
from . import jev_check as C
from . import jev_tune as T
from . import models as M
from . import panel as P
from . import reference as REF
from . import run as R
from . import run_jev as J
from . import run_jev_tune as TUNE
from . import run_panel as RP

CHECK_DIR = J.JEV_DIR / "check"
ORDER = "order.jsonl"
CANDIDATES = "candidates.jsonl"
PAGES = "pages.jsonl"
# The second ask of a group whose line ran out (DECISIONS.md, "Two lines ran out on the Mac").
PAGES_AGAIN = "pages_again.jsonl"
SAMPLE = "sample.jsonl"
FETCH_LOCK = "check_fetch.lock"
REPORT = R.DOCS / "jev_check.json"
PAGE = R.DOCS / "JEV_CHECK.md"
# A fetch run asks again for pages whose site rules could not be read. It stops after this
# many rounds whatever is still open; running the step again goes on from there.
MAX_ROUNDS = 8
_RAN_OUT = (
    "By the sample rule a short group is not filled from elsewhere. A line that ran out on "
    "one machine may be asked for once more from the other (`news jev-check-fetch --again "
    '<group>`; DECISIONS.md, "Two lines ran out on the Mac"). A group that is short after '
    "both asks is frozen without only when news_spec.yml jev_check.sample.set_aside names "
    "it, and that is a decision, not a step."
)
# What the tuned Jev reads about one article (``jev.state``).
INPUT_FIELDS = ("city", "outlet", "headline", "summary", "text")
_SKIPPED = {
    "robots": "robots_disallowed",
    "robots_unreachable": "robots_rules_unreadable",
    "robots_delay": "robots_delay_over_limit",
}
# What a site's robots.txt refuses is refused from every machine: never asked for again.
_REFUSED = "robots_disallowed"


def _spec() -> dict:
    return config.load("news_spec")


def _report() -> dict:
    return json.loads(REPORT.read_text(encoding="utf-8")) if REPORT.exists() else {}


def _write_report(rep: dict) -> None:
    REPORT.write_text(dumps(rep) + "\n", encoding="utf-8")
    PAGE.write_text(render(rep), encoding="utf-8")


def _now() -> str:
    return dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


# -- (1) the version under check -------------------------------------------------------------
def version_now() -> dict:
    """The version the config describes now: the tuned arm's option set and words, the
    questions as sent (with ``{city}`` for the city's name), the model, and the fingerprint
    of all of it."""
    from .models import role  # noqa: PLC0415

    spec, t = _spec()["jev_check"], TUNE._tcfg()
    arm = spec["version"]["arm"]
    words = TUNE.check_arms(t["arms"]).get(arm)
    if words is None:
        raise SystemExit(f"jev_check.version.arm {arm!r} is not an arm of jev_tuning")
    oset = TUNE.arm_sets(t)[arm]
    questions = tuned_questions("{city}", oset)
    r = role(t["role"])
    parts = C.version_parts(questions=questions, words=words, input_fields=INPUT_FIELDS, model=r)
    return {
        "arm": arm,
        "option_set": oset,
        "words": words,
        "role": t["role"],
        "model": r["model"],
        "fingerprint": C.fingerprint(parts),
        "parts": parts,
    }


def tuned_questions(city_name: str, option_set: str) -> dict:
    """The questions the tuned Jev is asked about an article of ``city_name``, with the
    option set ``option_set``: built the way the tuning's own run builds them."""
    t, j = TUNE._tcfg(), J._cfg()
    book = jev.codebook((R.PIPELINE / R.cfg()["validation"]["prompt"]).read_text("utf-8"))
    pilot = jev.questions(city_name, j["options"], j["tones"], book)
    return T.tuned_questions(pilot, TUNE.option_sets(t)[option_set], t["rules"], jev.DATA_RULE)


def panel_now() -> dict:
    """The reference as the config describes it now: the panel's prompt file, its models
    and efforts under the tie-break design, the trigger fields and how much of an article
    the panel reads."""
    from .models import role  # noqa: PLC0415

    spec = _spec()
    tb = tiebreak.check_design(spec)
    prompt = (R.PIPELINE / spec["jev_check"]["panel"]["prompt"]).read_bytes()
    readers = {**tb["always"], **tb["tie_breaker"]}
    parts = {
        "prompt_sha256": hashlib.sha256(prompt).hexdigest(),
        "models": {k: {"model": role(k)["model"], "effort": e} for k, e in readers.items()},
        "reads_all": sorted(tb["always"]),
        "tie_breaker": sorted(tb["tie_breaker"]),
        "trigger_fields": sorted(tb["trigger_fields"]),
        "audit": {k: tb["audit"][k] for k in ("rate", "min_reads_per_group", "seed")},
        "words": int(J._cfg()["full_text_words"]),
        "labels": "the codebook's 13, cut to the site's 11 before the majority",
    }
    return {"fingerprint": C.fingerprint(parts), "parts": parts}


def frozen_version() -> dict:
    """``version_now`` and ``panel_now``, after checking both against the fingerprints
    committed in news_spec.yml. A change to the tuned options, the rules, the tone or
    about-city wording, the words read, the model, the panel's prompt, its models or its
    efforts stops here: what would be checked is no longer the version that was frozen."""
    spec = _spec()["jev_check"]
    v, p = version_now(), panel_now()
    if v["fingerprint"] != spec["version"]["fingerprint"]:
        raise SystemExit(
            "the tuned Jev in the config is not the frozen version (news_spec.yml "
            f"jev_check.version.fingerprint): the config gives {v['fingerprint'][:16]}..., "
            f"frozen is {str(spec['version']['fingerprint'])[:16]}... Nothing done."
        )
    if p["fingerprint"] != spec["panel"]["fingerprint"]:
        raise SystemExit(
            "the panel in the config is not the frozen reference (news_spec.yml "
            f"jev_check.panel.fingerprint): the config gives {p['fingerprint'][:16]}..., "
            f"frozen is {str(spec['panel']['fingerprint'])[:16]}... Nothing done."
        )
    return {"jev": v, "panel": p}


def jev_item(item: Mapping, page: Mapping, words: int) -> dict:
    """A sampled article with what the tuned Jev reads about it: the page's title as the
    headline, the page's own summary line, and the first ``words`` words of its text. The
    same fields, cut the same way, as the tuning's run of this arm (``tune_items``)."""
    return {
        **item,
        "page_title": page["title"],
        "summary": page["summary"],
        "text": T.first_words(page.get("opening") or "", words),
        "page_source": page["source"],
    }


# -- (2) the sample ----------------------------------------------------------------------------
def pool_groups() -> dict[str, dict]:
    """group -> its city, language group and labeled pool, for every language group that
    decides one of the pilot cities (a language with at least ``min_language_items`` labeled
    items in the city, as everywhere in the news method)."""
    j, v = J._cfg(), R.cfg()["validation"]
    out: dict[str, dict] = {}
    for tag in sorted({J._tag(c) for c in j["cities"]}):
        names = [c for c in j["cities"] if J._tag(c) == tag]
        by_city: dict[str, list] = defaultdict(list)
        for it in R._labeled(tag, names):
            if it["city"] in names:
                by_city[it["city"]].append(it)
        for city in names:
            pool = by_city.get(city) or []
            groups = validation.language_groups(pool, v["min_language_items"])
            by_lang: dict[str, list] = defaultdict(list)
            for it in pool:
                g = groups[it["lang"]]
                if g != validation.OTHER_LANGUAGE:
                    by_lang[g].append(it)
            for lang, items in sorted(by_lang.items()):
                out[C.group_key(city, lang)] = {"city": city, "lang_group": lang, "items": items}
    return dict(sorted(out.items()))


def used_before(arms) -> set[str]:
    """Every item an earlier Jev run or coder was given: the pilot's arms named in
    ``jev_check.sample.exclude_arms``. The tuning read arm B, which holds the same items as
    arm A; the trial's 20 items are among them."""
    out: set[str] = set()
    for a in arms:
        path = J.JEV_DIR / f"items_{a}.jsonl"
        if not path.exists():
            raise SystemExit(
                f"work/news/jev/items_{a}.jsonl is missing: run `news sync` first, so the "
                "items already used can be left out. Nothing drawn."
            )
        out |= {r["item_id"] for r in R.read_jsonl(path)}
    return out


def _rule_now() -> dict:
    """The sample rule news_spec.yml gives now, as the draw step writes it into the report."""
    s = _spec()["jev_check"]["sample"]
    return {
        "seed": s["seed"],
        "items_per_group": int(s["items_per_group"]),
        "draws_per_group": int(s["draws_per_group"]),
        "exclude_arms": list(s["exclude_arms"]),
    }


def _same_check(rep: Mapping) -> None:
    """Stop when the report's line was drawn for another version, or under another sample
    rule, than the config gives now (break pass, 2026-12-14). ``frozen_version`` compares the
    config with news_spec.yml only: a version changed in both would go on with the old
    line, and the report would name the old version beside the new sample. The same for the
    number of articles a group, which the freeze reads from the config."""
    v, now = rep.get("version") or {}, _version_block()
    for side in ("jev", "panel"):
        if (v.get(side) or {}).get("fingerprint") != now[side]["fingerprint"]:
            raise SystemExit(
                "the line in jev_check.json was drawn for another version of "
                f"{'the tuned Jev' if side == 'jev' else 'the panel'} than the config gives "
                "now. A changed version needs a new check with its own sample "
                '(DECISIONS.md, "The version under check, frozen"). Nothing done.'
            )
    s, rule = rep.get("sample") or {}, _rule_now()
    differ = [k for k in rule if s.get(k) != rule[k]]
    if differ:
        raise SystemExit(
            "news_spec.yml jev_check.sample no longer gives the rule the line was drawn "
            f"under: {', '.join(differ)} differ from jev_check.json. The sample rule is "
            "frozen with the line. Nothing done."
        )


def deciding_groups() -> dict[str, list[str]]:
    """city -> the language groups that decide it, from the frozen line. The verdict is read
    against this list (``jev_check.check_passes``)."""
    groups = (_report().get("sample") or {}).get("groups")
    if not groups:
        raise SystemExit("no frozen line yet: run `news jev-check-draw` first")
    out: dict[str, list[str]] = defaultdict(list)
    for g, v in sorted(groups.items()):
        out[v["city"]].append(g)
    return dict(sorted(out.items()))


def _lines() -> dict[str, list[dict]]:
    """The frozen lines from the work folder, checked against the committed hash."""
    rep = _report()
    want = (rep.get("sample") or {}).get("order_sha256")
    if not want:
        raise SystemExit("no frozen line yet: run `news jev-check-draw` first")
    _same_check(rep)
    path = CHECK_DIR / ORDER
    rows = R.read_jsonl(path)
    if not rows:
        raise SystemExit(
            "work/news/jev/check/order.jsonl is missing: run `news sync`, or `news "
            "jev-check-draw` where the labeled pool is"
        )
    got = C.order_hash(rows)
    if got != want:
        raise SystemExit(
            f"the line in work/news/jev/check is not the frozen one (its hash is "
            f"{got[:16]}..., frozen is {want[:16]}...). Nothing done."
        )
    out: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        out[r["group"]].append(r)
    for g in out:
        out[g].sort(key=lambda r: r["t"])
    return dict(sorted(out.items()))


def _candidates(lines: Mapping[str, list[dict]]) -> dict[str, dict]:
    """article -> its candidate row (address, date, labeler's label), for every article of
    the frozen lines. The file is not under the line's hash, so it is checked against the
    line here: every article has a row, and the row names the group, month and outlet the
    line drew it from. A file from another draw, or one that lost rows, stops the step."""
    cands = {r["item_id"]: r for r in R.read_jsonl(CHECK_DIR / CANDIDATES)}
    for g, line in lines.items():
        for r in line:
            i = r["item_id"]
            if i is None:
                continue
            c = cands.get(i)
            if c is None or (c.get("group"), str(c.get("month")), str(c.get("outlet"))) != (
                g,
                str(r["month"]),
                str(r["outlet"]),
            ):
                raise SystemExit(
                    "work/news/jev/check/candidates.jsonl is not the frozen line's: an "
                    "article of the line has no row there, or a row that names another "
                    "group, month or outlet. Run `news sync`, or `news jev-check-draw` where "
                    "the labeled pool is. Nothing done."
                )
    return cands


def frozen_sample() -> dict:
    """The frozen sample with the text that was frozen: ``sample`` (the rows of
    sample.jsonl), ``cands`` and ``pages`` (article -> its candidate row and its page).

    Stops when sample.jsonl is not the frozen one, or when a sampled article's page no longer
    hashes to the text hash frozen with it: a page fetched again, or files from another run.
    Jev and the panel must read the frozen text, so the step that asks them takes its
    articles from here and from nowhere else."""
    rep = _report()
    frozen = rep.get("frozen")
    if not frozen:
        raise SystemExit("no frozen sample yet: run `news jev-check-freeze` first")
    _same_check(rep)
    if _set_aside_now() != sorted(frozen.get("set_aside") or {}):
        raise SystemExit(
            "news_spec.yml jev_check.sample.set_aside no longer names the groups the frozen "
            "sample left out. Which groups are sampled is frozen with the sample. Nothing done."
        )
    sample = R.read_jsonl(CHECK_DIR / SAMPLE)
    if C.sample_hash(sample) != frozen["sample_sha256"]:
        raise SystemExit(
            "work/news/jev/check/sample.jsonl is not the frozen sample: run `news sync`, then "
            "`news jev-check-freeze`. Nothing written."
        )
    cands = {r["item_id"]: r for r in R.read_jsonl(CHECK_DIR / CANDIDATES)}
    pages = _pages()
    for r in sample:
        p = pages.get(r["item_id"])
        if (
            p is None
            or r["item_id"] not in cands
            or C.text_hash(p.get("title"), p.get("summary"), p.get("opening")) != r["text_sha256"]
        ):
            raise SystemExit(
                "a page in work/news/jev/check is not the frozen text of its article (it was "
                "fetched again, or the files are from another run): run `news sync`. Nothing "
                "written."
            )
    ids = [r["item_id"] for r in sample]
    return {
        "frozen": frozen,
        "sample": sample,
        "cands": {i: cands[i] for i in ids},
        "pages": {i: pages[i] for i in ids},
    }


def step_jev_check_draw(args) -> None:
    frozen_version()
    s = _spec()["jev_check"]["sample"]
    before = _report()
    if (before.get("sample") or {}).get("order_sha256"):
        _same_check(before)
    groups = pool_groups()
    if not groups:
        raise SystemExit("no labeled pool for the pilot cities: run `news sync` first")
    used = used_before(s["exclude_arms"])
    rows, cands, summary = [], {}, {}
    for g, grp in groups.items():
        items = grp["items"]
        eligible = {it["item_id"] for it in items} - used
        line = C.draw_order(
            items, eligible, seed=s["seed"], group=g, draws=int(s["draws_per_group"])
        )
        rows += line
        by_id = {it["item_id"]: it for it in items}
        cells = {(it["month"], it["outlet"]) for it in items}
        open_cells = {(it["month"], it["outlet"]) for it in items if it["item_id"] in eligible}
        for r in line:
            i = r["item_id"]
            if i is not None and i not in cands:
                it = by_id[i]
                cands[i] = {
                    **{
                        k: it[k]
                        for k in (
                            "item_id",
                            "city",
                            "city_name",
                            "outlet",
                            "outlet_name",
                            "month",
                            "pdate",
                            "url",
                            "lang",
                            "category",
                        )
                    },
                    "group": g,
                    "lang_group": grp["lang_group"],
                }
        drawn = [r["item_id"] for r in line if r["item_id"] is not None]
        summary[g] = {
            "city": grp["city"],
            "lang_group": grp["lang_group"],
            "pool_items": len(items),
            "used_before": len(items) - len(eligible),
            "eligible_items": len(eligible),
            "outlets": len({it["outlet"] for it in items}),
            "months": len({it["month"] for it in items}),
            "outlet_months": len(cells),
            "outlet_months_with_no_eligible_item": len(cells - open_cells),
            "plain_sample_effective_share": round(C.plain_effective_share(items, eligible), 4),
            "void_draws_in_line": len(line) - len(drawn),
            "different_articles_in_line": len(set(drawn)),
            # The site-weighted mix of the labeler's own labels over the line, for the
            # power figures. Known before any answer.
            "label_mix": {
                k: round(v, 6)
                for k, v in C.mix((T.cut(by_id[i]["category"]), 1.0) for i in drawn).items()
            },
        }
    digest = C.order_hash(rows)
    rep = _report()
    old = (rep.get("sample") or {}).get("order_sha256")
    if old and old != digest:
        raise SystemExit(
            f"a line is already frozen (hash {old[:16]}...) and the pool files here give "
            f"another ({digest[:16]}...): the labels, panels or item files differ from the "
            "ones it was drawn from. Nothing written."
        )
    J._write_jsonl(CHECK_DIR / ORDER, rows)
    J._write_jsonl(CHECK_DIR / CANDIDATES, [cands[i] for i in sorted(cands)])
    if not old:
        rep["version"] = _version_block()
        rep["sample"] = {
            "seed": s["seed"],
            "items_per_group": int(s["items_per_group"]),
            "draws_per_group": int(s["draws_per_group"]),
            "exclude_arms": list(s["exclude_arms"]),
            "order_sha256": digest,
            "drawn_utc": _now(),
            "groups": summary,
        }
        _write_report(rep)
    print(dumps({"groups": len(groups), "order_sha256": digest, "frozen_before": bool(old)}))


def _version_block() -> dict:
    f = frozen_version()
    v, p = f["jev"], f["panel"]
    return {
        "jev": {k: v[k] for k in ("arm", "option_set", "words", "role", "model", "fingerprint")},
        "jev_reads": list(INPUT_FIELDS),
        "panel": {"fingerprint": p["fingerprint"], **p["parts"]},
    }


def _row_state(page: Mapping) -> str:
    """``READABLE`` or why the page is not."""
    from .fetch import readable  # noqa: PLC0415

    return C.READABLE if readable(page) else _SKIPPED.get(page.get("skipped"), "not_readable")


def _rows_of(name: str) -> dict[str, dict]:
    """article -> its row in one of the two page files (none when the file is not there)."""
    path = CHECK_DIR / name
    return {p["item_id"]: p for p in J._rows(path)} if path.exists() else {}


def _pages() -> dict[str, dict]:
    """article -> the page row that counts: the first ask's when that page could be read,
    otherwise the second ask's when there is one. A second ask can therefore add a readable
    page and never take one away or swap its text."""
    out = _rows_of(PAGES)
    for i, p in _rows_of(PAGES_AGAIN).items():
        if i not in out or _row_state(out[i]) != C.READABLE:
            out[i] = p
    return out


def _state(pages: Mapping[str, Mapping] | None = None) -> dict[str, str]:
    """article -> ``READABLE`` or why it is not, for every article with a page row (the
    rows that count, unless ``pages`` gives others)."""
    return {i: _row_state(p) for i, p in (_pages() if pages is None else pages).items()}


def _ran_out(res: Mapping, need: int) -> bool:
    """True when a line cannot give ``need`` readable articles even if every article it has
    not been asked for yet could be read (``res``: ``jev_check.take``)."""
    return not res["complete"] and len(res["hits"]) + len(res["waiting"]) < need


def asked_again() -> dict[str, dict]:
    """group -> what its first ask found, for every group asked for a second time."""
    return dict((_report().get("sample") or {}).get("asked_again") or {})


def _set_aside_now() -> list[str]:
    """The groups news_spec.yml leaves out of the sample (``jev_check.sample.set_aside``).
    A list of group names, each once (break pass, 2026-12-14: a group named twice was frozen
    as set aside once, and the two lists never matched again)."""
    names = _spec()["jev_check"]["sample"].get("set_aside") or []
    if not isinstance(names, list) or any(not isinstance(g, str) for g in names):
        raise SystemExit(
            "news_spec.yml jev_check.sample.set_aside must be a list of group names "
            "(city|language). Nothing done."
        )
    twice = sorted(g for g, n in Counter(names).items() if n > 1)
    if twice:
        raise SystemExit(
            f"news_spec.yml jev_check.sample.set_aside names {twice[0]} twice. Nothing done."
        )
    return sorted(names)


def set_aside_groups() -> list[str]:
    """The deciding groups the frozen sample leaves out because their pages could not be
    read on either ask. Their cities cannot pass (``jev_check.check_passes``)."""
    return sorted((_report().get("frozen") or {}).get("set_aside") or {})


def _first_ask(line: list[dict], state: Mapping[str, str]) -> dict:
    ids = list(dict.fromkeys(r["item_id"] for r in line if r["item_id"] is not None))
    by = Counter(state.get(i, "no_page_row") for i in ids)
    return {
        "articles_in_line": len(ids),
        "asked_for": len(ids) - by["no_page_row"],
        "readable": by[C.READABLE],
        "not_readable_by_reason": {k: v for k, v in sorted(by.items()) if k != C.READABLE},
    }


def _ask_again(groups: list[str], lines: Mapping[str, list[dict]], need: int) -> None:
    """Record that ``groups`` are asked for a second time. Only a group whose line ran out
    on the first ask, and only while nothing is frozen. Saying it twice changes nothing: the
    first ask's file is never written by a second ask, so the record comes out the same."""
    rep = _report()
    if rep.get("frozen"):
        raise SystemExit(
            "a sample is already frozen: no group can be asked for again. Nothing done."
        )
    first = _state(_rows_of(PAGES))
    again = dict((rep.get("sample") or {}).get("asked_again") or {})
    for g in groups:
        if g not in lines:
            raise SystemExit(f"{g!r} is not a group of the frozen line. Nothing done.")
        res = C.take(lines[g], first, need=need)
        if not _ran_out(res, need):
            raise SystemExit(
                f"{g}: its line has not run out on the first ask ({len(res['hits'])} of "
                f"{need} readable, {len(res['waiting'])} not asked for yet). Only a group "
                'whose line ran out is asked for again (DECISIONS.md, "Two lines ran out '
                'on the Mac"). Nothing done.'
            )
        again[g] = {"first_ask": _first_ask(lines[g], first)}
    rep["sample"]["asked_again"] = dict(sorted(again.items()))
    _write_report(rep)


def step_jev_check_fetch(args) -> None:
    from .fetch import fetch_all  # noqa: PLC0415
    from .robots import UNREADABLE, Robots  # noqa: PLC0415

    frozen_version()
    s, j = _spec()["jev_check"]["sample"], J._cfg()
    lines = _lines()
    cands = _candidates(lines)
    need, share = int(s["items_per_group"]), float(s["assumed_readable"])
    total = 0
    with J._one_run(FETCH_LOCK, "jev-check-fetch", "Nothing was fetched."):
        named = list(getattr(args, "again", None) or [])
        if named:
            _ask_again(named, lines, need)
        again = set(asked_again())
        # The first ask's rows for a group asked a second time are that ask's record. No
        # later run takes one out of the first file or asks for its article into that file
        # (break pass, 2026-12-14: a run that also had pages to fetch for another group
        # handed the first file to the fetcher, which rewrote those rows from this machine).
        record = frozenset(
            r["item_id"] for g in again for r in lines[g] if r["item_id"] is not None
        )
        for _ in range(MAX_ROUNDS):
            rows = {PAGES: _rows_of(PAGES), PAGES_AGAIN: _rows_of(PAGES_AGAIN)}
            state = _state()
            # In a group asked for a second time, an article the first ask could not read
            # counts as not asked for yet until the second ask has a row for it.
            second = {
                i: st
                for i, st in state.items()
                if st in (C.READABLE, _REFUSED) or i in rows[PAGES_AGAIN]
            }
            queues: dict[str, list[str]] = {PAGES: [], PAGES_AGAIN: []}
            seen: set[str] = set()
            for g, line in lines.items():
                name, known = (PAGES_AGAIN, second) if g in again else (PAGES, state)
                for i in C.to_fetch(line, known, need=need, assumed_readable=share):
                    if i not in seen:
                        seen.add(i)
                        queues[name].append(i)
            if not seen:
                break
            n = 0
            for name, ids in queues.items():
                if not ids:
                    continue
                # ``fetch_all`` takes every row whose site's rules could not be read out of
                # its file and asks again only for what it is handed. So those articles are
                # handed back too: left out, they would lose their row, read as not asked
                # for yet, and a line whose site never answers would never settle.
                kept = record if name == PAGES else frozenset()
                held = [
                    i
                    for i, p in rows[name].items()
                    if p.get("skipped") == UNREADABLE
                    and i not in seen
                    and i in cands
                    and i not in kept
                ]
                n += int(
                    fetch_all(
                        [
                            {"item_id": i, "url": cands[i]["url"], "pdate": cands[i]["pdate"]}
                            for i in [*ids, *held]
                        ],
                        CHECK_DIR / name,
                        workers=args.workers,
                        words=int(j["full_text_words"]),
                        robots=Robots(max_delay=float(j["max_crawl_delay_seconds"])),
                        keep=kept,
                    )
                    or 0
                )
            total += n
            if not n:
                break
    state = _state()
    status = {}
    for g, line in lines.items():
        res = C.take(line, state, need=need)
        status[g] = {
            "articles": len(res["hits"]),
            "complete": res["complete"],
            "draws_used": res["draws_used"],
            "waiting": len(res["waiting"]),
            "short": res["short"],
        }
    print(dumps({"fetched_this_run": total, "groups": status}))
    left = [g for g, v in status.items() if v["waiting"]]
    out = [g for g, v in status.items() if not v["complete"] and not v["waiting"]]
    if left:
        print(f"not settled yet: {', '.join(left)}; run the step again")
    if out:
        print(
            "the line ran out before the group had its articles: "
            + ", ".join(f"{g} ({status[g]['articles']} of {need})" for g in out)
            + ". Fetching again changes nothing there. "
            + _RAN_OUT
        )
    if not left and not out:
        print("every group has its articles: run `news jev-check-freeze`")


def step_jev_check_freeze(args) -> None:
    f = frozen_version()
    spec = _spec()
    s = spec["jev_check"]["sample"]
    need = int(s["items_per_group"])
    lines = _lines()
    cands = _candidates(lines)
    pages = _pages()
    state = _state(pages)
    again, first = asked_again(), _state(_rows_of(PAGES))
    aside_names = _set_aside_now()
    stray = [g for g in aside_names if g not in lines]
    if stray:
        raise SystemExit(
            f"news_spec.yml sets aside {stray[0]!r}, which is not a group of the frozen line. "
            "Nothing frozen."
        )
    # The second ask's file may hold a page only where the rule allows a second ask: for an
    # article of a group asked twice, and never for one a site's robots.txt refused on the
    # first ask. The fetch keeps to both; a file from another run, or one changed by hand,
    # would otherwise go into a sample here (break pass, 2026-12-14).
    group_of = {r["item_id"]: g for g, line in lines.items() for r in line if r["item_id"]}
    for i in _rows_of(PAGES_AGAIN):
        g = group_of.get(i)
        if g is None:
            continue  # not an article of any line: it cannot be sampled
        if g not in again:
            raise SystemExit(
                f"pages_again.jsonl holds a page for an article of {g}, which was not asked "
                "for a second time. Only a group whose line ran out is (DECISIONS.md, "
                '"Two lines ran out on the Mac"). Nothing frozen.'
            )
        if first.get(i) == _REFUSED:
            raise SystemExit(
                f"pages_again.jsonl holds a page for an article of {g} that its site's "
                "robots.txt refused on the first ask. Such a page is not asked for again. "
                "Nothing frozen."
            )
    words = f["jev"]["words"]
    rows, groups, open_, waits, aside = [], {}, [], False, {}
    for g, line in lines.items():
        res = C.take(line, state, need=need)
        if g in aside_names:
            # Only a group that both asks left short, with every article of its line asked
            # for: setting a group aside is never a way round a fetch that is not finished.
            if g not in again or not _ran_out(res, need) or res["waiting"]:
                raise SystemExit(
                    f"news_spec.yml sets aside {g}, but its line has not run out on both "
                    f"asks ({len(res['hits'])} of {need} readable, {len(res['waiting'])} not "
                    f"asked for yet, asked twice: {'yes' if g in again else 'no'}). Nothing "
                    "frozen."
                )
            aside[g] = {
                "different_articles_in_line": len(
                    {r["item_id"] for r in line if r["item_id"] is not None}
                ),
                "readable_articles": len(res["hits"]),
                "unreadable_articles": res["unreadable_articles"],
                "unreadable_draws": res["unreadable_draws"],
                "void_draws": res["void_draws"],
            }
            continue
        if not res["complete"]:
            waits = waits or bool(res["waiting"])
            open_.append(
                f"{g} ({len(res['hits'])} of {need}; {len(res['waiting'])} not asked for yet"
                + (", the line ran out" if res["short"] and not res["waiting"] else "")
                + ")"
            )
            continue
        used = [r for r in line if r["t"] < res["draws_used"] and r["item_id"] is not None]
        drawn_mix = C.mix((T.cut(cands[r["item_id"]]["category"]), 1.0) for r in used)
        read_mix = C.mix((T.cut(cands[i]["category"]), float(h)) for i, h in res["hits"].items())
        shift = REF.mix_shift(drawn_mix, read_mix, spec["checks"]["unreadable_shift"])
        src = Counter(pages[i]["source"] for i in res["hits"])
        jev_words, panel_words = [], []
        for i, h in sorted(res["hits"].items()):
            p, c = pages[i], cands[i]
            jev_words.append(_units(T.first_words(p.get("opening") or "", words)))
            panel_words.append(_units(p.get("opening") or ""))
            rows.append(
                {
                    "group": g,
                    "item_id": i,
                    "hits": int(h),
                    "first_draw": res["first_draw"][i],
                    "city": c["city"],
                    "lang_group": c["lang_group"],
                    "outlet": c["outlet"],
                    "month": c["month"],
                    "page_source": p["source"],
                    "text_sha256": C.text_hash(p["title"], p["summary"], p["opening"]),
                }
            )
        groups[g] = {
            "articles": len(res["hits"]),
            "draws_used": res["draws_used"],
            "void_draws": res["void_draws"],
            "unreadable_draws": res["unreadable_draws"],
            "unreadable_articles": res["unreadable_articles"],
            "readable_draws": res["readable_draws"],
            "repeat_draws": res["repeat_draws"],
            "kish_n": round(res["kish_n"], 1),
            "read_live": src.get("live", 0),
            "read_from_archive": src.get("archive", 0),
            # Sampled articles whose page the first ask could not read and the second did.
            "read_on_second_ask": sum(1 for i in res["hits"] if first.get(i) != C.READABLE),
            "outlets_in_sample": len({cands[i]["outlet"] for i in res["hits"]}),
            "mean_words_jev_reads": round(sum(jev_words) / len(jev_words), 1),
            "mean_words_panel_reads": round(sum(panel_words) / len(panel_words), 1),
            # Report only (spec F): the labeler's label mix over every article drawn against
            # the mix over the readable ones.
            "unreadable_shift": {
                "tvd": None if shift["tvd"] is None else round(shift["tvd"], 4),
                "largest_move": None if shift["max_move"] is None else round(shift["max_move"], 4),
                "label": shift["issue"],
                "within_lines": shift["passes"],
            },
        }
    if open_:
        raise SystemExit(
            "not frozen: "
            + "; ".join(open_)
            + ". "
            + ("Run `news jev-check-fetch` until every group is settled." if waits else _RAN_OUT)
        )
    digest = C.sample_hash(rows)
    rep = _report()
    old = (rep.get("frozen") or {}).get("sample_sha256")
    if old and old != digest:
        raise SystemExit(
            f"a sample is already frozen (hash {old[:16]}...) and the pages here give another "
            f"({digest[:16]}...): a page was fetched again or the files differ. Nothing written."
        )
    J._write_jsonl(CHECK_DIR / SAMPLE, rows)
    if not old:
        rep["frozen"] = {
            "sample_sha256": digest,
            "frozen_utc": _now(),
            "articles": len(rows),
            "draws": sum(r["hits"] for r in rows),
            "groups": groups,
            "set_aside": aside,
        }
        _write_report(rep)
    elif sorted(rep["frozen"].get("set_aside") or {}) != sorted(aside):
        raise SystemExit(
            "a sample is already frozen with other groups set aside than news_spec.yml "
            "names now. Nothing written."
        )
    print(dumps({"articles": len(rows), "sample_sha256": digest, "frozen_before": bool(old)}))


def _units(text: str) -> float:
    from .fetch import units  # noqa: PLC0415

    return units(text)


# -- (4) what the line can show ----------------------------------------------------------------
def _power_rows(spec: Mapping, mixes: Mapping, cities: Mapping) -> list[dict]:
    pw = spec["jev_check"]["power"]
    rows = []
    for n in pw["items_per_group"]:
        for k in pw["kappas"]:
            r = C.power(
                mixes,
                cities,
                kappa=float(k),
                items=int(n),
                rule=spec["checks"]["category"],
                min_cities=int(spec["jev_check"]["pass"]["min_cities"]),
                sims=int(pw["sims"]),
                seed=str(pw["seed"]),
            )
            gp = sorted(r["group_passes"].values())
            rows.append(
                {
                    "items_per_group": int(n),
                    "true_kappa": float(k),
                    "check_passes": round(r["check_passes"], 3),
                    "mean_cities_passing": round(r["mean_cities_passing"], 2),
                    "group_passes_lowest": round(gp[0], 3),
                    "group_passes_median": round(statistics.median(gp), 3),
                    "mean_issues_judged_per_group": round(
                        sum(r["mean_issues_judged"].values()) / len(r["mean_issues_judged"]), 2
                    ),
                }
            )
    return rows


def step_jev_check_power(args) -> None:
    spec = _spec()
    pw = spec["jev_check"]["power"]
    rep = _report()
    groups = (rep.get("sample") or {}).get("groups")
    if not groups:
        raise SystemExit("no frozen line yet: run `news jev-check-draw` first")
    mixes = {g: v["label_mix"] for g, v in groups.items()}
    cities = deciding_groups()
    rows = _power_rows(spec, mixes, cities)
    block = {"sims": int(pw["sims"]), "seed": pw["seed"], "rows": rows}
    aside = set_aside_groups()
    if aside:
        # A city with a group set aside cannot pass, so the same line asks more of the rest:
        # the same simulated samples, with that city never counted.
        cannot = sorted(c for c, gs in cities.items() if set(gs) & set(aside))
        left = {c: ([] if c in cannot else gs) for c, gs in cities.items()}
        block["with_groups_set_aside"] = {
            "groups": aside,
            "cities_that_cannot_pass": cannot,
            "cities_left": len(cities) - len(cannot),
            "min_cities": int(spec["jev_check"]["pass"]["min_cities"]),
            "rows": [
                {
                    k: r[k]
                    for k in (
                        "items_per_group",
                        "true_kappa",
                        "check_passes",
                        "mean_cities_passing",
                    )
                }
                for r in _power_rows(spec, mixes, left)
            ],
        }
    rep["power"] = block
    _write_report(rep)
    print(dumps(block))


# -- (5) the quote ---------------------------------------------------------------------------
def _jev_bytes(model: str, item: Mapping, option_set: str) -> int:
    """The bytes of the request the tuned Jev would be sent about one article: the size the
    client itself counts a request at when a reply carries no token count."""
    body = {
        "model": model,
        "state": jev.state(item, text_field="text"),
        "questions": tuned_questions(item["city_name"], option_set),
    }
    return len(json.dumps(body).encode("utf-8"))


def trial_rows(system: str, always: Mapping, breaker: Mapping, fields) -> tuple[list[dict], int]:
    """The panel trial as the quote reads it: one row for each trial item every model of the
    design answered at the design's effort, with the bytes it was sent, each model's token
    counts, and whether the two models that read everything differed on it. Also how many
    trial items had to be left out."""
    items = RP._rows(RP.ITEMS)
    plan = {**always, **breaker}
    got: dict[tuple, dict] = {}
    for r in RP._rows(RP.ANSWERS):
        if plan.get(r["role"]) == r["effort"]:
            got[(r["role"], r["item_id"])] = r
    first, second = list(always)
    trig = tiebreak.triggered(
        {it["item_id"]: got.get((first, it["item_id"])) for it in items},
        {it["item_id"]: got.get((second, it["item_id"])) for it in items},
        fields,
        P.CHOICES,
        items=[it["item_id"] for it in items],
    )
    rows, left = [], 0
    for it in items:
        answers = {r: got.get((r, it["item_id"])) for r in plan}
        if not all(answers.values()):
            left += 1
            continue
        rows.append(
            {
                "bytes": len(system.encode("utf-8")) + len(P.user_message(it).encode("utf-8")),
                "triggered": it["item_id"] in trig,
                "tokens": {
                    r: (int(a["input_tokens"]), int(a["output_tokens"])) for r, a in answers.items()
                },
            }
        )
    return rows, left


def step_jev_check_quote(args) -> None:
    f = frozen_version()
    spec = _spec()
    q = spec["jev_check"]["quote"]
    got = frozen_sample()
    rep = _report()
    frozen, sample, cands, pages = got["frozen"], got["sample"], got["cands"], got["pages"]
    system = RP.PROMPT.read_text("utf-8")
    tb = tiebreak.check_design(spec)
    always, breaker = dict(tb["always"]), dict(tb["tie_breaker"])
    (third,) = breaker
    cfgs = {r: M.role(r) for r in (*always, third)}
    # The panel: bytes each sampled article would send, by group.
    groups: dict[str, list[int]] = defaultdict(list)
    for r in sample:
        c, p = cands[r["item_id"]], pages[r["item_id"]]
        user = P.user_message(
            {
                "city_name": c["city_name"],
                "outlet_name": c.get("outlet_name") or c["outlet"],
                "headline": p.get("title") or "",
                "text": p.get("opening") or "",
            }
        )
        groups[r["group"]].append(len(system.encode("utf-8")) + len(user.encode("utf-8")))
    trial, left = trial_rows(system, always, breaker, tb["trigger_fields"])
    if not trial:
        raise SystemExit(
            "no item of the panel trial has an answer from every model at the design's "
            "effort in work/news/panel, so there is nothing to price the panel from: run "
            "`news sync` first. Nothing written."
        )

    def cost(role: str, tin: float, tout: float, batch: bool) -> float:
        # With the cache setting working no input token is billed as a cache write.
        return M.cost_usd(cfgs[role], tin, tout, batch=batch, cache_write_tokens=0)

    panel = C.panel_quote(
        trial,
        groups,
        always=list(always),
        third=third,
        cost=cost,
        differ=[float(d) for d in q["differ"]],
        rate=float(tb["audit"]["rate"]),
        min_reads=int(tb["audit"]["min_reads_per_group"]),
        level=float(q["upper_level"]),
        draws=int(q["bootstrap_draws"]),
        seed=str(q["seed"]),
    )
    # A role that prices cache writes: what its share becomes if the setting does not take
    # effect and every input token is billed as one (as the trial's were).
    cache = {}
    for role in always:
        if (cfgs[role].get("price_per_mtok") or {}).get("cache_write") is None:
            continue
        r = next(iter(panel.values()))[role]
        for kind, batch in (("standard_usd", False), ("batch_usd", True)):
            cache.setdefault(role, {})[kind] = M.cost_usd(
                cfgs[role],
                r["input_tokens"],
                r["output_tokens"],
                batch=batch,
                cache_write_tokens=None,
            )
    # Jev: the bytes of each request, at the tokens a byte the tuning's own run was billed.
    v, jcfg = f["jev"], M.role(f["jev"]["role"])
    words = v["words"]
    sent = 0
    for r in sample:
        item = jev_item(cands[r["item_id"]], pages[r["item_id"]], words)
        sent += _jev_bytes(jcfg["model"], item, v["option_set"])
    billed = {
        a["item_id"]: int(a["input_tokens"])
        for a in J._rows(TUNE.TUNE_DIR / f"answers_{v['arm']}.jsonl")
        if a.get("input_tokens")
    }
    tuned_bytes = tuned_tokens = 0
    for it in TUNE.tune_items(v["arm"]):
        if it["item_id"] in billed:
            tuned_bytes += _jev_bytes(jcfg["model"], it, v["option_set"])
            tuned_tokens += billed[it["item_id"]]
    if not tuned_tokens:
        raise SystemExit(
            f"no stored answers of the tuning's arm {v['arm']} to price Jev from: run `news "
            "sync` first. Nothing written."
        )
    price = float(jcfg["price_per_mtok"]["input"])
    tokens = sent * tuned_tokens / tuned_bytes

    def money(x: float) -> float:
        return round(x, 2)

    block = {
        "built_utc": _now(),
        "sample_sha256": frozen["sample_sha256"],
        "articles": len(sample),
        "groups": len(groups),
        "trial": {
            "items": len(trial),
            "left_out": left,
            "triggered": sum(1 for r in trial if r["triggered"]),
            "mean_bytes_sent": round(sum(r["bytes"] for r in trial) / len(trial), 1),
        },
        "sample_mean_bytes_sent": round(sum(sum(b) for b in groups.values()) / len(sample), 1),
        "models": {
            r: {"model": cfgs[r]["model"], "effort": {**always, **breaker}[r]}
            for r in (*always, third)
        },
        "reads_all": list(always),
        "tie_breaker": third,
        "upper_level": float(q["upper_level"]),
        "panel": {
            d: {
                role: {
                    "requests": int(x["requests"]),
                    "input_tokens": int(round(x["input_tokens"])),
                    "output_tokens": int(round(x["output_tokens"])),
                    **{k: money(x[k]) for k in x if k.endswith("usd") or k.endswith("upper")},
                }
                if role not in ("total", "stage_one")
                else {k: money(val) for k, val in x.items()}
                for role, x in by.items()
            }
            for d, by in panel.items()
        },
        "if_cache_writes_are_billed": {
            r: {k: money(x) for k, x in kinds.items()} for r, kinds in cache.items()
        },
        "jev": {
            "role": v["role"],
            "model": jcfg["model"],
            "requests": len(sample),
            "bytes_sent": sent,
            "tokens_per_byte_in_tuning": round(tuned_tokens / tuned_bytes, 4),
            "tuning_answers_measured": len(billed),
            "input_tokens": int(round(tokens)),
            "usd": round(tokens / 1e6 * price, 4),
            "usd_if_every_byte_were_a_token": round(sent / 1e6 * price, 4),
        },
    }
    rep["quote"] = block
    _write_report(rep)
    print(dumps(block))


# -- the page ----------------------------------------------------------------------------------
def _pct(x) -> str:
    return "n/a" if x is None else f"{100 * float(x):.0f}%"


def _cell(text) -> str:
    """``text`` as one Markdown table cell. A group is named ``city|language``, and a bar
    written as it is ends the cell: every figure of the row then sits one column to the right
    of its heading and the last one is dropped (break pass, 2026-12-14)."""
    return str(text).replace("\\", "\\\\").replace("|", "\\|")


def render(rep: Mapping) -> str:
    """``JEV_CHECK.md`` from ``jev_check.json``: every number on the page is in the file."""
    out = [
        "# One check of the tuned Jev: what is frozen",
        "",
        "Written by `news jev-check-*` from `jev_check.json`. The rules are in "
        '`v3/docs/DECISIONS.md`, "One check of the tuned Jev (2026-12-14)", and '
        "`v3/pipeline/config/news_spec.yml` `jev_check`. No model was asked anything to make "
        "this page, and no article text or address is in it.",
        "",
    ]
    v = rep.get("version")
    if v:
        j, p = v["jev"], v["panel"]
        models = ", ".join(f"{m['model']} at {m['effort']}" for m in p["models"].values())
        out += [
            "## The version under check",
            "",
            f"- Jev: tuning arm {j['arm']} (option set {j['option_set']}), model `{j['model']}`. "
            f"It reads: {', '.join(v['jev_reads'])}, with the text cut at {j['words']} words.",
            f"- Fingerprint of the questions, the input rule and the model: `{j['fingerprint']}`.",
            f"- Reference: the panel ({models}) reading up to {p['words']} words with the "
            f"trial's prompt (sha256 `{p['prompt_sha256']}`), under the tie-break design. "
            f"Fingerprint: `{p['fingerprint']}`.",
            "",
        ]
    s = rep.get("sample")
    if s:
        out += [
            "## The line of draws",
            "",
            f"Seed `{s['seed']}`, {s['draws_per_group']} draws a group, drawn "
            f"{s['drawn_utc']}. Hash of the whole line: `{s['order_sha256']}`. Items of the "
            f"pilot's arms {', '.join(s['exclude_arms'])} are left out.",
            "",
            "| Group | Pool | Used before | Outlets | Outlet-months | With none left | "
            "Void draws |",
            "| :-- | --: | --: | --: | --: | --: | --: |",
        ]
        for g, x in s["groups"].items():
            out.append(
                f"| {_cell(g)} | {x['pool_items']} | {x['used_before']} | {x['outlets']} | "
                f"{x['outlet_months']} | {x['outlet_months_with_no_eligible_item']} | "
                f"{x['void_draws_in_line']} |"
            )
        out.append("")
        if s.get("asked_again"):
            out += [
                "A line that ran out on the first ask was asked for once more from the other "
                "machine (the second ask covers the articles the first could not read). What "
                "the first ask found:",
                "",
                "| Group | Different articles in the line | Asked for | Readable |",
                "| :-- | --: | --: | --: |",
            ]
            for g, x in s["asked_again"].items():
                a = x["first_ask"]
                out.append(
                    f"| {_cell(g)} | {a['articles_in_line']} | {a['asked_for']} | {a['readable']} |"
                )
            out.append("")
    f = rep.get("frozen")
    if f:
        out += [
            "## The frozen sample",
            "",
            f"{f['articles']} articles ({f['draws']} draws), frozen {f['frozen_utc']}. Hash: "
            f"`{f['sample_sha256']}`.",
            "",
            "| Group | Articles | Draws used | Void | Unreadable | Repeats | Effective | "
            "Live | Archive | Mix shift |",
            "| :-- | --: | --: | --: | --: | --: | --: | --: | --: | --: |",
        ]
        for g, x in f["groups"].items():
            unread = sum(x["unreadable_draws"].values())
            sh = x["unreadable_shift"]["tvd"]
            out.append(
                f"| {_cell(g)} | {x['articles']} | {x['draws_used']} | {x['void_draws']} | "
                f"{unread} | "
                f"{x['repeat_draws']} | {x['kish_n']} | {x['read_live']} | "
                f"{x['read_from_archive']} | {'n/a' if sh is None else f'{sh:.3f}'} |"
            )
        out.append("")
        twice = {
            g: x["read_on_second_ask"]
            for g, x in f["groups"].items()
            if x.get("read_on_second_ask")
        }
        if twice:
            out += [
                "Read on the second ask: "
                + "; ".join(f"{g}, {n} of its articles" for g, n in twice.items())
                + ".",
                "",
            ]
        for g, x in (f.get("set_aside") or {}).items():
            out += [
                f"**Set aside: {g}.** Its line ran out on both asks: "
                f"{x['readable_articles']} of {x['different_articles_in_line']} different "
                "articles could be read. It is not in the sample. The pass line asks for "
                "every deciding group, so its city cannot pass; the city's other groups are "
                "run and reported.",
                "",
            ]
    pw = rep.get("power")
    if pw:
        out += [
            "## What the category line can show",
            "",
            f"Simulated, {pw['sims']} samples a row: a labeler whose true kappa is the same on "
            "every label, against each group's own label mix. About-city and the panel's own "
            "agreement are taken as passed, so real chances are lower.",
            "",
            "| Articles a group | True kappa | Check passes | Cities passing (mean) | "
            "A group passes (lowest) | A group passes (median) |",
            "| --: | --: | --: | --: | --: | --: |",
        ]
        for r in pw["rows"]:
            out.append(
                f"| {r['items_per_group']} | {r['true_kappa']:.2f} | {_pct(r['check_passes'])} | "
                f"{r['mean_cities_passing']:.1f} | {_pct(r['group_passes_lowest'])} | "
                f"{_pct(r['group_passes_median'])} |"
            )
        out.append("")
        wa = pw.get("with_groups_set_aside")
        if wa:
            out += [
                f"With {', '.join(wa['groups'])} set aside, "
                f"{', '.join(wa['cities_that_cannot_pass'])} cannot pass, so the check passes "
                f"only when {wa['min_cities']} of the other {wa['cities_left']} cities do. The "
                "same simulated samples, read that way:",
                "",
                "| Articles a group | True kappa | Check passes | Cities passing (mean) |",
                "| --: | --: | --: | --: |",
            ]
            for r in wa["rows"]:
                out.append(
                    f"| {r['items_per_group']} | {r['true_kappa']:.2f} | "
                    f"{_pct(r['check_passes'])} | {r['mean_cities_passing']:.1f} |"
                )
            out.append("")
    q = rep.get("quote")
    if q:
        out += render_quote(q)
    return "\n".join(out).rstrip() + "\n"


def render_quote(q: Mapping) -> list[str]:
    """The quote section. List prices; no balance of any account is in the file."""
    m, t, j = q["models"], q["trial"], q["jev"]
    shares = list(q["panel"])
    always, third = q["reads_all"], q["tie_breaker"]
    out = [
        "## What the check would cost",
        "",
        f"Nothing was spent to make this. {q['articles']} articles in {q['groups']} groups "
        f"(sample `{q['sample_sha256'][:16]}...`). "
        + " and ".join(f"`{m[r]['model']}` at {m[r]['effort']}" for r in always)
        + f" read every article; `{m[third]['model']}` at {m[third]['effort']} reads the "
        "articles where those two differ and the audit. Token counts are the trial's "
        f"({t['items']} articles, {t['triggered']} of them a disagreement), scaled to what "
        f"each sampled article would send (mean {q['sample_mean_bytes_sent']:,.0f} bytes "
        f"against the trial's {t['mean_bytes_sent']:,.0f}). How often the two will differ is "
        "not known before the run, so each share is priced. The second figure in a cell is "
        f"the {_pct(q['upper_level'])} bound from resampling the trial's articles.",
        "",
    ]
    for kind, title in (("batch_usd", "Batch price"), ("standard_usd", "Standard price")):
        out += [
            f"### {title}",
            "",
            "| Model | " + " | ".join(f"Differ on {_pct(d)}" for d in shares) + " |",
            "| :-- | " + " | ".join("--:" for _ in shares) + " |",
        ]
        for role in (*always, third):
            cells = []
            for d in shares:
                x = q["panel"][d][role]
                cells.append(
                    f"${x[kind]:,.2f} (${x[kind + '_upper']:,.2f}), {x['requests']:,} reads"
                )
            out.append(f"| `{m[role]['model']}` | " + " | ".join(cells) + " |")
        out.append(
            f"| `{j['model']}` (no batch price) | "
            + " | ".join(f"${j['usd']:,.2f}" for _ in shares)
            + " |"
        )
        out.append(
            "| **Total** | "
            + " | ".join(
                f"**${q['panel'][d]['total'][kind] + j['usd']:,.2f}** "
                f"(${q['panel'][d]['total'][kind + '_upper'] + j['usd']:,.2f})"
                for d in shares
            )
            + " |"
        )
        out.append("")
    if all("stage_one" in q["panel"][d] for d in shares):
        one = q["panel"][shares[0]]["stage_one"]
        out += [
            "### In two stages",
            "",
            'The run is in two stages with a stop rule (DECISIONS.md, "A two-stage run with a '
            'stop rule"). Stage 1 is '
            + ", ".join(f"`{m[r]['model']}`" for r in always)
            + f" and `{j['model']}` on every article, and costs the same whatever they answer. "
            f"Stage 2 is `{m[third]['model']}` on the disagreements and the audit, and runs "
            "only if enough cities can still pass. A stop costs Stage 1 alone. Going on costs "
            "both, which is the total above: in a single run too, the tie-breaker reads only "
            "what the first two leave open, and the audit.",
            "",
            "| | " + " | ".join(f"Differ on {_pct(d)}" for d in shares) + " |",
            "| :-- | " + " | ".join("--:" for _ in shares) + " |",
        ]
        for kind, title in (("batch_usd", "batch price"), ("standard_usd", "standard price")):
            up = kind + "_upper"
            out += [
                f"| Stage 1, {title} | "
                + " | ".join(
                    f"${one[kind] + j['usd']:,.2f} (${one[up] + j['usd']:,.2f})" for _ in shares
                )
                + " |",
                f"| Stage 2, {title} | "
                + " | ".join(
                    f"${q['panel'][d][third][kind]:,.2f} (${q['panel'][d][third][up]:,.2f})"
                    for d in shares
                )
                + " |",
                f"| **Both, {title}** | "
                + " | ".join(
                    f"**${q['panel'][d]['total'][kind] + j['usd']:,.2f}** "
                    f"(${q['panel'][d]['total'][up] + j['usd']:,.2f})"
                    for d in shares
                )
                + " |",
            ]
        out.append("")
    for role, kinds in q["if_cache_writes_are_billed"].items():
        base = q["panel"][shares[0]][role]
        out.append(
            f"- `{m[role]['model']}`: the figures assume the request's cache setting works, so "
            "no input is billed as a cache write. If it does not take effect its share is "
            f"${kinds['batch_usd']:,.2f} at the batch price (not ${base['batch_usd']:,.2f}) "
            f"and ${kinds['standard_usd']:,.2f} at the standard price (not "
            f"${base['standard_usd']:,.2f})."
        )
    out += [
        f"- `{j['model']}`: {j['requests']:,} requests, about {j['input_tokens']:,} input "
        f"tokens at the tokens per byte its tuning run was billed "
        f"({j['tuning_answers_measured']:,} answers); at most "
        f"${j['usd_if_every_byte_were_a_token']:,.2f} if every byte were a token.",
        "- Not in the figures: a request that fails and is sent again, and pages fetched "
        "(free). The trial had no failed request.",
        "",
    ]
    return out


STEPS = {
    "jev-check-draw": step_jev_check_draw,
    "jev-check-fetch": step_jev_check_fetch,
    "jev-check-freeze": step_jev_check_freeze,
    "jev-check-power": step_jev_check_power,
    "jev-check-quote": step_jev_check_quote,
}
