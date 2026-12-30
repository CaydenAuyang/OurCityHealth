"""Raw downloads, stored unchanged so that a build never needs the network.

Each adapter has a folder ``inputs/official/{adapter}/``. Every file is gzip-compressed on disk
(``{key}.gz``) and listed in ``SNAPSHOTS.json`` with its URL, when it was retrieved, the HTTP
status, and the SHA-256 and size of the bytes as the source sent them.
"""

from __future__ import annotations

import datetime as dt
import gzip
import hashlib
import json
import urllib.parse
from functools import cache
from pathlib import Path

from . import http

INPUTS = Path(__file__).resolve().parents[3] / "inputs" / "official"


def folder(adapter: str) -> Path:
    return INPUTS / adapter


def _index_path(adapter: str) -> Path:
    return folder(adapter) / "SNAPSHOTS.json"


def index(adapter: str) -> dict[str, dict]:
    path = _index_path(adapter)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def _write_index(adapter: str, idx: dict) -> None:
    path = _index_path(adapter)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(dict(sorted(idx.items())), indent=1, ensure_ascii=False) + "\n"
    path.write_text(text, encoding="utf-8")


def now_utc() -> str:
    return dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _without(text: str, *sent: dict[str, str] | None) -> str:
    """``text`` with every key that was sent taken out, as sent and percent-encoded."""
    for keys in sent:
        for v in (keys or {}).values():
            v = v.strip()
            if v:
                for form in (v, urllib.parse.quote(v, safe=""), urllib.parse.quote_plus(v)):
                    text = text.replace(form, "***")
    return text


def fetch(
    adapter: str,
    key: str,
    url: str,
    *,
    data: bytes | None = None,
    accept=None,
    secret_query: dict[str, str] | None = None,
    secret_json: dict[str, str] | None = None,
    reduce=None,
    **kw,
) -> bool:
    """Download ``url`` and store it as ``key``. Returns True on HTTP 200.

    A failed download keeps the previous snapshot, if any, and records the failure. ``accept``,
    if given, is called with the body; an answer it rejects counts as failed (an API that says
    "limit reached" with status 200). ``secret_query`` (added to the URL) and ``secret_json``
    (merged into a JSON body) carry API keys: they are sent but never recorded, so
    SNAPSHOTS.json holds the URL and body without them. Empty values are left out.
    ``reduce``, if given, turns a large download into the part the build reads (the London
    rows of a 19 MB ONS workbook) before it is stored; the hash and size of the whole download
    are recorded beside the stored part's.
    """
    # A key is sent without the white space it may have been stored with (a secret set from a
    # file ends in a line break), so what is sent is what is searched for below.
    secret_query = {k: v.strip() for k, v in (secret_query or {}).items()}
    secret_json = {k: v.strip() for k, v in (secret_json or {}).items()}
    send_url, send_data = url, data
    if secret_query and any(secret_query.values()):
        sep = "&" if "?" in url else "?"
        send_url = url + sep + urllib.parse.urlencode({k: v for k, v in secret_query.items() if v})
    if secret_json and any(secret_json.values()) and data is not None:
        body = json.loads(data) | {k: v for k, v in secret_json.items() if v}
        send_data = json.dumps(body).encode()
    # The key names a file in the adapter's folder. Some keys carry words of a publisher's
    # answer (a version's timestamp), so a key that would name a file anywhere else is refused
    # before anything is asked or written.
    if not key or key in (".", "..") or "/" in key or "\\" in key or key != Path(key).name:
        raise ValueError(f"a snapshot is stored under a plain file name, not {key[:80]!r}")
    r = http.get(send_url, data=send_data, **kw)
    secrets = [v for v in [*secret_query.values(), *secret_json.values()] if v]
    err = http.without_keys(r.error, secrets) if r.error else r.error
    r = http.Response(**{**r.__dict__, "url": url, "error": err})
    if r.status == 200 and accept is not None and not accept(r.body):
        # The BLS's refusals name the key the request came with. Take the key out of the
        # whole answer, in every form it can be written, before keeping its first words: a
        # key cut off at the 200th character would no longer be found.
        reason = http.without_keys(r.body[:4000].decode("utf-8", "replace"), secrets)[:200]
        r = http.Response(**{**r.__dict__, "status": 0, "error": "answer rejected: " + reason})
    idx = index(adapter)
    entry = {
        "url": url,
        "post": data.decode("utf-8") if data else None,
        "retrieved_utc": now_utc(),
        "status": r.status,
        "error": r.error,
    }
    if r.status == 200 and reduce is not None:
        try:
            whole = {
                "download_sha256": hashlib.sha256(r.body).hexdigest(),
                "download_bytes": len(r.body),
            }
            r = http.Response(**{**r.__dict__, "body": reduce(r.body)})
            entry |= whole
        except Exception as e:  # noqa: BLE001  (an unreadable download counts as failed)
            # The reason can repeat words of the answer, and an answer can repeat a key it was
            # sent (the BLS's refusals do), so a sent key is taken out of the reason as well.
            why = _without(f"unreadable: {e}", secret_query, secret_json)
            r = http.Response(**{**r.__dict__, "status": 0, "error": why})
            entry |= {"status": 0, "error": why}  # the record says why, not "200, no error"
    if r.status == 200:
        path = folder(adapter) / f"{key}.gz"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(gzip.compress(r.body, mtime=0))
        entry |= {"sha256": hashlib.sha256(r.body).hexdigest(), "bytes": len(r.body)}
        idx[key] = entry
        read.cache_clear()  # what is read next is what was just stored, not what was read before
    else:
        old = idx.get(key, {})
        idx[key] = {**old, "last_failure": entry}
        print(f"  FAILED {adapter}/{key}: {r.status} {r.error} {url}")
    _write_index(adapter, idx)
    return r.status == 200


@cache
def read(adapter: str, key: str) -> bytes:
    """The stored bytes, checked against the recorded hash."""
    entry = index(adapter).get(key)
    path = folder(adapter) / f"{key}.gz"
    if entry is None or "sha256" not in entry or not path.exists():
        raise FileNotFoundError(f"no snapshot {adapter}/{key}")
    body = gzip.decompress(path.read_bytes())
    if hashlib.sha256(body).hexdigest() != entry["sha256"]:
        raise ValueError(f"snapshot {adapter}/{key} does not match its recorded hash")
    return body


def has(adapter: str, key: str) -> bool:
    entry = index(adapter).get(key)
    return bool(entry and "sha256" in entry and (folder(adapter) / f"{key}.gz").exists())


def retrieved_dates(adapter: str, keys: list[str] | None = None) -> list[str]:
    """[first, last] retrieval date (UTC) of the given snapshots, or all of the adapter's."""
    idx = index(adapter)
    dates = sorted(
        e["retrieved_utc"][:10]
        for k, e in idx.items()
        if "sha256" in e and (keys is None or k in keys)
    )
    return [dates[0], dates[-1]] if dates else []
