"""The test browser's install step (v3/site/tools/install-browser.sh).

The check, the deploy and the monthly refresh all install the browser with the one script. On a
GitHub runner it first sets aside the package sources of a server that sometimes answers 403
(packages.microsoft.com), then tries the install up to three times. These tests run the script
itself against a made-up sources folder, with stand-ins for ``npx`` and ``sudo``.
"""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest
import yaml

from och_pipeline.refresh import runner

SCRIPT = runner.V3 / "site" / "tools" / "install-browser.sh"
WORKFLOWS = runner.V3.parent / ".github" / "workflows"
CALL = "bash tools/install-browser.sh"

MS_LIST = (
    "deb [arch=amd64,arm64,armhf signed-by=/usr/share/keyrings/microsoft-prod.gpg] "
    "https://packages.microsoft.com/ubuntu/24.04/prod noble main\n"
)
MS_SOURCES = (
    "Types: deb\nURIs: https://packages.microsoft.com/repos/azure-cli/\nSuites: noble\n"
    "Components: main\nSigned-By: /usr/share/keyrings/microsoft.gpg\n"
)
UBUNTU = (
    "Types: deb\nURIs: mirror+file:/etc/apt/apt-mirrors.txt\nSuites: noble noble-updates\n"
    "Components: main universe\nSigned-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg\n"
)

pytestmark = pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")


def _stub(path: Path, body: str) -> None:
    path.write_text("#!/usr/bin/env bash\n" + body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


@pytest.fixture
def box(tmp_path):
    """A sources folder, and stand-ins on PATH: ``npx`` fails its first $FAILS calls, ``sudo`` runs
    what it is given. Both write what they were asked to a log."""
    sources = tmp_path / "sources.list.d"
    sources.mkdir()
    (sources / "microsoft-prod.list").write_text(MS_LIST)
    (sources / "azure-cli.sources").write_text(MS_SOURCES)
    (sources / "ubuntu.sources").write_text(UBUNTU)
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    log = tmp_path / "calls.log"
    _stub(
        bin_ / "npx",
        f'echo "npx $*" >> "{log}"\n'
        f'echo "sources at install: $(ls "{sources}" 2>/dev/null | tr "\\n" " ")" >> "{log}"\n'
        f'n=$(grep -c "^npx " "{log}")\n'
        '[ "$n" -gt "${FAILS:-0}" ]\n',
    )
    _stub(bin_ / "sudo", f'echo "sudo $*" >> "{log}"\n[ "$1" = "-n" ] && shift\nexec "$@"\n')
    _stub(bin_ / "sleep", f'echo "sleep $*" >> "{log}"\n')

    def run(**env):
        full = {
            "PATH": f"{bin_}{os.pathsep}{os.environ['PATH']}",
            "HOME": str(tmp_path),
            "OCH_APT_SOURCES_DIR": str(sources),
            "GITHUB_ACTIONS": "true",
            **env,
        }
        full = {k: v for k, v in full.items() if v is not None}
        done = subprocess.run(
            ["bash", str(SCRIPT)], env=full, capture_output=True, text=True, timeout=60, check=False
        )
        calls = log.read_text().splitlines() if log.exists() else []
        return done, calls

    run.sources = sources
    return run


def _names(folder: Path) -> list[str]:
    return sorted(p.name for p in folder.iterdir())


def test_on_a_runner_the_refusing_servers_sources_go_and_the_rest_stay(box):
    done, calls = box()
    assert done.returncode == 0, done.stderr
    assert _names(box.sources) == ["ubuntu.sources"]
    assert (box.sources / "ubuntu.sources").read_text() == UBUNTU
    # the sources go before the install starts, and the install is the usual one
    installs = [c for c in calls if c.startswith("npx ")]
    assert installs == ["npx playwright install --with-deps chromium"]
    assert "sources at install: ubuntu.sources " in calls
    assert "set aside" in done.stdout and "microsoft-prod.list" in done.stdout


def test_off_a_runner_no_source_is_touched(box):
    for value in (None, "", "false", "TRUE", "1"):
        done, calls = box(GITHUB_ACTIONS=value)
        assert done.returncode == 0, done.stderr
        assert _names(box.sources) == [
            "azure-cli.sources",
            "microsoft-prod.list",
            "ubuntu.sources",
        ], value
        assert not [c for c in calls if "rm" in c.split()], value


def test_a_file_that_also_lists_another_server_is_left_alone(box):
    mixed = MS_LIST + "deb http://archive.ubuntu.com/ubuntu noble main\n"
    (box.sources / "mixed.list").write_text(mixed)
    done, _ = box()
    assert done.returncode == 0, done.stderr
    assert (box.sources / "mixed.list").read_text() == mixed
    assert "left" in done.stderr and "mixed.list" in done.stderr
    assert not (box.sources / "microsoft-prod.list").exists()


def test_only_that_server_counts_not_a_look_alike_or_a_comment(box):
    keep = {
        # another host that begins with the same words
        "lookalike.list": "deb https://packages.microsoft.com.example.org/ubuntu noble main\n",
        # the name only in a comment, beside a real source
        "comment.list": "# was https://packages.microsoft.com/ubuntu\ndeb file:/srv/local ./\n",
        # the name only in a comment, and nothing else
        "empty.list": "# deb https://packages.microsoft.com/ubuntu/24.04/prod noble main\n",
        # not a file apt reads
        "microsoft-prod.list.save": MS_LIST,
        "notes.txt": MS_LIST,
    }
    for name, text in keep.items():
        (box.sources / name).write_text(text)
    below = box.sources / "old"
    below.mkdir()
    (below / "microsoft-prod.list").write_text(MS_LIST)
    done, _ = box()
    assert done.returncode == 0, done.stderr
    assert _names(box.sources) == sorted([*keep, "old", "ubuntu.sources"])
    assert (below / "microsoft-prod.list").exists()


def test_a_link_to_a_source_file_is_not_followed(box, tmp_path):
    target = tmp_path / "elsewhere.list"
    target.write_text(MS_LIST)
    (box.sources / "linked.list").symlink_to(target)
    done, _ = box()
    assert done.returncode == 0, done.stderr
    assert target.read_text() == MS_LIST
    assert (box.sources / "linked.list").is_symlink()


def test_a_source_file_with_spaces_or_a_dash_in_its_name_is_handled(box):
    (box.sources / "-rf odd name.list").write_text(MS_LIST)
    done, _ = box()
    assert done.returncode == 0, done.stderr
    assert _names(box.sources) == ["ubuntu.sources"]


def test_no_sources_folder_is_not_an_error(box):
    shutil.rmtree(box.sources)
    done, calls = box()
    assert done.returncode == 0, done.stderr
    assert [c for c in calls if c.startswith("npx ")] == [
        "npx playwright install --with-deps chromium"
    ]


def test_a_source_that_cannot_be_removed_does_not_stop_the_install(box, tmp_path):
    # sudo refuses (as it would if it had to ask for a password)
    _stub(tmp_path / "bin" / "sudo", "exit 1\n")
    if os.geteuid() == 0:
        pytest.skip("root removes the file without sudo")
    done, calls = box()
    assert done.returncode == 0, done.stderr
    assert "could not remove" in done.stderr
    assert [c for c in calls if c.startswith("npx ")] == [
        "npx playwright install --with-deps chromium"
    ]


def test_a_failed_install_is_tried_again_and_the_pause_grows(box):
    done, calls = box(FAILS="2", OCH_INSTALL_WAIT="7")
    assert done.returncode == 0, done.stderr
    assert [c for c in calls if c.startswith("npx ")] == [
        "npx playwright install --with-deps chromium"
    ] * 3
    assert [c for c in calls if c.startswith("sleep ")] == ["sleep 7", "sleep 14"]


def test_three_failed_installs_fail_the_step(box):
    done, calls = box(FAILS="99", OCH_INSTALL_WAIT="0")
    assert done.returncode == 1
    assert len([c for c in calls if c.startswith("npx ")]) == 3
    assert "failed 3 times" in done.stderr


def test_a_pause_that_is_not_a_number_is_refused_before_anything_runs(box):
    for bad in ("soon", "-5", "1; rm -rf /", "1.5", " "):
        done, calls = box(OCH_INSTALL_WAIT=bad)
        assert done.returncode == 2, bad
        assert calls == [], bad
    assert _names(box.sources) == ["azure-cli.sources", "microsoft-prod.list", "ubuntu.sources"]


def test_every_workflow_installs_the_browser_with_the_script():
    """No workflow may go back to the bare command, which fails when that server refuses."""
    seen = 0
    for wf in sorted(WORKFLOWS.glob("v3*.yml")):
        text = wf.read_text()
        code = "\n".join(line for line in text.splitlines() if not line.strip().startswith("#"))
        assert "playwright install" not in code, (
            f"{wf.name} installs the browser without the script"
        )
        doc = yaml.safe_load(text)
        for job in doc["jobs"].values():
            for st in job.get("steps", []):
                run = str(st.get("run", ""))
                if CALL not in run:
                    continue
                seen += 1
                # run from v3/site, where tools/ is
                where = st.get("working-directory") or job.get("defaults", {}).get("run", {}).get(
                    "working-directory"
                )
                assert where == "v3/site", f"{wf.name}: the script is called from {where}"
    assert seen == 3
    assert SCRIPT.read_text().startswith("#!/usr/bin/env bash\n")
