"""Automated outlet panels: which web hosts are a city's local news.

Input is the discovery table (``sql.discovery_sql``): per host, city and month, the number of
items that name the city, and per host and month (city ``*``) the number that name any city.
An outlet joins a city's panel when, over the window (thresholds in ``config/news.yml``):

1. the city is the outlet's most covered city,
2. at least ``min_home_share`` of the outlet's city-tagged items name the city,
3. the outlet has at least ``min_items_present`` such items in at least
   ``min_months_present_share`` of the window's months, and
4. the host is not on the exclusion list (aggregators, wires, press-release services).

Eligible outlets are ranked by items about the city and the top ``max_outlets`` are kept.
Hand-listed section outlets (one section of a national site, found by a URL pattern) are
added for their city and marked ``selected_by: "hand"``; host-level discovery cannot see them.

Everything here is plain counting, so the same rows always give the same panel.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field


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
    reasons_out: list[str] = field(default_factory=list)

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
) -> list[Candidate]:
    """Every host-city pair in the discovery rows, with what was measured and why it is out."""
    window = set(months)
    pair_month: dict[tuple[str, str], dict[str, int]] = defaultdict(dict)
    any_city: dict[str, int] = defaultdict(int)
    for r in rows:
        if r["month"] not in window:
            continue
        if r["city"] == "*":
            any_city[r["host"]] += int(r["n_items"])
        else:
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
        if host in exclude_hosts:
            c.reasons_out.append("excluded host")
        if c.home_rank > rule["home_city_rank"]:
            c.reasons_out.append(f"city is the outlet's number {c.home_rank}, not its own city")
        if c.home_share < rule["min_home_share"]:
            c.reasons_out.append(
                f"{c.home_share:.0%} of its city items name the city "
                f"(needs {rule['min_home_share']:.0%})"
            )
        if c.months_present_share < rule["min_months_present_share"]:
            c.reasons_out.append(
                f"present in {c.months_present} of {c.months_in_window} months "
                f"(needs {rule['min_months_present_share']:.0%})"
            )
        out.append(c)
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
) -> dict[str, list[dict]]:
    """City id -> panel outlets, ranked. Each outlet records how it was chosen."""
    by_city: dict[str, list[Candidate]] = defaultdict(list)
    for c in cands:
        if c.eligible:
            by_city[c.city].append(c)
    panels: dict[str, list[dict]] = {}
    for city, lst in by_city.items():
        lst.sort(key=lambda c: (-c.items, c.host))
        panels[city] = [
            {
                "id": outlet_id(c.host),
                "host": c.host,
                "url_regex": None,
                "selected_by": "rule",
                "items_about_city": c.items,
                "home_share": c.home_share,
                "months_present": c.months_present,
            }
            for c in lst[: rule["max_outlets"]]
        ]
    for city, outs in (section_outlets or {}).items():
        have = {o["host"] for o in panels.get(city, [])}
        for o in outs:
            if o["host"] in have:  # the whole host is already in, so the section adds nothing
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
                    "months_present": None,
                }
            )
    return dict(sorted(panels.items()))
