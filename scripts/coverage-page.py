"""Add a viewport and a link to the reports index to coverage.py's HTML report."""

import pathlib
import re
import sys

VIEWPORT = '<meta name="viewport" content="width=device-width, initial-scale=1">'
# coverage.py's sticky header has no `top`, so without one it sticks wherever
# the link pushes it. The link inherits its colour to stay readable in dark mode.
STICKY = "<style>header.sticky{top:0}</style>"
BACK = '<nav style="margin:.5rem 1rem"><a href="../" style="color:inherit">All reports</a></nav>'


def patch(page: str) -> str | None:
    """The page with both added, or None if it isn't shaped like a report."""
    if VIEWPORT in page:
        return page
    body = re.search(r"<body[^>]*>", page)
    if body is None or "</head>" not in page:
        return None
    page = page[: body.end()] + "\n" + BACK + page[body.end() :]
    return page.replace("</head>", f"    {VIEWPORT}\n    {STICKY}\n</head>", 1)


def main(folder: pathlib.Path) -> None:
    files = sorted(folder.glob("*.html"))
    if not files:
        sys.exit(f"no HTML report in {folder}")
    for file in files:
        patched = patch(file.read_text(encoding="utf-8"))
        if patched is None:
            sys.exit(f"{file.name} doesn't look like a coverage page")
        file.write_text(patched, encoding="utf-8")


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]))
