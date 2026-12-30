"""Study series fetched again from an open publisher (Thread 4, licenses follow-up).

Some study series came from a page whose reuse terms do not let this site show them. Where an
open publisher has the same figures, ``config/official/study_refetch.yml`` names it. ``fetch()``
stores the answers under ``inputs/official/study_refetch/``; ``rows()`` hands the study build the
refetched values in the study's own row shape. The series definition (name, unit, window, change
rule, breaks) stays the study's. Kinds:

- ``bls``: a BLS series through the BLS API.
- ``hkpf_figures``: a count from the Hong Kong Police Force's "Police in Figures / Crimes" JSON,
  found through its DATA.GOV.HK catalogue entry.
- ``hkdse``: a row of HKEAA's HKDSE results statistics table, one DATA.GOV.HK dataset a year.
- the kinds in ``study_live`` (live sources the monthly refresh asks, so a study series keeps
  extending after the study froze it).

``from`` (optional) keeps the study's own values before that period and takes the open copy's
from it on, for a series the study joined from an older file and the live file. A copy is
used only where it ``matches()`` the study's values (see ``comparison``).

A publisher can answer 200 with something that is not its file: an error page, nothing, half a
file, a table whose layout moved. ``fetch()`` keeps a new answer only if the series still
reads from it and still holds every period it held (``_not_kept``); otherwise the answers held
before are put back, the download counts as failed and SNAPSHOTS.json says why. So a build
always reads answers that read, and a series whose publisher stops sending its file keeps its
last good figures until the stale rule hides it.
"""

from __future__ import annotations

import csv
import io
import json
import math
import os
from functools import cache

from .. import config
from . import licenses, snapshot, study_live

ID = "study_refetch"


@cache
def cfg() -> dict:
    return config.load("official/study_refetch")


def _windows(first: int, last: int, width: int = 10) -> list[tuple[int, int]]:
    out, y = [], first
    while y <= last:
        out.append((y, min(y + width - 1, last)))
        y += width
    return out


def _resource(catalogue_key: str, suffix: str, files_at: str) -> str | None:
    """The URL of the catalogue entry's resource whose URL ends with ``suffix``. Only an
    address under ``files_at``, the publisher's own, is followed: the catalogue is an answer
    like any other, and what it lists is asked for by the monthly job."""
    if not snapshot.has(ID, catalogue_key):
        return None
    doc = json.loads(snapshot.read(ID, catalogue_key))
    if not doc.get("success"):
        return None
    for r in doc["result"]["resources"]:
        url = r["url"].replace("http://", "https://", 1)
        if url.endswith(suffix) and url.startswith(files_at):
            return url
    return None


def _prefix(series_id: str, spec: dict) -> str:
    """What the name of every answer stored for a series begins with."""
    kind = spec["kind"]
    if kind == "bls":
        return f"{series_id}_"
    if kind == "hkpf_figures":
        return spec["dataset"] + "."
    if kind == "hkdse":
        return spec["dataset"].split("{year}")[0]
    return f"{series_id}."


def fetch() -> int:
    """Download every series' answers. Returns how many downloads failed.

    A series' new answers are kept only if the series still reads from them (``_not_kept``).
    If not, the answers held before are put back and the download counts as failed. A series
    whose stored copy is not used (``_not_used``) is named and counted as well."""
    from .context import Ctx

    last = int(Ctx.load().as_of[:4])
    series = cfg()["series"]
    fails = 0
    done: set[str] = set()
    for series_id, spec in series.items():
        prefix = _prefix(series_id, spec)
        if prefix in done:  # two series read one file (the police figures): it is fetched once
            continue
        done.add(prefix)
        readers = [s for s, sp in series.items() if _prefix(s, sp) == prefix]
        held = {s: _held(s) for s in readers}
        before = _stored(prefix)
        why = None
        try:
            n = _download(series_id, spec, last)
            if n:
                # All of a series' answers or none: with the index page new and the file it
                # points to old, the series would carry today's retrieval date on old figures.
                why = "a download for this series failed, so none of its new answers is kept"
        except Exception as e:  # noqa: BLE001  (an index page that is not the page stops here)
            n, why = 1, f"the fetch stopped ({type(e).__name__}: {_one_line(e)})"
        for s in readers:
            why = why or _not_kept(s, held[s])
        if why:
            if _put_back(prefix, before, why):
                print(f"  FAILED {ID}/{series_id}: answer not kept: {why}")
            n = max(n, 1)
        fails += n
    _forget()
    # A copy that is stored but not used leaves its series on the study's values, which go
    # stale. That is the rule (see comparison), and it is said here so that it is not silent.
    for series_id in series:
        why = _not_used(series_id)
        if why:
            print(f"  FAILED {ID}/{series_id}: fetched but not used: {why}")
            fails += 1
    return fails


def _not_used(series_id: str) -> str | None:
    """Why a series' stored copy does not stand in for the study's values, or None when it
    does or nothing is stored for it."""
    from ..study import load

    try:
        if not values(series_id):
            return None
        c = comparison(series_id, load.series_rows(series_id))
    except Exception as e:  # noqa: BLE001  (stored answers that no longer read)
        return f"it does not read ({type(e).__name__}: {_one_line(e)})"
    if c["different"]:
        return (
            f"{_plural(len(c['different']), 'settled period differs', 'settled periods differ')} "
            f"from the study's (first {c['different'][0]}); the study's values stay"
        )
    if not c["settled"]:
        return "it shares no settled period with the study; the study's values stay"
    return None


def _download(series_id: str, spec: dict, last: int) -> int:
    c = cfg()
    kind = spec["kind"]
    fails = 0
    if kind == "bls":
        for y0, y1 in _windows(int(spec["first_year"]), last):
            body = {"seriesid": [spec["bls_series"]], "startyear": str(y0), "endyear": str(y1)}
            fails += not snapshot.fetch(
                ID,
                f"{series_id}_{y0}-{y1}.json",
                c["bls_api"],
                data=json.dumps(body).encode(),
                headers={"Content-Type": "application/json"},
                secret_json={"registrationkey": os.environ.get("BLS_API_KEY", "")},
                accept=bls_succeeded,
            )
    elif kind == "hkpf_figures":
        cat = f"{spec['dataset']}.catalogue.json"
        fails += not snapshot.fetch(ID, cat, c["ckan_api"] + spec["dataset"])
        url = _resource(cat, ".json", spec["files_at"])
        fails += url is None or not snapshot.fetch(ID, f"{spec['dataset']}.json", url)
    elif kind == "hkdse":
        for year in range(int(spec["first_year"]), last + 1):
            ds = spec["dataset"].format(year=year)
            cat = f"{ds}.catalogue.json"
            # A year not yet published has no catalogue entry (404), which is not a failure.
            answered = snapshot.fetch(ID, cat, c["ckan_api"] + ds)
            url = _resource(cat, spec["resource_suffix"], spec["files_at"])
            if url is not None:
                fails += not snapshot.fetch(ID, f"{ds}.{spec['resource_suffix']}", url)
            elif answered:  # an answer that is not a catalogue entry listing the file
                fails += 1
    elif kind in study_live.KINDS:
        fails += study_live.KINDS[kind]["fetch"](series_id, spec)
    else:
        raise ValueError(f"unknown refetch kind {kind}")
    return fails


def _forget() -> None:
    """Drop what was read from the stored answers, so the next read sees what is stored now."""
    for remembered in (snapshot.read, values, active):
        remembered.cache_clear()


def _held(series_id: str) -> dict[str, dict]:
    """The periods the stored answers hold ({} when none are stored, or they do not read)."""
    _forget()
    try:
        return values(series_id)
    except Exception:  # noqa: BLE001  (answers that do not read hold nothing worth keeping)
        return {}


def _stored(prefix: str) -> dict[str, tuple[dict, bytes | None]]:
    """Index entry and file bytes of every stored answer whose name begins with ``prefix``."""
    out = {}
    for key, entry in snapshot.index(ID).items():
        if key.startswith(prefix):
            path = snapshot.folder(ID) / f"{key}.gz"
            out[key] = (entry, path.read_bytes() if path.exists() else None)
    return out


def _one_line(e: BaseException) -> str:
    """An error as one short line. It can repeat words of a publisher's answer, and it ends up
    in a public file and in the refresh's log, so it is cut and its backticks are taken out."""
    return " ".join(str(e).split())[:160].replace("`", "'")


def _not_kept(series_id: str, held: dict[str, dict]) -> str | None:
    """Why the answers now stored for a series cannot stand in for the ones held before, or
    None when they can.

    They cannot when the series no longer reads from them (an error page, an empty answer, a
    changed layout), when they hold no figure, or when a period held before is gone: a file cut
    off halfway reads without error and matches the study on the half it has. A file the
    publisher keeps to its newest months (``rolling`` in the config) may drop periods older
    than its first one, and nothing else."""
    spec = cfg()["series"][series_id]
    _forget()
    try:
        new = values(series_id)
        keys(series_id)
        _links(series_id, spec)
    except Exception as e:  # noqa: BLE001  (whatever the reader trips on, it is not the file)
        return f"it does not read as the file ({type(e).__name__}: {_one_line(e)})"
    if not new:
        return "it holds no figure"
    if held and min(r["value"] for r in held.values()) > 0:
        # The jump screen compares ratios and passes over a pair with a zero in it.
        odd = sorted(p for p, r in new.items() if r["value"] <= 0)
        if odd:
            return f"it holds a figure of zero or less ({odd[0]}), which this series never has"
    lost = sorted(set(held) - set(new))
    if spec.get("rolling"):
        lost = [p for p in lost if p > min(new)]
    if lost:
        span = lost[0] if len(lost) == 1 else f"{lost[0]} to {lost[-1]}"
        return f"it no longer holds {len(lost)} period(s) the stored answer holds ({span})"
    return None


def _put_back(prefix: str, before: dict[str, tuple[dict, bytes | None]], why: str) -> int:
    """Undo a fetch: every answer whose name begins with ``prefix`` is again the one held
    before, with the date it was retrieved on, and the index notes why the new one was not
    kept. An answer that was not held before is removed, and only the note stays. Returns how
    many stored answers were put back or removed."""
    idx = snapshot.index(ID)
    noted = False
    undone = 0
    for key in [k for k in idx if k.startswith(prefix)]:
        now = idx[key]
        path = snapshot.folder(ID) / f"{key}.gz"
        note = {
            "url": now.get("url") or (now.get("last_failure") or {}).get("url"),
            "retrieved_utc": snapshot.now_utc(),
            "status": now.get("status"),
            "error": f"answer not kept: {why}",
        }
        if key not in before:
            path.unlink(missing_ok=True)
            # a download that itself failed already says why; a stored answer gets the note
            idx[key] = {"last_failure": note if "sha256" in now else now.get("last_failure", note)}
            noted = True
            undone += "sha256" in now
            continue
        was, body = before[key]
        if body is None:
            path.unlink(missing_ok=True)
        else:
            path.write_bytes(body)
        entry = {k: v for k, v in was.items() if k != "last_failure"}
        if now.get("sha256") != was.get("sha256"):
            entry["last_failure"] = note
            noted = True
            undone += 1
        elif now.get("last_failure") or was.get("last_failure"):
            entry["last_failure"] = now.get("last_failure") or was["last_failure"]
            # a download that failed in this fetch has just written its own reason
            noted = noted or now.get("last_failure") != was.get("last_failure")
        idx[key] = entry
    if not noted:  # nothing stored changed, yet the series reads differently: say so somewhere
        first = next((k for k in sorted(idx) if k.startswith(prefix)), None)
        if first is not None:
            idx[first] = {
                **idx[first],
                "last_failure": {
                    "url": idx[first].get("url"),
                    "retrieved_utc": snapshot.now_utc(),
                    "status": None,
                    "error": f"answer not kept: {why}",
                },
            }
    snapshot._write_index(ID, idx)
    _forget()
    return undone


def bls_succeeded(body: bytes) -> bool:
    """BLS answers 200 with REQUEST_NOT_PROCESSED when its daily limit is reached."""
    try:
        return json.loads(body).get("status") == "REQUEST_SUCCEEDED"
    except ValueError:
        return False


def keys(series_id: str) -> list[str]:
    spec = cfg()["series"][series_id]
    idx = snapshot.index(ID)
    if spec["kind"] == "bls":
        return sorted(k for k in idx if k.startswith(f"{series_id}_"))
    if spec["kind"] == "hkpf_figures":
        return sorted(k for k in idx if k.startswith(spec["dataset"]))
    if spec["kind"] in study_live.KINDS:
        return [k for k in study_live.KINDS[spec["kind"]]["keys"](series_id, spec) if k in idx]
    stem = spec["dataset"].split("{year}")[0]
    return sorted(k for k in idx if k.startswith(stem))


def _bls(series_id: str, spec: dict) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for key in keys(series_id):
        if not snapshot.has(ID, key):
            continue
        doc = json.loads(snapshot.read(ID, key))
        if doc.get("status") != "REQUEST_SUCCEEDED":
            raise ValueError(f"BLS answer {key} did not succeed: {doc.get('message')}")
        for s in doc["Results"]["series"]:
            for d in s["data"]:
                if not d["period"].startswith("M") or d["period"] == "M13":
                    continue
                if d["value"] in ("-", ""):
                    continue
                prov = any(f.get("code") == "P" for f in d.get("footnotes") or [] if f)
                month = f"{d['year']}-{d['period'][1:]}"
                out[month] = {"value": float(d["value"]), "provisional": prov}
    return out


def _hkpf(spec: dict) -> dict[str, dict]:
    key = f"{spec['dataset']}.json"
    if not snapshot.has(ID, key):
        return {}
    doc = json.loads(snapshot.read(ID, key).decode("utf-8-sig"))
    out = {}
    for year, items in doc.items():
        for item in items.values():
            if item.get("Sub-cat EN") == spec["sub_category"] and not item.get("Item EN"):
                out[year] = {"value": float(item["Count"].replace(" ", "")), "provisional": False}
    return out


def _hkdse(spec: dict) -> dict[str, dict]:
    out = {}
    stem = spec["dataset"].split("{year}")[0]
    for key in snapshot.index(ID):
        if not (key.startswith(stem) and key.endswith(spec["resource_suffix"])):
            continue
        if not snapshot.has(ID, key):
            continue
        year = key[len(stem) : len(stem) + 4]
        text = snapshot.read(ID, key).decode("utf-8-sig")
        for row in csv.DictReader(io.StringIO(text)):
            desc = (row.get("Description") or "").strip()
            if desc in spec["rows"] and (row.get("Type") or "").strip() == "Percentage":
                value = float(row[spec["column"]].strip().rstrip("%"))
                out[year] = {"value": value, "provisional": False}
                break
        else:
            raise ValueError(f"{key}: no {spec['rows']} percentage row")
    return out


@cache
def values(series_id: str) -> dict[str, dict]:
    """Period -> {value, provisional} from the stored answers, or {} when none are stored."""
    spec = cfg()["series"][series_id]
    kind = spec["kind"]
    got = (
        study_live.KINDS[kind]["values"](series_id, spec)
        if kind in study_live.KINDS
        else _bls(series_id, spec)
        if kind == "bls"
        else _hkpf(spec)
        if kind == "hkpf_figures"
        else _hkdse(spec)
    )
    # float() reads "NaN" and "inf" as numbers. A NaN is neither larger nor smaller than
    # anything, so it would pass for equal to the study's value in ``comparison``.
    odd = sorted(p for p, v in got.items() if not math.isfinite(v["value"]))
    if odd:
        raise ValueError(f"{series_id}: {len(odd)} figure(s) are not numbers (first: {odd[0]})")
    return dict(sorted(got.items()))


@cache
def active(series_id: str) -> bool:
    """The open copy is stored and matches the study where both hold a settled value."""
    if series_id not in cfg()["series"] or not values(series_id):
        return False
    from ..study import load

    return matches(series_id, load.series_rows(series_id))


def matches(series_id: str, study_rows: list[dict]) -> bool:
    """No settled period differs, and at least one settled period was there to compare. Where
    every period both hold is one the publisher may still revise (``revises_months``, or
    provisional in the study), nothing was checked, and any figures would pass."""
    c = comparison(series_id, study_rows)
    return bool(c["settled"]) and not c["different"]


def _end(template: dict, period: str) -> tuple[int, str]:
    """(month index the value is matched on, period end date), by the study's own rules."""
    from ..periods import month_end_date, month_index

    if template["frequency"] == "M":
        end = month_index(period)
        return end, month_end_date(end)
    if template["frequency"] == "Q":
        end = month_index(f"{period[:4]}-{int(period[-1]) * 3:02d}")
        return end, month_end_date(end)
    year_end = month_index(f"{period[:4]}-12")
    if template["category"] == "education":  # matched to the school year (study Appendix C)
        end = month_index(f"{period[:4]}-08")
        return end, month_end_date(end)
    return year_end, month_end_date(year_end)


def _study_shown(series_id: str) -> bool:
    """The study's own source for this series lets its values be republished."""
    rec = config.load("official/study_licenses")["series"].get(series_id) or {}
    lic, _ = licenses.block(rec.get("license"))
    return licenses.allows_republishing(lic)


def rows(series_id: str, study_rows: list[dict]) -> list[dict]:
    """The refetched values as study rows. Break flags are kept for periods the study flagged."""
    template = study_rows[0]
    flags = {r["period"]: (r["break_flag"], r["break_note"]) for r in study_rows}
    start = cfg()["series"][series_id].get("from")
    live = {p: v for p, v in values(series_id).items() if not (start and p < start)}
    # The study's own values where the open copy has none (before ``from``, and months a
    # rolling file such as the Met's last 24 months no longer holds), but only where the
    # study's own source lets them be shown. Where the copy replaced a source whose terms do
    # not (the Hong Kong police and HKEAA pages), the years the copy lacks stay out.
    out = [r for r in study_rows if r["period"] not in live] if _study_shown(series_id) else []
    for period, v in live.items():
        end, end_date = _end(template, period)
        flag, note = flags.get(period, (0, ""))
        out.append(
            {
                **template,
                "period": period,
                "period_end_date": end_date,
                "end": end,
                "value": v["value"],
                "break_flag": flag,
                "break_note": note,
                "provisional": int(v["provisional"]),
            }
        )
    return sorted(out, key=lambda r: (r["component"], r["end"]))


def comparison(series_id: str, study_rows: list[dict]) -> dict:
    """How the refetched values compare with the study's, period by period.

    Periods before ``from`` are the study's own and are not compared. A publisher that revises
    its newest figures (provisional death counts, amended crash reports) names how many of the
    study's newest periods it may still revise in ``revises_months``: a change there is a
    revision (``revised``), not a difference. So is a change to a period the study marked
    provisional. A publisher that amends old records one by one
    (police crash reports) names the largest share a settled value may move in ``tolerance``;
    a change within it is also a revision. Any other change is ``different``, and the copy is
    not used. ``settled`` counts the periods both hold that are outside ``revises_months`` and
    not provisional in the study."""
    spec = cfg()["series"][series_id]
    start = spec.get("from")
    new = {p: v for p, v in values(series_id).items() if not (start and p < start)}
    old = {r["period"]: r["value"] for r in study_rows if not (start and r["period"] < start)}
    both = sorted(set(new) & set(old))
    recent = (
        set(sorted(old)[-int(spec.get("revises_months", 0)) :])
        if spec.get("revises_months")
        else set()
    )
    # A period the study itself marked provisional is still the publisher's to revise.
    recent |= {
        r["period"]
        for r in study_rows
        if int(r.get("provisional") or 0) and not (start and r["period"] < start)
    }
    tol = float(spec.get("tolerance", 0))
    changed = [p for p in both if abs(new[p]["value"] - old[p]) > 1e-9]
    revised = [
        p for p in changed if p in recent or abs(new[p]["value"] - old[p]) <= tol * abs(old[p])
    ]
    differ = [p for p in changed if p not in revised]
    return {
        "compared": len(both),
        # periods both hold that the publisher is not expected to revise: the ones that can
        # show the copy is the study's measure
        "settled": len([p for p in both if p not in recent]),
        "equal": len(both) - len(changed),
        "revised": revised,
        "different": differ,
        "only_in_refetch": sorted(set(new) - set(old)),
        "only_in_study": sorted(set(old) - set(new)),
    }


def _links(series_id: str, spec: dict) -> list[str]:
    c = cfg()
    if spec["kind"] == "bls":
        sid = spec["bls_series"]
        return [f"https://data.bls.gov/timeseries/{sid}", c["bls_api"] + sid]
    if spec["kind"] == "hkpf_figures":
        ds = spec["dataset"]
        return [
            f"https://data.gov.hk/en-data/dataset/{ds}",
            _resource(f"{ds}.catalogue.json", ".json", spec["files_at"]),
        ]
    if spec["kind"] in study_live.KINDS:
        return study_live.KINDS[spec["kind"]]["links"](spec)
    years = sorted(values(series_id))
    ds = [spec["dataset"].format(year=y) for y in years]
    return [f"https://data.gov.hk/en-data/dataset/{d}" for d in ds]


def _plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def source(series_id: str, study_rows: list[dict]) -> dict:
    """License, attribution, publisher, links, note and revision record for a refetched series."""
    spec = cfg()["series"][series_id]
    lic, attribution = licenses.block(spec["license"])
    c = comparison(series_id, study_rows)
    first, last = snapshot.retrieved_dates(ID, keys(series_id))
    unit = "month" if study_rows[0]["frequency"] == "M" else "year"
    parts = [
        f"Refetched from an open copy. {c['equal']} of {_plural(c['compared'], unit, unit + 's')} "
        f"equal the study's values"
    ]
    if c["different"]:
        parts.append(f"{len(c['different'])} differ ({', '.join(c['different'][:6])})")
    if c.get("revised"):
        parts.append(
            f"{_plural(len(c['revised']), unit, unit + 's')} the publisher has since revised "
            f"({', '.join(c['revised'][:6])})"
        )
    if c["only_in_refetch"]:
        parts.append(f"{_plural(len(c['only_in_refetch']), unit, unit + 's')} added")
    if c["only_in_study"]:
        parts.append(
            f"{_plural(len(c['only_in_study']), unit, unit + 's')} the open copy lacks are left out"
        )
    return {
        "license": lic,
        "attribution": spec.get("attribution") or attribution,
        "publisher": spec["publisher"],
        "links": [x for x in _links(series_id, spec) if x],
        "retrieved_between": [first, last],
        "note": f"Fetched again from {spec['why']}.",
        "revision": {"retrieved_between": [first, last], "note": "; ".join(parts) + "."},
        "comparison": c,
    }
