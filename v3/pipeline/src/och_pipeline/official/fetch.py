"""``python -m och_pipeline official fetch``: download every adapter's sources."""

from __future__ import annotations

from .adapters import ORDER, load


def main(only: list[str] | None = None) -> int:
    total = 0
    for name in ORDER:
        if only and name not in only:
            continue
        mod = load(name)
        print(f"{name}: fetching")
        fails = mod.fetch()
        print(f"{name}: {fails} failed download(s)")
        total += fails
    return 0  # failures are recorded in each SNAPSHOTS.json; the build reports what is missing
