"""The one place official adapters reach the network.

Plain ``urllib`` with retries and a descriptive User-Agent. No credentials are read here:
every source the adapters use is open without a key. Callers that add one (the fetch and the
source check, for the three free US keys) pass what they record through ``without_keys``.
"""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

USER_AGENT = (
    "OurCityHealth-v3 official data pipeline "
    "(free and non-commercial; +https://github.com/CaydenAuyang/OurCityHealth)"
)


def without_keys(text: str, keys: list[str]) -> str:
    """`text` with every key in `keys` taken out, however it was written: as stored, without
    the white space around it, as JSON or Python show a string (a line break as backslash-n),
    or as it stands in an address. For whoever writes down an error or part of an answer
    after sending a key: those records are committed to a public repository."""
    for key in keys:
        forms = {key, key.strip()}
        forms |= {json.dumps(f)[1:-1] for f in list(forms)} | {repr(f)[1:-1] for f in list(forms)}
        forms |= {urllib.parse.quote(f, safe="") for f in list(forms)}
        forms |= {urllib.parse.quote_plus(f) for f in list(forms)}
        for form in sorted((f for f in forms if f.strip()), key=len, reverse=True):
            text = text.replace(form, "***")
    return text


def plain(text: str, limit: int = 60) -> str:
    """Words that came back from a site, made fit to stand in a line that is shown as
    markdown (a run's summary: its record, its issue, a cell of the pull request's table).
    One line of letters, digits, spaces, underscores and commas, cut at `limit`: no table
    cell, picture, mention or markup of the site's comes through, and nothing with a dot, a
    slash or a hyphen in it that the page could turn into a link or a reference."""
    return re.sub(r"[^A-Za-z0-9 _,]+", " ", text).strip()[:limit].strip()


@dataclass
class Response:
    url: str
    status: int
    content_type: str
    body: bytes
    elapsed_s: float
    error: str | None = None


def get(
    url: str,
    *,
    tries: int = 4,
    timeout: float = 60,
    data: bytes | None = None,
    headers: dict | None = None,
) -> Response:
    """GET (or POST when ``data`` is given). Retries network errors and 429/5xx with backoff."""
    hdrs = {"User-Agent": USER_AGENT, "Accept": "*/*", **(headers or {})}
    last: Response | None = None
    for attempt in range(tries):
        t0 = time.monotonic()
        try:
            req = urllib.request.Request(url, data=data, headers=hdrs)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = r.read()
                return Response(
                    url, r.status, r.headers.get("Content-Type", ""), body, time.monotonic() - t0
                )
        except urllib.error.HTTPError as e:
            body = e.read() if hasattr(e, "read") else b""
            last = Response(
                url,
                e.code,
                e.headers.get("Content-Type", "") if e.headers else "",
                body,
                time.monotonic() - t0,
                f"HTTP {e.code}",
            )
            if e.code not in (429, 500, 502, 503, 504):
                return last
        except Exception as e:  # network errors: DNS, reset, timeout
            last = Response(url, 0, "", b"", time.monotonic() - t0, f"{type(e).__name__}: {e}")
        time.sleep(2 ** (attempt + 1))
    assert last is not None
    return last
