"""The monthly run: move the date, fetch, extend, rebuild, record (Thread 9).

Steps run in order and each records an outcome: ``updated``, ``unchanged``, ``skipped`` (its
secrets are not stored, or nothing is due), or ``failed``. A failed step never stops the run:
the date still moves and the data are still rebuilt, so every voice that is now past its
expected update hides itself even in a month when a source is down. What failed is written to
the run record, and the workflow turns each failure into a GitHub issue.

Only ``build``, ``official-check`` and the checks the workflow runs afterwards (tests, site)
keep the data pull request from merging itself: those are the ones that mean the new files
could be wrong. A failed fetch only means some figures are as old as last month's.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from .. import config
from ..jsonio import dumps

PIPELINE = Path(__file__).resolve().parents[3]
V3 = PIPELINE.parent
DATA = V3 / "data"
STATE = PIPELINE / "state" / "refresh.json"
RUNS = PIPELINE / "runs" / "refresh"
RELEASE = config.CONFIG_DIR / "release.yml"
VOICES = ("official", "news", "search")
# A failure here means the new files may be wrong, so the pull request waits for a person.
BLOCKING = ("build", "official-check", "tests", "site")
LOG_LINES = 60


# ------------------------------------------------------------------ release
def next_version(current: str, today: dt.date) -> str:
    """``YYYY.MM.N``: N counts runs within the month, from 0."""
    y, m, n = current.split(".")
    if (int(y), int(m)) == (today.year, today.month):
        return f"{today.year}.{today.month:02d}.{int(n) + 1}"
    return f"{today.year}.{today.month:02d}.0"


def bump_release(today: dt.date, path: Path = RELEASE) -> tuple[str, str]:
    """Move ``as_of`` to today and step ``data_version``, keeping the file's comments."""
    text = path.read_text(encoding="utf-8")
    current = re.search(r'^data_version:\s*"([^"]+)"', text, re.M).group(1)
    version = next_version(current, today)
    text = re.sub(r"^data_version:.*$", f'data_version: "{version}"', text, count=1, flags=re.M)
    text = re.sub(r"^as_of:.*$", f'as_of: "{today.isoformat()}"', text, count=1, flags=re.M)
    path.write_text(text, encoding="utf-8")
    return version, today.isoformat()


# ------------------------------------------------------------------ helpers
def secret_names() -> list[str]:
    v = config.load("refresh")["voices"]
    return sorted(
        {s for x in v.values() for s in x.get("secrets", []) + x.get("optional_secrets", [])}
    )


# Fields of a service-account key that are not secret and appear in ordinary log lines (the
# project id names every BigQuery table). Every other field is masked on its own.
PUBLIC_FIELDS = {
    "type",
    "project_id",
    "auth_uri",
    "token_uri",
    "auth_provider_x509_cert_url",
    "universe_domain",
}


def _pieces(name: str, val: str) -> list[tuple[str, str]]:
    """What to mask for one secret: the whole value, and for a JSON secret (the service-account
    key) every string field on its own, plus each line and each escaped line of a multi-line
    field such as ``private_key``. A log can show a field without the rest of the key."""
    # Also without the white space around it: a secret saved from a file ends in a line
    # break, every request sends it trimmed, and that is the form a log or an answer shows.
    out = [(val, f"<{name}>"), (val.strip(), f"<{name}>")]
    try:
        doc = json.loads(val)
    except (ValueError, TypeError):
        doc = None
    if isinstance(doc, dict):
        for field, v in doc.items():
            if not isinstance(v, str) or field in PUBLIC_FIELDS:
                continue
            label = f"<{name}.{field}>"
            out.append((v, label))
            out.append((json.dumps(v)[1:-1], label))  # as it appears inside JSON text
            for line in v.splitlines():
                if len(line.strip()) >= 8 and not line.startswith("-----"):
                    out.append((line.strip(), label))
    return out


def redact(text: str) -> str:
    pieces = []
    for name in secret_names():
        val = os.environ.get(name, "")
        if len(val) >= 6:
            pieces += _pieces(name, val)
    # Longest first, so a whole value is masked before the fields inside it.
    for piece, label in sorted(pieces, key=lambda x: -len(x[0])):
        if len(piece) >= 6:
            text = text.replace(piece, label)
    return text


def tail(text: str, n: int = LOG_LINES) -> str:
    return "\n".join(redact(text).rstrip().splitlines()[-n:])


def sh(*args: str) -> tuple[int, str]:
    """Run ``python -m och_pipeline <args>`` in the pipeline folder; return code and output."""
    p = subprocess.run(
        [sys.executable, "-m", "och_pipeline", *args],
        cwd=PIPELINE,
        capture_output=True,
        text=True,
        check=False,
    )
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def snapshot_hashes() -> dict:
    from ..official import build as official_build  # noqa: PLC0415

    return official_build.snapshot_hashes()


def status_published(path: Path = DATA / "status.json") -> dict[str, bool]:
    """``city/voice[/issue]`` -> published, from a status.json."""
    if not path.exists():
        return {}
    s = json.loads(path.read_text(encoding="utf-8"))
    out = {}
    for cid, c in s["cities"].items():
        for issue, x in (c.get("official") or {}).items():
            out[f"{cid}/official/{issue}"] = bool(x["published"])
        for voice in ("news", "search"):
            if voice in c:
                out[f"{cid}/{voice}"] = bool(c[voice]["published"])
    return out


def load_state() -> dict:
    if STATE.exists():
        return json.loads(STATE.read_text(encoding="utf-8"))
    return {"last_run": None, "data_version": None, "voices": {}}


# ------------------------------------------------------------------ steps
def step(name: str, outcome: str, summary: str, log: str = "") -> dict:
    # The summary is masked as the log is. It can carry words that came back from a site a
    # key was sent to (a refused key's answer, an error's text), and it goes into the run's
    # record, its issue and the data pull request.
    return {"step": name, "outcome": outcome, "summary": redact(summary), "log": tail(log)}


def missing_secrets(voice: str) -> list[str]:
    need = config.load("refresh")["voices"][voice].get("secrets", [])
    return [s for s in need if not os.environ.get(s)]


def _keys_said(word: str, log: str) -> list[str]:
    """Each key the key check printed `word` for, with what the site answered in brackets
    where the line gives it. The answer is a site's words, so it is cut down to a short plain
    line before it goes into a summary (see ``official/http.py``)."""
    from ..official.http import plain  # noqa: PLC0415

    out = []
    for key, rest in re.findall(rf"^(\w+_KEY): {word}\b(.*)$", log, re.M):
        how = plain(redact(rest))
        out.append(f"{key} ({how})" if how else key)
    return out


def run_official() -> dict:
    before = snapshot_hashes()
    code_k, log_k = sh("official", "keys")
    code, log = sh("official", "fetch")
    log = log_k + "\n" + log
    fails = [int(x) for x in re.findall(r"(\d+) failed download", log)]
    changed = snapshot_hashes() != before
    # With the answer the check got, so the issue says it even when the log's last lines do not.
    # A key is named whatever follows the word on its line: this is the only place the step
    # learns of a refused key (the key check's exit code is not read).
    refused = _keys_said("REFUSED", log_k)
    # A site that did not answer the key check (busy, down) has not refused the key. If the
    # downloads that need the key then fail, they are counted below as any other.
    silent = _keys_said("NO ANSWER", log_k)
    # One program checks the three keys: if it stops at one, the others were never tried.
    stopped = code_k != 0 and "Traceback (most recent call last)" in log_k
    untried = f"the key check got no answer for: {', '.join(silent)}"
    if code != 0 or sum(fails) or refused or stopped:
        why = []
        if refused:
            why.append("refused keys: " + ", ".join(refused))
        if stopped:
            why.append("the key check stopped with an error before it finished")
        if sum(fails):
            why.append(f"{sum(fails)} failed download(s)")
        if code != 0:
            why.append(f"fetch exited {code}")
        if silent:
            why.append(untried)
        return step(
            "official",
            "failed",
            "; ".join(why) + (" (some sources updated)" if changed else ""),
            log,
        )
    unset = re.findall(r"^(\w+_KEY): not set", log_k, re.M)
    note = f" (not set, sources left as they were: {', '.join(unset)})" if unset else ""
    note += f" ({untried})" if silent else ""
    return step(
        "official", "updated" if changed else "unchanged", "fetched every source" + note, log
    )


def run_news(as_of: str) -> dict:
    missing = missing_secrets("news")
    if missing:
        return step(
            "news",
            "skipped",
            "not run in GitHub Actions: secrets not stored: " + ", ".join(missing),
        )
    from . import news_monthly  # noqa: PLC0415

    try:
        # Every run proves the keys, so a revoked key or a missing role is found the month
        # it breaks, not the month news next needs it.
        keys = news_monthly.check_keys()
        r = news_monthly.run(as_of)
    except news_monthly.Skip as e:
        return step("news", "unchanged", f"{e}; {keys}")
    except Exception as e:  # noqa: BLE001  (any failure becomes an issue, never a crash)
        import traceback  # noqa: PLC0415

        return step("news", "failed", f"{type(e).__name__}: {e}", traceback.format_exc())
    return step(
        "news",
        "updated",
        f"added {', '.join(r['months'])} for {r['cities']} cities, {r['items']} items labeled "
        f"(BigQuery ${r['bigquery_usd']:.2f}, labeling ${r['label_usd']:.2f})",
    )


def search_months(staged: Path | None = None) -> list[str]:
    """The last month each staged search file covers, one per city; empty when nothing is
    staged."""
    from ..search import config as search_config

    folder = staged or search_config.STAGED_DIR
    return sorted(
        json.loads(f.read_text(encoding="utf-8"))["months"][-1] for f in folder.glob("*.json")
    )


def _month_no(month: str) -> int:
    y, m = (int(x) for x in month[:7].split("-"))
    return y * 12 + m - 1


# The Mac job pulls the month before the run's month from the 3rd on (UTC), so on a refresh
# day search is normally one or two months behind and catching up. More than two months behind
# means a whole month's pulls never arrived (the Mac was off, or Google blocked it all month).
# Search still shows then, and hides at the next refresh unless new pulls arrive first: this
# is the warning that comes one month before that.
SEARCH_BEHIND_MONTHS = 2


def run_search(as_of: str, staged: Path | None = None) -> dict:
    # Google Trends refuses cloud addresses, so pulls run on Cayden's Mac: an hourly launchd
    # job (tools/trends/monthly.sh) pulls, stages, rebuilds and merges its own data pull
    # request. This step pulls nothing. It only checks that the job's pulls are arriving.
    last = search_months(staged)
    code, log = sh("search", "status")
    plan = log.strip().splitlines()[0] if log.strip() else ""
    if not last:
        return step("search", "failed", "no search is staged in v3/pipeline/staged/search/", log)
    newest = last[-1]
    behind = _month_no(as_of) - _month_no(newest)
    if behind > SEARCH_BEHIND_MONTHS:
        return step(
            "search",
            "failed",
            f"search ends in {newest}, {behind} months before this run: the Mac job's pulls "
            "have not arrived",
            f"search pulls have not arrived; newest month {newest}; plan: {plan}\n{log}",
        )
    older = sum(m < newest for m in last)
    return step(
        "search",
        "skipped",
        "not run in GitHub Actions (Google Trends refuses cloud addresses); the Mac job pulls "
        f"and merges its own pull request. Newest month {newest}; {older} of {len(last)} "
        f"cities are on an earlier month's pulls. Pull plan: {plan}",
    )


JUMPS = PIPELINE / "runs" / "official" / "jumps.json"


def held_back(path: Path | None = None) -> dict[str, list[str]] | None:
    """Each series a flagged move with no verdict holds back, as "file (role)", with its moves.
    Nothing where there is no report yet. None for a report that cannot be read: it only feeds
    an issue, so reading it never stops a run."""
    path = path or JUMPS
    if not path.exists():
        return {}
    out: dict[str, list[str]] = {}
    try:
        for f in json.loads(path.read_text(encoding="utf-8"))["flags"]:
            if f.get("holds_back"):
                out.setdefault(f"{f['file']} ({f['role']})", []).append(str(f["move"]))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
    return {series: sorted(moves) for series, moves in sorted(out.items())}


def run_jumps(state: dict) -> dict:
    """A move the jump screen flags holds its series back until someone checks the source and
    records a verdict (config/official/jumps.yml). The build does that by itself, so the series
    hides, and nothing else would say so: this step fails, without holding the data back,
    while a series is held back that was not before.

    ``state["jumps_known"]`` is the series held back already: at first those held before the
    first run with this step, which stay with the official-data work. A series is known by its
    file and role, not by its figures, which publishers revise. One that is shown again leaves
    the list, so a later jump in it is said. The step is written down whenever the build ran,
    failed or not: an issue closes only when its step ran and passed."""
    held = held_back()
    if held is None:
        return step("jumps", "failed", "the jump report could not be read")
    known = [series for series in state.get("jumps_known") or [] if series in held]
    state["jumps_known"] = known
    new = {series: moves for series, moves in held.items() if series not in known}
    if not new:
        return step("jumps", "unchanged", "no new jump holds a series back")
    return step(
        "jumps",
        "failed",
        f"{len(new)} series held back by a new jump until a verdict is recorded",
        "\n".join(f"{series}: {move}" for series, moves in new.items() for move in moves),
    )


def run_build() -> dict:
    code, log = sh("build")
    if code == 0:
        code2, log2 = sh("validate")
        code, log = code2, log + "\n" + log2
    if code != 0:
        return step("build", "failed", "build or contract validation failed", log)
    # The search pull plan follows which official figures are published (search/plan.py): a
    # set's own request is asked for only where it has one to stand beside. This run is what
    # changes those, so it writes the plan again, as it does the other files the pipeline
    # derives from the data. Left as it was, the plan file fails this run's own tests
    # whenever a figure with a search request joins or leaves.
    # The jump report too: a month's figures can raise a new flag (Baltimore's crime in the
    # January 2027 rehearsal), and the build already holds that series back; the report the
    # tests compare against has to say so.
    for extra in (
        ("official", "coverage"),
        ("official", "stale"),
        ("official", "jumps"),
        ("search", "plan"),
    ):
        c, lg = sh(*extra)
        log += "\n" + lg
        if c != 0:
            return step("build", "failed", f"`{' '.join(extra)}` failed", log)
    return step("build", "updated", "data rebuilt and valid", log)


NOT_READ = re.compile(r"^\s*(\S+): source did not answer; checked (\d+) values", re.M)
BEHIND = re.compile(r"^\s*(\S+): (\d+) value\(s\) changed at the source on a download", re.M)


def run_check() -> dict:
    code, log = sh("official", "check")
    if code != 0 and "Traceback (most recent call last)" in log:
        # It compared nothing it did not print, so it cannot say a value changed.
        said = "the check stopped with an error before it finished"
        return step("official-check", "failed", said, log)
    if code != 0:
        return step("official-check", "failed", "values no longer match the publishers", log)
    # A source that did not answer fails nothing, but "ten values match" is not true of it.
    # Nor of a source whose figures changed on a download this run could not get again: the
    # check set those aside (official/check.py), and the summary says how many.
    not_read = [f"{name} ({n} checked)" for name, n in NOT_READ.findall(log)]
    behind = [f"{name} ({n})" for name, n in BEHIND.findall(log)]
    if not_read or behind:
        said = "every value read matches"
        if not_read:
            said += "; could not be read this time: " + ", ".join(not_read)
        if behind:
            said += (
                "; changed at the publisher on a download this run could not download again, "
                "so still last month's: " + ", ".join(behind)
            )
        return step("official-check", "unchanged", said, log)
    return step("official-check", "unchanged", "ten random values per source match", log)


# ------------------------------------------------------------------ the run
def run(today: dt.date) -> dict:
    before = status_published()
    version, as_of = bump_release(today)
    steps = [step("release", "updated", f"as_of {as_of}, data version {version}")]
    steps.append(run_official())
    steps.append(run_news(as_of))
    steps.append(run_search(as_of))

    state = load_state()
    state["last_run"] = as_of
    state["data_version"] = version
    for s in steps:
        if s["step"] in VOICES:
            v = state["voices"].setdefault(s["step"], {"last_updated": None})
            v["this_run"] = s["outcome"]
            if s["outcome"] == "updated" or "(some sources updated)" in s["summary"]:
                v["last_updated"] = as_of
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(dumps(state), encoding="utf-8")

    if "jumps_known" not in state:
        # What is held back before this run's figures. If the stored report cannot be read,
        # nothing is known, and the step names every held series once the build has run.
        state["jumps_known"] = sorted(held_back() or {})
        STATE.write_text(dumps(state), encoding="utf-8")
    steps.append(run_build())
    if steps[-1]["outcome"] != "failed":
        steps.append(run_jumps(state))
        STATE.write_text(dumps(state), encoding="utf-8")
        steps.append(run_check())
    after = status_published()
    record = {
        "data_version": version,
        "as_of": as_of,
        "steps": steps,
        "checks": {},
        "changes": {
            "now_hidden": sorted(k for k, v in after.items() if not v and before.get(k)),
            "now_shown": sorted(k for k, v in after.items() if v and not before.get(k, False)),
        },
    }
    write_record(record)
    return record


def record_path(version: str) -> Path:
    return RUNS / f"{version}.json"


def write_record(record: dict) -> Path:
    RUNS.mkdir(parents=True, exist_ok=True)
    p = record_path(record["data_version"])
    p.write_text(dumps(record), encoding="utf-8")
    return p


def latest_record() -> dict:
    files = sorted(RUNS.glob("*.json"), key=lambda p: [int(x) for x in p.stem.split(".")])
    if not files:
        raise SystemExit("no refresh record in runs/refresh/")
    return json.loads(files[-1].read_text(encoding="utf-8"))


def failed(record: dict) -> list[dict]:
    out = [s for s in record["steps"] if s["outcome"] == "failed"]
    for name, c in record.get("checks", {}).items():
        if c["outcome"] == "failed":
            out.append(
                {"step": name, "outcome": "failed", "summary": c["summary"], "log": c["log"]}
            )
    return out


def blocked(record: dict) -> list[str]:
    return [s["step"] for s in failed(record) if s["step"] in BLOCKING]
