"""Other countries: Eurostat city statistics (Urban Audit), annual, by city."""

from __future__ import annotations

import json
from functools import cache

from ... import config
from .. import snapshot
from ..context import Ctx

ID = "eurostat"
NAME = "Eurostat city statistics"


@cache
def cfg() -> dict:
    return config.load("official/eurostat")


def url(dataset: str) -> str:
    return f"{cfg()['api']}/{dataset}?format=JSON&lang=EN"


def fetch() -> int:
    fails = 0
    for ds in cfg()["datasets"]:
        fails += not snapshot.fetch(ID, f"{ds}.json", url(ds), timeout=300)
    return fails


@cache
def dataset(ds: str) -> dict:
    return json.loads(snapshot.read(ID, f"{ds}.json"))


def build(ctx: Ctx) -> dict:
    """Filled in once the first download has been read."""
    return {"cities": {}, "areas": {}}


def check_targets(docs: dict[str, dict]) -> list[dict]:
    return []


def extract(kind: str, body: bytes, target: dict) -> float | None:
    return None
