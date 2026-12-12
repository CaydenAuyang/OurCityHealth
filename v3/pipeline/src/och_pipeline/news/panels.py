"""Automated outlet panels: which web hosts are a city's local news.

Input is the discovery table (``sql.discovery_sql``): per host, city and month, the number of
items that name the city, and per host and month (city ``*``) the number that name any city;
per host, items naming each country; per city, its first-level area. An outlet (a registrable
domain) joins a city's panel when, over the window (thresholds in ``config/news.yml``):

1. the city is the outlet's most covered city,
2. at least ``min_home_share`` of the outlet's city-tagged items name the city,
3. at least ``min_home_country_share`` of its items that name any place name a place in
   the city's country, and a country-code web address (.pl, .com.br) is the city's country,
3a. outside the city, it names the city's country at least ``min_home_vs_foreign`` times as
   often as its most-named other country, or the panel review (``config/news_panel_review.yml``)
   has a decision for it. GDELT puts a bare "St. Petersburg" or "Phoenix" in the larger
   namesake, so a Florida paper's own city counts as Russian places and passes check 3; outside
   the city its places are American. A flagged outlet with no decision stops the panel step.
4. the outlet has at least ``min_items_present`` such items in at least
   ``min_months_present_share`` of the window's months, and
5. it is not on the exclusion list (aggregators, wires, press-release services), and
6. no larger outlet of the same publisher is in already (``config/news_publishers.yml``).

Eligible outlets are ranked by items about the city and the top ``max_outlets`` are kept.
Hand-listed section outlets (one section of a national site, found by a URL pattern) are
added for their city and marked ``selected_by: "hand"``; host-level discovery cannot see them.

Everything here is plain counting, so the same rows always give the same panel.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field

# Same pattern as sql.DOMAIN_RE.
_DOMAIN = re.compile(
    r"([a-z0-9-]+[.](?:(?:co|com|net|org|gov|edu|ac|or|ne|go|gob)[.][a-z]{2}|[a-z0-9-]+))$"
)


# Country-code endings that are sold as generic names, so they say nothing about where a
# site is (.io, .tv, .fm and so on).
GENERIC_CC = frozenset("ac ai am cc co eu fm gg io la ly me nu sh to tv vc ws".split())


def site_country(host: str) -> str | None:
    """The ISO country of a host's country-code ending, or None: 'hkcna.hk' -> 'HK',
    'bbc.co.uk' -> 'GB', 'nytimes.com' -> None, 'on.cc' -> None."""
    tld = host.strip().lower().rsplit(".", 1)[-1]
    if len(tld) != 2 or not tld.isalpha() or tld in GENERIC_CC:
        return None
    return "GB" if tld == "uk" else tld.upper()


def detect_publisher(html: str, signatures: Mapping[str, Sequence[str]]) -> str | None:
    """The publisher a home page names most often among ``signatures``; None on no match
    or a tie."""
    counts = {p: sum(html.count(sig) for sig in sigs) for p, sigs in signatures.items()}
    counts = {p: n for p, n in counts.items() if n}
    if not counts:
        return None
    best = max(counts.values())
    top = [p for p, n in counts.items() if n == best]
    return top[0] if len(top) == 1 else None


def domain(host: str) -> str:
    """A host's registrable domain: 'hk.on.cc' -> 'on.cc', 'news.bbc.co.uk' -> 'bbc.co.uk'."""
    h = host.strip().lower()
    m = _DOMAIN.search(h)
    return m.group(1) if m else h


@dataclass
class Discovery:
    """The discovery rows split by kind."""

    pairs: list[Mapping]
    any_city: list[Mapping]
    host_countries: dict[str, dict[str, int]]  # host -> GDELT country code (or '*') -> items
    areas: dict[str, str]  # city -> GDELT first-level area code


def split_rows(rows: Iterable[Mapping]) -> Discovery:
    d = Discovery([], [], defaultdict(dict), {})
    for r in rows:
        kind = r.get("kind") or ("any" if r["city"] == "*" else "pair")
        if kind == "pair":
            d.pairs.append(r)
        elif kind == "any":
            d.any_city.append(r)
        elif kind == "country":
            d.host_countries[r["host"]][r["key"]] = int(r["n_items"])
        elif kind == "area":
            d.areas[r["city"]] = r["key"]
    d.host_countries = dict(d.host_countries)
    return d


@dataclass
class Candidate:
    host: str
    city: str
    items: int
    any_city_items: int
    home_share: float
    home_rank: int
    months_present: int
    months_in_window: int
    home_country_share: float | None = None
    # Outside the city: items naming the city's country, and the most-named other country.
    home_outside: int | None = None
    top_foreign: str | None = None
    top_foreign_items: int | None = None
    reasons_out: list[str] = field(default_factory=list)

    @property
    def home_vs_foreign(self) -> float | None:
        """Items naming the city's country but not the city, per item naming the outlet's
        most-named other country. None where it cannot be measured (a city-state, whose
        country is the city, or no other country named)."""
        if self.home_outside is None or not self.top_foreign_items:
            return None
        return round(self.home_outside / self.top_foreign_items, 6)

    @property
    def months_present_share(self) -> float:
        return self.months_present / self.months_in_window if self.months_in_window else 0.0

    @property
    def eligible(self) -> bool:
        return not self.reasons_out


def months_between(first: str, last: str) -> list[str]:
    y, m = (int(x) for x in first.split("-"))
    ly, lm = (int(x) for x in last.split("-"))
    out = []
    while (y, m) <= (ly, lm):
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def candidates(
    rows: Iterable[Mapping],
    *,
    months: Sequence[str],
    rule: Mapping,
    exclude_hosts: set[str] = frozenset(),
    city_countries: Mapping[str, str] | None = None,
    city_iso: Mapping[str, str] | None = None,
    review: Mapping[str, Mapping[str, Mapping]] | None = None,
) -> list[Candidate]:
    """Every host-city pair in the discovery rows, with what was measured and why it is out.

    city_countries: city -> GDELT country code. Cities missing here take the code from their
    first-level area in the discovery rows (its first two letters).
    city_iso: city -> ISO country code (the gazetteer's), for the site-country check.
    review: city -> host -> decision (``config/news_panel_review.yml``); ``exclude`` keeps the
    outlet out of that city's panel.
    """
    window = set(months)
    d = split_rows(rows)
    countries = {c: a[:2] for c, a in d.areas.items() if a}
    countries.update(city_countries or {})
    excluded = {domain(h) for h in exclude_hosts}
    pair_month: dict[tuple[str, str], dict[str, int]] = defaultdict(dict)
    any_city: dict[str, int] = defaultdict(int)
    for r in d.any_city:
        if r["month"] in window:
            any_city[r["host"]] += int(r["n_items"])
    for r in d.pairs:
        if r["month"] in window:
            pair_month[(r["host"], r["city"])][r["month"]] = int(r["n_items"])

    totals: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for (host, city), by_month in pair_month.items():
        totals[host].append((sum(by_month.values()), city))
    rank: dict[tuple[str, str], int] = {}
    for host, lst in totals.items():
        for i, (_, city) in enumerate(sorted(lst, key=lambda t: (-t[0], t[1])), start=1):
            rank[(host, city)] = i

    out = []
    for (host, city), by_month in sorted(pair_month.items()):
        items = sum(by_month.values())
        denom = any_city.get(host, 0)
        present = sum(1 for m in months if by_month.get(m, 0) >= rule["min_items_present"])
        c = Candidate(
            host=host,
            city=city,
            items=items,
            any_city_items=denom,
            home_share=round(items / denom, 6) if denom else 0.0,
            home_rank=rank[(host, city)],
            months_present=present,
            months_in_window=len(months),
        )
        hc = d.host_countries.get(host, {})
        code = countries.get(city)
        if code and hc.get("*"):
            c.home_country_share = round(hc.get(code, 0) / hc["*"], 6)
            if city not in (city_countries or {}):  # a city-state's country is the city
                # Every item naming the city names its country, so the difference is the
                # items naming the country but not the city.
                c.home_outside = max(0, hc.get(code, 0) - items)
                other = sorted(
                    ((n, k) for k, n in hc.items() if k not in ("*", code)), key=lambda t: -t[0]
                )
                if other:
                    c.top_foreign_items, c.top_foreign = other[0]
        decision = ((review or {}).get(city) or {}).get(domain(host)) or {}
        if decision.get("decision") == "exclude":
            c.reasons_out.append(f"excluded on review: {decision.get('why', '')}")
        if domain(host) in excluded:
            c.reasons_out.append("excluded host")
        if c.home_rank > rule["home_city_rank"]:
            c.reasons_out.append(f"city is the outlet's number {c.home_rank}, not its own city")
        if c.home_share < rule["min_home_share"]:
            c.reasons_out.append(
                f"{c.home_share:.0%} of its city items name the city "
                f"(needs {rule['min_home_share']:.0%})"
            )
        sc = site_country(host)
        iso = (city_iso or {}).get(city)
        if rule.get("site_country_must_match") and sc and iso and sc != iso:
            c.reasons_out.append(f"site ends in a {sc} address, the city is in {iso}")
        need = rule.get("min_home_country_share")
        if need and c.home_country_share is not None and c.home_country_share < need:
            c.reasons_out.append(
                f"{c.home_country_share:.0%} of its places are in the city's country "
                f"(needs {need:.0%})"
            )
        if c.months_present_share < rule["min_months_present_share"]:
            c.reasons_out.append(
                f"present in {c.months_present} of {c.months_in_window} months "
                f"(needs {rule['min_months_present_share']:.0%})"
            )
        out.append(c)
    return out


def unreviewed(
    chosen: Mapping[str, Sequence[Mapping]],
    cands: Iterable[Candidate],
    *,
    rule: Mapping,
    review: Mapping[str, Mapping[str, Mapping]] | None,
) -> list[tuple[str, str]]:
    """Panel outlets that name another country far more than their city's own, outside the
    city (``home_vs_foreign`` under ``min_home_vs_foreign``), with no review decision."""
    need = rule.get("min_home_vs_foreign")
    if not need:
        return []
    by = {(c.city, c.host): c for c in cands}
    out = []
    for city, outs in sorted(chosen.items()):
        for o in outs:
            c = by.get((city, o["host"]))
            hv = c.home_vs_foreign if c else None
            if (
                hv is not None
                and hv < need
                and domain(o["host"]) not in ((review or {}).get(city) or {})
            ):
                out.append((city, o["host"]))
    return out


def outlet_id(host: str) -> str:
    """A stable outlet id from its host: 'www.nydailynews.com' -> 'nydailynews-com'."""
    h = host.lower()
    for p in ("www.", "m.", "amp."):
        if h.startswith(p):
            h = h[len(p) :]
    return h.replace(".", "-")


def select(
    cands: Iterable[Candidate],
    *,
    rule: Mapping,
    section_outlets: Mapping[str, list[dict]] | None = None,
    publishers: Mapping[str, Sequence[str]] | None = None,
) -> dict[str, list[dict]]:
    """City id -> panel outlets, ranked. Each outlet records how it was chosen.

    publishers: publisher -> domains. At most ``max_outlets_per_publisher`` outlets of one
    publisher join a panel (the largest); the others get a reason in ``reasons_out``.
    """
    owner = {domain(h): p for p, hosts in (publishers or {}).items() for h in hosts}
    cap = rule.get("max_outlets_per_publisher")
    by_city: dict[str, list[Candidate]] = defaultdict(list)
    for c in cands:
        if c.eligible:
            by_city[c.city].append(c)
    panels: dict[str, list[dict]] = {}
    for city, lst in by_city.items():
        lst.sort(key=lambda c: (-c.items, c.host))
        if cap:
            kept, seen = [], defaultdict(int)
            for c in lst:
                pub = owner.get(domain(c.host))
                if pub and seen[pub] >= cap:
                    c.reasons_out.append(f"a larger {pub} outlet is already in (one per publisher)")
                    continue
                if pub:
                    seen[pub] += 1
                kept.append(c)
            lst = kept
        panels[city] = [
            {
                "id": outlet_id(c.host),
                "host": c.host,
                "url_regex": None,
                "selected_by": "rule",
                "items_about_city": c.items,
                "home_share": c.home_share,
                "home_country_share": c.home_country_share,
                "months_present": c.months_present,
            }
            for c in lst[: rule["max_outlets"]]
        ]
    for city, outs in (section_outlets or {}).items():
        have = {domain(o["host"]) for o in panels.get(city, [])}
        for o in outs:
            if domain(o["host"]) in have:  # the whole site is in, so the section adds nothing
                continue
            panels.setdefault(city, []).append(
                {
                    "id": o["id"],
                    "host": o["host"],
                    "url_regex": o["url_regex"],
                    "selected_by": "hand",
                    "name": o.get("name"),
                    "items_about_city": None,
                    "home_share": None,
                    "home_country_share": None,
                    "months_present": None,
                }
            )
    return dict(sorted(panels.items()))
