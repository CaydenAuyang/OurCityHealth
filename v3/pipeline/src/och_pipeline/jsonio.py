"""Write data files the same way every time.

Keys keep the order the pipeline gives them. A list of plain values sits on one line, and so
does a dict of plain values inside a list, so a monthly series is one row of numbers and a
table reads as a table. NaN and infinity are refused: a missing value is ``null``.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any


def _plain(v: Any) -> bool:
    return v is None or isinstance(v, str | int | float | bool)


def _scalar(v: Any) -> str:
    if isinstance(v, float) and not math.isfinite(v):
        raise ValueError("NaN and infinity are not allowed in data files; use null")
    return json.dumps(v, ensure_ascii=False, allow_nan=False)


def _inline(v: Any) -> str:
    if isinstance(v, dict):
        return "{" + ", ".join(f"{json.dumps(str(k))}: {_inline(x)}" for k, x in v.items()) + "}"
    if isinstance(v, list | tuple):
        return "[" + ", ".join(_inline(x) for x in v) + "]"
    return _scalar(v)


def _flat(v: Any) -> bool:
    """True for a dict or list that holds only plain values (or short lists of them)."""
    items = v.values() if isinstance(v, dict) else v
    return all(_plain(x) or (isinstance(x, list) and all(_plain(y) for y in x)) for x in items)


def _dump(v: Any, depth: int, in_list: bool) -> str:
    pad = " " * (depth + 1)
    end = " " * depth
    if isinstance(v, dict):
        if not v:
            return "{}"
        if in_list and _flat(v):
            return _inline(v)
        body = ",\n".join(
            f"{pad}{json.dumps(str(k), ensure_ascii=False)}: {_dump(x, depth + 1, False)}"
            for k, x in v.items()
        )
        return "{\n" + body + "\n" + end + "}"
    if isinstance(v, list | tuple):
        if not v:
            return "[]"
        if all(_plain(x) for x in v):
            return _inline(v)
        body = ",\n".join(f"{pad}{_dump(x, depth + 1, True)}" for x in v)
        return "[\n" + body + "\n" + end + "]"
    return _scalar(v)


def dumps(obj: Any) -> str:
    """Serialize to the canonical text of a data file (ends with a newline)."""
    text = _dump(obj, 0, False) + "\n"
    json.loads(text)  # the canonical text must itself be valid JSON
    return text


def write(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dumps(obj), encoding="utf-8")


def read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def num(x: float | None, digits: int = 6) -> float | None:
    """A computed figure rounded for storage. Missing or not-a-number becomes None."""
    if x is None or isinstance(x, float) and not math.isfinite(x):
        return None
    return round(float(x), digits)


def resolve(doc: Any, pointer: str) -> Any:
    """Follow an RFC 6901 JSON pointer such as ``/categories/safety/share/12``."""
    if pointer in ("", "/"):
        return doc
    if not pointer.startswith("/"):
        raise KeyError(f"a JSON pointer starts with '/': {pointer!r}")
    cur = doc
    for raw in pointer[1:].split("/"):
        key = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(cur, list):
            cur = cur[int(key)]
        elif isinstance(cur, dict):
            cur = cur[key]
        else:
            raise KeyError(f"{pointer!r} goes past a plain value at {key!r}")
    return cur
