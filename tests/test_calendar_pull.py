import time as time_module
from collections.abc import Callable, Iterator
from dataclasses import replace
from datetime import date, time
from pathlib import Path
from typing import Any

import pytest

from movie_planner.calendar_pull import (
    ChangedCandidate,
    FieldDiff,
    LinkCandidate,
    NewCandidate,
    ParsedEvent,
    RemovedCandidate,
    _diff_entry,
    _venue_name_for_entry,
    detect_candidates,
    parse_event,
)
from movie_planner.calendar_sync import (
    _extra_values,
    _set_only,
    build_vevent,
    escape_text,
    unescape_text,
)
from movie_planner.store import Entry, Store

# --- #391: a viewing's time is the wall-clock time the viewer logged ---
#
# This CLI writes floating times (DTSTART:20240315T190000, no Z, no TZID) and
# reads them back untouched. The web app wrote UTC until
# alrayyes/movie-planner-web#752, so a viewing logged at 00:30 in Amsterdam is
# stored 23:30Z the day before. icalendar hands back an aware datetime for those,
# and .date()/.time() used to drop the zone, which gave the wrong date and time.
# Each test sets the machine zone itself, so none depends on where it runs.


@pytest.fixture
def machine_zone(monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable[[str], None]]:
    def use(zone: str) -> None:
        monkeypatch.setenv("TZ", zone)
        time_module.tzset()

    yield use
    monkeypatch.undo()
    time_module.tzset()


def _vevent(*lines: str) -> str:
    return "\r\n".join(
        [
            "BEGIN:VCALENDAR",
            "BEGIN:VEVENT",
            "UID:u",
            "SUMMARY:Dune",
            *lines,
            "END:VEVENT",
            "END:VCALENDAR",
        ]
    )


def test_parse_event_reads_a_utc_time_as_the_machine_zones_wall_clock(
    machine_zone: Callable[[str], None],
) -> None:
    machine_zone("Europe/Amsterdam")

    parsed = parse_event(_vevent("DTSTART:20240314T233000Z", "DTEND:20240315T011500Z"))

    assert parsed.date == date(2024, 3, 15)
    assert parsed.start_time == time(0, 30)
    assert parsed.end_time == time(2, 15)


def test_parse_event_reads_a_utc_time_in_a_zone_west_of_utc(
    machine_zone: Callable[[str], None],
) -> None:
    machine_zone("America/New_York")

    parsed = parse_event(_vevent("DTSTART:20240315T230000Z", "DTEND:20240316T013000Z"))

    # 23:00Z is 19:00 in New York (EDT, UTC-4 from 10 March).
    assert parsed.date == date(2024, 3, 15)
    assert parsed.start_time == time(19, 0)
    assert parsed.end_time == time(21, 30)


def test_parse_event_leaves_a_floating_time_alone(machine_zone: Callable[[str], None]) -> None:
    for zone in ("Europe/Amsterdam", "America/New_York", "Asia/Tokyo"):
        machine_zone(zone)

        parsed = parse_event(_vevent("DTSTART:20240315T190000", "DTEND:20240315T213000"))

        assert parsed.date == date(2024, 3, 15), zone
        assert parsed.start_time == time(19, 0), zone
        assert parsed.end_time == time(21, 30), zone


def test_parse_event_leaves_an_all_day_date_alone(machine_zone: Callable[[str], None]) -> None:
    machine_zone("Asia/Tokyo")

    parsed = parse_event(_vevent("DTSTART;VALUE=DATE:20240315"))

    assert parsed.date == date(2024, 3, 15)
    assert parsed.start_time is None


def test_parse_event_converts_a_tzid_time_to_the_machine_zone(
    machine_zone: Callable[[str], None],
) -> None:
    machine_zone("Europe/Amsterdam")

    parsed = parse_event(
        _vevent(
            "DTSTART;TZID=America/New_York:20240315T190000",
            "DTEND;TZID=America/New_York:20240315T213000",
        )
    )

    # 19:00 in New York (UTC-4) is 23:00Z, which is 00:00 on the 16th in Amsterdam (UTC+1).
    assert parsed.date == date(2024, 3, 16)
    assert parsed.start_time == time(0, 0)
    assert parsed.end_time == time(2, 30)


# --- 2.1: SUMMARY/DTSTART/DTEND round-trip, all three time shapes ---


def test_parse_event_date_only_all_day() -> None:
    ical = build_vevent(
        uid="uid-1",
        title="Dune",
        entry_date=date(2026, 3, 15),
        start_time=None,
        end_time=None,
        venue=None,
    )

    parsed = parse_event(ical)

    assert parsed.uid == "uid-1"
    assert parsed.title == "Dune"
    assert parsed.date == date(2026, 3, 15)
    assert parsed.start_time is None
    assert parsed.end_time is None


def test_parse_event_start_only_no_end() -> None:
    ical = build_vevent(
        uid="uid-2",
        title="Dune",
        entry_date=date(2026, 3, 15),
        start_time=time(19, 0),
        end_time=None,
        venue=None,
    )

    parsed = parse_event(ical)

    assert parsed.date == date(2026, 3, 15)
    assert parsed.start_time == time(19, 0)
    assert parsed.end_time is None


def test_parse_event_start_and_end() -> None:
    ical = build_vevent(
        uid="uid-3",
        title="Dune",
        entry_date=date(2026, 3, 15),
        start_time=time(19, 0),
        end_time=time(21, 30),
        venue=None,
    )

    parsed = parse_event(ical)

    assert parsed.start_time == time(19, 0)
    assert parsed.end_time == time(21, 30)


# --- 2.2: LOCATION -> venue name resolution ---


def test_parse_event_strips_location_suffix_matching_x_city_and_x_country() -> None:
    ical = build_vevent(
        uid="uid-4",
        title="Dune",
        entry_date=date(2026, 1, 1),
        start_time=None,
        end_time=None,
        venue="Tuschinski, Amsterdam, Netherlands",
        extra_properties={"X-CITY": "Amsterdam", "X-COUNTRY": "Netherlands"},
    )

    parsed = parse_event(ical)

    assert parsed.venue_name == "Tuschinski"


def test_parse_event_strips_location_suffix_with_street_address_and_postal_code() -> None:
    # issue #283 extended LOCATION to "name, street, postal city, country"
    # when both a street address and postal code are known - the plain
    # ", city, country" suffix above never matches that shape (the postal
    # code sits between the comma and the city), so this needs its own
    # strip, not just a fallback to the short one.
    ical = build_vevent(
        uid="uid-4b",
        title="Dune",
        entry_date=date(2026, 1, 1),
        start_time=None,
        end_time=None,
        venue="De Munt, Vijzelstraat 15, 1017 HD Amsterdam, Netherlands",
        extra_properties={
            "X-CITY": "Amsterdam",
            "X-COUNTRY": "Netherlands",
            "X-STREET-ADDRESS": "Vijzelstraat 15",
            "X-POSTAL-CODE": "1017 HD",
        },
    )

    parsed = parse_event(ical)

    assert parsed.venue_name == "De Munt"


def test_parse_event_falls_back_to_the_short_suffix_with_no_street_address() -> None:
    # X-STREET-ADDRESS/X-POSTAL-CODE absent (a venue with only city/
    # country known, issue #217) - still strips the plain ", city,
    # country" suffix, same as before #283 ever existed.
    ical = build_vevent(
        uid="uid-4c",
        title="Dune",
        entry_date=date(2026, 1, 1),
        start_time=None,
        end_time=None,
        venue="Tuschinski, Amsterdam, Netherlands",
        extra_properties={"X-CITY": "Amsterdam", "X-COUNTRY": "Netherlands"},
    )

    parsed = parse_event(ical)

    assert parsed.venue_name == "Tuschinski"


def test_parse_event_uses_location_verbatim_when_it_does_not_match_x_city_country() -> None:
    ical = build_vevent(
        uid="uid-5",
        title="Dune",
        entry_date=date(2026, 1, 1),
        start_time=None,
        end_time=None,
        venue="Some Living Room",
        extra_properties={"X-CITY": "Amsterdam", "X-COUNTRY": "Netherlands"},
    )

    parsed = parse_event(ical)

    assert parsed.venue_name == "Some Living Room"


def test_parse_event_uses_location_verbatim_when_no_x_city_or_x_country() -> None:
    ical = build_vevent(
        uid="uid-6",
        title="Dune",
        entry_date=date(2026, 1, 1),
        start_time=None,
        end_time=None,
        venue="Grand Vista Cinema, Springfield, USA",
    )

    parsed = parse_event(ical)

    assert parsed.venue_name == "Grand Vista Cinema, Springfield, USA"


def test_parse_event_venue_name_none_when_no_location() -> None:
    ical = build_vevent(
        uid="uid-7",
        title="Dune",
        entry_date=date(2026, 1, 1),
        start_time=None,
        end_time=None,
        venue=None,
    )

    parsed = parse_event(ical)

    assert parsed.venue_name is None


def test_parse_event_resolves_a_known_alias_to_its_canonical_venue() -> None:
    # "Pathé Tuschinski" is a known alias of the canonical "Tuschinski" -
    # design.md's alias-resolution requirement, exercised here without
    # any X-CITY/X-COUNTRY suffix-stripping in play.
    ical = build_vevent(
        uid="uid-8",
        title="Dune",
        entry_date=date(2026, 1, 1),
        start_time=None,
        end_time=None,
        venue="Pathé Tuschinski",
    )

    parsed = parse_event(ical)

    assert parsed.venue_name == "Tuschinski"


# --- 2.3: X-* properties read directly, present-or-None ---


def test_parse_event_reads_structured_x_properties() -> None:
    ical = build_vevent(
        uid="uid-9",
        title="Dune",
        entry_date=date(2026, 1, 1),
        start_time=None,
        end_time=None,
        venue=None,
        extra_properties={
            "X-DIRECTOR": "Denis Villeneuve",
            "X-ACTORS": "Timothée Chalamet, Zendaya",
            "X-GENRE": "Action, Adventure, Drama",
            "X-YEAR": "2021",
            "X-POSTER-URL": "https://example.com/poster.jpg",
            "X-ROW": "5",
            "X-SEAT": "17",
        },
    )

    parsed = parse_event(ical)

    assert parsed.director == "Denis Villeneuve"
    assert parsed.actors == "Timothée Chalamet, Zendaya"
    assert parsed.genre == "Action, Adventure, Drama"
    assert parsed.release_year == 2021
    assert parsed.poster_url == "https://example.com/poster.jpg"
    assert parsed.row == "5"
    assert parsed.seat == "17"


def test_parse_event_missing_x_properties_map_to_none_not_an_error() -> None:
    ical = build_vevent(
        uid="uid-10",
        title="Dune",
        entry_date=date(2026, 1, 1),
        start_time=None,
        end_time=None,
        venue=None,
    )

    parsed = parse_event(ical)

    assert parsed.director is None
    assert parsed.actors is None
    assert parsed.genre is None
    assert parsed.release_year is None
    assert parsed.poster_url is None
    assert parsed.row is None
    assert parsed.seat is None


# --- 2.4: DESCRIPTION is never parsed for any structured field ---


def test_parse_event_never_reads_description() -> None:
    ical = build_vevent(
        uid="uid-11",
        title="Dune",
        entry_date=date(2026, 1, 1),
        start_time=None,
        end_time=None,
        venue=None,
        description="IMDb: 8.5/10\nRotten Tomatoes: 91%\nNotes: watched with friends",
    )

    parsed = parse_event(ical)

    # ParsedEvent has no field at all for ratings/notes/Letterboxd/chain -
    # this asserts the dataclass shape itself carries none of them.
    assert not hasattr(parsed, "imdb_rating")
    assert not hasattr(parsed, "notes")
    assert not hasattr(parsed, "letterboxd_url")
    assert not hasattr(parsed, "chain")


# --- 3.1: new-entry detection ---


@pytest.fixture
def store(tmp_path: Path) -> Iterator[Store]:
    s = Store(tmp_path / "movies.db")
    yield s
    s.close()


def test_detect_candidates_new_entry_for_an_unmatched_calendar_event(store: Store) -> None:
    ical = build_vevent(
        uid="web-uid-1",
        title="Arrival",
        entry_date=date(2026, 2, 1),
        start_time=None,
        end_time=None,
        venue=None,
    )

    candidates = detect_candidates(store, [ical])

    assert len(candidates) == 1
    (candidate,) = candidates
    assert isinstance(candidate, NewCandidate)
    assert candidate.parsed.uid == "web-uid-1"
    assert candidate.parsed.title == "Arrival"


def test_detect_candidates_no_candidate_when_uid_already_matches_an_entry(store: Store) -> None:
    medium = store.add_medium("cinema", is_physical_place=True)
    entry = store.create_entry(title="Dune", date=date(2026, 1, 1), medium_id=medium.id)
    entry = store.update_entry(entry.id, caldav_uid="matched-uid")
    ical = build_vevent(
        uid="matched-uid",
        title="Dune",
        entry_date=date(2026, 1, 1),
        start_time=None,
        end_time=None,
        venue=None,
    )

    candidates = detect_candidates(store, [ical])

    assert candidates == []


# --- 3.2: changed-entry detection ---


def test_detect_candidates_changed_entry_when_a_structured_field_differs(store: Store) -> None:
    medium = store.add_medium("cinema", is_physical_place=True)
    entry = store.create_entry(title="Dune", date=date(2026, 1, 1), medium_id=medium.id)
    entry = store.update_entry(entry.id, caldav_uid="uid-changed")
    ical = build_vevent(
        uid="uid-changed",
        title="Dune: Part Two",
        entry_date=date(2026, 1, 1),
        start_time=None,
        end_time=None,
        venue=None,
    )

    candidates = detect_candidates(store, [ical])

    assert len(candidates) == 1
    (candidate,) = candidates
    assert isinstance(candidate, ChangedCandidate)
    assert candidate.entry.id == entry.id
    assert FieldDiff(field="title", stored="Dune", calendar="Dune: Part Two") in candidate.diffs


def test_detect_candidates_description_only_difference_is_not_a_candidate(store: Store) -> None:
    medium = store.add_medium("cinema", is_physical_place=True)
    entry = store.create_entry(title="Dune", date=date(2026, 1, 1), medium_id=medium.id)
    entry = store.update_entry(entry.id, caldav_uid="uid-desc-only", imdb_rating="8.0/10")
    # DESCRIPTION on the calendar event carries a rating the store
    # doesn't have recorded the same way - every structured field still
    # matches, so this must not surface as a candidate at all.
    ical = build_vevent(
        uid="uid-desc-only",
        title="Dune",
        entry_date=date(2026, 1, 1),
        start_time=None,
        end_time=None,
        venue=None,
        description="IMDb: 9.9/10 (a totally different rating)",
    )

    candidates = detect_candidates(store, [ical])

    assert candidates == []


# --- 3.3: removed-entry detection ---


def test_detect_candidates_removed_when_entrys_uid_matches_no_event(store: Store) -> None:
    medium = store.add_medium("cinema", is_physical_place=True)
    entry = store.create_entry(title="Dune", date=date(2026, 1, 1), medium_id=medium.id)
    entry = store.update_entry(entry.id, caldav_uid="deleted-uid")

    candidates = detect_candidates(store, [])

    assert len(candidates) == 1
    (candidate,) = candidates
    assert isinstance(candidate, RemovedCandidate)
    assert candidate.entry.id == entry.id


def test_detect_candidates_never_synced_entry_is_not_a_removed_candidate(store: Store) -> None:
    medium = store.add_medium("cinema", is_physical_place=True)
    store.create_entry(title="Dune", date=date(2026, 1, 1), medium_id=medium.id)

    candidates = detect_candidates(store, [])

    assert candidates == []


# --- 3.4: missing X-* property phrased as "unknown", not a confirmed deletion ---


def test_detect_candidates_missing_x_property_diff_is_stored_value_to_none(store: Store) -> None:
    medium = store.add_medium("cinema", is_physical_place=True)
    entry = store.create_entry(title="Dune", date=date(2026, 1, 1), medium_id=medium.id)
    entry = store.update_entry(entry.id, caldav_uid="uid-row-seat", row="5", seat="17")
    # The event has no X-ROW/X-SEAT at all - could be a real removal, or
    # movie-planner-web#294's allow-list bug dropping it as a side
    # effect of an unrelated edit. Detection itself doesn't decide which;
    # it's the same diff shape either way (design.md).
    ical = build_vevent(
        uid="uid-row-seat",
        title="Dune",
        entry_date=date(2026, 1, 1),
        start_time=None,
        end_time=None,
        venue=None,
    )

    candidates = detect_candidates(store, [ical])

    assert len(candidates) == 1
    (candidate,) = candidates
    assert isinstance(candidate, ChangedCandidate)
    assert FieldDiff(field="row", stored="5", calendar=None) in candidate.diffs
    assert FieldDiff(field="seat", stored="17", calendar=None) in candidate.diffs


# --- _venue_name_for_entry: id lookup, not name/order coincidence ---


def test_venue_name_for_entry_looks_up_the_venue_matching_the_entrys_id(store: Store) -> None:
    # Two venues, alphabetically ordered "Some Other Venue" < "Tuschinski"
    # by store.list_venues()'s own ORDER BY name - entry.venue_id points
    # at the second one, so a query that matched on anything other than
    # an exact id (a flipped `==`, a dropped lookup entirely) would
    # either return the wrong venue's name or None, not "Tuschinski".
    store.add_venue("Some Other Venue")
    venue = store.add_venue("Tuschinski")
    medium = store.add_medium("cinema", is_physical_place=True)
    entry = store.create_entry(
        title="Dune", date=date(2026, 1, 1), medium_id=medium.id, venue_id=venue.id
    )

    assert _venue_name_for_entry(store, entry) == "Tuschinski"


def test_venue_name_for_entry_none_when_entry_has_no_venue(store: Store) -> None:
    medium = store.add_medium("cinema", is_physical_place=True)
    entry = store.create_entry(title="Dune", date=date(2026, 1, 1), medium_id=medium.id)

    assert _venue_name_for_entry(store, entry) is None


# --- _diff_entry: exact field-name label for every structured field ---


def test_diff_entry_reports_the_exact_field_name_for_every_structured_field() -> None:
    entry = Entry(
        id=1,
        title="Old Title",
        date=date(2026, 1, 1),
        medium_id=1,
        start_time=time(18, 0),
        end_time=time(20, 0),
        director="Old Director",
        actors="Old Actors",
        genre="Old Genre",
        release_year=2020,
        poster_url="https://old.example.com/poster.jpg",
    )
    parsed = ParsedEvent(
        uid="uid",
        title="New Title",
        date=date(2026, 1, 2),
        start_time=time(19, 0),
        end_time=time(21, 0),
        venue_name="New Venue",
        director="New Director",
        actors="New Actors",
        genre="New Genre",
        release_year=2021,
        poster_url="https://new.example.com/poster.jpg",
        row=None,
        seat=None,
    )

    diffs = _diff_entry(entry, parsed, "Old Venue")

    assert {d.field for d in diffs} == {
        "title",
        "date",
        "start_time",
        "end_time",
        "venue",
        "director",
        "actors",
        "genre",
        "release_year",
        "poster_url",
    }


# --- detect_candidates: the loop keeps going past a skipped/removed entry ---


def test_detect_candidates_continues_past_an_unsynced_entry_to_a_later_removed_one(
    store: Store,
) -> None:
    # An entry with no caldav_uid yet is skipped via `continue`, not
    # `break` - it must not stop the loop from reaching a later entry
    # that *is* synced and should surface as removed.
    medium = store.add_medium("cinema", is_physical_place=True)
    store.create_entry(title="Never Synced", date=date(2026, 1, 1), medium_id=medium.id)
    removed_entry = store.create_entry(title="Dune", date=date(2026, 1, 2), medium_id=medium.id)
    removed_entry = store.update_entry(removed_entry.id, caldav_uid="deleted-uid")

    candidates = detect_candidates(store, [])

    assert len(candidates) == 1
    (candidate,) = candidates
    assert isinstance(candidate, RemovedCandidate)
    assert candidate.entry.id == removed_entry.id


def test_detect_candidates_continues_past_a_removed_entry_to_a_later_changed_one(
    store: Store,
) -> None:
    # Appending a RemovedCandidate is followed by `continue`, not `break`
    # - a later entry in the same pass must still get its own diff.
    medium = store.add_medium("cinema", is_physical_place=True)
    removed_entry = store.create_entry(
        title="Removed Movie", date=date(2026, 1, 1), medium_id=medium.id
    )
    removed_entry = store.update_entry(removed_entry.id, caldav_uid="removed-uid")
    changed_entry = store.create_entry(title="Dune", date=date(2026, 1, 2), medium_id=medium.id)
    changed_entry = store.update_entry(changed_entry.id, caldav_uid="changed-uid")
    ical = build_vevent(
        uid="changed-uid",
        title="Dune: Part Two",
        entry_date=date(2026, 1, 2),
        start_time=None,
        end_time=None,
        venue=None,
    )

    candidates = detect_candidates(store, [ical])

    assert len(candidates) == 2
    by_entry_id = {c.entry.id: c for c in candidates}  # type: ignore[union-attr]
    assert isinstance(by_entry_id[removed_entry.id], RemovedCandidate)
    assert isinstance(by_entry_id[changed_entry.id], ChangedCandidate)


def test_detect_candidates_no_diff_when_the_stored_venue_matches_the_calendar_venue(
    store: Store,
) -> None:
    # Exercises the real store lookup detect_candidates makes for each
    # entry's venue name (not a stubbed-out None, not the wrong store) -
    # a matched venue must not itself produce a spurious venue diff.
    venue = store.add_venue("Tuschinski")
    medium = store.add_medium("cinema", is_physical_place=True)
    entry = store.create_entry(
        title="Dune", date=date(2026, 1, 1), medium_id=medium.id, venue_id=venue.id
    )
    entry = store.update_entry(entry.id, caldav_uid="uid-venue-match")
    ical = build_vevent(
        uid="uid-venue-match",
        title="Dune",
        entry_date=date(2026, 1, 1),
        start_time=None,
        end_time=None,
        venue="Tuschinski",
    )

    candidates = detect_candidates(store, [ical])

    assert candidates == []


def test_parsed_event_is_a_frozen_dataclass() -> None:
    # Cheap sanity check that the type used throughout this module can't
    # be mutated after construction, matching every other dataclass in
    # this codebase.
    parsed = ParsedEvent(
        uid="u",
        title="t",
        date=date(2026, 1, 1),
        start_time=None,
        end_time=None,
        venue_name=None,
        director=None,
        actors=None,
        genre=None,
        release_year=None,
        poster_url=None,
        row=None,
        seat=None,
    )
    with pytest.raises(AttributeError):
        parsed.title = "changed"  # type: ignore[misc]


def test_parse_event_unescapes_the_text_in_an_x_property() -> None:
    parsed = parse_event(
        _vevent(
            "DTSTART;VALUE=DATE:20270101",
            r"X-ACTORS:A\, B\; C\\D",
            r"X-ROOM-TYPE:Dolby Atmos\, Laser",
        )
    )

    assert parsed.actors == r"A, B; C\D"
    assert parsed.room_type == "Dolby Atmos, Laser"


def test_parse_event_keeps_an_x_value_written_without_escaping() -> None:
    parsed = parse_event(_vevent("DTSTART;VALUE=DATE:20270101", r"X-ACTORS:A, B; C\D"))

    assert parsed.actors == r"A, B; C\D"


@pytest.mark.parametrize("value", ["A, B; C", r"back\slash", r"a\,b", r"a\\nb", "two\nlines"])
def test_an_x_value_survives_a_push_and_a_pull(value: str) -> None:
    ical = build_vevent(
        uid="u1",
        title="Film",
        venue=None,
        entry_date=date(2027, 1, 1),
        start_time=None,
        end_time=None,
        extra_properties={"X-ACTORS": value},
    )

    assert parse_event(ical).actors == value


@pytest.mark.parametrize(
    ("plain", "escaped"),
    [("a;b", r"a\;b"), ("a,b", r"a\,b"), ("a\\b", r"a\\b"), ("a\r\nb", r"a\nb")],
)
def test_escape_text_writes_the_rfc_5545_form(plain: str, escaped: str) -> None:
    assert escape_text(plain) == escaped


def test_unescape_text_reads_a_capital_n_as_a_newline() -> None:
    assert unescape_text(r"a\Nb") == "a\nb"


def test_parse_event_does_not_unescape_a_title_a_second_time() -> None:
    ical = build_vevent(
        uid="u1",
        title=r"a\,b",
        venue=None,
        entry_date=date(2027, 1, 1),
        start_time=None,
        end_time=None,
    )

    assert parse_event(ical).title == r"a\,b"


def test_parse_event_does_not_unescape_a_venue_a_second_time() -> None:
    ical = build_vevent(
        uid="u1",
        title="Film",
        venue=r"a\,b",
        entry_date=date(2027, 1, 1),
        start_time=None,
        end_time=None,
    )

    assert parse_event(ical).venue_name == r"a\,b"


# --- the web app's own properties (#670) ---


def _web_entry(store: Store, **values: Any) -> Entry:
    medium = store.get_or_create_medium("cinema", is_physical_place=True)
    entry = store.create_entry(title="Dune", date=date(2026, 1, 1), medium_id=medium.id)
    return store.update_entry(entry.id, caldav_uid="uid-web", **values)


_SAVED_BY_WEB = {"X-LAST-MODIFIED-BY": "web"}


def _web_event(extra: dict[str, str], *, description: str | None = None) -> str:
    return build_vevent(
        uid="uid-web",
        title="Dune",
        entry_date=date(2026, 1, 1),
        start_time=None,
        end_time=None,
        venue=None,
        description=description,
        extra_properties=extra,
    )


def _diffs(store: Store, ical: str) -> dict[str, tuple[object, object]]:
    candidates = detect_candidates(store, [ical])
    return {
        d.field: (d.stored, d.calendar)
        for c in candidates
        if isinstance(c, ChangedCandidate)
        for d in c.diffs
    }


@pytest.mark.parametrize(
    ("name", "field"),
    [
        ("X-NOTES", "notes"),
        ("X-SYNOPSIS", "plot"),
        ("X-AWARDS", "awards"),
        ("X-RELEASED", "released"),
        ("X-RATING-IMDB", "imdb_rating"),
        ("X-RATING-ROTTEN-TOMATOES", "rotten_tomatoes_rating"),
        ("X-RATING-METACRITIC", "metacritic_rating"),
        ("X-LETTERBOXD-URL", "letterboxd_url"),
        ("X-LETTERBOXD-RATING", "letterboxd_rating"),
    ],
)
def test_a_value_the_web_app_changed_is_offered(store: Store, name: str, field: str) -> None:
    _web_entry(store, **{field: "old"})

    assert _diffs(store, _web_event(_SAVED_BY_WEB | {name: "new, value"})) == {
        field: ("old", "new, value")
    }


def test_a_value_cleared_in_the_web_app_is_offered_as_a_clear(store: Store) -> None:
    _web_entry(store, notes="loved it")

    ical = _web_event({"X-LAST-MODIFIED-BY": "web"})

    assert _diffs(store, ical) == {"notes": ("loved it", None)}


@pytest.mark.parametrize(
    ("extra", "description"),
    [
        ({}, None),
        ({"X-LAST-MODIFIED-BY": "web"}, "Notes: loved it"),
        ({"X-LAST-MODIFIED-BY": "cli"}, None),
    ],
)
def test_a_missing_value_is_no_clear_unless_the_web_app_saved_the_event(
    store: Store, extra: dict[str, str], description: str | None
) -> None:
    _web_entry(store, notes="loved it")

    assert _diffs(store, _web_event(extra, description=description)) == {}


@pytest.mark.parametrize(
    ("extra", "description"),
    [
        ({"X-LAST-MODIFIED-BY": "cli"}, "Notes: newer"),
        ({"X-LAST-MODIFIED-BY": "web"}, "Notes: newer"),
        ({"X-LAST-MODIFIED-BY": "cli"}, None),
        ({}, None),
    ],
)
def test_a_web_copy_left_behind_by_a_later_push_is_not_offered(
    store: Store, extra: dict[str, str], description: str | None
) -> None:
    _web_entry(store, notes="newer")

    ical = _web_event(extra | {"X-NOTES": "old"}, description=description)

    assert _diffs(store, ical) == {}


@pytest.mark.parametrize(
    ("stored", "copied"),
    [
        ("loved it\nsat too close", "loved it"),
        ("loved it \nsat too close", "loved it"),
        ("  loved it  ", "loved it"),
        ("\nsat too close", None),
    ],
)
def test_what_the_web_app_could_copy_of_a_value_is_not_offered(
    store: Store, stored: str, copied: str | None
) -> None:
    _web_entry(store, notes=stored)
    extra = _SAVED_BY_WEB | ({"X-NOTES": copied} if copied else {})

    assert _diffs(store, _web_event(extra)) == {}


def test_an_empty_web_value_is_a_clear(store: Store) -> None:
    _web_entry(store, notes="loved it")

    assert _diffs(store, _web_event(_SAVED_BY_WEB | {"X-NOTES": ""})) == {
        "notes": ("loved it", None)
    }


def test_the_first_of_a_repeated_web_property_is_read(store: Store) -> None:
    _web_entry(store, notes="old")
    ical = _web_event(_SAVED_BY_WEB | {"X-NOTES": "first"}).replace(
        "END:VEVENT", "X-NOTES:second\r\nEND:VEVENT"
    )

    assert _diffs(store, ical) == {"notes": ("old", "first")}


def test_a_letterboxd_rating_without_a_url_is_not_offered_as_a_clear(store: Store) -> None:
    _web_entry(store, letterboxd_rating="4")

    assert _diffs(store, _web_event({"X-LAST-MODIFIED-BY": "web"})) == {}


@pytest.mark.parametrize("stored", ["a\r\nb", "a\rb"])
def test_line_endings_alone_are_not_a_web_change(store: Store, stored: str) -> None:
    _web_entry(store, notes=stored)

    assert _diffs(store, _web_event(_SAVED_BY_WEB | {"X-NOTES": "a\nb"})) == {}


# --- #698: an event with a new UID is still the same viewing ---


def _event(uid: str, title: str = "Dune", on: date = date(2026, 1, 1)) -> str:
    return build_vevent(
        uid=uid, title=title, entry_date=on, start_time=None, end_time=None, venue=None
    )


def _logged(store: Store, uid: str | None, title: str = "Dune") -> Entry:
    medium = store.get_or_create_medium("cinema", is_physical_place=True)
    entry = store.create_entry(title=title, date=date(2026, 1, 1), medium_id=medium.id)
    return store.update_entry(entry.id, caldav_uid=uid)


@pytest.mark.parametrize("old_uid", ["old-uid", None], ids=["stale-uid", "never-synced"])
def test_detect_candidates_links_an_entry_to_the_event_with_its_date_and_title(
    store: Store, old_uid: str | None
) -> None:
    entry = _logged(store, old_uid)

    (candidate,) = detect_candidates(store, [_event("new-uid")])

    assert isinstance(candidate, LinkCandidate)
    assert candidate.entry.id == entry.id
    assert candidate.uid == "new-uid"


def test_detect_candidates_never_links_an_entry_already_on_the_calendar(store: Store) -> None:
    _logged(store, "owned")

    (candidate,) = detect_candidates(store, [_event("owned"), _event("second")])

    assert isinstance(candidate, NewCandidate)
    assert candidate.parsed.uid == "second"


@pytest.mark.parametrize(
    "event",
    [_event("new-uid", title="Arrival"), _event("new-uid", on=date(2026, 1, 2))],
    ids=["other-title", "other-date"],
)
def test_detect_candidates_links_nothing_when_date_or_title_differs(
    store: Store, event: str
) -> None:
    _logged(store, "old-uid")

    candidates = detect_candidates(store, [event])

    assert [type(c) for c in candidates] == [NewCandidate, RemovedCandidate]


def test_detect_candidates_links_nothing_when_two_events_share_date_and_title(
    store: Store,
) -> None:
    _logged(store, "old-uid")

    candidates = detect_candidates(store, [_event("one"), _event("two")])

    assert [type(c) for c in candidates] == [NewCandidate, NewCandidate, RemovedCandidate]


def test_detect_candidates_links_nothing_when_two_entries_share_date_and_title(
    store: Store,
) -> None:
    _logged(store, "old-one")
    _logged(store, "old-two")

    candidates = detect_candidates(store, [_event("new-uid")])

    assert [type(c) for c in candidates] == [NewCandidate, RemovedCandidate, RemovedCandidate]


def test_detect_candidates_never_links_an_event_another_entry_owns(store: Store) -> None:
    _logged(store, "owned")
    _logged(store, "stale")

    (candidate,) = detect_candidates(store, [_event("owned")])

    assert isinstance(candidate, RemovedCandidate)
    assert candidate.entry.caldav_uid == "stale"


def test_detect_candidates_links_each_title_on_its_own(store: Store) -> None:
    _logged(store, "old-dune")
    _logged(store, "old-arrival", title="Arrival")

    candidates = detect_candidates(
        store, [_event("new-arrival", title="Arrival"), _event("new-dune")]
    )

    assert [(c.entry.title, c.uid) for c in candidates if isinstance(c, LinkCandidate)] == [
        ("Dune", "new-dune"),
        ("Arrival", "new-arrival"),
    ]


# --- #699: pull reads every detail the CLI writes ---

_DETAILS: dict[str, Any] = {
    "rated": "PG-13",
    "runtime": "155 min",
    "language": "English, French",
    "country": "United States",
    "metascore": "74",
    "imdb_votes": "900,000",
    "dvd": "26 Oct 2021",
    "box_office": "$108,000,000",
    "production": "Legendary",
    "website": "https://example.com/dune",
    "trailer_url": "https://example.com/trailer",
    "collection": "Dune Collection",
    "certification": "12",
    "keywords": "desert, spice",
    "budget": 165000000,
    "popularity": 61.5,
}


def test_parse_event_reads_back_every_detail_a_push_writes(store: Store) -> None:
    entry = replace(_logged(store, "uid"), **_DETAILS)
    ical = build_vevent(
        uid="uid",
        title=entry.title,
        entry_date=entry.date,
        start_time=None,
        end_time=None,
        venue=None,
        extra_properties=_set_only(_extra_values(entry)),
    )

    assert parse_event(ical).details == _DETAILS


def test_detect_candidates_offers_each_detail_that_differs(store: Store) -> None:
    _logged(store, "uid")
    ical = build_vevent(
        uid="uid",
        title="Dune",
        entry_date=date(2026, 1, 1),
        start_time=None,
        end_time=None,
        venue=None,
        extra_properties={"X-RATED": "PG-13", "X-BUDGET": "5"},
    )

    (candidate,) = detect_candidates(store, [ical])

    assert isinstance(candidate, ChangedCandidate)
    assert candidate.diffs == [
        FieldDiff("rated", None, "PG-13"),
        FieldDiff("budget", None, 5),
    ]


@pytest.mark.parametrize(
    ("prop", "name", "value"),
    [
        ("X-BUDGET", "budget", "165000000.0"),
        ("X-BUDGET", "budget", "165\\,000"),
        ("X-BUDGET", "budget", " "),
        ("X-BUDGET", "budget", "99999999999999999999"),
        ("X-POPULARITY", "popularity", "n/a"),
        ("X-POPULARITY", "popularity", "nan"),
        ("X-POPULARITY", "popularity", "inf"),
    ],
)
def test_parse_event_leaves_out_a_number_it_cant_read(prop: str, name: str, value: str) -> None:
    ical_text = _event("uid", "Dune", date(2026, 1, 1)).replace(
        "END:VEVENT", f"{prop}:{value}\r\nX-RATED:PG\r\nEND:VEVENT"
    )

    details = parse_event(ical_text).details

    # Absent, not None: nothing is offered in place of the stored number.
    assert name not in details
    assert details["rated"] == "PG"
