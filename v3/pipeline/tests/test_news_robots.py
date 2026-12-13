"""The pilot's full-text fetch honors robots.txt (DECISIONS.md, News, 2026-12-13): a site's
robots.txt is asked before the site is asked for anything else, on every redirect too, and
the crawl delay it names is kept. A robots.txt is text from outside, so the reader also has
to hold when the file is huge, written to be slow, oddly encoded or moved. A made-up web
stands in for the real one, and throwaway servers on this machine; nothing here leaves it.
Each test failed on the fetcher as it was."""

from __future__ import annotations

import concurrent.futures as cf
import http.server
import json
import socket
import threading
import time
import types

import pytest

from och_pipeline.news import fetch as F
from och_pipeline.news import robots as RB

PAGE = (
    "<html><head><title>A headline long enough to read</title></head><body><p>"
    + "word " * 30
    + "</p></body></html>"
)
NO_RULES = (200, "", None)
EVERYONE = "User-agent: *\n"


def rules(text: str) -> RB.Rules:
    return RB.Rules(text)


@pytest.fixture(autouse=True)
def _made_up_names_are_public(monkeypatch):
    """The made-up web's sites (``*.example``) count as sites on the public internet. Every
    other name, and this machine's own addresses, are looked up as usual."""
    real = F._addresses
    monkeypatch.setattr(
        F, "_addresses", lambda h: ["93.184.216.34"] if h.endswith(".example") else real(h)
    )


# -- reading the rules ------------------------------------------------------------------------
def test_the_fetcher_is_called_by_the_first_word_of_its_user_agent():
    assert RB.AGENT == "OurCityHealth-validation"
    assert F.UA.startswith(RB.AGENT + "/")


def test_a_disallowed_path_covers_everything_under_it_and_nothing_else():
    r = rules(EVERYONE + "Disallow: /private/\n")
    assert not r.allows("/private/") and not r.allows("/private/a?b=1")
    assert r.allows("/") and r.allows("/privat") and r.allows("/news/private/")


def test_the_longest_rule_decides_and_an_allow_wins_a_tie():
    # The standard library's reader takes the first rule that matches, which reads this
    # file as "nothing may be fetched". RFC 9309: the most specific rule, in any order.
    r = rules(EVERYONE + "Disallow: /\nAllow: /news/\nDisallow: /news/drafts/\n")
    assert r.allows("/news/2026/story")
    assert not r.allows("/about") and not r.allows("/news/drafts/1")
    assert rules(EVERYONE + "Disallow: /a\nAllow: /a\n").allows("/a/b")
    assert rules(EVERYONE + "Allow: /a\nDisallow: /a\n").allows("/a/b")


def test_a_star_is_any_run_of_characters_and_a_dollar_ends_the_address():
    r = rules(EVERYONE + "Disallow: /*?print=\nDisallow: /*.pdf$\nDisallow: /a/*/c\n")
    assert not r.allows("/story?print=1") and r.allows("/story?page=1")
    assert not r.allows("/x/y.pdf") and r.allows("/x/y.pdf?x=1") and r.allows("/x/y.pdfs")
    assert not r.allows("/a/b/c/d") and r.allows("/a/c") and r.allows("/a/bc")
    # a dollar anywhere else is an ordinary character
    r = rules(EVERYONE + "Disallow: /a$b\n")
    assert not r.allows("/a$b/c") and r.allows("/a")
    assert not rules(EVERYONE + "Disallow: *\n").allows("/anything")
    assert not rules(EVERYONE + "Disallow: /$\n").allows("/") and rules(
        EVERYONE + "Disallow: /$\n"
    ).allows("/a")


def test_a_group_for_this_fetcher_replaces_the_group_for_everyone():
    closed_to_all = EVERYONE + "Disallow: /\n\nUser-agent: ourcityhealth-VALIDATION\nDisallow: /q\n"
    r = rules(closed_to_all)
    assert r.allows("/story") and not r.allows("/q")
    # a site that names the project means every fetcher of the project
    assert not rules(EVERYONE + "Allow: /\n\nUser-agent: OurCityHealth\nDisallow: /\n").allows("/s")
    # a name that only starts the same way, or goes on longer, is someone else
    assert rules("User-agent: OurCity\nDisallow: /\n").allows("/s")
    assert rules("User-agent: OurCityHealth-validation-two\nDisallow: /\n").allows("/s")
    # and so is every crawler named by its own name
    assert rules("User-agent: GPTBot\nUser-agent: CCBot\nDisallow: /\n").allows("/s")


def test_names_listed_together_share_their_rules_and_groups_for_one_name_add_up():
    r = rules("User-agent: a\nUser-agent: *\nDisallow: /x\n\nUser-agent: *\nDisallow: /y\n")
    assert not r.allows("/x") and not r.allows("/y") and r.allows("/z")


def test_lines_that_are_not_rules_change_nothing():
    text = (
        "Disallow: /early\n"  # before any name: nobody's
        "Sitemap: https://e.example/s.xml\n"
        "User-agent: *\n"
        "Sitemap: https://e.example/t.xml\n"  # does not end the list of names
        "User-agent: other\n"
        "Disallow: /late\n"
        "a line with no colon\n"
        "Disallow:\n"  # forbids nothing
        "Dissalow: /typo\n"
    )
    r = rules(text)
    assert r.allows("/early") and r.allows("/typo") and r.allows("/")
    assert not r.allows("/late")


def test_a_crawl_delay_is_a_rule_of_its_group():
    # Read as its author meant it: the delay is everyone's, the ban is the named crawler's.
    r = rules(EVERYONE + "Crawl-delay: 10\nUser-agent: badbot\nDisallow: /\n")
    assert r.delay == 10 and r.allows("/story")


def test_the_file_may_be_spelled_loosely():
    r = rules("﻿USER-AGENT : *   # everyone\r\nDISALLOW :   /a   # why\rdisallow:/b\nDisallow: c/\n")
    assert not r.allows("/a/1") and not r.allows("/b") and not r.allows("/c/1")
    assert r.allows("/d")


def test_a_line_ends_only_where_the_standard_says():
    # Python's own line splitting also breaks at characters a comment can hold (U+0085 is
    # an ellipsis in a file read as Latin-1), which would turn the rest of a comment into
    # a rule.
    for odd in ("\x85", "\u2028", "\u2029", "\x0b", "\x0c", "\x1c"):
        r = rules(EVERYONE + f"Disallow: /private/  # was open{odd}Allow: /private/secret\n")
        assert not r.allows("/private/secret/1"), repr(odd)


def test_a_page_that_is_not_a_robots_file_has_no_rules():
    html = '<html><head><title>Not found</title></head><body><a href="https://e.example/">x</a>'
    assert rules(html).allows("/story") and rules("").allows("/story")
    assert rules("\x00\x01\x02 binary: \xff\n").allows("/story")


def test_escapes_are_compared_in_one_spelling():
    r = rules(
        EVERYONE
        + "Disallow: /caf%c3%a9/\nDisallow: /priv%61te/\nDisallow: /новости/\nDisallow: /a%2Fb\n"
    )
    assert not r.allows("/café/x") and not r.allows("/caf%C3%A9/x")
    assert not r.allows("/private/x") and not r.allows("/%70rivate/x")
    assert not r.allows("/%D0%BD%D0%BE%D0%B2%D0%BE%D1%81%D1%82%D0%B8/1")
    assert not r.allows("/новости/1")
    # an escaped slash is not a slash
    assert not r.allows("/a%2fb") and r.allows("/a/b")
    # a percent sign that starts no escape is itself, and a lone surrogate does not stop it
    assert not rules(EVERYONE + "Disallow: /100%\n").allows("/100%/off")
    assert rules(EVERYONE + "Disallow: /x\n").allows("/\ud800")


@pytest.mark.parametrize(
    ("value", "want"),
    [("5", 5.0), ("0.5", 0.5), (" 7 ", 7.0), ("abc", 0.0), ("-3", 0.0), ("nan", 0.0), ("", 0.0)],
)
def test_a_crawl_delay_that_is_not_a_plain_number_is_not_a_delay(value, want):
    assert rules(EVERYONE + f"Crawl-delay: {value}\n").delay == want


@pytest.mark.parametrize(
    ("value", "want"), [("10s", 10.0), ("5 seconds", 5.0), ("1,5", 1.5), ("2.5sec", 2.5)]
)
def test_a_crawl_delay_written_with_a_unit_is_still_kept(value, want):
    # Dropping "10s" as not a number would mean asking the site as fast as any other.
    assert rules(EVERYONE + f"Crawl-delay: {value}\n").delay == want


def test_the_longest_delay_holds_and_this_fetchers_own_group_decides():
    assert rules(EVERYONE + "Crawl-delay: 2\nCrawl-delay: 9\nCrawl-delay: 4\n").delay == 9
    own = EVERYONE + "Crawl-delay: 60\n\nUser-agent: OurCityHealth-validation\nCrawl-delay: 3\n"
    assert rules(own).delay == 3
    assert rules(EVERYONE + "Crawl-delay: 1e999\n").delay == float("inf")


def test_a_file_written_to_be_slow_is_read_in_time_proportional_to_its_size():
    # Forty stars a rule, five thousand rules, against a long address that almost matches:
    # a pattern matcher that backs up would not finish.
    slow = "/" + "*a" * 40 + "*b"
    r = rules(EVERYONE + f"Disallow: {slow}\n" * 5000)
    started = time.monotonic()
    for _ in range(10):
        assert r.allows("/" + "a" * 5000)
    assert not r.allows("/" + "a" * 5000 + "b")
    assert time.monotonic() - started < 20


def test_only_the_first_500_kibibytes_are_rules_and_a_cut_line_is_dropped():
    head = EVERYONE + "Disallow: /a\n"
    filler = "# " + "x" * 97 + "\n"  # 100 characters
    cut_after = "Allow: /a"  # what would be left of the line the limit cuts through
    room = RB.MAX_CHARS - len(head) - len(cut_after)
    text = head + filler * (room // 100 - 1)
    text += "#" + "x" * (RB.MAX_CHARS - len(cut_after) - len(text) - 2) + "\n"
    assert len(text) == RB.MAX_CHARS - len(cut_after)
    text += "Allow: /a/only-this-page\nDisallow: /late\n"
    r = rules(text)
    assert not r.allows("/a/other")  # "Allow: /a" would have opened it
    assert r.allows("/late")  # past the limit: not read


def test_what_a_rule_is_matched_against_and_where_the_robots_file_is():
    assert RB.target("https://e.example/a/b?x=1#frag") == "/a/b?x=1"
    assert RB.target("https://e.example") == "/" and RB.target("https://e.example?x=1") == "/?x=1"
    assert RB.origin("HTTP://E.Example:8080/a") == "http://e.example:8080/robots.txt"
    assert RB.origin("https://e.example/a/b") == "https://e.example/robots.txt"
    assert RB.origin("https://[2001:db8::1]/a") == "https://[2001:db8::1]/robots.txt"
    for bad in (
        "ftp://e.example/a",
        "file:///etc/passwd",
        "https://user@e.example/",
        "https://e%2eexample/",
        "https://e.example:port/",
        "https://e.exa\tmple/",
        "not an address",
        "",
        None,
    ):
        assert RB.origin(bad) is None


# -- a made-up web ----------------------------------------------------------------------------
class Web:
    """Addresses and what each answers: (status, text, where a redirect points), or a
    function returning that. Anything not listed is a 404. Every request is kept, with the
    time it was made."""

    def __init__(self, pages):
        self.pages = dict(pages)
        self.asked: list[tuple[float, str]] = []
        self._lock = threading.Lock()

    def step(self, url):
        with self._lock:
            self.asked.append((time.monotonic(), url))
        got = self.pages.get(url, (404, "", None))
        return got() if callable(got) else got

    def urls(self):
        return [u for _, u in self.asked]


def _never(*a, **k):
    raise AssertionError("a run that honors robots.txt makes its requests one step at a time")


def _fetch(tmp_path, web, items, *, robots=None, workers=4, gap=0.0):
    out = tmp_path / "pages.jsonl"
    n = F.fetch_all(
        [{"item_id": k, "url": u, "pdate": "2026-01-01"} for k, u in items.items()],
        out,
        workers=workers,
        per_host_gap=gap,
        get=_never,
        robots=robots or RB.Robots(),
        step=web.step,
    )
    rows = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == len({r["item_id"] for r in rows})  # one row an item
    return n, {r["item_id"]: r for r in rows}


def _skipped(item_id, why):
    return {
        "item_id": item_id,
        "source": "none",
        "title": "",
        "summary": "",
        "opening": "",
        "skipped": why,
    }


# -- one run's memory of the sites' rules -----------------------------------------------------
def test_a_sites_robots_file_is_asked_once_however_many_ask_at_once():
    def slow():
        time.sleep(0.2)
        return 200, EVERYONE + "Disallow: /x\n", None

    web = Web({"https://e.example/robots.txt": slow})
    robots = RB.Robots()
    with cf.ThreadPoolExecutor(8) as ex:
        got = list(ex.map(lambda i: robots.refusal(f"https://e.example/x{i}", web.step), range(40)))
    assert got == [RB.DISALLOWED] * 40
    assert web.urls() == ["https://e.example/robots.txt"]


@pytest.mark.parametrize("status", [404, 410, 401, 403])
def test_a_site_with_no_robots_file_has_no_rules(status):
    web = Web({"https://e.example/robots.txt": (status, "", None)})
    assert RB.Robots().refusal("https://e.example/story", web.step) is None


@pytest.mark.parametrize("status", [0, 500, 503, 429])
def test_rules_that_cannot_be_read_mean_do_not_ask(status):
    web = Web({"https://e.example/robots.txt": (status, "", None)})
    assert RB.Robots().refusal("https://e.example/story", web.step) == RB.UNREADABLE


def test_a_moved_robots_file_is_followed_and_one_that_never_arrives_is_unread():
    web = Web(
        {
            "http://e.example/robots.txt": (301, "", "https://www.e.example/robots.txt"),
            "https://www.e.example/robots.txt": (200, EVERYONE + "Disallow: /x\n", None),
            "https://loop.example/robots.txt": (302, "", "https://loop.example/robots.txt"),
        }
    )
    robots = RB.Robots()
    assert robots.refusal("http://e.example/x/1", web.step) == RB.DISALLOWED
    assert robots.refusal("http://e.example/y/1", web.step) is None
    assert robots.refusal("https://loop.example/story", web.step) == RB.UNREADABLE
    assert web.urls().count("https://loop.example/robots.txt") == F.MAX_REDIRECTS + 1


def test_each_scheme_and_port_of_a_site_has_its_own_robots_file():
    web = Web(
        {
            "http://e.example/robots.txt": (200, EVERYONE + "Disallow: /\n", None),
            "https://e.example/robots.txt": NO_RULES,
            "https://e.example:8443/robots.txt": (200, EVERYONE + "Disallow: /a\n", None),
        }
    )
    robots = RB.Robots()
    assert robots.refusal("http://e.example/a", web.step) == RB.DISALLOWED
    assert robots.refusal("https://e.example/a", web.step) is None
    assert robots.refusal("https://E.EXAMPLE:8443/a", web.step) == RB.DISALLOWED
    assert robots.refusal("https://e.example:8443/b", web.step) is None
    assert len(web.asked) == 3


def test_a_site_asking_for_a_longer_gap_than_the_run_keeps_is_not_asked():
    web = Web(
        {
            "https://slow.example/robots.txt": (200, EVERYONE + "Crawl-delay: 31\n", None),
            "https://ok.example/robots.txt": (200, EVERYONE + "Crawl-delay: 30\n", None),
            "https://never.example/robots.txt": (200, EVERYONE + "Crawl-delay: 1e999\n", None),
        }
    )
    robots = RB.Robots(max_delay=30)
    assert robots.delay("https://ok.example/a") == 0  # nothing read yet
    assert robots.refusal("https://slow.example/a", web.step) == RB.TOO_SLOW
    assert robots.refusal("https://never.example/a", web.step) == RB.TOO_SLOW
    assert robots.refusal("https://ok.example/a", web.step) is None
    assert robots.delay("https://ok.example/a") == 30
    assert robots.delay("https://slow.example/a") == 0  # never waited for: never asked


def test_an_address_that_is_not_a_plain_web_address_is_left_to_the_fetchers_own_check():
    web = Web({})
    robots = RB.Robots()
    for bad in ("file:///etc/passwd", "ftp://e.example/a", "https://user@e.example/", "", None):
        assert robots.refusal(bad, web.step) is None
        assert robots.delay(bad) == 0
    assert web.asked == []
    # and the fetcher's own check then refuses it without a request
    assert F.follow("file:///etc/passwd", robots=robots) == (0, "", None)


# -- the fetch --------------------------------------------------------------------------------
def test_a_page_its_site_disallows_is_not_asked_for_and_not_read_from_the_archive(tmp_path):
    web = Web(
        {
            "https://e.example/robots.txt": (200, EVERYONE + "Disallow: /members/\n", None),
            "https://e.example/members/1": (200, PAGE, None),
            "https://e.example/news/1": (200, PAGE, None),
        }
    )
    n, rows = _fetch(
        tmp_path, web, {"a": "https://e.example/members/1", "b": "https://e.example/news/1"}
    )
    assert n == 2
    assert rows["a"] == _skipped("a", "robots")
    assert rows["b"]["source"] == "live" and "skipped" not in rows["b"]
    assert sorted(web.urls()) == ["https://e.example/news/1", "https://e.example/robots.txt"]


def test_a_redirect_is_put_to_the_robots_file_of_the_site_it_points_to(tmp_path):
    web = Web(
        {
            "http://e.example/robots.txt": NO_RULES,
            "https://e.example/robots.txt": (200, EVERYONE + "Disallow: /members/\n", None),
            "https://other.example/robots.txt": (200, EVERYONE + "Disallow: /\n", None),
            "http://e.example/old": (301, "", "https://e.example/members/1"),
            "http://e.example/moved": (302, "", "https://other.example/story"),
            "http://e.example/fine": (301, "", "https://e.example/news/1"),
            "https://e.example/members/1": (200, PAGE, None),
            "https://other.example/story": (200, PAGE, None),
            "https://e.example/news/1": (200, PAGE, None),
        }
    )
    items = {k: f"http://e.example/{k}" for k in ("old", "moved", "fine")}
    _, rows = _fetch(tmp_path, web, items)
    assert rows["old"] == _skipped("old", "robots")
    assert rows["moved"] == _skipped("moved", "robots")
    assert rows["fine"]["source"] == "live"
    asked = web.urls()
    assert "https://e.example/members/1" not in asked and "https://other.example/story" not in asked
    assert asked.count("https://other.example/robots.txt") == 1
    assert not any("archive.org" in u for u in asked)


def test_redirects_without_end_are_not_a_page(tmp_path):
    web = Web(
        {
            "https://e.example/robots.txt": NO_RULES,
            "https://e.example/a": (302, "", "https://e.example/b"),
            "https://e.example/b": (302, "", "https://e.example/a"),
            "https://archive.org/robots.txt": NO_RULES,
        }
    )
    _, rows = _fetch(tmp_path, web, {"x": "https://e.example/a"})
    assert rows["x"]["source"] == "none" and "skipped" not in rows["x"]
    live = [u for u in web.urls() if u in ("https://e.example/a", "https://e.example/b")]
    assert len(live) == F.MAX_REDIRECTS + 1


def test_rules_that_could_not_be_read_are_tried_again_on_the_next_run_and_only_those(tmp_path):
    answer = {"robots": (503, "", None)}
    web = Web(
        {
            "https://e.example/robots.txt": lambda: answer["robots"],
            "https://e.example/news/1": (200, PAGE, None),
            "https://e.example/members/1": (200, PAGE, None),
        }
    )
    items = {"a": "https://e.example/news/1", "b": "https://e.example/members/1"}
    n, rows = _fetch(tmp_path, web, items)
    assert n == 2
    assert rows == {k: _skipped(k, "robots_unreachable") for k in "ab"}
    assert web.urls() == ["https://e.example/robots.txt"]  # no page, no archive copy
    # the site is back: the pages whose rules were unknown are decided now
    answer["robots"] = (200, EVERYONE + "Disallow: /members/\n", None)
    n, rows = _fetch(tmp_path, web, items)
    assert n == 2
    assert rows["a"]["source"] == "live" and rows["b"] == _skipped("b", "robots")
    # and what is decided stays decided
    before = len(web.asked)
    n, again = _fetch(tmp_path, web, items)
    assert (n, again, len(web.asked)) == (0, rows, before)


def test_a_crawl_delay_is_kept_between_all_requests_to_a_site(tmp_path):
    web = Web(
        {
            "http://e.example/robots.txt": (200, EVERYONE + "Crawl-delay: 0.3\n", None),
            "http://e.example/1": (200, PAGE, None),
            "http://e.example/2": (301, "", "http://e.example/3"),
            "http://e.example/3": (200, PAGE, None),
            "http://quick.example/robots.txt": NO_RULES,
            **{f"http://quick.example/{i}": (200, PAGE, None) for i in range(6)},
        }
    )
    items = {"a": "http://e.example/1", "b": "http://e.example/2"}
    items.update({f"q{i}": f"http://quick.example/{i}" for i in range(6)})
    _, rows = _fetch(tmp_path, web, items)
    assert all(r["source"] == "live" for r in rows.values())
    slow = sorted(t for t, u in web.asked if "//e.example/" in u)
    assert len(slow) == 4  # the robots file, a page, a redirect and the page it points to
    assert min(b - a for a, b in zip(slow, slow[1:], strict=False)) >= 0.25
    quick = sorted(t for t, u in web.asked if "//quick.example/" in u)
    assert quick[-1] - quick[0] < 0.25  # a site that names no delay is not slowed by one that does


def test_a_slow_site_keeps_one_worker_waiting_and_the_other_sites_go_on(tmp_path):
    pages = {"https://slow.example/robots.txt": (200, EVERYONE + "Crawl-delay: 0.4\n", None)}
    items = {}
    for i in range(5):
        pages[f"https://slow.example/{i}"] = (200, PAGE, None)
        items[f"s{i}"] = f"https://slow.example/{i}"
    for site in range(6):
        pages[f"https://quick{site}.example/robots.txt"] = NO_RULES
        for i in range(5):
            pages[f"https://quick{site}.example/{i}"] = (200, PAGE, None)
            items[f"q{site}-{i}"] = f"https://quick{site}.example/{i}"
    web = Web(pages)
    started = time.monotonic()
    n, rows = _fetch(tmp_path, web, items, workers=2)
    assert n == 35 and all(r["source"] == "live" for r in rows.values())
    quick = [t for t, u in web.asked if "//quick" in u]
    slow = sorted(t for t, u in web.asked if "//slow." in u)
    assert max(quick) - started < 1.0  # thirty pages on six sites, while the slow one waits
    assert slow[-1] - slow[0] >= 5 * 0.4 - 0.1  # six requests, each in its turn


def test_a_run_that_fails_keeps_whole_rows_and_stops_asking(tmp_path):
    pages = {f"https://s{k}.example/robots.txt": NO_RULES for k in range(3)}
    items = {}
    for k in range(3):
        for i in range(30):
            pages[f"https://s{k}.example/{i}"] = (200, PAGE, None)
            items[f"{k}-{i}"] = f"https://s{k}.example/{i}"

    def broken():
        raise RuntimeError("the request code has a fault")

    pages["https://s0.example/3"] = broken
    web = Web(pages)
    out = tmp_path / "pages.jsonl"
    with pytest.raises(RuntimeError, match="has a fault"):
        F.fetch_all(
            [{"item_id": k, "url": u, "pdate": "2026-01-01"} for k, u in items.items()],
            out,
            workers=1,
            per_host_gap=0.01,
            get=_never,
            robots=RB.Robots(),
            step=web.step,
        )
    rows = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert [r["item_id"] for r in rows] == ["0-0", "0-1", "0-2"]  # what was read is kept
    assert not any("//s1." in u or "//s2." in u for u in web.urls())  # and nothing more is asked


def test_a_site_asking_for_too_long_a_gap_is_skipped_under_its_own_reason(tmp_path):
    web = Web(
        {
            "https://e.example/robots.txt": (200, EVERYONE + "Crawl-delay: 2\n", None),
            "https://e.example/1": (200, PAGE, None),
        }
    )
    started = time.monotonic()
    _, rows = _fetch(tmp_path, web, {"a": "https://e.example/1"}, robots=RB.Robots(max_delay=1))
    assert rows["a"] == _skipped("a", "robots_delay")
    assert web.urls() == ["https://e.example/robots.txt"]
    assert time.monotonic() - started < 1.5  # and nobody waited the two seconds


def test_the_archive_is_asked_only_as_its_own_robots_file_allows(tmp_path):
    lookup = (
        "https://archive.org/wayback/available"
        "?url=https%3A%2F%2Fe.example%2Fgone&timestamp=20260101"
    )
    copy = "http://web.archive.org/web/2026/https://e.example/gone"
    snap = {"archived_snapshots": {"closest": {"available": True, "url": copy}}}
    pages = {
        "https://e.example/robots.txt": NO_RULES,
        "https://e.example/gone": (404, "", None),
        "https://archive.org/robots.txt": (200, EVERYONE + "Disallow: /control/\n", None),
        lookup: (200, json.dumps(snap), None),
        "http://web.archive.org/robots.txt": (200, EVERYONE + "Disallow: /web/\n", None),
        copy: (200, PAGE, None),
    }
    web = Web(pages)
    (tmp_path / "one").mkdir()
    _, rows = _fetch(tmp_path / "one", web, {"a": "https://e.example/gone"})
    assert rows["a"]["source"] == "none" and "skipped" not in rows["a"]
    assert lookup in web.urls() and copy not in web.urls()
    # with the archive's leave, the copy is read
    web = Web({**pages, "http://web.archive.org/robots.txt": NO_RULES})
    (tmp_path / "two").mkdir()
    _, rows = _fetch(tmp_path / "two", web, {"a": "https://e.example/gone"})
    assert rows["a"]["source"] == "archive"
    # and with no leave to look copies up, none is looked up
    web = Web(
        {**pages, "https://archive.org/robots.txt": (200, EVERYONE + "Disallow: /wayback/\n", None)}
    )
    (tmp_path / "three").mkdir()
    _, rows = _fetch(tmp_path / "three", web, {"a": "https://e.example/gone"})
    assert rows["a"]["source"] == "none" and lookup not in web.urls()


def test_a_run_that_does_not_honor_robots_asks_as_it_did(tmp_path):
    # `news fetch` and `news publishers` are not changed by this (DECISIONS.md, 2026-12-13).
    asked = []

    def get(url):
        asked.append(url)
        return 200, PAGE

    out = tmp_path / "pages.jsonl"
    item = {"item_id": "a", "url": "https://e.example/members/1", "pdate": "2026-01-01"}
    F.fetch_all([item], out, per_host_gap=0, get=get, step=_never)
    assert asked == ["https://e.example/members/1"]
    assert "skipped" not in json.loads(out.read_text(encoding="utf-8"))


# -- addresses with letters outside ASCII -----------------------------------------------------
def test_an_address_is_rewritten_so_it_can_be_sent():
    assert (
        F.ascii_url("https://e.example/новости/1?q=北京#top")
        == "https://e.example/%D0%BD%D0%BE%D0%B2%D0%BE%D1%81%D1%82%D0%B8/1?q=%E5%8C%97%E4%BA%AC"
    )
    # what is escaped already stays as it is
    assert (
        F.ascii_url("https://e.example/%D0%BD/ё?a=1&b=%20")
        == "https://e.example/%D0%BD/%D1%91?a=1&b=%20"
    )
    assert F.ascii_url("https://пример.рф:8080/a") == "https://xn--e1afmkfd.xn--p1ai:8080/a"
    for same in (
        "https://e.example/plain?x=1#frag",
        "https://e.example/é\t",  # refused as written, not repaired
        "https://e.example/\ud800",  # cannot be written at all
        "https://ю@e.example/",
        "",
        None,
    ):
        assert F.ascii_url(same) == same


# -- throwaway servers on this machine --------------------------------------------------------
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


def _send(h, status=200, body=b"", headers=()):
    h.send_response(status)
    for k, v in headers:
        h.send_header(k, v)
    h.send_header("content-length", str(len(body)))
    h.end_headers()
    h.wfile.write(body)


def _name_is_public(monkeypatch, name="news.example.test"):
    """Let one made-up public name reach this machine's test server. Every other name, and
    this machine's own addresses, are checked as usual."""
    real = F._addresses
    monkeypatch.setattr(F, "_addresses", lambda h: ["93.184.216.34"] if h == name else real(h))
    real_peer = F._peer_ok
    monkeypatch.setattr(F, "_peer_ok", lambda address: True)
    real_gai = socket.getaddrinfo
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda host, *a, **k: real_gai("127.0.0.1" if host == name else host, *a, **k),
    )
    monkeypatch.setattr(F, "archive_url", lambda url, pdate, get: None)  # stay off the Archive
    return name, real_peer


def _run(tmp_path, items, **kw):
    out = tmp_path / "pages.jsonl"
    F.fetch_all(
        [{"item_id": k, "url": u, "pdate": "2026-01-01"} for k, u in items.items()],
        out,
        per_host_gap=0,
        get=_never,
        robots=RB.Robots(),
        **kw,
    )
    return {r["item_id"]: r for r in map(json.loads, out.read_text(encoding="utf-8").splitlines())}


def test_one_step_reports_a_redirect_and_does_not_follow_it(monkeypatch):
    name, _ = _name_is_public(monkeypatch)

    def respond(h):
        if h.path == "/old":
            _send(h, 302, headers=[("location", "/new?x=1")])
        else:
            _send(h, 200, PAGE.encode(), [("content-type", "text/html")])

    with _Serve(respond) as s:
        base = f"http://{name}:{s.port}"
        assert F.http_step(f"{base}/old", timeout=5) == (302, "", f"{base}/new?x=1")
        assert s.requests == ["/old"]
        status, text, to = F.http_step(f"{base}/new", timeout=5)
        assert (status, to) == (200, None) and "headline" in text
        # and the request that follows redirects itself still does
        assert F.http_get(f"{base}/old", timeout=5)[0] == 200


def test_a_live_site_that_disallows_is_asked_for_its_robots_file_and_what_it_allows(
    monkeypatch, tmp_path
):
    name, _ = _name_is_public(monkeypatch)

    def respond(h):
        if h.path == "/robots.txt":
            _send(h, 200, b"User-agent: *\nDisallow: /members/\n", [("content-type", "text/plain")])
        elif h.path == "/moved":
            _send(h, 301, headers=[("location", "/members/2")])
        else:
            _send(h, 200, PAGE.encode(), [("content-type", "text/html")])

    with _Serve(respond) as s:
        base = f"http://{name}:{s.port}"
        rows = _run(
            tmp_path, {"a": f"{base}/members/1", "b": f"{base}/open/1", "c": f"{base}/moved"}
        )
        assert sorted(s.requests) == ["/moved", "/open/1", "/robots.txt"]
    assert rows["a"] == _skipped("a", "robots") and rows["c"] == _skipped("c", "robots")
    assert rows["b"]["source"] == "live"


def test_a_redirect_to_this_machine_is_not_followed_by_hand_either(monkeypatch, tmp_path):
    name, real_peer = _name_is_public(monkeypatch)
    with _Serve(lambda h: _send(h, 200, PAGE.encode())) as inside:

        def respond(h):
            if h.path == "/robots.txt":
                _send(h, 404)
            elif h.path == "/file":
                _send(h, 302, headers=[("location", "file:///etc/passwd")])
            else:
                _send(h, 302, headers=[("location", f"http://127.0.0.1:{inside.port}/admin")])

        with _Serve(respond) as outside:
            base = f"http://{name}:{outside.port}"
            rows = _run(tmp_path, {"a": f"{base}/story", "b": f"{base}/file"})
            assert sorted(outside.requests) == ["/file", "/robots.txt", "/story"]
        assert inside.requests == []
    for row in rows.values():
        assert row["source"] == "none" and "skipped" not in row
    assert real_peer("127.0.0.1") is False


def test_a_robots_file_that_points_at_this_machine_is_not_read(monkeypatch, tmp_path):
    name, _ = _name_is_public(monkeypatch)
    with _Serve(lambda h: _send(h, 200, b"User-agent: *\nAllow: /\n")) as inside:

        def respond(h):
            if h.path == "/robots.txt":
                to = f"http://127.0.0.1:{inside.port}/robots.txt"
                _send(h, 302, headers=[("location", to)])
            else:
                _send(h, 200, PAGE.encode(), [("content-type", "text/html")])

        with _Serve(respond) as outside:
            rows = _run(tmp_path, {"a": f"http://{name}:{outside.port}/story"})
            assert outside.requests == ["/robots.txt"]
        assert inside.requests == []
    assert rows["a"] == _skipped("a", "robots_unreachable")


def test_an_address_on_this_machine_is_no_robots_matter_and_is_not_asked(tmp_path):
    # No robots.txt is in question for an address the fetcher never asks. The row is a plain
    # "not read", so it is neither counted as a robots skip nor tried again every run.
    with _Serve(lambda h: _send(h, 200, PAGE.encode())) as inside:
        url = f"http://127.0.0.1:{inside.port}/admin"
        assert RB.Robots().refusal(url, F.http_step) is None
        rows = _run(tmp_path, {"a": url}, workers=1)
        assert inside.requests == []
    assert rows["a"]["source"] == "none" and "skipped" not in rows["a"]


def test_a_page_whose_address_has_letters_outside_ascii_is_asked_for(monkeypatch, tmp_path):
    # An address with raw letters cannot be written on a request line as it is, so the
    # request that takes no robots file answers "not fetched" for one.
    name, _ = _name_is_public(monkeypatch)

    def respond(h):
        if h.path == "/robots.txt":
            body = "User-agent: *\nDisallow: /закрыто/\n".encode()
            _send(h, 200, body, [("content-type", "text/plain; charset=utf-8")])
        elif h.path == "/old":
            _send(h, 302, headers=[("location", "/новости/2".encode().decode("latin-1"))])
        else:
            _send(h, 200, PAGE.encode(), [("content-type", "text/html")])

    with _Serve(respond) as s:
        base = f"http://{name}:{s.port}"
        rows = _run(
            tmp_path,
            {"a": f"{base}/новости/1?q=北京", "b": f"{base}/закрыто/2", "c": f"{base}/old"},
        )
        news = "/%D0%BD%D0%BE%D0%B2%D0%BE%D1%81%D1%82%D0%B8"
        assert sorted(s.requests) == sorted(
            ["/robots.txt", f"{news}/1?q=%E5%8C%97%E4%BA%AC", "/old", f"{news}/2"]
        )
        s.requests.clear()
        assert F.http_get(f"{base}/новости/1", timeout=5) == (0, "")
        # a redirect written in raw bytes was always followed: urllib escapes it itself
        assert F.http_get(f"{base}/old", timeout=5)[0] == 200
        assert s.requests == ["/old", f"{news}/2"]
    assert rows["a"]["source"] == "live" and rows["c"]["source"] == "live"
    assert rows["b"] == _skipped("b", "robots")


def test_an_address_stored_with_escapes_is_asked_for_exactly_as_stored(monkeypatch, tmp_path):
    # The addresses in the working files come from GDELT with their escapes already written.
    # Nothing on the way may escape them a second time or respell them.
    name, _ = _name_is_public(monkeypatch)

    def respond(h):
        if h.path == "/robots.txt":
            body = "User-agent: *\nDisallow: /會員/\n".encode()
            _send(h, 200, body, [("content-type", "text/plain; charset=utf-8")])
        else:
            _send(h, 200, PAGE.encode(), [("content-type", "text/html")])

    stored = {
        "upper": "/%E6%96%B0%E8%81%9E/1?q=%E5%8C%97%E4%BA%AC",
        "lower": "/%e6%96%b0%e8%81%9e/2",
        "percent": "/100%25/3?a=1+2&b=%20x",
        "mixed": "/caf%C3%A9/%7Euser/4",
    }
    with _Serve(respond) as s:
        base = f"http://{name}:{s.port}"
        for path in stored.values():
            assert F.ascii_url(base + path) == base + path
        rows = _run(
            tmp_path,
            {k: base + path for k, path in stored.items()}
            | {"closed": f"{base}/%E6%9C%83%E5%93%A1/5"},
        )
        assert sorted(s.requests) == sorted(["/robots.txt", *stored.values()])
        # and the request that takes no robots file sends the same bytes
        s.requests.clear()
        for path in stored.values():
            assert F.http_get(base + path, timeout=5)[0] == 200
        assert s.requests == list(stored.values())
    assert all(rows[k]["source"] == "live" for k in stored)
    # a rule written in raw letters still covers the address stored with escapes
    assert rows["closed"] == _skipped("closed", "robots")


def test_a_huge_robots_file_is_read_up_to_the_limit_and_still_decides(monkeypatch, tmp_path):
    name, _ = _name_is_public(monkeypatch)
    body = b"User-agent: *\nDisallow: /members/\n" + b"# padding padding padding\n" * 200_000

    def respond(h):
        if h.path == "/robots.txt":
            _send(h, 200, body, [("content-type", "text/plain")])
        else:
            _send(h, 200, PAGE.encode(), [("content-type", "text/html")])

    assert len(body) > F.MAX_BYTES
    with _Serve(respond) as s:
        base = f"http://{name}:{s.port}"
        rows = _run(tmp_path, {"a": f"{base}/members/1", "b": f"{base}/open/1"})
    assert rows["a"] == _skipped("a", "robots") and rows["b"]["source"] == "live"


# -- break pass (2026-12-13) ------------------------------------------------------------------
def _guarded(web):
    """The made-up web behind the fetcher's own address check, as ``http_step`` has it: an
    address the fetcher may not ask is not asked."""
    return lambda url: web.step(url) if F.allowed(url) else (0, "", None)


def test_a_name_that_did_not_resolve_for_a_moment_does_not_cost_the_site_its_rules(
    monkeypatch, tmp_path
):
    """The first two lookups of a site's name fail (a resolver that is down for a second),
    then it resolves. The site was remembered as one the fetcher does not ask at all, so no
    robots.txt was in question for the rest of the run, and its pages were asked for once the
    name resolved. Its rules are read before any page is."""
    lookups = {"n": 0}

    def addresses(host):
        if host != "flaky.example":
            return ["93.184.216.34"]
        lookups["n"] += 1
        return [] if lookups["n"] <= 2 else ["93.184.216.34"]

    monkeypatch.setattr(F, "_addresses", addresses)
    web = Web(
        {
            "https://flaky.example/robots.txt": (200, EVERYONE + "Disallow: /members/\n", None),
            "https://flaky.example/members/1": (200, PAGE, None),
            "https://flaky.example/open/1": (200, PAGE, None),
        }
    )
    out = tmp_path / "pages.jsonl"
    F.fetch_all(
        [
            {"item_id": "m", "url": "https://flaky.example/members/1", "pdate": "2026-01-01"},
            {"item_id": "o", "url": "https://flaky.example/open/1", "pdate": "2026-01-01"},
        ],
        out,
        workers=1,
        per_host_gap=0,
        get=_never,
        robots=RB.Robots(),
        step=_guarded(web),
    )
    rows = {r["item_id"]: r for r in map(json.loads, out.read_text().splitlines())}
    assert "https://flaky.example/members/1" not in web.urls()
    assert rows["m"] == _skipped("m", RB.DISALLOWED)
    assert rows["o"]["source"] == "live"
    asked = [u for u in web.urls() if "flaky" in u]
    assert asked.index("https://flaky.example/robots.txt") < asked.index(
        "https://flaky.example/open/1"
    )


def test_a_page_in_flight_when_the_run_stops_keeps_its_row(tmp_path):
    """One site's request code faults while another site's page is being read. The run
    stops, the page in flight is finished, and its row is in the file: it was asked for, so
    the next run must not ask for it again. The file was closed before the workers ended."""
    release = threading.Event()

    def slow():
        release.wait(5)
        return 200, PAGE, None

    def broken():
        time.sleep(0.1)  # the slow page is in flight by now
        raise RuntimeError("the request code has a fault")

    web = Web(
        {
            "https://slow.example/robots.txt": NO_RULES,
            "https://bad.example/robots.txt": NO_RULES,
            "https://slow.example/1": slow,
            "https://bad.example/1": broken,
        }
    )
    timer = threading.Timer(0.6, release.set)
    timer.start()
    out = tmp_path / "pages.jsonl"
    try:
        with pytest.raises(RuntimeError, match="has a fault"):
            F.fetch_all(
                [
                    {"item_id": "slow", "url": "https://slow.example/1", "pdate": "2026-01-01"},
                    {"item_id": "bad", "url": "https://bad.example/1", "pdate": "2026-01-01"},
                ],
                out,
                workers=2,
                per_host_gap=0,
                get=_never,
                robots=RB.Robots(),
                step=web.step,
            )
    finally:
        release.set()
        timer.cancel()
    assert "https://slow.example/1" in web.urls()
    assert [json.loads(x)["item_id"] for x in out.read_text().splitlines()] == ["slow"]


@pytest.mark.parametrize("host", ["straße.example", "βόλος.example", "a‍b.example", "a‌b.example"])
def test_a_host_name_the_two_idna_standards_read_differently_is_not_asked(
    host, monkeypatch, tmp_path
):
    """Four characters (ß, final sigma and the two joiners) come out of Python's name
    encoding as another name than the one today's registries use: straße as strasse, a
    joiner as nothing. The request then goes to whoever holds that other name. Such an
    address is refused, by the same check as any address the fetcher may not ask."""
    monkeypatch.setattr(F, "_addresses", lambda h: ["93.184.216.34"])  # whatever it is read as
    url = f"https://{host}/a"
    assert F.ascii_url(url) == url  # not rewritten into the other name
    assert F.plain_parts(url) is None and not F.allowed(url)
    web = Web({})
    _, rows = _fetch(tmp_path, types.SimpleNamespace(step=_guarded(web)), {"x": url})
    assert rows["x"]["source"] == "none"
    assert all(u.startswith("https://archive.org/") for u in web.urls())  # no site was asked


def test_a_robots_file_is_read_as_utf8_whatever_its_server_calls_it(monkeypatch, tmp_path):
    """A robots.txt is UTF-8 by its standard. A server that labels every text file with an
    older charset (common on Russian hosts) turned a Cyrillic rule into other letters, and
    the page it disallows was asked for. A file that is not UTF-8 is still read as its
    server says."""
    name, _ = _name_is_public(monkeypatch)
    rule = "User-agent: *\nDisallow: /новости\n"

    def respond(h):
        if h.path == "/robots.txt":
            _send(h, 200, rule.encode("utf-8"), [("content-type", "text/plain; charset=cp1251")])
        else:
            _send(h, 200, PAGE.encode(), [("content-type", "text/html")])

    with _Serve(respond) as s:
        base = f"http://{name}:{s.port}"
        rows = _run(tmp_path, {"a": f"{base}/новости/1", "b": f"{base}/sport/1"})
        assert rows["a"] == _skipped("a", RB.DISALLOWED) and rows["b"]["source"] == "live"
        assert sorted(s.requests) == ["/robots.txt", "/sport/1"]

    def respond_old(h):
        if h.path == "/robots.txt":
            _send(h, 200, rule.encode("cp1251"), [("content-type", "text/plain; charset=cp1251")])
        else:
            _send(h, 200, PAGE.encode(), [("content-type", "text/html")])

    with _Serve(respond_old) as s:
        base = f"http://{name}:{s.port}"
        (tmp_path / "old").mkdir()
        rows = _run(tmp_path / "old", {"a": f"{base}/новости/1"})
        assert rows["a"] == _skipped("a", RB.DISALLOWED)


def test_a_path_a_server_reads_as_a_disallowed_one_is_not_asked():
    """Servers take ``.`` and ``..`` steps and read a run of slashes as one before they look
    for the page, and the fetcher sends an address as it is written. Some (nginx among them)
    read an escaped slash as a slash first. A path that arrives at a disallowed page that way
    is not asked for; one that only looks like it is."""
    r = rules(EVERYONE + "Disallow: /private\nAllow: /private/open\n")
    for path in (
        "/a/../private/x",
        "/./private/x",
        "//private/x",
        "/a/%2E%2E/private/x",
        "/a/%2e%2e//private",
        "/private/open/../x",
        "/a/..%2Fprivate/x",
        "/%2fprivate/x",
    ):
        assert not r.allows(path), path
    for path in (
        "/a/../public/x",
        "/private/open/x",
        "/private/open/./x",
        "/x?next=/../private",
        "/privat/e/../x",
        "/a/private/../x",
    ):
        assert r.allows(path), path
