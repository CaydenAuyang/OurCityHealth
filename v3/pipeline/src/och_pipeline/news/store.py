"""The private copy of ``work/news`` in the project's own Cloud Storage bucket, so news steps
can run in a cloud session with the Mac off (Cayden, 2026-12-12).

The bucket holds what must never be in the public repo: labels, samples, coder answers,
fetched pages (article text), panels and logs. It is private (uniform access, public access
prevention enforced); the service account in ``OCH_GCP_SA_JSON`` reads and writes it.

``MANIFEST.tsv`` (path, bytes, sha256) lists every file. ``news sync --pull`` downloads
what is missing or different and checks every file against it; ``news sync --push``
uploads what changed and writes a new manifest. Google's library is imported only when a
sync runs, so tests and CI never need it.
"""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Iterable, Mapping
from pathlib import Path

MANIFEST = "MANIFEST.tsv"
SKIP_SUFFIXES = (".tmp",)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_manifest(text: str) -> dict[str, tuple[int, str]]:
    """path -> (bytes, sha256). A header line is allowed; a malformed line is an error."""
    out: dict[str, tuple[int, str]] = {}
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.startswith("path\t"):
            continue
        parts = line.split("\t")
        if len(parts) != 3 or not parts[1].isdigit() or len(parts[2]) != 64:
            raise ValueError(f"{MANIFEST} line {n} is not path<TAB>bytes<TAB>sha256")
        path = parts[0]
        if path.startswith("/") or ".." in Path(path).parts:
            raise ValueError(f"{MANIFEST} line {n}: path {path!r} leaves the folder")
        out[path] = (int(parts[1]), parts[2])
    return out


def write_manifest(entries: Mapping[str, tuple[int, str]]) -> str:
    rows = ["path\tbytes\tsha256"] + [f"{p}\t{b}\t{h}" for p, (b, h) in sorted(entries.items())]
    return "\n".join(rows) + "\n"


def local_files(root: Path) -> Iterable[Path]:
    for p in sorted(root.rglob("*")):
        if p.is_file() and not p.name.endswith(SKIP_SUFFIXES) and p.name != MANIFEST:
            yield p


def scan(root: Path) -> dict[str, tuple[int, str]]:
    return {
        p.relative_to(root).as_posix(): (p.stat().st_size, sha256(p)) for p in local_files(root)
    }


def to_pull(manifest: Mapping[str, tuple[int, str]], root: Path) -> list[str]:
    """Manifest paths that are missing locally or differ (size first, then hash)."""
    out = []
    for rel, (size, digest) in sorted(manifest.items()):
        p = root / rel
        if not p.is_file() or p.stat().st_size != size or sha256(p) != digest:
            out.append(rel)
    return out


def check(manifest: Mapping[str, tuple[int, str]], root: Path) -> list[str]:
    """Paths whose local copy does not match the manifest (empty when all match)."""
    return to_pull(manifest, root)


def _bucket(name: str):
    from google.cloud import storage  # noqa: PLC0415

    info = os.environ.get("OCH_GCP_SA_JSON")
    if info:
        from google.oauth2 import service_account  # noqa: PLC0415

        creds = service_account.Credentials.from_service_account_info(json.loads(info))
        client = storage.Client(project=creds.project_id, credentials=creds)
    else:
        client = storage.Client()
    return client.bucket(name)


def pull(bucket_name: str, prefix: str, root: Path, *, bucket=None) -> dict:
    b = bucket or _bucket(bucket_name)
    manifest = read_manifest(b.blob(f"{prefix}/{MANIFEST}").download_as_text())
    todo = to_pull(manifest, root)
    for rel in todo:
        dest = root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(dest.name + ".tmp")
        b.blob(f"{prefix}/{rel}").download_to_filename(str(tmp))
        tmp.replace(dest)
    bad = check(manifest, root)
    if bad:
        raise SystemExit(f"{len(bad)} files do not match {MANIFEST} after the pull: {bad[:5]}")
    return {"files": len(manifest), "downloaded": len(todo)}


def push(bucket_name: str, prefix: str, root: Path, *, bucket=None) -> dict:
    """Upload files that are new or changed since the bucket's manifest, then the new
    manifest. Never deletes anything in the bucket."""
    b = bucket or _bucket(bucket_name)
    blob = b.blob(f"{prefix}/{MANIFEST}")
    try:
        old = read_manifest(blob.download_as_text())
    except Exception as e:  # no manifest yet
        if "404" not in str(e) and "No such object" not in str(e) and "NotFound" not in repr(e):
            raise
        old = {}
    now = scan(root)
    changed = [rel for rel, v in sorted(now.items()) if old.get(rel) != v]
    for rel in changed:
        b.blob(f"{prefix}/{rel}").upload_from_filename(str(root / rel))
    merged = {**old, **now}
    blob.upload_from_string(write_manifest(merged), content_type="text/tab-separated-values")
    return {"files": len(merged), "uploaded": len(changed)}
