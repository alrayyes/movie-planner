from pathlib import Path

import pytest

from movie_planner.config import Config, ConfigError, default_config_path, load_config

VALID_CONFIG = """
[caldav]
url = "https://baikal.example.com/dav.php/calendars/moviewatcher/movies/"
username = "moviewatcher"
password = "hunter2"

[omdb]
api_key = "abc123"

[storage]
db_path = "~/.local/share/movie-planner/movies.db"
"""


def test_load_config_reads_all_fields(tmp_path: Path) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text(VALID_CONFIG)

    config = load_config(config_path)

    assert config.caldav_url == "https://baikal.example.com/dav.php/calendars/moviewatcher/movies/"
    assert config.caldav_username == "moviewatcher"
    assert config.caldav_password == "hunter2"
    assert config.omdb_api_key == "abc123"
    assert config.db_path == Path("~/.local/share/movie-planner/movies.db").expanduser()
    assert config.tmdb_api_key is None


def test_load_config_reads_the_optional_tmdb_section(tmp_path: Path) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text(
        VALID_CONFIG
        + """
[tmdb]
api_key = "tmdb-key-456"
"""
    )

    config = load_config(config_path)

    assert config.tmdb_api_key == "tmdb-key-456"


NAMESPACED_CONFIG = """
[movie_planner.caldav]
url = "https://baikal.example.com/dav.php/calendars/moviewatcher/movies/"
username = "moviewatcher"
password = "hunter2"

[movie_planner.omdb]
api_key = "abc123"

[movie_planner.storage]
db_path = "~/.local/share/movie-planner/movies.db"
"""


def test_load_config_reads_the_namespaced_shared_config_shape(tmp_path: Path) -> None:
    # issue #157: movie-planner and pathe-mail-import can share one
    # config file, each under its own top-level section.
    config_path = tmp_path / "config.toml"
    config_path.write_text(NAMESPACED_CONFIG)

    config = load_config(config_path)

    assert config.caldav_url == "https://baikal.example.com/dav.php/calendars/moviewatcher/movies/"
    assert config.omdb_api_key == "abc123"


def test_load_config_prefers_the_namespaced_section_when_both_are_present(
    tmp_path: Path,
) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text(VALID_CONFIG + "\n" + NAMESPACED_CONFIG.replace("abc123", "xyz789"))

    config = load_config(config_path)

    assert config.omdb_api_key == "xyz789"


def test_load_config_missing_file_raises_clear_error(tmp_path: Path) -> None:
    missing_path = tmp_path / "does-not-exist.toml"

    with pytest.raises(ConfigError, match=str(missing_path)):
        load_config(missing_path)


def test_load_config_invalid_toml_raises_clear_error(tmp_path: Path) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text("this is not [valid toml")

    with pytest.raises(ConfigError, match="not valid TOML"):
        load_config(config_path)


@pytest.mark.parametrize(
    ("removed_section", "missing_key"),
    [
        ("[caldav]", "caldav"),
        ("[omdb]", "omdb"),
        ("[storage]", "storage"),
    ],
)
def test_load_config_missing_section_names_it(
    tmp_path: Path, removed_section: str, missing_key: str
) -> None:
    # Drop the named section header and every key/value line under it.
    filtered = []
    in_removed_section = False
    for line in VALID_CONFIG.splitlines():
        if line.strip() == removed_section:
            in_removed_section = True
            continue
        if line.strip().startswith("[") and line.strip() != removed_section:
            in_removed_section = False
        if in_removed_section and "=" in line:
            continue
        filtered.append(line)
    config_path = tmp_path / "config.toml"
    config_path.write_text("\n".join(filtered))

    with pytest.raises(ConfigError, match=missing_key):
        load_config(config_path)


def test_load_config_section_not_a_table_raises_clear_error(tmp_path: Path) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text(
        """
        caldav = "oops, not a table"

        [omdb]
        api_key = "abc123"

        [storage]
        db_path = "~/.local/share/movie-planner/movies.db"
        """
    )

    with pytest.raises(ConfigError, match="caldav"):
        load_config(config_path)


@pytest.mark.parametrize(
    ("line_prefix", "dotted_path"),
    [
        ("url = ", "caldav.url"),
        ("username = ", "caldav.username"),
        ("db_path = ", "storage.db_path"),
    ],
)
def test_load_config_missing_key_within_section_names_dotted_path(
    tmp_path: Path, line_prefix: str, dotted_path: str
) -> None:
    filtered = "\n".join(
        line for line in VALID_CONFIG.splitlines() if not line.startswith(line_prefix)
    )
    config_path = tmp_path / "config.toml"
    config_path.write_text(filtered)

    with pytest.raises(ConfigError) as exc_info:
        load_config(config_path)

    assert str(exc_info.value) == f"config is missing required key '{dotted_path}'"


def test_load_config_default_path_uses_xdg_config_home(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    xdg_config_home = tmp_path / "xdg-config"
    config_dir = xdg_config_home / "movie-planner"
    config_dir.mkdir(parents=True)
    (config_dir / "config.toml").write_text(VALID_CONFIG)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(xdg_config_home))

    config = load_config()

    assert config.omdb_api_key == "abc123"


def test_default_config_path_falls_back_to_dot_config_when_xdg_unset(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)

    assert default_config_path() == Path("~/.config").expanduser() / "movie-planner" / "config.toml"


PASSWORD_COMMAND_CONFIG = """
[caldav]
url = "https://baikal.example.com/dav.php/calendars/moviewatcher/movies/"
username = "moviewatcher"
password_command = "printf hunter2"

[omdb]
api_key = "abc123"

[storage]
db_path = "~/.local/share/movie-planner/movies.db"
"""


def test_load_config_runs_password_command(tmp_path: Path) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text(PASSWORD_COMMAND_CONFIG)

    config = load_config(config_path)

    assert config.caldav_password == "hunter2"


def test_load_config_password_command_strips_one_trailing_newline(tmp_path: Path) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text(PASSWORD_COMMAND_CONFIG.replace('"printf hunter2"', '"echo hunter2"'))

    config = load_config(config_path)

    assert config.caldav_password == "hunter2"


def test_a_password_command_wins_over_a_written_password(tmp_path: Path) -> None:
    text = VALID_CONFIG.replace(
        'password = "hunter2"', 'password = "stale"\npassword_command = "printf fresh"'
    )

    assert _load(tmp_path, text).caldav_password == "fresh"


def test_load_config_missing_password_names_both_options(tmp_path: Path) -> None:
    filtered = "\n".join(
        line for line in VALID_CONFIG.splitlines() if not line.startswith("password = ")
    )
    config_path = tmp_path / "config.toml"
    config_path.write_text(filtered)

    with pytest.raises(ConfigError) as exc_info:
        load_config(config_path)

    assert str(exc_info.value) == (
        "config is missing required key 'caldav.password' (or 'caldav.password_command')"
    )


def test_load_config_password_command_with_no_output_resolves_to_empty_password(
    tmp_path: Path,
) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text(PASSWORD_COMMAND_CONFIG.replace('"printf hunter2"', '"true"'))

    config = load_config(config_path)

    assert config.caldav_password == ""


def test_load_config_password_command_failure_raises_clear_error(tmp_path: Path) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text(PASSWORD_COMMAND_CONFIG.replace('"printf hunter2"', '"false"'))

    with pytest.raises(ConfigError, match="password_command"):
        load_config(config_path)


def _load(tmp_path: Path, text: str) -> Config:
    config_path = tmp_path / "config.toml"
    config_path.write_text(text)
    return load_config(config_path)


def test_load_config_reads_the_omdb_key_from_a_command(tmp_path: Path) -> None:
    text = VALID_CONFIG.replace('api_key = "abc123"', 'api_key_command = "printf from-command"')

    assert _load(tmp_path, text).omdb_api_key == "from-command"


def test_load_config_reads_the_tmdb_key_from_a_command(tmp_path: Path) -> None:
    text = VALID_CONFIG + '\n[tmdb]\napi_key_command = "printf tmdb-from-command"\n'

    assert _load(tmp_path, text).tmdb_api_key == "tmdb-from-command"


def test_an_api_key_command_wins_over_a_written_key(tmp_path: Path) -> None:
    text = VALID_CONFIG.replace(
        'api_key = "abc123"', 'api_key = "abc123"\napi_key_command = "printf from-command"'
    )

    assert _load(tmp_path, text).omdb_api_key == "from-command"


def test_a_failing_api_key_command_names_the_setting(tmp_path: Path) -> None:
    text = VALID_CONFIG.replace('api_key = "abc123"', 'api_key_command = "false"')

    with pytest.raises(ConfigError, match=r"^omdb\.api_key_command failed: "):
        _load(tmp_path, text)


@pytest.mark.parametrize("command", ["", "printf 'unclosed"])
def test_a_command_that_cannot_be_parsed_is_a_config_error(tmp_path: Path, command: str) -> None:
    text = VALID_CONFIG.replace('api_key = "abc123"', f'api_key_command = "{command}"')

    with pytest.raises(ConfigError, match=r"^omdb\.api_key_command failed: "):
        _load(tmp_path, text)


def test_load_config_without_any_omdb_key_names_both_options(tmp_path: Path) -> None:
    text = VALID_CONFIG.replace('api_key = "abc123"', "")

    with pytest.raises(ConfigError) as exc_info:
        _load(tmp_path, text)

    assert str(exc_info.value) == (
        "config is missing required key 'omdb.api_key' (or 'omdb.api_key_command')"
    )


def test_a_tmdb_key_command_that_cannot_run_names_the_setting(tmp_path: Path) -> None:
    text = VALID_CONFIG + '\n[tmdb]\napi_key_command = "/no/such/command"\n'

    with pytest.raises(ConfigError, match=r"^tmdb\.api_key_command failed: "):
        _load(tmp_path, text)
