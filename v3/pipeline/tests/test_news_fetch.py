"""The page fetcher under hostile input (break and security pass, 2026-12-12). It reads
addresses that come from outside (GDELT), so it has to hold when a page is slow, huge, oddly
encoded, or points somewhere it should not go. Throwaway servers on this machine stand in for
the web; nothing here leaves it. Each test failed on the fetcher as it was."""

from __future__ import annotations

import http.server
import json
import threading
import time

import pytest

from och_pipeline.news import fetch as F

ARTICLE = (
    b"<html><head><title>Internal admin page title</title></head><body>"
    b"<p>internal words one two three four five six seven eight</p></body></html>"
)


class _Serve:
    def __init__(self, respond):
        outer = self
        self.requests = []

        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                outer.requests.append(self.path)
                respond(self)

            def log_message(self, *a):
                pass

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.server.server_port

    def __enter__(self):
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *a):
        self.server.shutdown()
        self.server.server_close()


def _page(h, body=ARTICLE):
    h.send_response(200)
    h.send_header("content-type", "text/html")
    h.send_header("content-length", str(len(body)))
    h.end_headers()
    h.wfile.write(body)


def _item(url):
    return {"item_id": "x", "url": url, "pdate": "2026-01-01"}


def _no_archive(monkeypatch):
    """Keep the tests off the Internet Archive: its lookup finds nothing."""
    monkeypatch.setattr(F, "archive_url", lambda url, pdate, get: None)


def _name_is_public(monkeypatch, name="news.example.test", reachable=True):
    """Let one made-up public name reach this machine's test server, so the tests can tell a
    public first hop from a private second one. Every other name is looked up as usual.
    ``reachable=False`` leaves the check on the address the connection lands on as it is."""
    real = getattr(F, "_addresses", None)

    def addresses(host):
        if host == name:
            return ["93.184.216.34"]
        return real(host) if real else []

    monkeypatch.setattr(F, "_addresses", addresses, raising=False)
    if reachable:
        monkeypatch.setattr(F, "_peer_ok", lambda address: True, raising=False)
    # the name still has to connect to the test server
    import socket

    real_gai = socket.getaddrinfo

    def gai(host, *a, **k):
        return real_gai("127.0.0.1" if host == name else host, *a, **k)

    monkeypatch.setattr(socket, "getaddrinfo", gai)
    return name


# -- where it may go --------------------------------------------------------------------------
@pytest.mark.parametrize("host", ["127.0.0.1", "localhost", "[::1]"])
def test_an_address_on_this_machine_is_not_fetched(monkeypatch, host):
    _no_archive(monkeypatch)
    with _Serve(_page) as local:
        got = F.fetch_one(_item(f"http://{host}:{local.port}/admin"))
    assert got["source"] == "none" and got["opening"] == ""
    assert local.requests == []


@pytest.mark.parametrize(
    "url",
    [
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.5/",
        "http://192.168.1.1/",
        "http://[fd00::1]/",
        "http://0.0.0.0/",
        "http://2130706433/",  # 127.0.0.1 written as one number
        "ftp://example.com/file",
        "gopher://example.com/",
        "javascript:alert(1)",
        "",
    ],
)
def test_private_addresses_and_other_schemes_are_refused_before_any_request(url):
    # the answer is "not fetched", and no request is made to find that out
    assert F.http_get(url, timeout=2) == (0, "")


@pytest.mark.parametrize(
    "address",
    [
        "::ffff:127.0.0.1",  # this machine, written as IPv6
        "::ffff:10.0.0.5",
        "64:ff9b::a00:5",  # 10.0.0.5 behind an IPv6-to-IPv4 gateway
        "2002:7f00:1::1",  # 127.0.0.1 in a 6to4 address
        "fe80::1%eth0",
        "100.64.0.1",  # carrier-grade private space
        "not an address",
    ],
)
def test_an_address_that_wraps_a_private_one_is_not_public(monkeypatch, address):
    monkeypatch.setattr(F, "_addresses", lambda host: ["93.184.216.34", address])
    assert not F.allowed("http://news.example.test/story")  # one bad address is enough


def test_a_public_address_is_allowed(monkeypatch):
    monkeypatch.setattr(F, "_addresses", lambda host: ["93.184.216.34", "2606:4700::6810:179a"])
    assert F.allowed("https://news.example.test/story")
    assert not F.allowed("https://news.example.test:port/story")
    monkeypatch.setattr(F, "_addresses", lambda host: [])  # a name that does not resolve
    assert not F.allowed("https://news.example.test/story")


# Found by /security-review (2026-12-13): the name that was checked and the name that was
# connected to could differ, because urllib unescapes a host before it connects.
@pytest.mark.parametrize(
    "url",
    [
        "http://intern%61l.example.test:8080/admin",  # checked as written, fetched as "internal"
        "http://pub%2elic.example.test/",
        "http://127.0.0.1@public.example.test/",
        "http://public.example.test\\@127.0.0.1/",
        "http://public.example.test :80/",
        "http://public.example.test\t/",
    ],
)
def test_the_name_checked_is_the_name_connected_to(monkeypatch, url):
    monkeypatch.setattr(F, "_addresses", lambda host: ["93.184.216.34"])  # any name is public
    assert not F.allowed(url)


def test_a_redirect_to_a_host_written_with_escapes_is_not_followed(monkeypatch):
    _no_archive(monkeypatch)
    name = _name_is_public(monkeypatch)
    monkeypatch.setattr(F, "_addresses", lambda host: ["93.184.216.34"])  # as its owner's DNS says
    import socket

    real_gai = socket.getaddrinfo
    inner = "internal.example.test"  # the unescaped name points at this machine

    def gai(host, *a, **k):
        return real_gai("127.0.0.1" if host in (name, inner) else host, *a, **k)

    monkeypatch.setattr(socket, "getaddrinfo", gai)
    with _Serve(_page) as inside:

        def redirect(h):
            h.send_response(302)
            h.send_header("location", f"http://intern%61l.example.test:{inside.port}/admin")
            h.end_headers()

        with _Serve(redirect) as outside:
            got = F.fetch_one(_item(f"http://{name}:{outside.port}/story"))
            assert outside.requests == ["/story"]
    assert inside.requests == []
    assert got["source"] == "none"


def test_a_name_that_points_at_this_machine_when_it_is_connected_to_is_not_asked(monkeypatch):
    # The name passes the check (its DNS says a public address) and then resolves to this
    # machine for the connection. The address the socket reached is what counts.
    _no_archive(monkeypatch)
    name = _name_is_public(monkeypatch, reachable=False)
    with _Serve(_page) as local:
        assert F.http_get(f"http://{name}:{local.port}/admin", timeout=2) == (0, "")
        got = F.fetch_one(_item(f"http://{name}:{local.port}/admin"))
    assert local.requests == []
    assert got["source"] == "none"


def test_a_local_file_is_never_read(tmp_path):
    f = tmp_path / "secret.html"
    f.write_bytes(ARTICLE)
    assert F.http_get(f.as_uri()) == (0, "")


def test_a_redirect_to_a_private_address_is_not_followed(monkeypatch):
    _no_archive(monkeypatch)
    name = _name_is_public(monkeypatch)
    with _Serve(_page) as inside:

        def redirect(h):
            h.send_response(302)
            h.send_header("location", f"http://127.0.0.1:{inside.port}/admin")
            h.end_headers()

        with _Serve(redirect) as outside:
            got = F.fetch_one(_item(f"http://{name}:{outside.port}/story"))
            assert outside.requests == ["/story"]  # the public page was asked
    assert inside.requests == []  # where it pointed was not
    assert got["source"] == "none" and got["title"] == ""


def test_the_archive_copy_must_be_on_the_archive(monkeypatch):
    def lookup(answer):
        return lambda url: (200, json.dumps({"archived_snapshots": {"closest": answer}}))

    evil = {"available": True, "url": "http://127.0.0.1:8080/admin"}
    assert F.archive_url("https://a.example/x", "2026-01-01", lookup(evil)) is None
    other = {"available": True, "url": "https://web.archive.org.evil.example/web/1/x"}
    assert F.archive_url("https://a.example/x", "2026-01-01", lookup(other)) is None
    real = {
        "available": True,
        "url": "http://web.archive.org/web/20260101000000/https://a.example/x",
    }
    assert F.archive_url("https://a.example/x", "2026-01-01", lookup(real)) == real["url"]
    odd = [1, "x", None, {"closest": 3}, {"closest": {"available": True, "url": 7}}]
    for snapshots in odd:  # a lookup answer of the wrong shape is "no copy", not a crash
        body = json.dumps({"archived_snapshots": snapshots})
        assert (
            F.archive_url("https://a.example/x", "2026-01-01", lambda url, b=body: (200, b)) is None
        )


# -- how long and how much --------------------------------------------------------------------
def test_a_page_that_trickles_is_cut_off_by_the_clock(monkeypatch):
    name = _name_is_public(monkeypatch)
    monkeypatch.setattr(F, "TOTAL_SECONDS", 1.0, raising=False)

    def drip(h):
        h.send_response(200)
        h.send_header("content-type", "text/html")
        h.end_headers()
        try:
            for _ in range(16):  # eight seconds, a few bytes at a time
                h.wfile.write(b"<p>x</p>")
                h.wfile.flush()
                time.sleep(0.5)
        except OSError:
            pass

    with _Serve(drip) as slow:
        t0 = time.monotonic()
        F.http_get(f"http://{name}:{slow.port}/", timeout=1)
        took = time.monotonic() - t0
    assert took < 4


def test_a_huge_page_is_read_only_up_to_the_limit(monkeypatch):
    name = _name_is_public(monkeypatch)
    big = ARTICLE + b"<p>" + b"filler words " * 400_000 + b"</p>"  # about 5 MB

    with _Serve(lambda h: _page(h, big)) as server:
        status, html = F.http_get(f"http://{name}:{server.port}/")
    assert status == 200
    assert len(html) <= 2_000_000


# -- what counts as the article ---------------------------------------------------------------
def test_script_and_style_inside_a_paragraph_are_not_article_text():
    html = (
        "<html><head><title>A long enough title</title></head><body>"
        "<p>Real words one two three four five six <script>var x='ADSCRIPT'; track();</script>"
        " seven eight</p>"
        "<p>Second paragraph <style>.x{color:red}</style> with enough words to count here</p>"
        "</body></html>"
    )
    opening = F.extract(html)["opening"]
    assert "ADSCRIPT" not in opening and "color" not in opening
    assert "seven eight" in opening and "Second paragraph" in opening


@pytest.mark.parametrize(
    "charset", ["punycode", "idna", "unicode_escape", "raw_unicode_escape", "utf-7", "rot13"]
)
def test_a_page_cannot_pick_a_codec_that_is_not_a_page_encoding(charset):
    raw = f'<meta charset="{charset}"><p>-aaa \\u0041 +AGEAYg-</p>'.encode("ascii")
    assert F.decode(raw, None) == raw.decode("utf-8")
    assert F.decode(raw, charset) == raw.decode("utf-8")  # nor can the server's header


def test_ordinary_page_encodings_are_still_read():
    for charset, text in (("utf-8", "Львів"), ("windows-1251", "Львів"), ("gb18030", "北京")):
        raw = f'<meta charset="{charset}"><p>{text}</p>'.encode(charset)
        assert text in F.decode(raw, None)
    assert "Львів" in F.decode("<p>Львів</p>".encode("windows-1251"), "windows-1251")


# -- resuming and politeness ------------------------------------------------------------------
def test_a_fetch_after_a_cut_off_pages_file_carries_on(tmp_path):
    out = tmp_path / "pages.jsonl"
    done = {"item_id": "a", "source": "none", "title": "", "summary": "", "opening": ""}
    out.write_text(json.dumps(done) + "\n" + '{"item_id": "b", "source": "li', encoding="utf-8")
    items = [{"item_id": k, "url": f"https://{k}.example/s", "pdate": "2026-01-01"} for k in "abc"]
    n = F.fetch_all(items, out, per_host_gap=0, get=lambda url: (0, ""))
    assert n == 2
    rows = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert sorted(r["item_id"] for r in rows) == ["a", "b", "c"]


def test_the_archive_is_asked_no_faster_than_any_other_site(tmp_path):
    calls, lock = [], threading.Lock()

    def get(url):
        with lock:
            calls.append((time.monotonic(), url))
        if "archive.org/wayback/available" in url:
            snap = {"available": True, "url": "http://web.archive.org/web/2026/" + url[-12:]}
            return 200, json.dumps({"archived_snapshots": {"closest": snap}})
        return 0, ""  # every live page fails, and so does every archived copy

    items = [
        {"item_id": f"i{k}", "url": f"https://site{k}.example/story", "pdate": "2026-01-01"}
        for k in range(4)
    ]
    F.fetch_all(items, tmp_path / "pages.jsonl", workers=4, per_host_gap=0.2, get=get)
    archive = sorted(t for t, url in calls if "archive.org" in url)
    assert len(archive) == 8  # one lookup and one copy for each of four pages
    gaps = [b - a for a, b in zip(archive, archive[1:], strict=False)]
    assert min(gaps) >= 0.15
