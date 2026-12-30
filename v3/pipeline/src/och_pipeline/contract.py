"""The data contract: a schema for every file under ``v3/data/`` and a validator.

The schemas are JSON Schema (draft 2020-12), built here from shared pieces and written to
``v3/data/schemas/`` by the build so the site and outside readers can use them. The validator
also checks what a schema cannot: that arrays line up with their months, that hashes in the
manifest match the files, and that nothing is marked published without passing its gate.

The contract in words is ``v3/docs/DATA_CONTRACT.md``.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from . import config
from .periods import month_index

VERSION = "1.9"

# ------------------------------------------------------------------ shared pieces
MONTH = {"type": "string", "pattern": r"^\d{4}-(0[1-9]|1[0-2])$"}
DATE = {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$"}
NUM = {"type": "number"}
NUM_OR_NULL = {"type": ["number", "null"]}
STR_OR_NULL = {"type": ["string", "null"]}
SHARE = {"type": ["number", "null"], "minimum": 0, "maximum": 1}
BOOL = {"type": "boolean"}
CITY_ID = {"type": "string", "pattern": r"^[a-z][a-z0-9-]*$"}
ISSUE_ID = {"type": "string", "pattern": r"^[a-z][a-z_]*$"}


def obj(required: dict[str, Any], optional: dict[str, Any] | None = None, extra=False) -> dict:
    """An object schema. Every key in `required` must be present."""
    props = {**required, **(optional or {})}
    return {
        "type": "object",
        "properties": props,
        "required": list(required),
        "additionalProperties": extra,
    }


def arr(items: dict, **kw) -> dict:
    return {"type": "array", "items": items, **kw}


def nullable(schema: dict) -> dict:
    return {"anyOf": [schema, {"type": "null"}]}


def map_of(values: dict, keys: str | None = None) -> dict:
    out: dict = {"type": "object", "additionalProperties": values}
    if keys:
        out["propertyNames"] = {"pattern": keys}
    return out


CHECK = obj(
    {
        "id": {"type": "string"},
        "passes": BOOL,
        "measured": {},
        "required": {},
        "rule": {"type": "string"},
    }
)
GATE = obj({"passes": BOOL, "checks": arr(CHECK)})
PROVENANCE = obj(
    {
        "basis": {"enum": ["study", "pipeline"]},
        "note": {"type": "string"},
        "inputs": arr({"type": "string"}),
    }
)
AREA = obj(
    {
        "name": {"type": "string"},
        "scope": {"enum": ["city", "metro", "region", "country", "wider", "narrower", "panel"]},
    },
    {
        "trends_geo": {"type": "string"},
        "trends_label": {"type": "string"},
        "must_be_named": {"type": "boolean"},
    },
)
DATE_PAIR = arr(DATE, minItems=2, maxItems=2)
MODEL_DETAILS = nullable(
    obj({"listed_name": STR_OR_NULL, "version": STR_OR_NULL, "listed_on": STR_OR_NULL})
)
POINT = nullable(obj({"period": {"type": "string"}, "value": NUM}))
MONTH_POINT = obj({"month": MONTH, "value": NUM})
BREAKS_ATTENTION = arr(obj({"years": arr({"type": "integer"}), "note": {"type": "string"}}))

LEVEL_FACTS = nullable(
    obj(
        {
            "latest": POINT,
            "year_ago": POINT,
            "five_years_ago": POINT,
            "change_1y": NUM_OR_NULL,
            "change_1y_pct": NUM_OR_NULL,
            "change_5y": NUM_OR_NULL,
            "change_5y_pct": NUM_OR_NULL,
            "rate_12m": NUM_OR_NULL,
            "rate_12m_year_ago": NUM_OR_NULL,
            "highest": POINT,
            "lowest": POINT,
            "first": POINT,
            "n_values": {"type": "integer"},
        }
    )
)
SHARE_FACTS = nullable(
    obj(
        {
            "latest": MONTH_POINT,
            "mean_latest_12m": NUM,
            "months_in_latest_12m": {"type": "integer"},
            "mean_prior_12m": NUM_OR_NULL,
            "change": NUM_OR_NULL,
            "mean_all": NUM,
            "peak": MONTH_POINT,
            "first_month": MONTH,
            "n_months": {"type": "integer"},
            "rank_latest_12m": {"type": ["integer", "null"]},
        }
    )
)
FRESHNESS_OFFICIAL = nullable(
    obj({"last_period_end": DATE, "expected_next_by": DATE, "as_of": DATE, "stale": BOOL})
)
FRESHNESS_MONTHLY = obj(
    {"last_month": MONTH, "expected_next_by": DATE, "as_of": DATE, "stale": BOOL}
)

INDICATOR_BODY = {
    "indicator": obj(
        {
            "id": {"type": "string"},
            "role": {"enum": ["main", "backup"]},
            "name": {"type": "string"},
            "short_title": {"type": "string", "maxLength": 40},
            "unit": {"type": "string"},
            "unit_short": {"type": "string"},
            "worse_when": {"enum": ["higher", "lower", "faster"]},
            "change_rule": {"enum": ["pct_log", "points", "inflation_points"]},
            "frequency": {"enum": ["M", "Q", "A"]},
            "window_months": {"type": "integer", "minimum": 1},
            "status": {"enum": ["ok", "partial", "missing"]},
            "construction": STR_OR_NULL,
            "caveats": STR_OR_NULL,
        }
    ),
    "area": AREA,
    "source": obj(
        {
            "publisher": {"type": "string"},
            "links": arr({"type": "string", "pattern": "^https?://"}),
            "license": nullable(
                obj(
                    {"name": {"type": "string"}, "url": {"type": "string"}},
                    {
                        "reuse": {
                            "enum": ["open", "non_commercial", "permission_required", "unverified"]
                        },
                        "conditions": STR_OR_NULL,
                        "checked": DATE,
                    },
                )
            ),
            "license_note": STR_OR_NULL,
            "retrieved_between": DATE_PAIR,
            "fallback_used": STR_OR_NULL,
        },
        {"attribution": STR_OR_NULL},
    ),
    "revisions": arr(obj({"retrieved_between": DATE_PAIR, "note": {"type": "string"}})),
    "breaks": arr(
        obj(
            {
                "start": STR_OR_NULL,
                "end": STR_OR_NULL,
                "kind": STR_OR_NULL,
                "note": {"type": "string"},
            }
        )
    ),
    "release_lag_months": NUM,
    "history_years": NUM_OR_NULL,
    "freshness": FRESHNESS_OFFICIAL,
    "components": arr(
        obj(
            {
                "id": {"type": "string"},
                "name": STR_OR_NULL,
                "values": arr(
                    obj(
                        {
                            "period": {"type": "string"},
                            "period_end": DATE,
                            "value": NUM,
                            "provisional": BOOL,
                            "break": BOOL,
                        }
                    )
                ),
                "facts": LEVEL_FACTS,
            }
        )
    ),
    "yearly_change": arr(obj({"month": MONTH, "value": NUM, "break": BOOL})),
    "latest_yearly_change": nullable(
        obj(
            {
                "month": MONTH,
                "value": NUM,
                "break": BOOL,
                "direction": {"enum": ["worse", "better", "same"]},
            }
        )
    ),
}

SOURCE = INDICATOR_BODY["source"]

# baseline.json: harmonized country-level indicators, so every city on the globe holds a real
# number. Each value covers the whole country, never the city (area_scope "country").
BASELINE_COUNTRY = obj(
    {
        "name": {"type": "string"},
        "published": BOOL,
        "gate": GATE,
        "periods": arr({"type": "string", "pattern": r"^\d{4}$"}),
        "values": arr(NUM),
        "history_years": NUM_OR_NULL,
        "freshness": FRESHNESS_OFFICIAL,
        "facts": LEVEL_FACTS,
    }
)
BASELINE = obj(
    {
        "contract_version": {"const": VERSION},
        "as_of": DATE,
        "note": {"type": "string"},
        "indicators": arr(
            obj(
                {
                    "id": {"type": "string"},
                    "issue": ISSUE_ID,
                    "name": {"type": "string"},
                    "short_title": {"type": "string", "maxLength": 40},
                    "unit": {"type": "string"},
                    "unit_short": {"type": "string"},
                    "worse_when": {"enum": ["higher", "lower", "faster"]},
                    "frequency": {"const": "A"},
                    "area_scope": {"const": "country"},
                    "construction": STR_OR_NULL,
                    "caveats": STR_OR_NULL,
                    "source": SOURCE,
                    "release_lag_months": NUM,
                    "countries": map_of(BASELINE_COUNTRY, keys=r"^[A-Z]{2}$"),
                }
            )
        ),
        "cities": map_of(
            obj(
                {
                    "name": {"type": "string"},
                    "country": {"type": "string", "pattern": "^[A-Z]{2}$"},
                    "lat": {"type": "number", "minimum": -90, "maximum": 90},
                    "lon": {"type": "number", "minimum": -180, "maximum": 180},
                    "population": {"type": "integer", "minimum": 0},
                }
            ),
            keys=r"^[a-z][a-z0-9-]*$",
        ),
        "population_source": {"type": "string"},
        "provenance": PROVENANCE,
    }
)

OFFICIAL = obj(
    {
        "contract_version": {"const": VERSION},
        "city": CITY_ID,
        "issue": ISSUE_ID,
        "issue_name": {"type": "string"},
        "voice": {"const": "official"},
        "published": BOOL,
        "gate": GATE,
        **INDICATOR_BODY,
        "backup": nullable(obj({**INDICATOR_BODY, "gate": GATE})),
        "provenance": PROVENANCE,
    }
)

CATEGORY_VALIDATION = {
    "passes": BOOL,
    "decision": {"enum": ["kept", "dropped"]},
    "kappa": NUM_OR_NULL,
    "kappa_ci_low": NUM_OR_NULL,
    "kappa_ci_high": NUM_OR_NULL,
    "passed_first_test": BOOL,
    "kappa_retest": NUM_OR_NULL,
    "kappa_fresh_sample": NUM_OR_NULL,
    "caution": BOOL,
    "threshold": NUM,
}

NOT_SHOWN = obj(
    {"labels": arr({"type": "string"}), "note": {"type": "string"}, "share": arr(SHARE)}
)

NEWS = obj(
    {
        "contract_version": {"const": VERSION},
        "city": CITY_ID,
        "voice": {"const": "news"},
        "published": BOOL,
        "gate": GATE,
        "area": AREA,
        "panel": obj(
            {
                "outlets": arr(
                    obj(
                        {
                            "id": {"type": "string"},
                            "name": {"type": "string"},
                            "domain": {"type": "string"},
                            "number_only_addresses": BOOL,
                        }
                    ),
                    minItems=1,
                ),
                "city_filter": {"type": "string"},
                "note": STR_OR_NULL,
            }
        ),
        "method": obj(
            {
                "source": {"type": "string"},
                "retrieved_between": DATE_PAIR,
                "share": {"type": "string"},
                "rate_per_outlet": {"type": "string"},
                "log_ratio": {"type": "string"},
                "labeling": obj(
                    {
                        "model": {"type": "string"},
                        "model_details": MODEL_DETAILS,
                        "prompt_version": {"type": "string"},
                        "labels": {"type": "integer"},
                        "reads": {"type": "string"},
                        "items_labeled": {"type": "integer"},
                    }
                ),
                "breaks": BREAKS_ATTENTION,
            }
        ),
        "months": arr(MONTH, minItems=1),
        "n_items": arr({"type": "integer", "minimum": 0}),
        "n_outlets": arr({"type": "integer", "minimum": 0}),
        "outlets_missing": map_of(arr({"type": "string"}), r"^\d{4}-\d{2}$"),
        "categories": map_of(
            obj(
                {
                    "name": {"type": "string"},
                    "published": BOOL,
                    "validation": obj(CATEGORY_VALIDATION),
                    "share": arr(SHARE),
                    "rate_per_outlet": nullable(arr(NUM_OR_NULL)),
                    "log_ratio": arr(NUM_OR_NULL),
                    "facts": SHARE_FACTS,
                }
            )
        ),
        "not_shown": NOT_SHOWN,
        "provenance": PROVENANCE,
    }
)

STUDY_AGREEMENT = obj(
    {
        "compared_with": {"type": "string"},
        # The first and the last month both tables have shares for; null when there is none.
        "months": {"anyOf": [arr(MONTH, minItems=2, maxItems=2), {"type": "null"}]},
        # The pass lines, as config/search/pulls.yml holds them.
        "average_months": {"type": "integer", "minimum": 1},
        "min_correlation": {"type": "number"},
        "max_mean_difference": {"type": "number"},
        "sets": map_of(
            obj(
                {
                    "months_compared": {"type": "integer", "minimum": 0},
                    "averages_compared": {"type": "integer", "minimum": 0},
                    "correlation": NUM_OR_NULL,
                    "mean_ratio": NUM_OR_NULL,
                    "passes": BOOL,
                }
            )
        ),
        "passes": BOOL,
    }
)

SEARCH = obj(
    {
        "contract_version": {"const": VERSION},
        "city": CITY_ID,
        "voice": {"const": "search"},
        "published": BOOL,
        "gate": GATE,
        "area": AREA,
        "method": obj(
            {
                "source": {"type": "string"},
                "retrieved_between": DATE_PAIR,
                "date_range": {"type": "string"},
                # (1.7) Where the area's series begins: the first month in which Google has
                # any reading for it. `month` is null when no month has one.
                "start": obj(
                    {
                        "month": {"anyOf": [MONTH, {"type": "null"}]},
                        "first_month_pulled": MONTH,
                        "months_left_out": {"type": "integer", "minimum": 0},
                        "months_from_start": {"type": ["integer", "null"], "minimum": 1},
                        "rule": {"type": "string"},
                    }
                ),
                "pulls_averaged": {"type": "integer", "minimum": 1},
                "reference_set": {"type": "string"},
                "share": {"type": "string"},
                "term_sets_in_denominator": {"type": "integer"},
                "breaks": BREAKS_ATTENTION,
            },
            {
                # (1.9) A study city pulled monthly: how the downloads of the study's
                # requests made for v3 compare with the study's published shares. Present
                # once each request has enough downloads of one range to compare.
                "study_agreement": STUDY_AGREEMENT,
            },
        ),
        "months": arr(MONTH, minItems=1),
        "categories": map_of(
            obj(
                {
                    "name": {"type": "string"},
                    "published": BOOL,
                    "gate": GATE,
                    "terms": arr({"type": "string"}, minItems=1),
                    "sparse": BOOL,
                    "zero_month_share": NUM_OR_NULL,
                    "request": {"type": "string"},
                    "share": arr(SHARE),
                    "ratio_to_reference": arr(NUM_OR_NULL),
                    "facts": SHARE_FACTS,
                },
                {
                    # The set's own Trends value, averaged across pulls, and the spread
                    # between pulls (for alignment's second form). Pipeline-built cities only.
                    "index": arr(NUM_OR_NULL),
                    "index_pull_sd": arr(NUM_OR_NULL),
                    "index_request": {"type": "string"},
                },
            )
        ),
        "not_shown": NOT_SHOWN,
        "provenance": PROVENANCE,
    }
)

VOICE_SUMMARY = obj(
    {
        "published": BOOL,
        "issues_published": arr(ISSUE_ID),
        "issues_with_data": arr(ISSUE_ID),
        "area": STR_OR_NULL,
    }
)

# The news gate as measured, for a city the news pull labeled (1.6). It is the only record in
# this folder of a city whose news did not pass: such a city keeps no news file.
NEWS_SUMMARY = obj(VOICE_SUMMARY["properties"], {"gate": GATE})

CITIES = obj(
    {
        "contract_version": {"const": VERSION},
        "gates_frozen": BOOL,
        "cities": arr(
            obj(
                {
                    "id": CITY_ID,
                    "name": {"type": "string"},
                    "name_long": {"type": "string"},
                    "name_local": STR_OR_NULL,
                    "country": obj(
                        {
                            "code": {"type": "string", "pattern": "^[A-Z]{2}$"},
                            "name": {"type": "string"},
                        }
                    ),
                    "coordinates": obj(
                        {
                            "lat": {"type": "number", "minimum": -90, "maximum": 90},
                            "lon": {"type": "number", "minimum": -180, "maximum": 180},
                            "source": {"type": "string"},
                        }
                    ),
                    "boundary_source": STR_OR_NULL,
                    "basis": {"enum": ["study", "pipeline"]},
                    "study_name": STR_OR_NULL,
                    "voices": obj(
                        {
                            "official": VOICE_SUMMARY,
                            "news": NEWS_SUMMARY,
                            "search": VOICE_SUMMARY,
                            "alignment": obj({"published": BOOL}),
                        }
                    ),
                }
            ),
            minItems=1,
        ),
        "provenance": PROVENANCE,
    }
)

VALIDATION = obj(
    {
        "contract_version": {"const": VERSION},
        "city": CITY_ID,
        "basis": {"enum": ["study", "pipeline"]},
        "status": {"type": "string"},
        "what_this_measures": {"type": "string"},
        "note": {"type": "string"},
        "threshold": NUM,
        "coders": arr(
            obj(
                {
                    "role": {"type": "string"},
                    "model": {"type": "string"},
                    "model_details": MODEL_DETAILS,
                    "reads": {"type": "string"},
                }
            ),
            minItems=1,
        ),
        "sample": obj(
            {
                "n_items": {"type": "integer"},
                "effective_n": NUM_OR_NULL,
                "by_language": nullable(map_of({"type": "integer"})),
                "by_period": nullable(map_of({"type": "integer"})),
                "by_outlet": nullable(map_of({"type": "integer"})),
            }
        ),
        "overall": obj({"kappa": NUM, "kappa_ci_low": NUM, "kappa_ci_high": NUM, "agreement": NUM}),
        "about_city": obj(
            {
                "share_about_city": NUM,
                "share_not_about_city": NUM,
                "by_outlet": map_of(obj({"n": {"type": "integer"}, "share_not_about_city": NUM})),
            }
        ),
        "categories": map_of(
            obj(
                {
                    **CATEGORY_VALIDATION,
                    "n_first": {"type": "integer"},
                    "n_second": {"type": "integer"},
                }
            )
        ),
        "consistency": {"type": "object"},
        "reference_sections": nullable({"type": "object"}),
        "audit_sample": nullable({"type": "object"}),
        "provenance": PROVENANCE,
    }
)

# -- alignment and gaps (1.3, Thread 7). The rules are in v3/docs/ALIGNMENT.md.
BAND = {"enum": ["high", "middle", "low", "opposite", "unclear", None]}
CORR = {"type": ["number", "null"], "minimum": -1, "maximum": 1}
INT_OR_NULL = {"type": ["integer", "null"]}
ALIGNMENT_FORM = obj(
    {
        "r": CORR,
        "r_ci_low": CORR,
        "r_ci_high": CORR,
        "band": BAND,
        "reliability": SHARE,
    }
)
ALIGNMENT_RANK = obj(
    {
        "position": INT_OR_NULL,
        "best": {"type": "integer", "minimum": 1},
        "worst": {"type": "integer", "minimum": 1},
        "of": {"type": "integer", "minimum": 2},
        "among": obj(
            {
                "pairing": {"enum": ["news", "search"]},
                "issue": ISSUE_ID,
                "indicator": {"type": "string"},
                "publisher": {"type": "string"},
                "reliability_class": {"enum": ["moderate", "high"]},
            }
        ),
    }
)
GAP_TEST = {
    "tested": BOOL,
    "why_not": STR_OR_NULL,
    "forms": nullable(arr({"type": "string"})),
    "p": SHARE,
    "p_adjusted": SHARE,
    "flagged": BOOL,
    "draws": INT_OR_NULL,
    "runs_found": INT_OR_NULL,
}
ALIGNMENT_BACKUP = obj(
    {
        "excluded": STR_OR_NULL,
        "indicator": STR_OR_NULL,
        "indicator_id": STR_OR_NULL,
        "frequency": {"enum": ["M", "Q", "A", None]},
        "n": INT_OR_NULL,
        "n_eff": NUM_OR_NULL,
        "first": nullable(MONTH),
        "last": nullable(MONTH),
        "r": CORR,
        "r_ci_low": CORR,
        "r_ci_high": CORR,
        "band": BAND,
        "band_reason": STR_OR_NULL,
    }
)
ALIGNMENT_ENTRY = obj(
    {
        "published": BOOL,
        "gate": GATE,
        "excluded": STR_OR_NULL,
        "indicator": STR_OR_NULL,
        "indicator_id": STR_OR_NULL,
        "frequency": {"enum": ["M", "Q", "A", None]},
        "n": INT_OR_NULL,
        "n_eff": NUM_OR_NULL,
        "n_eff_years": NUM_OR_NULL,
        "first": nullable(MONTH),
        "last": nullable(MONTH),
        "r": CORR,
        "r_ci_low": CORR,
        "r_ci_high": CORR,
        "slope": NUM_OR_NULL,
        "p": SHARE,
        "p_adjusted": SHARE,
        "opposite_share": SHARE,
        "opposite_n": INT_OR_NULL,
        "band": BAND,
        "band_reason": STR_OR_NULL,
        "single_form": {"type": ["boolean", "null"]},
        "reliability": SHARE,
        "reliability_class": {"enum": ["low", "moderate", "high", None]},
        "forms": map_of(ALIGNMENT_FORM),
        "rank": nullable(ALIGNMENT_RANK),
        "gap_test": nullable(obj(GAP_TEST)),
        "backup": nullable(ALIGNMENT_BACKUP),
    }
)
ALIGNMENT_CITY = obj(
    {
        "published": BOOL,
        "excluded": STR_OR_NULL,
        "issues": arr(ISSUE_ID),
        "n_pairs": {"type": "integer"},
        "r_mean": CORR,
        "r_ci_low": CORR,
        "r_ci_high": CORR,
        "band": BAND,
        "reliability_mean": SHARE,
    }
)
THRESHOLDS_REF = {
    "thresholds_file": {"type": "string"},
    "thresholds_sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
}

ALIGNMENT = obj(
    {
        "contract_version": {"const": VERSION},
        "basis": {"enum": ["study", "pipeline"]},
        "method": obj(
            {
                "summary": {"type": "string"},
                "interval": {"type": "string"},
                "interval_caution": {"type": "string"},
                "draws": {"type": "integer"},
                "bands": {"type": "string"},
                "reliability": {"type": "string"},
                "ranks": {"type": "string"},
                "city_level": {"type": "string"},
                "pairs_computed": {"type": "integer"},
                "gap_tests": {"type": "integer"},
                **THRESHOLDS_REF,
                "thresholds_committed": DATE,
            }
        ),
        "cities": map_of(map_of(map_of(ALIGNMENT_ENTRY, "^(news|search|news_search)$"))),
        "city_level": map_of(map_of(ALIGNMENT_CITY, "^(news|search)$")),
        "provenance": PROVENANCE,
    }
)

GAP_RUN = {
    "start": MONTH,
    "end": MONTH,
    "months": {"type": "integer", "minimum": 1},
    "periods": {"type": "integer", "minimum": 1},
    "official_direction": {"enum": ["worsening", "improving"]},
    "attention_direction": {"enum": ["rising", "falling"]},
    "mean_official_change_sd": NUM,
    "mean_attention_change_sd": NUM,
    "size": NUM,
    "score": NUM,
    "p": SHARE,
}
GAPS = obj(
    {
        "contract_version": {"const": VERSION},
        "city": CITY_ID,
        "basis": {"enum": ["study", "pipeline"]},
        "status": {"enum": ["provisional", "final"]},
        "method": obj(
            {
                "name": {"type": "string"},
                "version": {"type": "integer"},
                "summary": {"type": "string"},
                "caution": {"type": "string"},
                "history": {"type": "string"},
                "thresholds_committed": BOOL,
                **THRESHOLDS_REF,
                "min_months": {"type": "integer"},
                "min_size": NUM,
                "smooth_months": {"type": "integer"},
                "fdr": NUM,
                "pairs_tested": {"type": "integer"},
                "pairs_flagged": {"type": "integer"},
                "observations": {"type": "string"},  # 1.5
            }
        ),
        "tests": arr(
            obj(
                {
                    "issue": ISSUE_ID,
                    "voice": {"enum": ["news", "search"]},
                    "published": BOOL,
                    **GAP_TEST,
                    "runs": arr(obj(GAP_RUN)),
                }
            )
        ),
        "gaps": arr(
            obj(
                {
                    "issue": ISSUE_ID,
                    "voice": {"enum": ["news", "search"]},
                    **GAP_RUN,
                    "published": BOOL,
                }
            )
        ),
        # Stretches in which the drawn lines parted: a description, not a test (1.5).
        "observations": arr(
            obj(
                {
                    "issue": ISSUE_ID,
                    "voice": {"enum": ["news", "search"]},
                    "published": BOOL,
                    **{k: v for k, v in GAP_RUN.items() if k not in ("score", "p")},
                    "confirmed": BOOL,
                }
            )
        ),
        "provenance": PROVENANCE,
    }
)

STATUS_VOICE = obj(
    {"published": BOOL, "failed_checks": arr({"type": "string"}), "freshness": FRESHNESS_MONTHLY}
)
STATUS = obj(
    {
        "contract_version": {"const": VERSION},
        "data_version": {"type": "string"},
        "as_of": DATE,
        "gates_frozen": BOOL,
        "note": {"type": "string"},
        "cities": map_of(
            obj(
                {
                    "official": map_of(
                        obj(
                            {
                                "indicator": {"type": "string"},
                                "published": BOOL,
                                "failed_checks": arr({"type": "string"}),
                                "freshness": FRESHNESS_OFFICIAL,
                            }
                        )
                    ),
                },
                # a city has news and search entries when it has those voices (1.2)
                {"news": STATUS_VOICE, "search": STATUS_VOICE},
            )
        ),
        "provenance": PROVENANCE,
    },
    # the monthly refresh's last run, voice by voice (1.4)
    {
        "refresh": obj(
            {
                "last_run": nullable(DATE),
                "voices": map_of(
                    obj(
                        {
                            "last_updated": nullable(DATE),
                            "this_run": {
                                "enum": ["updated", "unchanged", "skipped", "failed", None]
                            },
                        }
                    )
                ),
            }
        )
    },
)

# What the news pull tried, checked and publishes (1.6), so a page can quote the counts.
NEWS_PULL = obj(
    {
        "window": arr(MONTH, minItems=2, maxItems=2),
        "retrieved_between": DATE_PAIR,
        "cities_with_a_panel": {"type": "integer", "minimum": 0},
        "cities_labeled": {"type": "integer", "minimum": 0},
        "cities_checked": {"type": "integer", "minimum": 0},
        "cities_passing_about_city": {"type": "integer", "minimum": 0},
        "cities_published": {"type": "integer", "minimum": 0},
        "published": arr(CITY_ID),
        "note": {"type": "string"},
    }
)

# What the Trends pulls beyond the study's cover (1.8): the months, the days they were
# retrieved, and the counts a page can quote.
SEARCH_PULL = obj(
    {
        "window": arr(MONTH, minItems=2, maxItems=2),
        "retrieved_between": DATE_PAIR,
        "cities_matched": {"type": "integer", "minimum": 0},
        "cities_through_last_month": {"type": "integer", "minimum": 0},
        "cities_published": {"type": "integer", "minimum": 0},
        "published": arr(CITY_ID),
        "note": {"type": "string"},
    }
)

METHODS = obj(
    {
        "contract_version": {"const": VERSION},
        "gates": {"type": "object"},
        "gates_frozen": BOOL,
        "issues": arr(
            obj(
                {
                    "id": ISSUE_ID,
                    "name": {"type": "string"},
                    "voices": arr({"enum": ["official", "news", "search"]}),
                }
            )
        ),
        "study": {"type": "object"},
        "labeling": {"type": "object"},
        "alignment": obj(
            {**THRESHOLDS_REF, "thresholds": {"type": "object"}, "calibration": {"type": "object"}}
        ),
        "provenance": PROVENANCE,
    },
    {"news_pull": NEWS_PULL, "search_pull": SEARCH_PULL},
)

HASHED = obj(
    {"sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"}, "bytes": {"type": "integer"}}
)
MANIFEST = obj(
    {
        "contract_version": {"const": VERSION},
        "data_version": {"type": "string"},
        "as_of": DATE,
        "pipeline_version": {"type": "string"},
        "basis": {"enum": ["study", "pipeline"]},
        "inputs": {"type": "object"},
        "files": map_of(HASHED),
    }
)

SCHEMAS: dict[str, dict] = {
    "cities": CITIES,
    "official": OFFICIAL,
    "baseline": BASELINE,
    "news": NEWS,
    "search": SEARCH,
    "validation": VALIDATION,
    "alignment": ALIGNMENT,
    "gaps": GAPS,
    "status": STATUS,
    "methods": METHODS,
    "manifest": MANIFEST,
}

TITLES = {
    "cities": "cities.json: the cities and which voices are published for each",
    "official": "official/{city}/{issue}.json: one official indicator and its backup",
    "baseline": "baseline.json: country-level indicators behind every city on the globe",
    "news": "news/{city}.json: local news coverage by month and category",
    "search": "search/{city}.json: search interest by month and category",
    "validation": "validation/{city}.json: how the news labels were checked",
    "alignment": "alignment.json: how closely the voices move together",
    "gaps": "gaps/{city}.json: periods where the voices part",
    "status": "status.json: freshness and gate results for every series",
    "methods": "methods.json: thresholds and reference results that pages quote",
    "manifest": "manifest.json: version, inputs and a hash of every data file",
}


def schema(name: str) -> dict:
    """A standalone JSON Schema document for one kind of file."""
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": f"schemas/{name}.schema.json",
        "title": TITLES[name],
        **SCHEMAS[name],
    }


def kind_of(rel_path: str) -> str | None:
    """Which schema a file under v3/data/ must match, from its path."""
    if re.fullmatch(r"official/[a-z0-9-]+/[a-z_]+\.json", rel_path):
        return "official"
    for kind in ("news", "search", "validation", "gaps"):
        if re.fullmatch(rf"{kind}/[a-z0-9-]+\.json", rel_path):
            return kind
    top = {
        "cities.json": "cities",
        "baseline.json": "baseline",
        "alignment.json": "alignment",
        "status.json": "status",
        "methods.json": "methods",
        "manifest.json": "manifest",
    }
    return top.get(rel_path)


# ------------------------------------------------------------------ validation
def _schema_problems(rel: str, doc: Any, kind: str) -> list[str]:
    validator = Draft202012Validator(schema(kind))
    out = []
    for e in sorted(validator.iter_errors(doc), key=lambda e: list(e.absolute_path)):
        where = "/" + "/".join(str(p) for p in e.absolute_path)
        out.append(f"{rel}#{where}: {e.message[:200]}")
    return out


def _consecutive(months: list[str]) -> bool:
    idx = [month_index(m) for m in months]
    return all(b - a == 1 for a, b in zip(idx, idx[1:], strict=False))


def _series_problems(rel: str, doc: dict) -> list[str]:
    """Checks on a news or search file that a schema cannot express."""
    out = []
    months = doc["months"]
    n = len(months)
    if not _consecutive(months):
        out.append(f"{rel}: months are not consecutive and in order")
    for key in ("n_items", "n_outlets"):
        if key in doc and len(doc[key]) != n:
            out.append(f"{rel}#/{key}: {len(doc[key])} values for {n} months")
    if len(doc["not_shown"]["share"]) != n:
        out.append(f"{rel}#/not_shown/share: wrong length")
    if doc["published"] and not doc["gate"]["passes"]:
        out.append(f"{rel}: published without passing its gate")
    if doc["voice"] == "search":
        out += _start_problems(rel, doc)
    for cat, c in doc["categories"].items():
        for key in (
            "share",
            "log_ratio",
            "rate_per_outlet",
            "ratio_to_reference",
            "index",
            "index_pull_sd",
        ):
            if c.get(key) is not None and len(c[key]) != n:
                out.append(f"{rel}#/categories/{cat}/{key}: {len(c[key])} values for {n} months")
        # A term set or a news issue is published only when its own checks and the checks of
        # the whole voice pass. A search file carries both, and they have to agree.
        gate = c.get("gate") or doc["gate"]
        if c["published"] and not (gate["passes"] and doc["gate"]["passes"]):
            out.append(f"{rel}#/categories/{cat}: published without passing its gate")
        if c["published"] and c.get("sparse"):
            out.append(f"{rel}#/categories/{cat}: published while sparse")
        if c["published"] and "validation" in c and not c["validation"]["passes"]:
            out.append(f"{rel}#/categories/{cat}: published without passing validation")
    for i in range(n):
        total = sum(c["share"][i] or 0 for c in doc["categories"].values())
        rest = doc["not_shown"]["share"][i]
        if rest is not None and all(c["share"][i] is not None for c in doc["categories"].values()):
            if abs(total + rest - 1) > 1e-6:
                out.append(f"{rel}: shares in {months[i]} sum to {total + rest:.6f}, not 1")
    return out


def _start_problems(rel: str, doc: dict) -> list[str]:
    """A search file begins at its start month, says what it left out, and carries the
    five-year check on the city and on every term set.

    The checks are held to their own numbers and to ``config/gates.yml``: the build copies a
    staged file as it stands, so a file that says "passes" beside 59 months, or beside a looser
    line than the gate's, would otherwise reach the site as written.
    """
    out = []
    cfg = config.load("gates")["search"]
    need, limit = cfg["min_months_from_start"], cfg["max_zero_month_share"]
    start = doc["method"]["start"]
    months = doc["months"]
    first, left, n = start["month"], start["months_left_out"], start["months_from_start"]
    where = f"{rel}#/method/start"
    if first is None:
        if n is not None or left != 0 or months[0] != start["first_month_pulled"]:
            out.append(f"{where}: no start month, yet months are counted or left out")
        if doc["published"]:
            out.append(f"{rel}: published with no start month")
    else:
        if months[0] != first:
            out.append(f"{where}: the series begins in {months[0]}, not the start month {first}")
        if n != len(months):
            out.append(f"{where}: {n} months from the start, {len(months)} in the file")
        if month_index(first) - month_index(start["first_month_pulled"]) != left:
            out.append(f"{where}: months_left_out does not match the months before the start")
    gates = [("", doc["gate"])] + [
        (f"/categories/{cat}", c["gate"]) for cat, c in doc["categories"].items()
    ]
    for at, gate in gates:
        checks = [c for c in gate["checks"] if c["id"] == "history"]
        if len(checks) != 1:
            out.append(f"{rel}#{at}/gate: {len(checks)} history checks, one expected")
        elif checks[0]["measured"] != n:
            out.append(f"{rel}#{at}/gate: the history check measures another count of months")
        elif checks[0]["required"] != need:
            out.append(
                f"{rel}#{at}/gate: the history check asks for {checks[0]['required']} months, "
                f"gates.yml for {need}"
            )
        elif checks[0]["passes"] != (n is not None and n >= need):
            out.append(
                f"{rel}#{at}/gate: the history check says passes={checks[0]['passes']} with "
                f"{n} months from the start, and {need} are needed"
            )
        if gate["passes"] != all(c["passes"] for c in gate["checks"]):
            out.append(f"{rel}#{at}/gate: passes is not what its checks add up to")
    # The 10% line, on every term set: the check, the share it measured and the flag the site
    # reads say the same thing, against the line in gates.yml.
    for cat, c in doc["categories"].items():
        where = f"{rel}#/categories/{cat}"
        checks = [k for k in c["gate"]["checks"] if k["id"] == "not_sparse"]
        if len(checks) != 1:
            out.append(f"{where}/gate: {len(checks)} not_sparse checks, one expected")
            continue
        check, share = checks[0], c["zero_month_share"]
        if check["required"] != limit:
            out.append(
                f"{where}/gate: the not_sparse check allows {check['required']}, "
                f"gates.yml allows {limit}"
            )
        elif check["measured"] != share:
            out.append(
                f"{where}/gate: the not_sparse check measured {check['measured']}, "
                f"zero_month_share is {share}"
            )
        elif check["passes"] != (share is not None and share <= limit):
            out.append(
                f"{where}/gate: the not_sparse check says passes={check['passes']} with "
                f"{share} of months at zero, and the line is {limit}"
            )
        elif c["sparse"] != (not check["passes"]):
            out.append(f"{where}: sparse is {c['sparse']}, against its not_sparse check")
    return out


def _official_problems(rel: str, doc: dict) -> list[str]:
    out = []
    if doc["published"] and not doc["gate"]["passes"]:
        out.append(f"{rel}: published without passing its gate")
    for block, where in ((doc, ""), (doc.get("backup") or {}, "/backup")):
        for i, comp in enumerate(block.get("components", [])):
            ends = [v["period_end"] for v in comp["values"]]
            if ends != sorted(ends) or len(set(ends)) != len(ends):
                out.append(f"{rel}#{where}/components/{i}: values are not in date order")
            if not comp["values"]:
                out.append(f"{rel}#{where}/components/{i}: a component with no values")
    return out


def _baseline_problems(rel: str, doc: dict) -> list[str]:
    out = []
    for ind in doc["indicators"]:
        for code, c in ind["countries"].items():
            where = f"{rel}#{ind['id']}/{code}"
            if len(c["periods"]) != len(c["values"]):
                out.append(f"{where}: periods and values differ in length")
            if c["periods"] != sorted(set(c["periods"])):
                out.append(f"{where}: periods are not in order or repeat")
            if c["published"] and not c["gate"]["passes"]:
                out.append(f"{where}: published without passing its gate")
    return out


def validate_doc(rel: str, doc: Any) -> list[str]:
    """Problems with one file, given its path under v3/data/ and its parsed content."""
    kind = kind_of(rel)
    if kind is None:
        return [f"{rel}: not a file the contract knows"]
    problems = _schema_problems(rel, doc, kind)
    if problems:
        return problems
    if kind in ("news", "search"):
        problems += _series_problems(rel, doc)
    if kind == "official":
        problems += _official_problems(rel, doc)
    if kind == "baseline":
        problems += _baseline_problems(rel, doc)
    return problems


def _news_summary_problems(city: dict, news: dict | None) -> list[str]:
    """A city's ``voices.news`` against its news file (1.6).

    The gate in cities.json is the file's own gate where there is a file. A city the pipeline
    built keeps a news file only while its news is published, so nothing from a pull that
    failed its gate sits in the folder. And every city has at least one voice with data: a
    city with none has no page and no row.
    """
    cid = city["id"]
    problems = []
    summary = city["voices"]["news"]
    if news is not None and "gate" in summary and summary["gate"] != news["gate"]:
        problems.append(f"cities.json: {cid} news gate does not match news/{cid}.json")
    if news is not None and city["basis"] == "pipeline" and not news["published"]:
        problems.append(f"news/{cid}.json: kept for a city whose news is not published")
    if not any(city["voices"][v]["issues_with_data"] for v in ("official", "news", "search")):
        problems.append(f"cities.json: {cid} has no voice with data")
    return problems


def validate_dir(data_dir: Path) -> list[str]:
    """Problems with a whole data folder. An empty list means it matches the contract."""
    problems: list[str] = []
    files = sorted(
        p.relative_to(data_dir).as_posix()
        for p in data_dir.rglob("*.json")
        if "schemas" not in p.relative_to(data_dir).parts
    )
    docs: dict[str, Any] = {}
    for rel in files:
        try:
            parsed = json.loads((data_dir / rel).read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            problems.append(f"{rel}: not valid JSON ({e})")
            continue
        kind = kind_of(rel)
        shape = [f"{rel}: not a file the contract knows"] if kind is None else []
        shape = shape or _schema_problems(rel, parsed, kind)
        problems += shape or validate_doc(rel, parsed)
        if not shape:
            docs[rel] = parsed  # only well-shaped files take part in the cross-checks
    for name in ("manifest.json", "cities.json", "status.json", "alignment.json", "methods.json"):
        if name not in files:
            problems.append(f"{name}: missing")
    manifest = docs.get("manifest.json")
    if manifest is not None:
        listed = set(manifest["files"])
        on_disk = set(files) - {"manifest.json"}
        for rel in sorted(on_disk - listed):
            problems.append(f"{rel}: on disk but not in manifest.json")
        for rel in sorted(listed - on_disk):
            problems.append(f"{rel}: in manifest.json but not on disk")
        for rel in sorted(listed & on_disk):
            digest = hashlib.sha256((data_dir / rel).read_bytes()).hexdigest()
            if digest != manifest["files"][rel]["sha256"]:
                problems.append(f"{rel}: content does not match the hash in manifest.json")
    if "cities.json" not in docs:
        return problems
    issues = {i["id"]: i for i in config.issues()}
    ids = [city["id"] for city in docs["cities.json"]["cities"]]
    # One row for a city: two would be two pages at one address.
    for cid in sorted({cid for cid in ids if ids.count(cid) > 1}):
        problems.append(f"cities.json: {cid} has more than one row")
    for city in docs["cities.json"]["cities"]:
        cid = city["id"]
        # A city carries the files of a voice only when that voice has data for it (1.2).
        has = {
            "news": bool(city["voices"]["news"]["issues_with_data"]),
            "search": bool(city["voices"]["search"]["issues_with_data"]),
        }
        has["validation"] = has["news"]
        # Gaps are tested for news and for search, so either voice brings the file (1.3).
        has["gaps"] = has["news"] or has["search"]
        for kind in ("news", "search", "validation", "gaps"):
            rel = f"{kind}/{cid}.json"
            if not has[kind]:
                if rel in files:
                    problems.append(f"{rel}: present, but cities.json says {cid} has no {kind}")
                continue
            if rel not in files:
                problems.append(f"{rel}: missing for a city in cities.json")
            elif rel in docs and docs[rel]["city"] != cid:
                problems.append(f"{rel}: says city {docs[rel]['city']!r}")
        for issue, spec in issues.items():
            rel = f"official/{cid}/{issue}.json"
            if "official" in spec["voices"]:
                # Study cities carry every official issue; pipeline cities carry the issues
                # that have data (and may carry a planned, still missing one).
                needed = (
                    city["basis"] == "study"
                    or issue in city["voices"]["official"]["issues_with_data"]
                )
                if rel not in files and not needed:
                    continue
                if rel not in files:
                    problems.append(f"{rel}: missing")
                elif rel not in docs:
                    continue
                elif (docs[rel]["city"], docs[rel]["issue"]) != (cid, issue):
                    problems.append(f"{rel}: city or issue does not match its path")
            elif rel in files:
                problems.append(f"{rel}: {issue} has no official voice")
        problems += _news_summary_problems(city, docs.get(f"news/{cid}.json"))
        for voice in ("news", "search"):
            doc = docs.get(f"{voice}/{cid}.json")
            if doc is None:
                continue
            want = [i for i, spec in issues.items() if voice in spec["voices"]]
            if list(doc["categories"]) != want:
                problems.append(f"{voice}/{cid}.json: categories do not match the issue list")
            summary = city["voices"][voice]
            pub = [k for k, c in doc["categories"].items() if c["published"]]
            if summary["issues_published"] != pub or summary["published"] != doc["published"]:
                problems.append(f"cities.json: {cid} {voice} summary does not match {voice} file")
    known = {c["id"] for c in docs["cities.json"]["cities"]}
    for rel, doc in docs.items():
        if isinstance(doc, dict) and "city" in doc and doc["city"] not in known:
            problems.append(f"{rel}: city {doc['city']!r} is not in cities.json")
    return problems


def write_schemas(out_dir: Path) -> list[str]:
    """Write every schema to ``<out_dir>/schemas/``. Returns the file names."""
    target = out_dir / "schemas"
    target.mkdir(parents=True, exist_ok=True)
    names = []
    for name in SCHEMAS:
        path = target / f"{name}.schema.json"
        path.write_text(json.dumps(schema(name), indent=1) + "\n", encoding="utf-8")
        names.append(path.name)
    return names
