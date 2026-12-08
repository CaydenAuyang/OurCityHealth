"""The candidate city list for v3 and the rule that gives each city its v3 id.

The candidates are the v2 gazetteer, read in place from
``v2_engine/frontend_v2/public/snapshot/cities.json`` (1,000 cities from GeoNames). v3 never
edits that file. Being a candidate means the pipeline tries the city, not that anything about it
is published: each voice publishes only what passes its gate.

The id rule, shared by every thread:

1. Take the name, drop apostrophes, spell out the few letters that have no accent to fold
   (ı ł ß ø đ æ œ þ ð), fold accents to ASCII, lowercase, and join the runs of letters and
   digits with hyphens ("Xi’an" -> "xian", "Bogotá" -> "bogota", "Łódź" -> "lodz").
2. If two or more cities give the same slug, every one of them gets "-{country code}"
   ("barcelona-es", "barcelona-ve", "hyderabad-in", "hyderabad-pk").
3. If that still repeats (two cities of the same name in one country), the most populous keeps
   it and the others get "-2", "-3" in order of population, then name, then gazetteer id.
4. ``ID_OVERRIDES`` keeps the ids the data spine already published ("new-york" for New York
   City). Once published an id never changes.

``NAME_FIXES`` corrects a gazetteer row whose name is a district, not the city its population
and position describe. The fixed name goes through the rule like any other.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from functools import cache
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
GAZETTEER_PATH = REPO_ROOT / "v2_engine" / "frontend_v2" / "public" / "snapshot" / "cities.json"

# gazetteer id -> v3 id, for ids already published under v3/data/.
ID_OVERRIDES = {
    "281d9924-4e9a-4aac-a8a2-d29514b032e2": "new-york",  # New York City
}

# gazetteer id -> the city's name, where the v2 gazetteer names a district instead.
NAME_FIXES = {
    # "Großzschocher", a district of Leipzig, carrying Leipzig's population (597,493).
    "b7384aa9-3d4c-47d5-a57f-101136ca5a30": "Leipzig",
}

CITY_ID_RE = re.compile(r"^[a-z][a-z0-9-]*$")  # the contract's pattern
_APOSTROPHES = "'’‘ʼʻ`´"
_SPELLED = str.maketrans(
    {
        "ı": "i",
        "ł": "l",
        "Ł": "L",
        "ß": "ss",
        "ø": "o",
        "Ø": "O",
        "đ": "d",
        "Đ": "D",
        "æ": "ae",
        "Æ": "AE",
        "œ": "oe",
        "Œ": "OE",
        "þ": "th",
        "Þ": "Th",
        "ð": "d",
        "Ð": "D",
    }
)


@dataclass(frozen=True)
class City:
    id: str
    name: str
    country_code: str
    population: int
    lat: float
    lon: float
    gazetteer_id: str


def slug(name: str) -> str:
    """Step 1 of the id rule."""
    for ch in _APOSTROPHES:
        name = name.replace(ch, "")
    name = name.translate(_SPELLED)
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")


def assign_ids(rows: list[dict]) -> dict[str, str]:
    """Gazetteer id -> v3 id for every row, by the rule in the module docstring."""
    by_slug: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_slug[slug(r["name"])].append(r)
    out: dict[str, str] = {}
    for s, group in by_slug.items():
        if len(group) == 1:
            out[group[0]["id"]] = s
            continue
        by_cc: dict[str, list[dict]] = defaultdict(list)
        for r in group:
            by_cc[f"{s}-{r['country_code'].lower()}"].append(r)
        for base, same in by_cc.items():
            same.sort(key=lambda r: (-int(r["population"]), r["name"], r["id"]))
            for i, r in enumerate(same):
                out[r["id"]] = base if i == 0 else f"{base}-{i + 1}"
    out.update({k: v for k, v in ID_OVERRIDES.items() if k in out})
    if len(set(out.values())) != len(out):
        raise ValueError("the id rule gave two cities the same id")
    return out


@cache
def load(path: Path = GAZETTEER_PATH) -> tuple[City, ...]:
    """Every candidate city, in gazetteer order, with its v3 id."""
    rows = [
        {**r, "name": NAME_FIXES.get(r["id"], r["name"])}
        for r in json.loads(path.read_text(encoding="utf-8"))
    ]
    ids = assign_ids(rows)
    return tuple(
        City(
            id=ids[r["id"]],
            name=r["name"],
            country_code=r["country_code"],
            population=int(r["population"]),
            lat=float(r["latitude"]),
            lon=float(r["longitude"]),
            gazetteer_id=r["id"],
        )
        for r in rows
    )


def by_id() -> dict[str, City]:
    return {c.id: c for c in load()}
