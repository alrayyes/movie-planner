"""An unexpected failure is one sentence on stderr, unless debugging is on."""

import importlib
import inspect
import io
import pkgutil
import sys
from pathlib import Path

import pytest

import movie_planner
from movie_planner import cli, errors, main
from movie_planner.errors import MoviePlannerError, run


def _boom() -> None:
    raise RuntimeError("the disk\nis full.")


def test_an_unexpected_error_is_one_sentence_on_stderr(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("MOVIE_PLANNER_DEBUG", raising=False)

    with pytest.raises(SystemExit) as exit_info:
        run(_boom, hint="run again with --debug")

    assert exit_info.value.code == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == (
        "Error: RuntimeError: the disk is full; run again with --debug to see the traceback.\n"
    )


def test_the_packages_own_errors_are_shown_without_a_class_name(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("MOVIE_PLANNER_DEBUG", raising=False)

    def _fail() -> None:
        raise MoviePlannerError("No such venue.")

    with pytest.raises(SystemExit):
        run(_fail, hint="H")

    assert capsys.readouterr().err == "Error: No such venue; H to see the traceback.\n"


def test_an_error_without_a_message_names_its_class(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("MOVIE_PLANNER_DEBUG", raising=False)

    def _fail() -> None:
        raise KeyError

    with pytest.raises(SystemExit):
        run(_fail, hint="H")

    assert capsys.readouterr().err == "Error: KeyError; H to see the traceback.\n"


@pytest.mark.parametrize("value", ["1", "true", "YES", "on"])
def test_the_debug_variable_lets_the_traceback_through(
    value: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MOVIE_PLANNER_DEBUG", value)

    with pytest.raises(RuntimeError):
        run(_boom, hint="H")


@pytest.mark.parametrize("value", ["", "0", "false"])
def test_a_false_debug_variable_keeps_the_sentence(
    value: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MOVIE_PLANNER_DEBUG", value)

    with pytest.raises(SystemExit):
        run(_boom, hint="H")


def _break_list(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, *flags: str) -> None:
    config = tmp_path / "config.toml"
    config.write_text(
        '[caldav]\nurl = "https://example.com/c/"\nusername = "u"\npassword = "p"\n'
        f'[omdb]\napi_key = "k"\n[storage]\ndb_path = "{tmp_path / "movies.db"}"\n'
    )

    def _fail(*args: object) -> None:
        raise RuntimeError("boom")

    monkeypatch.delenv("MOVIE_PLANNER_DEBUG", raising=False)
    monkeypatch.setattr("movie_planner.cli._open_store", _fail)
    monkeypatch.setattr(sys, "argv", ["movie-planner", *flags, "--config", str(config), "list"])


def test_the_command_reports_one_sentence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _break_list(monkeypatch, tmp_path)

    with pytest.raises(SystemExit) as exit_info:
        main()

    assert exit_info.value.code == 1
    assert capsys.readouterr().err == (
        "Error: RuntimeError: boom; run movie-planner --debug <command> to see the traceback.\n"
    )


def test_the_debug_flag_shows_the_traceback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _break_list(monkeypatch, tmp_path, "--debug")

    with pytest.raises(RuntimeError):
        main()


def test_the_debug_flag_does_not_outlive_its_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _break_list(monkeypatch, tmp_path, "--debug")
    with pytest.raises(RuntimeError):
        main()

    run(lambda: None, hint="H")

    assert errors._Debug.requested is False


def test_every_exception_in_the_package_shares_one_base_class() -> None:
    found: list[type[BaseException]] = []
    for module in pkgutil.walk_packages(movie_planner.__path__, "movie_planner."):
        for _, member in inspect.getmembers(importlib.import_module(module.name), inspect.isclass):
            if issubclass(member, BaseException) and member.__module__ == module.name:
                found.append(member)

    assert len(found) > 5
    assert [e.__name__ for e in found if not issubclass(e, MoviePlannerError)] == []


@pytest.mark.parametrize(
    ("module", "name"),
    [
        ("movie_planner.mail_import.cli", "app"),
        ("movie_planner.mail_import.pathe_translate", "_translate"),
    ],
)
def test_the_mail_tools_report_one_sentence(
    module: str, name: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("MOVIE_PLANNER_DEBUG", raising=False)
    monkeypatch.setattr(f"{module}.{name}", _boom)

    with pytest.raises(SystemExit):
        importlib.import_module(module).main()

    assert capsys.readouterr().err == (
        "Error: RuntimeError: the disk is full; set MOVIE_PLANNER_DEBUG=1 to see the traceback.\n"
    )


def test_only_the_final_full_stop_is_trimmed(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("MOVIE_PLANNER_DEBUG", raising=False)

    def _fail() -> None:
        raise MoviePlannerError("No screen called IMAX.")

    with pytest.raises(SystemExit):
        run(_fail, hint="H")

    assert capsys.readouterr().err == "Error: No screen called IMAX; H to see the traceback.\n"


def test_bad_envelope_json_is_reported_on_stderr(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO("not json\n"))

    with pytest.raises(SystemExit):
        importlib.import_module("movie_planner.mail_import.pathe_translate").main()

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("pathe-translate: invalid envelope JSON on stdin: ")


def test_the_hint_puts_debug_where_it_is_accepted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # `movie-planner list --debug` is a usage error: the flag goes first.
    seen: list[str] = []
    monkeypatch.setattr(cli, "run", lambda command, *, hint: seen.append(hint))

    cli.main()

    assert seen == ["run movie-planner --debug <command>"]
