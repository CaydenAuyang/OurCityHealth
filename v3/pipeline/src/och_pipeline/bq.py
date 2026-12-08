"""Guarded BigQuery queries (BRIEF.md section 2, rule 4).

Every query gets a dry run first, a byte cap, and a line in a cost log. A query whose estimate
is above the money limit is refused before it runs. The pattern is ``src/bq_util.py`` and
``src/gdelt_extract.py`` in the fall 2026 study.

The client is passed in, so this module imports nothing from Google and the guard can be
tested without a network. Thread 5 supplies the real client. The data spine runs no query.

SQL against the GDELT tables must filter on ``_PARTITIONTIME``; ``run`` refuses SQL that names
a partitioned GDELT table without it.
"""

from __future__ import annotations

import csv
import datetime as dt
from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol

TIB = 1024**4
LOG_COLUMNS = [
    "when_utc",
    "label",
    "estimated_bytes",
    "byte_cap",
    "billed_bytes",
    "estimated_usd",
    "billed_usd",
]


class QueryRefused(RuntimeError):
    """The guard stopped a query before it ran."""


class Client(Protocol):
    def dry_run(self, sql: str) -> int:
        """Bytes the query would process."""

    def execute(self, sql: str, maximum_bytes_billed: int) -> tuple[Any, int]:
        """Run the query under a byte cap. Returns (result, bytes billed)."""


def usd(n_bytes: int, usd_per_tib: float) -> float:
    return round(n_bytes / TIB * usd_per_tib, 4)


def billed_so_far(log: Path) -> int:
    if not log.exists():
        return 0
    with log.open(encoding="utf-8", newline="") as fh:
        return sum(int(r["billed_bytes"] or 0) for r in csv.DictReader(fh))


def _append(log: Path, row: dict) -> None:
    new = not log.exists()
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=LOG_COLUMNS)
        if new:
            w.writeheader()
        w.writerow(row)


def run(
    client: Client,
    sql: str,
    label: str,
    *,
    log: Path,
    usd_per_tib: float,
    max_usd_per_query: float,
    max_usd_total: float,
    dry_only: bool = False,
    max_bytes: int | None = None,
    now: Callable[[], dt.datetime] = lambda: dt.datetime.now(dt.UTC),
) -> tuple[Any, int]:
    """Dry run, check the limits, run under a cap of 1.2 times the estimate (or
    ``max_bytes`` if lower), and log.

    Returns (result, estimated bytes). result is None for a dry run.
    """
    if "gkg_partitioned" in sql and "_PARTITIONTIME" not in sql:
        raise QueryRefused(
            f"{label}: a query on a partitioned GDELT table must filter on _PARTITIONTIME"
        )
    est = int(client.dry_run(sql))
    est_usd = usd(est, usd_per_tib)
    stamp = now().strftime("%Y-%m-%dT%H:%M:%SZ")
    base = {"when_utc": stamp, "estimated_bytes": est, "estimated_usd": est_usd}
    if dry_only:
        _append(
            log, {**base, "label": f"{label} (dry run only)", "billed_bytes": 0, "billed_usd": 0}
        )
        return None, est
    if est_usd > max_usd_per_query:
        _append(log, {**base, "label": f"{label} (refused)", "billed_bytes": 0, "billed_usd": 0})
        raise QueryRefused(
            f"{label}: estimated ${est_usd:.2f} is above the limit of ${max_usd_per_query:.2f}"
        )
    spent = usd(billed_so_far(log), usd_per_tib)
    if spent + est_usd > max_usd_total:
        _append(log, {**base, "label": f"{label} (refused)", "billed_bytes": 0, "billed_usd": 0})
        raise QueryRefused(
            f"{label}: ${spent:.2f} already billed; "
            f"${est_usd:.2f} more would pass ${max_usd_total:.2f}"
        )
    if max_bytes is not None and est > max_bytes:
        _append(log, {**base, "label": f"{label} (refused)", "billed_bytes": 0, "billed_usd": 0})
        raise QueryRefused(f"{label}: estimated {est} bytes is above the cap of {max_bytes}")
    cap = max(int(est * 1.2), 10 * 1024**2)
    if max_bytes is not None:
        cap = min(cap, int(max_bytes))
    result, billed = client.execute(sql, cap)
    _append(
        log,
        {
            **base,
            "label": label,
            "byte_cap": cap,
            "billed_bytes": int(billed),
            "billed_usd": usd(int(billed), usd_per_tib),
        },
    )
    return result, est
