"""``python -m och_pipeline official keys``: does each free data key work?

One small request per key, sent with the key. Prints, for each key's name, whether it is set
and whether the source accepted it. Never prints a key, and writes nothing.

Three answers: ``works``, ``REFUSED`` (the site answered and did not take the key) and
``NO ANSWER`` (a time-out, a busy site or a server error, which says nothing about the key).
The refresh opens an issue that says to make a new key only for the second.
"""

from __future__ import annotations

import json
import os

from . import http


def _silent(status: int) -> bool:
    """The site did not answer the request: a network error or time-out (0), a busy site
    (429) or a server error. The source check reads the same answers the same way."""
    return status == 0 or status == 429 or status >= 500


def _bls(key: str) -> tuple[bool | None, str]:
    body = {"seriesid": ["LNU04000000"], "startyear": "2024", "endyear": "2024"}
    r = http.get(
        "https://api.bls.gov/publicAPI/v2/timeseries/data/",
        data=json.dumps(body | {"registrationkey": key}).encode(),
        headers={"Content-Type": "application/json"},
    )
    if _silent(r.status):
        return None, f"HTTP {r.status}"
    try:
        doc = json.loads(r.body)
    except ValueError:
        return False, f"HTTP {r.status}, not JSON"
    if not isinstance(doc, dict):
        return False, f"HTTP {r.status}, not the BLS's format"
    said = doc.get("message")
    ok = doc.get("status") == "REQUEST_SUCCEEDED" and not any(
        "key" in str(m).lower() for m in (said if isinstance(said, list) else [said])
    )
    return ok, str(doc.get("status", f"HTTP {r.status}"))


def _census(key: str) -> tuple[bool | None, str]:
    r = http.get(
        "https://api.census.gov/data/2023/acs/acs1?get=B25064_001E&for=state:06&key=" + key
    )
    if _silent(r.status):
        return None, f"HTTP {r.status}"
    ok = r.status == 200 and r.body.lstrip().startswith(b"[")
    return ok, f"HTTP {r.status}"


def _data_gov(key: str) -> tuple[bool | None, str]:
    r = http.get("https://api.usa.gov/crime/fbi/cde/agency/byStateAbbr/RI?API_KEY=" + key, tries=2)
    if _silent(r.status):
        return None, f"HTTP {r.status}"
    ok = r.status == 200 and r.body.lstrip()[:1] in (b"[", b"{")
    return ok, f"HTTP {r.status}"


CHECKS = {"BLS_API_KEY": _bls, "CENSUS_API_KEY": _census, "DATA_GOV_API_KEY": _data_gov}


def main() -> int:
    bad = 0
    for name, test in CHECKS.items():
        # Stripped as every fetch strips it, so the check tests the key the fetch sends.
        key = os.environ.get(name, "").strip()
        if not key:
            print(f"{name}: not set")
            bad += 1
            continue
        ok, how = test(key)
        # What the site said is printed, and the refresh puts it in a run's summary: without
        # the key (the BLS's refusals repeat the one a request came with) and as plain words.
        how = http.plain(http.without_keys(how, [key]))
        word = "works" if ok else "NO ANSWER" if ok is None else "REFUSED"
        print(f"{name}: {word} ({how})")
        bad += not ok
    return 1 if bad else 0
