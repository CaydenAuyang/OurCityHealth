"""``python -m och_pipeline official keys``: does each free data key work?

One small request per key, sent with the key. Prints, for each key's name, whether it is set
and whether the source accepted it. Never prints a key, and writes nothing.
"""

from __future__ import annotations

import json
import os

from . import http


def _bls(key: str) -> tuple[bool, str]:
    body = {"seriesid": ["LNU04000000"], "startyear": "2024", "endyear": "2024"}
    r = http.get(
        "https://api.bls.gov/publicAPI/v2/timeseries/data/",
        data=json.dumps(body | {"registrationkey": key}).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        doc = json.loads(r.body)
    except ValueError:
        return False, f"HTTP {r.status}, not JSON"
    ok = doc.get("status") == "REQUEST_SUCCEEDED" and not any(
        "key" in m.lower() for m in doc.get("message") or []
    )
    return ok, doc.get("status", f"HTTP {r.status}")


def _census(key: str) -> tuple[bool, str]:
    r = http.get(
        "https://api.census.gov/data/2023/acs/acs1?get=B25064_001E&for=state:06&key=" + key
    )
    ok = r.status == 200 and r.body.lstrip().startswith(b"[")
    return ok, f"HTTP {r.status}"


def _data_gov(key: str) -> tuple[bool, str]:
    r = http.get("https://api.usa.gov/crime/fbi/cde/agency/byStateAbbr/RI?API_KEY=" + key, tries=2)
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
        print(f"{name}: {'works' if ok else 'REFUSED'} ({how})")
        bad += not ok
    return 1 if bad else 0
