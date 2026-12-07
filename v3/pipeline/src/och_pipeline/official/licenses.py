"""License records for official sources (``config/official/licenses.yml``)."""

from __future__ import annotations

from functools import cache

import yaml

from ..config import CONFIG_DIR

REPUBLISHABLE = ("open", "non_commercial")


@cache
def registry() -> dict[str, dict]:
    path = CONFIG_DIR / "official" / "licenses.yml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))["licenses"]


def block(license_id: str | None) -> tuple[dict | None, str | None]:
    """The contract's ``source.license`` object and the attribution line for a license id."""
    if license_id is None:
        return None, None
    lic = registry()[license_id]
    return (
        {
            "name": lic["name"],
            "url": lic["url"],
            "reuse": lic["reuse"],
            "conditions": lic.get("conditions"),
            "checked": str(lic["checked"]),
        },
        lic.get("attribution"),
    )


def allows_republishing(license_obj: dict | None) -> bool:
    """The official gate's license check: a recorded license that lets a free, non-commercial
    site show the figures."""
    return license_obj is not None and license_obj.get("reuse") in REPUBLISHABLE
