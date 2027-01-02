"""Turns a raw RFC822 email into a plain, chain-agnostic envelope - the
shape every translation script receives. This generalizes the same
MIME-vs-plain-text handling pathe.py's own _extract_body uses, kept as
an independent implementation here so pathe.py stays untouched (see
design.md's "Same repo, new module" decision).
"""

import email
import email.message
import email.policy
import email.utils
import logging
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from html import unescape
from typing import Protocol

from movie_planner.errors import MoviePlannerError

logger = logging.getLogger(__name__)


class MailFetchError(MoviePlannerError):
    """Raised when connecting to or reading a configured mail source
    fails, or a fetched message can't be turned into an envelope. The
    message is shown to the user as-is.
    """


@dataclass(frozen=True)
class MailEnvelope:
    from_address: str
    subject: str
    date: datetime
    body: str


def envelope_to_json(envelope: MailEnvelope) -> dict[str, str]:
    """The wire shape every translation script receives on stdin, and
    what --envelopes-only prints one of per line - the one envelope
    representation used everywhere this tool serializes one.
    """
    return {
        "from": envelope.from_address,
        "subject": envelope.subject,
        "date": envelope.date.isoformat(),
        "body": envelope.body,
    }


class MailClient(Protocol):
    def fetch(
        self,
        sender_domains: Sequence[str],
        *,
        since: datetime | None = None,
        until: datetime | None = None,
    ) -> Iterable[str]:
        """Yields raw RFC822 message text for each message from one of
        the given sender domains, optionally scoped to a date range.
        """
        ...


_HEADER_RE = re.compile(
    r"^(From|To|Subject|Date|MIME-Version|Content-Type|Message-ID):", re.MULTILINE
)


def sent_at(date_header: object) -> datetime | None:
    """When a Date header says a message was sent, or None when it says
    nothing readable. One that names no zone (`-0000`) is read as UTC.
    """
    if date_header is None:
        return None
    try:
        sent = email.utils.parsedate_to_datetime(str(date_header))
    except ValueError:
        return None
    return sent if sent.tzinfo else sent.replace(tzinfo=UTC)


# Header lookups ignore case, so these are names rather than literals to mutate.
_DATE = "Date"
_FROM = "From"


def skip_unreadable(which: str, error: Exception) -> None:
    """Says that a mail source passed over a message, and why. Only the
    error's type: its text can quote a whole header.
    """
    logger.warning("Skipped an unreadable message (%s): %s", which, type(error).__name__)


def message_text(message: email.message.Message) -> str | None:
    """The message as RFC822 text, or None, having said so, when it can't
    be written back out.
    """
    try:
        return message.as_string()
    # Broken mail raises whatever the stdlib trips over, and one message
    # mustn't end the run.
    except Exception as e:  # noqa: BLE001
        skip_unreadable(f"{message[_DATE]}, {message[_FROM]}", e)
        return None


def sender_domain(from_address: str) -> str | None:
    """The lowercased domain of an RFC822 From header's address, or
    None when it doesn't look like one - e.g. "Pathé Nederland
    <noreply@pathe.nl>" -> "pathe.nl".
    """
    _, addr = email.utils.parseaddr(from_address)
    if "@" not in addr:
        return None
    return addr.rsplit("@", 1)[1].lower()


def extract_envelope(raw: str) -> MailEnvelope:
    try:
        return _parse_envelope(raw)
    except MailFetchError:
        raise
    # As in message_text: odd mail raises all sorts, headers included.
    except Exception as e:
        raise MailFetchError(f"email can't be decoded: {type(e).__name__}") from e


def _parse_envelope(raw: str) -> MailEnvelope:
    # A few mutmut survivors here are equivalent, not gaps (issue #289):
    # `[0]` after any `str.split(sep, n)` is always "everything up to
    # the first occurrence of sep", regardless of what `n` actually is
    # (a wider maxsplit, or unlimited) - so mutating the count here
    # can't ever be observed. `rsplit` instead of `split` is similarly
    # unobservable through the one thing `head` is used for below: its
    # result only ever grows (never shrinks) the text `_HEADER_RE`
    # searches, so it can only add potential matches, never remove one.
    head = raw.split("\n\n", 1)[0]
    if not _HEADER_RE.search(head):
        raise MailFetchError("not a recognizable email (no RFC822 headers found)")

    # `msg.get(name, ...)` is case-insensitive (RFC 2822 header field
    # names are) - "Date"/"date"/"DATE" all find the same header, so
    # mutating this literal's case is also equivalent, not a gap.
    msg = email.message_from_string(raw, policy=email.policy.default)
    date_header = msg.get("Date")
    if date_header is None:
        raise MailFetchError("email has no Date header")
    parsed_date = sent_at(date_header)
    if parsed_date is None:
        raise MailFetchError("email has an unparseable Date header")

    body = _extract_body(msg)
    return MailEnvelope(
        from_address=str(msg.get("From", "")),
        subject=str(msg.get("Subject", "")),
        date=parsed_date,
        body=body,
    )


_BLOCK_BREAK_RE = re.compile(r"(?i)<(?:br|/p|/h[1-6]|/tr|/li|/div)\s*/?>")
_TAG_RE = re.compile(r"<[^>]+>")


def html_to_text(html: str) -> str:
    """A deliberately simple HTML-to-plain-text conversion - enough for
    a chain's own regex-based translation script to work against, not a
    faithful rendering. Real Pathé confirmations are HTML-only (movie-
    planner#158), and this is chain-agnostic so any future chain's own
    translation script benefits the same way, not just Pathé's.
    """
    text = _BLOCK_BREAK_RE.sub("\n", html)
    text = _TAG_RE.sub("", text)
    # "\xa0" vs "\xA0" is a mutmut survivor that's provably equivalent,
    # not a gap (issue #289) - both hex escapes parse to the exact same
    # character (`"\xa0" == "\xA0"`), so there's no test that could ever
    # tell them apart.
    text = unescape(text).replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    lines = (line.strip() for line in text.splitlines())
    return "\n".join(line for line in lines if line)


_DIGIT_RE = re.compile(r"\d")
_URL_RE = re.compile(r"https?://\S+")


def _extract_body(msg: email.message.EmailMessage) -> str:
    # A cluster of mutmut survivors in the plain_part/html_part walk()
    # fallbacks below are left un-killed on purpose (issue #289): every
    # realistic multipart shape tried has get_body() itself already
    # finding any legitimate plain/html part, so the walk() fallback's
    # own internals (its content-type string, its `is None` guard, the
    # assignment inside its loop, `break` vs `return`) only ever run for
    # the one case actually reachable and tested below - an attachment
    # get_body() correctly refuses to treat as the body. That case is
    # covered (a flipped/weakened disposition check is genuinely
    # caught); the "loop finds a legitimate part get_body() somehow
    # missed" branch these other mutants live in has no constructed
    # counterexample, so it reads as unreachable in practice rather than
    # a real gap. Same reasoning for _URL_RE.sub's replacement string
    # ("" vs "XXXX") - _DIGIT_RE only checks for *any* digit surviving,
    # and a fully-replaced URL match leaves none either way, so no
    # digit-presence test can tell the two apart.
    if not msg.is_multipart():
        content: str = msg.get_content()
        # Some senders' whole message is one HTML part, with no multipart
        # wrapper around it.
        return html_to_text(content) if msg.get_content_type() == "text/html" else content

    # A part with Content-Disposition: attachment is never the message
    # body, even one mislabeled as text/plain or text/html by the
    # sender's own template (movie-planner#191 - Pathé's own mail
    # system does exactly this for a PDF ticket). get_body() already
    # respects this; the walk() fallback below has to check it itself.
    plain_part = msg.get_body(preferencelist=("plain",))
    if plain_part is None:
        for sub in msg.walk():
            if (
                sub.get_content_type() == "text/plain"
                and sub.get_content_disposition() != "attachment"
            ):
                plain_part = sub
                break

    html_part = msg.get_body(preferencelist=("html",))
    if html_part is None:
        for sub in msg.walk():
            if (
                sub.get_content_type() == "text/html"
                and sub.get_content_disposition() != "attachment"
            ):
                html_part = sub
                break

    if plain_part is not None:
        plain_content: str = plain_part.get_content()
        # A text/plain part with no *real* digit alongside a real HTML
        # alternative is a generated "view this in an HTML-capable
        # client" placeholder, not real content (movie-planner#171) -
        # every booking confirmation this module handles has at least
        # one digit (a date, a time, a seat), so a plain part with none
        # is never the one worth handing a translation script. A
        # tracking URL in the placeholder's own "click here" link can
        # itself contain a digit, though (movie-planner#200) - stripped
        # first so it can't be mistaken for real content.
        if html_part is None or _DIGIT_RE.search(_URL_RE.sub("", plain_content)):
            return plain_content

    if html_part is not None:
        return html_to_text(html_part.get_content())

    # Genuinely no readable text anywhere (e.g. an attachment-only
    # message) - an empty body simply won't match any chain's
    # translation script, so it surfaces in the "not recognized"
    # review table like any other unrecognized email, rather than
    # vanishing via a caught-and-dropped MailFetchError.
    return ""
