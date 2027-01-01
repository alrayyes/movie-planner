"""The room type of a viewing (IMAX, Dolby Cinema, 4DX): stored, pushed as
X-ROOM-TYPE, pulled back, exported and imported.
"""

from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest
from fakes import FakeCalendar

from movie_planner.calendar_pull import ChangedCandidate, FieldDiff, detect_candidates, parse_event
from movie_planner.calendar_sync import CalendarClient, CalendarSync
from movie_planner.display import format_entry
from movie_planner.export import entry_to_export_row
from movie_planner.importers import parse_json_text, run_import
from movie_planner.store import Entry, Store


@pytest.fixture
def store(tmp_path: Path) -> Iterator[Store]:
    store = Store(tmp_path / "movies.db")
    yield store
    store.close()


def _entry(store: Store, room_type: str | None) -> Entry:
    medium = store.add_medium("cinema", is_physical_place=True)
    entry = store.create_entry(title="Dune", date=date(2026, 1, 1), medium_id=medium.id)
    return store.update_entry(entry.id, room_type=room_type)


def _pushed_ical(store: Store, entry: Entry) -> str:
    calendar = FakeCalendar()
    synced = CalendarSync(store, CalendarClient(calendar)).push_new(entry, venue=None)
    assert synced.caldav_uid is not None
    return calendar.events_by_uid[synced.caldav_uid].data


def test_room_type_is_stored(store: Store) -> None:
    entry = _entry(store, "IMAX")

    assert store.get_entry(entry.id).room_type == "IMAX"


def test_push_writes_room_type_as_an_x_property(store: Store) -> None:
    ical = _pushed_ical(store, _entry(store, "Dolby Cinema"))

    assert "X-ROOM-TYPE:Dolby Cinema" in ical
    assert parse_event(ical).room_type == "Dolby Cinema"


def test_push_omits_room_type_when_unknown(store: Store) -> None:
    ical = _pushed_ical(store, _entry(store, None))

    assert "X-ROOM-TYPE" not in ical
    assert parse_event(ical).room_type is None


def test_pull_reports_a_room_type_set_on_the_calendar(store: Store) -> None:
    ical = _pushed_ical(store, _entry(store, "4DX"))
    (entry,) = store.list_entries()
    store.update_entry(entry.id, room_type=None)

    (candidate,) = detect_candidates(store, [ical])

    assert isinstance(candidate, ChangedCandidate)
    assert candidate.diffs == [FieldDiff(field="room_type", stored=None, calendar="4DX")]


def test_show_names_the_room_type(store: Store) -> None:
    text = format_entry(_entry(store, "IMAX"), medium_name="cinema", venue=None)

    assert "  Room: IMAX" in text.splitlines()


def test_room_type_survives_export_then_import(store: Store, tmp_path: Path) -> None:
    row = entry_to_export_row(_entry(store, "IMAX"), medium_name="cinema", venue=None)
    assert row["room_type"] == "IMAX"

    other = Store(tmp_path / "other.db")
    run_import(
        other,
        parse_json_text(
            f'[{{"title": "Dune", "date": "2026-01-01", '
            f'"medium": "cinema", "room_type": "{row["room_type"]}"}}]'
        ),
    )

    (imported,) = other.list_entries()
    assert imported.room_type == "IMAX"
    other.close()
