"""Loads the TOML config: CalDAV credentials, the OMDb API key, and the
local SQLite database path.
"""

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

from movie_planner.errors import MoviePlannerError
from movie_planner.secret_value import read_secret


class ConfigError(MoviePlannerError):
    """Raised for anything wrong with the config file - missing file,
    invalid TOML, or a missing required key. The message is shown to the
    user as-is, so it names the file and the problem in plain language.
    """


@dataclass(frozen=True)
class Config:
    caldav_url: str
    caldav_username: str
    caldav_password: str
    omdb_api_key: str
    db_path: Path
    # Optional (issue #236), unlike omdb_api_key above: trailer lookup is
    # best-effort extra, not something every install needs to configure
    # before the tool works at all.
    tmdb_api_key: str | None = None


def default_config_path() -> Path:
    xdg_config_home = os.environ.get("XDG_CONFIG_HOME") or "~/.config"
    return Path(xdg_config_home).expanduser() / "movie-planner" / "config.toml"


def _require(table: dict[str, object], key: str, dotted_path: str) -> object:
    if key not in table:
        raise ConfigError(f"config is missing required key '{dotted_path}'")
    return table[key]


def _require_table(data: dict[str, object], key: str) -> dict[str, object]:
    value = _require(data, key, key)
    if not isinstance(value, dict):
        raise ConfigError(f"config's '{key}' section must be a table")
    return value


def _require_secret(table: dict[str, object], key: str, dotted_path: str) -> str:
    value = read_secret(table, key, dotted_path, ConfigError)
    if value is None:
        raise ConfigError(
            f"config is missing required key '{dotted_path}' (or '{dotted_path}_command')"
        )
    return value


def load_config(path: Path | None = None) -> Config:
    config_path = path or default_config_path()

    if not config_path.is_file():
        raise ConfigError(f"no config file found at {config_path}")

    try:
        with config_path.open("rb") as f:
            data = tomllib.load(f)
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"{config_path} is not valid TOML: {e}") from e

    # issue #157: a config file shared with pathe-mail-import puts
    # movie-planner's own settings under a [movie_planner] table
    # instead of at the top level. Prefer that when it's there; fall
    # back to the original top-level shape so an existing config file
    # keeps working unchanged.
    namespaced = data.get("movie_planner")
    if isinstance(namespaced, dict):
        data = namespaced

    caldav = _require_table(data, "caldav")
    omdb = _require_table(data, "omdb")
    storage = _require_table(data, "storage")
    # Optional table (issue #236) - a config file with no [tmdb] section
    # at all just means no trailer lookups, not a config error.
    tmdb = data.get("tmdb")
    tmdb_api_key = (
        read_secret(tmdb, "api_key", "tmdb.api_key", ConfigError) or None
        if isinstance(tmdb, dict)
        else None
    )

    return Config(
        caldav_url=str(_require(caldav, "url", "caldav.url")),
        caldav_username=str(_require(caldav, "username", "caldav.username")),
        caldav_password=_require_secret(caldav, "password", "caldav.password"),
        omdb_api_key=_require_secret(omdb, "api_key", "omdb.api_key"),
        db_path=Path(str(_require(storage, "db_path", "storage.db_path"))).expanduser(),
        tmdb_api_key=tmdb_api_key,
    )
