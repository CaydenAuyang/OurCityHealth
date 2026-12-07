"""Load pipeline configuration from v3/pipeline/config/."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"


def load(name: str) -> dict[str, Any]:
    """Read config/<name>.yml and return it as a dict."""
    with (CONFIG_DIR / f"{name}.yml").open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"{name}.yml must hold a mapping")
    return data


def issues() -> list[dict[str, Any]]:
    """The issue list, in display order."""
    return list(load("issues")["issues"])
