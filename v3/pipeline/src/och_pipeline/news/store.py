"""The private copy of ``work/news`` in the project's own Cloud Storage bucket, so news steps
can run in a cloud session with the Mac off (Cayden, 2026-12-12).

The bucket holds what must never be in the public repo: labels, samples, coder answers,
fetched pages (article text), panels and logs. It is private (uniform access, public access
prevention enforced); the service account in ``OCH_GCP_SA_JSON`` reads and writes it. Nothing
here sets an access list or a public link on the bucket or on an object.

``MANIFEST.tsv`` (path, bytes, sha256) lists every file. ``news sync --pull`` downloads what
is missing or newer in the bucket; ``news sync --push`` uploads what is new or changed here
and writes a new manifest. Neither deletes anything.

Two machines work on this folder (the Mac and a cloud session), so a sync never assumes its
own copy is the right one. Each machine keeps ``.sync_state.tsv``: the version of every file
it last had in common with the bucket. With it a sync can tell which side changed:

- changed only here: a push uploads it, a pull leaves it alone;
- changed only in the bucket: a pull downloads it, a push leaves the bucket's copy alone;
- changed on both sides, or different with no shared history: the sync stops and names the
  file. Nothing is overwritten.

A download is checked against the manifest before it replaces anything, and a push writes
the manifest only if nobody else wrote it since this push read it. Google's library is
imported only when a sync runs, so tests and CI never need it.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from collections.abc import Iterable, Mapping
from pathlib import Path

MANIFEST = "MANIFEST.tsv"
STATE = ".sync_state.tsv"
# Not work: half-written files, lock files. Hidden files and folders (``.DS_Store``, an
# ``.env`` someone left there, the state file) and links are skipped as well.
SKIP_SUFFIXES = (".tmp", ".lock")
# The shared spending lines (``ledger``) live in the bucket under this folder of the same
# prefix. They are changed only by compare-and-swap, never by a sync: a copy pushed from a
# machine would put an old state back and forget every block taken since.
LINES = "spend"
HEADER = "path\tbytes\tsha256"
UPLOAD_TRIES = 3
_HASH = re.compile(r"[0-9a-f]{64}")
_DIGITS = re.compile(r"[0-9]{1,18}")

Entry = tuple[int, str]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def inside(path: str) -> bool:
    """Whether ``path`` names one file inside the folder and nothing else: relative, written
    with ``/``, every part a real name, and no character a manifest line cannot hold."""
    if not path or "\\" in path or path.startswith(("/", "~")):
        return False
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in path):
        return False
    parts = path.split("/")
    return not any(not part or part in (".", "..") for part in parts) and parts[-1] != MANIFEST


def is_work(path: str) -> bool:
    """Whether the sync carries ``path``: nothing hidden (``.DS_Store``, an ``.env``, this
    machine's own state file), nothing half-written, no lock file, no spending line."""
    parts = path.split("/")
    return (
        not any(part.startswith(".") for part in parts)
        and not parts[-1].endswith(SKIP_SUFFIXES)
        and parts[0] != LINES
    )


def plain_path(path: str) -> bool:
    return inside(path) and is_work(path)


def read_manifest(text: str) -> dict[str, Entry]:
    """path -> (bytes, sha256). The header line is allowed; anything else that is not a
    path, a size and a hash is an error, and so is a path listed twice. The text comes from
    the bucket, so a path that does not stay inside the folder is an error too. A line for
    a file the sync does not carry (a hidden file an earlier version uploaded) is left out:
    it is never downloaded, and the next push drops it from the list."""
    out: dict[str, Entry] = {}
    seen: set[str] = set()
    for n, line in enumerate(text.split("\n"), 1):
        if line == "" or (n == 1 and line == HEADER):
            continue
        parts = line.split("\t")
        if len(parts) != 3 or not _DIGITS.fullmatch(parts[1]) or not _HASH.fullmatch(parts[2]):
            raise ValueError(f"{MANIFEST} line {n} is not path<TAB>bytes<TAB>sha256")
        path = parts[0]
        if not inside(path):
            raise ValueError(f"{MANIFEST} line {n}: {path!r} is not a file inside the folder")
        if path in seen:
            raise ValueError(f"{MANIFEST} line {n}: {path!r} is listed twice")
        seen.add(path)
        if is_work(path):
            out[path] = (int(parts[1]), parts[2])
    return out


def write_manifest(entries: Mapping[str, Entry]) -> str:
    rows = [HEADER] + [f"{p}\t{b}\t{h}" for p, (b, h) in sorted(entries.items())]
    return "\n".join(rows) + "\n"


def local_files(root: Path) -> Iterable[Path]:
    """The work files under ``root``: regular files that are not hidden, not half-written,
    not locks and not links (a link could point anywhere on the machine)."""
    base = root.resolve()
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if any(part.startswith(".") for part in rel.parts) or rel.parts[0] == LINES:
            continue
        if p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(base):
            continue
        if p.name.endswith(SKIP_SUFFIXES) or p.name == MANIFEST:
            continue
        yield p


def _entry(path: Path) -> Entry:
    return path.stat().st_size, sha256(path)


def scan(root: Path) -> dict[str, Entry]:
    """Every work file with its size and hash. A name the manifest cannot hold (a tab or a
    line break in it) stops the sync before anything is sent: written into the manifest it
    would break the list for every later sync."""
    out: dict[str, Entry] = {}
    bad = []
    for p in local_files(root):
        rel = p.relative_to(root).as_posix()
        if plain_path(rel):
            out[rel] = _entry(p)
        else:
            bad.append(rel)
    if bad:
        raise SystemExit(
            f"{len(bad)} files have a name the manifest cannot hold (rename or remove them): "
            f"{[repr(x) for x in bad[:5]]}. Nothing was sent."
        )
    return out


def _load_state(root: Path) -> dict[str, Entry]:
    path = root / STATE
    if not path.is_file():
        return {}
    try:
        text = path.read_text(encoding="utf-8")
        # the state file is this machine's own, same shape as a manifest; hidden by its name
        return read_manifest(text)
    except (ValueError, OSError):
        print(f"{STATE} could not be read; treating every file as having no sync history")
        return {}


def _save_state(root: Path, state: Mapping[str, Entry]) -> None:
    root.mkdir(parents=True, exist_ok=True)
    tmp = root / (STATE + ".tmp")
    tmp.write_text(write_manifest(state), encoding="utf-8")
    tmp.replace(root / STATE)


def _bucket(name: str):
    from google.cloud import storage  # noqa: PLC0415

    info = os.environ.get("OCH_GCP_SA_JSON")
    if info:
        from google.oauth2 import service_account  # noqa: PLC0415

        try:
            key = json.loads(info)
        except ValueError:
            # the error is not chained: it would carry the text of the key
            raise SystemExit("OCH_GCP_SA_JSON is not a service account key (not JSON)") from None
        creds = service_account.Credentials.from_service_account_info(key)
        client = storage.Client(project=creds.project_id, credentials=creds)
    else:
        client = storage.Client()
    return client.bucket(name)


def _remote(b, prefix: str) -> tuple[dict[str, Entry], int]:
    """The bucket's manifest and the generation it was read at (0: no manifest yet). Only
    "no such object" means there is none; any other error reading it is raised, so a
    failed read is never taken for an empty bucket."""
    blob = b.get_blob(f"{prefix}/{MANIFEST}")
    if blob is None:
        return {}, 0
    return read_manifest(blob.download_as_text()), int(blob.generation or 0)


def _precondition_failed(e: Exception) -> bool:
    return getattr(e, "code", None) == 412


def _conflict(what: str, names: list[str]) -> SystemExit:
    return SystemExit(
        f"{len(names)} files changed here and in the bucket since this folder last synced "
        f"(or differ with no shared history): {names[:10]}. {what} To keep the bucket's copy: "
        "move the local file out of the folder and pull. To keep the local copy: push with "
        "--keep-local and the file's path."
    )


def _inside(root: Path, rel: str) -> Path:
    dest = root / rel
    if not dest.parent.resolve().is_relative_to(root.resolve()) or dest.is_symlink():
        raise SystemExit(f"{rel!r} would be written outside {root} (a link in the folder)")
    return dest


def pull(bucket_name: str, prefix: str, root: Path, *, bucket=None) -> dict:
    """Download what the bucket has and this folder lacks, or has in an older version.
    A file changed here since the last sync is left as it is (``ahead``); one changed on
    both sides stops the pull before anything is downloaded."""
    b = bucket or _bucket(bucket_name)
    manifest, generation = _remote(b, prefix)
    if not generation:
        raise SystemExit(
            f"nothing has been pushed to gs://{bucket_name}/{prefix} yet (no {MANIFEST}). "
            "Push from the machine that has the files first."
        )
    base = _load_state(root)
    state = dict(base)
    todo, ahead, clash = [], [], []
    for rel, want in sorted(manifest.items()):
        dest = _inside(root, rel)
        have = _entry(dest) if dest.is_file() else None
        if have == want:
            state[rel] = want
        elif have is None or base.get(rel) == have:
            todo.append(rel)  # missing here, or unchanged here since the bucket's copy moved on
        elif base.get(rel) == want:
            ahead.append(rel)  # changed here only
        else:
            clash.append(rel)
    if clash:
        raise _conflict("Nothing was downloaded.", clash)
    ahead += [
        rel
        for rel in (p.relative_to(root).as_posix() for p in local_files(root))
        if rel not in manifest and plain_path(rel)
    ]
    bad = []
    try:
        for rel in todo:
            dest = root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            tmp = dest.with_name(dest.name + ".tmp")
            try:
                b.blob(f"{prefix}/{rel}").download_to_filename(str(tmp))
                # Checked before it takes the file's place: a step run next must never
                # read a download that was cut off or is not the listed version.
                if _entry(tmp) == manifest[rel]:
                    tmp.replace(dest)
                    state[rel] = manifest[rel]
                else:
                    bad.append(rel)
            finally:
                tmp.unlink(missing_ok=True)
    finally:
        _save_state(root, state)
    if bad:
        raise SystemExit(
            f"{len(bad)} files do not match {MANIFEST} after the download and were not kept: "
            f"{bad[:5]}"
        )
    got = {"files": len(manifest), "downloaded": len(todo)}
    if ahead:
        got["ahead"] = sorted(ahead)
    return got


def _upload(b, name: str, path: Path, first: Entry) -> Entry:
    """Send ``path`` and return the size and hash of the version that went up. A job may
    still be appending to the file: it is hashed again after the upload and sent again
    until one whole version went up unchanged. The object is replaced only if nobody else
    replaced it since this push looked."""
    seen = b.get_blob(name)
    generation = int(seen.generation or 0) if seen is not None else 0
    want = first
    for _ in range(UPLOAD_TRIES):
        blob = b.blob(name)
        try:
            blob.upload_from_filename(str(path), if_generation_match=generation)
        except Exception as e:
            if _precondition_failed(e):
                raise SystemExit(
                    f"{name} changed while this push was running (another machine pushed "
                    "it). Nothing was recorded. Pull, then push again."
                ) from None
            raise
        after = _entry(path)
        if after == want:
            return want
        want, generation = after, int(blob.generation or 0)
    raise SystemExit(
        f"{path.name} is still being written (it changed during {UPLOAD_TRIES} uploads). "
        "Nothing was recorded. Push again when the job that writes it has finished."
    )


def push(
    bucket_name: str, prefix: str, root: Path, *, bucket=None, keep_local: Iterable[str] = ()
) -> dict:
    """Upload files that are new here or changed here since the last sync, then the new
    manifest. Never deletes anything in the bucket, and never puts a copy this folder has
    not changed over a newer one there (``behind``: pull to get those).

    ``keep_local`` names files whose local copy goes up whatever the bucket holds. It is
    how a clash is settled in favour of this folder, one named file at a time, and how a
    folder that synced before there was a state file tells the sync its copy is the newer."""
    b = bucket or _bucket(bucket_name)
    old, generation = _remote(b, prefix)
    now = scan(root)
    base = _load_state(root)
    state = dict(base)
    mine = set(keep_local)
    unknown = sorted(mine - set(now))
    if unknown:
        raise SystemExit(f"--keep-local: no such work file here: {unknown}. Nothing was sent.")
    send, behind, clash, replaced = [], [], [], []
    for rel, have in sorted(now.items()):
        theirs = old.get(rel)
        if theirs == have:
            state[rel] = have
        elif theirs is None or base.get(rel) == theirs:
            send.append(rel)  # new here, or changed here only
        elif rel in mine:
            send.append(rel)
            replaced.append(rel)
        elif base.get(rel) == have:
            behind.append(rel)  # changed in the bucket only
        else:
            clash.append(rel)
    if clash:
        raise _conflict("Nothing was uploaded.", clash)
    merged = dict(old)
    for rel in send:
        merged[rel] = _upload(b, f"{prefix}/{rel}", root / rel, now[rel])
    if merged != old or not generation:
        try:
            b.blob(f"{prefix}/{MANIFEST}").upload_from_string(
                write_manifest(merged),
                content_type="text/tab-separated-values",
                if_generation_match=generation,
            )
        except Exception as e:
            if _precondition_failed(e):
                raise SystemExit(
                    f"{MANIFEST} changed while this push was running (another machine "
                    "pushed). The files went up but the list was not replaced, so nothing "
                    "of the other push is lost. Run the push again."
                ) from None
            raise
    for rel in send:
        state[rel] = merged[rel]
    _save_state(root, state)
    got = {"files": len(merged), "uploaded": len(send)}
    if behind:
        got["behind"] = behind
    if replaced:
        got["replaced_in_bucket"] = replaced
    return got
