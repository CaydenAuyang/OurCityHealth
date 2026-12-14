"""One spending line shared by every machine that runs a paid step (Cayden, 2026-12-13 5:51 PM
ET: the cap must see spend across both machines).

The line is one small JSON object in the private bucket (``<prefix>/spend/<line>.json``),
changed only by compare-and-swap: a write names the version it read and fails if anyone wrote
since, and the writer reads again and retries. No two machines can both take the last dollar.

A run does not write the object for every request (the store allows about one write per
second per object). It takes a lease: a block of the line's dollars that only it may spend.
It books each request against its lease locally, takes a larger lease when the block runs
low, and when it ends writes what it actually spent, which returns the rest of the block.

    committed = sum over leases of (spent if the lease is closed, else its whole block)

A new block is granted only while committed + block <= cap. A lease left open by a run that
died counts at its whole block, and the next run on the same folder closes it at that block
(or at its folder journal's figure if that is more; ``run_panel.close_dead_leases``). A run
never spends past its block without a grow the line granted, so the line only ever errs high.

The line sits under ``<prefix>/spend/`` in the bucket, beside the work files ``news sync``
carries; the sync never reads or writes that folder (``store.LINES``).

The object is read from the bucket, so everything in it is checked before it is used; an
object that does not have the expected shape stops the run before anything is sent.
"""

from __future__ import annotations

import json
import math
import re
import time
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

LINE_NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,62}")
# Compare-and-swap tries before a run gives up (another machine writing at the same moment).
TRIES = 12


class LineError(SystemExit):
    """The line cannot be used: a run stops before sending anything more."""


class Store(Protocol):
    def read(self) -> tuple[dict | None, int]:
        """The object and its version (0 when there is none)."""

    def write(self, doc: dict, version: int) -> bool:
        """Write ``doc`` if the object is still at ``version`` (0: only if there is none).
        False when someone wrote since."""


class BucketStore:
    """The line as an object in the private bucket (news.yml ``store``)."""

    def __init__(self, bucket, name: str):
        self.blob_name = name
        self.bucket = bucket

    def read(self) -> tuple[dict | None, int]:
        blob = self.bucket.get_blob(self.blob_name)
        if blob is None:
            return None, 0
        try:
            doc = json.loads(blob.download_as_text())
        except ValueError:
            raise LineError(f"spending line {self.blob_name} is not JSON. Nothing sent.") from None
        return doc, int(blob.generation or 0)

    def write(self, doc: dict, version: int) -> bool:
        blob = self.bucket.blob(self.blob_name)
        try:
            blob.upload_from_string(
                json.dumps(doc, indent=1, sort_keys=True),
                content_type="application/json",
                if_generation_match=version,
            )
        except Exception as e:  # noqa: BLE001
            if getattr(e, "code", None) == 412:  # someone wrote since this run read it
                return False
            raise
        return True


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def up6(usd: float) -> float:
    """Dollars rounded UP to the line's six decimals, so what the line records is never a
    fraction less than what a run may spend or has spent (round() can lower it by 5e-7)."""
    return math.ceil(round(float(usd) * 1e6, 3)) / 1e6


def _usd(v, what: str) -> float:
    if isinstance(v, bool) or not isinstance(v, int | float) or not math.isfinite(v) or v < 0:
        raise LineError(f"spending line: {what} is not an amount ({v!r}). Nothing sent.")
    return float(v)


def check(doc: object, line: str) -> dict:
    """The line's object, checked: its name, a cap over 0, and leases each with an id, a
    folder, a block of dollars and, once closed, what was spent."""
    if not isinstance(doc, dict) or doc.get("line") != line:
        raise LineError(f"spending line {line}: the object is not this line's. Nothing sent.")
    cap = _usd(doc.get("cap_usd"), "the cap")
    if cap <= 0:
        raise LineError(f"spending line {line}: the cap is not over 0. Nothing sent.")
    leases = doc.get("leases")
    if not isinstance(leases, list):
        raise LineError(f"spending line {line}: no list of leases. Nothing sent.")
    ids = set()
    for lease in leases:
        if not isinstance(lease, dict) or not isinstance(lease.get("id"), str):
            raise LineError(f"spending line {line}: a lease has no id. Nothing sent.")
        if lease["id"] in ids:
            raise LineError(f"spending line {line}: lease {lease['id']} twice. Nothing sent.")
        ids.add(lease["id"])
        if not isinstance(lease.get("folder"), str):
            raise LineError(f"spending line {line}: a lease has no folder. Nothing sent.")
        _usd(lease.get("usd"), "a lease's block")
        if lease.get("spent") is not None:
            _usd(lease["spent"], "a lease's spend")
    return doc


def committed(doc: dict) -> float:
    """Dollars no run may take again: what closed leases spent, and every open lease's whole
    block."""
    return sum(
        float(lease["spent"]) if lease.get("spent") is not None else float(lease["usd"])
        for lease in doc["leases"]
    )


class SharedLine:
    """A run's view of one shared line. ``folder`` names the work folder the run uses (one
    per machine; ``folder_id``)."""

    def __init__(
        self,
        store: Store,
        line: str,
        cap_usd: float,
        folder: str,
        *,
        sleep: Callable[[float], None] = time.sleep,
        now: Callable[[], str] = _now,
    ):
        if not LINE_NAME.fullmatch(line or ""):
            raise LineError(
                f"--line {line!r}: use lower-case letters, digits and '-' (up to 63). Nothing sent."
            )
        if not math.isfinite(cap_usd) or cap_usd <= 0:
            raise LineError("the line's cap must be a positive number of dollars. Nothing sent.")
        self.store, self.line, self.cap, self.folder = store, line, float(cap_usd), folder
        self.sleep, self.now = sleep, now

    def _change(self, fn):
        """Read, apply ``fn`` (doc, exists -> (doc to write or None, result)), and write if
        the object is unchanged since the read; read again and retry otherwise."""
        for attempt in range(TRIES):
            doc, version = self.store.read()
            exists = doc is not None
            if not exists:
                doc = {"line": self.line, "cap_usd": self.cap, "created": self.now(), "leases": []}
            doc = check(doc, self.line)
            if abs(float(doc["cap_usd"]) - self.cap) > 1e-9:
                raise LineError(
                    f"spending line {self.line} was opened at ${float(doc['cap_usd']):.2f}; this "
                    f"run says ${self.cap:.2f}. Every machine on a line passes the same "
                    "approved amount; a new amount needs a new line name. Nothing sent."
                )
            new, result = fn(doc, exists)
            if new is None or self.store.write(new, version):
                return result
            self.sleep(min(5.0, 0.2 * 2**attempt))
        raise LineError(
            f"spending line {self.line}: another machine kept writing it; tried {TRIES} times. "
            "Nothing more sent."
        )

    def state(self) -> dict:
        """The line as it stands. The first run on a line writes it, so its cap is fixed
        before anything is spent."""
        doc = self._change(lambda d, exists: (None if exists else d, d))
        return {"cap_usd": self.cap, "committed_usd": committed(doc), "leases": doc["leases"]}

    def grow(self, lease_id: str, usd: float) -> bool:
        """Add ``usd`` to this run's block if the line has room for it. False when it has not:
        nothing is changed then.

        The block is recorded rounded up to six decimals, so the line never holds less than
        the run may spend. Each call marks the lease with its own id (``op``): the storage
        library retries a write whose reply was lost, and the retry then fails its
        precondition because the first try landed; reading the mark back, the call sees its
        change is already there and does not add the block a second time."""
        usd = float(usd)
        if not math.isfinite(usd) or usd <= 0:
            raise ValueError("a block is a positive number of dollars")
        usd = up6(usd)
        op = uuid.uuid4().hex

        def fn(doc, _exists):
            leases = [dict(x) for x in doc["leases"]]
            mine = next((x for x in leases if x["id"] == lease_id), None)
            if mine is not None and mine.get("op") == op:
                return None, True  # this call's write landed; its reply was lost
            if committed(doc) + usd > self.cap + 1e-12:
                return None, False
            if mine is None:
                leases.append(
                    {
                        "id": lease_id,
                        "folder": self.folder,
                        "usd": usd,
                        "spent": None,
                        "opened": self.now(),
                        "op": op,
                    }
                )
            elif mine.get("spent") is not None:
                raise LineError(f"lease {lease_id} is already closed. Nothing more sent.")
            else:
                mine["usd"] = up6(float(mine["usd"]) + usd)
                mine["op"] = op
            return {**doc, "leases": leases}, True

        return self._change(fn)

    def close(self, lease_id: str, spent_usd: float) -> None:
        """Write what the lease spent; the rest of its block goes back to the line. A lease
        never spends more than its block (each request is booked within it first), so a
        larger number is an error in the caller, and is written as it is all the same:
        the line must not lose spend."""
        spent = up6(_usd(spent_usd, "the spend to close with"))

        def fn(doc, _exists):
            leases = [dict(x) for x in doc["leases"]]
            mine = next((x for x in leases if x["id"] == lease_id), None)
            if mine is None:
                if spent == 0:
                    return None, None  # never took a block
                raise LineError(f"lease {lease_id} is not on line {self.line}")
            if mine.get("spent") is not None:
                return None, None  # closed already
            mine["spent"] = spent
            mine["closed"] = self.now()
            return {**doc, "leases": leases}, None

        self._change(fn)

    def open_leases(self) -> list[str]:
        """This folder's leases that were never closed: runs on this folder that died."""
        doc = self._change(lambda d, _exists: (None, d))
        return [
            x["id"] for x in doc["leases"] if x["folder"] == self.folder and x.get("spent") is None
        ]


def folder_id(folder: Path) -> str:
    """This work folder's id on spending lines, kept in a hidden file so ``news sync`` never
    copies it to another machine (two folders must never share one)."""
    p = folder / ".folder_id"
    if p.exists():
        v = p.read_text("utf-8").strip()
        if re.fullmatch(r"[0-9a-f]{32}", v):
            return v
    folder.mkdir(parents=True, exist_ok=True)
    v = uuid.uuid4().hex
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(v + "\n", "utf-8")
    tmp.replace(p)
    return v


def bucket_store(line: str) -> BucketStore:
    """The line's object in the private bucket (news.yml ``store``)."""
    from .. import config  # noqa: PLC0415
    from .store import _bucket  # noqa: PLC0415

    if not LINE_NAME.fullmatch(line or ""):
        raise LineError(f"--line {line!r} is not a line name. Nothing sent.")
    st = config.load("news")["store"]
    try:
        b = _bucket(str(st["bucket"]))
    except ImportError:
        raise LineError(
            "the spending line lives in the private bucket and google-cloud-storage is not "
            "installed (pip install -e '.[pull]'). Nothing sent."
        ) from None
    return BucketStore(b, f"{str(st['prefix']).strip('/')}/spend/{line}.json")
