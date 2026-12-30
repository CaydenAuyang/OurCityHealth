"""The stale-data rule for news and search (BRIEF.md section 5, "Stale data").

A series past its expected update date is hidden by rule and listed on the Status page.
Official series already apply it through the official gate's ``fresh`` check. News and search
apply the same rule here, with the same grace: ``official.stale_grace_months`` in gates.yml,
which is frozen and is read, never moved. A month of news or search is expected
``release_lag_months`` after the month ends; the voice is stale once ``as_of`` is past that day
plus the grace. The reason for the grace holds for every voice: the data are refreshed once a
month, so a month that closes just after a refresh cannot appear until the next one.

``as_of`` comes from ``config/release.yml``, which the monthly refresh moves to the run date.
So a voice whose data stop arriving (a key missing, a source down) hides itself on the first
refresh after its deadline, with no one having to notice.
"""

from __future__ import annotations

from .periods import add_months

RULE = "Updated within its expected lag."


def expected_by(last_month: str, lag_months: int) -> str:
    """The day by which the month after ``last_month`` ("YYYY-MM") is expected."""
    return add_months(last_month + "-01", 1 + int(lag_months))


def deadline(last_month: str, lag_months: int, grace_months: int) -> str:
    """The last day on which a monthly voice whose latest month is ``last_month`` is still
    fresh: it is stale once ``as_of`` is past this day."""
    return add_months(expected_by(last_month, lag_months), int(grace_months))


def monthly(as_of: str, last_month: str, lag_months: int, grace_months: int) -> dict:
    """Freshness of a monthly voice whose latest month is ``last_month`` ("YYYY-MM")."""
    return {
        "last_month": last_month,
        "expected_next_by": expected_by(last_month, lag_months),
        "as_of": as_of,
        "stale": as_of > deadline(last_month, lag_months, grace_months),
    }


def apply(doc: dict, fresh: dict) -> None:
    """Add the ``fresh`` check to a news or search file's gate, and hide the voice and every
    category in it when the voice is stale. Changes ``doc`` in place."""
    stale = bool(fresh["stale"])
    gate = doc.get("gate")
    if gate is not None:
        gate["checks"] = [c for c in gate["checks"] if c["id"] != "fresh"]
        gate["checks"].append(
            {
                "id": "fresh",
                "passes": not stale,
                "measured": not stale,
                "required": True,
                "rule": RULE,
            }
        )
        gate["passes"] = bool(gate["passes"]) and not stale
    if stale:
        doc["published"] = False
        for cat in (doc.get("categories") or {}).values():
            cat["published"] = False
