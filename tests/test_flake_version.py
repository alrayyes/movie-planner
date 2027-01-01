"""flake.nix takes its version from pyproject.toml, so a release can't leave it behind."""

import re
from pathlib import Path

FLAKE = (Path(__file__).resolve().parent.parent / "flake.nix").read_text()


def test_the_package_version_is_read_from_pyproject() -> None:
    assert "builtins.readFile ./pyproject.toml" in FLAKE
    assert not re.search(r'^ {8}version = "', FLAKE, re.MULTILINE)
