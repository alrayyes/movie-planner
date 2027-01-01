"""Redraw the README's `movie-planner --help` screenshot: docs/img/help.svg."""

import io
import os
import subprocess
from pathlib import Path

from rich.console import Console
from rich.text import Text

WIDTH = 100
SVG = Path(__file__).resolve().parent.parent / "docs" / "img" / "help.svg"


def main() -> None:
    # The installed entry point, so no `uv run` build lines get captured.
    env = {"PATH": os.environ["PATH"], "TERMINAL_WIDTH": str(WIDTH), "FORCE_COLOR": "1"}
    result = subprocess.run(
        ["movie-planner", "--help"], capture_output=True, text=True, check=True, env=env
    )
    console = Console(record=True, width=WIDTH, file=io.StringIO())
    console.print(Text.from_ansi(result.stdout.rstrip()))
    svg = console.export_svg(title="movie-planner --help")
    # Thousands of entities trip up SVG tools; the literal character draws the same.
    SVG.write_text(svg.replace("&#160;", "\xa0"), encoding="utf-8")


if __name__ == "__main__":
    main()
