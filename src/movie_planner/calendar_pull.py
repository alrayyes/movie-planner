"""Reads calendar events back and reconciles them against the local
store - the reverse of `calendar_sync.py`'s push-only
`build_vevent`/`build_description`/`_extra_properties`, and
deliberately kept as its own module: `calendar-sync-pull` is a
separate capability from `calendar-sync`, whose push-only contract
this never touches (issue #168/#235). Nothing here writes to the
store - `detect_candidates` only reports what could change; the
caller (`cli.py`'s `sync pull`) applies an approved candidate via
`Store.create_entry`/`update_entry`/`delete_entry`.
"""

import logging
import math
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, time

import icalendar

from movie_planner.calendar_sync import (
    WEB_PROPERTIES,
    unescape_text,
    unix_newlines,
    web_copy,
)
from movie_planner.store import Entry, Store
from movie_planner.venue_locations import KNOWN_VENUE_LOCATIONS

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ParsedEvent:
    """A calendar VEVENT's structured fields, reverse-mapped from
    exactly the set `build_vevent`/`_extra_properties` write - see
    design.md's "Changed is scoped to what's actually parsed" decision.
    Ratings, Letterboxd, chain and notes are never reconstructed from
    DESCRIPTION, since that text has no reliable per-field boundary to
    parse. `web` holds what the web app's own properties say about them,
    by entry field, when the web app saved the event last, with None for
    one it doesn't have.
    """

    uid: str
    title: str
    date: date
    start_time: time | None
    end_time: time | None
    venue_name: str | None
    director: str | None
    actors: str | None
    genre: str | None
    release_year: int | None
    poster_url: str | None
    row: str | None
    seat: str | None
    room_type: str | None = None
    web: dict[str, str | None] = field(default_factory=dict)
    # What else a push writes, by entry field, with None for one the event lacks.
    details: dict[str, str | int | float | None] = field(default_factory=dict)


_DETAIL_PROPERTIES: dict[str, tuple[str, Callable[[str], str | int | float]]] = {
    "rated": ("X-RATED", str),
    "runtime": ("X-RUNTIME", str),
    "language": ("X-MOVIE-LANGUAGE", str),
    "country": ("X-MOVIE-COUNTRY", str),
    "metascore": ("X-METASCORE", str),
    "imdb_votes": ("X-IMDB-VOTES", str),
    "dvd": ("X-DVD", str),
    "box_office": ("X-BOX-OFFICE", str),
    "production": ("X-PRODUCTION", str),
    "website": ("X-WEBSITE", str),
    "trailer_url": ("X-TRAILER-URL", str),
    "collection": ("X-COLLECTION", str),
    "certification": ("X-CERTIFICATION", str),
    "keywords": ("X-KEYWORDS", str),
    "budget": ("X-BUDGET", int),
    "popularity": ("X-POPULARITY", float),
}


def _details(vevent: icalendar.Event) -> dict[str, str | int | float | None]:
    found: dict[str, str | int | float | None] = {}
    for name, (prop, read) in _DETAIL_PROPERTIES.items():
        text = _text(vevent, prop)
        if not text:
            found[name] = None
            continue
        try:
            value = read(text)
        except ValueError:
            value = None
        if value is None or not _storable(value):
            # Left out, so the stored value is neither offered up nor cleared.
            logger.warning("%s: can't read %s '%s'.", vevent.get("SUMMARY"), prop, text)
            continue
        found[name] = value
    return found


def _storable(value: str | int | float) -> bool:
    if isinstance(value, float):
        return math.isfinite(value)
    # SQLite holds a signed 64-bit integer at most.
    return not isinstance(value, int) or -(2**63) <= value < 2**63


def _web_fields(vevent: icalendar.Event) -> dict[str, str | None]:
    """The web app's own values, when it saved the event last.

    It removes DESCRIPTION on a save and copies every value in it to its own
    properties, so one that's missing was cleared there. After a push they
    aren't the newest word: the web app hasn't seen what was pushed.
    """
    if _text(vevent, "X-LAST-MODIFIED-BY") != "web" or "DESCRIPTION" in vevent:
        return {}
    return {name: _text(vevent, prop) or None for name, prop in WEB_PROPERTIES.items()}


def _text(vevent: icalendar.Event, name: str) -> str | None:
    value = vevent.get(name)
    if isinstance(value, list):
        value = value[0]
    if value is None:
        return None
    # icalendar unescapes the properties it knows, but not `X-*` ones.
    return unescape_text(str(value)) if name.startswith("X-") else str(value)


def _canonical_venue_name(name: str) -> str:
    """Alias resolution only - no store access, so this is safe to call
    while merely computing a diff, before anything is approved. The
    same table `Store.get_or_create_venue` itself consults (#196/#227);
    calling that method is what actually creates a venue row, and stays
    reserved for applying an approved candidate, never detection.
    """
    location = KNOWN_VENUE_LOCATIONS.get(name)
    return location.canonical_name if location is not None else name


def _resolve_venue_name(vevent: icalendar.Event) -> str | None:
    """design.md's "Venue resolution: exact-match strip, not a guess" -
    strips a trailing address suffix from LOCATION only when it exactly
    matches the event's own X-* properties; otherwise LOCATION is used
    verbatim, since a manually-typed-via-web LOCATION might not follow
    either shape at all.

    Two suffix shapes to try, mirroring cli.py's `_venue_location`
    exactly (issue #283's mutmut-testing-coverage regression, movie-
    planner-web#400's report of an entire history's venues collapsing
    into "Other locations"): a venue with a verified street address
    *and* postal code gets the fuller ", street, postal city, country"
    suffix, tried first since it's the more specific shape; every other
    venue only ever gets the plain ", city, country" one. Trying the
    plain suffix alone against the fuller LOCATION never matches - the
    postal code sits between the comma and the city - which is exactly
    what let the whole street/postal/city/country tail get treated as
    part of the venue name instead of stripped.
    """
    location = _text(vevent, "LOCATION")
    if location is None:
        return None
    city = _text(vevent, "X-CITY")
    country = _text(vevent, "X-COUNTRY")
    if not (city and country):
        return _canonical_venue_name(location)
    street_address = _text(vevent, "X-STREET-ADDRESS")
    postal_code = _text(vevent, "X-POSTAL-CODE")
    suffixes = []
    if street_address and postal_code:
        suffixes.append(f", {street_address}, {postal_code} {city}, {country}")
    suffixes.append(f", {city}, {country}")
    for suffix in suffixes:
        if location.endswith(suffix):
            return _canonical_venue_name(location[: -len(suffix)])
    return _canonical_venue_name(location)


def _dt(vevent: icalendar.Event, name: str) -> date | datetime:
    # vevent[name] is typed as icalendar's big property-value union -
    # only the DATE/DATE-TIME wrapper actually has .dt, same narrowing
    # calendar_sync's own tests already use for the forward direction.
    value = vevent[name]
    assert isinstance(value, icalendar.vDDDTypes)  # nosec B101 - narrows a real-server invariant
    assert isinstance(value.dt, date)  # nosec B101 - same
    return value.dt


def _wall_clock(value: datetime) -> datetime:
    """A viewing's time as the viewer logged it: a wall-clock time.

    This CLI writes floating times, which come back naive and are already that. A
    time with a zone (a trailing Z, or a TZID) is what other clients write; the
    web app wrote UTC until movie-planner-web#752, so a viewing logged at 00:30 in
    Amsterdam is stored 23:30Z the day before. .date() and .time() on that would
    drop the zone and read the wrong date and time (#391), so it's converted to
    this machine's zone first.
    """
    if value.tzinfo is None:
        return value
    return value.astimezone().replace(tzinfo=None)


def parse_event(ical_text: str) -> ParsedEvent:
    calendar = icalendar.Calendar.from_ical(ical_text)
    (vevent,) = [c for c in calendar.subcomponents if c.name == "VEVENT"]
    assert isinstance(vevent, icalendar.Event)  # nosec B101 - narrows a real-server invariant

    dtstart = _dt(vevent, "dtstart")
    if isinstance(dtstart, datetime):
        dtstart = _wall_clock(dtstart)
        entry_date = dtstart.date()
        start_time: time | None = dtstart.time()
    else:
        entry_date = dtstart
        start_time = None

    end_time: time | None = None
    if "dtend" in vevent:
        dtend = _dt(vevent, "dtend")
        # build_vevent only ever sets DTEND as DATE-TIME - narrows a real-server invariant.
        assert isinstance(dtend, datetime)  # nosec B101
        end_time = _wall_clock(dtend).time()

    release_year_text = _text(vevent, "X-YEAR")

    return ParsedEvent(
        uid=str(vevent["uid"]),
        title=str(vevent["summary"]),
        date=entry_date,
        start_time=start_time,
        end_time=end_time,
        venue_name=_resolve_venue_name(vevent),
        director=_text(vevent, "X-DIRECTOR"),
        actors=_text(vevent, "X-ACTORS"),
        genre=_text(vevent, "X-GENRE"),
        release_year=int(release_year_text) if release_year_text else None,
        poster_url=_text(vevent, "X-POSTER-URL"),
        row=_text(vevent, "X-ROW"),
        seat=_text(vevent, "X-SEAT"),
        room_type=_text(vevent, "X-ROOM-TYPE"),
        web=_web_fields(vevent),
        details=_details(vevent),
    )


@dataclass(frozen=True)
class FieldDiff:
    field: str
    stored: object
    calendar: object


@dataclass(frozen=True)
class NewCandidate:
    parsed: ParsedEvent


@dataclass(frozen=True)
class ChangedCandidate:
    entry: Entry
    parsed: ParsedEvent
    diffs: list[FieldDiff]


@dataclass(frozen=True)
class RemovedCandidate:
    entry: Entry


@dataclass(frozen=True)
class LinkCandidate:
    """An entry and an event that are the same viewing under another UID.
    Accepting it takes the UID and nothing else, so the link alone never
    overwrites what the entry holds.
    """

    entry: Entry
    uid: str


Candidate = NewCandidate | ChangedCandidate | RemovedCandidate | LinkCandidate


def _venue_name_for_entry(store: Store, entry: Entry) -> str | None:
    if entry.venue_id is None:
        return None
    venue = next((v for v in store.list_venues() if v.id == entry.venue_id), None)
    return venue.name if venue is not None else None


def _diff_entry(entry: Entry, parsed: ParsedEvent, venue_name: str | None) -> list[FieldDiff]:
    # Exactly the structured fields spec.md's "Detect a local entry whose
    # linked event changed" requirement lists, then what the web app keeps
    # in its own properties. DESCRIPTION is never compared.
    comparisons: tuple[tuple[str, object, object], ...] = (
        ("title", entry.title, parsed.title),
        ("date", entry.date, parsed.date),
        ("start_time", entry.start_time, parsed.start_time),
        ("end_time", entry.end_time, parsed.end_time),
        ("venue", venue_name, parsed.venue_name),
        ("director", entry.director, parsed.director),
        ("actors", entry.actors, parsed.actors),
        ("genre", entry.genre, parsed.genre),
        ("release_year", entry.release_year, parsed.release_year),
        ("poster_url", entry.poster_url, parsed.poster_url),
        ("row", entry.row, parsed.row),
        ("seat", entry.seat, parsed.seat),
        ("room_type", entry.room_type, parsed.room_type),
    )
    details = tuple((name, getattr(entry, name), value) for name, value in parsed.details.items())
    return [
        FieldDiff(field=name, stored=stored, calendar=calendar_value)
        for name, stored, calendar_value in comparisons + details
        if stored != calendar_value
    ] + _diff_web_fields(entry, parsed)


def _diff_web_fields(entry: Entry, parsed: ParsedEvent) -> list[FieldDiff]:
    diffs = []
    for name, value in parsed.web.items():
        stored: str | None = getattr(entry, name)
        if stored == value:
            continue
        if stored and value in (unix_newlines(stored), web_copy(stored)):
            continue
        # DESCRIPTION never carries this one, so the web app never had it.
        if name == "letterboxd_rating" and value is None and not entry.letterboxd_url:
            continue
        diffs.append(FieldDiff(field=name, stored=stored, calendar=value))
    return diffs


def _link_by_date_and_title(
    entries: list[Entry], events: list[ParsedEvent]
) -> dict[int, ParsedEvent]:
    """Pairs entries and events that no UID joins, by entry id. A date and
    title shared by more than one on either side says nothing, so those are
    left alone.
    """
    by_key: defaultdict[tuple[date, str], tuple[list[Entry], list[ParsedEvent]]]
    by_key = defaultdict(lambda: ([], []))
    for entry in entries:
        by_key[entry.date, entry.title][0].append(entry)
    for event in events:
        by_key[event.date, event.title][1].append(event)
    return {
        same[0].id: found[0]
        for same, found in by_key.values()
        if len(same) == 1 and len(found) == 1
    }


@dataclass(frozen=True)
class UnreadableEvent:
    """An event `parse_event` can't take, usually one another app wrote."""

    text: str
    uid: str | None
    # Every title in it: a changed occurrence can have its own.
    titles: tuple[str, ...]

    @property
    def name(self) -> str:
        return next(iter(self.titles), None) or self.uid or "unknown"


def _unreadable(ical_text: str) -> UnreadableEvent:
    try:
        vevents = icalendar.Calendar.from_ical(ical_text).walk("VEVENT")
    except ValueError:
        vevents = []
    uids = [str(v["uid"]) for v in vevents if "uid" in v]
    titles = tuple(str(v["summary"]) for v in vevents if "summary" in v)
    return UnreadableEvent(text=ical_text, uid=next(iter(uids), None), titles=titles)


def read_events(ical_texts: list[str]) -> tuple[list[ParsedEvent], list[UnreadableEvent]]:
    """One odd event must not stop the others from being read."""
    parsed: list[ParsedEvent] = []
    unreadable: list[UnreadableEvent] = []
    for text in ical_texts:
        try:
            parsed.append(parse_event(text))
        except Exception:  # noqa: BLE001 - whatever it is, it's only this event
            unreadable.append(_unreadable(text))
    return parsed, unreadable


def detect_candidates(store: Store, ical_texts: list[str]) -> list[Candidate]:
    """Reads every event's UID and compares it against the local store's
    entries by `caldav_uid` - see spec.md's three detection
    requirements. What no UID joins is linked by date and title. Read-only: nothing here writes to the store, so
    running `sync pull` to see what it would do is always safe.
    """
    parsed_events, unreadable = read_events(ical_texts)
    unreadable_uids = {e.uid for e in unreadable if e.uid is not None}
    # Without a UID there's no telling whose event it is.
    anonymous = any(e.uid is None for e in unreadable)
    events_by_uid = {p.uid: p for p in parsed_events}
    entries = store.list_entries()
    synced_entries_by_uid = {e.caldav_uid: e for e in entries if e.caldav_uid is not None}

    links = _link_by_date_and_title(
        # An entry whose own event is only unreadable mustn't move to another.
        [e for e in entries if e.caldav_uid not in events_by_uid.keys() | unreadable_uids],
        [p for p in parsed_events if p.uid not in synced_entries_by_uid],
    )
    linked_uids = {p.uid for p in links.values()}

    candidates: list[Candidate] = [
        NewCandidate(parsed=parsed)
        for parsed in parsed_events
        if parsed.uid not in synced_entries_by_uid and parsed.uid not in linked_uids
    ]

    for entry in entries:
        link = links.get(entry.id)
        if link is not None:
            candidates.append(LinkCandidate(entry=entry, uid=link.uid))
            continue
        if entry.caldav_uid is None:
            continue
        parsed = events_by_uid.get(entry.caldav_uid)
        if parsed is None:
            if not anonymous and entry.caldav_uid not in unreadable_uids:
                candidates.append(RemovedCandidate(entry=entry))
            continue
        diffs = _diff_entry(entry, parsed, _venue_name_for_entry(store, entry))
        if diffs:
            candidates.append(ChangedCandidate(entry=entry, parsed=parsed, diffs=diffs))

    return candidates
