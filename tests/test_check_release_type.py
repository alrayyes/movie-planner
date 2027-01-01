"""scripts/check_release_type.py: `fix:` and `feat:` cut a release, so one that
only touches CI or tests releases nothing a user would get.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "check_release_type.py"


def own_environment() -> dict[str, str]:
    """Without the GIT_* variables a hook passes down."""
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def run(cwd: Path, *args: str, stdin: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=cwd,
        input=stdin,
        env=own_environment(),
        capture_output=True,
        text=True,
    )


def git(cwd: Path, *args: str) -> str:
    command = ["git", "-c", "user.name=x", "-c", "user.email=x@x", *args]
    return subprocess.run(
        command, cwd=cwd, check=True, env=own_environment(), capture_output=True, text=True
    ).stdout.strip()


def write(cwd: Path, path: str, text: str = "x\n") -> None:
    (cwd / path).parent.mkdir(parents=True, exist_ok=True)
    (cwd / path).write_text(text)
    git(cwd, "add", path)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "commit", "-q", "--allow-empty", "-m", "chore: init")
    return tmp_path


@pytest.mark.parametrize(
    ("subject", "files", "suggested"),
    [
        ("fix: flaky test", ["tests/test_a.py"], "test:"),
        ("feat(ci): add a job", [".github/workflows/ci.yml", "lefthook.yml"], "ci:"),
        ("fix!: lint", ["scripts/lint-prose.sh", "tests/test_a.py"], "ci:"),
        ("fix: bump the linter", ["docker/vale/Dockerfile"], "ci:"),
    ],
)
def test_a_release_type_on_ci_or_tests_only_is_rejected(
    tmp_path: Path, subject: str, files: list[str], suggested: str
) -> None:
    result = run(tmp_path, "title", subject, stdin="\n".join(files))

    assert result.returncode == 1
    assert suggested in result.stderr


@pytest.mark.parametrize(
    ("subject", "files"),
    [
        ("fix: a bug", ["src/movie_planner/cli.py", "tests/test_cli.py"]),
        ("fix: base image", ["Dockerfile"]),
        ("fix: binary build", ["scripts/build-binary.sh"]),
        ("fix: man pages", ["scripts/generate-man.sh"]),
        ("fix(deps): bump", ["uv.lock"]),
        ("test: more", ["tests/test_a.py"]),
        ("ci: faster", [".github/workflows/ci.yml"]),
        ("fix: nothing listed", []),
    ],
)
def test_other_commits_pass(tmp_path: Path, subject: str, files: list[str]) -> None:
    result = run(tmp_path, "title", subject, stdin="\n".join(files))

    assert result.returncode == 0, result.stderr


def test_the_hook_reads_the_staged_files(repo: Path) -> None:
    write(repo, "tests/test_a.py")
    write(repo, "message", "fix: flaky test\n")
    git(repo, "reset", "-q", "message")

    assert run(repo, "hook", "message").returncode == 1

    write(repo, "src/a.py")
    assert run(repo, "hook", "message").returncode == 0


def test_the_hook_allows_amending_a_fix_with_a_test(repo: Path) -> None:
    write(repo, "src/a.py")
    git(repo, "commit", "-q", "-m", "fix: a bug")
    write(repo, "tests/test_a.py")
    (repo / "message").write_text("fix: a bug\n\n# comment\n")

    assert run(repo, "hook", "message").returncode == 0


def test_the_range_check_names_the_offending_commit(repo: Path) -> None:
    base = git(repo, "rev-parse", "HEAD")
    write(repo, "src/a.py")
    git(repo, "commit", "-q", "-m", "fix: a bug")
    assert run(repo, "range", base, "HEAD").returncode == 0

    write(repo, "tests/test_a.py")
    git(repo, "commit", "-q", "-m", "fix: flaky test")
    result = run(repo, "range", base, "HEAD")

    assert result.returncode == 1
    assert "fix: flaky test" in result.stderr


@pytest.mark.parametrize(
    ("path", "command"),
    [
        ("lefthook.yml", "check_release_type.py hook"),
        (".github/workflows/ci.yml", "check_release_type.py range"),
        (".github/workflows/pr-title.yml", 'check-release-type.py" title'),
    ],
)
def test_the_check_is_wired_in(path: str, command: str) -> None:
    assert command in (ROOT / path).read_text()


def test_a_file_name_with_a_space_is_one_file(tmp_path: Path) -> None:
    result = run(tmp_path, "title", "fix: x", stdin="tests/my file.txt\n")

    assert result.returncode == 1


def test_the_hook_counts_both_ends_of_a_rename(repo: Path) -> None:
    write(repo, "src/a.py", "a = 1\n")
    git(repo, "commit", "-q", "-m", "chore: add")
    (repo / "tests").mkdir()
    git(repo, "mv", "src/a.py", "tests/a.py")
    (repo / "message").write_text("fix: move\n")

    assert run(repo, "hook", "message").returncode == 0


def test_the_title_step_uses_the_current_base_and_fails_on_a_broken_listing() -> None:
    workflow = (ROOT / ".github/workflows/pr-title.yml").read_text()

    # pull_request_target's GITHUB_SHA is the base branch's tip; the event's
    # base.sha can predate the script. `shell: bash` is what sets pipefail.
    assert "check_release_type.py?ref=$GITHUB_SHA" in workflow
    assert "shell: bash" in workflow
