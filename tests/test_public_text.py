"""Public text explains itself: a bare `#123` is dead text off GitHub."""

import re
import subprocess  # nosec B404
from pathlib import Path
from typing import Any

import typer

from movie_planner.cli import app

ROOT = Path(__file__).resolve().parent.parent

# A ticket number, a private forge link, or a source file nobody reading can open.
_TICKET = re.compile(r"#\d+\b|/(?:issues|pull)/\d+|git\.higherlearning\.eu")
_SOURCE = re.compile(r"\b\w+\.py\b|design\.md|tasks\.md")


def _public_docs() -> list[Path]:
    # The changelog is release-please's, and openspec/ and .claude/ are working notes.
    tracked = subprocess.run(  # nosec B603 B607
        ["git", "ls-files", "*.md"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.split()
    private = ("CHANGELOG.md", "openspec/", ".claude/")
    return [ROOT / name for name in tracked if not name.startswith(private)]


def test_public_docs_cite_no_tickets() -> None:
    found = [
        f"{path.relative_to(ROOT)}: {match[0]}"
        for path in _public_docs()
        for match in _TICKET.finditer(path.read_text())
    ]

    assert found == []


def test_help_text_cites_no_tickets_or_source_files() -> None:
    found: list[str] = []

    def walk(command: Any, name: str) -> None:
        texts = [command.help or ""]
        texts += [getattr(param, "help", None) or "" for param in command.params]
        found.extend(
            f"{name}: {match[0]}"
            for text in texts
            for pattern in (_TICKET, _SOURCE)
            for match in pattern.finditer(text)
        )
        # Typer vendors click, so a group is recognised by its commands.
        for child_name, child in getattr(command, "commands", {}).items():
            walk(child, f"{name} {child_name}")

    walk(typer.main.get_command(app), "movie-planner")

    assert found == []
