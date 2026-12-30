"""The monthly refresh (Thread 9): release bump, stale rule, failure issues, data pull request."""

from __future__ import annotations

import csv
import datetime as dt
import gzip
import json

import pytest

from och_pipeline import freshness
from och_pipeline.refresh import fixes, github, news_monthly, runner


# ------------------------------------------------------------------ release
def test_next_version_counts_runs_within_a_month():
    assert runner.next_version("2026.12.0", dt.date(2026, 12, 9)) == "2026.12.1"
    assert runner.next_version("2026.12.4", dt.date(2027, 1, 3)) == "2027.01.0"


def test_bump_keeps_comments(tmp_path):
    p = tmp_path / "release.yml"
    p.write_text('# keep me\ndata_version: "2026.12.0"\n# and me\nas_of: "2026-12-07"\n')
    assert runner.bump_release(dt.date(2027, 1, 3), p) == ("2027.01.0", "2027-01-03")
    assert p.read_text() == '# keep me\ndata_version: "2027.01.0"\n# and me\nas_of: "2027-01-03"\n'


# ------------------------------------------------------------------ stale rule
def test_monthly_freshness_uses_the_grace():
    # November news is expected by the end of January (one month plus a one-month lag);
    # with the one-month grace it hides only after the end of February.
    f = freshness.monthly("2027-02-28", "2026-11", 1, 1)
    assert f["expected_next_by"] == "2027-01-31" and not f["stale"]
    assert freshness.monthly("2027-03-01", "2026-11", 1, 1)["stale"]


def test_a_stale_voice_hides_every_category():
    doc = {
        "published": True,
        "gate": {"passes": True, "checks": [{"id": "outlets", "passes": True}]},
        "categories": {"economy": {"published": True}, "housing": {"published": False}},
    }
    freshness.apply(doc, {"stale": True})
    assert doc["published"] is False and doc["gate"]["passes"] is False
    assert not any(c["published"] for c in doc["categories"].values())
    assert [c["id"] for c in doc["gate"]["checks"]] == ["outlets", "fresh"]
    # applying twice keeps one fresh check
    freshness.apply(doc, {"stale": False})
    assert [c["id"] for c in doc["gate"]["checks"]] == ["outlets", "fresh"]


def test_a_fresh_voice_is_left_as_its_gates_decided():
    doc = {"published": True, "gate": {"passes": True, "checks": []}, "categories": {}}
    freshness.apply(doc, {"stale": False})
    assert doc["published"] is True and doc["gate"]["passes"] is True


# ------------------------------------------------------------------ fixes
def test_fixes_name_the_exact_secret():
    f = fixes.lookup("official", "BLS_API_KEY: REFUSED (HTTP 400)\nus: 0 failed download(s)")
    assert "BLS_API_KEY" in f.broke and any("registrationEngine" in t for t in f.todo)
    f = fixes.lookup("news", "google.auth.exceptions.RefreshError: invalid_grant")
    assert "OCH_GCP_SA_JSON" in f.broke
    f = fixes.lookup(
        "publish", "GitHub Actions is not permitted to create or approve pull requests"
    )
    assert any("Allow GitHub Actions" in t for t in f.todo)


def test_every_step_has_a_catch_all():
    for step in ("official", "official-check", "news", "search", "build", "tests", "site"):
        f = fixes.lookup(step, "something nobody expected")
        assert f.broke and f.effect and f.todo


def test_logs_lose_secret_values(monkeypatch):
    monkeypatch.setenv("BLS_API_KEY", "abcdef123456")
    assert (
        runner.tail("url?registrationkey=abcdef123456 ok") == "url?registrationkey=<BLS_API_KEY> ok"
    )


# ------------------------------------------------------------------ news without secrets
def test_news_is_skipped_not_failed_without_its_secrets(monkeypatch):
    monkeypatch.delenv("OCH_GCP_SA_JSON", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    s = runner.run_news("2027-01-03")
    assert s["outcome"] == "skipped" and "OCH_GCP_SA_JSON" in s["summary"]


def test_new_months_run_to_the_last_full_month():
    assert news_monthly.new_months(["2026-10", "2026-11"], "2027-01-03") == ["2026-12"]
    assert news_monthly.new_months(["2026-11"], "2026-12-09") == []


def _gz(path, header, rows):
    with gzip.open(path, "wt", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)


def test_merge_replaces_only_the_new_months(tmp_path, monkeypatch):
    monkeypatch.setattr(news_monthly, "INPUTS", tmp_path)
    _gz(
        tmp_path / "counts.csv.gz",
        ["city", "outlet", "month", "category", "n"],
        [["a", "o1", "2026-11", "economy", 5], ["a", "o1", "2026-12", "economy", 99]],
    )
    _gz(
        tmp_path / "volume.csv.gz",
        ["city", "outlet", "month", "n_pulled", "n_after_filter"],
        [["a", "o1", "2026-11", 10, 9]],
    )
    meta = {
        "months": ["2026-11"],
        "window": ["2026-11", "2026-11"],
        "retrieved_between": ["2026-12-07", "2026-12-07"],
        "labeling": {"items_labeled": 5},
    }
    (tmp_path / "meta.json").write_text(json.dumps(meta))
    labeled = [
        {"city": "a", "outlet": "o1", "month": "2026-12", "category": "economy"},
        {"city": "a", "outlet": "o1", "month": "2026-12", "category": "housing"},
    ]
    vol = [{"city": "a", "outlet": "o1", "month": "2026-12", "n_pulled": 3, "n_after_filter": 2}]
    out = news_monthly.merge_into_inputs(labeled, vol, ["2026-12"], ["a"], "2027-01-03")
    assert out == {"months": ["2026-12"], "items": 2, "cities": 1}
    with gzip.open(tmp_path / "counts.csv.gz", "rt") as fh:
        rows = list(csv.DictReader(fh))
    assert [(r["month"], r["category"], r["n"]) for r in rows] == [
        ("2026-11", "economy", "5"),
        ("2026-12", "economy", "1"),
        ("2026-12", "housing", "1"),
    ]
    m = json.loads((tmp_path / "meta.json").read_text())
    assert m["months"] == ["2026-11", "2026-12"] and m["window"] == ["2026-11", "2026-12"]
    assert m["retrieved_between"] == ["2026-12-07", "2027-01-03"]
    assert m["labeling"]["items_labeled"] == 7


# ------------------------------------------------------------------ GitHub
class FakeGitHub:
    def __init__(self, files=("v3/data/status.json",), open_titles=(), pr_code=201):
        self.calls = []
        self.files = list(files)
        self.open = [{"number": 100 + i, "title": t} for i, t in enumerate(open_titles)]
        self.pr_code = pr_code

    def __call__(self, method, path, body):
        self.calls.append((method, path, body))
        if method == "GET" and "/issues?" in path:
            return 200, self.open
        if method == "GET" and "/files?per_page=100&page=" in path:
            page = int(path.rsplit("=", 1)[1])
            chunk = self.files[(page - 1) * 100 : page * 100]
            return 200, [{"filename": f} for f in chunk]
        if method == "POST" and path.endswith("/pulls"):
            if self.pr_code != 201:
                return self.pr_code, {
                    "message": "GitHub Actions is not permitted to create or approve pull requests."
                }
            return 201, {"number": 7, "html_url": "https://example.test/pull/7"}
        if method == "PUT" and path.endswith("/merge"):
            return 200, {"merged": True, "sha": "abc"}
        if method == "POST" and path.endswith("/issues"):
            return 201, {"number": 200}
        return 200, {}

    def did(self, method, suffix):
        return [c for c in self.calls if c[0] == method and c[1].endswith(suffix)]


def record(failed_step=None, check_fail=None):
    steps = [
        {"step": s, "outcome": "updated", "summary": "ok", "log": ""}
        for s in ("release", "official", "build")
    ]
    steps.append({"step": "news", "outcome": "skipped", "summary": "secrets", "log": ""})
    if failed_step:
        steps.append({"step": failed_step, "outcome": "failed", "summary": "boom", "log": "x"})
    checks = {"tests": {"outcome": "passed", "summary": "passed", "log": ""}}
    if check_fail:
        checks[check_fail] = {"outcome": "failed", "summary": "failed", "log": "y"}
    return {
        "data_version": "2027.01.0",
        "as_of": "2027-01-03",
        "steps": steps,
        "checks": checks,
        "changes": {"now_hidden": ["hong-kong/news"], "now_shown": []},
    }


def test_clean_run_opens_merges_and_tags():
    gh = FakeGitHub()
    out = github.publish("o/r", "refresh/data-2027.01.0", "v3", record(), "run", call=gh)
    assert out["pr"] and out["merged"]
    assert gh.did("POST", "/git/refs")[0][2]["ref"] == "refs/tags/data-2027.01.0"
    msg = gh.did("PUT", "/merge")[0][2]
    assert "[official:" not in json.dumps(msg) and "[refresh]" not in json.dumps(msg)
    assert not gh.did("POST", "/issues")


def test_a_failed_fetch_still_merges_and_opens_one_issue():
    gh = FakeGitHub()
    out = github.publish("o/r", "h", "v3", record(failed_step="official"), "run", call=gh)
    assert out["merged"]  # old figures stay valid; merging lets stale ones hide
    opened = gh.did("POST", "/issues")
    assert len(opened) == 1 and opened[0][2]["title"] == "Monthly refresh: official failed"
    assert opened[0][2]["assignees"] == ["CaydenAuyang"]


def test_a_failed_site_check_keeps_the_pull_request_open():
    gh = FakeGitHub()
    out = github.publish("o/r", "h", "v3", record(check_fail="site"), "run", call=gh)
    assert out["pr"] and not out["merged"] and not gh.did("PUT", "/merge")


def test_code_changes_never_merge_themselves():
    gh = FakeGitHub(files=["v3/data/status.json", "v3/site/src/pages/index.astro"])
    assert not github.publish("o/r", "h", "v3", record(), "run", call=gh)["merged"]


@pytest.mark.parametrize("on", [False, True])
def test_main_needs_its_own_switch(monkeypatch, on):
    real = github.RN.config.load

    def load(name):
        cfg = real(name)
        return {**cfg, "auto_merge_main": on} if name == "refresh" else cfg

    monkeypatch.setattr(github.RN.config, "load", load)
    gh = FakeGitHub()
    assert github.publish("o/r", "h", "main", record(), "run", call=gh)["merged"] is on


def test_main_merges_itself_since_launch():
    """Turned on at launch (Cayden, 2026-12-13), so a month's data reaches the live site."""
    assert runner.config.load("refresh")["auto_merge_main"] is True


def test_repeat_failure_comments_and_a_pass_closes():
    gh = FakeGitHub(
        open_titles=["Monthly refresh: official failed", "Monthly refresh: news failed"]
    )
    github.publish("o/r", "h", "v3", record(failed_step="official"), "run", call=gh)
    assert gh.did("POST", "/issues/100/comments") and not gh.did("POST", "/issues")
    # news was skipped (no secrets), so its open issue is left alone
    assert not gh.did("PATCH", "/issues/101")


def test_a_passing_step_closes_its_issue():
    gh = FakeGitHub(open_titles=["Monthly refresh: build failed"])
    github.publish("o/r", "h", "v3", record(), "run", call=gh)
    assert gh.did("PATCH", "/issues/100")[0][2] == {"state": "closed"}


def test_refused_pull_request_opens_an_issue_with_the_setting():
    gh = FakeGitHub(pr_code=403)
    out = github.publish("o/r", "h", "v3", record(), "run", call=gh)
    assert out["pr"] is None
    body = gh.did("POST", "/issues")[0][2]["body"]
    assert "Allow GitHub Actions to create and approve pull requests" in body


@pytest.mark.parametrize("step", ["official", "news", "build", "site"])
def test_issue_body_has_the_three_parts(step):
    s = {"step": step, "outcome": "failed", "summary": "boom", "log": "trace"}
    body = github.issue_body(s, record(), "https://run", None)
    for part in ("**What broke.**", "**What it means for the site.**", "**What to do.**"):
        assert part in body


# ------------------------------------------------------------------ news month, end to end
class FakeBigQuery:
    """Writes a two-outlet sample for December for each labeled city."""

    def __init__(self, panels):
        self.panels = panels

    def download(self, table, out):
        if table.endswith("sample_refresh"):
            header = ["city", "akey", "outlet", "month", "pdate", "url", "lang", "themes40"]
            rows = [
                [
                    c,
                    f"{c}/{o['id']}/{i}",
                    o["id"],
                    "2026-12",
                    "2026-12-05",
                    f"https://x.test/{c}/{o['id']}/rent-rises-{i}",
                    "en",
                    "ECON",
                ]
                for c, outs in self.panels.items()
                for o in outs[:2]
                for i in range(3)
            ]
        else:
            header = ["city", "outlet", "month", "n_pulled", "n_after_filter"]
            rows = [
                [c, o["id"], "2026-12", 40, 30] for c, outs in self.panels.items() for o in outs[:2]
            ]
        _gz(out, header, rows)
        return len(rows)


class FakeBatches:
    def __init__(self):
        self.reqs = []
        self.polls = 0

    def __call__(self, method, url, headers, body):
        if method == "POST":
            self.reqs = body["requests"]
            return 200, json.dumps({"id": "b1", "processing_status": "in_progress"}).encode()
        if url.endswith("/b1"):
            self.polls += 1
            st = "ended" if self.polls > 1 else "in_progress"
            # The API's results address is on its own host (the key goes with it).
            return 200, json.dumps(
                {"processing_status": st, "results_url": url + "/results"}
            ).encode()
        lines = []
        for r in self.reqs:
            n = r["params"]["messages"][0]["content"].count("\n")
            text = json.dumps([f"{i}:housing:negative" for i in range(1, n + 1)])
            lines.append(
                json.dumps(
                    {
                        "custom_id": r["custom_id"],
                        "result": {
                            "type": "succeeded",
                            "message": {
                                "model": "m",
                                "usage": {"input_tokens": 10, "output_tokens": 5},
                                "content": [{"type": "text", "text": text}],
                            },
                        },
                    }
                )
            )
        return 200, "\n".join(lines).encode()


def test_news_month_end_to_end(tmp_path, monkeypatch):
    import shutil

    from och_pipeline.news import run as R

    src = news_monthly.INPUTS
    inputs = tmp_path / "inputs"
    shutil.copytree(src, inputs)
    monkeypatch.setattr(news_monthly, "INPUTS", inputs)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    monkeypatch.setattr(R, "guarded", lambda *a, **k: (None, 0))
    monkeypatch.setattr(R, "_log_model_cost", lambda *a, **k: None)
    panels = json.loads((inputs / "panels.json").read_text())
    fb = FakeBatches()
    slept = []
    out = news_monthly.run(
        "2027-01-03",
        client=FakeBigQuery(panels),
        http_fn=fb,
        sleep=slept.append,
        work=tmp_path / "work",
    )
    # The fake writes three items for each of a city's first two outlets.
    n = sum(3 * min(2, len(outs)) for outs in panels.values())
    # Cities whose every outlet left the panel on review have nothing to pull.
    with_outlets = sum(1 for outs in panels.values() if outs)
    assert out["months"] == ["2026-12"] and out["items"] == n and out["cities"] == with_outlets
    assert len(slept) == 1  # waited once for the batch
    with gzip.open(inputs / "counts.csv.gz", "rt") as fh:
        dec = [r for r in csv.DictReader(fh) if r["month"] == "2026-12"]
    assert sum(int(r["n"]) for r in dec) == n and {r["category"] for r in dec} == {"housing"}
    assert json.loads((inputs / "meta.json").read_text())["months"][-1] == "2026-12"
    # nothing article-level is left in the repo's inputs
    assert not list(inputs.glob("sample*")) and not list(inputs.glob("labels*"))
    assert R.WORK != tmp_path / "work"  # restored


def test_a_tagged_run_on_a_working_branch_never_merges():
    gh = FakeGitHub()
    out = github.publish("o/r", "h", "claude/x", record(), "run", call=gh)
    assert out["pr"] and not out["merged"]


def test_hundreds_of_data_files_still_merge():
    gh = FakeGitHub(files=[f"v3/data/official/c{i}/economy.json" for i in range(586)])
    assert github.publish("o/r", "h", "v3", record(), "run", call=gh)["merged"]


def test_one_code_file_among_hundreds_blocks_the_merge():
    files = [f"v3/data/official/c{i}/economy.json" for i in range(250)] + ["v3/site/x.astro"]
    gh = FakeGitHub(files=files)
    assert not github.publish("o/r", "h", "v3", record(), "run", call=gh)["merged"]


def test_service_account_fields_are_masked_one_by_one(monkeypatch):
    key_lines = ["MIIEvQIBADANBgkqhkiG9w0BAQEFAASC", "BKcwggSjAgEAAoIBAQC7VJTUt9Us8cKj"]
    pk = "-----BEGIN PRIVATE KEY-----\n" + "\n".join(key_lines) + "\n-----END PRIVATE KEY-----\n"
    sa = {
        "type": "service_account",
        "project_id": "proj-123456",
        "private_key_id": "0123456789abcdef0123456789abcdef01234567",
        "private_key": pk,
        "client_email": "runner@proj-123456.iam.gserviceaccount.com",
        "client_id": "123456789012345678901",
    }
    monkeypatch.setenv("OCH_GCP_SA_JSON", json.dumps(sa))
    log = "\n".join(
        [
            "Traceback: could not use key id 0123456789abcdef0123456789abcdef01234567",
            "  line: BKcwggSjAgEAAoIBAQC7VJTUt9Us8cKj",
            "  as json: " + json.dumps(pk)[1:40],
            "  account runner@proj-123456.iam.gserviceaccount.com",
            "  whole: " + json.dumps(sa),
        ]
    )
    out = runner.redact(log)
    for secret in [sa["private_key_id"], sa["client_email"], *key_lines]:
        assert secret not in out
    assert "<OCH_GCP_SA_JSON>" in out and "<OCH_GCP_SA_JSON.private_key_id>" in out
    assert "<OCH_GCP_SA_JSON.private_key>" in out


def test_the_refresh_runs_every_check_ci_runs():
    """Data pull requests start no CI, so the refresh must run each command CI runs."""
    import yaml

    wf = runner.V3.parent / ".github" / "workflows"
    ci = yaml.safe_load((wf / "v3.yml").read_text())
    refresh = (wf / "v3-refresh.yml").read_text()
    skip = {"npm ci", "pip install -e '.[dev]'", "pip install -e ../pipeline"}
    for job in ("pipeline", "site"):
        for st in ci["jobs"][job]["steps"]:
            for line in (st.get("run") or "").splitlines():
                cmd = line.strip()
                if cmd and cmd not in skip and not cmd.startswith("#"):
                    # flags that only change how much is printed do not matter
                    want = cmd.removesuffix(" \\").replace("pytest -v", "pytest")
                    want = want.replace("--site dist", "--site ../site/dist")  # run from pipeline/
                    assert want in refresh, f"refresh does not run: {cmd}"


def test_the_v3_deploy_is_inert_until_launch():
    """v3-deploy.yml publishes only from main and only once OCH_V3_LIVE is on (launch)."""
    import yaml

    wf = runner.V3.parent / ".github" / "workflows"
    d = yaml.safe_load((wf / "v3-deploy.yml").read_text())
    on = d[True]
    assert "schedule" not in on and on["push"]["branches"] == ["main"]
    cond = d["jobs"]["deploy"]["if"]
    assert "vars.OCH_V3_LIVE == 'true'" in cond and "refs/heads/main" in cond
    steps = " ".join(str(s.get("run", "")) for s in d["jobs"]["deploy"]["steps"])
    for cmd in ("npm run build", "npm run share", "npm run links -- --share", "trace --site dist"):
        assert cmd in steps
    assert d["jobs"]["deploy"]["env"]["OCH_BASE"].endswith("'/OurCityHealth/' }}")
    # the refresh publishes what it merges into main, since that merge starts no push run
    r = yaml.safe_load((wf / "v3-refresh.yml").read_text())
    assert r["jobs"]["deploy"]["uses"] == "./.github/workflows/v3-deploy.yml"


# ------------------------------------------------------------------ keys, every run
class KeyBigQuery:
    """Records what the key check asks BigQuery to do; ``refuse`` names the call that fails."""

    def __init__(self, refuse=None):
        self.refuse, self.calls, self.tables = refuse, [], set()

    def _maybe(self, what):
        self.calls.append(what)
        if what == self.refuse:
            raise PermissionError(f"403 Access Denied: {what}")

    def dry_run(self, sql):
        self._maybe("dry_run")
        assert "gdelt" not in sql or "_PARTITIONTIME" in sql
        return 0

    def execute(self, sql, maximum_bytes_billed):
        self._maybe("execute")
        self.tables.add(sql.split("`")[1])
        return [], 0

    def download(self, table, out):
        self._maybe("download")
        _gz(out, ["ok"], [[1]])
        return 1

    def drop(self, table):
        self._maybe("drop")
        self.tables.discard(table)


def _ok_http(method, url, headers, body):
    assert method == "GET" and url.endswith("/models/claude-haiku-5-5")
    assert headers["x-api-key"] == "k"
    return 200, b"{}"


def test_key_check_proves_both_secrets_and_leaves_no_table(monkeypatch, tmp_path):
    from och_pipeline.news import run as R

    monkeypatch.setattr(R, "V3", tmp_path / "v3")  # cost log goes to a scratch folder
    bq = KeyBigQuery()
    assert "work" in news_monthly.check_keys(client=bq, http_fn=_ok_http, key="k")
    assert bq.calls[0] == "dry_run" and "drop" in bq.calls and not bq.tables


def test_key_check_names_the_missing_dataset_role(monkeypatch, tmp_path):
    from och_pipeline.news import run as R

    monkeypatch.setattr(R, "V3", tmp_path / "v3")
    with pytest.raises(news_monthly.Fail) as e:
        news_monthly.check_keys(client=KeyBigQuery("execute"), http_fn=_ok_http, key="k")
    assert "roles/bigquery.dataEditor" in str(e.value)
    fix = fixes.lookup("news", str(e.value))
    assert "Data Editor" in " ".join(fix.todo)


def test_key_check_reports_a_refused_labeling_key(monkeypatch, tmp_path):
    from och_pipeline.news import run as R

    monkeypatch.setattr(R, "V3", tmp_path / "v3")
    with pytest.raises(news_monthly.Fail) as e:
        news_monthly.check_keys(
            client=KeyBigQuery(),
            http_fn=lambda *a: (401, b'{"type":"authentication_error"}'),
            key="bad",
        )
    assert fixes.lookup("news", str(e.value)).broke.startswith("The labeling key")


def test_news_runs_the_key_check_even_when_no_month_is_due(monkeypatch):
    monkeypatch.setenv("OCH_GCP_SA_JSON", "{}")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    monkeypatch.setattr(news_monthly, "check_keys", lambda: "BigQuery and labeling keys work")

    def nothing_due(as_of):
        raise news_monthly.Skip("news already runs to 2026-11")

    monkeypatch.setattr(news_monthly, "run", nothing_due)
    s = runner.run_news("2026-12-09")
    assert s["outcome"] == "unchanged" and "keys work" in s["summary"]

    def refused():
        raise news_monthly.Fail("keycheck: the service account cannot write tables in dataset x")

    monkeypatch.setattr(news_monthly, "check_keys", refused)
    s = runner.run_news("2026-12-09")
    assert s["outcome"] == "failed" and "cannot write tables" in s["summary"]


def test_a_rerun_pushes_to_a_branch_of_its_own():
    """Re-run all jobs keeps the run id, so the data branch also carries the attempt number."""
    wf = (runner.V3.parent / ".github" / "workflows" / "v3-refresh.yml").read_text()
    assert 'branch="refresh/data-$version-run${{ github.run_id }}-${{ github.run_attempt }}"' in wf


# ------------------------------------------------------------------ search on the Mac
def _staged_search(tmp_path, *last):
    folder = tmp_path / "staged"
    folder.mkdir(parents=True)
    for i, month in enumerate(last):
        (folder / f"city{i}.json").write_text(json.dumps({"months": ["2004-01", month]}))
    return folder


def test_search_catching_up_is_not_a_failure(tmp_path, monkeypatch):
    plan = "0 of 3 jobs have 3 pulls of the range to 2026-12\n"
    monkeypatch.setattr(runner, "sh", lambda *a: (0, plan))
    # On 3 January the Mac is starting on December: search ends in November, and that is normal.
    s = runner.run_search("2027-01-03", _staged_search(tmp_path, "2026-11"))
    assert s["outcome"] == "skipped" and "Newest month 2026-11" in s["summary"]
    # On 3 February some cities are on December and one is still on November: still normal,
    # and the summary says how many are behind.
    s = runner.run_search("2027-02-03", _staged_search(tmp_path / "b", "2026-12", "2026-11"))
    assert s["outcome"] == "skipped" and "1 of 2 cities are on an earlier month" in s["summary"]


def test_search_two_months_behind_opens_an_issue_a_month_before_it_hides(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "sh", lambda *a: (0, "0 of 3 jobs\n"))
    # On 3 February search still ends in November: December's pulls never came. November's
    # figures hide at the March refresh, so this is the warning with a month to spare.
    s = runner.run_search("2027-02-03", _staged_search(tmp_path, "2026-11"))
    assert s["outcome"] == "failed" and "3 months before this run" in s["summary"]
    fix = fixes.lookup("search", s["log"])
    assert "Mac" in fix.broke and fix.claude and "hides itself at the next" in fix.effect
    assert "search" not in runner.BLOCKING  # it warns; it does not stop the data from merging
    assert freshness.monthly("2027-02-03", "2026-11", 1, 1)["stale"] is False
    assert freshness.monthly("2027-03-03", "2026-11", 1, 1)["stale"] is True


def test_no_staged_search_fails_the_search_step(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "sh", lambda *a: (0, ""))
    (tmp_path / "staged").mkdir()
    assert runner.run_search("2027-01-03", tmp_path / "staged")["outcome"] == "failed"


def test_a_refused_key_is_named_with_the_answer_the_check_got(monkeypatch):
    """The issue shows the last lines of the log, and the key check prints first, so the
    January rehearsal's issue said a key was refused but not what the site answered."""
    from och_pipeline.refresh import runner

    logs = {
        "keys": (1, "BLS_API_KEY: works (HTTP 200)\nDATA_GOV_API_KEY: REFUSED (HTTP 403)\n"),
        "fetch": (0, "us: 0 failed download(s)\n"),
    }
    monkeypatch.setattr(runner, "sh", lambda *a: logs[a[-1]])
    monkeypatch.setattr(runner, "snapshot_hashes", lambda: {})
    res = runner.run_official()
    assert res["outcome"] == "failed"
    assert "refused keys: DATA_GOV_API_KEY (HTTP 403)" in res["summary"]
    assert "BLS_API_KEY" not in res["summary"]


def test_a_push_that_runs_no_refresh_takes_no_place_in_its_queue():
    """The workflow starts on every push to a claude/** or v3-* branch and the job's `if`
    skips it unless the message asks for a refresh. With the concurrency group on the whole
    workflow, each such push joined the group before the `if` was read and took the one
    waiting place, cancelling a refresh that was waiting (seen twice on 2026-12-30). The
    group belongs to the refresh job, which a skipped run never starts."""
    import yaml

    wf = yaml.safe_load((runner.V3.parent / ".github" / "workflows" / "v3-refresh.yml").read_text())
    assert "concurrency" not in wf
    group = wf["jobs"]["refresh"]["concurrency"]
    assert group == {"group": "v3-refresh", "cancel-in-progress": False}


def test_a_new_jump_that_hides_a_series_opens_an_issue_and_holds_nothing_back(
    tmp_path, monkeypatch
):
    """Since the refresh writes the jump report itself, a new flag hides its series and no
    test fails, so nothing said so (Baltimore's crime in the January 2027 rehearsal; found by
    PR 112's break pass). A flag a refresh raised fails a step of its own until a verdict is
    recorded; that step does not stop the data merging, and flags known before stay quiet."""
    report = tmp_path / "jumps.json"

    def flags(*held):
        rows = [
            {"file": f, "role": "main", "move": "676 then 359", "holds_back": True} for f in held
        ]
        rows.append({"file": "x.json", "role": "main", "move": "1 then 2", "holds_back": False})
        report.write_text(json.dumps({"flags": rows}))

    real = runner.held_back
    monkeypatch.setattr(runner, "held_back", lambda: real(report))

    flags("official/zaragoza/environment.json")
    # A series is known by its file and role, and the step keeps the list in the state it is
    # given (changed by the break pass: see tests/test_refresh_jumps_break.py).
    state = {"jumps_known": sorted(runner.held_back())}
    assert state["jumps_known"] == ["official/zaragoza/environment.json (main)"]
    assert runner.run_jumps(state)["outcome"] == "unchanged"
    flags("official/zaragoza/environment.json", "official/baltimore/safety.json")
    s = runner.run_jumps(state)
    assert s["step"] == "jumps" and s["outcome"] == "failed"
    assert "baltimore" in s["log"] and "zaragoza" not in s["log"]
    assert "jumps" not in runner.BLOCKING
    fix = fixes.lookup("jumps", s["summary"] + "\n" + s["log"])
    assert fix.step == "jumps" and "jumps.yml" in " ".join(fix.todo)
    # a verdict recorded: the flag no longer holds the series back, and the step passes
    flags("official/zaragoza/environment.json")
    assert runner.run_jumps(state)["outcome"] == "unchanged"
