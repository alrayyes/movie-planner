import contextlib
import io
import json
import subprocess  # nosec B404
import sys
from pathlib import Path

import pytest
from fixtures import PATHE_BOOKING_REF, PATHE_EMAIL_MOBIEL, PATHE_EMAIL_PLAIN

from movie_planner.mail_import.envelope import extract_envelope
from movie_planner.mail_import.pathe_translate import _row_from_envelope, main

REPO_ROOT = Path(__file__).parent.parent


def _run(stdin_text: str) -> subprocess.CompletedProcess[str]:
    """Run the tool in this process, where coverage and mutation testing see it."""
    stdout, stderr, code = io.StringIO(), io.StringIO(), 0
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(sys, "stdin", io.StringIO(stdin_text))
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            try:
                main()
            except SystemExit as e:
                code = int(str(e.code))
    return subprocess.CompletedProcess([], code, stdout.getvalue(), stderr.getvalue())


def test_translate_runs_as_a_module() -> None:
    result = subprocess.run(  # nosec B603
        [sys.executable, "-m", "movie_planner.mail_import.pathe_translate"],
        input="not json",
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
        check=False,
    )

    assert result.returncode == 1
    assert "envelope JSON" in result.stderr


def test_translate_skips_blank_lines_and_carries_on_after_a_bad_one() -> None:
    good = json.dumps({"date": "2026-08-29T12:00:00+02:00", "body": PATHE_EMAIL_PLAIN})

    result = _run(f"\n   \nnot json\n{good}\n")

    assert result.returncode == 1
    assert json.loads(result.stdout)["title"] == "The Dog Stars"
    assert result.stderr.startswith("pathe-translate: invalid envelope JSON on stdin: ")
    assert result.stderr.count("\n") == 1


@pytest.mark.parametrize("envelope", [{"date": "2026-08-29T12:00:00+02:00"}, {"body": "x"}, []])
def test_translate_reports_an_envelope_missing_a_field(envelope: object) -> None:
    good = json.dumps({"date": "2026-08-29T12:00:00+02:00", "body": PATHE_EMAIL_PLAIN})

    result = _run(f"{json.dumps(envelope)}\n{good}\n")

    assert result.returncode == 1
    assert result.stderr.startswith("pathe-translate: envelope missing expected field: ")
    assert len(result.stdout.splitlines()) == 1


def test_translate_reports_why_an_email_was_not_recognised() -> None:
    envelope = {"date": "2026-08-29T12:00:00+02:00", "body": "Just a newsletter."}
    good = json.dumps({**envelope, "body": PATHE_EMAIL_PLAIN})

    result = _run(f"{json.dumps(envelope)}\n{good}\n")

    assert result.returncode == 1
    assert result.stderr.startswith("pathe-translate: ")
    assert "None" not in result.stderr
    assert len(result.stdout.splitlines()) == 1


def test_translate_a_recognized_booking_prints_a_row_and_exits_zero() -> None:
    envelope = json.dumps(
        {
            "from": "Pathé Nederland <noreply@pathe.nl>",
            "subject": "Your booking confirmation",
            "date": "2026-08-29T12:00:00+02:00",
            "body": PATHE_EMAIL_PLAIN,
        }
    )

    result = _run(envelope)

    assert result.returncode == 0, result.stderr
    row = json.loads(result.stdout)
    assert row["title"] == "The Dog Stars"
    assert row["date"] == "2026-08-29"
    assert row["medium"] == "cinema"
    assert row["start_time"] == "12:40:00"
    assert row["end_time"] == "14:58:00"
    assert row["venue"] == "Pathé De Munt"
    assert row["row"] == "5"
    assert row["seat"] == "17"
    assert "notes" not in row
    assert "booking_ref" not in row
    assert PATHE_BOOKING_REF not in json.dumps(row)


def test_translate_an_unrecognized_email_writes_stderr_and_exits_nonzero() -> None:
    envelope = json.dumps(
        {
            "from": "Newsletter <news@unrelated-sender.com>",
            "subject": "This week in cinema",
            "date": "2026-07-05T10:00:00+02:00",
            "body": "Not a booking confirmation at all, just a newsletter.",
        }
    )

    result = _run(envelope)

    assert result.returncode != 0
    assert result.stdout.strip() == ""
    assert result.stderr.strip() != ""


def test_translate_invalid_envelope_json_writes_stderr_and_exits_nonzero() -> None:
    result = _run("not json at all")

    assert result.returncode != 0
    assert result.stdout.strip() == ""
    assert "envelope JSON" in result.stderr


def test_translate_streams_multiple_envelopes_ndjson_in_ndjson_out() -> None:
    recognized = json.dumps(
        {
            "from": "Pathé Nederland <noreply@pathe.nl>",
            "subject": "Your booking confirmation",
            "date": "2026-08-29T12:00:00+02:00",
            "body": PATHE_EMAIL_PLAIN,
        }
    )
    unrecognized = json.dumps(
        {
            "from": "Newsletter <news@unrelated-sender.com>",
            "subject": "This week in cinema",
            "date": "2026-07-05T10:00:00+02:00",
            "body": "Not a booking confirmation at all.",
        }
    )

    result = _run(f"{recognized}\n{unrecognized}\n{recognized}\n")

    assert result.returncode != 0  # one of the three wasn't recognized
    stdout_lines = [line for line in result.stdout.splitlines() if line.strip()]
    assert len(stdout_lines) == 2  # the two recognized ones only
    assert all(json.loads(line)["title"] == "The Dog Stars" for line in stdout_lines)
    assert result.stderr.strip() != ""  # the unrecognized one's diagnostic


def test_translate_takes_a_missing_year_from_the_emails_date() -> None:
    received = extract_envelope(PATHE_EMAIL_MOBIEL)
    envelope = json.dumps({"date": received.date.isoformat(), "body": received.body})

    result = _run(envelope)

    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["date"] == "2013-06-28"


def test_a_named_room_type_reaches_the_row() -> None:
    envelope = {
        "date": "2026-03-01T12:00:00+00:00",
        "body": PATHE_EMAIL_PLAIN.replace("DOLBY", "IMAX"),
    }

    assert _row_from_envelope(envelope)["room_type"] == "IMAX"
    envelope["body"] = PATHE_EMAIL_PLAIN.replace("DOLBY", "")
    assert "room_type" not in _row_from_envelope(envelope)
