"""How often a planted gap is confirmed: the family step by hand, and the stored table."""

import numpy as np

from och_pipeline import jsonio
from och_pipeline.alignment import detect, rules


def test_a_family_goes_through_false_discovery_control_as_the_build_does():
    rng = np.random.default_rng(1)
    unrelated = np.array([1.0] * 900 + [0.3] * 80 + [0.04] * 15 + [0.008] * 5)

    def share(p, pairs, planted, reps=200):
        return detect.confirmed(unrelated, np.array([p]), pairs, planted, 0.025, reps, rng)

    # Alone among 18 pairs a gap needs p at or below 0.025 / 18, which is 0.00139.
    assert share(0.0013, 18, 1)["confirmed"] == 1.0
    assert share(0.0015, 18, 1)["confirmed"] == 0.0
    # With two such gaps each needs only twice that.
    assert share(0.0015, 18, 2)["confirmed"] == 1.0
    # Alone among 1,000 it needs 0.000025.
    assert share(0.00002, 1000, 1, 40)["confirmed"] == 1.0
    assert share(0.00003, 1000, 1, 40)["confirmed"] == 0.0
    # A very small p among the unrelated pairs lowers what is asked of the planted one: with
    # one in the family, 0.0015 passes at rank two. One in a hundred unrelated pairs has it.
    lucky = np.array([1.0] * 99 + [0.0001])
    got = detect.confirmed(lucky, np.array([0.0015]), 18, 1, 0.025, 2000, rng)
    assert 0.10 < got["confirmed"] < 0.22  # 1 - 0.99 ** 17 is 0.157


def test_the_bar_check_counts_unrelated_pairs_at_or_below_each_bar():
    p = np.array([0.5] * 9995 + [0.001, 0.0001, 0.0001, 0.00002, 0.00001])
    rows = {r["pairs"]: r for r in detect.bars(p, 0.025)}
    assert set(rows) == {18, 200, 1000}
    # 0.025 / 18 is 0.00139, 0.025 / 200 is 0.000125, 0.025 / 1,000 is 0.000025.
    assert [rows[n]["at_or_below"] for n in (18, 200, 1000)] == [5, 4, 2]
    assert [rows[n]["expected"] for n in (18, 200, 1000)] == [13.89, 1.25, 0.25]
    assert rows[18]["unrelated"] == 10000


def test_a_chunk_of_pairs_is_repeatable_and_places_a_large_gap():
    job = ("M", 142, 36, 3.0, 0.5, 4, 11)
    first, again = detect._pairs(job), detect._pairs(job)
    assert first == again and len(first["p"]) == 4
    assert sum(first["placed"]) >= 3
    none = detect._pairs(("M", 142, 0, 0.0, 0.5, 4, 11))
    assert all(0 < p <= 1 for p in none["p"])
    yearly = detect._pairs(("A", 142, 36, 3.0, 0.5, 4, 11))
    assert all(0 < p <= 1 for p in yearly["p"])


def test_the_steepest_stretch_is_measured_in_the_series_own_spread():
    flat = np.zeros(84)
    assert detect.steepest(flat) is None and detect.steepest(np.ones(10)) is None
    # 24 months at 1 in 84 months: the mean of the steepest 24 is 1, and the spread of a
    # series that is 1 for a share q of its months is the square root of q (1 - q).
    x = flat.copy()
    x[30:54] = 1.0
    q = 24 / 84
    assert abs(detect.steepest(x) - 1 / (q * (1 - q)) ** 0.5) < 1e-9
    # Direction does not matter, and a stretch shorter than the window is diluted.
    assert abs(detect.steepest(-x) - detect.steepest(x)) < 1e-12
    y = flat.copy()
    y[30:42] = 1.0
    assert abs(detect.steepest(y) - 0.5 / np.std(y)) < 1e-9


def test_planted_sizes_are_steeper_than_nothing_and_real_series_can_be_read():
    rows = detect.steepness_made_up(trials=40)
    by = {(r["length"], r["size"]): r["median"] for r in rows}
    for months in map(str, detect.YEARLY_HISTORIES):
        assert by[(0, 0.0)][months] < by[(36, 2.0)][months] < by[(36, 6.0)][months]
    real = detect.steepness_real()
    assert real["series"] >= 1 and real["min"] <= real["median"] <= real["q75"] <= real["max"]
    assert len(real["steepest"]) == min(3, real["series"])
    assert real["steepest"][0]["value"] == real["max"]


def test_the_settings_are_the_committed_ones():
    g = rules.thresholds()["gaps_v2"]
    cfg = detect.settings()
    assert cfg.gap_smooth_months == g["smooth_months"] == 12
    assert (cfg.gap.min_months, cfg.gap.min_size) == (g["min_months"], g["min_size"])
    assert cfg.max_draws == g["max_draws"] and cfg.enough_exceedances == g["enough_exceedances"]


def test_the_stored_detection_table_is_current():
    stored = jsonio.read(detect.STORE)
    # A change to any threshold value means the table must be made again.
    assert stored["thresholds_values_sha256"] == rules.thresholds_values_sha256()
    assert detect.OUT.read_text(encoding="utf-8") == detect.markdown(stored)
    g = rules.thresholds()["gaps_v2"]
    assert stored["rule"]["fdr"] == g["fdr"] and stored["rule"]["max_draws"] == g["max_draws"]
    assert {c["months"] for c in stored["planted"]} == set(detect.HISTORIES)
    # Unrelated pairs are at or below each bar about as often as an exact test would give.
    # The allowance is three standard deviations of a count and three more, since the
    # counts at the small bars are near zero.
    for b in stored["bars"]:
        assert b["at_or_below"] <= b["expected"] + 3 * b["expected"] ** 0.5 + 3
    # The steepness of the made-up official series can be made again in seconds.
    assert stored["steepness"]["made_up"] == detect.steepness_made_up(stored["trials"])
