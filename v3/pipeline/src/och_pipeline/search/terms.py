"""Term sets by language, and the sets each matched city pulls.

A city's set for an issue is its own ``sets`` override from areas.yml if it has one. Otherwise
the terms of its languages are taken in turn (first of each language, then second of each),
without repeats, up to ``max_terms_per_set`` from pulls.yml.
"""

from __future__ import annotations

from .. import config as base_config
from . import config
from .areas import Area

FORBIDDEN = ("+", ",")


def search_issues() -> list[str]:
    return [i["id"] for i in base_config.issues() if "search" in i["voices"]]


def resolved_pack(code: str, _seen: tuple[str, ...] = ()) -> dict[str, list[str]]:
    """A pack's sets with everything it inherits through ``extends``."""
    if code in _seen:
        raise ValueError(f"term packs extend each other in a loop: {_seen + (code,)}")
    p = config.pack(code)
    sets: dict[str, list[str]] = {}
    if p.get("extends"):
        sets.update(resolved_pack(p["extends"], _seen + (code,)))
    sets.update({k: list(v) for k, v in (p.get("sets") or {}).items()})
    return sets


def pack_problems(code: str) -> list[str]:
    out = []
    p = config.pack(code)
    for key in ("language", "name", "review"):
        if not p.get(key):
            out.append(f"{code}: no {key}")
    sets = resolved_pack(code)
    for issue in search_issues():
        terms = sets.get(issue)
        if not terms:
            out.append(f"{code}: no terms for {issue}")
            continue
        for t in terms:
            if not isinstance(t, str) or not t.strip():
                out.append(f"{code}/{issue}: empty term")
            elif any(ch in t for ch in FORBIDDEN):
                out.append(f"{code}/{issue}: {t!r} holds + or ,")
            elif t != " ".join(t.split()):
                out.append(f"{code}/{issue}: {t!r} has extra spaces")
        if len(set(terms)) != len(terms):
            out.append(f"{code}/{issue}: repeated term")
    extra = sorted(set(sets) - set(search_issues()))
    if extra:
        out.append(f"{code}: issues not in the issue list: {extra}")
    return out


def city_sets(area: Area) -> dict[str, list[str]]:
    """issue -> the terms this city pulls, in order."""
    cap = int(config.pulls()["max_terms_per_set"])
    limit = int(config.pulls()["max_item_chars"])
    packs = [resolved_pack(code) for code in area.languages]
    out = {}
    for issue in search_issues():
        if issue in area.sets:
            terms = list(area.sets[issue])
        else:
            terms = []
            lists = [p[issue] for p in packs]
            for i in range(max((len(x) for x in lists), default=0)):
                for x in lists:
                    if i < len(x) and x[i] not in terms:
                        terms.append(x[i])
        terms = terms[:cap]
        while len(terms) > 1 and len(item(terms)) > limit:
            terms.pop()
        out[issue] = terms
    return out


def item(terms: list[str]) -> str:
    """The text of one Trends comparison: the terms joined with ' + '."""
    return " + ".join(terms)


def review_status(area: Area) -> list[str]:
    return sorted({config.pack(code)["review"] for code in area.languages})
