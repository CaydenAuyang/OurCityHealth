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
            # Cayden, 2026-12-12: an outlet stays only if its newsroom is confirmed inside the
            # city's metro area, so no entry is left open.
            assert d["decision"] in {"exclude", "keep"}, (city, host)
            assert d.get("why") and d.get("reason"), (city, host)


def test_no_excluded_outlet_is_in_a_kept_panel():
    panels = json.loads((INPUTS / "panels.json").read_text(encoding="utf-8"))
    for city, hosts in _excluded().items():
        assert not hosts & {o["host"] for o in panels.get(city, [])}, city


def test_saint_petersburg_has_no_us_papers_and_is_scored_only_on_its_panel():
    """Held until the rescore of 2026-12-12; now scored, and only on outlets in its panel."""
    panels = json.loads((INPUTS / "panels.json").read_text(encoding="utf-8"))
    hosts = {o["host"] for o in panels["saint-petersburg"]}
    assert not hosts & {"tbnweekly.com", "progress-index.com"}
    scores = json.loads((INPUTS / "scores.json").read_text(encoding="utf-8"))
    if "saint-petersburg" in scores:
        ids = {o["id"] for o in panels["saint-petersburg"]}
        assert set(scores["saint-petersburg"]["outlets"]) <= ids


# --- Added by the break pass (DECISIONS.md, News, 2026-12-12) --------------------------------


def _site(host: str) -> str:
    from och_pipeline.news.panels import domain  # noqa: PLC0415

    return domain(host)


def test_no_excluded_site_is_in_a_kept_panel_under_another_host():
    """The steps match a review entry by the outlet's site, so www.example.com is example.com."""
    panels = json.loads((INPUTS / "panels.json").read_text(encoding="utf-8"))
    for city, hosts in _excluded().items():
        sites = {_site(h) for h in hosts}
        assert not sites & {_site(o["host"]) for o in panels.get(city, [])}, city


def test_outlets_checked_since_follow_rule_b_like_their_neighbours():
    """Two outlets were left open with "base not confirmed". Checked on 12 December: Cities
    92.9 is WRPW, licensed to Colfax, Illinois, in the Bloomington-Normal market, the same
    town as the Pantagraph, which is excluded from Chicago; Capital.ba has its head office in
    Banja Luka, outside the Sarajevo area like the excluded Bihać broadcaster. One rule for
    every city: both come out."""
    excluded = _excluded()
    assert "cities929.com" in excluded["chicago"] and "pantagraph.com" in excluded["chicago"]
    assert "capital.ba" in excluded["sarajevo"] and "rtvusk.ba" in excluded["sarajevo"]


def test_a_body_writing_about_itself_is_out_whether_team_league_or_police():
    """Rule (a): a site that is not a news outlet comes out. A team's own site (the Cowboys',
    the Broncos') is out, and so are a police force's own releases. afl.com.au is the
    Australian Football League's own site, the same kind of site, and was kept because it is
    a league and not a single team. One rule for every city: it comes out too, and Melbourne
    is scored again without it (rescore of 2026-12-12)."""
    excluded = _excluded()
    assert "dallascowboys.com" in excluded["dallas"]
    assert "denverbroncos.com" in excluded["denver"]
    assert "police.gov.sg" in excluded["singapore"]
    assert "afl.com.au" in excluded["melbourne"]
    panels = json.loads((INPUTS / "panels.json").read_text(encoding="utf-8"))
    assert "afl.com.au" not in {_site(o["host"]) for o in panels["melbourne"]}
    scores = json.loads((INPUTS / "scores.json").read_text(encoding="utf-8"))
    if "melbourne" in scores:
        assert "afl-com-au" not in scores["melbourne"]["outlets"]
        assert set(scores["melbourne"]["outlets"]) <= {o["id"] for o in panels["melbourne"]}


def test_il_piccolo_is_recorded_as_the_namesake_it_is():
    """ilpiccolo.net is the paper of Alessandria in Piedmont, which GDELT reads as Alexandria.
    The entry called it a Trieste daily, which is another paper with the same title."""
    entry = _review()["outlets"]["alexandria"]["ilpiccolo.net"]
    assert entry["decision"] == "exclude" and entry["why"] == "namesake"
    assert "Alessandria" in entry["reason"] and "Trieste" not in entry["reason"]


def test_a_scored_city_has_a_panel_and_was_scored_on_outlets_still_in_it():
    """Scores taken after 12 December record their outlets. One taken on an outlet that has
    since left the panel is a score of other news."""
    panels = json.loads((INPUTS / "panels.json").read_text(encoding="utf-8"))
    scores = json.loads((INPUTS / "scores.json").read_text(encoding="utf-8"))
    for city, score in scores.items():
        ids = {o["id"] for o in panels.get(city, [])}
        assert ids, city
        assert set(score.get("outlets") or ()) <= ids, city


def test_every_city_listed_as_labeled_has_counts_behind_it():
    """A city whose every outlet left its panel has no counts, and the build does not list it
    as labeled. The data build stops on a labeled city with no rows."""
    import csv  # noqa: PLC0415
    import gzip  # noqa: PLC0415

    meta = json.loads((INPUTS / "meta.json").read_text(encoding="utf-8"))
    with gzip.open(INPUTS / "counts.csv.gz", "rt", encoding="utf-8", newline="") as fh:
        with_counts = {r["city"] for r in csv.DictReader(fh)}
    assert sorted(set(meta["cities_labeled"]) - with_counts) == []


def test_the_namesake_check_is_switched_on():
    """The panel step skips the check when its line is missing from the config."""
    panel = yaml.safe_load((PIPELINE / "config" / "news.yml").read_text(encoding="utf-8"))["panel"]
    assert panel["min_home_vs_foreign"] == 0.3
    assert (PIPELINE / panel["review_file"]) == REVIEW
