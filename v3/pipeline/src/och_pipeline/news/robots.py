"""What a site's robots.txt lets this fetcher read, and the crawl delay it names.

The pilot's full-text fetch asks a site's robots.txt before it asks the site for anything
else, on every redirect too (DECISIONS.md, News, 2026-12-13). The rules are read as RFC 9309
says: the group written for this fetcher's own name if there is one, otherwise the group for
everyone (``*``); the longest matching rule decides, and an allow wins a tie; ``*`` stands for
any run of characters and ``$`` ends a pattern. ``Crawl-delay`` is not in the RFC. Sites use
it, so it is read and kept.

A robots.txt is text from outside. It is parsed as text and matched with plain string
searches, so a file written to be slow costs time in proportion to its size and no more.
"""

from __future__ import annotations

import math
import re
import string
import threading
import urllib.parse
from collections.abc import Callable

from . import fetch

# The fetcher's name as a robots.txt would write it: the first word of its user agent.
AGENT = fetch.UA.split("/", 1)[0]
# RFC 9309 asks a crawler to read at least 500 kibibytes of a robots.txt. This much is read
# and the rest is ignored.
MAX_CHARS = 512_000
# Why a page was not asked for, as stored in a pages file under "skipped".
DISALLOWED = "robots"  # the site's robots.txt does not allow it
UNREADABLE = "robots_unreachable"  # the site's robots.txt could not be read: rules unknown
TOO_SLOW = "robots_delay"  # the site asks for a longer gap between requests than the run keeps

# What is remembered for a site whose robots.txt gave no rules to read.
_UNKNOWN = "unknown"  # it could not be read
_OFF_LIMITS = "off limits"  # it is at an address the fetcher does not ask at all

# A robots.txt line ends at a carriage return, a line feed, or both (RFC 9309), and at
# nothing else: Python's own line splitting also breaks at a dozen other characters.
_LINE_END = re.compile(r"\r\n|\r|\n")
_LEADING_NUMBER = re.compile(r"[0-9]+(\.[0-9]+)?")
_UNRESERVED = frozenset(string.ascii_letters + string.digits + "-._~")
_HEX = frozenset(string.hexdigits)
_NAME = frozenset(string.ascii_letters + "_-")


def _norm(text: str) -> str:
    """``text`` (a rule's pattern or an address's path) in the one spelling both are compared
    in: characters outside ASCII as upper-case UTF-8 escapes, existing escapes in upper case,
    and an escape of a letter, a digit or ``-._~`` written as the character itself."""
    raw = text.encode("utf-8", "surrogatepass")
    out, i = [], 0
    while i < len(raw):
        c = raw[i]
        if c == 0x25 and i + 2 < len(raw) and chr(raw[i + 1]) in _HEX and chr(raw[i + 2]) in _HEX:
            ch = chr(int(raw[i + 1 : i + 3].decode("ascii"), 16))
            out.append(ch if ch in _UNRESERVED else f"%{ord(ch):02X}")
            i += 3
        elif c >= 0x80:
            out.append(f"%{c:02X}")
            i += 1
        else:
            out.append(chr(c))
            i += 1
    return "".join(out)


def _as_served(path: str) -> str:
    """``path`` (a path and query in the one spelling of ``_norm``) as most servers read it
    before they look for the page: an escaped slash as a slash (nginx does; a server that
    does not finds no page there), a run of slashes as one slash, and every ``.`` and ``..``
    step taken. The query is left as it is."""
    path, mark, query = path.partition("?")
    path = path.replace("%2F", "/")
    steps: list[str] = []
    for step in path.split("/"):
        if step == "..":
            if steps:
                steps.pop()
        elif step and step != ".":
            steps.append(step)
    served = "/" + "/".join(steps)
    if served != "/" and path.endswith(("/", "/.", "/..")):
        served += "/"
    return served + mark + query


def target(url: str) -> str:
    """The part of ``url`` a robots.txt rule is matched against: the path and the query."""
    parts = urllib.parse.urlsplit(url)
    return (parts.path or "/") + (f"?{parts.query}" if parts.query else "")


def _matches(path: str, pattern: str) -> bool:
    """Whether ``pattern`` matches the start of ``path``. ``*`` is any run of characters; a
    ``$`` at the very end means the path must end there. Each piece between two ``*`` is
    looked for once, left to right, so the time is linear in the path for each piece."""
    anchored = pattern.endswith("$")
    if anchored:
        pattern = pattern[:-1]
    pieces = pattern.split("*")
    first = pieces[0]
    if not path.startswith(first):
        return False
    if len(pieces) == 1:
        return not anchored or len(path) == len(first)
    at = len(first)
    for piece in pieces[1:-1]:
        found = path.find(piece, at)
        if found < 0:
            return False
        at = found + len(piece)
    last = pieces[-1]
    if anchored:
        return len(path) - len(last) >= at and path.endswith(last)
    return path.find(last, at) >= 0


def _name(value: str) -> str:
    """The crawler name on a ``User-agent`` line, lower case: ``*`` or its leading word."""
    if value.startswith("*"):
        return "*"
    n = 0
    while n < len(value) and value[n] in _NAME:
        n += 1
    return value[:n].lower()


def _seconds(value: str) -> float | None:
    """A ``Crawl-delay`` value in seconds; None when it is not a number that can be kept.
    A number followed by a unit ("10s") or written with a decimal comma is read as the
    number: leaving it out would mean asking the site as fast as any other."""
    value = value.replace(",", ".")
    try:
        x = float(value)
    except ValueError:
        leading = _LEADING_NUMBER.match(value)
        if leading is None:
            return None
        x = float(leading.group())
    return x if x >= 0 and not math.isnan(x) else None


class Rules:
    """One robots.txt as it applies to the crawler named ``agent``."""

    def __init__(self, text: str, agent: str = AGENT):
        me = agent.lower()
        text = text.lstrip("﻿")
        if len(text) > MAX_CHARS:
            text = text[:MAX_CHARS]
            text = text[: text.rfind("\n") + 1]  # the line the limit cut through is not a rule
        groups: list[tuple[list[str], list[tuple[bool, str]], list[float]]] = []
        names_open = False  # the last group is still collecting User-agent lines
        for raw in _LINE_END.split(text):
            key, colon, value = raw.split("#", 1)[0].partition(":")
            key, value = key.strip().lower(), value.strip()
            if not colon:
                continue
            if key == "user-agent":
                if not names_open:
                    groups.append(([], [], []))
                    names_open = True
                groups[-1][0].append(_name(value))
            elif key in ("allow", "disallow", "crawl-delay"):
                names_open = False
                if not groups:
                    continue  # a rule before any User-agent line is nobody's
                if key == "crawl-delay":
                    seconds = _seconds(value)
                    if seconds is not None:
                        groups[-1][2].append(seconds)
                elif value:  # an empty Disallow forbids nothing
                    if value[0] not in "/*":
                        value = "/" + value
                    groups[-1][1].append((key == "allow", _norm(value)))
            # any other line (Sitemap, Host, a typo) is not a rule and ends nothing
        mine = [g for g in groups if any(n and n != "*" and _is(me, n) for n in g[0])]
        chosen = mine or [g for g in groups if "*" in g[0]]
        self.rules: list[tuple[bool, str]] = [r for g in chosen for r in g[1]]
        delays = [d for g in chosen for d in g[2]]
        # Several delays for one crawler: the longest is the one that keeps them all.
        self.delay: float = max(delays) if delays else 0.0

    def allows(self, path: str) -> bool:
        """Whether the rules let this crawler read ``path`` (path and query of an address).
        The fetcher sends an address as it is written, and a server takes its ``.`` and ``..``
        steps and reads a run of slashes as one before it looks for the page. So the path has
        to be allowed both as written and as a server reads it: ``/a/../private/x`` is not
        asked for where ``/private`` is disallowed."""
        path = _norm(path)
        served = _as_served(path)
        return self._allows(path) and (served == path or self._allows(served))

    def _allows(self, path: str) -> bool:
        allow = disallow = -1
        for is_allow, pattern in self.rules:
            if len(pattern) > (allow if is_allow else disallow) and _matches(path, pattern):
                if is_allow:
                    allow = len(pattern)
                else:
                    disallow = len(pattern)
        return allow >= disallow


def _is(me: str, name: str) -> bool:
    """Whether a group written for ``name`` is written for this crawler: its own name, or the
    part of it before a dash (a site that writes ``ourcityhealth`` means every fetcher of
    the project)."""
    return me == name or me.startswith(name + "-")


def origin(url: str) -> str | None:
    """The address of the robots.txt that covers ``url`` (same scheme, host and port), for a
    plain http or https address; None for anything else, which the fetcher's own address
    check refuses."""
    parts = fetch.plain_parts(url)
    if parts is None:
        return None
    host = parts.hostname.lower()
    port = f":{parts.port}" if parts.port is not None else ""
    name = f"[{host}]" if ":" in host else host
    return f"{parts.scheme}://{name}{port}/robots.txt"


class Robots:
    """One run's memory of every site's robots.txt. Safe to ask from several threads: a
    site's file is fetched once, and the others wait for it."""

    def __init__(self, *, agent: str = AGENT, max_delay: float = 30.0):
        self.agent = agent
        self.max_delay = float(max_delay)
        self._lock = threading.Lock()
        self._loading: dict[str, threading.Lock] = {}
        self._rules: dict[str, Rules | str] = {}  # robots.txt address -> rules, or why none

    def _for(self, where: str, step: Callable) -> Rules | str:
        with self._lock:
            if where in self._rules:
                return self._rules[where]
            one = self._loading.setdefault(where, threading.Lock())
        with one:
            with self._lock:
                if where in self._rules:
                    return self._rules[where]
            rules = self._read(where, step)
            with self._lock:
                self._rules[where] = rules
            return rules

    def _read(self, where: str, step: Callable) -> Rules | str:
        # A robots.txt may itself be moved; the redirects are followed like any others, each
        # to a public address only. No robots.txt is asked about a robots.txt.
        status, text, _ = fetch.follow(where, step)
        if 200 <= status < 300:
            return Rules(text, self.agent)
        if 400 <= status < 500 and status != 429:
            return Rules("", self.agent)  # the site has no robots.txt: no rules (RFC 9309)
        # A server error, "too many requests", no answer, or redirects without end: the rules
        # are unknown, and unknown rules are read as "do not ask" (RFC 9309, 2.3.1.4). Unless
        # the site is one the fetcher does not ask at all (this machine, a private network):
        # then no robots.txt is in question, and the fetcher's own check refuses the page.
        return _UNKNOWN if fetch.allowed(where) else _OFF_LIMITS

    def refusal(self, url: str, step: Callable) -> str | None:
        """Why ``url`` must not be asked for (one of the reasons above), or None when it
        may be. ``step`` makes one request; it is used to read the site's robots.txt the
        first time the site comes up."""
        found = origin(url)
        if found is None:
            return None  # not an address the fetcher asks at all; its own check says so
        rules = self._for(found, step)
        if rules == _OFF_LIMITS and fetch.allowed(url):
            # The site could not be asked at all when its robots.txt was tried, and this
            # address can be asked now: the name did not resolve for a moment. Its rules were
            # never read, so they are read now, before the page.
            with self._lock:
                if self._rules.get(found) == _OFF_LIMITS:
                    del self._rules[found]
            rules = self._for(found, step)
            if rules == _OFF_LIMITS:
                return UNREADABLE  # gone again while they were read: unknown, so do not ask
        if rules == _OFF_LIMITS:
            return None
        if rules == _UNKNOWN:
            return UNREADABLE
        if not rules.allows(target(url)):
            return DISALLOWED
        if rules.delay > self.max_delay:
            return TOO_SLOW
        return None

    def delay(self, url: str) -> float:
        """Seconds the site of ``url`` asks for between two requests, as far as its
        robots.txt has been read (0 before that, and for a site that names none). A delay
        over the run's limit is not kept by waiting: those pages are not asked for."""
        found = origin(url)
        if found is None:
            return 0.0
        with self._lock:
            rules = self._rules.get(found)
        if not isinstance(rules, Rules) or rules.delay > self.max_delay:
            return 0.0
        return rules.delay
