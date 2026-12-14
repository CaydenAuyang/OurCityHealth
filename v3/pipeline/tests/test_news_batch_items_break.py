"""Break and security pass on the item batch paths (PR 79): each test failed on 1e3863a0
before its fix.

No network and no model call: the three APIs are the stand-ins of ``test_news_batch_items``.
"""

from __future__ import annotations

import hashlib
import http.client
import json
import urllib.parse

import pytest

from och_pipeline.news import batches as B
from och_pipeline.news import models as M

from .test_news_batch_items import (
    FAKES,
    KEY,
    Chat,
    Generate,
    Messages,
    cfg,
    finish,
    items,
    rows,
)


def submit(its, role, work, api, **kw):
    return B.submit_items(its, cfg=cfg(role), work=work, tag={}, send=api, key=KEY, **kw)


def item_sets(api, role: str) -> list[frozenset]:
    """The items each batch at the stand-in carries, from the request bodies it received."""

    def texts(bodies):
        return frozenset(json.dumps(b, sort_keys=True) for b in bodies)

    if role == "ref_a":
        return [texts(r["params"] for r in b["requests"]) for b in api.batches.values()]
    if role == "ref_b":
        return [
            texts(r["request"] for r in b["req"]["input_config"]["requests"]["requests"])
            for b in api.batches.values()
        ]
    return [
        texts(
            json.loads(x)["body"]
            for x in api.files[b["req"]["input_file_id"]].decode().splitlines()
        )
        for b in api.batches.values()
    ]


# -- a batch is created once: two runs on one folder ----------
@pytest.mark.parametrize("role", ["ref_a", "ref_b", "ref_c"])
def test_a_second_submit_started_before_the_first_wrote_its_intent_is_refused(
    role, tmp_path, monkeypatch
):
    """Two runs on one folder. The second starts after the first has checked that none of
    its items is waiting and before the first has written its intent: both checks pass, and
    without a lock on the folder both create a batch of the same items."""
    api = FAKES[role]()
    its = items(3)
    real_split, second = B.split, []

    def split_with_a_second_run_inside(*a, **k):
        if not second:
            second.append(None)
            try:
                second.append(submit(its, role, tmp_path, api))
            except B.ModelError as e:
                second.append(e)
        return real_split(*a, **k)

    monkeypatch.setattr(B, "split", split_with_a_second_run_inside)
    submit(its, role, tmp_path, api)
    assert isinstance(second[1], B.ModelError), "the second run was let in"
    assert "already" in str(second[1])
    assert api.create_calls == 1 and len(api.batches) == 1
    assert len(B.states(tmp_path)) == 1


def test_a_slow_upload_does_not_let_a_second_run_drop_the_intent_and_send_again(tmp_path):
    """The intent is written before the request file goes up. An upload of ten minutes used
    to make the intent old enough for a second run to drop it ("no batch was created") and
    submit the same items, while the first run was still about to create its batch."""
    its = items(2)
    clock = [1000.0]
    seen = []

    class SlowUpload(Chat):
        def __call__(self, method, url, headers, data):
            if method == "POST" and url.endswith("/v1/files") and not seen:
                seen.append(None)
                clock[0] += B.INTENT_WAIT_S + 60  # the upload takes eleven minutes
                try:
                    seen.append(submit(its, "ref_c", tmp_path, self, now=lambda: clock[0]))
                except B.ModelError as e:
                    seen.append(e)
            return super().__call__(method, url, headers, data)

    api = SlowUpload()
    submit(its, "ref_c", tmp_path, api, now=lambda: clock[0])
    assert isinstance(seen[1], B.ModelError)
    assert api.create_calls == 1 and len(api.batches) == 1


def test_the_wait_on_a_lost_create_counts_from_the_create_request_not_from_the_upload(tmp_path):
    """One run, then another after it. The first uploads for eleven minutes, sends the create
    request and loses the reply. A second run seconds later must not read the intent as ten
    minutes old: the API may simply not list the new batch yet."""
    its = items(2)
    clock = [1000.0]

    class SlowThenLost(Chat):
        hidden = True  # the list does not show the new batch yet

        def __call__(self, method, url, headers, data):
            path = urllib.parse.urlsplit(url).path
            if method == "POST" and path == "/v1/files":
                clock[0] += B.INTENT_WAIT_S + 60
            if method == "GET" and path == "/v1/batches" and self.hidden:
                return 200, b'{"data": [], "has_more": false}'
            return super().__call__(method, url, headers, data)

    api = SlowThenLost()
    api.fail_create = TimeoutError("timed out")
    with pytest.raises(B.Unsettled):
        submit(its, "ref_c", tmp_path, api, now=lambda: clock[0])
    api.fail_create = None
    clock[0] += 5
    with pytest.raises(B.Unsettled, match="Try again"):
        submit(its, "ref_c", tmp_path, api, now=lambda: clock[0])
    assert api.create_calls == 1 and len(B.intents(tmp_path)) == 1
    # Once the list shows it, it is adopted and nothing is created again.
    api.hidden = False
    with pytest.raises(B.ModelError, match="already in a batch"):
        submit(its, "ref_c", tmp_path, api, now=lambda: clock[0])
    assert api.create_calls == 1 and len(B.states(tmp_path)) == 1


# -- a batch is created once: replies that leave it open ----------
@pytest.mark.parametrize("status", [501, 507, 520, 521, 522, 530, 599])
@pytest.mark.parametrize("role", ["ref_a", "ref_b", "ref_c"])
def test_any_server_side_error_on_create_keeps_the_intent(status, role, tmp_path):
    """Only a refusal (a 4xx) says no batch exists. A 520 from the gateway in front of the
    API, or any other 5xx, can follow a create the API carried out."""
    api = FAKES[role]()
    api.fail_create = status
    with pytest.raises(B.Unsettled, match="may have been created"):
        submit(items(2), role, tmp_path, api)
    assert len(B.intents(tmp_path)) == 1
    assert B.waiting_item_ids(tmp_path) == {"item0000", "item0001"}


@pytest.mark.parametrize("lost", [http.client.IncompleteRead(b""), http.client.BadStatusLine("x")])
def test_a_create_reply_cut_off_midway_is_a_lost_reply(lost, tmp_path):
    api = Chat()
    api.fail_create = lost
    with pytest.raises(B.Unsettled, match="got no reply"):
        submit(items(2), "ref_c", tmp_path, api)
    assert len(B.intents(tmp_path)) == 1


@pytest.mark.parametrize("role", ["ref_b", "ref_c"])
def test_a_list_that_was_cut_short_does_not_prove_there_is_no_batch(role, tmp_path, monkeypatch):
    """The lookup reads a limited number of list pages. A batch further down an account's
    list was taken for "never created": the intent was dropped and its items sent again."""
    monkeypatch.setattr(B, "_LIST_PAGES", 2)
    its = items(2)
    clock = [1000.0]

    class LongList(FAKES[role]):
        def __call__(self, method, url, headers, data):
            parts = urllib.parse.urlsplit(url)
            if method == "GET" and parts.path in ("/v1/batches", "/v1beta/batches"):
                # Every page is full of other people's batches and says there is more.
                if role == "ref_c":
                    page = [{"id": f"batch_x{i}", "metadata": None} for i in range(3)]
                    body = {"data": page, "has_more": True, "last_id": "batch_x2"}
                else:
                    page = [{"name": f"batches/x{i}", "metadata": {}} for i in range(3)]
                    body = {"operations": page, "nextPageToken": "more"}
                self.seen(method, url, headers)
                return 200, json.dumps(body).encode()
            return super().__call__(method, url, headers, data)

    api = LongList()
    api.fail_create = TimeoutError("timed out")
    with pytest.raises(B.Unsettled):
        submit(its, role, tmp_path, api, now=lambda: clock[0])
    api.fail_create = None
    clock[0] += B.INTENT_WAIT_S * 3
    with pytest.raises(B.Unsettled, match="list"):
        submit(its, role, tmp_path, api, now=lambda: clock[0])
    assert api.create_calls == 1 and len(B.intents(tmp_path)) == 1


@pytest.mark.parametrize(
    ("role", "body"),
    [
        ("ref_c", {"object": "list", "batches": [{"id": "batch_01"}]}),
        ("ref_c", {"data": ["batch_01"], "has_more": False}),
        ("ref_b", {"items": [{"name": "batches/gb01"}]}),
        ("ref_b", {"operations": "batches/gb01"}),
        ("ref_b", ["batches/gb01"]),
    ],
)
def test_a_list_reply_this_code_cannot_read_does_not_prove_there_is_no_batch(role, body, tmp_path):
    """The list call has only been seen live with no batch in it. If a list with batches in
    it has another shape than the code expects, "not listed" must not be read from it."""
    its = items(2)
    clock = [1000.0]

    class OddList(FAKES[role]):
        def __call__(self, method, url, headers, data):
            parts = urllib.parse.urlsplit(url)
            if method == "GET" and parts.path in ("/v1/batches", "/v1beta/batches"):
                self.seen(method, url, headers)
                return 200, json.dumps(body).encode()
            return super().__call__(method, url, headers, data)

    api = OddList()
    api.fail_create = TimeoutError("timed out")
    with pytest.raises(B.Unsettled):
        submit(its, role, tmp_path, api, now=lambda: clock[0])
    api.fail_create = None
    clock[0] += B.INTENT_WAIT_S * 3
    with pytest.raises(B.ModelError, match="list"):
        submit(its, role, tmp_path, api, now=lambda: clock[0])
    assert api.create_calls == 1 and len(B.intents(tmp_path)) == 1


@pytest.mark.parametrize("role", ["ref_b", "ref_c"])
def test_the_lookup_can_be_shown_to_work_on_a_real_batch(role, tmp_path):
    """``check_lookup``: after a first small batch, ask the list for the folder's own
    batches by their reference. Only a lookup that finds them makes a dropped intent safe."""
    api = FAKES[role]()
    (bid,) = submit(items(2), role, tmp_path, api)
    out = B.check_lookup(tmp_path, cfg=cfg(role), send=api, key=KEY)
    assert out == {"batches": 1, "found": [bid], "not_found": []}
    api.batches.clear()  # as if the list did not show our reference
    out = B.check_lookup(tmp_path, cfg=cfg(role), send=api, key=KEY)
    assert out == {"batches": 1, "found": [], "not_found": [bid]}


# -- ids from the API ----------
@pytest.mark.parametrize("role", ["ref_a", "ref_b", "ref_c"])
def test_an_id_the_folder_already_holds_does_not_overwrite_that_batch(role, tmp_path):
    """A create reply that names a batch the folder already has (a replayed or cached reply)
    used to overwrite that batch's state file: its items stopped waiting and could be sent
    again, and its replies were never collected."""

    class SameId(FAKES[role]):
        def __call__(self, method, url, headers, data):
            status, body = super().__call__(method, url, headers, data)
            if method == "POST" and status == 200 and b"msgbatch_0" in body:
                body = body.replace(b"msgbatch_02", b"msgbatch_01")
            if method == "POST" and status == 200 and b'"batch_0' in body:
                body = body.replace(b"batch_02", b"batch_01")
            if method == "POST" and status == 200 and b"batches/gb0" in body:
                body = body.replace(b"gb02", b"gb01")
            return status, body

    api = SameId()
    (first,) = submit(items(2), role, tmp_path, api)
    with pytest.raises(B.Unsettled, match="already"):
        submit(items(2, 10), role, tmp_path, api)
    (state,) = B.states(tmp_path)
    assert state["id"] == first
    assert sorted(i for (i,) in state["owners"].values()) == ["item0000", "item0001"]
    assert len(B.intents(tmp_path)) == 1
    assert B.waiting_item_ids(tmp_path) == {"item0000", "item0001", "item0010", "item0011"}


def test_adopting_an_id_the_folder_already_holds_is_refused(tmp_path):
    api = Messages()
    (first,) = submit(items(2), "ref_a", tmp_path, api)
    api.fail_create = TimeoutError("timed out")
    with pytest.raises(B.Unsettled):
        submit(items(2, 10), "ref_a", tmp_path, api)
    ref = B.intents(tmp_path)[0]["ref"]
    with pytest.raises(B.ModelError, match="already"):
        B.adopt_intent(tmp_path, ref, first)
    assert len(B.intents(tmp_path)) == 1 and len(B.states(tmp_path)) == 1


# -- a reply goes to its own item ----------
class Echo(Messages):
    """Answers every request with the user text it was sent, so a reply shows whose it is."""

    def __call__(self, method, url, headers, data):
        status, body = super().__call__(method, url, headers, data)
        path = urllib.parse.urlsplit(url).path
        if path.endswith("/results"):
            bid = path.split("/")[-2]
            sent = {
                r["custom_id"]: r["params"]["messages"][0]["content"]
                for r in self.batches[bid]["requests"]
            }
            out = []
            for line in body.decode().splitlines():
                r = json.loads(line)
                r["result"]["message"]["content"][0]["text"] = sent[r["custom_id"]]
                out.append(json.dumps(r))
            body = "\n".join(out).encode()
        return status, body


def test_a_batch_adopted_under_the_wrong_id_gives_no_item_another_items_reply(tmp_path):
    """On the shape whose batches carry no reference, a lost create is settled by hand with
    a batch id read off the account's list. With request ids that were the same in every
    batch (q0000000, q0000001, ...) the wrong id attached another batch's replies to this
    folder's items, row for row, and nothing showed."""
    api = Echo()
    other = tmp_path / "other"
    (theirs,) = submit(items(3, 100), "ref_a", other, api)
    api.fail_create = TimeoutError("timed out")
    mine = items(3)
    with pytest.raises(B.Unsettled):
        submit(mine, "ref_a", tmp_path / "mine", api)
    api.fail_create = None
    ref = B.intents(tmp_path / "mine")[0]["ref"]
    B.adopt_intent(tmp_path / "mine", ref, theirs)  # the mistake
    api.batches[theirs]["state"] = "ended"
    with pytest.raises(B.ModelError, match="not this batch's"):
        B.collect_items(cfg=cfg("ref_a"), work=tmp_path / "mine", send=api, key=KEY)
    assert not B.results_path(tmp_path / "mine", theirs).exists()
    assert B.waiting_item_ids(tmp_path / "mine") == {it["item_id"] for it in mine}


@pytest.mark.parametrize("role", ["ref_a", "ref_b", "ref_c"])
def test_a_request_id_names_its_item_and_fits_every_api(role, tmp_path):
    api = FAKES[role]()
    its = items(3)
    submit(its, role, tmp_path, api)
    (state,) = B.states(tmp_path)
    for cid, (iid,) in state["owners"].items():
        assert hashlib.sha256(iid.encode()).hexdigest()[:16] in cid
        # The strictest of the three: 1 to 64 letters, digits, '_' or '-'.
        assert B.re.fullmatch(r"[A-Za-z0-9_-]{1,64}", cid)
    # A second submit of other items shares no request id with the first.
    finish(api, role, state["id"])
    B.collect_items(cfg=cfg(role), work=tmp_path, send=api, key=KEY)
    submit(items(3, 50), role, tmp_path, api)
    a, b = (set(s["owners"]) for s in B.states(tmp_path))
    assert not a & b


def test_rows_of_a_batch_matched_by_position_say_so(tmp_path):
    api = Generate()
    (bid,) = submit(items(3), "ref_b", tmp_path, api)
    api.batches[bid].update(state="BATCH_STATE_SUCCEEDED", keys=False)
    B.collect_items(cfg=cfg("ref_b"), work=tmp_path, send=api, key=KEY)
    assert {r.get("matched_by") for r in rows(tmp_path, bid)} == {"position"}


def test_a_tag_cannot_replace_a_rows_own_field(tmp_path):
    api = Messages()
    for bad in ({"item_id": "x"}, {"ok": True}, {"cost_usd": 0}, {"batch": "b"}):
        with pytest.raises(B.ModelError, match="tag"):
            B.submit_items(items(1), cfg=cfg("ref_a"), work=tmp_path, tag=bad, send=api, key=KEY)
    assert api.create_calls == 0 and B.intents(tmp_path) == []


# -- collecting ----------
@pytest.mark.parametrize("count", ["1e999", "Infinity", "-Infinity", "NaN"])
def test_a_token_count_that_is_not_a_number_does_not_stop_the_collect(count, tmp_path):
    """Python's JSON reader takes 1e999 and Infinity as numbers; turning one into a whole
    number raised an error nothing caught, so the batch could never be collected."""

    class Odd(Messages):
        def __call__(self, method, url, headers, data):
            status, body = super().__call__(method, url, headers, data)
            if url.endswith("/results"):
                lines = body.decode().splitlines()
                lines[0] = lines[0].replace('"input_tokens": 1000', f'"input_tokens": {count}')
                body = "\n".join(lines).encode()
            return status, body

    api = Odd()
    (bid,) = submit(items(3), "ref_a", tmp_path, api)
    api.batches[bid]["state"] = "ended"
    out = B.collect_items(cfg=cfg("ref_a"), work=tmp_path, send=api, key=KEY)
    got = rows(tmp_path, bid)
    assert out["answered"] + out["failed"] == 3 and len(got) == 3
    bad = got[0]
    # Answered by the API (so billed), and not priced from a count that is no count.
    assert bad["answered"] is True and "cost_usd" not in bad
    assert not (bad["ok"] and bad["metered"])


def test_a_single_reply_with_such_a_count_is_an_unreadable_reply_not_a_crash():
    """``Client.complete`` and ``collect_items`` both catch ValueError from the reader."""
    for api, usage in (
        ("messages", {"usage": {"input_tokens": float("inf"), "output_tokens": 5}}),
        ("chat_completions", {"usage": {"prompt_tokens": 5, "completion_tokens": float("inf")}}),
        ("generate_content", {"usageMetadata": {"promptTokenCount": float("inf")}}),
    ):
        with pytest.raises(ValueError, match="not a number"):
            M.parse_reply(api, usage)


def test_the_tie_breakers_thinking_is_counted_when_only_the_total_shows_it():
    """generate_content: output is the visible tokens plus the thinking tokens. A reply that
    leaves the thinking count out still gives the total, and the total must not be ignored:
    at this role's effort thinking is most of the bill."""
    reply = M.parse_reply(
        "generate_content",
        {
            "candidates": [{"content": {"parts": [{"text": "{}"}]}}],
            "usageMetadata": {
                "promptTokenCount": 3000,
                "candidatesTokenCount": 100,
                "totalTokenCount": 4000,
            },
        },
    )
    assert reply.input_tokens == 3000 and reply.output_tokens == 1000 and reply.metered
    # The usual reply, where the three counts add up to the total, reads as before.
    reply = M.parse_reply(
        "generate_content",
        {
            "usageMetadata": {
                "promptTokenCount": 3000,
                "candidatesTokenCount": 100,
                "thoughtsTokenCount": 900,
                "totalTokenCount": 4000,
            }
        },
    )
    assert reply.output_tokens == 1000 and reply.metered


def test_one_batch_that_cannot_be_collected_does_not_hold_back_the_others(tmp_path):
    api = Generate()
    monkey_limit = B.ITEM_LIMITS["generate_content"]
    B.ITEM_LIMITS["generate_content"] = (2, 10**9)
    try:
        ids = submit(items(6), "ref_b", tmp_path, api)
    finally:
        B.ITEM_LIMITS["generate_content"] = monkey_limit
    assert len(ids) == 3
    for bid in ids:
        api.batches[bid]["state"] = "BATCH_STATE_SUCCEEDED"
    first = sorted(ids)[0]
    api.batches[first].update(keys=False, keep=1)  # one reply for two requests, no keys
    with pytest.raises(B.ModelError, match="2 other"):
        B.collect_items(cfg=cfg("ref_b"), work=tmp_path, send=api, key=KEY)
    done = {s["id"]: s["collected"] for s in B.states(tmp_path)}
    assert done == {bid: bid != first for bid in ids}
    for bid in ids:
        assert B.results_path(tmp_path, bid).exists() == (bid != first)


@pytest.mark.parametrize(
    "address",
    [
        "https://[not-an-address",
        "https://api.anthropic.com:x/r",
        # Read one way by the check and another by the library that sends the request.
        "https://evil.example\\@api.anthropic.com/r",
        "https://someone@api.anthropic.com/r",
        "https://api.anthropic.com/r\n",
        "https://api.anthropic.com/ r",
        "https://api.anthropic.com\t/r",
        "http://api.anthropic.com/r",
        "https://api.anthropic.com.evil.example/r",
    ],
)
def test_a_results_address_that_is_not_plainly_on_the_apis_host_is_not_fetched(address, tmp_path):
    api = Messages()
    (bid,) = submit(items(1), "ref_a", tmp_path, api)
    api.batches[bid].update(state="ended", results_url=address)
    asked = len(api.log)
    with pytest.raises(B.ModelError, match="results address"):
        B.collect_items(cfg=cfg("ref_a"), work=tmp_path, send=api, key=KEY)
    assert len(api.log) == asked + 1  # the status request only: the key went nowhere else


# -- cancelling ----------
@pytest.mark.parametrize("role", ["ref_a", "ref_b", "ref_c"])
def test_cancel_asks_every_batch_even_when_the_api_refuses_one(role, tmp_path, monkeypatch):
    """Stopping is for when money is running. A batch the API would not cancel (it had
    finished, say, and this API answers that with a 400) used to end the loop: the batches
    after it were never asked to stop."""
    monkeypatch.setitem(B.ITEM_LIMITS, cfg(role)["api"], (1, 10**9))
    asked = []

    class RefusesFirst(FAKES[role]):
        def __call__(self, method, url, headers, data):
            if method == "POST" and url.rstrip("/").endswith("cancel"):
                asked.append(url)
                if len(asked) == 1:
                    self.seen(method, url, headers)
                    return 400, b'{"error": {"message": "already completed"}}'
            return super().__call__(method, url, headers, data)

    api = RefusesFirst()
    ids = submit(items(3), role, tmp_path, api)
    assert len(ids) == 3
    with pytest.raises(B.ModelError, match="2 of 3"):
        B.cancel_items(cfg=cfg(role), work=tmp_path, send=api, key=KEY)
    assert len(asked) == 3


# -- the key ----------
def test_a_key_passed_in_is_cleaned_like_one_from_the_environment(tmp_path):
    """A key ending in a line break goes into a header as it is; the HTTP library then
    refuses the header and prints it, key and all, in its error."""
    api = Messages()  # asserts the header is exactly KEY
    B.submit_items(items(1), cfg=cfg("ref_a"), work=tmp_path, tag={}, send=api, key=KEY + "\n")
    with pytest.raises(B.ModelError) as e:
        B.submit_items(
            items(1, 5), cfg=cfg("ref_a"), work=tmp_path, tag={}, send=api, key="bad key"
        )
    assert "bad key" not in str(e.value)


@pytest.mark.parametrize("role", ["ref_a", "ref_b", "ref_c"])
@pytest.mark.parametrize("step", ["create", "status", "list", "results", "cancel"])
def test_an_error_reply_that_repeats_the_request_does_not_put_the_key_in_the_error(
    role, step, tmp_path
):
    """Some gateways answer an error with the request they received, headers included. The
    first 300 bytes of an error reply go into the exception's text, and from there into a
    terminal, a log or a pull request."""

    class Parrot(FAKES[role]):
        echo = ""

        def __call__(self, method, url, headers, data):
            path = urllib.parse.urlsplit(url).path
            if (
                self.echo == "all"
                or (self.echo == "list" and method == "GET" and path.endswith("/batches"))
                or (self.echo == "results" and ("/results" in path or "/content" in path))
            ):
                self.seen(method, url, headers)
                return 400, json.dumps({"you_sent": headers}).encode()
            return super().__call__(method, url, headers, data)

    api, c = Parrot(), cfg(role)
    if step in ("list", "results") and (role == "ref_a") == (step == "list"):
        pytest.skip("this shape makes no such request")
    with pytest.raises(B.ModelError, match="HTTP 400") as e:
        if step == "create":
            api.echo = "all"
            B.submit_items(items(1), cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
        elif step == "list":
            api.fail_create = TimeoutError("timed out")
            with pytest.raises(B.Unsettled):
                B.submit_items(items(1), cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
            api.echo = "list"
            B.submit_items(items(1), cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
        else:
            (bid,) = B.submit_items(items(1), cfg=c, work=tmp_path, tag={}, send=api, key=KEY)
            if step == "results":
                finish(api, role, bid)
            api.echo = "results" if step == "results" else "all"
            if step == "cancel":
                B.cancel_items(cfg=c, work=tmp_path, send=api, key=KEY)
            else:
                B.collect_items(cfg=c, work=tmp_path, send=api, key=KEY)
    assert KEY not in str(e.value) and "key removed" in str(e.value)


@pytest.mark.parametrize(
    "location",
    [
        "https://user@api.example.test/r",
        "https://x%2f@api.example.test/r",
        "https://evil.test\\@api.example.test/r",
        "https://api.example.test/r\n",
        "https://api.example.test:x/r",
        "https://[api.example.test/r",
    ],
)
def test_a_redirect_that_is_not_plainly_to_the_same_host_is_not_followed(location):
    """The redirect check read the new address with one reader and the request is sent by
    another. It now holds a redirect to the rule a results address is held to: an address
    with a name before an "@", a backslash or a line break is not followed, and one that
    cannot be read is not followed either (it raised from inside the request)."""
    import urllib.request

    h = B._SameHostRedirect()
    req = urllib.request.Request(
        "https://api.example.test/v1/batches", headers={"x-api-key": KEY}, method="GET"
    )
    assert h.redirect_request(req, None, 302, "Found", {}, location) is None
