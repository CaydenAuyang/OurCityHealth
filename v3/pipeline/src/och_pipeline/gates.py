"""Quality gates: is a voice good enough to publish for a city? (BRIEF.md section 5)

Each gate takes measurements and the thresholds from ``config/gates.yml`` and returns
``{"passes": bool, "checks": [...]}``. Every check carries what was measured and what was
required, so a page or a reader can see why a voice is or is not shown.
"""

from __future__ import annotations

from typing import Any

from . import config


def thresholds() -> dict[str, Any]:
    return config.load("gates")


def _check(cid: str, passes: bool, measured: Any, required: Any, rule: str) -> dict:
    return {
        "id": cid,
        "passes": bool(passes),
        "measured": measured,
        "required": required,
        "rule": rule,
    }


def _gate(checks: list[dict]) -> dict:
    return {"passes": all(c["passes"] for c in checks), "checks": checks}


def official_gate(
    *,
    has_values: bool,
    history_years: float | None,
    stale: bool | None,
    source_recorded: bool,
    license_recorded: bool,
    breaks_reviewed: bool,
    cfg: dict | None = None,
) -> dict:
    c = (cfg or thresholds())["official"]
    need = c["min_history_years"]
    checks = [
        _check("has_values", has_values, has_values, True, "The series has values."),
        _check(
            "history",
            has_values and history_years is not None and history_years >= need,
            history_years,
            need,
            f"{need} or more years of history.",
        ),
        _check(
            "fresh",
            has_values and stale is False,
            None if stale is None else (not stale),
            True,
            "Updated within its expected lag.",
        ),
        _check("source", source_recorded, source_recorded, True, "A source link is recorded."),
        _check(
            "license",
            license_recorded,
            license_recorded,
            True,
            "A license is recorded that lets a free, non-commercial site show the figures.",
        ),
        _check(
            "breaks",
            breaks_reviewed,
            breaks_reviewed,
            True,
            "Breaks in the series have been looked for and marked.",
        ),
    ]
    return _gate(checks)


def news_gate(
    *,
    min_outlets: int | None,
    months_below: int | None,
    median_items: float | None,
    share_about_city: float | None,
    cfg: dict | None = None,
) -> dict:
    """The city-level news checks. Each category also needs to pass validation."""
    c = (cfg or thresholds())["news"]
    need_o, since = c["min_outlets_every_month"], c["outlets_since"]
    need_n, need_c = c["min_median_items_per_month"], c["min_share_about_city"]
    checks = [
        _check(
            "outlets",
            min_outlets is not None and min_outlets >= need_o,
            {"fewest_outlets_in_a_month": min_outlets, "months_below": months_below},
            need_o,
            f"{need_o} or more outlets present every month since {since}.",
        ),
        _check(
            "items",
            median_items is not None and median_items >= need_n,
            median_items,
            need_n,
            f"A median of {need_n} or more labeled items a month since {since}.",
        ),
        _check(
            "about_city",
            share_about_city is not None and share_about_city >= need_c,
            share_about_city,
            need_c,
            f"{need_c:.0%} or more of sampled items are about the city.",
        ),
    ]
    return _gate(checks)


def category_validation_passes(kappa: float | None, cfg: dict | None = None) -> bool:
    c = (cfg or thresholds())["news"]
    return kappa is not None and kappa >= c["min_kappa"]


def search_area_check(area_scope: str, cfg: dict | None = None) -> dict:
    c = (cfg or thresholds())["search"]
    allowed = list(c["area_scopes_that_match"])
    return _check(
        "area",
        area_scope in allowed,
        area_scope,
        allowed,
        "The search area is the city, or a metro area that the page names. "
        "A region or a country does not match.",
    )


def search_sparse_check(zero_month_share: float | None, cfg: dict | None = None) -> dict:
    c = (cfg or thresholds())["search"]
    limit = c["max_zero_month_share"]
    ok = zero_month_share is not None and zero_month_share <= limit
    return _check(
        "not_sparse",
        ok,
        zero_month_share,
        limit,
        f"The term set reads zero in no more than {limit:.0%} of months.",
    )


def alignment_checks(
    n_matched: int | None, months_covered: int | None, cfg: dict | None = None
) -> list[dict]:
    """Two checks, so that a yearly series is judged in years and not in a count it can never
    reach: the matched periods must span enough months, and there must be enough of them."""
    c = (cfg or thresholds())["alignment"]
    months, periods = c["min_matched_months"], c["min_matched_periods"]
    return [
        _check(
            "matched_months",
            months_covered is not None and months_covered >= months,
            months_covered,
            months,
            f"The matched periods cover {months} or more months.",
        ),
        _check(
            "matched_periods",
            n_matched is not None and n_matched >= periods,
            n_matched,
            periods,
            f"{periods} or more matched periods.",
        ),
    ]


def alignment_gate(
    n_matched: int | None, months_covered: int | None, cfg: dict | None = None
) -> dict:
    return _gate(alignment_checks(n_matched, months_covered, cfg))


def gate(checks: list[dict]) -> dict:
    return _gate(checks)
