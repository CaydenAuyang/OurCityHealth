"""Search for the cities beyond the study's three, inside ``och_pipeline build``.

``och_pipeline search build`` writes one file per matched city to ``staged/search/`` from the
Trends pulls (two or more per request). ``build_all`` turns those into what the data folder
holds, the same way news does (``news/assemble.py``):

* A city whose search passes the gate with at least one issue gets its ``search/`` file. If it
  has no row in ``cities.json`` yet (no official data and no news), it gets one, so the site
  can give it a page for its searches alone.
* A city whose search does not pass keeps no search series in the data folder: nothing is
  published from a voice that failed. Its row keeps an empty search voice, and its status
  entry names the check that failed.
* Every city with a row whose search was built gets a search entry in ``status.json``.

A city with fewer pulls than ``pulls_min`` has no staged file and stays out. The study's three
cities are built by ``study/build.py`` from the study's own pulls and are skipped here.
"""

from __future__ import annotations

import json
from collections.abc import Collection, Mapping

from .. import freshness, gazetteer
from ..official import build as official_build
from . import config


def staged() -> dict[str, dict]:
    """city id -> staged search file.

    A staged file is named for its city, so no city has two. A file that is not whole, that
    holds another city's search or that names no city of the gazetteer stops the build: read
    by the city it names, a second file for a city would silently replace the first.
    """
    known = gazetteer.by_id()
    again = "run `python -m och_pipeline search build`"
    out = {}
    for f in sorted(config.STAGED_DIR.glob("*.json")):
        where = f"staged/search/{f.name}"
        try:
            doc = json.loads(f.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise ValueError(f"{where} is not a whole file ({e}): {again}") from e
        city = doc.get("city") if isinstance(doc, dict) else None
        if city != f.stem:
            raise ValueError(
                f"{where} holds the search of {city!r}, and a staged file is named for its "
                f"city: {again}"
            )
        if city not in known:
            raise ValueError(f"{where}: {city} is not a city in the gazetteer")
        out[city] = doc
    return out


def voice_block(search: Mapping, *, kept: bool) -> dict:
    """A city's ``voices.search`` in cities.json. Without a kept file it is empty; the failed
    checks are in ``status.json``."""
    if not kept:
        return dict(official_build.EMPTY_VOICE)
    area = search["area"]
    return {
        "published": search["published"],
        "issues_published": [k for k, c in search["categories"].items() if c["published"]],
        "issues_with_data": list(search["categories"]),
        "area": "Google searches in " + ("the " if area["scope"] == "metro" else "") + area["name"],
    }


def failed_checks(search: Mapping) -> list[str]:
    """The checks that keep a city's search off its page: the city-level checks that failed,
    and ``sparse`` when every term set failed it (the area passed but no set can be shown)."""
    out = [c["id"] for c in search["gate"]["checks"] if not c["passes"]]
    cats = search["categories"].values()
    if not search["published"] and not out and cats and all(c["sparse"] for c in cats):
        out.append("sparse")
    return out


def _checked(
    files: Mapping[str, dict],
    *,
    contract_version: str,
    gates_cfg: Mapping,
    as_of: str,
    study_ids: Collection[str],
) -> dict[str, tuple[dict, dict]]:
    """city id -> (its staged file once the stale-data rule is applied, its freshness), for
    every staged city outside the study's."""
    lag = int(gates_cfg["search"]["release_lag_months"])
    grace = int(gates_cfg["official"]["stale_grace_months"])
    out = {}
    for cid, search in files.items():
        if cid in study_ids:
            continue
        if search["contract_version"] != contract_version:
            raise ValueError(
                f"staged/search/{cid}.json is contract {search['contract_version']}, the build "
                f"is {contract_version}: run `python -m och_pipeline search build`"
            )
        fresh = freshness.monthly(as_of, search["months"][-1], lag, grace)
        freshness.apply(search, fresh)
        out[cid] = (search, fresh)
    return out


def published_ids(
    *,
    contract_version: str,
    gates_cfg: Mapping,
    as_of: str,
    study_ids: Collection[str],
) -> set[str]:
    """Ids of the cities whose search this build publishes. Each of them has a row in
    ``cities.json``, with official data or without. The news step is told about them before
    it runs, so a city with a row for its searches alone still says what its news came to."""
    checked = _checked(
        staged(),
        contract_version=contract_version,
        gates_cfg=gates_cfg,
        as_of=as_of,
        study_ids=study_ids,
    )
    return {cid for cid, (search, _) in checked.items() if search["published"]}


def build_all(
    *,
    contract_version: str,
    gates_cfg: Mapping,
    as_of: str,
    with_rows: Collection[str],
    study_ids: Collection[str],
) -> dict:
    """What the main build adds for search.

    with_rows: ids of the cities that already have a row (official data or news).
    Returns ``docs``, ``voices``, ``status``, ``new_cities`` and ``summary``, as news does.
    """
    out: dict = {"docs": {}, "voices": {}, "status": {}, "new_cities": [], "summary": None}
    files = staged()
    if not files:
        # Search for 121 cities is staged in the repository. An empty folder means `search
        # build` ran where the downloads are not, and building on would take search off every
        # page without a word.
        raise ValueError(
            "staged/search/ holds no files: run `python -m och_pipeline search build` "
            "where inputs/search/raw/ has the downloads"
        )
    by_id = gazetteer.by_id()
    checked = _checked(
        files,
        contract_version=contract_version,
        gates_cfg=gates_cfg,
        as_of=as_of,
        study_ids=study_ids,
    )
    published: list[str] = []
    for cid, (search, fresh) in checked.items():
        kept = bool(search["published"])
        if kept:
            published.append(cid)
        if not kept and cid not in with_rows:
            continue
        out["voices"][cid] = voice_block(search, kept=kept)
        out["status"][cid] = {
            "published": search["published"],
            "failed_checks": failed_checks(search),
            "freshness": fresh,
        }
        if not kept:
            continue
        if cid not in with_rows:
            out["new_cities"].append(by_id[cid])
        out["docs"][f"search/{cid}.json"] = search
    pulled = sorted({d for doc in files.values() for d in doc["method"]["retrieved_between"]})
    last = max(doc["months"][-1] for doc in files.values())
    out["summary"] = {
        "window": [min(doc["months"][0] for doc in files.values()), last],
        "retrieved_between": [pulled[0], pulled[-1]],
        "cities_matched": len(files),
        "cities_through_last_month": sum(doc["months"][-1] == last for doc in files.values()),
        "cities_published": len(published),
        "published": published,
        "note": (
            "window: the first and the last month any of these cities' search files covers. "
            "cities_matched: cities beyond the study's whose Google Trends area is the city or "
            "a named metro area and whose requests have at least two pulls of one range. "
            "cities_through_last_month: those whose file runs to the window's last month; the "
            "others are still on an earlier month's pulls. cities_published: those that pass "
            "the search gate with at least one term set; `published` lists them. A city that "
            "is not published keeps no search series in this folder."
        ),
    }
    return out
