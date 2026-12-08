"""Search config files under config/search/."""

from __future__ import annotations

from functools import cache
from pathlib import Path
from typing import Any

import yaml

from ..config import CONFIG_DIR

SEARCH_DIR = CONFIG_DIR / "search"
TERMS_DIR = SEARCH_DIR / "terms"
PIPELINE_DIR = CONFIG_DIR.parent
INPUTS_DIR = PIPELINE_DIR / "inputs" / "search"
RAW_DIR = INPUTS_DIR / "raw"
STAGED_DIR = PIPELINE_DIR / "staged" / "search"


def _yaml(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path.name} must hold a mapping")
    return data


@cache
def areas() -> dict[str, Any]:
    return _yaml(SEARCH_DIR / "areas.yml")


@cache
def pulls() -> dict[str, Any]:
    return _yaml(SEARCH_DIR / "pulls.yml")


@cache
def pack(code: str) -> dict[str, Any]:
    path = TERMS_DIR / f"{code}.yml"
    if not path.exists():
        raise KeyError(f"no term pack {code!r} in config/search/terms/")
    return _yaml(path)


def pack_codes() -> list[str]:
    return sorted(p.stem for p in TERMS_DIR.glob("*.yml"))
