"""Live sources for the study cities' series, so the monthly refresh extends them (Thread 4).

The study froze its series at its run (October 2026 for most). Without a live source each one
goes past its expected update and hides. ``config/official/study_refetch.yml`` names, for each
series that has one, an open publisher that the refresh can ask every month. This module holds
the kinds that read those publishers; ``study_refetch`` stores the answers and hands the study
build the values. The study's series definition (name, unit, window, change rule, breaks) is
kept, and its construction is followed: the same file, field, filter and arithmetic.

A live copy is used only where it matches the study's own values over the months both hold,
apart from the newest months a publisher revises (``revises_months``). Where it does not
match, the series keeps the study's values and hides when they go stale: a different measure
is never spliced on.

Kinds:

- ``socrata``: a query to an open-data portal that runs Socrata (NYC Open Data, data.ny.gov,
  data.cdc.gov). ``reader`` names the study's arithmetic for that file.
- ``ons_series``: an ONS time series from the time series generator (CSV), monthly rows.
  ``shift_months`` moves ONS's label (the Labour Force Survey labels a rolling three months by
  its middle month; the study dates it by the end month).
- ``ons_dataset``: the newest edition of an ONS dataset workbook, found through the dataset's
  own record; only the rows the build reads are stored (``area_code`` in ``sheet``).
- ``lds_latest``: the newest file of a London Datastore dataset whose address matches
  ``match``, found through the Datastore's dataset record; ``reader`` sums it as the study did.
"""

from __future__ import annotations

import calendar
import csv
import io
import json
import re
import urllib.parse

from . import snapshot

ID = "study_refetch"


# ------------------------------------------------------------------ socrata
def socrata_url(spec: dict, query: dict) -> str:
    return f"https://{spec['domain']}/resource/{query['dataset']}.json?" + urllib.parse.urlencode(
        query["params"]
    )


def socrata_fetch(series_id: str, spec: dict) -> int:
    fails = 0
    for i, q in enumerate(spec["queries"]):
        fails += not snapshot.fetch(ID, f"{series_id}.q{i}.json", socrata_url(spec, q), timeout=180)
    return fails


def socrata_keys(series_id: str, spec: dict) -> list[str]:
    return [f"{series_id}.q{i}.json" for i in range(len(spec["queries"]))]


def socrata_links(spec: dict) -> list[str]:
    ds = [q["dataset"] for q in spec["queries"]]
    return [f"https://{spec['domain']}/d/{d}" for d in ds] + [
        socrata_url(spec, q) for q in spec["queries"]
    ]


def _rows(series_id: str, i: int) -> list[dict] | None:
    key = f"{series_id}.q{i}.json"
    if not snapshot.has(ID, key):
        return None
    return json.loads(snapshot.read(ID, key))


def _retrieved_month(series_id: str, i: int) -> str:
    """The month the answer was fetched in: that month, and any later, is not complete."""
    return snapshot.index(ID)[f"{series_id}.q{i}.json"]["retrieved_utc"][:7]


def _days(month: str) -> int:
    return calendar.monthrange(int(month[:4]), int(month[5:7]))[1]


def _month_end(month: str) -> str:
    return f"{month}-{_days(month):02d}"


def _v(x: float) -> float:
    """The study stores values to six decimals."""
    return round(float(x), 6)


def read_dhs(series_id: str, spec: dict) -> dict[str, dict]:
    """DHS Daily Report: the mean of the daily shelter census in each month, used when more than
    half the month's days have a figure (the study's rule)."""
    rows = _rows(series_id, 0)
    if rows is None:
        return {}
    cut = _retrieved_month(series_id, 0)
    out = {}
    for r in rows:
        m = r["month"][:7]
        if m >= cut or float(r["n_days"]) <= 0.5 * _days(m):
            continue
        out[m] = {"value": _v(r["avg_individuals"]), "provisional": False}
    return out


def read_mta_otp(series_id: str, spec: dict) -> dict[str, dict]:
    """MTA subway terminal on-time performance: 100 times weekday on-time trips over weekday
    scheduled trips, summed over every line (day_type 1 is weekdays)."""
    rows = _rows(series_id, 0)
    if rows is None:
        return {}
    out = {}
    for r in rows:
        if r["day_type"] != "1":
            continue
        out[r["month"][:7]] = {
            "value": _v(100 * float(r["on_time_trips"]) / float(r["sched_trips"])),
            "provisional": False,
        }
    return out


def read_collisions(series_id: str, spec: dict) -> dict[str, dict]:
    """People injured plus people killed in police-reported crashes, by crash month. The month
    of the fetch is incomplete and left out; the two before it are provisional (the portal
    says reports are amended)."""
    rows = _rows(series_id, 0)
    if rows is None:
        return {}
    cut = _retrieved_month(series_id, 0)
    months = sorted(r["month"][:7] for r in rows if r["month"][:7] < cut)
    recent = set(months[-2:])
    out = {}
    for r in rows:
        m = r["month"][:7]
        if m >= cut:
            continue
        out[m] = {
            "value": _v(float(r["injured"]) + float(r["killed"])),
            "provisional": m in recent,
        }
    return out


def read_nypd_felony(series_id: str, spec: dict) -> dict[str, dict]:
    """Felony complaints by report month: the historic file through the end of its last year,
    then the current-year file (provisional) for months the historic file lacks."""
    hist, cur = _rows(series_id, 0), _rows(series_id, 1)
    if hist is None or cur is None:
        return {}
    out = {}
    for r in hist:
        if r.get("month") and r["month"][:7] >= spec.get("first", "0000"):
            out[r["month"][:7]] = {"value": _v(r["n"]), "provisional": False}
    for r in cur:
        m = r["month"][:7]
        if m not in out:
            out[m] = {"value": _v(r["n"]), "provisional": True}
    return out


def read_shootings(series_id: str, spec: dict) -> dict[str, dict]:
    """Distinct shooting incidents by occurrence month, from the 2006-present file; months of the
    current year are provisional."""
    rows = _rows(series_id, 0)
    if rows is None:
        return {}
    year = _retrieved_month(series_id, 0)[:4]
    return {
        r["month"][:7]: {"value": _v(r["incidents"]), "provisional": r["month"][:4] >= year}
        for r in rows
        if r.get("month")
    }


def read_cdc_deaths(series_id: str, spec: dict) -> dict[str, dict]:
    """CDC NCHS all-cause deaths for New York City, By Month rows, full months only. A month
    ending less than 180 days before the file's data date is provisional."""
    import datetime as dt

    rows = _rows(series_id, 0)
    if rows is None:
        return {}
    as_of = max(r["data_as_of"][:10] for r in rows)
    out = {}
    for r in rows:
        m = f"{int(r['year']):04d}-{int(r['month']):02d}"
        if r["end_date"][:10] != _month_end(m) or r.get("total_deaths") in (None, ""):
            continue
        lag = (dt.date.fromisoformat(as_of) - dt.date.fromisoformat(_month_end(m))).days
        out[m] = {"value": _v(r["total_deaths"]), "provisional": lag < 180}
    return out


def read_cdc_overdose(series_id: str, spec: dict) -> dict[str, dict]:
    """CDC VSRR drug overdose deaths, 12 months ending in each month, the reported count. Months
    CDC footnotes as underreported or less than 100% complete are provisional."""
    rows = _rows(series_id, 0)
    if rows is None:
        return {}
    num = {m: i for i, m in enumerate(calendar.month_name) if m}
    out = {}
    for r in rows:
        if r.get("indicator") != "Number of Drug Overdose Deaths" or r.get("data_value") in (
            None,
            "",
        ):
            continue
        m = f"{int(r['year']):04d}-{num[r['month']]:02d}"
        prov = (
            "Underreported" in (r.get("footnote") or "")
            or float(r.get("percent_complete") or 100) < 100
        )
        out[m] = {"value": _v(r["data_value"]), "provisional": prov}
    return out


READERS = {
    "dhs": read_dhs,
    "mta_otp": read_mta_otp,
    "collisions": read_collisions,
    "nypd_felony": read_nypd_felony,
    "shootings": read_shootings,
    "cdc_deaths": read_cdc_deaths,
    "cdc_overdose": read_cdc_overdose,
}


def socrata_values(series_id: str, spec: dict) -> dict[str, dict]:
    return READERS[spec["reader"]](series_id, spec)


# ------------------------------------------------------------------ ONS
ONS_GEN = "https://www.ons.gov.uk/generator?format=csv&uri="
MONTHS = {m.upper(): i for i, m in enumerate(calendar.month_abbr) if m}


def ons_fetch(series_id: str, spec: dict) -> int:
    return int(not snapshot.fetch(ID, f"{series_id}.csv", ONS_GEN + spec["uri"]))


def ons_keys(series_id: str, spec: dict) -> list[str]:
    return [f"{series_id}.csv"]


def ons_links(spec: dict) -> list[str]:
    return ["https://www.ons.gov.uk" + spec["uri"], ONS_GEN + spec["uri"]]


def _add_months(month: str, k: int) -> str:
    y, m = int(month[:4]), int(month[5:7]) - 1 + k
    return f"{y + m // 12:04d}-{m % 12 + 1:02d}"


def ons_values(series_id: str, spec: dict) -> dict[str, dict]:
    key = f"{series_id}.csv"
    if not snapshot.has(ID, key):
        return {}
    out = {}
    for row in csv.reader(io.StringIO(snapshot.read(ID, key).decode("utf-8-sig"))):
        if len(row) < 2 or not re.fullmatch(r"\d{4} [A-Z]{3}", row[0].strip()):
            continue
        k, v = row[0].strip(), row[1].strip()
        if v == "":
            continue
        month = _add_months(f"{k[:4]}-{MONTHS[k[5:]]:02d}", int(spec.get("shift_months", 0)))
        out[month] = {"value": _v(v), "provisional": False}
    return out


# ------------------------------------------------------------------ xlsx
def xlsx_rows(body: bytes, sheet: str) -> list[list]:
    """The cells of one sheet of an .xlsx workbook, row by row (strings, numbers or None),
    read with the standard library."""
    import zipfile
    from xml.etree import ElementTree as ET

    ns = {
        "m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
        "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    }
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", ns):
                shared.append("".join(t.text or "" for t in si.iter(f"{{{ns['m']}}}t")))
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        rid = next(
            x.get(f"{{{ns['r']}}}id") for x in wb.find("m:sheets", ns) if x.get("name") == sheet
        )
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        target = next(x.get("Target") for x in rels if x.get("Id") == rid)
        path = target.lstrip("/") if target.startswith("/") else "xl/" + target
        out = []
        for row in ET.fromstring(z.read(path)).iter(f"{{{ns['m']}}}row"):
            cells: dict[int, object] = {}
            for c in row.findall("m:c", ns):
                ref = re.match(r"([A-Z]+)", c.get("r")).group(1)
                col = 0
                for ch in ref:
                    col = col * 26 + ord(ch) - 64
                v = c.find("m:v", ns)
                if c.get("t") == "s" and v is not None:
                    val: object = shared[int(v.text)]
                elif c.get("t") == "inlineStr":
                    val = "".join(t.text or "" for t in c.iter(f"{{{ns['m']}}}t"))
                elif v is not None and v.text is not None:
                    try:
                        val = float(v.text)
                    except ValueError:
                        val = v.text
                else:
                    val = None
                cells[col - 1] = val
            out.append([cells.get(i) for i in range(max(cells) + 1)] if cells else [])
        return out


def excel_month(x) -> str:
    """An Excel date serial or an ISO date text as YYYY-MM."""
    import datetime as dt

    if isinstance(x, float):
        return (dt.date(1899, 12, 30) + dt.timedelta(days=int(x))).strftime("%Y-%m")
    return str(x)[:7]


# ------------------------------------------------------------------ ONS dataset workbooks
ONS = "https://www.ons.gov.uk"


def _ons_newest(series_id: str, spec: dict) -> str | None:
    key = f"{series_id}.editions.json"
    if not snapshot.has(ID, key):
        return None
    eds = json.loads(snapshot.read(ID, key)).get("datasets") or []
    return eds[0]["uri"] if eds else None


def ons_dataset_fetch(series_id: str, spec: dict) -> int:
    fails = int(
        not snapshot.fetch(ID, f"{series_id}.editions.json", ONS + spec["dataset"] + "/data")
    )
    uri = _ons_newest(series_id, spec)
    if uri is None:
        return fails + 1
    ok = snapshot.fetch(ID, f"{series_id}.edition.json", ONS + uri + "/data")
    if not ok:
        return fails + 1
    files = json.loads(snapshot.read(ID, f"{series_id}.edition.json")).get("downloads") or []
    if not files:
        return fails + 1

    def reduce(body: bytes) -> bytes:
        rows = xlsx_rows(body, spec["sheet"])
        head_i = next(i for i, r in enumerate(rows) if spec["area_column"] in r)
        head = rows[head_i]
        a, t, v = (head.index(spec[k]) for k in ("area_column", "time_column", "value_column"))
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(["month", "value"])
        for r in rows[head_i + 1 :]:
            if len(r) > max(a, t, v) and r[a] == spec["area_code"] and r[v] not in (None, ""):
                w.writerow([excel_month(r[t]), r[v]])
        return buf.getvalue().encode()

    url = f"{ONS}/file?uri={uri}/{files[0]['file']}"
    return fails + int(not snapshot.fetch(ID, f"{series_id}.csv", url, reduce=reduce, timeout=300))


def ons_dataset_keys(series_id: str, spec: dict) -> list[str]:
    return [f"{series_id}.editions.json", f"{series_id}.edition.json", f"{series_id}.csv"]


def ons_dataset_links(spec: dict) -> list[str]:
    return [ONS + spec["dataset"]]


def ons_dataset_values(series_id: str, spec: dict) -> dict[str, dict]:
    key = f"{series_id}.csv"
    if not snapshot.has(ID, key):
        return {}
    rd = csv.DictReader(io.StringIO(snapshot.read(ID, key).decode()))
    return {r["month"]: {"value": _v(r["value"]), "provisional": False} for r in rd}


# ------------------------------------------------------------------ London Datastore
LDS_API = "https://data.london.gov.uk/api/v2/dataset/"


def _lds_latest_url(series_id: str, spec: dict) -> str | None:
    key = f"{series_id}.dataset.json"
    if not snapshot.has(ID, key):
        return None
    res = json.loads(snapshot.read(ID, key))["resources"].values()
    hits = [r for r in res if spec["match"] in r["url"]]
    if not hits:
        return None
    return max(hits, key=lambda r: r.get("origin") or "")["url"]


def lds_fetch(series_id: str, spec: dict) -> int:
    fails = int(not snapshot.fetch(ID, f"{series_id}.dataset.json", LDS_API + spec["dataset"]))
    url = _lds_latest_url(series_id, spec)
    return fails + (url is None or not snapshot.fetch(ID, f"{series_id}.csv", url, timeout=180))


def lds_keys(series_id: str, spec: dict) -> list[str]:
    return [f"{series_id}.dataset.json", f"{series_id}.csv"]


def lds_links(spec: dict) -> list[str]:
    return [f"https://data.london.gov.uk/dataset/{spec['dataset']}"]


def read_mps_borough(series_id: str, spec: dict) -> dict[str, dict]:
    """Every offence row of the Met's borough-level file summed, month by month (columns
    named YYYYMM)."""
    key = f"{series_id}.csv"
    if not snapshot.has(ID, key):
        return {}
    rows = list(csv.reader(io.StringIO(snapshot.read(ID, key).decode("utf-8-sig"))))
    head = rows[0]
    cols = [i for i, c in enumerate(head) if re.fullmatch(r"\d{6}", c.strip())]
    out = {}
    for i in cols:
        m = f"{head[i][:4]}-{head[i][4:6]}"
        total = sum(float(r[i]) for r in rows[1:] if len(r) > i and r[i].strip() != "")
        out[m] = {"value": _v(total), "provisional": False}
    return out


LDS_READERS = {"mps_borough": read_mps_borough}


KINDS = {
    "ons_dataset": {
        "fetch": ons_dataset_fetch,
        "keys": ons_dataset_keys,
        "values": ons_dataset_values,
        "links": ons_dataset_links,
    },
    "ons_series": {
        "fetch": ons_fetch,
        "keys": ons_keys,
        "values": ons_values,
        "links": ons_links,
    },
    "lds_latest": {
        "fetch": lds_fetch,
        "keys": lds_keys,
        "values": lambda sid, spec: LDS_READERS[spec["reader"]](sid, spec),
        "links": lds_links,
    },
    "socrata": {
        "fetch": socrata_fetch,
        "keys": socrata_keys,
        "values": socrata_values,
        "links": socrata_links,
    },
}
