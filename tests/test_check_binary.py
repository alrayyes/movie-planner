import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent.parent / "scripts" / "check-binary.sh"


def check(tmp_path: Path, listing: str | None, installed: bool = False) -> int:
    """Run the script against stand-ins for the build stage's python and viewer."""
    viewer = "exit 1" if listing is None else f'printf "%s\\n" "{listing}"'
    for name, body in (("python", f"exit {0 if installed else 1}"), ("pyi-archive_viewer", viewer)):
        tool = tmp_path / name
        tool.write_text(f"#!/bin/sh\n{body}\n")
        tool.chmod(0o755)
    env = os.environ | {"PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}"}
    return subprocess.run(["bash", str(SCRIPT), "/dist/movie-planner"], env=env).returncode


OWN = " 'movie_planner.cli'"


def test_a_binary_with_only_the_project_passes(tmp_path: Path) -> None:
    assert check(tmp_path, OWN) == 0


@pytest.mark.parametrize("module", ["_pytest.main", "mypy", "vulture.core", "coverage"])
def test_a_development_tool_in_the_binary_fails(tmp_path: Path, module: str) -> None:
    assert check(tmp_path, f"{OWN}\n '{module}'") == 1


def test_installed_development_dependencies_fail(tmp_path: Path) -> None:
    assert check(tmp_path, OWN, installed=True) == 1


@pytest.mark.parametrize("listing", [None, "", "Traceback (most recent call last):"])
def test_a_listing_that_cannot_be_read_fails(tmp_path: Path, listing: str | None) -> None:
    assert check(tmp_path, listing) == 1
