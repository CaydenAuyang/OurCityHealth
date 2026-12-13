"""The private copy of work/news: manifest, what a pull downloads, and a push that never
deletes. A fake bucket stands in for Cloud Storage; no network."""

from __future__ import annotations

import hashlib

import pytest

from och_pipeline.news import store


class NotFound(Exception):
    code = 404


class PreconditionFailed(Exception):
    code = 412


class FakeBlob:
    def __init__(self, bucket, name):
        self.b, self.name = bucket, name

    @property
    def generation(self):
        return self.b.gen.get(self.name)

    def download_as_text(self):
        self.b.check_read(self.name)
        if self.name not in self.b.data:
            raise NotFound(f"404 No such object: {self.name}")
        return self.b.data[self.name].decode()

    def download_to_filename(self, path):
        with open(path, "wb") as fh:
            fh.write(self.b.data[self.name])

    def _put(self, payload, if_generation_match):
        if if_generation_match is not None and if_generation_match != self.b.gen.get(self.name, 0):
            raise PreconditionFailed("412 conditionNotMet")
        self.b.counter += 1
        self.b.data[self.name] = payload
        self.b.gen[self.name] = self.b.counter

    def upload_from_filename(self, path, if_generation_match=None):
        for hook in list(self.b.before_upload):
            hook(self.name, path)
        with open(path, "rb") as fh:
            self._put(fh.read(), if_generation_match)
        self.b.uploads.append(self.name)

    def upload_from_string(self, text, content_type=None, if_generation_match=None):
        self._put(text.encode(), if_generation_match)


class FakeBucket:
    """Cloud Storage as the sync uses it: objects with a generation that changes on every
    write, and a write that can be made to depend on the generation it replaces."""

    def __init__(self):
        self.data, self.gen, self.counter = {}, {}, 0
        self.uploads, self.before_upload, self.read_error = [], [], None

    def check_read(self, name):
        if self.read_error and name.endswith(store.MANIFEST):
            raise self.read_error

    def blob(self, name):
        return FakeBlob(self, name)

    def get_blob(self, name):
        self.check_read(name)
        return FakeBlob(self, name) if name in self.data else None


def _tree(root, files):
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)


def test_push_then_pull_round_trips_and_checks_every_file(tmp_path):
    src, dst, b = tmp_path / "mac", tmp_path / "cloud", FakeBucket()
    _tree(src, {"labels_all.jsonl": "a\n", "jev/pages_full.jsonl": "text\n", "x.tmp": "skip"})
    assert store.push("b", "work/news", src, bucket=b) == {"files": 2, "uploaded": 2}
    assert "work/news/x.tmp" not in b.data
    assert store.pull("b", "work/news", dst, bucket=b) == {"files": 2, "downloaded": 2}
    assert (dst / "jev/pages_full.jsonl").read_text() == "text\n"
    # a second pull downloads nothing
    assert store.pull("b", "work/news", dst, bucket=b)["downloaded"] == 0


def test_pull_takes_the_buckets_newer_copy_of_a_file_unchanged_here(tmp_path):
    src, dst, b = tmp_path / "mac", tmp_path / "cloud", FakeBucket()
    _tree(src, {"scores_all.json": '{"old": 1}'})
    store.push("b", "p", src, bucket=b)
    store.pull("b", "p", dst, bucket=b)
    (src / "scores_all.json").write_text("{}")  # the Mac rescored and pushed
    store.push("b", "p", src, bucket=b)
    assert store.pull("b", "p", dst, bucket=b) == {"files": 1, "downloaded": 1}
    assert (dst / "scores_all.json").read_text() == "{}"


def test_push_uploads_only_changes_and_never_drops_a_file(tmp_path):
    src, b = tmp_path / "mac", FakeBucket()
    _tree(src, {"a": "1", "b": "2"})
    store.push("b", "p", src, bucket=b)
    (src / "b").unlink()
    (src / "a").write_text("changed")
    got = store.push("b", "p", src, bucket=b)
    assert got == {"files": 2, "uploaded": 1}
    m = store.read_manifest(b.data["p/MANIFEST.tsv"].decode())
    assert set(m) == {"a", "b"}  # b stays in the bucket and the manifest


def test_a_pull_that_does_not_match_the_manifest_stops(tmp_path):
    src, dst, b = tmp_path / "mac", tmp_path / "cloud", FakeBucket()
    _tree(src, {"a": "1"})
    store.push("b", "p", src, bucket=b)
    b.data["p/a"] = b"tampered"
    with pytest.raises(SystemExit, match="do not match"):
        store.pull("b", "p", dst, bucket=b)


@pytest.mark.parametrize(
    "line",
    [
        "a\t1",
        "a\tx\t" + "0" * 64,
        "a\t1\tshort",
        "../etc/passwd\t1\t" + "0" * 64,
        "/abs\t1\t" + "0" * 64,
    ],
)
def test_a_malformed_or_escaping_manifest_line_is_refused(line):
    with pytest.raises(ValueError):
        store.read_manifest(line + "\n")


def test_sync_is_on_the_command_line():
    from och_pipeline.news import run

    assert "sync" in run.STEP_NAMES


# -- break pass (2026-12-12) -------------------------------------------------------------------
# Each test below failed on the sync as it was first proposed.
def _sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def _manifest(b, prefix="p"):
    return store.read_manifest(b.data[f"{prefix}/{store.MANIFEST}"].decode())


def test_a_download_that_fails_its_check_is_not_left_in_the_work_folder(tmp_path):
    src, dst, b = tmp_path / "mac", tmp_path / "cloud", FakeBucket()
    _tree(src, {"a": "1", "ok": "2"})
    store.push("b", "p", src, bucket=b)
    b.data["p/a"] = b"cut off"  # the object is not what the manifest says
    with pytest.raises(SystemExit, match="do not match"):
        store.pull("b", "p", dst, bucket=b)
    assert not (dst / "a").exists()  # a step run next must not read it as the real file
    assert (dst / "ok").read_text() == "2"  # the good file still arrived
    assert not list(dst.rglob("*.tmp"))


def test_pull_does_not_overwrite_local_work_the_bucket_has_not_seen(tmp_path):
    mac, cloud, b = tmp_path / "mac", tmp_path / "cloud", FakeBucket()
    _tree(mac, {"jev/answers_B.jsonl": "1\n"})
    store.push("b", "p", mac, bucket=b)
    store.pull("b", "p", cloud, bucket=b)
    (cloud / "jev/answers_B.jsonl").write_text("1\n2\n")  # paid for in the cloud, not pushed
    (mac / "jev/answers_B.jsonl").write_text("1\nmac\n")
    store.push("b", "p", mac, bucket=b)
    with pytest.raises(SystemExit, match="answers_B.jsonl"):
        store.pull("b", "p", cloud, bucket=b)
    assert (cloud / "jev/answers_B.jsonl").read_text() == "1\n2\n"


def test_pull_leaves_a_local_file_alone_when_only_the_local_copy_changed(tmp_path):
    mac, cloud, b = tmp_path / "mac", tmp_path / "cloud", FakeBucket()
    _tree(mac, {"a": "1", "b": "1"})
    store.push("b", "p", mac, bucket=b)
    store.pull("b", "p", cloud, bucket=b)
    (cloud / "a").write_text("1 and more")  # newer here; the bucket has not moved
    got = store.pull("b", "p", cloud, bucket=b)
    assert (cloud / "a").read_text() == "1 and more"
    assert got["downloaded"] == 0 and got["ahead"] == ["a"]


def test_a_local_file_with_no_sync_history_is_not_replaced(tmp_path):
    src, dst, b = tmp_path / "mac", tmp_path / "cloud", FakeBucket()
    _tree(src, {"scores_all.json": "{}"})
    store.push("b", "p", src, bucket=b)
    _tree(dst, {"scores_all.json": '{"whose": "unknown"}'})  # never pulled, never pushed
    with pytest.raises(SystemExit, match="scores_all.json"):
        store.pull("b", "p", dst, bucket=b)
    assert (dst / "scores_all.json").read_text() == '{"whose": "unknown"}'


def test_push_does_not_put_an_old_copy_over_a_newer_one_in_the_bucket(tmp_path):
    mac, cloud, b = tmp_path / "mac", tmp_path / "cloud", FakeBucket()
    _tree(mac, {"answers.jsonl": "1\n", "panels.json": "{}"})
    store.push("b", "p", mac, bucket=b)
    store.pull("b", "p", cloud, bucket=b)
    (cloud / "answers.jsonl").write_text("1\n2\n")
    store.push("b", "p", cloud, bucket=b)
    (mac / "panels.json").write_text('{"x": 1}')  # the Mac changed another file, never pulled
    got = store.push("b", "p", mac, bucket=b)
    assert b.data["p/answers.jsonl"] == b"1\n2\n"
    assert _manifest(b)["answers.jsonl"][1] == _sha("1\n2\n")
    assert got["uploaded"] == 1 and got["behind"] == ["answers.jsonl"]


def test_push_stops_when_a_file_changed_on_both_sides(tmp_path):
    mac, cloud, b = tmp_path / "mac", tmp_path / "cloud", FakeBucket()
    _tree(mac, {"answers.jsonl": "1\n", "panels.json": "{}"})
    store.push("b", "p", mac, bucket=b)
    store.pull("b", "p", cloud, bucket=b)
    (cloud / "answers.jsonl").write_text("1\n2\n")
    store.push("b", "p", cloud, bucket=b)
    (mac / "answers.jsonl").write_text("1\nmac\n")
    (mac / "panels.json").write_text('{"x": 1}')
    before = dict(b.data)
    with pytest.raises(SystemExit, match="answers.jsonl"):
        store.push("b", "p", mac, bucket=b)
    assert b.data == before  # nothing uploaded, not even the file with no conflict


def test_two_pushes_at_once_do_not_lose_one_machines_files(tmp_path):
    mac, cloud, b = tmp_path / "mac", tmp_path / "cloud", FakeBucket()
    _tree(mac, {"shared": "0"})
    store.push("b", "p", mac, bucket=b)
    store.pull("b", "p", cloud, bucket=b)
    _tree(mac, {"from_mac": "m"})
    _tree(cloud, {"from_cloud": "c"})

    def cloud_pushes_meanwhile(name, path):
        b.before_upload.clear()
        store.push("b", "p", cloud, bucket=b)

    b.before_upload.append(cloud_pushes_meanwhile)  # after the Mac's push has read the manifest
    with pytest.raises(SystemExit, match="changed while"):
        store.push("b", "p", mac, bucket=b)
    assert "from_cloud" in _manifest(b)
    # the same command again, with nobody else pushing, finishes the job
    store.push("b", "p", mac, bucket=b)
    assert {"shared", "from_mac", "from_cloud"} <= set(_manifest(b))


def test_a_file_still_being_written_is_pushed_as_one_whole_version(tmp_path):
    src, b = tmp_path / "mac", FakeBucket()
    _tree(src, {"coder_b_all.jsonl": "1\n"})

    def a_job_appends(name, path):
        b.before_upload.clear()
        with open(path, "a") as fh:
            fh.write("2\n")

    b.before_upload.append(a_job_appends)  # after the file was hashed, before it is read
    store.push("b", "p", src, bucket=b)
    size, digest = _manifest(b)["coder_b_all.jsonl"]
    assert hashlib.sha256(b.data["p/coder_b_all.jsonl"]).hexdigest() == digest
    assert size == len(b.data["p/coder_b_all.jsonl"])


def test_an_error_reading_the_manifest_is_not_taken_for_an_empty_bucket(tmp_path):
    mac, cloud, b = tmp_path / "mac", tmp_path / "cloud", FakeBucket()
    _tree(mac, {"only_on_the_mac": "1"})
    store.push("b", "p", mac, bucket=b)
    _tree(cloud, {"new_in_cloud": "2"})
    before = dict(b.data)
    b.read_error = RuntimeError("503 backend error, request 4040-17")  # says 404 somewhere
    with pytest.raises(RuntimeError):
        store.push("b", "p", cloud, bucket=b)
    assert b.data == before  # the manifest still lists the Mac's file


def test_pull_from_a_bucket_nothing_was_pushed_to_says_so(tmp_path):
    with pytest.raises(SystemExit, match="nothing has been pushed"):
        store.pull("b", "p", tmp_path / "cloud", bucket=FakeBucket())


@pytest.mark.parametrize("name", ["tab\tname", "line\nbreak", "cr\rname"])
def test_a_file_name_the_manifest_cannot_hold_stops_the_push(tmp_path, name):
    src, b = tmp_path / "mac", FakeBucket()
    _tree(src, {"a": "1"})
    store.push("b", "p", src, bucket=b)
    _tree(src, {name: "x"})
    before = dict(b.data)
    with pytest.raises(SystemExit, match="name"):
        store.push("b", "p", src, bucket=b)
    assert b.data == before
    _manifest(b)  # and the manifest every later sync depends on still reads


def test_files_that_are_not_work_are_not_uploaded(tmp_path):
    src, b = tmp_path / "mac", FakeBucket()
    _tree(src, {"a": "1", ".DS_Store": "finder", "jev/.DS_Store": "finder", "jev/label.lock": ""})
    _tree(src, {".sync_state.tsv": "", "half.tmp": "x", "jev/.env": "KEY=1"})
    assert store.push("b", "p", src, bucket=b)["files"] == 1
    assert set(b.data) == {"p/a", "p/MANIFEST.tsv"}


@pytest.mark.parametrize(
    "path",
    ["", ".", "./", "a/./b/../../..", "~/x", "a\\..\\b", "MANIFEST.tsv", "jev/MANIFEST.tsv", "a/"],
)
def test_a_manifest_path_that_is_not_a_plain_file_in_the_folder_is_refused(path):
    with pytest.raises(ValueError):
        store.read_manifest(f"{path}\t1\t{'0' * 64}\n")


def test_a_manifest_line_for_a_file_the_sync_does_not_carry_is_never_downloaded(tmp_path):
    # The first upload was made before hidden files were skipped, so the bucket's list can
    # name some. They are not an error, and they never reach the folder: a pulled
    # .sync_state.tsv would replace this machine's own record of what it has synced.
    dst, b = tmp_path / "cloud", FakeBucket()
    names = [".DS_Store", "jev/.DS_Store", ".sync_state.tsv", "jev/.env", "x.tmp", "jev/label.lock"]
    rows = {n: (3, _sha("bad")) for n in names} | {"a": (1, _sha("1"))}
    for n in rows:
        b.data[f"p/{n}"] = b"1" if n == "a" else b"bad"
    b.data["p/MANIFEST.tsv"] = store.write_manifest(rows).encode()
    b.gen["p/MANIFEST.tsv"] = b.counter = 1
    assert set(store.read_manifest(b.data["p/MANIFEST.tsv"].decode())) == {"a"}
    assert store.pull("b", "p", dst, bucket=b) == {"files": 1, "downloaded": 1}
    assert sorted(x.name for x in dst.rglob("*") if x.is_file()) == [".sync_state.tsv", "a"]
    assert ".DS_Store" not in (dst / ".sync_state.tsv").read_text()


def test_a_named_file_can_be_pushed_over_the_buckets_copy(tmp_path):
    # A folder that was uploaded before there was a state file has no history to show its
    # copy is the newer one. The push stops and names the file; naming it back sends it.
    mac, b = tmp_path / "mac", FakeBucket()
    _tree(mac, {"scores_all.json": "old", "panels.json": "{}"})
    store.push("b", "p", mac, bucket=b)
    (mac / ".sync_state.tsv").unlink()  # as after an upload by the earlier version
    (mac / "scores_all.json").write_text("rescored")
    with pytest.raises(SystemExit, match="keep-local"):
        store.push("b", "p", mac, bucket=b)
    assert b.data["p/scores_all.json"] == b"old"
    got = store.push("b", "p", mac, bucket=b, keep_local=["scores_all.json"])
    assert got == {"files": 2, "uploaded": 1, "replaced_in_bucket": ["scores_all.json"]}
    assert b.data["p/scores_all.json"] == b"rescored"
    assert store.push("b", "p", mac, bucket=b) == {"files": 2, "uploaded": 0}


def test_keep_local_must_name_a_file_that_is_here(tmp_path):
    mac, b = tmp_path / "mac", FakeBucket()
    _tree(mac, {"a": "1"})
    with pytest.raises(SystemExit, match="keep-local"):
        store.push("b", "p", mac, bucket=b, keep_local=["../a", "nope"])
    assert b.data == {}


def test_a_link_in_the_folder_is_not_followed(tmp_path):
    src, dst, b = tmp_path / "mac", tmp_path / "cloud", FakeBucket()
    secret = tmp_path / "id_rsa"
    secret.write_text("PRIVATE KEY")
    _tree(src, {"a": "1"})
    (src / "link_to_key").symlink_to(secret)
    assert store.push("b", "p", src, bucket=b)["files"] == 1
    assert "p/link_to_key" not in b.data
    # and a pull does not write through a link to somewhere outside the folder
    outside = tmp_path / "outside"
    outside.mkdir()
    dst.mkdir()
    (dst / "jev").symlink_to(outside, target_is_directory=True)
    b.data["p/jev/x"] = b"1"
    b.data["p/MANIFEST.tsv"] = store.write_manifest({"jev/x": (1, _sha("1"))}).encode()
    with pytest.raises(SystemExit, match="outside"):
        store.pull("b", "p", dst, bucket=b)
    assert not list(outside.iterdir())


def test_a_manifest_that_names_a_file_twice_is_refused():
    line = f"a\t1\t{'0' * 64}\n"
    with pytest.raises(ValueError, match="twice"):
        store.read_manifest(line + line)


def test_a_manifest_hash_must_be_a_hash():
    with pytest.raises(ValueError):
        store.read_manifest(f"a\t1\t{'z' * 64}\n")


def test_running_a_push_or_a_pull_twice_changes_nothing(tmp_path):
    src, dst, b = tmp_path / "mac", tmp_path / "cloud", FakeBucket()
    _tree(src, {"a": "1", "jev/pages_full.jsonl": "text\n"})
    store.push("b", "p", src, bucket=b)
    before = dict(b.gen)
    assert store.push("b", "p", src, bucket=b)["uploaded"] == 0
    assert {k: v for k, v in b.gen.items() if not k.endswith(store.MANIFEST)} == {
        k: v for k, v in before.items() if not k.endswith(store.MANIFEST)
    }
    store.pull("b", "p", dst, bucket=b)
    assert store.pull("b", "p", dst, bucket=b)["downloaded"] == 0
