"""Break pass on pull request 98 (2026-12-30), by a thread that built none of it: the pinned
test of what Hong Kong, New York and London publish, after it learned to accept an issue the
stale rule hides.

The pin used to be an exact list. It now lets an issue go when the stale rule alone hid it,
because a study series is not refetched and each one hides itself in time. These tests hand
the new rule each way a voice can go missing and say which it must still refuse.
"""

from __future__ import annotations

import json

import pytest

from .test_gates_and_io import _published_unless_stale

CHECKS = ("has_values", "history", "fresh", "source", "license", "breaks")


def _file(failing=(), stale=False, as_of="2027-01-03", expected="2026-11-30") -> str:
    return json.dumps(
        {
            "published": not failing,
            "gate": {"checks": [{"id": c, "passes": c not in failing} for c in CHECKS]},
            "freshness": {
                "last_period_end": "2026-09-30",
                "expected_next_by": expected,
                "as_of": as_of,
                "stale": stale,
            },
        }
    )


def _city(published) -> dict:
    return {"id": "london", "voices": {"official": {"issues_published": list(published)}}}


PINNED = ["safety", "economy", "housing"]


def _built(**files) -> dict:
    return {f"official/london/{issue}.json": text for issue, text in files.items()}


def test_every_pinned_issue_published_passes():
    built = _built(safety=_file(), economy=_file(), housing=_file())
    _published_unless_stale(built, _city(PINNED), PINNED)


def test_an_issue_the_stale_rule_alone_hid_passes():
    built = _built(safety=_file(), economy=_file(), housing=_file(["fresh"], stale=True))
    _published_unless_stale(built, _city(["safety", "economy"]), PINNED)


@pytest.mark.parametrize(
    ("published", "housing"),
    [
        (["safety", "economy"], _file(["fresh", "license"], stale=True)),
        (["safety", "economy"], _file(["license"])),
        (["safety", "economy"], _file(["history"], stale=False)),
        (["safety", "economy"], _file()),  # the row drops an issue its own file publishes
        (["safety", "economy"], _file(["fresh"], stale=False)),  # the flag and the check disagree
        (["safety", "economy", "housing", "health"], _file()),  # one that was never pinned
    ],
    ids=[
        "stale and another check",
        "another check, still fresh",
        "too little history",
        "dropped from the row only",
        "the check says stale, the flag does not",
        "an issue that was never pinned",
    ],
)
def test_any_other_way_of_losing_an_issue_still_fails(published, housing):
    built = _built(safety=_file(), economy=_file(), housing=housing, health=_file())
    with pytest.raises(AssertionError):
        _published_unless_stale(built, _city(published), PINNED)


def test_a_missing_file_for_a_hidden_issue_fails():
    built = _built(safety=_file(), economy=_file())
    with pytest.raises(KeyError):
        _published_unless_stale(built, _city(["safety", "economy"]), PINNED)


@pytest.mark.parametrize(
    ("as_of", "expected"),
    [
        ("2026-12-07", "2026-11-30"),  # inside the month of grace
        ("2026-12-31", "2026-11-30"),  # the last day of it
        ("2027-01-03", "2027-03-31"),  # not yet expected at all
    ],
)
def test_an_issue_marked_stale_before_its_own_dates_say_so_fails(as_of, expected):
    """As built the pin took the file's word that a series is stale. A fault in the stale rule
    that marks a series stale while its own dates say it is on time would hide every pinned
    issue and pass. The dates are in the same file, so the pin reads them."""
    housing = _file(["fresh"], stale=True, as_of=as_of, expected=expected)
    built = _built(safety=_file(), economy=_file(), housing=housing)
    with pytest.raises(AssertionError):
        _published_unless_stale(built, _city(["safety", "economy"]), PINNED)


def test_every_pinned_issue_stale_is_let_through():
    """Known and left: with every pinned issue past its dates the pin passes with nothing
    published. That is the rule Cayden set (stale data hides itself); what a month hides is
    listed in the refresh's pull request and record, under "now hidden"."""
    stale = _file(["fresh"], stale=True)
    _published_unless_stale(_built(safety=stale, economy=stale, housing=stale), _city([]), PINNED)


# -- the refresh thread's second commit (2026-12-30): search, and New York unemployment ----------
def _search(failing=()) -> str:
    checks = [{"id": c, "passes": c not in failing} for c in ("area", "history", "fresh")]
    return json.dumps({"published": not failing, "gate": {"checks": checks}})


def _search_city(published) -> dict:
    return {"id": "hong-kong", "voices": {"search": {"issues_published": list(published)}}}


SEARCH = ["economy", "housing", "governance"]


def test_search_as_pinned_or_hidden_whole_by_the_stale_rule_passes():
    from .test_gates_and_io import _search_unless_stale

    built = {"search/hong-kong.json": _search()}
    _search_unless_stale(built, _search_city(SEARCH), SEARCH)
    built = {"search/hong-kong.json": _search(["fresh"])}
    _search_unless_stale(built, _search_city([]), SEARCH)


@pytest.mark.parametrize(
    ("published", "failing"),
    [
        ([], ["area"]),  # hidden because the area stopped matching
        ([], ["fresh", "history"]),
        ([], []),  # nothing published, and the file says nothing failed
        (["economy", "housing"], ["fresh"]),  # one issue gone, the rest shown
        (["economy", "housing"], []),
        ([*SEARCH, "health"], []),  # one that was never pinned
        (["housing", "economy", "governance"], []),  # the order of the issue list
    ],
    ids=[
        "the area",
        "stale and too short",
        "hidden with no check failing",
        "part hidden, file stale",
        "one issue gone",
        "an issue never pinned",
        "another order",
    ],
)
def test_search_lost_any_other_way_still_fails(published, failing):
    from .test_gates_and_io import _search_unless_stale

    built = {"search/hong-kong.json": _search(failing)}
    with pytest.raises(AssertionError):
        _search_unless_stale(built, _search_city(published), SEARCH)


def test_new_york_unemployment_hidden_before_its_dates_say_so_fails():
    """The second commit let New York's unemployment figure go when `fresh` is its only
    failing check. Like the first pin, that took the file's word: the dates were not read."""
    from .test_gates_and_io import _stale_alone

    assert _stale_alone(json.loads(_file(["fresh"], stale=True)))
    assert not _stale_alone(json.loads(_file(["fresh"], stale=True, as_of="2026-12-07")))
    assert not _stale_alone(json.loads(_file(["fresh"], stale=False)))
    assert not _stale_alone(json.loads(_file(["fresh", "license"], stale=True)))
    assert not _stale_alone(json.loads(_file()))
