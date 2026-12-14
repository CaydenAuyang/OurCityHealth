"""News for the cities beyond the study's three, inside ``och_pipeline build``.

The news pull labels every city whose panel has enough outlets and keeps aggregates for all of
them under ``inputs/news/``. ``build_all`` turns those into what the data folder holds:

* A city whose news passes the frozen gate with at least one issue gets its ``news/`` and
  ``validation/`` files. If it has no row in ``cities.json`` yet (it has no
  official data), it gets one, so the site can give it a page for its news alone.
* A city whose news does not pass keeps no news series in the data folder: nothing is
  published from a pull that failed. Its row in ``cities.json`` carries the gate as measured
  (``voices.news.gate``), so its page can say which check failed.
* Every city with a row whose news was pulled gets a news entry in ``status.json``, passed
  or not.
* ``summary`` counts what the pull tried, checked and publishes, for ``methods.json``.

The study's three cities are built by ``study/build.py``, which reads the same kept pull for
them; here they are only counted.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping

from .. import freshness
from ..official import build as official_build
from . import cities as C
from . import publish


def _checks(gate: Mapping) -> dict[str, Mapping]:
    return {c["id"]: c for c in gate["checks"]}


def voice_block(news: Mapping, *, kept: bool) -> dict:
    """A city's ``voices.news`` in cities.json. ``kept`` is whether its news file is in the
    data folder; without one the block names no issues and no area, only the gate."""
    if not kept:
        return {**official_build.EMPTY_VOICE, "gate": news["gate"]}
    return {
        "published": news["published"],
        "issues_published": [k for k, c in news["categories"].items() if c["published"]],
        "issues_with_data": list(news["categories"]),
        "area": news["area"]["name"],
        "gate": news["gate"],
    }


def build_all(
    *,
    contract_version: str,
    gates_cfg: Mapping,
    as_of: str,
    with_rows: Collection[str],
    study_ids: Collection[str],
) -> dict:
    """What the main build adds for news.

    with_rows: ids of the cities that have a row whatever their news comes to (official
    data, or search that is published).
    study_ids: ids of the study's cities, built elsewhere and only counted here.

    Returns ``docs`` (files by path), ``voices`` (the ``voices.news`` block for each city with
    a row or a new one), ``status`` (the status entry for each of those cities),
    ``new_cities`` (gazetteer cities that get a row for their news alone, by id) and
    ``summary`` (None when no pull is kept).
    """
    out: dict = {"docs": {}, "voices": {}, "status": {}, "new_cities": [], "summary": None}
    if not publish.available():
        return out
    meta = publish._json("meta.json")
    by_id = C.by_id()
    lag = int(gates_cfg["news"]["release_lag_months"])
    grace = int(gates_cfg["official"]["stale_grace_months"])
    checked = passing = 0
    published: list[str] = []
    for cid in sorted(publish.labeled_cities()):
        pulled = publish.load_city(cid, contract_version)
        news = pulled["news"]
        fresh = freshness.monthly(as_of, news["months"][-1], lag, grace)
        # The stale-data rule, as the study's cities get it: a voice past its update hides.
        freshness.apply(news, fresh)
        about = _checks(news["gate"])["about_city"]
        if about["measured"] is not None:
            checked += 1
            passing += bool(about["passes"])
        if news["published"]:
            published.append(cid)
        if cid in study_ids:
            continue
        kept = bool(news["published"])
        if not kept and cid not in with_rows:
            continue  # no page and nothing to publish: the city stays out of the data folder
        out["voices"][cid] = voice_block(news, kept=kept)
        # The status page lists a city whose news was collected and failed a check as hidden,
        # not as a city with no news figures.
        out["status"][cid] = {
            "published": news["published"],
            "failed_checks": [c["id"] for c in news["gate"]["checks"] if not c["passes"]],
            "freshness": fresh,
        }
        if not kept:
            continue
        if cid not in with_rows:
            out["new_cities"].append(by_id[cid])
        out["docs"][f"news/{cid}.json"] = news
        out["docs"][f"validation/{cid}.json"] = pulled["validation"]
    out["summary"] = {
        "window": list(meta["window"]),
        "retrieved_between": list(meta["retrieved_between"]),
        # Counted once each, however the pull lists them.
        "cities_with_a_panel": len(set(meta["cities_tried"])),
        "cities_labeled": len(set(meta["cities_labeled"])),
        "cities_checked": checked,
        "cities_passing_about_city": passing,
        "cities_published": len(published),
        "published": published,
        "note": (
            "cities_with_a_panel: cities where at least one outlet met the panel rule. "
            "cities_labeled: those whose items were pulled and labeled. cities_checked: those "
            "where three independent models read a sample of items and said whether each is "
            "about the city. cities_passing_about_city: those where the share about the city "
            "met the gate. cities_published: those that pass the whole news gate with at "
            "least one issue kept; `published` lists them. A city the pipeline built that is "
            "not published keeps no news series in this folder."
        ),
    }
    return out
