"""The study's matched pairs, rebuilt from its published level series.

Search pairs can be rebuilt in full from ``official_series.csv`` and
``search_attention_monthly.csv``. News pairs cannot: the study computed news changes on a
matched panel of outlets, and it published city averages, not outlet-level shares. For news
the published ``yearly_changes.csv`` is the record. ``news_from_city_average`` shows how close
the city average comes, and the tests report it.
"""

from __future__ import annotations

from collections.abc import Sequence

from .. import pairs as P
from ..periods import year_of
from . import CITIES, COMPARED, load

SPARSE_REASON = "search set too sparse to test (zero in more than 10% of months)"
DROPPED_REASON = "dropped: agreement between the two AI coders below 0.61"


def attention_break(city: str, source: str, t: int) -> bool:
    """Marked breaks in the attention series (the study's breaks table)."""
    y = year_of(t)
    if city == "hk" and y in (2019, 2020):
        # protests and the National Security Law dominate coverage and search
        return True
    # Google changed how Trends collects data on 1 January of these years
    return source == "search" and y in (2011, 2016, 2022)


def sparse_sets() -> dict[str, list[str]]:
    """Search term sets the study flagged as sparse, by city."""
    out: dict[str, list[str]] = {c: [] for c in CITIES}
    for r in load.search_rows():
        if r["sparse_flag"] == 1 and r["category"] not in out[r["city"]]:
            out[r["city"]].append(r["category"])
    return out


def skip_sets() -> dict[str, dict[tuple[str, str], str]]:
    """Pairs the study left out of its tests, with the reason."""
    news: dict[tuple[str, str], str] = {}
    val = load.validation_summary()["cities"]
    for c in CITIES:
        for k in val[c]["dropped"]:
            news[(c, k)] = DROPPED_REASON
    search: dict[tuple[str, str], str] = {}
    for c, cats in sparse_sets().items():
        for k in cats:
            if k in COMPARED:
                search[(c, k)] = SPARSE_REASON
    return {"news": news, "search": search}


def make_pair(
    city: str, category: str, source: str, role: str = "main", align: str = "period"
) -> tuple[list[dict] | None, dict]:
    """One pair from the published level series. News uses the city average (see module note)."""
    pair = f"{city}|{category}|{source}"
    base = {"city": city, "category": category, "source": source, "role": role, "pair": pair}
    official = load.official_series(f"{city}_{category}_{role}")
    if official is None:
        return None, {"status": "missing", **base, "excluded": "no official series"}
    att = load.attention_tables(source).get(city, {}).get(category)
    if att is None:
        return None, {**base, "excluded": "no attention series"}
    pct = {t: v * 100.0 for t, v in att.items()}  # percent of coverage or of search interest

    def change(ends: Sequence[int], window: int):
        return P.level_change(pct, ends, window)

    rows, info = P.make_pair(
        pair=pair,
        city=city,
        category=category,
        source=source,
        official=official,
        attention_change=change,
        attention_break=lambda t: attention_break(city, source, t),
        align=align,
    )
    info["role"] = role
    return rows, info


def build_pairs(
    source: str, role: str = "main", align: str = "period", skip: dict | None = None
) -> tuple[list[dict], list[dict]]:
    """Every city and category pair for one source, rebuilt from the level series."""
    skip = skip_sets()[source] if skip is None else skip
    rows: list[dict] = []
    infos: list[dict] = []
    for city in CITIES:
        for cat in COMPARED:
            if (city, cat) in skip:
                infos.append(
                    {
                        "city": city,
                        "category": cat,
                        "source": source,
                        "pair": f"{city}|{cat}|{source}",
                        "excluded": skip[(city, cat)],
                    }
                )
                continue
            r, info = make_pair(city, cat, source, role, align)
            infos.append(info)
            if r is not None:
                rows.extend(r)
    return rows, infos


def published_pairs(source: str) -> list[dict]:
    """The study's published matched changes for one source (``yearly_changes.csv``)."""
    return [r for r in load.yearly_changes() if r["source"] == source]
