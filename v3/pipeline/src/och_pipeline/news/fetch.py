"""Read the real headline and opening lines of a sampled article, for the validation coders.

The live page first, then the Internet Archive's copy. Nothing is invented: a page that
cannot be read is recorded as such, and the item is replaced by the next candidate of the
same label (``validation.take``). Port of ``src/fetch_pages.py`` in the fall 2026 study,
with the standard library's HTML parser instead of third-party extractors.

The addresses come from outside (GDELT's index of the web), and a page can send the fetcher
on to another address, so every hop is checked before it is asked: http or https only, and
every address the name resolves to must be a public one. A request has a size limit and a
wall-clock limit. Fetched HTML is parsed as text and nothing in it is run.

With ``robots`` (the pilot's full-text fetch), a site's robots.txt is asked before the site
is asked for anything else, on every redirect too, and the crawl delay it names is kept
(``robots.py``; DECISIONS.md, News, 2026-12-13).
"""

from __future__ import annotations

import codecs
import concurrent.futures as cf
import http.client
import ipaddress
import json
import os
import re
import socket
import string
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Collection, Mapping, Sequence
from html.parser import HTMLParser
from pathlib import Path

UA = "OurCityHealth-validation/1.0 (+https://github.com/CaydenAuyang/OurCityHealth)"
BAD_TITLE = re.compile(
    r"(404|not found|page unavailable|access denied|just a moment|attention required|"
    r"subscribe to read|are you a robot|找不到|無法)",
    re.I,
)
OPENING_WORDS = 90
# One page: at most this many bytes, and at most this long on the clock from the first byte
# asked to the last byte read. The per-read timeout alone does not bound a server that sends
# a few bytes every few seconds.
MAX_BYTES = 2_000_000
TOTAL_SECONDS = 60.0
MAX_REDIRECTS = 5
REDIRECTS = frozenset({301, 302, 303, 307, 308})
# Where the Internet Archive serves its copies. A lookup answer naming any other host is
# not a copy.
ARCHIVE_HOST = "web.archive.org"
# Codecs Python knows that no page is written in. A page (or its server) names its own
# encoding, so the name is checked: these either turn plain text into other characters
# (escape sequences, punycode, utf-7) or take quadratic time on a large input.
NOT_PAGE_ENCODINGS = frozenset(
    {
        "punycode",
        "idna",
        "unicode-escape",
        "raw-unicode-escape",
        "utf-7",
        "undefined",
        "mbcs",
        "oem",
    }
)
# Chinese, Japanese and Korean text has no spaces between words. Two characters count as
# one word, so an opening is about 180 characters and a paragraph needs 12 or more.
_CJK = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af\uf900-\ufaff]")
# Characters that Python's host-name encoding (the IDNA standard of 2003) turns into another
# name than the one registries use today (the standard of 2008): sharp s becomes "ss", a final
# sigma becomes a plain one, and the two joiners vanish. A request for such a name would go to
# whoever holds the other name, so it is not made.
NAME_READ_TWO_WAYS = frozenset("\u00df\u03c2\u200c\u200d")


def units(text: str) -> float:
    """Words, counting two CJK characters as one word."""
    cjk = len(_CJK.findall(text))
    return len(_CJK.sub(" ", text).split()) + cjk / 2


class _Page(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.og_title = ""
        self.desc = ""
        self.h1 = ""
        self.paras: list[str] = []
        self._in: str | None = None
        self._buf: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "style", "noscript", "nav", "footer", "header", "aside"):
            self._skip += 1
        if tag == "meta":
            prop = (a.get("property") or a.get("name") or "").lower()
            if prop == "og:title" and not self.og_title:
                self.og_title = (a.get("content") or "").strip()
            if prop in ("og:description", "description") and not self.desc:
                self.desc = (a.get("content") or "").strip()
        if tag in ("title", "h1", "p") and not self._skip:
            self._in, self._buf = tag, []

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript", "nav", "footer", "header", "aside"):
            self._skip = max(0, self._skip - 1)
        if tag == self._in:
            text = re.sub(r"\s+", " ", "".join(self._buf)).strip()
            if tag == "title" and not self.title:
                self.title = text
            elif tag == "h1" and not self.h1:
                self.h1 = text
            elif tag == "p" and units(text) >= 6:
                self.paras.append(text)
            self._in = None

    def handle_data(self, data):
        # Text inside a script, style or page-furniture tag is not article text, also when
        # the tag sits inside a paragraph.
        if self._in and not self._skip:
            self._buf.append(data)


def extract(html: str, words: int = OPENING_WORDS) -> dict:
    """title, summary and opening (about ``words`` words; 90 for the coders) from page HTML."""
    p = _Page()
    try:
        p.feed(html)
    except Exception:  # broken HTML: keep what was read
        pass
    title = p.og_title or p.h1 or p.title
    parts: list[str] = []
    have = 0.0
    for para in p.paras:
        if have + units(para) <= words:
            parts.append(para)
            have += units(para)
            continue
        # Cut the last paragraph at the word (or character, for CJK) that reaches the limit.
        cut = []
        for tok in re.findall(
            r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af\uf900-\ufaff]|\S+|\s+", para
        ):
            if have >= words:
                break
            cut.append(tok)
            have += 0.5 if _CJK.fullmatch(tok) else (0 if tok.isspace() else 1)
        parts.append("".join(cut).strip())
        break
    return {
        "title": title[:300],
        "summary": p.desc[:400],
        "opening": " ".join(x for x in parts if x),
    }


def _page_encoding(name: str | None) -> str | None:
    """``name`` if it is an encoding a page can be written in, else None."""
    if not name:
        return None
    try:
        known = codecs.lookup(name).name.lower().replace("_", "-")
    except (LookupError, ValueError, TypeError):
        return None
    return None if known in NOT_PAGE_ENCODINGS else name


def decode(raw: bytes, header_charset: str | None) -> str:
    m = re.search(rb"charset=[\"']?([A-Za-z0-9_\-]+)", raw[:3000])
    for enc in [m.group(1).decode("ascii", "ignore") if m else None, header_charset, "utf-8"]:
        enc = _page_encoding(enc)
        if not enc:
            continue
        try:
            return raw.decode(enc)
        except (LookupError, UnicodeDecodeError, ValueError):
            continue
    return raw.decode("utf-8", "ignore")


def _addresses(host: str) -> list[str]:
    """Every address ``host`` resolves to (none when it does not resolve)."""
    try:
        found = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError, ValueError):
        return []
    return sorted({str(x[4][0]) for x in found})


def plain_parts(url: str) -> urllib.parse.SplitResult | None:
    """``url`` split into its parts when it is written as a plain http or https address;
    None otherwise. Everything that decides where a request goes (the address check here,
    the robots.txt of the site) reads the address through this one function."""
    # A control character or a space is in no address. Two readers of a URL can disagree
    # about one (one drops a tab, the other keeps it), so it is refused before it is read.
    if not isinstance(url, str) or any(ord(ch) < 33 or ord(ch) == 127 for ch in url):
        return None
    try:
        parts = urllib.parse.urlsplit(url)
        host, _ = parts.hostname, parts.port  # a port that is not a number raises here
    except (ValueError, AttributeError, TypeError):
        return None
    if parts.scheme not in ("http", "https") or not host:
        return None
    # The name that is checked must be the name that is connected to. urllib unescapes a
    # host before it connects ("intern%61l" is fetched as "internal") and reads user@host
    # its own way, so a host written with either is refused, like anything else in the
    # host part that is not a plain name.
    if any(ch in "%@\\" or ch.isspace() for ch in parts.netloc):
        return None
    if any(ch in NAME_READ_TWO_WAYS for ch in host):
        return None
    return parts


def allowed(url: str) -> bool:
    """Whether the fetcher may ask ``url``: http or https, to a name whose every address is a
    public one. This machine, private networks, link-local addresses (cloud metadata) and
    local files are refused, however the address is written."""
    parts = plain_parts(url)
    if parts is None:
        return False
    host = parts.hostname
    found = _addresses(host)
    if not found:
        return False
    return all(_public(a) for a in found)


# IPv6 ranges that carry an IPv4 address inside them and are not unwrapped below.
_NAT64 = ipaddress.ip_network("64:ff9b::/96")


def _public(address: str) -> bool:
    """Whether ``address`` is a public internet address. An IPv6 address that wraps an IPv4
    one is judged by what it wraps, or refused where that cannot be read plainly."""
    try:
        ip = ipaddress.ip_address(address.split("%")[0])
    except ValueError:
        return False
    if ip.version == 6:
        if ip.ipv4_mapped is not None:
            ip = ip.ipv4_mapped
        elif ip.sixtofour is not None or ip.teredo is not None or ip in _NAT64:
            return False
    return ip.is_global


def _peer_ok(address: str) -> bool:
    """Whether a connection that reached ``address`` may carry a request."""
    return _public(address)


class _CheckedHTTP(http.client.HTTPConnection):
    """A plain http connection made directly. A name can resolve to one address when it is
    checked and to another when it is connected to, so the address the socket reached is
    checked too, before any of the request is sent. (For https the certificate check does
    this job: a machine on the inside does not hold the name's certificate.)"""

    def connect(self) -> None:
        super().connect()
        try:
            peer = str(self.sock.getpeername()[0])
        except (OSError, AttributeError, IndexError, TypeError):
            peer = ""
        if not _peer_ok(peer):
            self.close()
            raise OSError("the connection did not reach a public address")


class _DirectHTTP(urllib.request.HTTPHandler):
    def http_open(self, req):
        # Through a proxy, the proxy makes the connection and its own rules apply.
        direct = not req.has_proxy()
        return self.do_open(_CheckedHTTP if direct else http.client.HTTPConnection, req)


class _Guard(urllib.request.HTTPRedirectHandler):
    """Follow a redirect only to an address the fetcher may ask, and only a few times."""

    max_redirections = MAX_REDIRECTS

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed(newurl):
            return None  # the 3xx is then the answer: not a page
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class _Stay(urllib.request.HTTPRedirectHandler):
    """Follow no redirect: the 3xx is the answer, and the caller decides what to ask next."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_OPENER = urllib.request.build_opener(_Guard, _DirectHTTP)
_STEP_OPENER = urllib.request.build_opener(_Stay, _DirectHTTP)


def _get(url: str, timeout: float, opener=_OPENER) -> tuple[int, str, str | None]:
    """Status, text and, for a redirect that was not followed, the address it points to."""
    if not allowed(url):
        return 0, "", None
    end = time.monotonic() + TOTAL_SECONDS
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with opener.open(req, timeout=timeout) as r:
            raw = bytearray()
            while len(raw) < MAX_BYTES:
                if time.monotonic() > end:
                    return 0, "", None  # a page that never finishes is not a page
                chunk = r.read1(min(65536, MAX_BYTES - len(raw)))
                if not chunk:
                    break
                raw += chunk
            return r.status, _text(url, bytes(raw), r.headers.get_content_charset()), None
    except urllib.error.HTTPError as e:
        return e.code, "", _points_to(url, e)
    except Exception:
        return 0, "", None


def _text(url: str, raw: bytes, header_charset: str | None) -> str:
    """The text of an answer. A robots.txt is UTF-8 by its standard (RFC 9309), so it is read
    as UTF-8 when it is UTF-8, whatever its server or a line in it calls it: a server that
    labels every text file with an older charset would turn a rule written in letters outside
    ASCII into other letters. A file that is not UTF-8 is read like any page."""
    if urllib.parse.urlsplit(url).path == "/robots.txt":
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError as e:
            if len(raw) >= MAX_BYTES and e.start >= len(raw) - 3:
                return raw[: e.start].decode("utf-8")  # the size limit cut a character in two
    return decode(raw, header_charset)


def _points_to(url: str, answer: urllib.error.HTTPError) -> str | None:
    """Where a redirect answer points, as an absolute address; None when it names nowhere."""
    try:
        if answer.code not in REDIRECTS:
            return None
        to = answer.headers.get("location") or answer.headers.get("uri")
        if not to:
            return None
        # As urllib does when it follows one itself: relative to the page, and bytes
        # outside ASCII (sent raw by some servers) written as escapes.
        to = urllib.parse.urljoin(url, to)
        return urllib.parse.quote(to, encoding="iso-8859-1", safe=string.punctuation)
    except (ValueError, AttributeError, TypeError):
        return None


def _on_the_clock(url: str, timeout: float, opener) -> tuple[int, str, str | None]:
    """One call of ``_get`` on its own thread, so the clock also bounds a server that is slow
    before its first byte of page: when the time is up the answer is "not fetched" and the
    thread is left to end with its connection."""
    got: list[tuple[int, str, str | None]] = []
    t = threading.Thread(target=lambda: got.append(_get(url, timeout, opener)), daemon=True)
    t.start()
    t.join(TOTAL_SECONDS + timeout)
    return got[0] if got else (0, "", None)


def http_get(url: str, timeout: float = 25) -> tuple[int, str]:
    """Status and text of ``url``; ``(0, "")`` for an address the fetcher may not ask, or a
    request that failed or ran out of time. Redirects are followed, each to a public
    address only."""
    status, text, _ = _on_the_clock(url, timeout, _OPENER)
    return status, text


def http_step(url: str, timeout: float = 25) -> tuple[int, str, str | None]:
    """One request and no more: status, text and, when the answer is a redirect, the address
    it points to. Nothing is followed, so the caller can ask the next site's robots.txt and
    wait its turn before it goes on (``follow``)."""
    return _on_the_clock(url, timeout, _STEP_OPENER)


def ascii_url(url: str) -> str:
    """``url`` as it can be sent: characters outside ASCII in the path and the query as UTF-8
    escapes, and a host name outside ASCII in its ASCII (IDNA) form. An address this cannot
    rewrite is returned as it is and fails as it did."""
    if not isinstance(url, str) or url.isascii():
        return url
    if any(ord(ch) < 33 or ord(ch) == 127 for ch in url):
        return url  # refused as written (``plain_parts``)
    try:
        parts = urllib.parse.urlsplit(url)
        netloc = parts.netloc
        if not netloc.isascii():
            name = parts.hostname or ""
            if any(ch in NAME_READ_TWO_WAYS for ch in name):
                return url  # refused as written (``plain_parts``), not sent to another name
            host = name.encode("idna").decode("ascii")
            if not host or "@" in netloc:
                return url
            netloc = host + (f":{parts.port}" if parts.port is not None else "")
        path = urllib.parse.quote(parts.path, safe=string.punctuation)
        query = urllib.parse.quote(parts.query, safe=string.punctuation)
        return urllib.parse.urlunsplit((parts.scheme, netloc, path, query, ""))
    except (ValueError, UnicodeError, AttributeError, TypeError):
        return url


def follow(
    url: str, step: Callable[[str], tuple[int, str, str | None]] = http_step, robots=None
) -> tuple[int, str, str | None]:
    """Ask for ``url`` one request at a time, following its redirects by hand: status, text,
    and the reason it was not asked for when a robots.txt stood in the way (else None).
    With ``robots``, every address on the way is put to its own site's robots.txt before it
    is asked. More redirects than the limit is "not fetched"."""
    for _ in range(MAX_REDIRECTS + 1):
        url = ascii_url(url)
        why = robots.refusal(url, step) if robots is not None else None
        if why:
            return 0, "", why
        status, text, to = step(url)
        if status not in REDIRECTS or not to:
            return status, text, None
        url = to
    return 0, "", None


def readable(page: Mapping) -> bool:
    t = page.get("title") or ""
    return len(t) >= 8 and not BAD_TITLE.search(t) and bool(page.get("opening"))


def archive_url(url: str, pdate: str, get: Callable[[str], tuple[int, str]]) -> str | None:
    q = urllib.parse.urlencode({"url": url, "timestamp": pdate.replace("-", "")})
    status, body = get(f"https://archive.org/wayback/available?{q}")
    if status != 200 or not body:
        return None
    try:
        snap = json.loads(body)["archived_snapshots"]["closest"]
        if not snap["available"]:
            return None
        copy = snap["url"]
        parts = urllib.parse.urlsplit(copy)
    except (ValueError, KeyError, TypeError, AttributeError):
        return None  # no copy, or an answer in another shape
    # The answer is read from the network: only an address on the archive itself is fetched.
    if parts.scheme not in ("http", "https") or parts.hostname != ARCHIVE_HOST:
        return None
    return copy


def fetch_one(
    item: Mapping, get: Callable[[str], tuple[int, str]] = http_get, words: int = OPENING_WORDS
) -> dict:
    status, html = get(item["url"])
    if status == 200 and html:
        page = extract(html, words)
        if readable(page):
            return {"item_id": item["item_id"], "source": "live", **page}
    arch = archive_url(item["url"], item["pdate"], get)
    if arch:
        status, html = get(arch)
        if status == 200 and html:
            page = extract(html, words)
            if readable(page):
                return {"item_id": item["item_id"], "source": "archive", **page}
    return {"item_id": item["item_id"], "source": "none", "title": "", "summary": "", "opening": ""}


def fetch_checked(
    item: Mapping,
    step: Callable[[str], tuple[int, str, str | None]],
    robots,
    words: int = OPENING_WORDS,
) -> dict:
    """``fetch_one`` for a run that honors robots.txt. A page its own site does not let this
    fetcher read is not asked for and is not read from the Internet Archive either: the
    publisher's rule covers the page, whoever holds a copy. The row says why under
    ``skipped``. The Archive's own robots.txt covers its lookups and copies like any site's."""
    nothing = {
        "item_id": item["item_id"],
        "source": "none",
        "title": "",
        "summary": "",
        "opening": "",
    }
    status, html, why = follow(item["url"], step, robots)
    if why:
        return {**nothing, "skipped": why}
    if status == 200 and html:
        page = extract(html, words)
        if readable(page):
            return {"item_id": item["item_id"], "source": "live", **page}

    def get(url: str) -> tuple[int, str]:
        return follow(url, step, robots)[:2]

    arch = archive_url(item["url"], item["pdate"], get)
    if arch:
        status, html = get(arch)
        if status == 200 and html:
            page = extract(html, words)
            if readable(page):
                return {"item_id": item["item_id"], "source": "archive", **page}
    return nothing


def _row_reasons(out: Path) -> dict[str, str | None]:
    """Every item with a row in ``out``, and why it was skipped (None when it was not)."""
    with out.open(encoding="utf-8") as fh:
        rows = (json.loads(x) for x in fh if x.strip())
        return {r["item_id"]: r.get("skipped") for r in rows}


def _try_again(out: Path, reason: str, keep: Collection[str] = ()) -> None:
    """Take the rows skipped for ``reason`` out of ``out``, so this run asks for them again.
    The row of an article in ``keep`` stays where it is."""
    tmp = out.with_suffix(out.suffix + ".tmp")
    with out.open(encoding="utf-8") as src, tmp.open("w", encoding="utf-8") as dst:
        for line in src:
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("skipped") != reason or row.get("item_id") in keep:
                dst.write(line)
        dst.flush()
        os.fsync(dst.fileno())
    tmp.replace(out)


def fetch_all(
    items: Sequence[Mapping],
    out: Path,
    *,
    workers: int = 6,
    per_host_gap: float = 1.0,
    get: Callable[[str], tuple[int, str]] = http_get,
    words: int = OPENING_WORDS,
    robots=None,
    step: Callable[[str], tuple[int, str, str | None]] = http_step,
    keep: Collection[str] = (),
) -> int:
    """Fetch every item not already in ``out`` (jsonl). Polite: one request per site per
    ``per_host_gap`` seconds, and that counts every request, the Internet Archive's lookups
    and copies included (they all go to one site, whatever page is asked for). A row is
    written as soon as its page is done, so a run that is stopped keeps what it fetched.
    Returns the number fetched in this run.

    With ``robots`` (a ``robots.Robots``) the run honors robots.txt: requests are made one
    at a time with ``step`` (``get`` is not used), each address and each redirect is put to
    its site's robots.txt first, and a site that names a crawl delay longer than
    ``per_host_gap`` is asked that much more slowly, robots.txt and redirects included. A
    page that was not asked for carries the reason under ``skipped``. One whose site's rules
    could not be read is asked for again on the next run; the others are settled.

    ``keep``: articles whose rows in ``out`` are another run's record (break pass,
    2026-12-14: the first ask of a group the Jev check asks for a second time). Such a row
    is never taken out, whatever it says, so the article is not asked for again here."""
    from .coding import drop_half_line  # noqa: PLC0415

    keep = frozenset(keep)

    have = set()
    if out.exists():
        drop_half_line(out)  # a run killed while writing leaves half a line at the end
        rows = _row_reasons(out)
        if robots is not None and "robots_unreachable" in rows.values():
            _try_again(out, "robots_unreachable", keep)
            rows = _row_reasons(out)
        have = set(rows)
    todo = [it for it in items if it["item_id"] not in have]
    lock = threading.Lock()
    asked_at: dict[str, float] = {}

    def site(url: str) -> str:
        try:
            host = (urllib.parse.urlsplit(url).hostname or "").lower()
        except ValueError:
            return ""
        return "archive.org" if host == "archive.org" or host.endswith(".archive.org") else host

    def wait(url: str) -> None:
        """Take the site's next turn and sleep until it. The gap is read when the turn is
        taken, so a crawl delay learned from a robots.txt holds from the next request on."""
        key = site(url)
        gap = per_host_gap if robots is None else max(per_host_gap, robots.delay(url))
        with lock:
            now = time.monotonic()
            slot = max(now, asked_at[key] + gap) if key in asked_at else now
            asked_at[key] = slot
        time.sleep(max(0.0, slot - time.monotonic()))

    def paced(url: str) -> tuple[int, str]:
        wait(url)
        return get(url)

    def paced_step(url: str) -> tuple[int, str, str | None]:
        wait(url)
        return step(url)

    out.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    if robots is None:
        with (
            cf.ThreadPoolExecutor(max_workers=workers) as ex,
            out.open("a", encoding="utf-8") as fh,
        ):
            for done in cf.as_completed([ex.submit(fetch_one, it, paced, words) for it in todo]):
                fh.write(json.dumps(done.result(), ensure_ascii=False) + "\n")
                fh.flush()
                n += 1
        return n

    # One worker takes one site's pages, in order. A site that asks for ten seconds between
    # requests then keeps one worker waiting, not all of them, and the other sites go on.
    queues: dict[str, list[Mapping]] = {}
    for it in todo:
        queues.setdefault(site(it["url"]), []).append(it)
    writing, stop = threading.Lock(), threading.Event()

    def drain(queue: list[Mapping], fh) -> int:
        done = 0
        try:
            for it in queue:
                if stop.is_set():
                    break
                row = fetch_checked(it, paced_step, robots, words)
                with writing:
                    fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                    fh.flush()
                done += 1
        except BaseException:
            stop.set()  # a fault ends the run after the pages in flight, not after all
            raise
        return done

    # The file is opened before the workers start and closed after they end. When a run stops,
    # each worker finishes the page it has in flight, and that row is still written: the page
    # was asked for, so the next run must not ask for it again.
    with out.open("a", encoding="utf-8") as fh, cf.ThreadPoolExecutor(max_workers=workers) as ex:
        try:
            for part in cf.as_completed([ex.submit(drain, q, fh) for q in queues.values()]):
                n += part.result()
        except BaseException:
            stop.set()  # and so does a run that is stopped by hand
            raise
    return n
