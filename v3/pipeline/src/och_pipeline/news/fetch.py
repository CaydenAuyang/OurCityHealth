"""Read the real headline and opening lines of a sampled article, for the validation coders.

The live page first, then the Internet Archive's copy. Nothing is invented: a page that
cannot be read is recorded as such, and the item is replaced by the next candidate of the
same label (``validation.take``). Port of ``src/fetch_pages.py`` in the fall 2026 study,
with the standard library's HTML parser instead of third-party extractors.
"""

from __future__ import annotations

import concurrent.futures as cf
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from html.parser import HTMLParser
from pathlib import Path

UA = "OurCityHealth-validation/1.0 (+https://github.com/CaydenAuyang/OurCityHealth)"
BAD_TITLE = re.compile(
    r"(404|not found|page unavailable|access denied|just a moment|attention required|"
    r"subscribe to read|are you a robot|找不到|無法)",
    re.I,
)
OPENING_WORDS = 90
# Chinese, Japanese and Korean text has no spaces between words. Two characters count as
# one word, so an opening is about 180 characters and a paragraph needs 12 or more.
_CJK = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af\uf900-\ufaff]")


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
        if self._in:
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


def decode(raw: bytes, header_charset: str | None) -> str:
    m = re.search(rb"charset=[\"']?([A-Za-z0-9_\-]+)", raw[:3000])
    for enc in [m.group(1).decode("ascii", "ignore") if m else None, header_charset, "utf-8"]:
        if not enc:
            continue
        try:
            return raw.decode(enc)
        except (LookupError, UnicodeDecodeError):
            continue
    return raw.decode("utf-8", "ignore")


def http_get(url: str, timeout: float = 25) -> tuple[int, str]:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, decode(r.read(2_000_000), r.headers.get_content_charset())
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception:
        return 0, ""


def readable(page: Mapping) -> bool:
    t = page.get("title") or ""
    return len(t) >= 8 and not BAD_TITLE.search(t) and bool(page.get("opening"))


def archive_url(url: str, pdate: str, get: Callable[[str], tuple[int, str]]) -> str | None:
    q = urllib.parse.urlencode({"url": url, "timestamp": pdate.replace("-", "")})
    status, body = get(f"https://archive.org/wayback/available?{q}")
    if status != 200 or not body:
        return None
    try:
        snap = json.loads(body).get("archived_snapshots", {}).get("closest", {})
    except json.JSONDecodeError:
        return None
    return snap.get("url") if snap.get("available") else None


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


def fetch_all(
    items: Sequence[Mapping],
    out: Path,
    *,
    workers: int = 6,
    per_host_gap: float = 1.0,
    get: Callable[[str], tuple[int, str]] = http_get,
    words: int = OPENING_WORDS,
) -> int:
    """Fetch every item not already in ``out`` (jsonl). Polite: one request per host per
    ``per_host_gap`` seconds. Returns the number fetched in this run."""
    have = set()
    if out.exists():
        have = {json.loads(x)["item_id"] for x in out.open(encoding="utf-8") if x.strip()}
    todo = [it for it in items if it["item_id"] not in have]
    lock = threading.Lock()
    next_slot: dict[str, float] = {}

    def polite(it: Mapping) -> dict:
        host = urllib.parse.urlsplit(it["url"]).netloc
        with lock:
            now = time.monotonic()
            slot = max(now, next_slot.get(host, 0.0))
            next_slot[host] = slot + per_host_gap
        time.sleep(max(0.0, slot - time.monotonic()))
        return fetch_one(it, get, words)

    out.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with cf.ThreadPoolExecutor(max_workers=workers) as ex, out.open("a", encoding="utf-8") as fh:
        for row in ex.map(polite, todo):
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            n += 1
    return n
