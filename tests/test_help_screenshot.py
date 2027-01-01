"""The README's help screenshot shows the tool, not the machine that drew it."""

import html
import re
from pathlib import Path

import pytest

SVG = Path(__file__).resolve().parent.parent / "docs" / "img" / "help.svg"


def _text() -> str:
    pieces = re.findall(r"<text[^>]*>([^<]*)</text>", SVG.read_text(encoding="utf-8"))
    return html.unescape("".join(pieces)).replace("\xa0", " ")


def test_the_screenshot_shows_the_help() -> None:
    assert "Usage: movie-planner [OPTIONS] COMMAND" in _text()


@pytest.mark.parametrize("noise", ["file://", "/home/", "Building", "Installed", "uv run"])
def test_the_screenshot_has_no_build_lines_or_local_paths(noise: str) -> None:
    assert noise not in _text()
