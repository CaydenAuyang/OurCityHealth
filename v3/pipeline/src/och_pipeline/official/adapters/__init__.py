"""Official data adapters. Each module has ``ID``, ``fetch()`` and ``build(ctx)``, and most have
``check_requests(...)`` for the source check.

Order follows the brief: global baseline, United States, United Kingdom, then others.
"""

from __future__ import annotations

import importlib

ORDER = ["worldbank", "us", "uk", "eurostat"]


def load(name: str):
    return importlib.import_module(f"{__name__}.{name}")


def all_adapters():
    return [load(n) for n in ORDER]
