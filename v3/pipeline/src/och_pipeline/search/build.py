"""Average the Trends pulls of each matched city and write its search file.

The math is the study's (``search_shares.py``): a cell shown as "<1" is 0.5; inside each
download every set is divided by the reference set in the same month; each ratio is averaged
across the downloads (pulls) of the same job; a month's share is the ratio over the sum of all
nine ratios. A set that reads zero in more than the gate's share of months is sparse.

Files go to ``v3/pipeline/staged/search/{city}.json`` in the contract's ``search`` shape. They
move into ``v3/data/`` when the city gets its other files and a row in cities.json (Thread 8):
the contract requires news, validation and gaps files for every city it lists.

The repository's own raw folder is read only up to the staging point (``staged_through`` in
config/search/pulls.yml). The Mac pushes rounds of downloads to a branch for days; a download
that lands after the staging point changes nothing the build makes until ``search stage`` moves
the point. Pull progress (``status_rows``) and the Mac's ``due_jobs.py`` count every download.
"""

from __future__ import annotations

import csv
import hashlib
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .. import config as base_config
from .. import contract, facts, gates
from ..jsonio import dumps, num
from ..periods import month_index
from ..search_shares import (
    from_month,
    index_across_pulls,
    index_fine_enough,
    months_between,
    ratios_to_reference,
    shares,
    start_month,
    zero_month_share,
)
from . import areas as A
from . import config
from . import plan as P
from . import terms as T
from .trends_csv import Download, parse

MANIFEST_FIELDS = ["job_id", "path", "retrieved_utc", "sha256", "area_shown", "status", "note"]


@dataclass(frozen=True)
class Pull:
    job_id: str
    path: str
    retrieved_utc: str
    download: Download


def read_manifest(raw_dir: Path) -> list[dict]:
    path = raw_dir / "manifest.csv"
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as fh:
        return [r for r in csv.DictReader(fh) if r["status"] == "ok"]


# [0-9], not \d: \d also matches the digits of other scripts, which sort after every ASCII moment.
_MOMENT = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")


def moment(value: object, what: str) -> str:
    """``value`` if it is a UTC moment written the way the manifest writes one, else an error.

    Moments are compared as text, which is only right when both are in this one form: a date
    alone, or a moment YAML has read as a date, would sort before every download of its day.
    """
    if not isinstance(value, str) or not _MOMENT.fullmatch(value):
        raise ValueError(f'{what} must be a UTC moment like "2026-12-12T18:05:55Z", not {value!r}')
    try:
        datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError as e:
        raise ValueError(f"{what} is not a real moment: {value!r}") from e
    return value


def staged_through() -> str | None:
    """The staging point: the build reads the repository's downloads retrieved up to it.

    None (no line in pulls.yml) means every download is read. A line with nothing after it is
    not that: it is a point in no form at all, and stops the build like any other.
    """
    cfg = config.pulls()
    if "staged_through" not in cfg:
        return None
    return moment(cfg["staged_through"], "staged_through in config/search/pulls.yml")


def plain_path(raw_dir: Path, rel: str) -> str | None:
    """The one plain spelling of a manifest path (``job/file.csv``), or None when the path
    leaves the raw folder.

    A row's path must equal this. Any other spelling (``./``, ``..``, a doubled or trailing
    slash, a link) can list one file twice or name a file somewhere else.
    """
    root = raw_dir.resolve()
    try:
        target = (raw_dir / rel).resolve()
    except (ValueError, OSError):  # a NUL in it, a link that points at itself
        return None
    if not rel or target == root or not target.is_relative_to(root):
        return None
    return target.relative_to(root).as_posix()


def load_pulls(job: dict, raw_dir: Path, through: str | None = None) -> list[Pull]:
    """A job's downloads, oldest first; only those retrieved at or before ``through`` when it
    is given."""
    out = []
    for row in read_manifest(raw_dir):
        if row["job_id"] != job["id"]:
            continue
        if (
            through is not None
            and moment(row["retrieved_utc"], f"{row['path']}: retrieved_utc") > through
        ):
            continue
        if plain_path(raw_dir, row["path"]) != row["path"]:
            raise ValueError(
                f"manifest.csv: path {row['path']!r} of job {job['id']} is not a plain path "
                "inside the raw folder"
            )
        text = (raw_dir / row["path"]).read_text(encoding="utf-8")
        out.append(
            Pull(
                job["id"],
                row["path"],
                row["retrieved_utc"],
                parse(text, job["items"], job["categories"]),
            )
        )
    return sorted(out, key=lambda p: p.retrieved_utc)


def _hours_apart(a: str, b: str) -> float:
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    return abs((datetime.strptime(b, fmt) - datetime.strptime(a, fmt)).total_seconds()) / 3600


def enough_pulls(pulls: list[Pull]) -> bool:
    p = config.pulls()
    if len(pulls) < int(p["pulls_min"]):
        return False
    return _hours_apart(pulls[0].retrieved_utc, pulls[-1].retrieved_utc) >= float(
        p["min_hours_between_pulls"]
    )


def index_pulls(
    geo: str, issue: str, item: str, raw_dir: Path, through: str | None = None
) -> list[Pull] | None:
    """The pulls of a set's own one-set request (up to ``through`` when given), or None until
    it has enough of them."""
    pulls = every_index_pull(geo, issue, item, raw_dir, through)
    return pulls if pulls and enough_pulls(pulls) else None


def every_index_pull(
    geo: str, issue: str, item: str, raw_dir: Path, through: str | None = None
) -> list[Pull]:
    """Every download of a set's own one-set request (up to ``through`` when given), however
    few. One download is not enough for the set's own index, and it is Google's data for the
    area all the same: the start month reads every one of them."""
    jid = P.job_id(geo, P.index_request(issue), [item])
    job = {"id": jid, "items": [item], "categories": [issue]}
    return load_pulls(job, raw_dir, through)


def staged_every_index_pull(geo: str, issue: str, item: str) -> list[Pull]:
    """``every_index_pull`` from the repository's own raw folder, up to the staging point."""
    return every_index_pull(geo, issue, item, config.RAW_DIR, staged_through())


def staged_index_pulls(geo: str, issue: str, item: str) -> list[Pull] | None:
    """``index_pulls`` from the repository's own raw folder, up to the staging point. The
    study cities' build reads its index requests through this."""
    return index_pulls(geo, issue, item, config.RAW_DIR, staged_through())


def own_index(
    shared: list[dict[str, dict[str, float]]],
    shared_request: str,
    solo: list[Pull] | None,
    issue: str,
    start: str | None = None,
) -> tuple[str, tuple[dict[str, float | None], dict[str, float | None]]]:
    """(request the index comes from, (mean, sd) by month): the set's own request when it has
    enough pulls, else the shared request. Months before ``start`` are left out."""
    if solo:
        own = [from_month(x.download.values, start) for x in solo]
        return P.index_request(issue), index_across_pulls(own, issue)
    return shared_request, index_across_pulls([from_month(d, start) for d in shared], issue)


START_RULE = (
    "The start month is the first month in which any of the area's term sets reads above zero "
    "in any download of the area: its shared requests and each term set's own request. Months "
    "before it are left out: Google has no numbers for the area there. Zero months are counted "
    "from the start month on."
)


def start_block(start: str | None, pulled: list[str]) -> dict:
    """``method.start`` of a search file: where the area's series begins and what was left
    out. ``pulled`` is every month the downloads cover."""
    return {
        "month": start,
        "first_month_pulled": pulled[0],
        "months_left_out": sum(1 for m in pulled if start is not None and m < start),
        "months_from_start": None if start is None else months_between(start, pulled[-1]),
        "rule": START_RULE,
    }


def _rank(values: dict[str, float | None]) -> dict[str, int | None]:
    order = sorted((k for k, v in values.items() if v is not None), key=lambda k: -values[k])
    return {k: (order.index(k) + 1 if k in order else None) for k in values}


def build_city(
    area: A.Area,
    jobs: dict[str, dict],
    pulls: dict[str, list[Pull]],
    solo: dict[str, list[Pull] | None] | None = None,
    own: list[Pull] | None = None,
) -> dict:
    """The search file for one city from its pulls, one list of pulls per request, and the
    pulls of each set's own request where it has enough (``solo``). ``own`` is every download
    of the sets' own requests, enough or not: they are read for the start month."""
    solo = solo or {}
    own = list(own or [])
    listed = {x.path for x in own}
    own += [x for v in solo.values() for x in (v or []) if x.path not in listed]
    p = config.pulls()
    ref = p["reference_set"]
    issues = T.search_issues()
    gate_cfg = base_config.load("gates")
    contract_version = str(base_config.load("release")["contract_version"])
    ratios: dict[str, dict[str, float | None]] = {}
    zero: dict[str, float] = {}
    request_of: dict[str, str] = {}
    index: dict[str, tuple[str, tuple[dict[str, float | None], dict[str, float | None]]]] = {}
    pulled: list[str] | None = None
    labels = set()
    for req in p["requests"]:
        for x in pulls[req]:
            labels.add(x.download.label)
            if pulled is None:
                pulled = sorted(x.download.values)
            elif sorted(x.download.values) != pulled:
                raise ValueError(f"{area.city} request {req}: pulls cover different months")
    if len(labels) != 1:
        raise ValueError(f"{area.city}: pulls name different areas {sorted(labels)}")
    assert pulled is not None
    # A set's own download is read for the start month, so it has to be a download of the
    # same area as the shared requests.
    elsewhere = sorted({x.download.label for x in own} - labels)
    if elsewhere:
        raise ValueError(
            f"{area.city}: a set's own download names another area {elsewhere}, "
            f"not {sorted(labels)}"
        )
    # One start month for the city, from every download of the area: both shared requests and
    # each term set's own request (gates.yml, search.start_month_rule). Everything below reads
    # the months from it on.
    gates.search_start_rule(gate_cfg)
    names = sorted({c for cats in p["requests"].values() for c in cats})
    area_downloads = [x.download.values for req in p["requests"] for x in pulls[req]]
    area_downloads += [x.download.values for x in own]
    start = start_month(area_downloads, names)
    if start is not None and start < pulled[0]:
        raise ValueError(
            f"{area.city}: a set's own download reads above zero in {start}, before {pulled[0]}, "
            "the first month the shared requests cover"
        )
    if start is not None and start > pulled[-1]:
        raise ValueError(
            f"{area.city}: a set's own download reads above zero in {start}, after {pulled[-1]}, "
            "the last month the shared requests cover, and nothing reads above zero before it"
        )
    months = [m for m in pulled if start is None or m >= start]
    for req, cats in p["requests"].items():
        downloads = [from_month(x.download.values, start) for x in pulls[req]]
        r = ratios_to_reference(downloads, ref)
        for c in cats:
            if c == ref and ref in ratios:
                continue
            ratios[c] = r[c]
            zero[c] = zero_month_share(downloads, c)
            request_of[c] = req
            index[c] = own_index(downloads, req, solo.get(c), c, start)
    sh = shares({c: ratios[c] for c in issues})
    area_check = gates.search_area_check(area.scope, gate_cfg)
    begin = start_block(start, pulled)
    history = gates.search_history_check(begin["months_from_start"], gate_cfg)
    series = {c: {month_index(m): v for m, v in sh[c].items() if v is not None} for c in issues}
    fct = {c: facts.share_facts(series[c]) for c in issues}
    ranks = _rank({c: (fct[c] or {}).get("mean_latest_12m") for c in issues})
    sets = T.city_sets(area)
    categories = {}
    for c in issues:
        zshare = num(zero[c], 6)
        sparse = gates.search_sparse_check(zshare, gate_cfg)
        g = gates.gate([area_check, history, sparse])
        f = fct[c]
        if f is not None:
            f["rank_latest_12m"] = ranks[c]
        categories[c] = {
            "name": next(i["name"] for i in base_config.issues() if i["id"] == c),
            "published": g["passes"],
            "gate": g,
            "terms": sets[c],
            "sparse": not sparse["passes"],
            "zero_month_share": zshare,
            "request": request_of[c],
            "share": [num(sh[c][m], 9) for m in months],
            "ratio_to_reference": [num(ratios[c].get(m), 9) for m in months],
            "facts": f,
        }
        source, (mean, sd) = index[c]
        if index_fine_enough(mean, float(p["index_min_median"])):
            categories[c]["index"] = [num(mean.get(m), 6) for m in months]
            categories[c]["index_pull_sd"] = [num(sd.get(m), 6) for m in months]
            categories[c]["index_request"] = source
    every = [x for req in p["requests"] for x in pulls[req]] + own
    dates = sorted(x.retrieved_utc[:10] for x in every)
    n_pulls = min(len(pulls[req]) for req in p["requests"])
    ref_name = next(i["name"] for i in base_config.issues() if i["id"] == ref)
    return {
        "contract_version": contract_version,
        "city": area.city,
        "voice": "search",
        "published": any(c["published"] for c in categories.values()),
        "gate": gates.gate([area_check, history]),
        "area": {
            "name": area.area,
            "scope": area.scope,
            "trends_geo": area.geo,
            "trends_label": labels.pop(),
            "must_be_named": area.scope != "city",
        },
        "method": {
            "source": p["source"],
            "retrieved_between": [dates[0], dates[-1]],
            "date_range": p["date_range"],
            "start": begin,
            "pulls_averaged": n_pulls,
            "reference_set": ref,
            "share": (
                f"Each term set's Trends value is divided by the {ref_name} set's value in the "
                "same request and averaged across pulls. A share is that ratio over the sum of "
                f"the ratios of all {len(issues)} term sets."
            ),
            "term_sets_in_denominator": len(issues),
            "breaks": [dict(b) for b in p.get("breaks_all") or []] + [dict(b) for b in area.breaks],
        },
        "months": months,
        "categories": categories,
        "not_shown": {
            "labels": [],
            # Every set pulled is one of the issues, so nothing is left over; a set that is not
            # published is still in the sum (number audit F12: "is shown" was not true).
            "note": (
                "Every term set pulled is one of the issues above, so the shares sum to one "
                "across them, including any set that is not published."
            ),
            "share": [0.0 if all(sh[c][m] is not None for c in issues) else None for m in months],
        },
        "provenance": {
            "basis": "pipeline",
            "note": (
                "Built from Google Trends CSV files downloaded on the dates in "
                "method.retrieved_between. Term sets were drafted with a language model and "
                "have not yet been checked by a speaker of each language."
            ),
            "inputs": sorted(f"pipeline/inputs/search/raw/{x.path}" for x in every),
        },
    }


def build_all(raw_dir: Path | None = None, through: str | None = None) -> dict[str, str]:
    """city id -> file text, for every matched city whose jobs have enough pulls.

    With no folder given it reads the repository's own, up to the staging point. A folder that
    is given is read whole unless ``through`` says where to stop.
    """
    if raw_dir is None:
        raw_dir = config.RAW_DIR
        if through is None:
            through = staged_through()
    if through is not None:
        moment(through, "through")
    plan = P.build_plan()
    jobs = {j["id"]: j for j in plan["jobs"]}
    out = {}
    for area in A.matched():
        sets = T.city_sets(area)
        per_req: dict[str, list[Pull]] = {}
        for req, cats in config.pulls()["requests"].items():
            jid = P.job_id(area.geo, req, [T.item(sets[c]) for c in cats])
            per_req[req] = load_pulls(jobs[jid], raw_dir, through)
        if not all(enough_pulls(v) for v in per_req.values()):
            continue
        each = {
            c: every_index_pull(area.geo, c, T.item(sets[c]), raw_dir, through)
            for c in T.search_issues()
        }
        solo = {c: (v if v and enough_pulls(v) else None) for c, v in each.items()}
        doc = build_city(area, jobs, per_req, solo, [x for v in each.values() for x in v])
        problems = contract._schema_problems(f"search/{area.city}.json", doc, "search")
        problems = problems or contract.validate_doc(f"search/{area.city}.json", doc)
        if problems:
            raise ValueError("; ".join(problems))
        out[area.city] = dumps(doc)
    return out


def raw_problems(raw_dir: Path | None = None) -> list[str]:
    """What is wrong with the raw folder, staged or not: one line per fault, none when it is
    sound.

    The Mac's branch of downloads is checked with this on every round, because the build no
    longer reads a download before it is staged. A row marked ok must name a file that is
    there, whose bytes match the row's hash and which reads as its job's request for one area;
    its path is written the one plain way, so no file is listed twice under two spellings;
    every row carries a moment the staging point can be compared with; a job's downloads all
    name the same area, and so do all the requests of one area; and no file sits in the folder
    without a row. For the repository's own
    folder the staging point is checked too: it is never later than the newest download.
    """
    own = raw_dir is None
    raw_dir = raw_dir or config.RAW_DIR
    path = raw_dir / "manifest.csv"
    jobs = {j["id"]: j for j in P.build_plan()["jobs"]}
    problems: list[str] = []
    listed: set[str] = set()
    labels: dict[str, set[str]] = {}
    rows: list[tuple[int, dict]] = []
    if path.exists():
        with path.open(encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh)
            if reader.fieldnames != MANIFEST_FIELDS:
                return [f"manifest.csv: columns are {reader.fieldnames}, not {MANIFEST_FIELDS}"]
            rows = [(reader.line_num, row) for row in reader]
    for n, row in rows:
        where = f"manifest.csv line {n}"
        if None in row or None in row.values():
            problems.append(f"{where}: not {len(MANIFEST_FIELDS)} columns")
            continue
        try:
            moment(row["retrieved_utc"], "retrieved_utc")
        except ValueError as e:
            problems.append(f"{where}: {e}")
        if row["job_id"] not in jobs:
            problems.append(f"{where}: {row['job_id']} is not a job in the plan")
            continue
        if row["status"] != "ok":
            continue
        rel = row["path"]
        plain = plain_path(raw_dir, rel)
        if plain is None:
            problems.append(f"{where}: path {rel!r} is not a file inside the raw folder")
            continue
        if plain != rel:
            problems.append(f"{where}: path {rel!r} must be written as {plain!r}")
            continue
        target = raw_dir / rel
        if rel in listed:
            problems.append(f"{where}: {rel} is listed twice")
            continue
        listed.add(rel)
        if rel.split("/")[0] != row["job_id"]:
            problems.append(f"{where}: {rel} is not in the folder of its job {row['job_id']}")
        if not target.is_file():
            problems.append(f"{where}: {rel} is missing")
            continue
        data = target.read_bytes()
        if hashlib.sha256(data).hexdigest() != row["sha256"]:
            problems.append(f"{where}: {rel} does not match its hash")
            continue
        job = jobs[row["job_id"]]
        try:
            download = parse(data.decode("utf-8"), job["items"], job["categories"])
        except (ValueError, UnicodeDecodeError) as e:
            problems.append(f"{where}: {rel} does not read as its job's request ({e})")
            continue
        labels.setdefault(row["job_id"], set()).add(download.label)
    for jid, seen in sorted(labels.items()):
        if len(seen) > 1:
            problems.append(f"{jid}: its downloads name different areas {sorted(seen)}")
    # An area's requests are read together: a set's own request can start the series the
    # shared requests continue. So they all name one area. A job whose own downloads differ
    # is named above and not again here.
    by_geo: dict[str, set[str]] = {}
    for jid, seen in labels.items():
        if len(seen) == 1:
            by_geo.setdefault(jobs[jid]["geo"], set()).update(seen)
    for geo, seen in sorted(by_geo.items()):
        if len(seen) > 1:
            problems.append(f"{geo}: its requests' downloads name different areas {sorted(seen)}")
    on_disk = {p.relative_to(raw_dir).as_posix() for p in raw_dir.rglob("*") if p.is_file()}
    for rel in sorted(on_disk - listed - {"manifest.csv"}):
        problems.append(f"{rel}: in the raw folder but not marked ok in manifest.csv")
    if own:
        problems += point_problems(raw_dir)
    return problems


def point_problems(raw_dir: Path | None = None) -> list[str]:
    """What is wrong with the staging point, given the downloads in the folder.

    ``search stage`` sets the point to a download's moment and never moves it back, so a sound
    point is never later than the newest download. One that is (a slip in the year, a merge
    that kept the wrong line, a folder that lacks staged downloads) builds the same files
    today, and then every later round changes the build again.
    """
    try:
        through = staged_through()
        newest = newest_download(raw_dir)
    except ValueError as e:
        return [str(e)]
    if through is None or newest is None or through <= newest:
        return []
    return [
        f"staged_through in config/search/pulls.yml is {through}, later than the newest "
        f"download ({newest})"
    ]


def newest_download(raw_dir: Path | None = None) -> str | None:
    """The moment of the newest download marked ok, or None when there is none."""
    rows = read_manifest(raw_dir or config.RAW_DIR)
    return max(
        (moment(r["retrieved_utc"], f"{r['path']}: retrieved_utc") for r in rows), default=None
    )


def status_rows(raw_dir: Path | None = None) -> list[dict]:
    """Pull progress per job, for the PR and the Mac thread. Counts every download, staged or
    not: the staging point is about what the build reads, not about what has been pulled."""
    raw_dir = raw_dir or config.RAW_DIR
    rows = []
    for job in P.build_plan()["jobs"]:
        pulls = [r for r in read_manifest(raw_dir) if r["job_id"] == job["id"]]
        rows.append({"job": job["id"], "cities": job["cities"], "pulls": len(pulls)})
    return rows
