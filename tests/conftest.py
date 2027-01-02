"""Runs before pytest collects any test module - Typer/rich forces styled
--help output whenever $GITHUB_ACTIONS is set (rich_utils.FORCE_TERMINAL),
even though CliRunner captures to a StringIO, not a real terminal. That
splits "--flag" text across ANSI escape codes and breaks any literal
substring check against --help output - only reproduces on CI, never
locally, since $GITHUB_ACTIONS isn't set there (issue #258).

This has to be a module-level statement, not a fixture: rich_utils reads
the env var once at import time, and by the time a fixture runs, Typer is
already imported and FORCE_TERMINAL already decided.
"""

import os

import pytest

os.environ.setdefault("_TYPER_FORCE_DISABLE_TERMINAL", "1")


@pytest.fixture(autouse=True)
def _isolated_home(
    tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A test that forgets `--config` must not find the developer's own config
    or database (#715). Child processes inherit this too.
    """
    home = tmp_path_factory.mktemp("home")
    monkeypatch.setenv("HOME", str(home))
    for name in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME"):
        monkeypatch.delenv(name, raising=False)
    for name in [n for n in os.environ if n.startswith(("MOVIE_PLANNER_", "PATHE_MAIL_IMPORT_"))]:
        monkeypatch.delenv(name)
