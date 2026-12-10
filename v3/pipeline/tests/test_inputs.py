"""The study files the build reads are the study's published files, unchanged."""

import re

from och_pipeline.study import load


def test_every_input_matches_its_hash():
    manifest = load.manifest()
    assert re.fullmatch(r"[0-9a-f]{40}", manifest["commit"])
    for name, meta in manifest["files"].items():
        assert load.path(name).stat().st_size == meta["bytes"], name
        assert load.sha256(name) == meta["sha256"], f"{name} was edited"


def test_no_unlisted_input_files():
    listed = set(load.manifest()["files"]) | {"MANIFEST.json", "README.md"}
    on_disk = {p.name for p in load.INPUTS.iterdir()}
    assert on_disk == listed


def test_results_file_is_the_one_the_manifest_names():
    assert load.results()["generated_utc"] == load.manifest()["results_generated_utc"]
