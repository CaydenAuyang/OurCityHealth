"""The batch paths that send one request per item on all three text API shapes (Cayden,
2026-12-14 8:32 AM ET: "build the Google and OpenAI batch paths ... so the batch-price quotes
are real"), the cache setting sent to the chat_completions API, and the cost of cache writes.

No network and no model call: each API is a stand-in in memory that answers the way the
provider's own pages describe.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse

import pytest

from och_pipeline.news import batches as B
from och_pipeline.news import models as M
from och_pipeline.news import panel as P

KEY = "test-key"
SYSTEM = "Answer with one JSON object."
ANSWER = '{"about_city": "mainly", "category": "housing", "tone": "neutral"}'


def cfg(role: str) -> dict:
    return M.role(role)


def items(n: int, start: int = 0) -> list[dict]:
    return [
        {"item_id": f"item{start + i:04d}", "system": SYSTEM, "user": json.dumps({"text": f"t{i}"})}
        for i in range(n)
    ]


def cid(n: int, start: int = 0) -> str:
    """The request id of the n-th of ``items(..., start)``: its place and its item's digest."""
    return B.request_id(n, f"item{start + n:04d}")


def host(url: str) -> str:
    return urllib.parse.urlsplit(url).hostname or ""


class Fake:
    """What every stand-in shares: a log of requests and a check that the key went only to
    the host the role's config names."""

    host = ""

    def __init__(self):
        self.log: list[tuple[str, str]] = []
        self.batches: dict[str, dict] = {}
        self.fail_create: object = None  # an exception to raise, or an HTTP status to return
        self.create_calls = 0
        self.n = 0

    def seen(self, method: str, url: str, headers: dict) -> None:
        assert host(url) == self.host, f"the key was sent to {host(url)}"
        assert url.startswith("https://")
        self.log.append((method, url))

    def created(self) -> tuple[int, bytes] | None:
        """Counts a create request and fails it if the test asked for that. With an
        exception the batch IS created first: the reply is what got lost."""
        self.create_calls += 1
        f = self.fail_create
        if isinstance(f, int):
            return f, b'{"error": {"type": "invalid_request_error", "message": "no"}}'
        return None


class Messages(Fake):
    host = "api.anthropic.com"

    def __call__(self, method, url, headers, data):
        self.seen(method, url, headers)
        assert headers["x-api-key"] == KEY
        path = urllib.parse.urlsplit(url).path
        if method == "POST" and path == "/v1/messages/batches":
            refused = self.created()
            if refused:
                return refused
            self.n += 1
            bid = f"msgbatch_{self.n:02d}"
            self.batches[bid] = {"requests": json.loads(data)["requests"], "state": "in_progress"}
            if self.fail_create:
                raise self.fail_create
            return 200, json.dumps({"id": bid, "processing_status": "in_progress"}).encode()
        m = re.fullmatch(r"/v1/messages/batches/([A-Za-z0-9_]+)(/results|/cancel)?", path)
        b = self.batches[m.group(1)]
        if m.group(2) == "/cancel":
            b["state"] = "ended"
            return 200, b"{}"
        if m.group(2) == "/results":
            lines = []
            for r in b["requests"]:
                kind = b.get("results", {}).get(r["custom_id"], "succeeded")
                if kind == "succeeded":
                    res = {
                        "type": "succeeded",
                        "message": {
                            "model": "claude-fable-5-2",
                            "content": [{"type": "text", "text": ANSWER}],
                            "stop_reason": "end_turn",
                            "usage": {"input_tokens": 1000, "output_tokens": 500},
                        },
                    }
                elif kind == "errored":
                    res = {"type": "errored", "error": {"error": {"type": "overloaded_error"}}}
                else:
                    res = {"type": kind}
                lines.append(json.dumps({"custom_id": r["custom_id"], "result": res}))
            return 200, "\n".join(lines).encode()
        return 200, json.dumps(
            {
                "id": m.group(1),
                "processing_status": b["state"],
                "results_url": b.get("results_url", url + "/results"),
            }
        ).encode()


class Chat(Fake):
    host = "api.openai.com"

    def __init__(self):
        super().__init__()
        self.files: dict[str, bytes] = {}
        self.uploads: list[tuple[dict, bytes]] = []

    def __call__(self, method, url, headers, data):
        self.seen(method, url, headers)
        assert headers["authorization"] == f"Bearer {KEY}"
        parts = urllib.parse.urlsplit(url)
        path = parts.path
        if method == "POST" and path == "/v1/files":
            self.uploads.append((dict(headers), data))
            boundary = headers["content-type"].split("boundary=")[1]
            chunks = data.split(f"--{boundary}".encode())
            assert chunks[-1] == b"--\r\n"
            assert b'name="purpose"\r\n\r\nbatch\r\n' in chunks[1]
            head, _, content = chunks[2].partition(b"\r\n\r\n")
            assert b'name="file"' in head
            fid = f"file-{len(self.files) + 1:02d}"
            self.files[fid] = content.removesuffix(b"\r\n")
            return 200, json.dumps({"id": fid, "purpose": "batch"}).encode()
        if method == "POST" and path == "/v1/batches":
            refused = self.created()
            if refused:
                return refused
            req = json.loads(data)
            self.n += 1
            bid = f"batch_{self.n:02d}"
            self.batches[bid] = {"req": req, "state": "validating"}
            if self.fail_create:
                raise self.fail_create
            return 200, json.dumps({"id": bid, "status": "validating"}).encode()
        if method == "GET" and path == "/v1/batches":
            data_ = [
                {"id": bid, "metadata": b["req"].get("metadata")}
                for bid, b in sorted(self.batches.items(), reverse=True)
            ]
            return 200, json.dumps({"data": data_, "has_more": False}).encode()
        m = re.fullmatch(r"/v1/files/([A-Za-z0-9_-]+)/content", path)
        if m:
            return 200, self.files[m.group(1)]
        m = re.fullmatch(r"/v1/batches/([A-Za-z0-9_]+)(/cancel)?", path)
        b = self.batches[m.group(1)]
        if m.group(2):
            b["state"] = "cancelled"
            return 200, b"{}"
        out = {"id": m.group(1), "status": b["state"]}
        for k in ("output_file_id", "error_file_id", "errors"):
            if b.get(k):
                out[k] = b[k]
        return 200, json.dumps(out).encode()

    def finish(self, bid: str, *, usage: dict | None = None, errors=(), missing=()) -> None:
        """Answer the batch: every request but those in ``errors`` (an error file line) and
        ``missing`` (no line at all), in reverse order (the API does not keep the order)."""
        b = self.batches[bid]
        reqs = [json.loads(x) for x in self.files[b["req"]["input_file_id"]].decode().splitlines()]
        u = usage or {"prompt_tokens": 2000, "completion_tokens": 400}
        ok, bad = [], []
        for r in reversed(reqs):
            cid = r["custom_id"]
            if cid in missing:
                continue
            if cid in errors:
                bad.append(
                    {
                        "custom_id": cid,
                        "response": {
                            "status_code": 400,
                            "body": {"error": {"code": "bad_request"}},
                        },
                        "error": None,
                    }
                )
                continue
            body = {
                "model": "gpt-6.3-astra-2026-11-20",
                "choices": [{"message": {"content": ANSWER}, "finish_reason": "stop"}],
                "usage": u,
            }
            ok.append(
                {"custom_id": cid, "response": {"status_code": 200, "body": body}, "error": None}
            )
        if ok:
            self.files["file-out"] = "\n".join(json.dumps(x) for x in ok).encode()
            b["output_file_id"] = "file-out"
        if bad:
            self.files["file-err"] = "\n".join(json.dumps(x) for x in bad).encode()
            b["error_file_id"] = "file-err"
        b["state"] = "expired" if missing else "completed"


class Generate(Fake):
    host = "generativelanguage.googleapis.com"

    def __call__(self, method, url, headers, data):
        self.seen(method, url, headers)
        assert headers["x-goog-api-key"] == KEY
        path = urllib.parse.urlsplit(url).path
        if method == "POST" and path.endswith(":batchGenerateContent"):
            assert path == "/v1beta/models/gemini-4-neon:batchGenerateContent"
            refused = self.created()
            if refused:
                return refused
            req = json.loads(data)["batch"]
            self.n += 1
            bid = f"gb{self.n:02d}"
            self.batches[bid] = {"req": req, "state": "BATCH_STATE_PENDING", "keys": True}
            if self.fail_create:
                raise self.fail_create
            return 200, json.dumps(
                {"name": f"batches/{bid}", "metadata": {"state": "BATCH_STATE_PENDING"}}
            ).encode()
        if method == "GET" and path == "/v1beta/batches":
            ops = [
                {"name": f"batches/{bid}", "metadata": {"displayName": b["req"]["display_name"]}}
                for bid, b in self.batches.items()
            ]
            return 200, json.dumps({"operations": ops}).encode()
        m = re.fullmatch(r"/v1beta/batches/([A-Za-z0-9_]+)(:cancel)?", path)
        b = self.batches[m.group(1)]
        if m.group(2):
            b["state"] = "BATCH_STATE_CANCELLED"
            return 200, b"{}"
        out: dict = {"name": f"batches/{m.group(1)}", "metadata": {"state": b["state"]}}
        if b["state"].endswith("SUCCEEDED"):
            out["done"] = True
            replies = []
            for r in b["req"]["input_config"]["requests"]["requests"]:
                key = r["metadata"]["key"]
                if key in b.get("errors", ()):
                    one: dict = {"error": {"code": 400, "status": "INVALID_ARGUMENT"}}
                else:
                    one = {
                        "response": {
                            "modelVersion": "gemini-4-neon",
                            "candidates": [
                                {"content": {"parts": [{"text": ANSWER}]}, "finishReason": "STOP"}
                            ],
                            "usageMetadata": {
                                "promptTokenCount": 3000,
                                "candidatesTokenCount": 100,
                                "thoughtsTokenCount": 900,
                            },
                        }
                    }
                if b["keys"]:
                    one["metadata"] = {"key": key}
                replies.append(one)
            replies = replies[: b.get("keep", len(replies))]
            out["response"] = {"inlinedResponses": {"inlinedResponses": replies}}
        return 200, json.dumps(out).encode()


FAKES = {"ref_a": Messages, "ref_b": Generate, "ref_c": Chat}


def finish(api, role: str, bid: str) -> None:
    if role == "ref_c":
        api.finish(bid)
    elif role == "ref_a":
        api.batches[bid]["state"] = "ended"
    else:
        api.batches[bid]["state"] = "BATCH_STATE_SUCCEEDED"


def wire_bodies(api, role: str) -> list[dict]:
    """The request bodies the stand-in received, in order."""
    if role == "ref_a":
        return [r["params"] for b in api.batches.values() for r in b["requests"]]
    if role == "ref_b":
        return [
            r["request"]
            for b in api.batches.values()
            for r in b["req"]["input_config"]["requests"]["requests"]
        ]
    return [
        json.loads(line)["body"] for f in api.files.values() for line in f.decode().splitlines()
    ]


def rows(work, bid: str) -> list[dict]:
    return [json.loads(x) for x in B.results_path(work, bid).read_text("utf-8").splitlines()]


# -- the same bytes as a single request, on every shape ----------
@pytest.mark.parametrize("role", ["ref_a", "ref_b", "ref_c"])
def test_a_batched_request_is_the_single_request_byte_for_byte(role, tmp_path):
    c, api = cfg(role), FAKES[role]()
    its = items(3)
    ids = B.submit_items(
        its, cfg=c, work=tmp_path, tag={"run": "t"}, send=api, key=KEY, effort="high"
    )
    assert len(ids) == 1
    single = M.Client(c, key=KEY, effort="high")
    want = [single._request(it["system"], it["user"])[2] for it in its]
    assert [json.dumps(b) for b in wire_bodies(api, role)] == [json.dumps(b) for b in want]
    # The effort is in each request, in the field that shape uses, and stored with the batch.
    field = {
        "ref_a": lambda b: b["output_config"]["effort"],
        "ref_b": lambda b: b["generationConfig"]["thinkingConfig"]["thinkingLevel"],
        "ref_c": lambda b: b["reasoning_effort"],
    }[role]
    assert {field(b) for b in wire_bodies(api, role)} == {"high"}
    (state,) = B.states(tmp_path)
    assert state["effort"] == "high" and state["role"] == role and state["kind"] == "items"
    assert B.intents(tmp_path) == []
    assert B.waiting_item_ids(tmp_path) == {it["item_id"] for it in its}


@pytest.mark.parametrize("role", ["ref_a", "ref_b", "ref_c"])
def test_the_roles_own_effort_goes_out_when_the_run_names_none(role, tmp_path):
    c, api = cfg(role), FAKES[role]()
    B.submit_items(items(1), cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
    assert B.states(tmp_path)[0]["effort"] == c["effort"]
    with pytest.raises(B.ModelError):
        B.submit_items(items(1, 5), cfg=c, work=tmp_path, tag={}, send=api, key=KEY, effort="top")


def test_the_file_shape_uploads_the_requests_then_names_the_file(tmp_path):
    c, api = cfg("ref_c"), Chat()
    (bid,) = B.submit_items(
        items(2), cfg=c, work=tmp_path, tag={}, send=api, key=KEY, effort="high"
    )
    assert [m + " " + urllib.parse.urlsplit(u).path for m, u in api.log] == [
        "POST /v1/files",
        "POST /v1/batches",
    ]
    lines = [json.loads(x) for x in api.files["file-01"].decode().splitlines()]
    assert [(x["custom_id"], x["method"], x["url"]) for x in lines] == [
        (cid(0), "POST", "/v1/chat/completions"),
        (cid(1), "POST", "/v1/chat/completions"),
    ]
    req = api.batches[bid]["req"]
    assert req["input_file_id"] == "file-01"
    assert req["endpoint"] == "/v1/chat/completions" and req["completion_window"] == "24h"
    # Our own reference travels with the batch, so a lost reply can be looked up.
    assert re.fullmatch(r"[0-9a-f]{32}", req["metadata"]["ref"])
    assert B.states(tmp_path)[0]["ref"] == req["metadata"]["ref"]
    # The upload is a form, not JSON, and still carries the key.
    assert api.uploads[0][0]["content-type"].startswith("multipart/form-data; boundary=")


def test_the_inline_shape_names_the_model_and_keys_every_request(tmp_path):
    c, api = cfg("ref_b"), Generate()
    (bid,) = B.submit_items(items(2), cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
    assert bid == "gb01"  # stored without the "batches/" the API puts in front
    req = api.batches[bid]["req"]
    assert [r["metadata"]["key"] for r in req["input_config"]["requests"]["requests"]] == [
        cid(0),
        cid(1),
    ]
    assert re.fullmatch(r"[0-9a-f]{32}", req["display_name"])
    body = req["input_config"]["requests"]["requests"][0]["request"]
    assert body["generationConfig"]["maxOutputTokens"] == 65536


# -- collecting ----------
@pytest.mark.parametrize("role", ["ref_a", "ref_b", "ref_c"])
def test_collect_gives_one_row_an_item_at_the_batch_price(role, tmp_path):
    c, api = cfg(role), FAKES[role]()
    its = items(3)
    (bid,) = B.submit_items(
        its, cfg=c, work=tmp_path, tag={"run": "t"}, send=api, key=KEY, effort="high"
    )
    s = B.collect_items(cfg=c, work=tmp_path, send=api, key=KEY)
    assert s["in_progress"] == 1 and s["ended"] == 0 and not B.results_path(tmp_path, bid).exists()
    finish(api, role, bid)
    s = B.collect_items(cfg=c, work=tmp_path, send=api, key=KEY)
    got = rows(tmp_path, bid)
    assert [r["item_id"] for r in got] == [it["item_id"] for it in its]
    assert all(r["ok"] and r["text"] == ANSWER and r["effort"] == "high" for r in got)
    assert all(r["role"] == role and r["run"] == "t" and r["batch"] == bid for r in got)
    assert all(P.parse(r["text"])["category"] == "housing" for r in got)
    tin, tout = got[0]["input_tokens"], got[0]["output_tokens"]
    full = tin / 1e6 * c["price_per_mtok"]["input"] + tout / 1e6 * c["price_per_mtok"]["output"]
    if role == "ref_c":  # the reply gave no cache-write count: priced at the dearer reading
        full = tin / 1e6 * c["price_per_mtok"]["cache_write"] + tout / 1e6 * 40.0
    assert got[0]["cost_usd"] == pytest.approx(full * 0.5, abs=1e-6)
    assert s["ended"] == 1 and s["answered"] == 3 and s["failed"] == 0
    assert s["usd"] == pytest.approx(3 * full * 0.5, abs=1e-4)
    assert B.waiting_item_ids(tmp_path) == set()


@pytest.mark.parametrize("role", ["ref_a", "ref_b", "ref_c"])
def test_collecting_twice_asks_nothing_and_adds_nothing(role, tmp_path):
    c, api = cfg(role), FAKES[role]()
    (bid,) = B.submit_items(items(2), cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
    finish(api, role, bid)
    B.collect_items(cfg=c, work=tmp_path, send=api, key=KEY)
    before, asked = B.results_path(tmp_path, bid).read_text("utf-8"), len(api.log)
    s = B.collect_items(cfg=c, work=tmp_path, send=api, key=KEY)
    assert s["ended"] == 0 and s["answered"] == 0
    assert len(api.log) == asked
    assert B.results_path(tmp_path, bid).read_text("utf-8") == before
    assert sorted(p.name for p in tmp_path.iterdir() if p.name != B.LOCK) == [
        f"batch_{bid}.json",
        f"results_{bid}.jsonl",
    ]


def test_a_collect_that_stops_before_the_mark_writes_the_same_file_again(tmp_path, monkeypatch):
    c, api = cfg("ref_c"), Chat()
    (bid,) = B.submit_items(items(2), cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
    api.finish(bid)
    real = B._write

    def dies_on_the_mark(path, text):
        if path.name.startswith("batch_"):
            raise KeyboardInterrupt
        real(path, text)

    monkeypatch.setattr(B, "_write", dies_on_the_mark)
    with pytest.raises(KeyboardInterrupt):
        B.collect_items(cfg=c, work=tmp_path, send=api, key=KEY)
    first = B.results_path(tmp_path, bid).read_text("utf-8")
    monkeypatch.setattr(B, "_write", real)
    s = B.collect_items(cfg=c, work=tmp_path, send=api, key=KEY)
    assert s["answered"] == 2
    assert B.results_path(tmp_path, bid).read_text("utf-8") == first  # replaced, not added to


def test_failed_and_unanswered_requests_get_a_row_and_a_reason(tmp_path):
    c, api = cfg("ref_c"), Chat()
    (bid,) = B.submit_items(items(4), cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
    api.finish(bid, errors=(cid(1),), missing=(cid(3),))
    s = B.collect_items(cfg=c, work=tmp_path, send=api, key=KEY)
    got = {r["item_id"]: r for r in rows(tmp_path, bid)}
    assert [got[f"item000{i}"]["ok"] for i in range(4)] == [True, False, True, False]
    assert got["item0001"]["reason"] == "not answered: bad_request (HTTP 400)"
    assert got["item0003"]["reason"] == "no reply: batch expired"
    assert not got["item0001"]["answered"] and not got["item0003"]["answered"]
    assert s["answered"] == 2 and s["failed"] == 2
    # The items are free to be sent again.
    assert B.waiting_item_ids(tmp_path) == set()


def test_messages_results_name_each_requests_outcome(tmp_path):
    c, api = cfg("ref_a"), Messages()
    (bid,) = B.submit_items(items(3), cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
    api.batches[bid].update(state="ended", results={cid(1): "errored", cid(2): "expired"})
    B.collect_items(cfg=c, work=tmp_path, send=api, key=KEY)
    got = rows(tmp_path, bid)
    assert [r["ok"] for r in got] == [True, False, False]
    assert got[1]["reason"] == "not answered: overloaded_error"
    assert got[2]["reason"] == "not answered: expired"


def test_a_batch_the_api_refused_whole_fails_every_item_unbilled(tmp_path):
    c, api = cfg("ref_c"), Chat()
    (bid,) = B.submit_items(items(2), cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
    api.batches[bid].update(
        state="failed", errors={"data": [{"code": "invalid_json_line", "message": "line 1 ..."}]}
    )
    s = B.collect_items(cfg=c, work=tmp_path, send=api, key=KEY)
    got = rows(tmp_path, bid)
    assert [r["reason"] for r in got] == ["batch refused: invalid_json_line"] * 2
    assert s["failed"] == 2 and s["usd"] == 0


def test_an_error_reason_never_repeats_the_apis_message(tmp_path):
    c, api = cfg("ref_b"), Generate()
    (bid,) = B.submit_items(items(2), cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
    api.batches[bid].update(state="BATCH_STATE_SUCCEEDED", errors=(cid(1),))
    B.collect_items(cfg=c, work=tmp_path, send=api, key=KEY)
    got = rows(tmp_path, bid)
    assert got[1]["reason"] == "not answered: INVALID_ARGUMENT"
    assert B._error_kind({"message": "the article said ..."}) == "error"
    assert B._error_kind({"code": "a code with spaces and <html>"}) == "error"


def test_a_reply_that_cannot_be_read_or_priced_is_marked_answered(tmp_path):
    c, api = cfg("ref_c"), Chat()
    (bid,) = B.submit_items(items(3), cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
    api.finish(bid, usage={"prompt_tokens": "many", "completion_tokens": -4})
    out = [json.loads(x) for x in api.files["file-out"].decode().splitlines()]
    out[0]["response"]["body"] = ["not", "an", "object"]
    api.files["file-out"] = "\n".join(json.dumps(x) for x in out).encode()
    s = B.collect_items(cfg=c, work=tmp_path, send=api, key=KEY)
    got = {r["item_id"]: r for r in rows(tmp_path, bid)}
    # The reversed output file's first line is the last request.
    assert got["item0002"] == {
        "item_id": "item0002",
        "role": "ref_c",
        "effort": "xhigh",
        "batch": bid,
        "ok": False,
        "answered": True,
        "reason": "reply could not be read",
    }
    # Token counts that are not counts: no cost is claimed, the caller keeps its worst case.
    assert s["unmetered"] == 0 and s["failed"] == 3
    assert all(r["answered"] for r in got.values())


def test_token_counts_that_are_zero_leave_the_row_unpriced(tmp_path):
    c, api = cfg("ref_c"), Chat()
    (bid,) = B.submit_items(items(1), cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
    api.finish(bid, usage={"prompt_tokens": 0, "completion_tokens": 0})
    s = B.collect_items(cfg=c, work=tmp_path, send=api, key=KEY)
    (row,) = rows(tmp_path, bid)
    assert row["ok"] and row["metered"] is False and "cost_usd" not in row
    assert s["unmetered"] == 1 and s["usd"] == 0


# -- inline replies: matched by key, by position only when that is safe ----------
def test_inline_replies_without_keys_are_matched_by_position_and_said_so(tmp_path):
    c, api = cfg("ref_b"), Generate()
    (bid,) = B.submit_items(items(3), cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
    api.batches[bid].update(state="JOB_STATE_SUCCEEDED", keys=False)
    s = B.collect_items(cfg=c, work=tmp_path, send=api, key=KEY)
    assert s["matched_by_position"] == 1 and s["answered"] == 3
    assert B.states(tmp_path)[0]["matched_by"] == "position"


def test_inline_replies_that_cannot_be_matched_are_not_collected(tmp_path):
    c, api = cfg("ref_b"), Generate()
    (bid,) = B.submit_items(items(3), cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
    api.batches[bid].update(state="BATCH_STATE_SUCCEEDED", keys=False, keep=2)
    with pytest.raises(B.ModelError, match="cannot be matched"):
        B.collect_items(cfg=c, work=tmp_path, send=api, key=KEY)
    assert not B.results_path(tmp_path, bid).exists()
    assert B.states(tmp_path)[0]["collected"] is False


def test_inline_replies_are_found_where_either_page_puts_them():
    replies = [{"response": {}}]
    assert B._inline_responses({"response": {"inlinedResponses": {"inlinedResponses": replies}}})
    assert B._inline_responses({"response": {"inlinedResponses": replies}}) == replies
    assert B._inline_responses({"dest": {"inlinedResponses": replies}}) == replies
    assert B._inline_responses({"response": {"responsesFile": "files/x"}}) is None
    assert (
        B._state_of("generate_content", {"metadata": {"state": "JOB_STATE_RUNNING"}}) == "RUNNING"
    )
    assert B._state_of("generate_content", {"state": "BATCH_STATE_EXPIRED"}) == "EXPIRED"


# -- a batch is created once ----------
LOST = urllib.error.URLError("timed out")


@pytest.mark.parametrize("role", ["ref_b", "ref_c"])
def test_a_create_whose_reply_was_lost_is_looked_up_not_sent_again(role, tmp_path):
    c, api = cfg(role), FAKES[role]()
    its = items(3)
    api.fail_create = LOST
    with pytest.raises(B.Unsettled, match="got no reply"):
        B.submit_items(its, cfg=c, work=tmp_path, tag={"run": "t"}, send=api, key=KEY)
    assert api.create_calls == 1 and len(api.batches) == 1
    assert B.states(tmp_path) == [] and len(B.intents(tmp_path)) == 1
    assert B.waiting_item_ids(tmp_path) == {it["item_id"] for it in its}
    # The next submit finds the batch under our reference and adopts it. The same items are
    # then refused, and no second batch is created.
    api.fail_create = None
    with pytest.raises(B.ModelError, match="already in a batch"):
        B.submit_items(its, cfg=c, work=tmp_path, tag={"run": "t"}, send=api, key=KEY)
    assert api.create_calls == 1 and B.intents(tmp_path) == []
    (state,) = B.states(tmp_path)
    assert state["id"] == next(iter(api.batches)) and state["tag"] == {"run": "t"}
    finish(api, role, state["id"])
    assert B.collect_items(cfg=c, work=tmp_path, send=api, key=KEY)["answered"] == 3


@pytest.mark.parametrize("role", ["ref_b", "ref_c"])
def test_an_intent_with_no_batch_waits_then_frees_its_items(role, tmp_path):
    c, api = cfg(role), FAKES[role]()
    its = items(2)
    api.fail_create = LOST
    clock = [1000.0]
    with pytest.raises(B.Unsettled):
        B.submit_items(its, cfg=c, work=tmp_path, tag={}, send=api, key=KEY, now=lambda: clock[0])
    api.batches.clear()  # the request never reached the API
    api.fail_create = None
    clock[0] += 60
    with pytest.raises(B.Unsettled, match="Try again in 10 minutes"):
        B.submit_items(its, cfg=c, work=tmp_path, tag={}, send=api, key=KEY, now=lambda: clock[0])
    assert api.create_calls == 1
    clock[0] += B.INTENT_WAIT_S
    ids = B.submit_items(its, cfg=c, work=tmp_path, tag={}, send=api, key=KEY, now=lambda: clock[0])
    assert len(ids) == 1 and api.create_calls == 2 and B.intents(tmp_path) == []


@pytest.mark.parametrize("status", [500, 502, 503, 504, 524])
def test_a_gateway_error_on_create_keeps_the_intent(status, tmp_path):
    c, api = cfg("ref_c"), Chat()
    api.fail_create = status
    with pytest.raises(B.Unsettled, match="may have been created"):
        B.submit_items(items(2), cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
    assert len(B.intents(tmp_path)) == 1


@pytest.mark.parametrize("role", ["ref_a", "ref_b", "ref_c"])
def test_a_refused_create_leaves_nothing_behind(role, tmp_path):
    c, api = cfg(role), FAKES[role]()
    api.fail_create = 400
    with pytest.raises(B.ModelError, match="HTTP 400") as e:
        B.submit_items(items(2), cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
    assert not isinstance(e.value, B.Unsettled)
    assert B.intents(tmp_path) == [] and B.waiting_item_ids(tmp_path) == set()
    assert KEY not in str(e.value)


def test_the_shape_without_a_reference_stops_until_someone_settles_it(tmp_path):
    c, api = cfg("ref_a"), Messages()
    its = items(2)
    api.fail_create = LOST
    with pytest.raises(B.Unsettled):
        B.submit_items(its, cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
    api.fail_create = None
    # Nothing else goes out of the folder, other items included.
    with pytest.raises(B.Unsettled, match="adopt_intent"):
        B.submit_items(items(2, 10), cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
    assert api.create_calls == 1
    ref = B.intents(tmp_path)[0]["ref"]
    B.adopt_intent(tmp_path, ref, "msgbatch_01")
    assert B.intents(tmp_path) == [] and B.states(tmp_path)[0]["id"] == "msgbatch_01"
    api.batches["msgbatch_01"]["state"] = "ended"
    assert B.collect_items(cfg=c, work=tmp_path, send=api, key=KEY)["answered"] == 2


def test_dropping_an_intent_frees_its_items_and_bad_names_are_refused(tmp_path):
    c, api = cfg("ref_a"), Messages()
    api.fail_create = LOST
    with pytest.raises(B.Unsettled):
        B.submit_items(items(2), cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
    ref = B.intents(tmp_path)[0]["ref"]
    with pytest.raises(B.ModelError):
        B.adopt_intent(tmp_path, ref, "../../outside")
    with pytest.raises(B.ModelError):
        B.drop_intent(tmp_path, "../" + ref)
    assert len(B.intents(tmp_path)) == 1
    B.drop_intent(tmp_path, ref)
    assert B.waiting_item_ids(tmp_path) == set()


def test_a_stop_between_the_state_file_and_the_intent_is_cleaned_up(tmp_path):
    c, api = cfg("ref_c"), Chat()
    (bid,) = B.submit_items(items(2), cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
    state = B.states(tmp_path)[0]
    # As if the run had died after writing the state and before removing the intent.
    B._write(
        B._intent_path(tmp_path, state["ref"]),
        json.dumps({**state, "written_s": 0, "written": "then"}),
    )
    out = B.settle_intents(tmp_path, cfg=c, send=api, key=KEY)
    assert out == {"adopted": [], "dropped": []} and B.intents(tmp_path) == []
    assert [s["id"] for s in B.states(tmp_path)] == [bid]


def test_an_id_that_could_leave_the_folder_is_refused_and_the_intent_kept(tmp_path):
    c = cfg("ref_c")

    class Evil(Chat):
        def __call__(self, method, url, headers, data):
            status, body = super().__call__(method, url, headers, data)
            if method == "POST" and url.endswith("/v1/batches"):
                return 200, json.dumps({"id": "../../x", "status": "validating"}).encode()
            return status, body

    api = Evil()
    with pytest.raises(B.Unsettled, match="not letters"):
        B.submit_items(items(1), cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
    assert sorted(p.name[:7] for p in tmp_path.iterdir() if p.name != B.LOCK) == ["intent_"]
    assert not (tmp_path.parent / "x.json").exists()


def test_a_file_id_from_the_api_is_checked_before_it_becomes_an_address(tmp_path):
    c, api = cfg("ref_c"), Chat()
    (bid,) = B.submit_items(items(1), cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
    api.batches[bid].update(state="completed", output_file_id="x/../../v1/organization/keys?a=")
    asked = len(api.log)
    with pytest.raises(B.ModelError, match="not letters"):
        B.collect_items(cfg=c, work=tmp_path, send=api, key=KEY)
    assert len(api.log) == asked + 1  # the status request only


# -- the same item is not paid for twice ----------
@pytest.mark.parametrize("role", ["ref_a", "ref_b", "ref_c"])
def test_an_item_waiting_in_the_folder_is_refused(role, tmp_path):
    c, api = cfg(role), FAKES[role]()
    (bid,) = B.submit_items(items(3), cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
    with pytest.raises(B.ModelError, match="1 of the items"):
        B.submit_items(items(2, 2), cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
    assert api.create_calls == 1
    with pytest.raises(B.ModelError, match="twice"):
        B.submit_items(items(1, 7) * 2, cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
    # Once collected, a failed or answered item can go again.
    finish(api, role, bid)
    B.collect_items(cfg=c, work=tmp_path, send=api, key=KEY)
    assert len(B.submit_items(items(2, 2), cfg=c, work=tmp_path, tag={}, send=api, key=KEY)) == 1


def test_one_folder_holds_one_roles_batches(tmp_path):
    api = Chat()
    B.submit_items(items(1), cfg=cfg("ref_c"), work=tmp_path, tag={}, send=api, key=KEY)
    other = {**cfg("ref_c"), "role": "someone_else"}
    with pytest.raises(B.ModelError, match="one folder per role"):
        B.collect_items(cfg=other, work=tmp_path, send=api, key=KEY)
    assert B.cancel_items(cfg=other, work=tmp_path, send=api, key=KEY) == []


# -- limits ----------
def test_a_large_submit_is_split_under_each_apis_limit(tmp_path, monkeypatch):
    c, api = cfg("ref_b"), Generate()
    monkeypatch.setitem(B.ITEM_LIMITS, "generate_content", (5_000, 4_000))
    its = [{**it, "user": "x" * 900} for it in items(7)]
    ids = B.submit_items(its, cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
    assert len(ids) == 3
    sizes = [len(b["req"]["input_config"]["requests"]["requests"]) for b in api.batches.values()]
    assert sizes == [3, 3, 1]
    # Every batch's keys are its own requests, in order, and every item is in exactly one.
    owned = [iid for s in B.states(tmp_path) for (iid,) in s["owners"].values()]
    assert sorted(owned) == [it["item_id"] for it in its]
    assert B.ITEM_LIMITS["chat_completions"][0] <= 50_000
    assert B.ITEM_LIMITS["chat_completions"][1] < 200 * 1024**2


def test_a_failure_partway_keeps_the_batches_already_accepted(tmp_path, monkeypatch):
    c = cfg("ref_b")
    monkeypatch.setitem(B.ITEM_LIMITS, "generate_content", (2, 10**9))

    class SecondFails(Generate):
        def created(self):
            self.create_calls += 1
            if self.create_calls == 2:
                return 429, b'{"error": {"status": "RESOURCE_EXHAUSTED"}}'
            return None

    api = SecondFails()
    its = items(6)
    with pytest.raises(B.ModelError, match="HTTP 429"):
        B.submit_items(its, cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
    assert len(B.states(tmp_path)) == 1 and B.intents(tmp_path) == []
    assert B.waiting_item_ids(tmp_path) == {"item0000", "item0001"}
    # The rerun leaves the accepted items out and sends the rest.
    left = [it for it in its if it["item_id"] not in B.waiting_item_ids(tmp_path)]
    assert len(B.submit_items(left, cfg=c, work=tmp_path, tag={}, send=api, key=KEY)) == 2


# -- where the key may go ----------
@pytest.mark.parametrize(
    "change",
    [
        {"batch_endpoint": "http://api.openai.com/v1/batches"},
        {"batch_files_endpoint": "https://files.example.com/v1/files"},
        {"batch_files_endpoint": "https://api.openai.com:8443/v1/files"},
        {"batch_files_endpoint": None},
        {"batch_status_endpoint": "https://example.com/v1/batches/{id}"},
        {"batch_endpoint": None},
    ],
)
def test_a_batch_address_off_the_endpoints_host_sends_nothing(change, tmp_path):
    c, api = {**cfg("ref_c"), **change}, Chat()
    with pytest.raises(B.ModelError):
        B.submit_items(items(1), cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
    assert api.log == [] and list(tmp_path.iterdir()) == []


def test_the_inline_shape_needs_its_own_status_address(tmp_path):
    c, api = {**cfg("ref_b"), "batch_status_endpoint": None}, Generate()
    with pytest.raises(B.ModelError, match="batch_status_endpoint"):
        B.submit_items(items(1), cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
    assert api.log == []


def test_a_results_address_on_another_host_is_not_fetched(tmp_path):
    c, api = cfg("ref_a"), Messages()
    (bid,) = B.submit_items(items(1), cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
    api.batches[bid].update(state="ended", results_url="https://results.example.com/x")
    with pytest.raises(B.ModelError, match="not on the API's host"):
        B.collect_items(cfg=c, work=tmp_path, send=api, key=KEY)
    assert all(host(u) == "api.anthropic.com" for _m, u in api.log)


def test_no_key_means_nothing_is_sent(tmp_path, monkeypatch):
    for name in ("OPENAI_API_KEY",):
        monkeypatch.delenv(name, raising=False)
    api = Chat()
    with pytest.raises(B.ModelError, match="no key"):
        B.submit_items(items(1), cfg=cfg("ref_c"), work=tmp_path, tag={}, send=api)
    assert api.log == []


def test_the_configured_batch_addresses_are_the_providers_own():
    for role, want in FAKES.items():
        c = cfg(role)
        assert host(B._create_url(c)) == want.host == host(c["endpoint"].format(model="m"))
        assert host(B._status_url(c, "abc")) == want.host
        assert host(B._cancel_url(c, "abc")) == want.host
    assert B._status_url(cfg("ref_b"), "abc").endswith("/v1beta/batches/abc")
    assert B._cancel_url(cfg("ref_b"), "abc").endswith("/v1beta/batches/abc:cancel")
    assert B._file_url(cfg("ref_c"), "file-1") == "https://api.openai.com/v1/files/file-1/content"
    assert B._request_path(cfg("ref_c")) == "/v1/chat/completions"


# -- stopping ----------
@pytest.mark.parametrize("role", ["ref_a", "ref_b", "ref_c"])
def test_cancel_asks_the_api_to_stop_what_is_not_collected(role, tmp_path):
    c, api = cfg(role), FAKES[role]()
    (bid,) = B.submit_items(items(2), cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
    assert B.cancel_items(cfg=c, work=tmp_path, send=api, key=KEY) == [bid]
    method, url = api.log[-1]
    assert method == "POST" and "cancel" in url and bid in url
    s = B.collect_items(cfg=c, work=tmp_path, send=api, key=KEY)
    if role == "ref_a":  # this API answers a stopped batch request by request
        assert s["ended"] == 1
    else:
        assert s["failed"] == 2 and s["answered"] == 0
        assert {r["reason"] for r in rows(tmp_path, bid)} == {"no reply: batch cancelled"}
    assert B.cancel_items(cfg=c, work=tmp_path, send=api, key=KEY) == []


# -- the cache setting and the price of cache writes ----------
def test_the_cache_setting_goes_with_every_request_single_or_batched(tmp_path):
    c, api = cfg("ref_c"), Chat()
    assert c["request_extra"] == {"prompt_cache_options": {"mode": "explicit"}}
    _url, _headers, body = M.Client(c, key=KEY, effort="high")._request("s", "u")
    assert body["prompt_cache_options"] == {"mode": "explicit"}
    B.submit_items(items(2), cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
    assert all(b["prompt_cache_options"] == {"mode": "explicit"} for b in wire_bodies(api, "ref_c"))
    # The other two roles send nothing new.
    for role in ("ref_a", "ref_b"):
        assert "prompt_cache_options" not in M.request_body(cfg(role), "s", "u", effort="high")


def test_request_extra_cannot_replace_a_field_the_code_sets():
    for field in ("model", "messages", "reasoning_effort"):
        c = {**cfg("ref_c"), "request_extra": {field: "x"}}
        with pytest.raises(M.ModelError, match="may not replace"):
            M.request_body(c, "s", "u", effort="high")
    with pytest.raises(M.ModelError, match="must be a map"):
        M.request_body({**cfg("ref_c"), "request_extra": ["x"]}, "s", "u")
    # A role without it sends what it always sent.
    plain = {k: v for k, v in cfg("ref_c").items() if k != "request_extra"}
    assert list(M.request_body(plain, "s", "u", effort="high")) == [
        "model",
        "max_completion_tokens",
        "messages",
        "reasoning_effort",
    ]


def test_cache_writes_are_priced_as_the_usage_page_billed_the_trial():
    # OpenAI's usage page for the trial (2026-12-13): 40 requests, 69,072 input tokens of
    # which 68,952 were billed as cache writes, 2,541 output tokens, $0.79.
    c = cfg("ref_c")
    billed = M.cost_usd(c, 69_072, 2_541, cache_write_tokens=68_952)
    assert billed == pytest.approx(0.69 + 0.10 + 0.00096, abs=0.005)
    assert round(billed, 2) == 0.79
    # What the trial recorded, at the input price for every token.
    assert M.cost_usd(c, 69_072, 2_541, cache_write_tokens=0) == pytest.approx(0.654, abs=0.001)
    # With the cache setting working nothing is written: the batch price is half of that.
    assert M.cost_usd(c, 69_072, 2_541, cache_write_tokens=0, batch=True) == pytest.approx(
        0.327, abs=0.001
    )


def test_a_reply_without_a_cache_count_is_priced_at_the_dearer_reading():
    c = cfg("ref_c")
    assert M.cost_usd(c, 1_000_000, 0, cache_write_tokens=None) == pytest.approx(10.0)
    assert M.cost_usd(c, 1_000_000, 0, cache_write_tokens=0) == pytest.approx(8.0)
    # A count larger than the input, or below zero, cannot move the cost outside its range.
    assert M.cost_usd(c, 1_000_000, 0, cache_write_tokens=9_999_999) == pytest.approx(10.0)
    assert M.cost_usd(c, 1_000_000, 0, cache_write_tokens=-5) == pytest.approx(8.0)
    # A role with no cache-write price is priced as before, whatever the reply says.
    a = cfg("ref_a")
    assert M.cost_usd(a, 1_000_000, 0, cache_write_tokens=None) == pytest.approx(8.0)
    assert M.cost_usd(a, 1_000_000, 0, cache_write_tokens=500_000) == pytest.approx(8.0)
    assert P.cost_usd(a, 1000, 1000) == pytest.approx(0.048)


def test_the_reply_parser_reads_the_cache_count_only_when_it_is_a_count():
    def reply(details):
        usage = {"prompt_tokens": 2000, "completion_tokens": 10}
        if details is not None:
            usage["prompt_tokens_details"] = details
        return M.parse_reply("chat_completions", {"choices": [{}], "usage": usage})

    assert reply({"cache_write_tokens": 1500, "cached_tokens": 0}).cache_write_tokens == 1500
    assert reply({"cache_write_tokens": 0}).cache_write_tokens == 0
    for bad in (None, {}, {"cache_write_tokens": "1500"}, {"cache_write_tokens": -1}, [1500]):
        assert reply(bad).cache_write_tokens is None
    assert M.parse_reply("messages", {"usage": {}}).cache_write_tokens is None


def test_the_worst_case_counts_input_at_the_dearest_price_and_batch_at_its_discount():
    c = cfg("ref_c")
    worst = P.worst_case_usd(c, "s" * 500_000, "u" * 500_000)
    assert worst == pytest.approx(10.0 + 32_000 / 1e6 * 40.0)
    assert P.worst_case_usd(c, "s" * 500_000, "u" * 500_000, batch=True) == pytest.approx(worst / 2)
    a = cfg("ref_a")
    assert P.worst_case_usd(a, "s" * 1_000_000, "") == pytest.approx(8.0 + 32_000 / 1e6 * 40.0)


def test_the_trial_stores_the_cache_count_and_prices_with_it(tmp_path):
    # A reply as the chat_completions API sends it when it wrote the prompt to its cache.
    payload = {
        "model": "gpt-6.3-astra",
        "choices": [{"message": {"content": ANSWER}, "finish_reason": "stop"}],
        "usage": {
            "prompt_tokens": 1727,
            "completion_tokens": 64,
            "prompt_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 1724},
        },
    }
    client = M.Client(
        cfg("ref_c"), key=KEY, transport=lambda *a: (200, payload, {}), sleep=lambda s: None
    )
    r = client.complete("s", "u")
    assert r.cache_write_tokens == 1724
    cost = P.cost_usd(
        client.cfg, r.input_tokens, r.output_tokens, cache_write_tokens=r.cache_write_tokens
    )
    assert cost == pytest.approx((3 * 8 + 1724 * 10 + 64 * 40) / 1e6)


# -- small parts ----------
def test_the_upload_form_keeps_its_boundary_out_of_the_content(monkeypatch):
    names = iter(["a" * 32, "b" * 32])
    monkeypatch.setattr(B.uuid, "uuid4", lambda: type("U", (), {"hex": next(names)})())
    ctype, body = B._multipart({"purpose": "batch"}, "f.jsonl", b"x" + b"a" * 32 + b"y")
    assert ctype.endswith("boundary=" + "b" * 32)
    assert body.count(b"--" + b"b" * 32) == 3


def test_an_unknown_shape_or_an_empty_item_id_is_refused(tmp_path):
    with pytest.raises(B.ModelError, match="no batch path"):
        B.submit_items(items(1), cfg=cfg("jev"), work=tmp_path, tag={}, send=Chat(), key=KEY)
    for bad in ("", 7, None):
        with pytest.raises(B.ModelError):
            B.item_requests([{"item_id": bad, "system": "s", "user": "u"}], cfg=cfg("ref_c"))


def test_the_old_array_path_still_reads_only_its_own_kind_of_folder(tmp_path):
    # The headline labeler's submit and collect are unchanged; pending_item_ids reads both.
    api = Chat()
    B.submit_items(items(2), cfg=cfg("ref_c"), work=tmp_path, tag={}, send=api, key=KEY)
    assert B.pending_item_ids(tmp_path) == {"item0000", "item0001"}
