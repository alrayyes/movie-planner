"""Public text explains itself: a bare `#123` is dead text off GitHub."""

import re
import subprocess  # nosec B404
from pathlib import Path
from typing import Any

import typer

from movie_planner.bug_report import build_bug_report
from movie_planner.cli import app
from movie_planner.config import Config
from movie_planner.mail_import.cli import app as mail_app
from movie_planner.store import Store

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
    walk(typer.main.get_command(mail_app), "pathe-mail-import")

    assert found == []


def test_bug_report_cites_no_tickets(tmp_path: Path) -> None:
    cfg = Config(
        caldav_url="https://baikal.example.com/calendars/movies/",
        caldav_username="moviewatcher",
        caldav_password="password",  # nosec B106
        omdb_api_key="key",
        db_path=tmp_path / "movies.db",
        tmdb_api_key=None,
    )

    report = build_bug_report(cfg, Store(cfg.db_path))

    assert _TICKET.search(report) is None
