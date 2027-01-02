import json
import sys
import tomllib
from datetime import UTC, datetime, timedelta
from pathlib import Path

import jsonschema
import pytest
import typer
from typer.testing import CliRunner

from movie_planner.mail_import.cli import app
from movie_planner.mail_import.mbox_client import MboxMailClient

runner = CliRunner()


def _spy_fetch(
    captured: dict[str, object],
) -> object:
    original_fetch = MboxMailClient.fetch

    def spy_fetch(self: MboxMailClient, domains: list[str], **kwargs: object) -> list[str]:
        captured.update(kwargs)
        return list(original_fetch(self, domains, **kwargs))  # type: ignore[arg-type]

    return spy_fetch


def test_help() -> None:
    result = runner.invoke(app, ["--help"])

    assert result.exit_code == 0


def test_init_non_interactive_with_all_flags_writes_config(tmp_path: Path) -> None:
    config_path = tmp_path / "config.toml"

    result = runner.invoke(
        app,
        [
            "init",
            "--config",
            str(config_path),
            "--source",
            "imap",
            "--imap-host",
            "127.0.0.1",
            "--imap-port",
            "1143",
            "--imap-username",
            "me@example.com",
            "--imap-password-command",
            "printf hunter2",
        ],
    )

    assert result.exit_code == 0, result.output
    data = tomllib.loads(config_path.read_text())["mail_import"]
    assert data["mail"]["source"] == "imap"
    assert data["mail"]["imap"]["host"] == "127.0.0.1"
    assert data["mail"]["imap"]["port"] == 1143
    assert data["mail"]["imap"]["password_command"] == "printf hunter2"
    assert "password" not in data["mail"]["imap"]
    assert data["chains"][0]["sender_domain"] == "service.pathe.nl"
    assert data["chains"][0]["translate"] == "pathe-translate"


def test_init_non_interactive_mbox_source(tmp_path: Path) -> None:
    config_path = tmp_path / "config.toml"
    mbox_path = tmp_path / "INBOX"

    result = runner.invoke(
        app,
        ["init", "--config", str(config_path), "--source", "mbox", "--mbox-path", str(mbox_path)],
    )

    assert result.exit_code == 0, result.output
    data = tomllib.loads(config_path.read_text())["mail_import"]
    assert data["mail"]["source"] == "mbox"
    assert data["mail"]["mbox"]["path"] == str(mbox_path)


def test_init_non_interactive_maildir_source(tmp_path: Path) -> None:
    config_path = tmp_path / "config.toml"
    maildir_path = tmp_path / "Archive"

    result = runner.invoke(
        app,
        [
            "init",
            "--config",
            str(config_path),
            "--source",
            "maildir",
            "--maildir-path",
            str(maildir_path),
        ],
    )

    assert result.exit_code == 0, result.output
    data = tomllib.loads(config_path.read_text())["mail_import"]
    assert data["mail"]["source"] == "maildir"
    assert data["mail"]["maildir"]["path"] == str(maildir_path)


def test_init_non_interactive_missing_required_value_fails_clearly(tmp_path: Path) -> None:
    config_path = tmp_path / "config.toml"

    result = runner.invoke(app, ["init", "--config", str(config_path), "--source", "imap"])

    assert result.exit_code != 0
    assert "--imap-host" in result.output
    assert not config_path.exists()


def test_init_refuses_to_overwrite_without_force(tmp_path: Path) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text("existing content")

    result = runner.invoke(
        app,
        [
            "init",
            "--config",
            str(config_path),
            "--source",
            "mbox",
            "--mbox-path",
            str(tmp_path / "INBOX"),
        ],
    )

    assert result.exit_code != 0
    assert config_path.read_text() == "existing content"


def test_init_force_overwrites(tmp_path: Path) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text("existing content")

    result = runner.invoke(
        app,
        [
            "init",
            "--config",
            str(config_path),
            "--force",
            "--source",
            "mbox",
            "--mbox-path",
            str(tmp_path / "INBOX"),
        ],
    )

    assert result.exit_code == 0, result.output
    assert "existing content" not in config_path.read_text()


def test_init_interactive_prompts_for_missing_values(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config_path = tmp_path / "config.toml"
    monkeypatch.setattr("movie_planner.mail_import.cli._is_interactive", lambda: True)
    monkeypatch.setattr("movie_planner.mail_import.cli.getpass.getpass", lambda prompt: "hunter2")

    result = runner.invoke(
        app,
        ["init", "--config", str(config_path)],
        # source, host, port(default), username, use-password-command?(no), sender_domain(default), translate(default)
        input="imap\n127.0.0.1\n\nme@example.com\nn\n\n\n",
    )

    assert result.exit_code == 0, result.output
    # The actual prompt text shown for a field with no default (host) and
    # one with a default (port) - not just that *a* value was accepted.
    assert "IMAP host" in result.output
    assert "IMAP port" in result.output
    data = tomllib.loads(config_path.read_text())["mail_import"]
    assert data["mail"]["source"] == "imap"
    assert data["mail"]["imap"]["host"] == "127.0.0.1"
    assert data["mail"]["imap"]["port"] == 993
    assert data["mail"]["imap"]["password"] == "hunter2"
    assert data["chains"][0]["sender_domain"] == "service.pathe.nl"


def test_init_interactive_empty_confirm_answer_defaults_to_no_and_uses_getpass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # An empty answer (just pressing enter) at "use a password command?"
    # has to accept the default (False) rather than re-prompting or
    # defaulting to yes - this is the one thing distinguishing
    # default=False from default=None/True on that confirm() call, and
    # from omitting the answer entirely (which the "n" case above
    # can't tell apart from a real "no").
    config_path = tmp_path / "config.toml"
    monkeypatch.setattr("movie_planner.mail_import.cli._is_interactive", lambda: True)
    captured_prompt: dict[str, str] = {}

    def fake_getpass(prompt: str) -> str:
        captured_prompt["prompt"] = prompt
        return "hunter2"

    monkeypatch.setattr("movie_planner.mail_import.cli.getpass.getpass", fake_getpass)

    result = runner.invoke(
        app,
        ["init", "--config", str(config_path)],
        input="imap\n127.0.0.1\n\nme@example.com\n\n\n\n",
    )

    assert result.exit_code == 0, result.output
    # The full prompt line, suffix included - a plain substring check
    # would still match even if the text itself were wrapped in extra
    # characters (mutmut's own "XX...XX" mutation technique), since the
    # original text stays a substring of the wrapped version.
    assert (
        "Use a password command (e.g. a password manager CLI) instead of typing "
        "the password? [y/N]: "
    ) in result.output
    assert captured_prompt["prompt"] == "IMAP password (not echoed): "
    data = tomllib.loads(config_path.read_text())["mail_import"]
    assert data["mail"]["imap"]["password"] == "hunter2"
    assert "password_command" not in data["mail"]["imap"]


def test_init_interactive_password_command_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config_path = tmp_path / "config.toml"
    monkeypatch.setattr("movie_planner.mail_import.cli._is_interactive", lambda: True)

    result = runner.invoke(
        app,
        ["init", "--config", str(config_path)],
        input="imap\n127.0.0.1\n\nme@example.com\ny\npass show imap\n\n\n",
    )

    assert result.exit_code == 0, result.output
    # The full prompt line, suffix included - same reasoning as the
    # confirm() prompt check above.
    assert "Password command: pass show imap" in result.output
    data = tomllib.loads(config_path.read_text())["mail_import"]
    assert data["mail"]["imap"]["password_command"] == "pass show imap"
    assert "password" not in data["mail"]["imap"]


def test_init_non_interactive_imap_without_password_fails_with_exact_message(
    tmp_path: Path,
) -> None:
    config_path = tmp_path / "config.toml"

    result = runner.invoke(
        app,
        [
            "init",
            "--config",
            str(config_path),
            "--source",
            "imap",
            "--imap-host",
            "127.0.0.1",
            "--imap-username",
            "me@example.com",
        ],
    )

    assert result.exit_code == 1, result.output
    assert (
        "No --imap-password-command given and not running interactively; pass it "
        "explicitly (the literal password is never accepted as a flag)."
    ) in result.output


def test_init_adds_its_section_to_an_existing_shared_config_without_force(
    tmp_path: Path,
) -> None:
    # issue #157: movie-planner already wrote its own section to this
    # file - adding pathe-mail-import's shouldn't need --force.
    config_path = tmp_path / "config.toml"
    config_path.write_text('[movie_planner]\ncaldav_url = "https://example.com"\n')

    result = runner.invoke(
        app,
        [
            "init",
            "--config",
            str(config_path),
            "--source",
            "mbox",
            "--mbox-path",
            str(tmp_path / "INBOX"),
        ],
    )

    assert result.exit_code == 0, result.output
    text = config_path.read_text()
    assert 'caldav_url = "https://example.com"' in text
    data = tomllib.loads(text)
    assert data["mail_import"]["mail"]["source"] == "mbox"


# --- fetch: task groups 3-4 ---

FIXTURE_MBOX = Path(__file__).parent / "fixtures" / "sample.mbox"

_SELECTIVE_SCRIPT = """\
import json
import sys

envelope = json.load(sys.stdin)
if "confirmation" not in envelope["subject"].lower():
    print(f"not a booking: {envelope['subject']}", file=sys.stderr)
    sys.exit(1)
print(json.dumps({{"title": envelope["subject"], "date": "2026-07-04", "medium": "cinema"}}))
"""


def _mbox_config(
    tmp_path: Path, translate: str, *, sender_domain: str = "example-chain.com"
) -> Path:
    config_path = tmp_path / "config.toml"
    config_path.write_text(
        f"""\
[mail]
source = "mbox"

[mail.mbox]
path = "{FIXTURE_MBOX}"

[[chains]]
sender_domain = "{sender_domain}"
translate = "{translate}"
"""
    )
    return config_path


def _selective_translate_script(tmp_path: Path) -> str:
    script_path = tmp_path / "fake-translate.py"
    script_path.write_text(_SELECTIVE_SCRIPT.replace("{{", "{").replace("}}", "}"))
    return f"{sys.executable} {script_path}"


def test_fetch_writes_recognized_rows_and_reports_unrecognized(tmp_path: Path) -> None:
    # Both fixture senders configured, so both get fetched; the
    # translate script itself only recognizes ones with "confirmation"
    # in the subject - the newsletter, same as a real chain sending
    # both booking confirmations and marketing mail, ends up in the
    # review table rather than being excluded from the fetch entirely.
    translate = _selective_translate_script(tmp_path)
    config_path = tmp_path / "config.toml"
    config_path.write_text(
        f"""\
[mail]
source = "mbox"

[mail.mbox]
path = "{FIXTURE_MBOX}"

[[chains]]
sender_domain = "example-chain.com"
translate = "{translate}"

[[chains]]
sender_domain = "unrelated-sender.com"
translate = "{translate}"
"""
    )
    output_path = tmp_path / "import.json"

    result = runner.invoke(
        app, ["fetch", "--config", str(config_path), "--output", str(output_path)]
    )

    assert result.exit_code == 0, result.output
    rows = json.loads(output_path.read_text())
    assert len(rows) == 2
    assert {row["title"] for row in rows} == {
        "Your booking confirmation",
        "A second booking confirmation",
    }
    assert all(row["source"] == "example-chain.com" for row in rows)
    assert "1 email(s) not recognized" in result.output
    assert "unrelated-sender.com" in result.output
    assert "This week in cinema" in result.output


def test_fetch_with_no_matches_writes_an_empty_array(tmp_path: Path) -> None:
    translate = _selective_translate_script(tmp_path)
    config_path = tmp_path / "config.toml"
    config_path.write_text(
        f"""\
[mail]
source = "mbox"

[mail.mbox]
path = "{FIXTURE_MBOX}"

[[chains]]
sender_domain = "nobody-sends-from-here.example"
translate = "{translate}"
"""
    )
    output_path = tmp_path / "import.json"

    result = runner.invoke(
        app, ["fetch", "--config", str(config_path), "--output", str(output_path)]
    )

    assert result.exit_code == 0, result.output
    assert json.loads(output_path.read_text()) == []


def test_fetch_invalid_config_fails_clearly(tmp_path: Path) -> None:
    result = runner.invoke(app, ["fetch", "--config", str(tmp_path / "does-not-exist.toml")])

    assert result.exit_code != 0


def test_fetch_output_validates_against_movies_schema(tmp_path: Path) -> None:
    schema_path = Path(__file__).parent.parent / "examples" / "movies.schema.json"
    schema = json.loads(schema_path.read_text())

    translate = _selective_translate_script(tmp_path)
    config_path = _mbox_config(tmp_path, translate)
    output_path = tmp_path / "import.json"

    result = runner.invoke(
        app, ["fetch", "--config", str(config_path), "--output", str(output_path)]
    )

    assert result.exit_code == 0, result.output
    rows = json.loads(output_path.read_text())
    jsonschema.validate(rows, schema)


def test_fetch_run_twice_against_an_unchanged_mailbox_is_identical(tmp_path: Path) -> None:
    translate = _selective_translate_script(tmp_path)
    config_path = _mbox_config(tmp_path, translate)
    first_output = tmp_path / "first.json"
    second_output = tmp_path / "second.json"

    first = runner.invoke(
        app, ["fetch", "--config", str(config_path), "--output", str(first_output)]
    )
    second = runner.invoke(
        app, ["fetch", "--config", str(config_path), "--output", str(second_output)]
    )

    assert first.exit_code == 0, first.output
    assert second.exit_code == 0, second.output
    assert first_output.read_text() == second_output.read_text()


# --- --envelopes-only / piped composition: task group 8 ---


def test_fetch_envelopes_only_prints_one_json_line_per_message_no_output_file(
    tmp_path: Path,
) -> None:
    config_path = _mbox_config(tmp_path, "irrelevant - not dispatched in this mode")
    output_path = tmp_path / "import.json"

    result = runner.invoke(
        app,
        ["fetch", "--config", str(config_path), "--output", str(output_path), "--envelopes-only"],
    )

    assert result.exit_code == 0, result.output
    assert not output_path.exists()
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    assert len(lines) == 2
    envelopes = [json.loads(line) for line in lines]
    assert {e["subject"] for e in envelopes} == {
        "Your booking confirmation",
        "A second booking confirmation",
    }
    assert all({"from", "subject", "date", "body"} <= e.keys() for e in envelopes)


# --- mail.mbox.extra_paths: issue #188 ---


def test_fetch_scans_extra_mbox_paths_too(tmp_path: Path) -> None:
    archive_fixture = Path(__file__).parent / "fixtures" / "sample_archive.mbox"
    config_path = tmp_path / "config.toml"
    config_path.write_text(
        f"""\
[mail]
source = "mbox"

[mail.mbox]
path = "{FIXTURE_MBOX}"
extra_paths = ["{archive_fixture}"]

[[chains]]
sender_domain = "example-chain.com"
translate = "irrelevant - not dispatched in this mode"
"""
    )

    result = runner.invoke(app, ["fetch", "--config", str(config_path), "--envelopes-only"])

    assert result.exit_code == 0, result.output
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    envelopes = [json.loads(line) for line in lines]
    subjects = [e["subject"] for e in envelopes]
    # The archive-only booking is present, and the message shared by
    # both files (same Message-ID) isn't double-counted.
    assert "An archived booking confirmation" in subjects
    assert subjects.count("Your booking confirmation") == 1
    assert len(subjects) == 3


def test_fetch_envelopes_only_with_no_matches_prints_nothing(tmp_path: Path) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text(
        f"""\
[mail]
source = "mbox"

[mail.mbox]
path = "{FIXTURE_MBOX}"

[[chains]]
sender_domain = "nobody-sends-from-here.example"
translate = "irrelevant"
"""
    )

    result = runner.invoke(app, ["fetch", "--config", str(config_path), "--envelopes-only"])

    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == ""


# --- real HTML-only Pathé confirmations: movie-planner#158 ---


def test_fetch_recognizes_real_html_only_confirmations(tmp_path: Path) -> None:
    import mailbox

    from fixtures import PATHE_EMAIL_HTML_ONLY

    box = mailbox.mbox(str(tmp_path / "INBOX"))
    try:
        box.add(mailbox.mboxMessage(PATHE_EMAIL_HTML_ONLY))
        box.add(mailbox.mboxMessage(PATHE_EMAIL_HTML_ONLY))
    finally:
        box.close()

    config_path = tmp_path / "config.toml"
    config_path.write_text(
        f"""\
[mail]
source = "mbox"

[mail.mbox]
path = "{tmp_path / "INBOX"}"

[[chains]]
sender_domain = "service.pathe.nl"
translate = "{sys.executable} -m movie_planner.mail_import.pathe_translate"
"""
    )
    output_path = tmp_path / "import.json"

    result = runner.invoke(
        app, ["fetch", "--config", str(config_path), "--output", str(output_path)]
    )

    assert result.exit_code == 0, result.output
    rows = json.loads(output_path.read_text())
    assert len(rows) == 2
    assert rows[0]["title"] == "Spider-Man: Brand New Day"
    assert rows[0]["venue"] == "Pathé De Munt"
    assert "not recognized" not in result.output


# --- third real Pathé template: movie-planner#171 ---


def test_fetch_recognizes_the_legacy_html_worded_template(tmp_path: Path) -> None:
    import mailbox

    from fixtures import PATHE_EMAIL_LEGACY_HTML

    box = mailbox.mbox(str(tmp_path / "INBOX"))
    try:
        box.add(mailbox.mboxMessage(PATHE_EMAIL_LEGACY_HTML))
    finally:
        box.close()

    config_path = tmp_path / "config.toml"
    config_path.write_text(
        f"""\
[mail]
source = "mbox"

[mail.mbox]
path = "{tmp_path / "INBOX"}"

[[chains]]
sender_domain = "service.pathe.nl"
translate = "{sys.executable} -m movie_planner.mail_import.pathe_translate"
"""
    )
    output_path = tmp_path / "import.json"

    result = runner.invoke(
        app, ["fetch", "--config", str(config_path), "--output", str(output_path)]
    )

    assert result.exit_code == 0, result.output
    rows = json.loads(output_path.read_text())
    assert len(rows) == 1
    assert rows[0]["title"] == "Insidious: Out of the Further"
    assert rows[0]["venue"] == "Pathé City"
    assert "not recognized" not in result.output


# --- mislabeled text/plain attachment: movie-planner#191 ---


def test_fetch_recognizes_a_confirmation_with_a_mislabeled_attachment(tmp_path: Path) -> None:
    import mailbox

    from fixtures import PATHE_EMAIL_MISLABELED_ATTACHMENT

    box = mailbox.mbox(str(tmp_path / "INBOX"))
    try:
        box.add(mailbox.mboxMessage(PATHE_EMAIL_MISLABELED_ATTACHMENT))
    finally:
        box.close()

    config_path = tmp_path / "config.toml"
    config_path.write_text(
        f"""\
[mail]
source = "mbox"

[mail.mbox]
path = "{tmp_path / "INBOX"}"

[[chains]]
sender_domain = "service.pathe.nl"
translate = "{sys.executable} -m movie_planner.mail_import.pathe_translate"
"""
    )
    output_path = tmp_path / "import.json"

    result = runner.invoke(
        app, ["fetch", "--config", str(config_path), "--output", str(output_path)]
    )

    assert result.exit_code == 0, result.output
    rows = json.loads(output_path.read_text())
    assert len(rows) == 1
    assert rows[0]["title"] == "Spider-Man: Brand New Day"
    assert "not recognized" not in result.output


# --- --since/--until: issue #159 ---


def test_fetch_since_relative_reaches_the_client(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fixed_now = datetime(2026, 9, 5, 12, 0, tzinfo=UTC)
    monkeypatch.setattr("movie_planner.mail_import.cli._now", lambda: fixed_now)
    captured: dict[str, object] = {}
    monkeypatch.setattr(MboxMailClient, "fetch", _spy_fetch(captured))
    config_path = _mbox_config(tmp_path, "irrelevant")

    result = runner.invoke(
        app,
        ["fetch", "--config", str(config_path), "--since", "1 hour ago", "--envelopes-only"],
    )

    assert result.exit_code == 0, result.output
    assert captured["since"] == fixed_now - timedelta(hours=1)
    assert captured.get("until") is None


def test_fetch_until_relative_reaches_the_client(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fixed_now = datetime(2026, 9, 5, 12, 0, tzinfo=UTC)
    monkeypatch.setattr("movie_planner.mail_import.cli._now", lambda: fixed_now)
    captured: dict[str, object] = {}
    monkeypatch.setattr(MboxMailClient, "fetch", _spy_fetch(captured))
    config_path = _mbox_config(tmp_path, "irrelevant")

    result = runner.invoke(
        app,
        ["fetch", "--config", str(config_path), "--until", "2 weeks ago", "--envelopes-only"],
    )

    assert result.exit_code == 0, result.output
    assert captured["until"] == fixed_now - timedelta(weeks=2)


def test_fetch_since_accepts_an_iso_date(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}
    monkeypatch.setattr(MboxMailClient, "fetch", _spy_fetch(captured))
    config_path = _mbox_config(tmp_path, "irrelevant")

    result = runner.invoke(
        app,
        ["fetch", "--config", str(config_path), "--since", "2026-08-01", "--envelopes-only"],
    )

    assert result.exit_code == 0, result.output
    assert captured["since"] == datetime(2026, 8, 1, tzinfo=UTC)


def test_fetch_since_unparseable_fails_clearly(tmp_path: Path) -> None:
    config_path = _mbox_config(tmp_path, "irrelevant")

    result = runner.invoke(app, ["fetch", "--config", str(config_path), "--since", "nonsense"])

    assert result.exit_code == 1
    assert (
        "Could not parse --since value 'nonsense' - use '<N> <unit> ago' "
        "(seconds/minutes/hours/days/weeks) or an ISO 8601 date/datetime."
    ) in result.output


# --- _is_interactive: both stdin and stdout must be a tty ---


def test_is_interactive_requires_both_stdin_and_stdout_tty(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from movie_planner.mail_import.cli import _is_interactive

    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: False)

    assert _is_interactive() is False


# --- _build_client: each source kind's fields all reach the client ---


def test_build_client_imap_source_passes_through_every_field() -> None:
    from movie_planner.mail_import.cli import _build_client
    from movie_planner.mail_import.config import ImapSource
    from movie_planner.mail_import.imap_client import ImapMailClient

    source = ImapSource(host="127.0.0.1", port=1143, username="me", password="secret")

    client = _build_client(source)

    assert isinstance(client, ImapMailClient)
    assert client._host == "127.0.0.1"  # noqa: SLF001 - verifying _build_client's own wiring
    assert client._port == 1143  # noqa: SLF001
    assert client._username == "me"  # noqa: SLF001
    assert client._password == "secret"  # noqa: SLF001


def test_build_client_maildir_source_passes_through_the_path(tmp_path: Path) -> None:
    from movie_planner.mail_import.cli import _build_client
    from movie_planner.mail_import.config import MaildirSource
    from movie_planner.mail_import.maildir_client import MaildirMailClient

    source = MaildirSource(path=tmp_path / "Archive")

    client = _build_client(source)

    assert isinstance(client, MaildirMailClient)
    assert client._path == tmp_path / "Archive"  # noqa: SLF001


# --- _print_review_table: exact header/alignment/separator, not just presence ---


def test_print_review_table_prints_the_exact_expected_layout(
    capsys: pytest.CaptureFixture[str],
) -> None:
    from movie_planner.mail_import.cli import _print_review_table
    from movie_planner.mail_import.envelope import MailEnvelope

    envelopes = [
        MailEnvelope(from_address="a", subject="b", date=datetime(2026, 1, 1, tzinfo=UTC), body="")
    ]

    _print_review_table(envelopes)

    lines = capsys.readouterr().out.splitlines()
    assert lines == [
        "From  Subject  Date      ",
        "----  -------  ----------",
        "a     b        2026-01-01",
    ]


def test_fetch_with_no_since_until_still_works(tmp_path: Path) -> None:
    config_path = _mbox_config(tmp_path, "irrelevant")

    result = runner.invoke(app, ["fetch", "--config", str(config_path), "--envelopes-only"])

    assert result.exit_code == 0, result.output


def test_a_time_bound_keeps_its_own_timezone() -> None:
    from movie_planner.mail_import.cli import _parse_time_bound

    parsed = _parse_time_bound("2026-01-01T12:00:00+02:00", flag="--since")

    assert parsed.isoformat() == "2026-01-01T12:00:00+02:00"


def test_a_missing_required_value_exits_one() -> None:
    from movie_planner.mail_import.cli import _required

    with pytest.raises(typer.Exit) as exit_info:
        _required(None, prompt="Host", flag="--imap-host", interactive=False)

    assert exit_info.value.exit_code == 1


def test_fetch_names_a_message_it_cannot_decode_and_imports_the_rest(tmp_path: Path) -> None:
    mbox_path = tmp_path / "mbox"
    message = (
        "From sender Mon Jul  6 08:00:00 2026\n"
        "From: noreply@service.pathe.nl\n"
        "Date: Mon, 06 Jul 2026 08:00:00 +0200\n"
        "Subject: {subject}\n"
        'Content-Type: text/plain; charset="{charset}"\n'
        "\n"
        "body\n\n"
    )
    mbox_path.write_text(
        message.format(subject="Broken", charset="nope")
        + message.format(subject="Fine", charset="utf-8")
    )
    config_path = tmp_path / "config.toml"
    runner.invoke(
        app,
        ["init", "--config", str(config_path), "--source", "mbox", "--mbox-path", str(mbox_path)],
    )

    result = runner.invoke(app, ["fetch", "--config", str(config_path), "--envelopes-only"])

    assert result.exit_code == 0, result.output
    assert [json.loads(line)["subject"] for line in result.stdout.splitlines()] == ["Fine"]
    assert result.stderr.startswith(
        "Skipped an unreadable message (Mon, 06 Jul 2026 08:00:00 +0200, "
        "noreply@service.pathe.nl): email can't be decoded: LookupError"
    )


def test_fetch_names_a_deeply_nested_message_from_a_server_and_goes_on(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    headers = "From: noreply@service.pathe.nl\nDate: Mon, 06 Jul 2026 08:00:00 +0200\n"
    deep = headers + "".join(
        f"Content-Type: multipart/mixed; boundary=b{n}\n\n--b{n}\n" for n in range(2000)
    )
    fine = headers + "Subject: Fine\n\nbody\n"

    class _Server:
        def fetch(self, domains: object, **kwargs: object) -> list[str]:
            return [deep, fine]

    monkeypatch.setattr("movie_planner.mail_import.cli._build_client", lambda source: _Server())
    config_path = tmp_path / "config.toml"
    runner.invoke(
        app,
        ["init", "--config", str(config_path), "--source", "mbox", "--mbox-path", str(tmp_path)],
    )

    result = runner.invoke(app, ["fetch", "--config", str(config_path), "--envelopes-only"])

    assert result.exit_code == 0, result.output
    assert [json.loads(line)["subject"] for line in result.stdout.splitlines()] == ["Fine"]
    assert "Skipped an unreadable message (Mon, 06 Jul 2026" in result.stderr
