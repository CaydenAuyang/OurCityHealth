"""Turn an adapter's observations into an official indicator in the shape of the data contract.

Adapters describe a series (``Spec``) and hand over its values (``Obs``). Everything else, the
facts, the yearly change, freshness and the gate, is computed here, the same way for every
adapter and the same way the study cities are built.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .. import facts, gates
from .. import pairs as P
from ..jsonio import num
from ..periods import add_months, month_index, month_text
from . import licenses

STEP_MONTHS = {"M": 1, "Q": 3, "A": 12}


@dataclass
class Spec:
    id: str
    role: str  # main | backup
    name: str
    short_title: str
    unit: str
    unit_short: str
    worse_when: str  # higher | lower | faster
    change_rule: str  # pct_log | points | inflation_points
    frequency: str  # M | Q | A
    window_months: int
    area_name: str
    area_scope: str
    publisher: str
    links: list[str]
    license_id: str | None
    license_note: str | None = None
    construction: str | None = None
    caveats: str | None = None
    release_lag_months: float = 1.0
    breaks: list[dict] = field(default_factory=list)
    fallback_used: str | None = None
    status: str = "ok"
    # True once the publisher's notes were read for breaks and every known break is in `breaks`.
    breaks_reviewed: bool = False


@dataclass
class Obs:
    period: str  # "2024-03", "2024-Q1" or "2024"
    period_end: str  # YYYY-MM-DD
    value: float
    provisional: bool = False
    brk: bool = False


def expected_next_by(last_end: int, frequency: str, lag_months: float) -> str:
    """The day the next value is expected: one period after the latest, plus the release lag."""
    months = STEP_MONTHS[frequency] + int(math.ceil(lag_months))
    return add_months(month_text(last_end) + "-01", months)


def _screen(spec: Spec, components: dict[str, list[Obs]]) -> tuple[Spec, dict[str, list[Obs]]]:
    """Apply the jump screen (official/jumps.py): drop what a verdict drops, mark the breaks it
    finds, and leave the breaks check failing while a flagged move has no verdict."""
    import dataclasses

    from . import jumps

    res = jumps.review(
        spec.id,
        spec.unit,
        spec.change_rule,
        spec.frequency,
        {c: [(o.period, o.value) for o in rows] for c, rows in components.items()},
        marked={b.get("start") for b in spec.breaks},
    )
    have = {b.get("start") for b in spec.breaks}
    new = [b for b in res.breaks if b["start"] not in have]
    starts = {b["start"] for b in new}
    comps = {
        c: [
            dataclasses.replace(o, brk=o.brk or o.period in starts)
            for o in rows
            if (c, o.period) not in res.drop
        ]
        for c, rows in components.items()
    }
    caveats = " ".join(x for x in (spec.caveats, res.caveat()) if x) or None
    spec = dataclasses.replace(
        spec,
        breaks=[*spec.breaks, *new],
        caveats=caveats,
        breaks_reviewed=spec.breaks_reviewed and not res.unreviewed,
    )
    return spec, comps


def build(
    spec: Spec,
    components: dict[str, list[Obs]],
    *,
    retrieved_between: list[str],
    as_of: str,
    gates_cfg: dict,
) -> dict:
    """One indicator (main or backup) with its gate, in contract shape."""
    spec, components = _screen(spec, components)
    comps_out = []
    level_by_comp: dict[str, dict[int, float]] = {}
    flags_by_comp: dict[str, dict[int, int]] = {}
    last_end = first_end = None
    last_date = None
    for cid in sorted(components):
        rows = sorted(components[cid], key=lambda o: o.period_end)
        rows = [o for o in rows if o.value is not None and not math.isnan(o.value)]
        if not rows:
            continue
        ends = [month_index(o.period_end[:7]) for o in rows]
        if len(set(ends)) != len(ends):
            raise ValueError(f"{spec.id}/{cid}: two values end in the same month")
        level = dict(zip(ends, (o.value for o in rows), strict=True))
        labels = dict(zip(ends, (o.period for o in rows), strict=True))
        level_by_comp[cid] = level
        flags_by_comp[cid] = {e: int(o.brk) for e, o in zip(ends, rows, strict=True)}
        last_end = max(last_end or ends[-1], ends[-1])
        first_end = min(first_end or ends[0], ends[0])
        last_date = max(last_date or rows[-1].period_end, rows[-1].period_end)
        comps_out.append(
            {
                "id": cid,
                "name": None if cid == "value" else cid,
                "values": [
                    {
                        "period": o.period,
                        "period_end": o.period_end,
                        "value": o.value,
                        "provisional": bool(o.provisional),
                        "break": bool(o.brk),
                    }
                    for o in rows
                ],
                "facts": facts.level_facts(level, labels),
            }
        )
    yearly, latest = [], None
    if level_by_comp:
        series = P.OfficialSeries(
            series_id=spec.id,
            name=spec.name,
            frequency=spec.frequency,
            window_months=spec.window_months,
            change_rule=spec.change_rule,
            worse_when=spec.worse_when,
            components=level_by_comp,
            break_flags=flags_by_comp,
            release_lag_months=int(round(spec.release_lag_months)),
            breaks=spec.breaks,
            status=spec.status,
        )
        ch, fl = P.official_change(series)
        yearly = [
            {"month": month_text(t), "value": num(ch[t]), "break": bool(fl.get(t, 0))}
            for t in sorted(ch)
        ]
        if yearly:
            v = yearly[-1]["value"]
            direction = "worse" if v > 0 else "better" if v < 0 else "same"
            latest = {**yearly[-1], "direction": direction}
    freshness = None
    if last_end is not None:
        expected = expected_next_by(last_end, spec.frequency, spec.release_lag_months)
        deadline = add_months(expected, int(gates_cfg["official"]["stale_grace_months"]))
        freshness = {
            "last_period_end": last_date,
            "expected_next_by": expected,
            "as_of": as_of,
            "stale": as_of > deadline,
        }
    years = None if last_end is None else num((last_end - first_end) / 12, 1)
    lic, attribution = licenses.block(spec.license_id)
    note = spec.license_note
    if lic is not None and not licenses.allows_republishing(lic):
        note = ((note or "") + " Not shown until permission is on file.").strip()
    body = {
        "indicator": {
            "id": spec.id,
            "role": spec.role,
            "name": spec.name,
            "short_title": spec.short_title,
            "unit": spec.unit,
            "unit_short": spec.unit_short,
            "worse_when": spec.worse_when,
            "change_rule": spec.change_rule,
            "frequency": spec.frequency,
            "window_months": int(spec.window_months),
            "status": spec.status if comps_out else "missing",
            "construction": spec.construction,
            "caveats": spec.caveats,
        },
        "area": {"name": spec.area_name, "scope": spec.area_scope},
        "source": {
            "publisher": spec.publisher,
            "links": list(spec.links),
            "license": lic,
            "license_note": note,
            "retrieved_between": list(retrieved_between),
            "fallback_used": spec.fallback_used,
            "attribution": attribution,
        },
        "revisions": [
            {
                "retrieved_between": list(retrieved_between),
                "note": "First retrieval by the v3 pipeline. No earlier vintage to compare.",
            }
        ]
        if comps_out
        else [],
        "breaks": [
            {"start": b.get("start"), "end": b.get("end"), "kind": b.get("kind"), "note": b["note"]}
            for b in spec.breaks
        ],
        "release_lag_months": float(spec.release_lag_months),
        "history_years": years,
        "freshness": freshness,
        "components": comps_out,
        "yearly_change": yearly,
        "latest_yearly_change": latest,
    }
    body["gate"] = gates.official_gate(
        has_values=bool(comps_out),
        history_years=years,
        stale=None if freshness is None else freshness["stale"],
        source_recorded=bool(spec.links),
        license_recorded=licenses.allows_republishing(lic),
        breaks_reviewed=spec.breaks_reviewed,
        cfg=gates_cfg,
    )
    return body
