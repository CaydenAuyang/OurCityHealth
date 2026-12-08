"""The name a city is shown under, and ``python -m och_pipeline official names``.

Rule (2026-12-08): a city is shown under its English name. If English Wikipedia has an article
for the city under the gazetteer name, that name is English already. Otherwise the English name
is the English label of the city's Wikidata item, found through the Wikipedia of the country's
language. The v2 gazetteer mixes forms (Köln and Sevilla beside Munich
and Vienna); Wikidata's English labels follow English usage (Cologne, Seville, Munich, Kraków).
Where the gazetteer gives another form in a country whose language is not English, that form is
kept as ``name_local``. The id never changes: it was made from the gazetteer name.

``names`` finds each city's item through the Wikipedia article titled with the gazetteer name
(see ``lookup``) and writes ``config/official/city_names.yml``. Wikidata is CC0.
"""

from __future__ import annotations

import datetime as dt
import json
import urllib.parse
from functools import cache

import yaml

from .. import config
from . import http

PATH = config.CONFIG_DIR / "official" / "city_names.yml"
ENGLISH_SPEAKING = {"US", "GB", "IE", "AU", "NZ", "CA"}
API = "https://www.wikidata.org/w/api.php"
# A city's item is found through the Wikipedia article titled with the gazetteer name, in
# English or the country's own languages.
LANGS = {
    "AT": ["de"], "BE": ["nl", "fr", "de"], "BG": ["bg"], "CH": ["de", "fr", "it"],
    "CZ": ["cs"], "DE": ["de"], "DK": ["da"], "ES": ["es", "ca"], "FI": ["fi", "sv"],
    "FR": ["fr"], "GR": ["el"], "HR": ["hr"], "HU": ["hu"], "IT": ["it"], "LT": ["lt"],
    "LV": ["lv"], "NL": ["nl"], "NO": ["nb", "no"], "PL": ["pl"], "PT": ["pt"], "RO": ["ro"],
    "SE": ["sv"], "SI": ["sl"], "SK": ["sk"], "TR": ["tr"],
}  # fmt: skip
MAX_KM = 30


def _km(lat1, lon1, lat2, lon2) -> float:
    import math

    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (
        math.sin((p2 - p1) / 2) ** 2
        + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    )
    return 12742 * math.asin(math.sqrt(a))


@cache
def table() -> dict[str, dict]:
    if not PATH.exists():
        return {}
    return (yaml.safe_load(PATH.read_text(encoding="utf-8")) or {}).get("cities") or {}


def english(city) -> str:
    """The name the city is shown under."""
    row = table().get(city.id)
    return row["name"] if row else city.name


def local(city) -> str | None:
    """The gazetteer's form, where it differs and the country's language is not English."""
    name = english(city)
    if city.name != name and city.country_code not in ENGLISH_SPEAKING:
        return city.name
    return None


def _entities(site: str, titles: list[str]) -> dict[str, dict]:
    """Wikipedia title on ``site`` -> its Wikidata item (labels in English, claims)."""
    out = {}
    for i in range(0, len(titles), 50):
        q = {
            "action": "wbgetentities",
            "sites": site,
            "titles": "|".join(titles[i : i + 50]),
            "props": "labels|claims|sitelinks",
            "languages": "en",
            "sitefilter": site,
            "format": "json",
        }
        r = http.get(f"{API}?{urllib.parse.urlencode(q)}")
        if r.status != 200:
            raise RuntimeError(f"Wikidata answered {r.status}")
        for qid, e in json.loads(r.body).get("entities", {}).items():
            if qid.startswith("Q") and site in e.get("sitelinks", {}):
                out[e["sitelinks"][site]["title"]] = e | {"id": qid}
    return out


def _coord(e: dict) -> tuple[float, float] | None:
    for cl in e.get("claims", {}).get("P625", []):
        v = cl["mainsnak"].get("datavalue", {}).get("value")
        if v:
            return v["latitude"], v["longitude"]
    return None


def lookup(cities) -> dict[str, dict]:
    """city id -> {name, wikidata, gazetteer_name}: the item of the Wikipedia article titled
    with the gazetteer name (English first, then the country's languages) whose coordinates
    lie within MAX_KM of the gazetteer point. That last test drops a disambiguation page or a
    namesake elsewhere ("Portland", "Washington")."""
    sites: dict[str, list] = {}
    for c in cities:
        for lang in ["en", *LANGS.get(c.country_code, [])]:
            sites.setdefault(f"{lang}wiki", []).append(c)
    found: dict[str, dict] = {}
    for site, group in sorted(sites.items(), key=lambda kv: kv[0] != "enwiki"):
        ents = _entities(site, sorted({c.name for c in group}))
        norm = {t.replace("_", " "): e for t, e in ents.items()}
        for c in group:
            if c.id in found:
                continue
            e = norm.get(c.name)
            if not e:
                continue
            xy = _coord(e)
            label = e.get("labels", {}).get("en", {}).get("value")
            if xy and label and _km(c.lat, c.lon, *xy) <= MAX_KM:
                # An English Wikipedia article under the gazetteer name means that name is
                # already English ("Brussels", whose item is labelled for the region).
                name = c.name if site == "enwiki" else label
                found[c.id] = {"name": name, "wikidata": e["id"], "gazetteer_name": c.name}
                found[c.id]["via"] = site
    return found


def fetch(cities) -> tuple[int, list[str]]:
    rows = lookup(list(cities))
    missing = sorted(c.id for c in cities if c.id not in rows)
    head = (
        "# Generated by `python -m och_pipeline official names` "
        f"on {dt.date.today().isoformat()} from Wikidata (CC0).\n"
        "# Rule and method: src/och_pipeline/official/names.py. A city missing here is shown\n"
        "# under its gazetteer name. Edit by re-running, not by hand.\n"
    )
    body = yaml.safe_dump({"cities": rows}, allow_unicode=True, sort_keys=True, width=100)
    PATH.write_text(head + body, encoding="utf-8")
    table.cache_clear()
    return len(rows), missing
