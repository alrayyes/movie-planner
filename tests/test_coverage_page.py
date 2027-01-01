"""The published coverage report: readable on a phone and linked back."""

import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "coverage-page.py"

# The shape coverage.py writes.
PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta http-equiv="Content-Type" content="text/html; charset=utf-8">
    <title>Coverage report</title>
</head>
<body class="indexfile">
<header></header>
</body>
</html>
"""

VIEWPORT = '<meta name="viewport" content="width=device-width, initial-scale=1">'
BACK = '<nav style="margin:.5rem 1rem"><a href="../" style="color:inherit">All reports</a></nav>'
# coverage.py's sticky header has no `top`, so it sticks wherever the link pushes it.
STICKY = "<style>header.sticky{top:0}</style>"


def _run(folder: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(folder)], capture_output=True, text=True, check=False
    )


def test_every_page_gets_a_viewport_and_a_way_back(tmp_path: Path) -> None:
    for name in ("index.html", "z_cli_py.html"):
        (tmp_path / name).write_text(PAGE)

    assert _run(tmp_path).returncode == 0

    for name in ("index.html", "z_cli_py.html"):
        page = (tmp_path / name).read_text()
        assert page.index(VIEWPORT) < page.index("</head>")
        assert page.index(STICKY) < page.index("</head>")
        assert page.index('<body class="indexfile">') < page.index(BACK) < page.index("<header>")


def test_a_second_run_adds_nothing(tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text(PAGE)
    _run(tmp_path)
    once = (tmp_path / "index.html").read_text()

    _run(tmp_path)

    assert (tmp_path / "index.html").read_text() == once


def test_a_page_without_the_expected_markup_fails_the_build(tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text("<p>not a report</p>")

    result = _run(tmp_path)

    assert result.returncode != 0
    assert "index.html" in result.stderr


def test_an_empty_folder_fails_the_build(tmp_path: Path) -> None:
    assert _run(tmp_path).returncode != 0
