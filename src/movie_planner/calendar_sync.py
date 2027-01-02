"""Push-only sync to a Baikal (CalDAV) calendar. The local store is always
authoritative - see design.md's "Source of truth" and "Sync failure"
decisions. Nothing here ever reads the calendar back into the store.
"""

import logging
import re
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, time
from importlib.metadata import version
from typing import Protocol, cast

import icalendar
from caldav.davclient import DAVClient
from caldav.lib.error import NotFoundError

from movie_planner.errors import MoviePlannerError
from movie_planner.store import Entry, Store
from movie_planner.user_agent import USER_AGENT_HEADER

logger = logging.getLogger(__name__)


class CalendarSyncError(MoviePlannerError):
    """Raised when pushing to the calendar fails. The local entry is
    already persisted and unaffected by the failure - calling the same
    method again retries the same push.
    """


def build_description(
    entry: Entry, *, chain: str | None = None, screening_details: str | None = None
) -> str | None:
    """Builds the text for a VEVENT's description from whatever metadata
    an entry has - ratings, Letterboxd, the venue's chain, and, for a
    Pathé-sourced entry, the screening format/seat text - or None when
    there's nothing to show. Nothing here is persisted on `Entry`; chain
    comes from the venue, and screening details are provenance for the
    calendar event only. See design.md's "Description content" decision.
    City/country go on LOCATION (via `_venue_location` in cli.py) and,
    additionally, their own X-CITY/X-COUNTRY properties (issue #217) -
    never in the description here.
    """
    lines: list[str] = []
    if entry.imdb_rating and entry.imdb_url:
        lines.append(f"IMDb: {entry.imdb_rating} ({entry.imdb_url})")
    elif entry.imdb_rating:
        lines.append(f"IMDb: {entry.imdb_rating}")
    elif entry.imdb_url:
        lines.append(f"IMDb: {entry.imdb_url}")
    if entry.rotten_tomatoes_rating:
        lines.append(f"Rotten Tomatoes: {entry.rotten_tomatoes_rating}")
    if entry.metacritic_rating:
        lines.append(f"Metacritic: {entry.metacritic_rating}")
    # Long-form OMDb fields (issue #237) - labelled, same reasoning as
    # Notes below: nothing but position would otherwise tell them
    # apart from each other or from screening_details.
    if entry.released:
        lines.append(f"Released: {entry.released}")
    if entry.plot:
        lines.append(f"Plot: {entry.plot}")
    if entry.awards:
        lines.append(f"Awards: {entry.awards}")
    if entry.letterboxd_url:
        suffix = f" ({entry.letterboxd_rating})" if entry.letterboxd_rating else ""
        lines.append(f"Letterboxd: {entry.letterboxd_url}{suffix}")
    if chain:
        lines.append(f"Chain: {chain}")
    if entry.notes:
        lines.append(f"Notes: {entry.notes}")
    if screening_details:
        lines.append(screening_details)
    return "\n".join(lines) if lines else None


def unix_newlines(value: str) -> str:
    return value.replace("\r\n", "\n").replace("\r", "\n")


def escape_text(value: str) -> str:
    """RFC 5545 section 3.3.11 TEXT escaping. icalendar applies it to the
    properties it knows and leaves `X-*` ones alone, but movie-planner-web
    escapes those too, so we do."""
    value = unix_newlines(value)
    for plain, escaped in (("\\", "\\\\"), (";", "\\;"), (",", "\\,"), ("\n", "\\n")):
        value = value.replace(plain, escaped)
    return value


def unescape_text(value: str) -> str:
    """The reverse, in one pass so an escaped backslash isn't read twice. A
    backslash that starts no escape stays, for values written before this."""
    newlines = {"n": "\n", "N": "\n"}
    return re.sub(r"\\([nN,;\\])", lambda match: newlines.get(match[1], match[1]), value)


def build_vevent(
    *,
    uid: str,
    title: str,
    entry_date: date,
    start_time: time | None,
    end_time: time | None,
    venue: str | None,
    description: str | None = None,
    extra_properties: dict[str, str] | None = None,
    geo: tuple[float, float] | None = None,
) -> str:
    """Maps a movie-log entry's date/time completeness to a VEVENT:
    date-only -> all-day, start-only -> DTSTART with no DTEND, both -> a
    normal ranged event. See design.md's "VEVENT mapping" decision.
    `extra_properties` covers movie-planner's custom `X-*` properties
    (`X-POSTER-URL`, `X-DIRECTOR`, `X-ACTORS`, `X-GENRE`, `X-YEAR`) -
    bare X-NAME form, matching what movie-planner-web already reads, per
    docs/calendar-schema.md. Only set (non-empty) values belong in the
    dict; this adds whatever it's given with no further filtering.
    `geo` is `(latitude, longitude)` for a venue with known coordinates
    (issue #170) - omitted entirely, never guessed, when there are none.
    """
    calendar = icalendar.Calendar()
    calendar.add("prodid", "-//movie-planner//EN")
    calendar.add("version", "2.0")

    event = icalendar.Event()
    event.add("uid", uid)
    event.add("summary", title)
    if venue:
        event.add("location", venue)
    if description:
        event.add("description", description)
    if geo is not None:
        event.add("geo", geo)
    for name, value in (extra_properties or {}).items():
        event.add(name, escape_text(value))

    if start_time is None:
        event.add("dtstart", entry_date)
    elif end_time is None:
        event.add("dtstart", datetime.combine(entry_date, start_time))
    else:
        event.add("dtstart", datetime.combine(entry_date, start_time))
        event.add("dtend", datetime.combine(entry_date, end_time))

    calendar.add_component(event)
    # icalendar ships no return-type annotations; to_ical() always returns
    # bytes at runtime.
    return cast(bytes, calendar.to_ical()).decode("utf-8")


# What build_vevent writes besides the X- properties. DURATION is here because
# it can't sit beside the DTEND the CLI may write.
_STANDARD_PROPERTIES = frozenset(
    {"UID", "SUMMARY", "LOCATION", "DESCRIPTION", "GEO", "DTSTART", "DTEND", "DURATION"}
)


# Differences in these are bookkeeping, not an edit anybody would miss.
_UNREPORTED_PROPERTIES = frozenset(
    {"UID", "X-IMPORTER", "X-IMPORTER-VERSION", "X-LAST-MODIFIED-BY"}
)


def _values(component: icalendar.Component, name: str) -> list[bytes]:
    value = component.get(name, [])
    return [item.to_ical() for item in (value if isinstance(value, list) else [value])]


def _text_value(component: icalendar.Component, name: str) -> str:
    value = component[name]
    return unescape_text(str(value[0] if isinstance(value, list) else value))


# What the web app keeps in its own properties for values the CLI only
# writes into DESCRIPTION, by entry field. Its own take priority there.
WEB_PROPERTIES = {
    "notes": "X-NOTES",
    "plot": "X-SYNOPSIS",
    "awards": "X-AWARDS",
    "released": "X-RELEASED",
    "imdb_rating": "X-RATING-IMDB",
    "rotten_tomatoes_rating": "X-RATING-ROTTEN-TOMATOES",
    "metacritic_rating": "X-RATING-METACRITIC",
    "letterboxd_url": "X-LETTERBOXD-URL",
    "letterboxd_rating": "X-LETTERBOXD-RATING",
}


def _web_values(entry: Entry) -> dict[str, str | None]:
    return {prop: getattr(entry, name) for name, prop in WEB_PROPERTIES.items()}


def web_copy(value: str) -> str | None:
    """What the web app can take of a value from DESCRIPTION: its first
    line, trimmed.
    """
    return unix_newlines(value).split("\n", 1)[0].strip() or None


def _saved_by_web(event: icalendar.Component) -> bool:
    return str(event.get("X-LAST-MODIFIED-BY", "")) == "web"


def _warn_about_cleared_web_values(
    event: icalendar.Component, title: str, web_values: Mapping[str, str | None]
) -> None:
    # The web app removes DESCRIPTION when it saves, and copies every value
    # in it to its own properties. One that's missing was cleared there.
    if not _saved_by_web(event) or "DESCRIPTION" in event:
        return
    for name, value in web_values.items():
        # DESCRIPTION carries a Letterboxd rating only beside its URL.
        if name == "X-LETTERBOXD-RATING" and not web_values.get("X-LETTERBOXD-URL"):
            continue
        if value and name not in event:
            logger.warning("%s: the web app will show %s again, which it didn't have.", title, name)


def _update_web_values(
    event: icalendar.Component, web_values: Mapping[str, str | None]
) -> list[str]:
    """Writes the CLI's values over the web app's own copies, which it reads
    ahead of DESCRIPTION. A value the CLI doesn't hold is left alone, since
    the web app looks some up itself. Returns the names that now read
    differently.
    """
    changed = []
    for name, value in web_values.items():
        if name not in event or not value:
            continue
        if _text_value(event, name) not in (unix_newlines(value), web_copy(value)):
            changed.append(name)
        event.pop(name)
        event[name] = icalendar.vUnknown(escape_text(value))
    return changed


def _remove_cleared_web_values(
    event: icalendar.Component, cleared: Mapping[str, set[str]]
) -> list[str]:
    """Removes the web app's copy of a value the CLI has cleared. Only a
    copy of something the CLI once held goes: the web app looks some values
    up itself, and its user can type new ones. Returns the names removed.
    """
    removed = []
    for name, held in cleared.items():
        if name not in event:
            continue
        copies = {copy for value in held for copy in (unix_newlines(value), web_copy(value))}
        if unix_newlines(_text_value(event, name)) in copies:
            event.pop(name)
            removed.append(name)
    return removed


def _changes(event: icalendar.Component, replacement: icalendar.Component, name: str) -> bool:
    # The web app drops DESCRIPTION on every edit, so re-adding it is no news.
    # Any other property it left out was cleared, and this would bring it back.
    if name not in event:
        return name in replacement and name != "DESCRIPTION"
    if name == "DTEND" and _values(event, name) == _values(event, "DTSTART"):
        # How the web app writes a viewing that has no end time.
        return name in replacement
    return _values(event, name) != _values(replacement, name)


# Where a viewing was, as build_vevent writes it for a venue with a known address.
# The venue columns behind each property a push writes about the place.
_PLACE_COLUMNS = {
    "X-CITY": ("city",),
    "X-COUNTRY": ("country",),
    "X-STREET-ADDRESS": ("street_address",),
    "X-POSTAL-CODE": ("postal_code",),
    "GEO": ("latitude", "longitude"),
}


def _places_to_keep(
    event: icalendar.Component, replacement: icalendar.Component, cleared: set[str]
) -> set[str]:
    """What the event says about the push's own venue that the push has nothing
    for, so writing the CLI's version would only lose it. A detail cleared from
    the venue on purpose isn't kept.
    """
    if "X-CITY" in replacement or "LOCATION" not in event or "LOCATION" not in replacement:
        return set()
    held, pushed = str(event["LOCATION"]), str(replacement["LOCATION"])
    if held != pushed and not ("X-CITY" in event and held.startswith(f"{pushed}, ")):
        return set()
    unset = {prop for prop, columns in _PLACE_COLUMNS.items() if cleared.intersection(columns)}
    kept = {p for p in _PLACE_COLUMNS if p not in replacement and p not in unset}
    # LOCATION spells out the address, so clearing any part of it rewrites it.
    if not unset - {"GEO"}:
        kept.add("LOCATION")
    return kept


def _merge(
    existing: str,
    new: str,
    owned: frozenset[str],
    web_values: Mapping[str, str | None],
    cleared: Mapping[str, set[str]],
    cleared_place: set[str],
) -> str:
    """The existing event with the CLI's own properties replaced by the new
    ones, so anything another app added stays (movie-planner#605).
    """
    calendar = icalendar.Calendar.from_ical(existing)
    events = calendar.walk("VEVENT")
    # An override of one occurrence can come before the event itself.
    event = next((e for e in events if "RECURRENCE-ID" not in e), events[0])
    replacement = icalendar.Calendar.from_ical(new).walk("VEVENT")[0]
    owned = owned | _STANDARD_PROPERTIES
    owned -= _places_to_keep(event, replacement, cleared_place)
    _warn_about_cleared_web_values(event, str(replacement["SUMMARY"]), web_values)
    saved_by_web = _saved_by_web(event)
    # Read before the web app's copies are overwritten.
    previous = {name: _text_value(event, name) for name in web_values if name in event}
    rewritten = _update_web_values(event, web_values)
    rewritten += _remove_cleared_web_values(event, cleared)
    if rewritten and not saved_by_web:
        # An older release kept the copy when it pushed, so this can be a web
        # edit that was never pulled. Printing it is all that saves it.
        logger.warning(
            "%s: this push replaced the web app's own %s.",
            replacement["SUMMARY"],
            ", ".join(f"{name} (was '{previous[name]}')" for name in sorted(rewritten)),
        )
    if saved_by_web:
        changed = sorted(
            [name for name in owned - _UNREPORTED_PROPERTIES if _changes(event, replacement, name)]
            + rewritten
        )
        if changed:
            logger.warning(
                "%s was edited in the web app; this push changed %s.",
                replacement["SUMMARY"],
                ", ".join(
                    f"{name} (was '{previous.get(name) or _text_value(event, name)}')"
                    if name.startswith("X-") and (name in previous or name in event)
                    else name
                    for name in changed
                ),
            )
    for name in owned:
        event.pop(name, None)
        if name in replacement:
            event[name] = replacement[name]
    return cast(bytes, calendar.to_ical()).decode("utf-8")


class _CalDAVEvent(Protocol):
    """The slice of a caldav.Event (or the test double standing in for
    one) this module needs.
    """

    data: str

    def save(self) -> None: ...
    def delete(self) -> None: ...


class _CalDAVCalendar(Protocol):
    """The slice of caldav.Calendar this module depends on - narrow enough
    that a test double can satisfy it without touching the real library.
    """

    # Sequence, not list: list[T] is invariant, so a concrete implementation
    # returning list[FakeEvent] (the test double) or list[caldav.CalendarObjectResource]
    # (the real one) wouldn't structurally satisfy list[object] - Sequence[T]
    # is covariant, and nothing here needs list-specific mutation anyway.
    def events(self) -> Sequence[object]: ...
    def add_event(self, ical: str) -> object: ...
    def event_by_uid(self, uid: str) -> _CalDAVEvent: ...


@dataclass(frozen=True)
class PurgeResult:
    deleted: int
    failed: int


def combine_events(ical_texts: list[str]) -> bytes:
    """One calendar file holding every event, for a copy to restore from."""
    combined = icalendar.Calendar()
    combined.add("version", "2.0")
    combined.add("prodid", "-//movie-planner//backup//EN")
    for text in ical_texts:
        for component in icalendar.Calendar.from_ical(text).subcomponents:
            combined.add_component(component)
    return cast(bytes, combined.to_ical())


class CalendarClient:
    def __init__(self, calendar: _CalDAVCalendar) -> None:
        self._calendar = calendar

    @classmethod
    def connect(cls, *, url: str, username: str, password: str) -> CalendarClient:
        client = DAVClient(url=url, username=username, password=password, headers=USER_AGENT_HEADER)
        # caldav.DAVClient.calendar() ships no annotations at all - cast
        # covers the return type, but the call itself still needs the
        # ignore for strict mode's disallow_untyped_calls.
        return cls(cast(_CalDAVCalendar, client.calendar(url=url)))  # type: ignore[no-untyped-call]

    def list_events(self) -> list[str]:
        """Raw iCalendar text for every event on the calendar - the read
        side `sync pull` (issue #235) needs.
        """
        return [cast(_CalDAVEvent, e).data for e in self._calendar.events()]

    def create_event(self, ical_text: str) -> None:
        self._calendar.add_event(ical=ical_text)

    def update_event(
        self,
        uid: str,
        ical_text: str,
        *,
        owned: frozenset[str],
        web_values: Mapping[str, str | None] | None = None,
        cleared: Mapping[str, set[str]] | None = None,
        cleared_place: set[str] | None = None,
    ) -> None:
        """`owned` names the X- properties the CLI writes, set or not.
        `cleared` has the earlier values of each web app property whose value
        the CLI no longer holds.
        """
        event = self._calendar.event_by_uid(uid)
        event.data = _merge(
            event.data, ical_text, owned, web_values or {}, cleared or {}, cleared_place or set()
        )
        event.save()

    def delete_event(self, uid: str) -> None:
        event = self._calendar.event_by_uid(uid)
        event.delete()

    def delete_all_events(self) -> PurgeResult:
        """Deletes every event on the calendar (issue #405). One event that
        won't delete doesn't stop the rest; the counts say how it went.
        """
        deleted = failed = 0
        for event in self._calendar.events():
            try:
                cast(_CalDAVEvent, event).delete()
                deleted += 1
            except Exception:  # noqa: BLE001
                failed += 1
        return PurgeResult(deleted=deleted, failed=failed)


def _extra_values(
    entry: Entry,
    *,
    city: str | None = None,
    country: str | None = None,
    street_address: str | None = None,
    postal_code: str | None = None,
    importer: str | None = None,
) -> dict[str, str | None]:
    return {
        "X-POSTER-URL": entry.poster_url,
        "X-DIRECTOR": entry.director,
        "X-ACTORS": entry.actors,
        "X-GENRE": entry.genre,
        "X-YEAR": str(entry.release_year) if entry.release_year is not None else None,
        # Additive to LOCATION's own "venue, city, country" string
        # (issue #217) - a structured field movie-planner-web can read
        # without parsing LOCATION apart, same "omit, never guess" rule
        # as everything else here: only set for a venue matching the
        # hardcoded chain/location table.
        "X-CITY": city,
        "X-COUNTRY": country,
        # Same reasoning as X-CITY/X-COUNTRY, split rather than one
        # combined X-ADDRESS (issue #283, agreed jointly with
        # movie-planner-web): a direct 1:1 passthrough, each omitted
        # independently when its own value isn't known - LOCATION is the
        # only place these two are ever paired together.
        "X-STREET-ADDRESS": street_address,
        "X-POSTAL-CODE": postal_code,
        # Structured, unlike screening_details' free text (issue #218) -
        # already on Entry itself, so no extra push_new/push_update
        # parameter is needed the way city/country above required one.
        "X-ROW": entry.row,
        "X-SEAT": entry.seat,
        "X-ROOM-TYPE": entry.room_type,
        # The rest of OMDb's response (issue #237) - discrete values
        # only; Plot/Awards/Released go into DESCRIPTION instead
        # (build_description below), same as ratings/Letterboxd
        # already do, since they're long-form text rather than a
        # single value. X-MOVIE-LANGUAGE/X-MOVIE-COUNTRY, not
        # X-LANGUAGE/X-COUNTRY - the movie's own country/language of
        # origin is a different thing from the venue's X-CITY/
        # X-COUNTRY (#217), and reusing that name would collide.
        "X-RATED": entry.rated,
        "X-RUNTIME": entry.runtime,
        "X-MOVIE-LANGUAGE": entry.language,
        "X-MOVIE-COUNTRY": entry.country,
        "X-METASCORE": entry.metascore,
        "X-IMDB-VOTES": entry.imdb_votes,
        "X-DVD": entry.dvd,
        "X-BOX-OFFICE": entry.box_office,
        "X-PRODUCTION": entry.production,
        "X-WEBSITE": entry.website,
        # TMDb's own YouTube trailer link (issue #236) - not from OMDb,
        # looked up separately by imdb_id once OMDb has matched a title.
        # Same "omit, never guess" rule: no tmdb.api_key configured, or no
        # official YouTube trailer found, and this is simply absent.
        "X-TRAILER-URL": entry.trailer_url,
        # TMDb-derived fields with no OMDb equivalent (issue #311) -
        # X-ACTORS/X-WEBSITE above are also TMDb-sourced when TMDb has a
        # richer value, but reuse those existing properties rather than
        # adding parallel ones. X-CERTIFICATION, not X-RATED - a
        # different rating system (TMDb's release_dates) from OMDb's own
        # Rated, which stays untouched.
        "X-COLLECTION": entry.collection,
        "X-CERTIFICATION": entry.certification,
        "X-KEYWORDS": entry.keywords,
        "X-BUDGET": str(entry.budget) if entry.budget is not None else None,
        "X-POPULARITY": str(entry.popularity) if entry.popularity is not None else None,
        # Debugging provenance (issue #257) - which movie-planner command
        # performed this push, and which version of the tool did it.
        # Same "omit, never guess" rule: a caller that doesn't pass
        # importer (a test using CalendarSync directly, say) gets
        # neither property, rather than a guessed "unknown" importer
        # with a real version attached to it.
        # The web app logs an outside change only when this isn't "web".
        "X-LAST-MODIFIED-BY": "cli",
        "X-IMPORTER": importer,
        "X-IMPORTER-VERSION": version("movie-planner") if importer else None,
    }


def _set_only(values: dict[str, str | None]) -> dict[str, str]:
    return {name: value for name, value in values.items() if value}


class CalendarSync:
    def __init__(self, store: Store, client: CalendarClient) -> None:
        self._store = store
        self._client = client

    def push_new(
        self,
        entry: Entry,
        *,
        venue: str | None,
        chain: str | None = None,
        screening_details: str | None = None,
        geo: tuple[float, float] | None = None,
        city: str | None = None,
        country: str | None = None,
        street_address: str | None = None,
        postal_code: str | None = None,
        importer: str | None = None,
    ) -> Entry:
        # uuid7, not uuid4: time-ordered, so newly-created entries insert
        # sequentially rather than at a random point - and it's already
        # in Python 3.14's stdlib, no new dependency needed.
        uid = str(uuid.uuid7())
        ical_text = build_vevent(
            uid=uid,
            title=entry.title,
            entry_date=entry.date,
            start_time=entry.start_time,
            end_time=entry.end_time,
            venue=venue,
            description=build_description(entry, chain=chain, screening_details=screening_details),
            extra_properties=_set_only(
                _extra_values(
                    entry,
                    city=city,
                    country=country,
                    street_address=street_address,
                    postal_code=postal_code,
                    importer=importer,
                )
            ),
            geo=geo,
        )
        logger.debug("Calendar push (create, uid=%s):\n%s", uid, ical_text)
        # The local store records this UID *before* the CalDAV create,
        # not after (issue #246). An interruption between the two - a
        # killed process, a dropped connection after the server actually
        # created the event - used to leave caldav_uid unset locally
        # while a real, orphaned event sat on the calendar; the next
        # retry had no way to tell it had already been created and made
        # a second, genuinely duplicate one. With the write done first,
        # the local record and the (possibly not-yet-existing) calendar
        # event always agree on the UID, so any later push for this
        # entry - push_update, from a normal retry or `sync refresh` -
        # either finds the real event and updates it, or gets
        # NotFoundError and recovers through the same path #166 already
        # added, in both cases without ever creating a second event.
        #
        # A caught create_event failure deliberately does NOT roll this
        # back to None: there's no reliable way here to tell "definitely
        # never reached the server" apart from "reached it, and only the
        # response was lost" - rolling back would reopen this exact bug
        # for the second case. Leaving it recorded is safe either way,
        # for the same reason above.
        updated = self._store.update_entry(entry.id, caldav_uid=uid)
        try:
            self._client.create_event(ical_text)
        except Exception as e:
            raise CalendarSyncError(f"could not sync '{entry.title}' to the calendar: {e}") from e
        return updated

    def push_update(
        self,
        entry: Entry,
        *,
        venue: str | None,
        chain: str | None = None,
        screening_details: str | None = None,
        geo: tuple[float, float] | None = None,
        city: str | None = None,
        country: str | None = None,
        street_address: str | None = None,
        postal_code: str | None = None,
        importer: str | None = None,
    ) -> None:
        if entry.caldav_uid is None:
            raise CalendarSyncError(f"'{entry.title}' has never been synced to the calendar")
        values = _extra_values(
            entry,
            city=city,
            country=country,
            street_address=street_address,
            postal_code=postal_code,
            importer=importer,
        )
        ical_text = build_vevent(
            uid=entry.caldav_uid,
            title=entry.title,
            entry_date=entry.date,
            start_time=entry.start_time,
            end_time=entry.end_time,
            venue=venue,
            description=build_description(entry, chain=chain, screening_details=screening_details),
            extra_properties=_set_only(values),
            geo=geo,
        )
        logger.debug("Calendar push (update, uid=%s):\n%s", entry.caldav_uid, ical_text)
        venue_name = next(
            (v.name for v in self._store.list_venues() if v.id == entry.venue_id), None
        )
        try:
            self._client.update_event(
                entry.caldav_uid,
                ical_text,
                owned=frozenset(values),
                web_values=_web_values(entry),
                cleared={
                    prop: self._store.previous_values(entry.id, name)
                    for name, prop in WEB_PROPERTIES.items()
                    if not getattr(entry, name)
                },
                cleared_place=self._store.cleared_venue_fields(venue_name) if venue_name else set(),
            )
        except NotFoundError:
            # The calendar no longer has this UID - wiped or rebuilt
            # out-of-band (movie-planner#166). Treat the entry as never
            # synced instead of failing forever: clear the stale UID and
            # create a fresh event.
            never_synced = self._store.update_entry(entry.id, caldav_uid=None)
            self.push_new(
                never_synced,
                venue=venue,
                chain=chain,
                screening_details=screening_details,
                geo=geo,
                city=city,
                country=country,
                street_address=street_address,
                postal_code=postal_code,
                importer=importer,
            )
        except Exception as e:
            raise CalendarSyncError(
                f"could not sync the update to '{entry.title}' to the calendar: {e}"
            ) from e

    def push_delete(self, entry: Entry) -> None:
        if entry.caldav_uid is None:
            return
        try:
            self._client.delete_event(entry.caldav_uid)
        except Exception as e:
            raise CalendarSyncError(
                f"could not remove '{entry.title}' from the calendar: {e}"
            ) from e
