"""The fall 2026 study, "Measuring What Matters", as an input to v3.

``load`` reads the study's published files (copied unchanged into ``inputs/study/``).
``pairs`` rebuilds its matched yearly changes. ``reproduce`` recomputes its published results
so tests can compare them with ``results.json``.
"""

CITIES = ["hk", "nyc", "london"]
CITY_NAMES = {"hk": "Hong Kong", "nyc": "New York City", "london": "London"}
# The eight categories the study compared with official data, in its order.
COMPARED = [
    "safety",
    "economy",
    "housing",
    "transport",
    "environment",
    "health",
    "education",
    "cost_of_living",
]
SIGNAL_ONLY = ["governance", "culture", "technology", "community"]
CATEGORIES = COMPARED + SIGNAL_ONLY
LABELS = CATEGORIES + ["not_civic"]
