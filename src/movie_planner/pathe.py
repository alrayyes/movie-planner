"""Parses a Pathé booking confirmation email - piped raw `.eml` (MIME) or
already-extracted plain text - into the fields a movie-log entry needs.
See design.md's "Email parsing" decision.
"""

import email
import email.policy
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time

from movie_planner.errors import MoviePlannerError
from movie_planner.mail_import.envelope import html_to_text

# A raw piped `.eml` has real RFC 822 headers before the first blank line;
# already-extracted plain text doesn't. This is how the two are told apart.
_HEADER_RE = re.compile(
    r"^(From|To|Subject|Date|MIME-Version|Content-Type|Message-ID):", re.MULTILINE
)
# A pattern that opens with "anything on this line" is anchored to a line
# start: unanchored, a search retries it at every character, which takes
# seconds on a long mail that isn't a booking.
_TITLE_RE = re.compile(r"\n([^\n]+)\n=+\n")
_DATETIME_RE = re.compile(
    r"\b\w+day (\d{2}/\d{2}/\d{2}), (\d{2}:\d{2}) Expected to end at (\d{2}:\d{2})"
)
# Pathé's Tuschinski prints its own name, with no "Pathé" in front.
_CINEMA_RE = re.compile(r"^(Pathé [^\n]+|Koninklijk Theater Tuschinski)$", re.MULTILINE)
_AUDITORIUM_RE = re.compile(r"^(Auditorium[^\n]*)$", re.MULTILINE)
_BOOKING_REF_RE = re.compile(r"Booking number\s*\n+\s*(N°\S+|(?!N°)[A-Z0-9]+(?![\w-]))")

# The shape movie_planner.mail_import.envelope's own HTML-to-text
# fallback produces for a real, HTML-only Pathé confirmation
# (movie-planner#158) - a completely different template from the
# plain-text one above, tried only when that one doesn't match.
_HTML_BOOKING_RE = re.compile(
    r"\b\w+day\s+(?P<date>\d{1,2}\s+\w+\s+\d{4})\s+at\s+(?P<start>\d{2}:\d{2})\s+"
    r"Expected end time:\s*(?P<end>\d{2}:\d{2})\n"
    r"(?P<title>[^\n]+)\n"
    r"(?P<cinema>[^\n]+)"
)
_HTML_BOOKING_REF_RE = re.compile(r"reservation no\.([^\s.]+)\.")
_HTML_LANGUAGE_AUDITORIUM_RE = re.compile(r"^([^\n]*)\n[–-]\s*(Auditorium[^\n]+)", re.MULTILINE)

# A third real Pathé template (movie-planner#171) - structurally like
# the old plain-text template above (title before the date/time,
# "Booking number"/"N°...") but with no "====" title underline, and the
# HTML source's own line-wrapping lands a newline inside the date/time
# text where the old template had a single space. Anchored on the
# "Scan the QR code..." disclaimer sentence both templates share, since
# there's no underline to find the title with here.
_HTML_LEGACY_TITLE_RE = re.compile(r"Scan the QR code at the cinema\.[^\n]*\n+([^\n]+)")
_HTML_LEGACY_DATETIME_RE = re.compile(
    r"\b\w+day (\d{2}/\d{2}/\d{2}),\s*(\d{2}:\d{2}) Expected to end at (\d{2}:\d{2})"
)
_HTML_LEGACY_AUDITORIUM_RE = re.compile(
    r"^(Auditorium[^\n]*?)\s*[-–]\s*\n+\s*(Row[^\n]*)$", re.MULTILINE
)


_ROOM_TYPES = ("IMAX", "Dolby Cinema", "Dolby Atmos", "4DX", "ScreenX")
_ROOM_LINES = ("Auditorium", "Zaal")


class PatheEmailParseError(MoviePlannerError):
    """Raised when the given content doesn't match the expected Pathé
    booking confirmation format. The message is shown to the user as-is.
    """


@dataclass(frozen=True)
class PatheBooking:
    title: str
    date: date
    start_time: time
    # None for the 2013/2014 Dutch templates (movie-planner#200), which
    # never print an end time at all - unlike every other template found
    # so far.
    end_time: time | None
    cinema: str
    booking_ref: str
    # Auditorium/format/seat text - description-only, never persisted as
    # its own column. See design.md's "Description content" decision.
    screening_details: str | None
    # Row/seat as structured values (movie-planner#218), unlike
    # screening_details above - str, not int: a real seat could in
    # principle carry a letter, and neither is ever used numerically.
    row: str | None = None
    seat: str | None = None

    @property
    def room_type(self) -> str | None:
        """The format the auditorium line names, if it names one."""
        details = self.screening_details or ""
        start = min((i for i in map(details.find, _ROOM_LINES) if i >= 0), default=None)
        if start is None:
            return None
        room = details[start:].lower()
        named = next((name for name in _ROOM_TYPES if name.lower() in room), None)
        # Pathé prints just "DOLBY" for its Dolby Cinema halls.
        return named or ("Dolby Cinema" if "dolby" in room else None)


def _extract_body(raw: str) -> str:
    head = raw.split("\n\n", 1)[0]
    if not _HEADER_RE.search(head):
        return raw

    msg = email.message_from_string(raw, policy=email.policy.default)
    if not msg.is_multipart():
        content: str = msg.get_content()
        return html_to_text(content) if msg.get_content_type() == "text/html" else content

    # A part with Content-Disposition: attachment is never the message
    # body, even one mislabeled as text/plain by the sender's own
    # template (movie-planner#193 - the same bug #191 fixed in
    # mail_import.envelope's own, independent extraction). get_body()
    # already respects this; the walk() fallback has to check it too.
    part = msg.get_body(preferencelist=("plain",))
    if part is not None:
        return part.get_content()  # type: ignore[no-any-return]
    for sub in msg.walk():
        if sub.get_content_type() == "text/plain" and sub.get_content_disposition() != "attachment":
            return sub.get_content()  # type: ignore[no-any-return]

    # A real Pathé confirmation is HTML-only, no text/plain part at all
    # (movie-planner#158) - the same fallback mail_import.envelope's
    # own extraction already uses for `pathe-mail-import fetch`,
    # reused here rather than a second, divergent implementation
    # (movie-planner#162).
    html_part = msg.get_body(preferencelist=("html",))
    if html_part is None:
        for sub in msg.walk():
            if (
                sub.get_content_type() == "text/html"
                and sub.get_content_disposition() != "attachment"
            ):
                html_part = sub
                break
    if html_part is not None:
        return html_to_text(html_part.get_content())

    raise PatheEmailParseError("could not find a text/plain part in the email")


# One shared, whole-body search for every template (movie-planner#218)
# rather than six separate per-template regexes - every known template's
# row/seat phrasing is either "Row <N> Seat <N>" (English) or
# "Rij:? <N> Stoel:? <N>" (Dutch), regardless of what else differs
# between them.
_ROW_SEAT_RE = re.compile(
    r"Row\s*(?P<row>[A-Z]?\d+)\s*Seat\s*(?P<seat>\d+)"
    r"|Rij:?\s*(?P<row_nl>\d+)\s*Stoel:?\s*(?P<seat_nl>\d+)",
    re.IGNORECASE,
)


def _extract_row_seat(body: str) -> tuple[str | None, str | None]:
    match = _ROW_SEAT_RE.search(body)
    if not match:
        return None, None
    return match["row"] or match["row_nl"], match["seat"] or match["seat_nl"]


def _cinema_without_city(raw: str) -> str:
    """The ticketbevestiging/reservering templates' own `cinema` capture
    includes a trailing ", <city>" (movie-planner#227) - every other
    template keeps cinema clean, and KNOWN_VENUE_LOCATIONS already
    supplies city itself for any venue it recognizes, so this is
    stripped rather than kept as part of the venue name. Falls back to
    the raw string unchanged if there's no comma at all, rather than
    guessing which part would be the city.
    """
    cinema, separator, _ = raw.rpartition(",")
    return cinema.strip() if separator else raw.strip()


def _screening_details(body: str, *, after: int, before: int) -> str | None:
    language_block = body[after:before].strip()
    language = next((line.strip() for line in language_block.splitlines() if line.strip()), None)
    auditorium_match = _AUDITORIUM_RE.search(body)
    auditorium = auditorium_match.group(1).strip() if auditorium_match else None
    parts = [p for p in (language, auditorium) if p]
    return ", ".join(parts) if parts else None


def _html_screening_details(body: str) -> str | None:
    match = _HTML_LANGUAGE_AUDITORIUM_RE.search(body)
    if not match:
        return None
    parts = [p.strip() for p in match.groups() if p.strip()]
    return ", ".join(parts) if parts else None


def _parse_plain_text_shape(body: str, received_date: date | None) -> PatheBooking | None:
    booking_match = _BOOKING_REF_RE.search(body)
    title_match = _TITLE_RE.search(body)
    datetime_match = _DATETIME_RE.search(body)
    cinema_match = _CINEMA_RE.search(body)
    if not (booking_match and title_match and datetime_match and cinema_match):
        return None

    row, seat = _extract_row_seat(body)
    return PatheBooking(
        title=title_match.group(1).strip(),
        date=datetime.strptime(datetime_match.group(1), "%d/%m/%y").date(),
        start_time=time.fromisoformat(datetime_match.group(2)),
        end_time=time.fromisoformat(datetime_match.group(3)),
        cinema=cinema_match.group(1).strip(),
        booking_ref=booking_match.group(1).strip(),
        screening_details=_screening_details(
            body, after=title_match.end(), before=datetime_match.start()
        ),
        row=row,
        seat=seat,
    )


def _html_legacy_screening_details(body: str, *, after: int, before: int) -> str | None:
    language_block = body[after:before].strip()
    language = next((line.strip() for line in language_block.splitlines() if line.strip()), None)
    auditorium_match = _HTML_LEGACY_AUDITORIUM_RE.search(body)
    auditorium = (
        f"{auditorium_match.group(1).strip()} - {auditorium_match.group(2).strip()}"
        if auditorium_match
        else None
    )
    parts = [p for p in (language, auditorium) if p]
    return ", ".join(parts) if parts else None


def _parse_html_legacy_wording_shape(body: str, received_date: date | None) -> PatheBooking | None:
    booking_match = _BOOKING_REF_RE.search(body)
    title_match = _HTML_LEGACY_TITLE_RE.search(body)
    datetime_match = _HTML_LEGACY_DATETIME_RE.search(body)
    cinema_match = _CINEMA_RE.search(body)
    if not (booking_match and title_match and datetime_match and cinema_match):
        return None

    row, seat = _extract_row_seat(body)
    return PatheBooking(
        title=title_match.group(1).strip(),
        date=datetime.strptime(datetime_match.group(1), "%d/%m/%y").date(),
        start_time=time.fromisoformat(datetime_match.group(2)),
        end_time=time.fromisoformat(datetime_match.group(3)),
        cinema=cinema_match.group(1).strip(),
        booking_ref=booking_match.group(1).strip(),
        screening_details=_html_legacy_screening_details(
            body, after=title_match.end(), before=datetime_match.start()
        ),
        row=row,
        seat=seat,
    )


def _parse_html_derived_shape(body: str, received_date: date | None) -> PatheBooking | None:
    booking_match = _HTML_BOOKING_RE.search(body)
    ref_match = _HTML_BOOKING_REF_RE.search(body)
    if not (booking_match and ref_match):
        return None

    row, seat = _extract_row_seat(body)
    return PatheBooking(
        title=booking_match["title"].strip(),
        date=datetime.strptime(booking_match["date"], "%d %B %Y").date(),
        start_time=time.fromisoformat(booking_match["start"]),
        end_time=time.fromisoformat(booking_match["end"]),
        cinema=booking_match["cinema"].strip(),
        booking_ref=ref_match.group(1).strip(),
        screening_details=_html_screening_details(body),
        row=row,
        seat=seat,
    )


# Three more real templates (movie-planner#200), all HTML-behind-a-
# placeholder like #171's, all Dutch, and all missing a year in their
# own date text (Pathé apparently only started printing one from 2026's
# templates onward) - `received_date` (the email's own Date header, kept
# only after html_to_text has already thrown the header away) supplies
# it. The 2013/2014 pair also has no end time at all, unlike every other
# template found so far - see PatheBooking.end_time.
_DUTCH_MONTHS = {
    "januari": 1,
    "februari": 2,
    "maart": 3,
    "april": 4,
    "mei": 5,
    "juni": 6,
    "juli": 7,
    "augustus": 8,
    "september": 9,
    "oktober": 10,
    "november": 11,
    "december": 12,
}


def _require_year(received_date: date | None) -> int:
    if received_date is None:
        raise PatheEmailParseError(
            "this template's date has no year of its own - pass the email's "
            "own Date header as received_date to infer one"
        )
    return received_date.year


# "Pathé Mobiel" (movie-planner#200, ~2013, e.pathe.nl): title, then
# "<weekday>dag <day> <month>, <HH:MM>", then the cinema name - all on
# their own lines, no end time.
_MOBIEL_HEADER_RE = re.compile(
    r"^(?P<title>[^\n]+)\n"
    r"\w+dag (?P<day>\d{1,2}) (?P<month>[a-zA-Z]+), (?P<start>\d{2}:\d{2})\n"
    r"(?P<cinema>[^\n]+)",
    re.MULTILINE,
)
_MOBIEL_REF_RE = re.compile(r"Referentie:\s*(\S+)")
_MOBIEL_SCREENING_RE = re.compile(r"^(Zaal[^\n]*)\n([^\n]+)$", re.MULTILINE)


def _parse_mobiel_shape(body: str, received_date: date | None) -> PatheBooking | None:
    header_match = _MOBIEL_HEADER_RE.search(body)
    ref_match = _MOBIEL_REF_RE.search(body)
    if not (header_match and ref_match):
        return None
    month = _DUTCH_MONTHS.get(header_match["month"].lower())
    if month is None:
        return None

    screening_match = _MOBIEL_SCREENING_RE.search(body)
    screening_details = (
        f"{screening_match.group(1).strip()}, {screening_match.group(2).strip()}"
        if screening_match
        else None
    )
    row, seat = _extract_row_seat(body)
    return PatheBooking(
        title=header_match["title"].strip(),
        date=date(_require_year(received_date), month, int(header_match["day"])),
        start_time=time.fromisoformat(header_match["start"]),
        end_time=None,
        cinema=header_match["cinema"].strip(),
        booking_ref=ref_match.group(1).strip(),
        screening_details=screening_details,
        row=row,
        seat=seat,
    )


# "Ticketbevestiging" (movie-planner#200, ~2014, pathe.emsecure.net):
# title, then "<weekday>dag <day> <month> om <HH:MM>", then
# "<cinema>, <city>: Zaal <N>" on one line, then the seat line - no end
# time here either.
_TICKETBEVESTIGING_HEADER_RE = re.compile(
    r"^(?P<title>[^\n]+)\n"
    r"\w+dag (?P<day>\d{1,2}) (?P<month>[a-zA-Z]+) om (?P<start>\d{2}:\d{2})\n"
    r"(?P<cinema>[^\n]+?):\s*(?P<auditorium>Zaal[^\n]*)\n"
    r"(?P<seat>[^\n]+)",
    re.MULTILINE,
)
_TICKETBEVESTIGING_REF_RE = re.compile(r"Referentie:\s*(\S+)")


def _parse_ticketbevestiging_shape(body: str, received_date: date | None) -> PatheBooking | None:
    header_match = _TICKETBEVESTIGING_HEADER_RE.search(body)
    ref_match = _TICKETBEVESTIGING_REF_RE.search(body)
    if not (header_match and ref_match):
        return None
    month = _DUTCH_MONTHS.get(header_match["month"].lower())
    if month is None:
        return None

    row, seat = _extract_row_seat(body)
    return PatheBooking(
        title=header_match["title"].strip(),
        date=date(_require_year(received_date), month, int(header_match["day"])),
        start_time=time.fromisoformat(header_match["start"]),
        end_time=None,
        cinema=_cinema_without_city(header_match["cinema"]),
        booking_ref=ref_match.group(1).strip(),
        screening_details=(f"{header_match['auditorium'].strip()}, {header_match['seat'].strip()}"),
        row=row,
        seat=seat,
    )


# "Reservering <title> - Referentie: ..." (movie-planner#200, 2019,
# info.pathe.nl): title, an optional "(OV)"/language-tag line, then
# "<weekday>dag <day> <month> om <HH:MM> tot <HH:MM>", then the cinema,
# then "Zaal <N>" and the seat line further down - the only one of the
# three that does carry an end time.
_RESERVERING_HEADER_RE = re.compile(
    r"^(?P<title>[^\n]+)\n"
    r"(?:\([^\n]*\)\n)?"
    r"\w+dag (?P<day>\d{1,2}) (?P<month>[a-zA-Z]+) om (?P<start>\d{2}:\d{2})"
    r"(?: tot (?P<end>\d{2}:\d{2}))?\n"
    r"(?P<cinema>[^\n]+)",
    re.MULTILINE,
)
_RESERVERING_REF_RE = re.compile(r"Referentie:\s*(\S+)")
_RESERVERING_SCREENING_RE = re.compile(r"^(Zaal[^\n]*)\n([^\n]+)$", re.MULTILINE)


def _parse_reservering_shape(body: str, received_date: date | None) -> PatheBooking | None:
    header_match = _RESERVERING_HEADER_RE.search(body)
    ref_match = _RESERVERING_REF_RE.search(body)
    if not (header_match and ref_match):
        return None
    month = _DUTCH_MONTHS.get(header_match["month"].lower())
    if month is None:
        return None

    screening_match = _RESERVERING_SCREENING_RE.search(body)
    screening_details = (
        f"{screening_match.group(1).strip()}, {screening_match.group(2).strip()}"
        if screening_match
        else None
    )
    end = header_match["end"]
    row, seat = _extract_row_seat(body)
    return PatheBooking(
        title=header_match["title"].strip(),
        date=date(_require_year(received_date), month, int(header_match["day"])),
        start_time=time.fromisoformat(header_match["start"]),
        end_time=time.fromisoformat(end) if end else None,
        cinema=_cinema_without_city(header_match["cinema"]),
        booking_ref=ref_match.group(1).strip(),
        screening_details=screening_details,
        row=row,
        seat=seat,
    )


# The Dutch tickets from 2023 on: title (often with the format in
# brackets), a dated line that now carries the year, cinema, auditorium.
# The booking code sits on its own line above the "Tickets" heading.
_DATED_HEADER_RE = re.compile(
    r"^(?P<title>[^\n]+?)(?: \((?:dolby|imax|4dx)\))?\n"
    r"\w+dag (?P<day>\d{1,2}) (?P<month>[a-zA-Z]+) (?P<year>\d{4})"
    r" om (?P<start>\d{2}:\d{2}) tot (?P<end>\d{2}:\d{2})\n"
    r"(?P<cinema>[^\n]+)\n"
    r"(?P<auditorium>Zaal[^\n]*)\n"
    r"(?P<seat>[^\n]+)",
    re.IGNORECASE | re.MULTILINE,
)
_DATED_REF_RE = re.compile(r"^([A-Z0-9]{5,10})\nTickets\n", re.MULTILINE)


def _parse_dated_ticket_shape(body: str, received_date: date | None) -> PatheBooking | None:
    header_match = _DATED_HEADER_RE.search(body)
    ref_match = _DATED_REF_RE.search(body)
    if not (header_match and ref_match):
        return None
    month = _DUTCH_MONTHS.get(header_match["month"].lower())
    if month is None:
        return None

    row, seat = _extract_row_seat(body)
    return PatheBooking(
        title=header_match["title"].strip(),
        date=date(int(header_match["year"]), month, int(header_match["day"])),
        start_time=time.fromisoformat(header_match["start"]),
        end_time=time.fromisoformat(header_match["end"]),
        cinema=_cinema_without_city(header_match["cinema"]),
        booking_ref=ref_match.group(1),
        screening_details=f"{header_match['auditorium'].strip()}, {header_match['seat'].strip()}",
        row=row,
        seat=seat,
    )


@dataclass(frozen=True)
class _Template:
    """One named, dated Pathé confirmation template - self-documenting
    (`name`/`era` say which real emails this is for) and independently
    testable, rather than an ever-growing `or`-chain where nothing
    records which era a given regex is even for (movie-planner#200).
    Tried in the order listed below; the first match wins.
    """

    name: str
    era: str
    parse: Callable[[str, date | None], PatheBooking | None]


_TEMPLATES: tuple[_Template, ...] = (
    _Template("plain-text", "original template", _parse_plain_text_shape),
    _Template("html-derived", "2026, HTML-only (#158)", _parse_html_derived_shape),
    _Template(
        "html-legacy-wording", "2026, third template (#171)", _parse_html_legacy_wording_shape
    ),
    _Template("mobiel", "2013, e.pathe.nl 'Pathé Mobiel' (#200)", _parse_mobiel_shape),
    _Template(
        "ticketbevestiging",
        "2014, pathe.emsecure.net 'Ticketbevestiging' (#200)",
        _parse_ticketbevestiging_shape,
    ),
    _Template("reservering", "2019, info.pathe.nl (#200)", _parse_reservering_shape),
    _Template("dated-ticket", "2023 onwards, HTML-only", _parse_dated_ticket_shape),
)


def parse_pathe_email(raw: str, *, received_date: date | None = None) -> PatheBooking:
    """`received_date` is the email's own Date header - needed only for
    the three Dutch templates above, whose date text has no year of its
    own (movie-planner#200); every other template ignores it.
    """
    body = _extract_body(raw)

    for template in _TEMPLATES:
        booking = template.parse(body, received_date)
        if booking is not None:
            return booking
    raise PatheEmailParseError("could not parse this as a Pathé booking confirmation email")
