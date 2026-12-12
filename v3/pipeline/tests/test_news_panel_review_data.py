"""The committed news results follow the panel review (config/news_panel_review.yml): no
excluded outlet is in a kept panel, and a city whose panel lost an outlet after it was scored
has no score until it is scored again. Reads the committed files; no network."""

from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

PIPELINE = Path(__file__).resolve().parents[1]
INPUTS = PIPELINE / "inputs" / "news"
REVIEW = PIPELINE / "config" / "news_panel_review.yml"


def _review() -> dict:
    return yaml.safe_load(REVIEW.read_text(encoding="utf-8"))


def _excluded() -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for city, outs in (_review().get("outlets") or {}).items():
        for host, d in outs.items():
            if d["decision"] == "exclude":
                out.setdefault(city, set()).add(host)
    return out


def test_review_entries_are_complete():
    for city, outs in (_review().get("outlets") or {}).items():
        assert re.fullmatch(r"[a-z0-9-]+", city), city
        for host, d in outs.items():
            assert d["decision"] in {"exclude", "keep", "open"}, (city, host)
            assert d.get("why") and d.get("reason"), (city, host)


def test_no_excluded_outlet_is_in_a_kept_panel():
    panels = json.loads((INPUTS / "panels.json").read_text(encoding="utf-8"))
    for city, hosts in _excluded().items():
        assert not hosts & {o["host"] for o in panels.get(city, [])}, city


def test_saint_petersburg_has_no_us_papers_and_waits_for_a_rescore():
    panels = json.loads((INPUTS / "panels.json").read_text(encoding="utf-8"))
    hosts = {o["host"] for o in panels["saint-petersburg"]}
    assert not hosts & {"tbnweekly.com", "progress-index.com"}
    scores = json.loads((INPUTS / "scores.json").read_text(encoding="utf-8"))
    assert "saint-petersburg" not in scores
