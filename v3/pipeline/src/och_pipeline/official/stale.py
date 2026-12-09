"""``python -m och_pipeline official stale``: why is each late series late?

A series fails the freshness check when its newest value is older than its expected lag allows.
That has two different causes, and they need different fixes:

- **The source has nothing newer** (a source delay): the publisher has not released a later
  value for that place. Nothing on our side can fix it.
- **The source has something newer** (a fetch problem): our copy is behind the source.

For each late series this asks the source again (Eurostat: one request per indicator for all
its late cities) or reads the newest download, and writes the answer to
``runs/official/stale.json`` and ``v3/docs/feasibility/stale.md``.
"""

from __future__ import annotations

import datetime as dt
import json
from collections import Counter, defaultdict

from . import http, snapshot
from .adapters import eurostat
from .check import DATA, PIPELINE

OUT = PIPELINE / "runs" / "official" / "stale.json"
DOC = PIPELINE.parent / "docs" / "feasibility" / "stale.md"

# Study series (Hong Kong, London, New York) are read from the fall study's frozen inputs; only
# the ones in config/official/study_refetch.yml are downloaded again.
STUDY_NOTE = (
    "the fall study's copy, which is not downloaded again; this is on our side, and the fix "
    "is a refetch in config/official/study_refetch.yml"
)


def late() -> list[dict]:
    out = []
    for p in sorted((DATA / "official").glob("*/*.json")):
        doc = json.loads(p.read_text(encoding="utf-8"))
        for role, b in (("main", doc), ("backup", doc.get("backup") or {})):
            if not b or not b.get("gate"):
                continue
            fresh = next((c for c in b["gate"]["checks"] if c["id"] == "fresh"), None)
            if fresh is None or fresh["passes"]:
                continue
            vals = [v for comp in b["components"] for v in comp["values"]]
            out.append(
                {
                    "file": p.relative_to(DATA).as_posix(),
                    "role": role,
                    "city": doc["city"],
                    "issue": doc["issue"],
                    "series": b["indicator"]["id"],
                    "ours": max((v["period"] for v in vals), default=None),
                    "expected_next_by": (b.get("freshness") or {}).get("expected_next_by"),
                }
            )
    return out


def _eurostat_latest(rows: list[dict]) -> None:
    cfg = eurostat.cfg()
    by_code = {s["code"]: s["dataset"] for s in cfg["indicators"]}
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        groups[r["series"].split("_")[1].upper()].append(r)
    for code, rs in sorted(groups.items()):
        cities = sorted({r["series"].split("_")[2].upper() for r in rs})
        url = f"{cfg['api']}/{by_code[code]}?format=JSON&lang=EN&indic_ur={code}&" + "&".join(
            f"cities={c}" for c in cities
        )
        resp = http.get(url, timeout=120)
        d = json.loads(resp.body)
        ids, size = d["id"], d["size"]
        inv = {k: {v: kk for kk, v in d["dimension"][k]["category"]["index"].items()} for k in ids}
        newest: dict[str, str] = {}
        for pos in d.get("value", {}):
            p, coords = int(pos), []
            for n in reversed(size):
                coords.append(p % n)
                p //= n
            lab = {k: inv[k][c] for k, c in zip(ids, reversed(coords), strict=True)}
            newest[lab["cities"]] = max(newest.get(lab["cities"], ""), lab["time"])
        from . import jumps

        for r in rs:
            r["source_newest"] = newest.get(r["series"].split("_")[2].upper())
            if r["source_newest"]:
                probe = jumps.Flag(r["series"], "value", "neighbours", "", r["source_newest"], 0, 0)
                v = jumps.verdict(probe)
                r["left_out"] = bool(v and v["verdict"] == "drop")
            r["asked"] = url
            r["source_updated"] = d.get("updated")


def _fbi_latest(r: dict) -> None:
    ori = r["series"].split("_", 3)[3].upper()
    doc = json.loads(snapshot.read("us", f"fbi_violent_{ori}.json"))
    months = [
        f"{k[3:]}-{k[:2]}"
        for name, m in doc["offenses"]["actuals"].items()
        if name.endswith(" Offenses")
        for k, v in m.items()
        if v
    ]
    reported = [
        f"{k[3:]}-{k[:2]}"
        for name, m in doc["offenses"]["actuals"].items()
        if name.endswith(" Offenses")
        for k, v in m.items()
        if v is not None
    ]
    r["source_newest"] = max(months)
    r["left_out"] = max(months) > (r["ours"] or "")
    r["asked"] = f"FBI Crime Data Explorer download of {ori}, retrieved " + "/".join(
        snapshot.retrieved_dates("us", [f"fbi_violent_{ori}.json"])
    )
    r["note"] = f"the agency's last month with offenses at the FBI is {max(months)}" + (
        f"; months after it, up to {max(reported)}, are reported as zero"
        if max(reported) > max(months)
        else "; the FBI holds no later month for it"
    )


def classify(r: dict) -> str:
    if "source_newest" not in r:
        return "study"
    if r["source_newest"] is None:
        return "source_has_nothing"
    if r["source_newest"] <= (r["ours"] or ""):
        return "source_delay"
    return "left_out" if r.get("left_out") else "fetch_problem"


def _epa_latest(r: dict) -> None:
    """EPA's newest yearly file for the CBSA, and whether the pipeline left that year out."""
    from .adapters import us

    cbsa = r["series"].rsplit("_", 1)[1]
    years = us.aqi_rows().get(cbsa, {})
    if not years:
        r["source_newest"] = None
        return
    y = max(years)
    r["source_newest"] = str(y)
    days = int(years[y].get("Days with AQI") or 0)
    r["asked"] = "EPA annual AQI by CBSA files, as downloaded"
    if days < us.cfg()["epa_min_days"]:
        r["left_out"] = True
        r["note"] = f"EPA's {y} file has an index on {days} days, a part year, which is left out"


def run() -> dict:
    rows = late()
    refetched = set()
    from . import study_refetch

    for sid in study_refetch.cfg()["series"]:
        if study_refetch.active(sid):
            refetched.add(sid)
    _eurostat_latest([r for r in rows if r["series"].startswith("eu_")])
    for r in rows:
        if r["series"].startswith("us_fbi_"):
            _fbi_latest(r)
        elif r["series"].startswith("us_epa_aqi_"):
            _epa_latest(r)
        elif r["series"] in refetched:
            r["source_newest"] = r["ours"]
            r["asked"] = "the open copy downloaded again (config/official/study_refetch.yml)"
        elif not r["series"].startswith("eu_"):
            r["note"] = STUDY_NOTE
        r["verdict"] = classify(r)
    out = {
        "run_utc": dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "late": len(rows),
        "by_verdict": dict(Counter(r["verdict"] for r in rows)),
        "series": rows,
    }
    OUT.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    DOC.write_text(render(out), encoding="utf-8")
    return out


WORDS = {
    "source_delay": "Source delay: the source has nothing newer",
    "fetch_problem": "Fetch problem: the source has newer values than our copy",
    "study": "Our side: a study series never downloaded again",
    "left_out": "Left out on purpose: the source's newer values are a part period or off scale",
    "source_has_nothing": "The source no longer lists the series",
}


def render(out: dict) -> str:
    rows = out["series"]
    lines = [
        "# Late series",
        "",
        "Generated by `python -m och_pipeline official stale` on "
        f"{out['run_utc'][:10]}. Do not edit by hand.",
        "",
        "A series is late when its newest value is older than its expected lag allows (the "
        "official gate's freshness check). For each one the source was asked again: a "
        "**source delay** means the publisher has released nothing newer for that place; a "
        "**fetch problem** means our copy is behind the source. Late series stay hidden by "
        "the gate either way; the gate is not moved.",
        "",
        "| Verdict | Series |",
        "| :-- | --: |",
    ]
    for v, n in sorted(out["by_verdict"].items(), key=lambda x: -x[1]):
        lines.append(f"| {WORDS[v]} | {n} |")
    lines += ["", f"Total: {out['late']} (main and backup series).", ""]
    lines += [
        "## By source and newest value",
        "",
        "| Verdict | Series | Newest value here | Newest at source | Cities |",
        "| :-- | :-- | :-- | :-- | :-- |",
    ]
    agg: dict[tuple, list] = defaultdict(list)
    for r in rows:
        key = (
            r["series"].rsplit("_", 1)[0]
            if r["series"].startswith(("eu_", "us_fbi"))
            else r["series"]
        )
        agg[(r["verdict"], key, r["ours"], r.get("source_newest"))].append(r["city"])
    for (v, key, ours, src), cities in sorted(
        agg.items(), key=lambda x: (x[0][0], x[0][1], str(x[0][2]))
    ):
        lines.append(
            f"| {v.replace('_', ' ')} | `{key}` | {ours or 'none'} | {src or '-'} | "
            f"{', '.join(sorted(set(cities)))} |"
        )
    notes = sorted({(r["series"], r["note"]) for r in rows if r.get("note")})
    if notes:
        lines += ["", "## Notes", ""]
        lines += [f"- `{s}`: {n}." for s, n in notes]
    return "\n".join(lines) + "\n"


def main() -> int:
    out = run()
    print(
        f"late series: {out['late']}; "
        + ", ".join(f"{k} {v}" for k, v in out["by_verdict"].items())
    )
    print(f"wrote {DOC}")
    return 0
