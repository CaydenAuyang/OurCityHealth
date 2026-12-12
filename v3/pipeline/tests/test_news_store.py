"""The private copy of work/news: manifest, what a pull downloads, and a push that never
deletes. A fake bucket stands in for Cloud Storage; no network."""

from __future__ import annotations

import pytest

from och_pipeline.news import store


class FakeBlob:
    def __init__(self, bucket, name):
        self.b, self.name = bucket, name

    def download_as_text(self):
        if self.name not in self.b.data:
            raise RuntimeError("404 No such object")
        return self.b.data[self.name].decode()

    def download_to_filename(self, path):
        open(path, "wb").write(self.b.data[self.name])

    def upload_from_filename(self, path):
        self.b.data[self.name] = open(path, "rb").read()

    def upload_from_string(self, text, content_type=None):
        self.b.data[self.name] = text.encode()


class FakeBucket:
    def __init__(self):
        self.data = {}

    def blob(self, name):
        return FakeBlob(self, name)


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


def test_pull_replaces_a_local_file_that_differs(tmp_path):
    src, dst, b = tmp_path / "mac", tmp_path / "cloud", FakeBucket()
    _tree(src, {"scores_all.json": "{}"})
    store.push("b", "p", src, bucket=b)
    _tree(dst, {"scores_all.json": '{"stale": 1}'})
    assert store.pull("b", "p", dst, bucket=b)["downloaded"] == 1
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
