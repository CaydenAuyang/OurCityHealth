"""Turn a run record into a data pull request and failure issues (Thread 9).

Uses the GitHub REST API with the workflow's ``GITHUB_TOKEN``. One open issue per failing
step, titled ``Monthly refresh: <step> failed``: a repeat failure adds a comment to the open
issue instead of opening another, and a step that passes again closes its issue with a note.
Issues carry the label ``refresh`` and are assigned to the maintainer, so GitHub emails him.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from collections.abc import Callable

from . import fixes
from . import runner as RN

LABEL = "refresh"
API = "https://api.github.com"

Http = Callable[[str, str, dict | None], tuple[int, dict | list]]


def http(method: str, path: str, body: dict | None = None) -> tuple[int, dict | list]:
    token = os.environ["GITHUB_TOKEN"]
    req = urllib.request.Request(
        API + path,
        method=method,
        data=None if body is None else json.dumps(body).encode(),
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "och-refresh",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, json.loads(raw)
        except json.JSONDecodeError:
            return e.code, {"message": raw.decode("utf-8", "replace")[:500]}


# ------------------------------------------------------------------ text
def title(step: str) -> str:
    return f"Monthly refresh: {step} failed"


def issue_body(s: dict, record: dict, run_url: str, pr_url: str | None) -> str:
    f = fixes.lookup(s["step"], s["summary"] + "\n" + s["log"])
    todo = "\n".join(f"{i}. {t}" for i, t in enumerate(f.todo, 1))
    lines = [
        f"**What broke.** {f.broke}",
        "",
        f"`{s['step']}`: {s['summary']}",
        "",
        f"**What it means for the site.** {f.effect}",
        "",
        f"**What to do.**\n{todo}",
    ]
    if f.claude:
        lines += [
            "",
            "If code has to change, paste this into the OurCityHealth project:",
            "",
            "> " + fixes.claude_prompt(s["step"], f"data version {record['data_version']}"),
        ]
    lines += [
        "",
        f"Run: {run_url}" + (f" · Data pull request: {pr_url}" if pr_url else ""),
        "",
        "<details><summary>Log (last lines, secrets removed)</summary>",
        "",
        "```",
        s["log"] or "(no log)",
        "```",
        "</details>",
        "",
        "This issue closes itself when the step passes again.",
    ]
    return "\n".join(lines)


def pr_body(
    record: dict, run_url: str, will_merge: bool, blocked: list[str], base: str = "v3"
) -> str:
    rows = ["| Step | Outcome | Detail |", "| :-- | :-- | :-- |"]
    for s in record["steps"]:
        rows.append(f"| {s['step']} | {s['outcome']} | {s['summary']} |")
    for name, c in record.get("checks", {}).items():
        rows.append(f"| {name} | {c['outcome']} | {c['summary']} |")
    ch = record["changes"]

    def lst(xs: list[str]) -> str:
        return (
            ", ".join(f"`{x}`" for x in xs[:40])
            + (f" and {len(xs) - 40} more" if len(xs) > 40 else "")
            if xs
            else "none"
        )

    merge = (
        "This pull request merges itself: every check passed and it changes only data files."
        if will_merge
        else "This pull request waits for a person: "
        + (
            "a check that guards the data failed (" + ", ".join(blocked) + ")."
            if blocked
            else "it goes into a working branch, not v3 or main (config/refresh.yml merge_into)."
            if base not in RN.config.load("refresh")["merge_into"]
            else "it is set not to merge itself, or it changes files that are not data."
        )
    )
    return "\n".join(
        [
            f"Monthly data refresh, data version **{record['data_version']}**, as of "
            f"{record['as_of']}. Opened by the scheduled run: {run_url}",
            "",
            merge,
            "",
            *rows,
            "",
            f"**Now hidden** (stale or failing a gate this month): {lst(ch['now_hidden'])}",
            "",
            f"**Now shown:** {lst(ch['now_shown'])}",
            "",
            "Failures each have an issue labeled `refresh`. To roll this data back, revert the "
            "merge commit; the record of this run is "
            f"`v3/pipeline/runs/refresh/{record['data_version']}.json`.",
        ]
    )


# ------------------------------------------------------------------ issues
def ensure_label(repo: str, call: Http) -> None:
    call(
        "POST",
        f"/repos/{repo}/labels",
        {"name": LABEL, "color": "b60205", "description": "Opened by the monthly data refresh"},
    )  # 422 when it exists: fine


def open_issues(repo: str, call: Http) -> dict[str, dict]:
    code, items = call("GET", f"/repos/{repo}/issues?state=open&labels={LABEL}&per_page=100", None)
    if code != 200:
        raise RuntimeError(f"listing issues: HTTP {code} {items}")
    return {i["title"]: i for i in items if "pull_request" not in i}


def sync_issues(
    repo: str, record: dict, run_url: str, pr_url: str | None, maintainer: str, call: Http = http
) -> dict:
    ensure_label(repo, call)
    have = open_issues(repo, call)
    bad = {s["step"]: s for s in RN.failed(record)}
    done = {"opened": [], "commented": [], "closed": []}
    for name, s in bad.items():
        body = issue_body(s, record, run_url, pr_url)
        t = title(name)
        if t in have:
            n = have[t]["number"]
            call("POST", f"/repos/{repo}/issues/{n}/comments", {"body": "Failed again.\n\n" + body})
            done["commented"].append(n)
        else:
            code, r = call(
                "POST",
                f"/repos/{repo}/issues",
                {"title": t, "body": body, "labels": [LABEL], "assignees": [maintainer]},
            )
            if code not in (200, 201):
                raise RuntimeError(f"opening issue: HTTP {code} {r}")
            done["opened"].append(r["number"])
    ran = {s["step"] for s in record["steps"] if s["outcome"] != "skipped"} | set(record["checks"])
    for t, i in have.items():
        step_name = t.removeprefix("Monthly refresh: ").removesuffix(" failed")
        if step_name in ran and step_name not in bad:
            call(
                "POST",
                f"/repos/{repo}/issues/{i['number']}/comments",
                {"body": f"Passed in the run for data version {record['data_version']}: {run_url}"},
            )
            call("PATCH", f"/repos/{repo}/issues/{i['number']}", {"state": "closed"})
            done["closed"].append(i["number"])
    return done


# ------------------------------------------------------------------ pull request
def only_data(repo: str, n: int, prefixes: list[str], call: Http) -> bool:
    """Every changed file is data. A refresh rewrites hundreds of files (each carries the
    date), so every page of the list is read; GitHub lists at most 3,000."""
    names: list[str] = []
    for page in range(1, 31):
        code, files = call("GET", f"/repos/{repo}/pulls/{n}/files?per_page=100&page={page}", None)
        if code != 200:
            return False
        names += [f["filename"] for f in files]
        if len(files) < 100:
            break
    else:
        return False  # more than GitHub lists: let a person look

    # A folder is named with its slash and takes in everything under it. A file is taken in
    # by its whole name: "plan.json" is not "plan.json.sh".
    def is_data(name: str) -> bool:
        return any(name.startswith(p) if p.endswith("/") else name == p for p in prefixes)

    return bool(names) and all(is_data(x) for x in names)


def publish(repo: str, head: str, base: str, record: dict, run_url: str, call: Http = http) -> dict:
    cfg = RN.config.load("refresh")
    maintainer = cfg.get("maintainer", "CaydenAuyang")
    blocked = RN.blocked(record)
    # A tagged run on a working branch only shows its pull request; it never merges into it.
    allowed = (
        bool(cfg["auto_merge"])
        and base in cfg["merge_into"]
        and (base != "main" or bool(cfg["auto_merge_main"]))
    )
    title_ = f"Data refresh {record['data_version']} (as of {record['as_of']})"
    code, pr = call(
        "POST",
        f"/repos/{repo}/pulls",
        {
            "title": title_,
            "head": head,
            "base": base,
            "body": pr_body(record, run_url, False, blocked, base),
        },
    )
    out: dict = {"pr": None, "merged": False}
    if code not in (200, 201):
        msg = pr.get("message", "") + json.dumps(pr.get("errors", ""))
        record["checks"]["publish"] = {
            "outcome": "failed",
            "summary": f"could not open the pull request (HTTP {code})",
            "log": msg,
        }
        out["issues"] = sync_issues(repo, record, run_url, None, maintainer, call)
        return out
    n, url = pr["number"], pr["html_url"]
    out["pr"] = url
    call("POST", f"/repos/{repo}/issues/{n}/assignees", {"assignees": [maintainer]})
    will_merge = allowed and not blocked and only_data(repo, n, cfg["data_paths"], call)
    call(
        "PATCH",
        f"/repos/{repo}/pulls/{n}",
        {"body": pr_body(record, run_url, will_merge, blocked, base)},
    )
    if will_merge:
        # A plain message: no "[official:" or "[refresh]" tag, which would start a tagged job.
        code, r = call(
            "PUT",
            f"/repos/{repo}/pulls/{n}/merge",
            {
                "merge_method": "squash",
                "commit_title": f"Data refresh {record['data_version']} (#{n})",
                "commit_message": f"Monthly data refresh as of {record['as_of']}. Run: {run_url}",
            },
        )
        if code == 200 and r.get("merged"):
            out["merged"] = True
            out["sha"] = r.get("sha")
            # The data version as a tag, so any month's data can be found and restored.
            call(
                "POST",
                f"/repos/{repo}/git/refs",
                {"ref": f"refs/tags/data-{record['data_version']}", "sha": r.get("sha")},
            )
        else:
            record["checks"]["publish"] = {
                "outcome": "failed",
                "summary": f"could not merge the data pull request (HTTP {code})",
                "log": json.dumps(r)[:2000],
            }
    record["checks"].setdefault(
        "publish", {"outcome": "passed", "summary": "pull request opened", "log": ""}
    )
    out["issues"] = sync_issues(repo, record, run_url, url, maintainer, call)
    return out
