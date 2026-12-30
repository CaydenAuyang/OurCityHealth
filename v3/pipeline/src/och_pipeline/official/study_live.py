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
- ``fred``: a FRED series as CSV (``fredgraph.csv``), the address the study itself read. FRED
  keeps the BLS CPI's old area code (A101) in its ids; the BLS API no longer answers to them.
- ``govuk_ta``: MHCLG's detailed local authority homelessness workbooks, one per quarter, listed
  on the GOV.UK live tables page (a revised edition preferred); the London row of table TA1.
- ``csd``: a Hong Kong Census and Statistics Department table through its open API; only the
  records matching ``filters`` are stored (a table can be 20 MB). ``ex_housing`` rebuilds the
  study's Composite CPI excluding the Housing section from the all-items and Housing indices.
- ``chp_notifiable``: the Centre for Health Protection's yearly pages of notifiable infectious
  disease counts by month, found from its index page; the Total row.
- ``hko_vhot``: the Hong Kong Observatory's table of very hot days (JSON with an HTML table);
  the Annual Total of complete years, checked against the months as the study did.
- ``td_csv``: a Transport Department monthly digest CSV; ``fields`` are added per month, and a
  month whose indicator carries # is provisional.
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


# ------------------------------------------------------------------ ods
def ods_rows(body: bytes):
    """(sheet, row values) of an .ods workbook, streamed, with the standard library."""
    import zipfile
    from xml.etree import ElementTree as ET

    t = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
    o = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"
    x = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
    sheet = None
    with zipfile.ZipFile(io.BytesIO(body)) as z, z.open("content.xml") as f:
        for ev, el in ET.iterparse(f, events=("start", "end")):
            if el.tag == t + "table":
                if ev == "start":
                    sheet = el.get(t + "name")
                else:
                    el.clear()
                continue
            if el.tag != t + "table-row" or ev != "end":
                continue
            row: list[str] = []
            for c in el:
                if c.tag not in (t + "table-cell", t + "covered-table-cell"):
                    continue
                rep = int(c.get(t + "number-columns-repeated", "1"))
                v = c.get(o + "value")
                if v is None:
                    v = "".join("".join(p.itertext()) for p in c.iter(x + "p"))
                if rep > 200 and v == "":
                    rep = 1
                row.extend([v] * rep)
            while row and row[-1] == "":
                row.pop()
            yield sheet, row
            el.clear()


# ------------------------------------------------------------------ GOV.UK homelessness tables
GOVUK_TA_PAGE = (
    "https://www.gov.uk/api/content/government/statistical-data-sets/live-tables-on-homelessness"
)
QUARTER_OF = {
    "January to March": 1,
    "April to June": 2,
    "July to September": 3,
    "October to December": 4,
}


def ta_quarter_files(page: bytes) -> dict[str, str]:
    """quarter -> workbook address, as the study picked them: a revised edition preferred,
    accessible copies skipped."""
    body = json.loads(page)["details"]["body"]
    out: dict[str, tuple[str, bool]] = {}
    pat = r'<a[^>]+href="(https://assets\.publishing\.service\.gov\.uk/[^"]+)"[^>]*>(.*?)</a>'
    for url, title in re.findall(pat, body, flags=re.S):
        title = " ".join(re.sub(r"<[^>]+>", " ", title).split())
        m = re.match(
            r"Detailed local authority level tables: (January to March|April to June|"
            r"July to September|October to December) (\d{4})(.*)$",
            title,
        )
        if not m or "ccessible" in title:
            continue
        q = f"{m.group(2)}-Q{QUARTER_OF[m.group(1)]}"
        revised = "revised" in m.group(3).lower()
        if q not in out or (revised and not out[q][1]):
            out[q] = (url, revised)
    return {q: u for q, (u, _r) in sorted(out.items())}


def ta1_totals(body: bytes, url: str) -> tuple[float, float]:
    """(England, London) households in temporary accommodation at the quarter's end, from
    table TA1: the first column whose header names households in temporary accommodation."""
    if url.lower().endswith(".xlsx"):
        import zipfile
        from xml.etree import ElementTree as ET

        with zipfile.ZipFile(io.BytesIO(body)) as z:
            wb = ET.fromstring(z.read("xl/workbook.xml"))
        m = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
        name = next(
            e.get("name")
            for e in wb.iter(m + "sheet")
            if re.fullmatch(r"TA1_?", e.get("name").strip(), re.I)
        )
        rows = (
            (name, ["" if c is None else str(c).strip() for c in r]) for r in xlsx_rows(body, name)
        )
    else:
        rows = ((sh, [str(c).strip() for c in r]) for sh, r in ods_rows(body))
    col, eng, seen = None, None, []
    for sheet, row in rows:
        if not re.fullmatch(r"TA1_?", (sheet or "").strip(), re.I):
            continue
        if eng is None:
            seen.append(row)
        if len(row) > 1 and row[0] == "E92000001" and row[1].upper() == "ENGLAND":
            for hdr in reversed(seen[:-1]):
                for k, c in enumerate(hdr):
                    if re.search(r"households in (TA|temporary accommodation)", c, re.I) and (
                        "per" not in c.lower()
                    ):
                        col = k
                        break
                if col is not None:
                    break
            if col is None:
                raise ValueError("no temporary accommodation total column in table TA1")
            eng = float(row[col])
        elif eng is not None and len(row) > 1 and row[0] == "E12000007" and row[1] == "London":
            return eng, float(row[col])
    raise ValueError("no England or London row in table TA1")


def govuk_ta_fetch(series_id: str, spec: dict) -> int:
    page_key = f"{series_id}.page.json"
    if not snapshot.fetch(ID, page_key, GOVUK_TA_PAGE):
        return 1
    fails = 0
    for q, url in ta_quarter_files(snapshot.read(ID, page_key)).items():
        if q < spec["from"]:
            continue

        def reduce(body: bytes, url: str = url) -> bytes:
            eng, lon = ta1_totals(body, url)
            return f"england,london\n{eng!r},{lon!r}\n".encode()

        fails += not snapshot.fetch(ID, f"{series_id}.{q}.csv", url, reduce=reduce, timeout=300)
    return fails


def _ta_quarters(series_id: str, spec: dict) -> list[str]:
    page_key = f"{series_id}.page.json"
    if not snapshot.has(ID, page_key):
        return []
    files = ta_quarter_files(snapshot.read(ID, page_key))
    return [q for q in files if q >= spec["from"]]


def govuk_ta_keys(series_id: str, spec: dict) -> list[str]:
    return [f"{series_id}.page.json"] + [
        f"{series_id}.{q}.csv" for q in _ta_quarters(series_id, spec)
    ]


def govuk_ta_links(spec: dict) -> list[str]:
    return ["https://www.gov.uk/government/statistical-data-sets/live-tables-on-homelessness"]


def govuk_ta_values(series_id: str, spec: dict) -> dict[str, dict]:
    out = {}
    for q in _ta_quarters(series_id, spec):
        key = f"{series_id}.{q}.csv"
        if not snapshot.has(ID, key):
            continue
        row = next(csv.DictReader(io.StringIO(snapshot.read(ID, key).decode())))
        out[q] = {"value": _v(row["london"]), "provisional": False}
    return out


# ------------------------------------------------------------------ Hong Kong C&SD
CSD = "https://www.censtatd.gov.hk/api/get.php?id={table}&lang=en&full_series=1"


def _csd_match(r: dict, filters: dict) -> bool:
    return all(str(r.get(k, "")) == str(v) for k, v in filters.items())


def csd_fetch(series_id: str, spec: dict) -> int:
    groups = spec.get("groups")

    def reduce(body: bytes) -> bytes:
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(["group", "period", "figure"])
        for r in json.loads(body)["dataSet"]:
            if not _csd_match(r, spec["filters"]) or r.get("figure") in ("", None):
                continue
            g = str(r.get("GROUP", ""))
            if groups is not None and g not in groups:
                continue
            w.writerow([g, r["period"], r["figure"]])
        return buf.getvalue().encode()

    url = CSD.format(table=spec["table"])
    return int(not snapshot.fetch(ID, f"{series_id}.csv", url, reduce=reduce, timeout=300))


def csd_keys(series_id: str, spec: dict) -> list[str]:
    return [f"{series_id}.csv"]


def csd_links(spec: dict) -> list[str]:
    return [CSD.format(table=spec["table"])]


def csd_values(series_id: str, spec: dict) -> dict[str, dict]:
    key = f"{series_id}.csv"
    if not snapshot.has(ID, key):
        return {}
    series: dict[str, dict[str, float]] = {}
    for r in csv.DictReader(io.StringIO(snapshot.read(ID, key).decode())):
        p = r["period"]
        series.setdefault(r["group"], {})[f"{p[:4]}-{p[4:6]}"] = float(r["figure"])
    if "ex_housing" not in spec:
        (only,) = series.values()
        return {m: {"value": _v(v), "provisional": False} for m, v in only.items()}
    # The study's chained index is, from the 2019/20 weights' first month on, E(k) scaled to
    # average 100 over its base year: E = (100 A/mean A - w 100 H/mean H) / (1 - w).
    x = spec["ex_housing"]
    a, h, w = series[x["all"]], series[x["housing"]], float(x["weight_percent"]) / 100
    base = [m for m in sorted(a) if m >= x["base_from"]][:12]
    if len(base) < 12 or any(m not in h for m in base):
        return {}
    ma = sum(a[m] for m in base) / 12
    mh = sum(h[m] for m in base) / 12

    def e(m: str) -> float:
        return (100 * a[m] / ma - w * 100 * h[m] / mh) / (1 - w)

    scale = 100 / (sum(e(m) for m in base) / 12)
    return {
        m: {"value": round(e(m) * scale, 4), "provisional": False}
        for m in sorted(a)
        if m >= x["base_from"] and m in h
    }


# ------------------------------------------------------------------ HTML tables
def html_rows(body: bytes) -> list[list[str]]:
    """The text of every table row's cells, with the standard library's HTML parser."""
    from html.parser import HTMLParser

    class Rows(HTMLParser):
        def __init__(self):
            super().__init__()
            self.rows: list[list[str]] = []
            self.row: list[str] | None = None
            self.cell: list[str] | None = None

        def handle_starttag(self, tag, attrs):
            if tag == "tr":
                self.row = []
            elif tag in ("td", "th") and self.row is not None:
                self.cell = []

        def handle_endtag(self, tag):
            if tag in ("td", "th") and self.cell is not None and self.row is not None:
                self.row.append(" ".join("".join(self.cell).split()))
                self.cell = None
            elif tag == "tr" and self.row is not None:
                self.rows.append(self.row)
                self.row = None

        def handle_data(self, data):
            if self.cell is not None:
                self.cell.append(data)

    p = Rows()
    p.feed(body.decode("utf-8", errors="replace"))
    return p.rows


# ------------------------------------------------------------------ Hong Kong CHP
CHP = "https://www.chp.gov.hk"
CHP_INDEX = CHP + "/en/static/24012.html"
UA = {"User-Agent": "Mozilla/5.0 (research data fetch)"}


def _chp_years(series_id: str) -> dict[int, str]:
    key = f"{series_id}.index.html"
    if not snapshot.has(ID, key):
        return {}
    pat = r'href="(/en/statistics/data/10/26/43/\d+\.html)"[^>]*>\s*((?:19|20)\d\d)\s*<'
    out: dict[int, str] = {}
    for u, y in re.findall(pat, snapshot.read(ID, key).decode("utf-8", "replace")):
        out.setdefault(
            int(y), u
        )  # the index's own year list comes first; later links are other pages
    return out


def chp_fetch(series_id: str, spec: dict) -> int:
    if not snapshot.fetch(ID, f"{series_id}.index.html", CHP_INDEX, headers=UA):
        return 1
    years = {y: u for y, u in _chp_years(series_id).items() if y >= int(spec["from"][:4])}
    return sum(
        not snapshot.fetch(ID, f"{series_id}.{y}.html", CHP + u, headers=UA)
        for y, u in years.items()
    )


def chp_keys(series_id: str, spec: dict) -> list[str]:
    years = [y for y in _chp_years(series_id) if y >= int(spec["from"][:4])]
    return [f"{series_id}.index.html"] + [f"{series_id}.{y}.html" for y in sorted(years)]


def chp_links(spec: dict) -> list[str]:
    return [CHP_INDEX]


def chp_values(series_id: str, spec: dict) -> dict[str, dict]:
    """The Total row of each year's page; the newest year's page is provisional."""
    years = sorted(y for y in _chp_years(series_id) if y >= int(spec["from"][:4]))
    out = {}
    for y in years:
        key = f"{series_id}.{y}.html"
        if not snapshot.has(ID, key):
            continue
        body = snapshot.read(ID, key)
        prov = y == years[-1] and b"provisional" in body.lower()
        total = next((r for r in html_rows(body) if r and r[0].strip().lower() == "total"), None)
        if total is None or len(total) < 13:
            raise ValueError(f"CHP {y}: no Total row")
        for m in range(1, 13):
            v = total[m].replace(",", "").strip()
            if re.fullmatch(r"\d+(\.\d+)?", v):
                out[f"{y}-{m:02d}"] = {"value": _v(v), "provisional": prov}
    return out


# ------------------------------------------------------------------ Hong Kong Observatory
HKO_VHOT = "https://www.hko.gov.hk/cis/statistic/vhotday_statistic_e_html.json"


def hko_fetch(series_id: str, spec: dict) -> int:
    return int(not snapshot.fetch(ID, f"{series_id}.json", HKO_VHOT, headers=UA))


def hko_keys(series_id: str, spec: dict) -> list[str]:
    return [f"{series_id}.json"]


def hko_links(spec: dict) -> list[str]:
    return ["https://www.hko.gov.hk/en/cis/statistic/vhotday_statistic.htm", HKO_VHOT]


def hko_values(series_id: str, spec: dict) -> dict[str, dict]:
    key = f"{series_id}.json"
    if not snapshot.has(ID, key):
        return {}
    doc = json.loads(snapshot.read(ID, key).decode("utf-8-sig"))
    table = doc["ext_temp_statistic_html"]["html_table1"][0]
    out = {}
    for c in html_rows(table.encode()):
        if (
            len(c) < 14
            or not re.fullmatch(r"(18|19|20)\d\d", c[0])
            or int(c[0]) < spec["first_year"]
        ):
            continue
        if not re.fullmatch(r"\d+", c[13]):
            continue  # the current year, until HKO prints its total
        months = [0 if v == "-" else int(v) if re.fullmatch(r"\d+", v) else None for v in c[1:13]]
        if None in months or sum(months) != int(c[13]):
            raise ValueError(f"HKO very hot days {c[0]}: the months do not add up to the total")
        out[c[0]] = {"value": _v(c[13]), "provisional": False}
    return out


# ------------------------------------------------------------------ Hong Kong TD
def td_fetch(series_id: str, spec: dict) -> int:
    return int(not snapshot.fetch(ID, f"{series_id}.csv", spec["url"], headers=UA))


def td_keys(series_id: str, spec: dict) -> list[str]:
    return [f"{series_id}.csv"]


def td_links(spec: dict) -> list[str]:
    return [spec["url"]]


def td_values(series_id: str, spec: dict) -> dict[str, dict]:
    key = f"{series_id}.csv"
    if not snapshot.has(ID, key):
        return {}
    out = {}
    for r in csv.DictReader(io.StringIO(snapshot.read(ID, key).decode("utf-8-sig"))):
        ym = (r.get("YR_MTH") or "").strip()
        vals = [(r.get(f) or "").strip() for f in spec["fields"]]
        if not re.fullmatch(r"\d{6}", ym) or not all(re.fullmatch(r"\d+", v) for v in vals):
            continue
        prov = any("#" in (r.get(f + "_INDI") or "") for f in spec["fields"])
        out[f"{ym[:4]}-{ym[4:]}"] = {"value": _v(sum(int(v) for v in vals)), "provisional": prov}
    return out


# ------------------------------------------------------------------ FRED
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="


def fred_fetch(series_id: str, spec: dict) -> int:
    return int(not snapshot.fetch(ID, f"{series_id}.csv", FRED + spec["fred_series"]))


def fred_keys(series_id: str, spec: dict) -> list[str]:
    return [f"{series_id}.csv"]


def fred_links(spec: dict) -> list[str]:
    return [FRED + spec["fred_series"], "https://fred.stlouisfed.org/series/" + spec["fred_series"]]


def fred_values(series_id: str, spec: dict) -> dict[str, dict]:
    """Monthly rows; FRED leaves a month blank (or ".") where the publisher has no value."""
    key = f"{series_id}.csv"
    if not snapshot.has(ID, key):
        return {}
    rd = csv.reader(io.StringIO(snapshot.read(ID, key).decode()))
    head = next(rd)
    if len(head) != 2 or head[1] != spec["fred_series"]:
        raise ValueError(f"FRED answer for {series_id} has columns {head}")
    out = {}
    for date, value in rd:
        if value.strip() in ("", "."):
            continue
        out[date[:7]] = {"value": _v(value), "provisional": False}
    return out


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
    "td_csv": {
        "fetch": td_fetch,
        "keys": td_keys,
        "values": td_values,
        "links": td_links,
    },
    "hko_vhot": {
        "fetch": hko_fetch,
        "keys": hko_keys,
        "values": hko_values,
        "links": hko_links,
    },
    "chp_notifiable": {
        "fetch": chp_fetch,
        "keys": chp_keys,
        "values": chp_values,
        "links": chp_links,
    },
    "csd": {
        "fetch": csd_fetch,
        "keys": csd_keys,
        "values": csd_values,
        "links": csd_links,
    },
    "govuk_ta": {
        "fetch": govuk_ta_fetch,
        "keys": govuk_ta_keys,
        "values": govuk_ta_values,
        "links": govuk_ta_links,
    },
    "fred": {
        "fetch": fred_fetch,
        "keys": fred_keys,
        "values": fred_values,
        "links": fred_links,
    },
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
