"""The release job keeps PKGBUILD on main at the released version.

release-please can't: the checksum is of a tarball that only exists once the
tag does. Same throwaway remote and failure rule as the lockfile sync, with a
stub `curl` standing in for the release tarball.
"""

from __future__ import annotations

import hashlib
import os
import stat
import subprocess
from pathlib import Path

import pytest
from test_sync_uv_lock import git, hook_environment, own_environment

__all__ = ["hook_environment"]  # autouse: guards the checkout the hooks run from

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
TAG = "movie-planner-v1.2.3"
TARBALL = "the released tarball\n"
OLD_SUM = "0" * 64

PKGBUILD = f"""pkgver=0.6.0
pkgrel=4
sha256sums=(
  '{OLD_SUM}'
)
"""

# Fails unless it is asked for this tag's tarball.
STUB_CURL = f"""#!/usr/bin/env bash
set -euo pipefail
[[ "$*" == *"/alrayyes/movie-planner/archive/{TAG}.tar.gz"* ]] || exit 22
while [ "$1" != "-o" ]; do shift; done
printf 'the released tarball\\n' > "$2"
"""


def expected_pkgbuild() -> str:
    checksum = hashlib.sha256(TARBALL.encode()).hexdigest()
    return f"pkgver=1.2.3\npkgrel=1\nsha256sums=(\n  '{checksum}'\n)"


@pytest.fixture
def repo(tmp_path: Path) -> dict[str, Path]:
    remote = tmp_path / "remote.git"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(remote))
    work = tmp_path / "work"
    git(tmp_path, "clone", "-q", str(remote), str(work))
    (work / "PKGBUILD").write_text(PKGBUILD)
    git(work, "add", ".")
    git(work, "-c", "user.name=x", "-c", "user.email=x@x", "commit", "-q", "-m", "init")
    git(work, "push", "-q", "origin", "HEAD:main")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    curl = bin_dir / "curl"
    curl.write_text(STUB_CURL)
    curl.chmod(curl.stat().st_mode | stat.S_IXUSR)
    return {"remote": remote, "work": work, "bin": bin_dir}


def run_script(repo: dict[str, Path], name: str, *args: str) -> subprocess.CompletedProcess[str]:
    env = {**own_environment(), "PATH": f"{repo['bin']}:{os.environ['PATH']}"}
    return subprocess.run(
        ["bash", str(SCRIPTS / name), *args],
        cwd=repo["work"],
        env=env,
        capture_output=True,
        text=True,
    )


def remote_pkgbuild(repo: dict[str, Path]) -> str:
    return git(repo["remote"], "show", "main:PKGBUILD")


def test_bump_writes_the_version_and_the_tarballs_checksum(repo: dict[str, Path]) -> None:
    result = run_script(repo, "bump_pkgbuild.sh", TAG)

    assert result.returncode == 0, result.stderr
    assert (repo["work"] / "PKGBUILD").read_text().strip() == expected_pkgbuild()


def test_bump_leaves_pkgbuild_alone_when_the_download_fails(repo: dict[str, Path]) -> None:
    result = run_script(repo, "bump_pkgbuild.sh", "movie-planner-v9.9.9")

    assert result.returncode != 0
    assert (repo["work"] / "PKGBUILD").read_text() == PKGBUILD


def test_sync_commits_and_pushes_the_bumped_pkgbuild(repo: dict[str, Path]) -> None:
    result = run_script(repo, "sync_pkgbuild.sh", TAG, "main")

    assert result.returncode == 0, result.stderr
    assert remote_pkgbuild(repo) == expected_pkgbuild()
    assert "[skip ci]" in git(repo["remote"], "log", "-1", "--format=%s", "main")


@pytest.mark.parametrize("tag", [TAG, "movie-planner-v9.9.9"], ids=["rejected", "no-tarball"])
def test_sync_warns_instead_of_failing_the_release(repo: dict[str, Path], tag: str) -> None:
    hook = repo["remote"] / "hooks" / "pre-receive"
    hook.write_text("#!/bin/sh\nexit 1\n")
    hook.chmod(hook.stat().st_mode | stat.S_IXUSR)

    result = run_script(repo, "sync_pkgbuild.sh", tag, "main")

    # The publish jobs `need` this one, and a stale PKGBUILD must not cost a release.
    assert result.returncode == 0, result.stderr
    assert "::warning" in result.stdout + result.stderr
    assert remote_pkgbuild(repo) == PKGBUILD.strip()
