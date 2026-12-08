"""Headline words from a web address. Ported unchanged in behavior from ``src/textprep.py``
in the fall 2026 study.

Number-only addresses give ``""``; the labeler then reads GDELT's theme tags alone.
"""

from __future__ import annotations

import hashlib
import re
from urllib.parse import unquote, urlsplit

EXT = re.compile(r"\.(html?|php|shtml|ssf|aspx?|jsp)$", re.I)
CJK = re.compile(r"[㐀-鿿豈-﫿]")
STOP_SEGS = {
    "display",
    "index",
    "article",
    "articles",
    "news",
    "story",
    "content",
    "player",
    "detail",
}
LATIN_WORD = re.compile(r"[A-Za-z][A-Za-z'’]+")


def item_id(akey: str) -> str:
    """A short stable id from the cleaned address."""
    return hashlib.sha1(akey.encode("utf-8")).hexdigest()[:12]


def _clean_segment(seg: str) -> str:
    seg = unquote(seg, errors="ignore")
    seg = EXT.sub("", seg)
    seg = re.sub(r"^\d+\.", "", seg)  # Newsquest: 16277139.Headline_words
    seg = re.sub(r"-article-\d+\.\d+$", "", seg)  # Daily News: -article-1.1400715
    seg = re.sub(r"-\d{8}-[a-z0-9]{20,}-story$", "", seg)  # Daily News: -20210922-<hash>-story
    seg = re.sub(r"-\d{8}-story$", "", seg)
    seg = re.sub(r"[-_]1[-_]\d{6,}$", "", seg)  # Archant: _1_4038640 / -1-5685471
    seg = re.sub(r"-[ab]\d{6,}$", "", seg)  # Evening Standard: -a3145846
    seg = re.sub(r"[-_]\d{6,}$", "", seg)  # trailing numeric id
    seg = re.sub(r"^\d{6,}[-_]", "", seg)  # leading numeric id
    seg = seg.replace("&#39;", "'")
    seg = re.sub(r"__\d+_+", " ", seg)  # Newsquest escaped punctuation ___39_
    seg = re.sub(r"[-_+.,:;|/\\　]+", " ", seg)
    toks = []
    for t in seg.split():
        if len(t) >= 20 and not CJK.search(t):  # hashes
            continue
        if re.fullmatch(r"[a-z0-9]{10,}", t) and re.search(r"\d", t) and re.search(r"[a-z]", t):
            continue
        toks.append(t)
    return " ".join(toks).strip()


def _score(text: str) -> int:
    latin = [t for t in text.split() if LATIN_WORD.fullmatch(t)]
    return len(latin) + len(CJK.findall(text)) // 2


def headline_words(url: str) -> str:
    """The headline words in a web address, or ``""`` if it carries none."""
    try:
        parts = urlsplit(url)
    except ValueError:
        return ""
    best, best_score = "", 0
    for s in (s for s in parts.path.split("/") if s):
        c = _clean_segment(s)
        if c.lower() in STOP_SEGS:
            continue
        sc = _score(c)
        if sc >= best_score and sc > 0:
            best, best_score = c, sc
    latin = [t for t in best.split() if LATIN_WORD.fullmatch(t)]
    if len(latin) >= 3 or len(CJK.findall(best)) >= 4:
        return best[:200]
    return ""


def path_segments(url: str) -> list[str]:
    """Lower-case path segments of an address, with '_' read as '-'."""
    try:
        path = urlsplit(url).path
    except ValueError:
        return []
    return [unquote(s).lower().replace("_", "-") for s in path.split("/") if s]
