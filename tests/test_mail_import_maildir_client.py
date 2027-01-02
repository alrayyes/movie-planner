import mailbox
from collections.abc import Callable
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest

from movie_planner.mail_import.envelope import MailFetchError, extract_envelope
from movie_planner.mail_import.maildir_client import MaildirMailClient

FIXTURE = Path(__file__).parent / "fixtures" / "sample_maildir"


def _message(*, date: str | None, subject: str) -> str:
    date_header = f"Date: {date}\n" if date is not None else ""
    return (
        "From: Cinema Chain <noreply@example-chain.com>\n"
        "To: someone@example.com\n"
        f"Subject: {subject}\n"
        f"{date_header}"
        "Content-Type: text/plain; charset=utf-8\n"
        "\n"
        f"{subject} body\n"
    )


@pytest.fixture
def write_maildir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Callable[..., Path]:
    """A fresh Maildir that is read in the reverse of the order given here.

    A real one comes back in the filesystem's order, which differs between
    machines, so a `break` written where a `continue` belongs could pass.
    Pass the message that must be reached last first.
    """

    def write(*messages: str) -> Path:
        path = tmp_path / "maildir"
        box = mailbox.Maildir(str(path), create=True)
        keys = [box.add(message.encode()) for message in messages]
        box.close()
        monkeypatch.setattr(mailbox.Maildir, "iterkeys", lambda _: reversed(keys))
        return path

    return write


def test_fetch_returns_only_matching_sender_domain_messages() -> None:
    client = MaildirMailClient(FIXTURE)

    raw_messages = list(client.fetch(["example-chain.com"]))

    assert len(raw_messages) == 2
    subjects = {extract_envelope(raw).subject for raw in raw_messages}
    assert subjects == {
        "Your Maildir booking confirmation",
        "A second Maildir booking confirmation",
    }


def test_fetch_with_no_matching_domain_returns_nothing() -> None:
    client = MaildirMailClient(FIXTURE)

    assert list(client.fetch(["nobody-sends-from-here.example"])) == []


def test_fetch_is_case_insensitive_on_domain() -> None:
    client = MaildirMailClient(FIXTURE)

    assert len(list(client.fetch(["Example-Chain.COM"]))) == 2


def test_fetch_scoped_to_a_since_date_excludes_earlier_messages() -> None:
    client = MaildirMailClient(FIXTURE)
    since = datetime(2026, 7, 6, 0, 0, tzinfo=UTC)

    raw_messages = list(client.fetch(["example-chain.com"], since=since))

    assert len(raw_messages) == 1
    assert extract_envelope(raw_messages[0]).subject == "A second Maildir booking confirmation"


def test_fetch_scoped_to_an_until_date_excludes_later_messages() -> None:
    client = MaildirMailClient(FIXTURE)
    until = datetime(2026, 7, 5, 0, 0, tzinfo=UTC)

    raw_messages = list(client.fetch(["example-chain.com"], until=until))

    assert len(raw_messages) == 1
    assert extract_envelope(raw_messages[0]).subject == "Your Maildir booking confirmation"


def test_fetch_with_no_range_returns_everything_matching() -> None:
    client = MaildirMailClient(FIXTURE)

    assert len(list(client.fetch(["example-chain.com"]))) == 2


def test_fetch_missing_directory_raises() -> None:
    client = MaildirMailClient(Path("/nonexistent/path/to/maildir"))

    with pytest.raises(MailFetchError, match="not found"):
        list(client.fetch(["example-chain.com"]))


# --- Date header handling: a skip must never abort the rest of the maildir ---


def test_fetch_skips_a_message_with_no_date_header_but_still_yields_later_ones(
    write_maildir: Callable[..., Path],
) -> None:
    path = write_maildir(
        _message(date="Mon, 06 Jul 2026 08:00:00 +0200", subject="Has a date"),
        _message(date=None, subject="No date at all"),
    )
    client = MaildirMailClient(path)

    raw_messages = list(client.fetch(["example-chain.com"]))

    assert len(raw_messages) == 1
    assert extract_envelope(raw_messages[0]).subject == "Has a date"


def test_fetch_skips_a_message_with_an_unparseable_date_but_still_yields_later_ones(
    write_maildir: Callable[..., Path],
) -> None:
    path = write_maildir(
        _message(date="Mon, 06 Jul 2026 08:00:00 +0200", subject="Has a date"),
        _message(date="not a real date", subject="Bad date"),
    )
    client = MaildirMailClient(path)

    raw_messages = list(client.fetch(["example-chain.com"]))

    assert len(raw_messages) == 1
    assert extract_envelope(raw_messages[0]).subject == "Has a date"


def test_fetch_a_message_dated_exactly_at_since_is_included() -> None:
    # since is an inclusive lower bound - a message at exactly that
    # instant belongs to it, not before it.
    client = MaildirMailClient(FIXTURE)
    since = datetime(2026, 7, 4, 19, 0, 0, tzinfo=timezone(timedelta(hours=2)))

    raw_messages = list(client.fetch(["example-chain.com"], since=since))

    subjects = {extract_envelope(raw).subject for raw in raw_messages}
    assert "Your Maildir booking confirmation" in subjects


def test_fetch_a_message_dated_exactly_at_until_is_excluded() -> None:
    # until is an exclusive upper bound - a message at exactly that
    # instant belongs to the next window, not this one.
    client = MaildirMailClient(FIXTURE)
    until = datetime(2026, 7, 4, 19, 0, 0, tzinfo=timezone(timedelta(hours=2)))

    raw_messages = list(client.fetch(["example-chain.com"], until=until))

    subjects = {extract_envelope(raw).subject for raw in raw_messages}
    assert "Your Maildir booking confirmation" not in subjects


def test_fetch_skips_a_message_before_since_but_still_yields_later_ones(
    write_maildir: Callable[..., Path],
) -> None:
    path = write_maildir(
        _message(date="Mon, 06 Jul 2026 08:00:00 +0200", subject="In range"),
        _message(date="Sat, 04 Jul 2026 19:00:00 +0200", subject="Too early"),
    )
    client = MaildirMailClient(path)
    since = datetime(2026, 7, 5, tzinfo=UTC)

    raw_messages = list(client.fetch(["example-chain.com"], since=since))

    assert len(raw_messages) == 1
    assert extract_envelope(raw_messages[0]).subject == "In range"


def test_fetch_skips_a_message_past_until_but_still_yields_later_ones(
    write_maildir: Callable[..., Path],
) -> None:
    path = write_maildir(
        _message(date="Sat, 04 Jul 2026 19:00:00 +0200", subject="In range"),
        _message(date="Mon, 06 Jul 2026 08:00:00 +0200", subject="Too late"),
    )

    raw_messages = list(
        MaildirMailClient(path).fetch(["example-chain.com"], until=datetime(2026, 7, 5, tzinfo=UTC))
    )

    assert [extract_envelope(raw).subject for raw in raw_messages] == ["In range"]


def test_fetch_skips_another_senders_message_but_still_yields_later_ones(
    write_maildir: Callable[..., Path],
) -> None:
    wanted = _message(date="Mon, 06 Jul 2026 08:00:00 +0200", subject="Wanted")
    path = write_maildir(wanted, wanted.replace("noreply@example-chain.com", "a@elsewhere.example"))

    assert len(list(MaildirMailClient(path).fetch(["example-chain.com"]))) == 1


@pytest.mark.parametrize("zone", [" -0000", ""])
def test_fetch_reads_a_date_with_no_zone_as_utc(
    write_maildir: Callable[..., Path], zone: str
) -> None:
    path = write_maildir(_message(date=f"Mon, 06 Jul 2026 08:00:00{zone}", subject="Zoneless"))

    raw_messages = list(
        MaildirMailClient(path).fetch(
            ["example-chain.com"],
            since=datetime(2026, 7, 6, 8, 0, tzinfo=UTC),
            until=datetime(2026, 7, 6, 8, 1, tzinfo=UTC),
        )
    )

    assert len(raw_messages) == 1


def test_fetch_a_maildir_without_its_subdirectories_names_it(tmp_path: Path) -> None:
    with pytest.raises(MailFetchError, match=str(tmp_path)):
        list(MaildirMailClient(tmp_path).fetch(["example-chain.com"]))


@pytest.mark.parametrize(
    "broken_header",
    ["Message-ID: <a\x0cb@example-chain.com>", "Content-Type: text/plain; charset=nope"],
    ids=["control-character-id", "unknown-charset"],
)
def test_fetch_skips_and_names_a_message_it_cannot_read(
    write_maildir: Callable[..., Path], caplog: pytest.LogCaptureFixture, broken_header: str
) -> None:
    good = _message(date="Mon, 06 Jul 2026 08:00:00 +0200", subject="Good")
    path = write_maildir(good, f"{broken_header}\n{good}\nPath\u00e9\n")

    raw_messages = list(MaildirMailClient(path).fetch(["example-chain.com"]))

    assert [extract_envelope(raw).subject for raw in raw_messages] == ["Good"]
    assert len(caplog.messages) == 1
    assert caplog.messages[0].startswith(
        "Skipped an unreadable message (Mon, 06 Jul 2026 08:00:00 +0200, "
    )
    assert "a\x0cb" not in caplog.messages[0]
    assert caplog.messages[0].endswith("Error")


def test_fetch_skips_a_deeply_nested_message_and_reads_the_rest(
    write_maildir: Callable[..., Path], caplog: pytest.LogCaptureFixture
) -> None:
    good = _message(date="Mon, 06 Jul 2026 08:00:00 +0200", subject="Good")
    deep = "".join(f"Content-Type: multipart/mixed; boundary=b{n}\n\n--b{n}\n" for n in range(2000))
    path = write_maildir(good, deep)

    raw_messages = list(MaildirMailClient(path).fetch(["example-chain.com"]))

    assert [extract_envelope(raw).subject for raw in raw_messages] == ["Good"]
    assert "RecursionError" in caplog.text
    assert str(path) in caplog.text


def test_fetch_passes_over_a_message_that_has_gone_and_reads_the_rest(
    write_maildir: Callable[..., Path],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    path = write_maildir(_message(date="Mon, 06 Jul 2026 08:00:00 +0200", subject="Good"))
    listed = list(mailbox.Maildir(str(path)).iterkeys())
    # Listed, then moved by the mail client before it could be read.
    monkeypatch.setattr(mailbox.Maildir, "iterkeys", lambda _: iter(["gone", *listed]))

    raw_messages = list(MaildirMailClient(path).fetch(["example-chain.com"]))

    assert [extract_envelope(raw).subject for raw in raw_messages] == ["Good"]
    assert caplog.messages == []
