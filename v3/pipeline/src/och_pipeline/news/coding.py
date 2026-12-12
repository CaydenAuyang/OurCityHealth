"""Labeling items with a language model: batched, resumable, cost-capped.

Used for both jobs that call a model:

* the **labeler** reads each sampled item's headline words (from its web address) and GDELT's
  theme tags, and gives one category and one tone;
* each **validation coder** reads the real headline and opening lines of a sampled article,
  blind to every other label, and gives a category, a tone and whether the article is about
  the city.

The labels are the fall 2026 study's revised codebook: the nine v3 issues plus culture,
technology and community (dropped from the site, kept as labels so the denominator matches
the study and the fresh pull can be bridged to it) and not_civic. A model gives labels only;
every number is counted from them by code.
"""

from __future__ import annotations

import concurrent.futures as cf
import json
import re
import threading
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path

from .models import (
    MAX_WAIT_S,
    Client,
    DailyLimit,
    ModelError,
    OutOfCredit,
    RateLimited,
    Refused,
)

LABELS = [
    "safety",
    "economy",
    "housing",
    "transport",
    "environment",
    "health",
    "education",
    "cost_of_living",
    "governance",
    "culture",
    "technology",
    "community",
    "not_civic",
]
TONES = ["negative", "neutral", "positive"]
ABOUT = ["yes", "no", "unclear"]
MAX_THEMES = 30


class BudgetReached(RuntimeError):
    pass


# -- item text --------------------------------------------------------------------------------
def fmt_label_item(n: int, it: Mapping) -> str:
    themes = [t for t in str(it.get("themes") or "").split(";") if t][:MAX_THEMES]
    return (
        f"[{n}] city: {it['city_name']} | outlet: {it['outlet_name']} | "
        f"headline: {it.get('headline') or ''} | themes: {'; '.join(themes)}"
    )


def fmt_validate_item(n: int, it: Mapping) -> str:
    return (
        f"[{n}] city: {it['city_name']} | outlet: {it['outlet_name']} | "
        f"headline: {it.get('page_title') or ''} | summary: {it.get('summary') or ''} | "
        f"opening: {it.get('opening') or ''}"
    )


# -- reply parsing ----------------------------------------------------------------------------
_LINE = re.compile(r"^\s*\d+\s*:[^:\n]+:[^:\n]+(?::[^:\n]+)?\s*$")


def parse_array(text: str) -> list:
    """The reply's JSON array of "n:label:tone" strings. A reply that gives the same
    entries one per line without the array (the labeler does this on some requests) is
    read line by line."""
    try:
        return _parse_array(text)
    except RecursionError:
        # Thousands of nested brackets: not a label array, and not a reason to end the run.
        raise ValueError(f"no JSON array in reply: {text[:80]!r}") from None


def _parse_array(text: str) -> list:
    a, b = text.find("["), text.rfind("]")
    if a >= 0 and b > a:
        try:
            arr = json.loads(text[a : b + 1])
            if isinstance(arr, list):
                return arr
        except ValueError:
            pass
        # A stray "[" before the real array (some replies carry one): take the first
        # bracket that opens a JSON list of strings.
        dec = json.JSONDecoder()
        for m in re.finditer(r"\[", text):
            try:
                arr, _ = dec.raw_decode(text, m.start())
            except ValueError:
                continue
            if isinstance(arr, list) and arr and all(isinstance(x, str) for x in arr):
                return arr
        # Junk between "[" and the first quoted item (e.g. '[ج\n  "1:...'): drop it and read
        # the rest. The caller still checks the item numbers against the batch.
        q = text.find('"', a)
        if q > a:
            try:
                arr = json.loads("[" + text[q : b + 1])
            except ValueError:
                arr = None
            if isinstance(arr, list) and arr and all(isinstance(x, str) for x in arr):
                return arr
    lines = [x.strip() for x in text.splitlines() if _LINE.match(x)]
    if lines:
        return lines
    raise ValueError(f"no JSON array in reply: {text[:80]!r}")


def parse_label(s: str) -> tuple[int, dict]:
    n, cat, tone = (x.strip() for x in str(s).split(":"))
    if cat not in LABELS or tone not in TONES:
        raise ValueError(s)
    return int(n), {"category": cat, "tone": tone}


def parse_validate(s: str) -> tuple[int, dict]:
    n, cat, tone, about = (x.strip() for x in str(s).split(":"))
    if cat not in LABELS or tone not in TONES or about not in ABOUT:
        raise ValueError(s)
    return int(n), {"category": cat, "tone": tone, "about_city": about}


# -- the run ----------------------------------------------------------------------------------
def drop_half_line(out: Path) -> bool:
    """A run killed while writing can leave half a line at the end of ``out``. Cut it off, so
    the file reads again and the next line is not glued to it. True when something was cut."""
    if not out.exists() or out.stat().st_size == 0:
        return False
    with out.open("r+b") as fh:
        pos = fh.seek(0, 2)
        fh.seek(pos - 1)
        if fh.read(1) == b"\n":
            return False
        while pos > 0:  # back to the last line end, a block at a time
            step = min(65536, pos)
            fh.seek(pos - step)
            cut = fh.read(step).rfind(b"\n")
            if cut >= 0:
                fh.truncate(pos - step + cut + 1)
                return True
            pos -= step
        fh.truncate(0)
    return True


def done_ids(out: Path) -> set[str]:
    if not out.exists():
        return set()
    with out.open(encoding="utf-8") as fh:
        return {json.loads(line)["item_id"] for line in fh if line.strip()}


def run(
    client: Client,
    items: Sequence[Mapping],
    *,
    system: str,
    fmt: Callable[[int, Mapping], str],
    parse: Callable[[str], tuple[int, dict]],
    out: Path,
    batch: int,
    max_usd: float,
    tag: Mapping[str, str],
    workers: int = 8,
    max_attempts: int = 6,
    log: Callable[[str], None] = print,
) -> dict:
    """Label every item not already in ``out``. Returns a summary.

    Each output line: item_id, the parsed fields, model_version as the API reported it, and
    ``tag`` (role, prompt version). A batch that comes back with fewer than 90% of its items
    is retried, then split, so one bad item cannot block the rest. The run stops before the
    model's cost passes ``max_usd``.
    """
    if drop_half_line(out):
        log(f"{out.name}: dropped a half-written last line; that item is coded again")
    have = done_ids(out)
    todo = [it for it in items if it["item_id"] not in have]
    out.parent.mkdir(parents=True, exist_ok=True)
    lock = threading.Lock()
    stats = {"labeled": 0, "failed": 0, "batches": 0}
    stop = threading.Event()
    budget = threading.Event()  # the stop was the cost cap, not a limit or a refusal

    def write(rows: Iterable[dict]) -> None:
        with lock, out.open("a", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")

    def one(rows: Sequence[Mapping], attempt: int = 0) -> None:
        if stop.is_set():
            return
        if client.cost_usd() >= max_usd:
            budget.set()
            stop.set()
            return
        text = "ITEMS\n" + "\n".join(fmt(i + 1, r) for i, r in enumerate(rows))
        try:
            reply = client.complete(system, text)
            got: dict[int, dict] = {}
            for s in parse_array(reply.text):
                try:
                    n, fields = parse(s)
                except (ValueError, TypeError):
                    continue
                if 1 <= n <= len(rows) and n not in got:
                    got[n] = fields
        except OutOfCredit as e:
            # No balance left: stop the whole run and say so, instead of retrying quietly.
            if not stop.is_set():
                log(f"stopped: out of credit ({str(e)[:120]})")
            stats["stopped"] = "out of credit"
            stop.set()
            return
        except Refused as e:
            # A wrong key or model name fails every batch the same way: one request is enough.
            if not stop.is_set():
                log(f"stopped: request refused ({str(e)[:120]})")
            stats["stopped"] = "request refused"
            stop.set()
            return
        except DailyLimit as e:
            # A per-day quota: nothing more can be coded until it resets. End the run.
            if not stop.is_set():
                log(f"stopped: daily limit ({str(e)[:120]})")
            stats["stopped"] = "daily limit"
            stats["retry_after_s"] = round(e.retry_after)
            stop.set()
            return
        except RateLimited as e:
            # Back off longer on each retry (overloads can last minutes), never more than
            # MAX_WAIT_S at a time, and not at all once there is no try left to wait for.
            if attempt + 1 < max_attempts:
                client.sleep(min(e.retry_after * (2 ** min(attempt, 4)), MAX_WAIT_S) + 1)
                one(rows, attempt + 1)
            else:
                with lock:
                    stats["failed"] += len(rows)
            return
        except (ModelError, ValueError) as e:
            got = {}
            reply = None
            log(f"batch of {len(rows)} failed: {str(e)[:120]}")
        if reply is not None and len(got) >= 0.9 * len(rows):
            write(
                {
                    "item_id": rows[i - 1]["item_id"],
                    **f,
                    "model_version": reply.model_version,
                    **tag,
                }
                for i, f in sorted(got.items())
            )
            missing = [rows[i] for i in range(len(rows)) if i + 1 not in got]
            with lock:
                stats["labeled"] += len(got)
                stats["batches"] += 1
            if missing:
                for r in missing:
                    one([r], max_attempts - 1)
            return
        if attempt + 1 < max_attempts:
            one(rows, attempt + 1)
        elif len(rows) > 1:
            mid = len(rows) // 2
            one(rows[:mid], 0)
            one(rows[mid:], 0)
        else:
            with lock:
                stats["failed"] += 1

    batches = [todo[i : i + batch] for i in range(0, len(todo), batch)]
    with cf.ThreadPoolExecutor(max_workers=workers) as ex:
        list(ex.map(one, batches))
    stats.update(
        {
            "skipped_already_done": len(have),
            "requests": client.usage["requests"],
            "input_tokens": client.usage["input_tokens"],
            "output_tokens": client.usage["output_tokens"],
            "cost_usd": client.cost_usd(),
            "stopped_at_budget": budget.is_set(),
        }
    )
    return stats
