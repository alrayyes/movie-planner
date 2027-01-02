import json
from collections.abc import Callable
from dataclasses import replace
from datetime import date, time
from pathlib import Path

import httpx
import icalendar
import pytest
from fakes import FakeCalendar, FakeEvent
from fixtures import PATHE_BOOKING_REF, PATHE_EMAIL_PLAIN
from typer.testing import CliRunner, Result

from movie_planner import cli as cli_module
from movie_planner import config as config_module
from movie_planner.calendar_sync import CalendarClient, build_vevent
from movie_planner.cli import app
from movie_planner.omdb import MovieRatings, OmdbClient, OmdbRefusedError
from movie_planner.store import Entry, Store
from movie_planner.tmdb import TmdbClient, TmdbMovieDetails
from movie_planner.user_agent import USER_AGENT_HEADER

runner = CliRunner()


def test_help() -> None:
    result = runner.invoke(app, ["--help"])

    assert result.exit_code == 0
    assert "movie-planner" in result.stdout


@pytest.mark.parametrize(
    "args", [["log", "--help"], ["locations", "media", "--help"], ["sync", "retry", "--help"]]
)
def test_subcommand_help_does_not_require_a_config_file(
    args: list[str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """`--config` isn't passed, so this only works if `--help` short-circuits
    before the app callback tries to load a (nonexistent) config file.
    """
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))

    result = runner.invoke(app, args)

    assert result.exit_code == 0, result.output


@pytest.fixture
def config_path(tmp_path: Path) -> Path:
    db_path = tmp_path / "movies.db"
    path = tmp_path / "config.toml"
    path.write_text(
        f"""
        [caldav]
        url = "https://baikal.example.com/calendars/movies/"
        username = "moviewatcher"
        password = "secret"

        [omdb]
        api_key = "test-key"

        [storage]
        db_path = "{db_path}"
        """
    )
    return path


@pytest.fixture
def config_path_with_tmdb(tmp_path: Path) -> Path:
    db_path = tmp_path / "movies.db"
    path = tmp_path / "config.toml"
    path.write_text(
        f"""
        [caldav]
        url = "https://baikal.example.com/calendars/movies/"
        username = "moviewatcher"
        password = "secret"

        [omdb]
        api_key = "test-key"

        [tmdb]
        api_key = "test-tmdb-key"

        [storage]
        db_path = "{db_path}"
        """
    )
    return path


@pytest.fixture
def calendar(monkeypatch: pytest.MonkeyPatch) -> FakeCalendar:
    fake = FakeCalendar()
    monkeypatch.setattr(
        CalendarClient, "connect", classmethod(lambda cls, **kw: CalendarClient(fake))
    )
    return fake


@pytest.fixture
def no_omdb_match(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", lambda self, **kw: None)


@pytest.fixture
def omdb_match(monkeypatch: pytest.MonkeyPatch) -> None:
    # Includes a poster, same as a real OMDb match would - a fixture
    # missing one made a fully-enriched entry look incomplete to
    # needs_omdb_fetch, breaking any test that logs via this fixture
    # then asserts a later refresh doesn't re-fetch it.
    ratings = MovieRatings(
        imdb="8.5/10",
        rotten_tomatoes="91%",
        metacritic="80",
        poster="https://m.media-amazon.com/images/dune-poster.jpg",
        director="Denis Villeneuve",
        actors="Timothée Chalamet, Rebecca Ferguson, Zendaya",
        genre="Action, Adventure, Drama",
        release_year=2021,
    )
    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", lambda self, **kw: ratings)


@pytest.fixture
def omdb_match_with_imdb_id(monkeypatch: pytest.MonkeyPatch) -> None:
    # A match that also carries imdb_id (real OMDb matches always do) -
    # this is what builds entry.imdb_url, which trailer lookup then reads
    # the imdb_id back out of (movie-planner#236).
    ratings = MovieRatings(
        imdb="8.5/10",
        rotten_tomatoes="91%",
        metacritic="80",
        imdb_id="tt1160419",
        poster="https://m.media-amazon.com/images/dune-poster.jpg",
        director="Denis Villeneuve",
        actors="Timothée Chalamet, Rebecca Ferguson, Zendaya",
        genre="Action, Adventure, Drama",
        release_year=2021,
    )
    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", lambda self, **kw: ratings)


def _store(config_path: Path) -> Store:
    import tomllib

    with config_path.open("rb") as f:
        data = tomllib.load(f)
    return Store(Path(data["storage"]["db_path"]))


# --- log: tasks 3.3, 7.1 ---


# --- bug-report: issue #256 ---


def test_bug_report_prints_to_stdout_with_no_secrets(
    tmp_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    db_path = tmp_path / "movies.db"
    distinctive_config_path = tmp_path / "config.toml"
    distinctive_config_path.write_text(
        f"""
        [caldav]
        url = "https://baikal.example.com/calendars/movies/"
        username = "distinctive-username"
        password = "distinctive-password"

        [omdb]
        api_key = "distinctive-omdb-key"

        [storage]
        db_path = "{db_path}"
        """
    )
    runner.invoke(
        app,
        [
            "--config",
            str(distinctive_config_path),
            "log",
            "--title",
            "A Personal Movie Title",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
            "--venue",
            "A Very Specific Local Cinema",
        ],
    )

    result = runner.invoke(app, ["--config", str(distinctive_config_path), "bug-report"])

    assert result.exit_code == 0, result.output
    assert "distinctive-password" not in result.stdout
    assert "distinctive-username" not in result.stdout
    assert "distinctive-omdb-key" not in result.stdout
    assert "A Personal Movie Title" not in result.stdout
    assert "A Very Specific Local Cinema" not in result.stdout
    assert "entries: 1" in result.stdout


def test_bug_report_writes_to_file_with_output_flag(
    config_path: Path, calendar: FakeCalendar
) -> None:
    output_path = config_path.parent / "report.txt"

    result = runner.invoke(
        app, ["--config", str(config_path), "bug-report", "--output", str(output_path)]
    )

    assert result.exit_code == 0, result.output
    assert output_path.is_file()
    assert "entries: 0" in output_path.read_text()


def test_log_creates_entry_and_syncs_to_calendar(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
            "--venue",
            "Grand Vista Cinema",
        ],
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.title == "Dune"
    assert entry.caldav_uid is not None
    assert entry.caldav_uid in calendar.events_by_uid
    store.close()


def test_log_pushes_a_known_venues_chain_and_location(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    # GSC Gurney Plaza Penang, not Tuschinski: every Pathé Amsterdam
    # venue now has a verified street address and postal code (issue
    # #283), so its LOCATION is the fuller shape - GSC has a verified
    # street address but no postal code, so it still exercises the
    # plain "venue, city, country" shape this test is actually about.
    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
            "--venue",
            "Gsc Gurney Plaza Penang",
        ],
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.caldav_uid is not None
    ical_text = calendar.events_by_uid[entry.caldav_uid].data
    assert "LOCATION:Gsc Gurney Plaza Penang\\, Penang\\, Malaysia" in ical_text
    assert "Chain: GSC" in ical_text
    assert "X-CITY:Penang" in ical_text
    assert "X-COUNTRY:Malaysia" in ical_text
    store.close()


def test_log_pushes_a_known_venues_geo_coordinates(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
            "--venue",
            "Tuschinski",
        ],
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.caldav_uid is not None
    ical_text = calendar.events_by_uid[entry.caldav_uid].data
    assert "GEO:52.3665062;4.8947073" in ical_text
    store.close()


def test_log_venue_with_no_known_coordinates_omits_geo(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
            "--venue",
            "Grand Vista Cinema",
        ],
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.caldav_uid is not None
    ical_text = calendar.events_by_uid[entry.caldav_uid].data
    assert "GEO:" not in ical_text
    store.close()


# --- venue street address: issue #283 ---


@pytest.fixture
def known_street_address(monkeypatch: pytest.MonkeyPatch) -> None:
    from movie_planner.venue_locations import KNOWN_VENUE_LOCATIONS, VenueLocation

    monkeypatch.setitem(
        KNOWN_VENUE_LOCATIONS,
        "Tuschinski",
        VenueLocation(
            chain="Pathé",
            city="Amsterdam",
            country="Netherlands",
            coordinates=(52.3665062, 4.8947073),
            street_address="Reguliersbreestraat 26-34",
            postal_code="1017 CN",
            canonical_name="Tuschinski",
        ),
    )


def test_log_pushes_a_known_venues_full_street_address(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None, known_street_address: None
) -> None:
    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
            "--venue",
            "Tuschinski",
        ],
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.caldav_uid is not None
    ical_text = calendar.events_by_uid[entry.caldav_uid].data
    # Parsed rather than a raw substring check: LOCATION is long enough
    # here to get RFC 5545 line-folded.
    cal = icalendar.Calendar.from_ical(ical_text)
    (event,) = [c for c in cal.subcomponents if c.name == "VEVENT"]
    assert (
        str(event["location"])
        == "Tuschinski, Reguliersbreestraat 26-34, 1017 CN Amsterdam, Netherlands"
    )
    assert "X-STREET-ADDRESS:Reguliersbreestraat 26-34" in ical_text
    assert "X-POSTAL-CODE:1017 CN" in ical_text
    store.close()


def test_log_pushes_a_known_venue_with_no_street_address_unchanged(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Every real venue in the table now has verified street-level data
    # (issue #283), so a venue with city/country but genuinely no
    # street address has to be synthesized here.
    from movie_planner.venue_locations import KNOWN_VENUE_LOCATIONS, VenueLocation

    monkeypatch.setitem(
        KNOWN_VENUE_LOCATIONS,
        "Grand Vista Cinema",
        VenueLocation(
            chain=None,
            city="Amsterdam",
            country="Netherlands",
            canonical_name="Grand Vista Cinema",
        ),
    )

    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
            "--venue",
            "Grand Vista Cinema",
        ],
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.caldav_uid is not None
    ical_text = calendar.events_by_uid[entry.caldav_uid].data
    assert "LOCATION:Grand Vista Cinema\\, Amsterdam\\, Netherlands" in ical_text
    assert "X-STREET-ADDRESS" not in ical_text
    assert "X-POSTAL-CODE" not in ical_text
    store.close()


def test_log_pushes_a_venue_with_only_street_address_known(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    from movie_planner.venue_locations import KNOWN_VENUE_LOCATIONS, VenueLocation

    monkeypatch.setitem(
        KNOWN_VENUE_LOCATIONS,
        "Tuschinski",
        VenueLocation(
            chain="Pathé",
            city="Amsterdam",
            country="Netherlands",
            coordinates=(52.3665062, 4.8947073),
            street_address="Reguliersbreestraat 26-34",
            postal_code=None,
            canonical_name="Tuschinski",
        ),
    )

    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
            "--venue",
            "Tuschinski",
        ],
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.caldav_uid is not None
    ical_text = calendar.events_by_uid[entry.caldav_uid].data
    # LOCATION stays the shorter shape - a street with no postal code is
    # a worse geocoding hint than the plain "venue, city, country".
    assert "LOCATION:Tuschinski\\, Amsterdam\\, Netherlands" in ical_text
    assert "X-STREET-ADDRESS:Reguliersbreestraat 26-34" in ical_text
    assert "X-POSTAL-CODE" not in ical_text
    store.close()


def test_venue_location_with_city_but_no_country_uses_the_plain_name() -> None:
    # Both city AND country are required for the extended LOCATION shape -
    # a venue with only one known is treated the same as neither known.
    from movie_planner.cli import _venue_location
    from movie_planner.store import Venue

    venue = Venue(id=1, name="Mystery Cinema", city="Paris", country=None)

    assert _venue_location(venue) == "Mystery Cinema"


def test_venue_geo_requires_both_coordinates() -> None:
    from movie_planner.cli import _venue_geo
    from movie_planner.store import Venue

    venue = Venue(id=1, name="Mystery Cinema", latitude=48.85, longitude=None)

    assert _venue_geo(venue) is None


def test_venue_for_entry_returns_none_when_the_venue_id_has_no_match(
    config_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # An entry can carry a venue_id with no matching row (e.g. store data
    # from before a venue was merged/removed out from under it) - next()'s
    # own default handles that, rather than blowing up with StopIteration.
    from movie_planner.cli import _venue_for_entry
    from movie_planner.store import Entry

    store = _store(config_path)
    monkeypatch.setattr(store, "list_venues", lambda: [])
    entry = Entry(id=1, title="Dune", date=date(2026, 1, 1), medium_id=1, venue_id=999)

    assert _venue_for_entry(store, entry) is None
    store.close()


def test_log_venue_not_required_for_non_physical_medium(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Paper Constellations",
            "--date",
            "2026-01-01",
            "--medium",
            "netflix",
        ],
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.venue_id is None
    store.close()


def test_log_duplicate_without_force_is_rejected_non_interactively(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    common = [
        "--config",
        str(config_path),
        "log",
        "--title",
        "Solstice Run",
        "--date",
        "2026-01-01",
        "--medium",
        "cinema",
    ]
    first = runner.invoke(app, common)
    assert first.exit_code == 0, first.output

    second = runner.invoke(app, common)

    assert second.exit_code != 0
    assert "duplicate" in second.output.lower()
    store = _store(config_path)
    assert len(store.list_entries()) == 1
    store.close()


def test_log_overlapping_screening_without_force_is_rejected_regardless_of_title(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    first = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Solstice Run",
            "--date",
            "2026-01-01",
            "--start-time",
            "19:00",
            "--end-time",
            "21:00",
            "--medium",
            "cinema",
        ],
    )
    assert first.exit_code == 0, first.output

    second = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "A Completely Different Film",
            "--date",
            "2026-01-01",
            "--start-time",
            "19:30",
            "--end-time",
            "21:30",
            "--medium",
            "cinema",
        ],
    )

    assert second.exit_code != 0
    assert "duplicate" in second.output.lower()
    store = _store(config_path)
    assert len(store.list_entries()) == 1
    store.close()


def test_log_duplicate_with_force_is_persisted(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    common = [
        "--config",
        str(config_path),
        "log",
        "--title",
        "Solstice Run",
        "--date",
        "2026-01-01",
        "--medium",
        "cinema",
    ]
    first = runner.invoke(app, common)
    assert first.exit_code == 0, first.output

    second = runner.invoke(app, [*common, "--force"])

    assert second.exit_code == 0, second.output
    store = _store(config_path)
    assert len(store.list_entries()) == 2
    store.close()


def test_log_fetches_omdb_ratings(
    config_path: Path, calendar: FakeCalendar, omdb_match: None
) -> None:
    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.imdb_rating == "8.5/10"
    store.close()


def test_log_with_imdb_id_passes_it_to_the_omdb_lookup(
    config_path: Path, calendar: FakeCalendar, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured: dict[str, object] = {}

    def lookup(self: OmdbClient, **kw: object) -> MovieRatings | None:
        captured.update(kw)
        return None

    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", lookup)

    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
            "--imdb-id",
            "tt1160419",
        ],
    )

    assert result.exit_code == 0, result.output
    assert captured["imdb_id"] == "tt1160419"


def test_log_shows_the_exact_omdb_fetch_failure_message(
    config_path: Path, calendar: FakeCalendar, monkeypatch: pytest.MonkeyPatch
) -> None:
    def failing_lookup(self: OmdbClient, **kw: object) -> MovieRatings:
        raise RuntimeError("omdb is down")

    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", failing_lookup)

    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )

    assert result.exit_code == 0, result.output
    assert "Warning: could not fetch ratings: omdb is down" in result.output


def test_log_no_omdb_match_shows_the_exact_message(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )

    assert result.exit_code == 0, result.output
    assert "No OMDb match found for 'Dune'." in result.output


def test_log_shows_the_exact_tmdb_fetch_failure_message(
    config_path_with_tmdb: Path, calendar: FakeCalendar, monkeypatch: pytest.MonkeyPatch
) -> None:
    ratings = MovieRatings(
        imdb="8.5/10", rotten_tomatoes=None, metacritic=None, imdb_id="tt1160419"
    )
    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", lambda self, **kw: ratings)

    def failing_lookup(self: TmdbClient, **kw: object) -> None:
        raise RuntimeError("tmdb is down")

    monkeypatch.setattr("movie_planner.cli.TmdbClient.lookup_movie_details", failing_lookup)

    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path_with_tmdb),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )

    assert result.exit_code == 0, result.output
    assert "Warning: could not fetch TMDb details: tmdb is down" in result.output


def test_log_sync_failure_still_persists_the_entry(config_path: Path, no_omdb_match: None) -> None:
    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )

    assert result.exit_code == 0, result.output
    assert "calendar" in result.output.lower()
    store = _store(config_path)
    (entry,) = store.list_entries()
    # The failed push still records the UID it attempted (issue #246) -
    # a caught create failure can't be told apart from "it actually
    # reached the server", so this entry self-heals via push_update on
    # a later retry instead of push_new blindly creating a second event.
    assert entry.caldav_uid is not None
    store.close()


def test_log_stores_notes(config_path: Path, calendar: FakeCalendar, no_omdb_match: None) -> None:
    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
            "--notes",
            "Enjoyed the soundtrack",
        ],
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.notes == "Enjoyed the soundtrack"
    store.close()


def test_update_sets_notes(config_path: Path, calendar: FakeCalendar, no_omdb_match: None) -> None:
    runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )

    result = runner.invoke(
        app, ["--config", str(config_path), "update", "1", "--notes", "Went with a friend"]
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.notes == "Went with a friend"
    store.close()


@pytest.mark.parametrize(("value", "expected"), [("4DX", "4DX"), ("", None)])
def test_update_sets_and_clears_the_room_type(
    config_path: Path,
    calendar: FakeCalendar,
    no_omdb_match: None,
    value: str,
    expected: str | None,
) -> None:
    logged = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
            "--room-type",
            "IMAX",
        ],
    )
    assert logged.exit_code == 0, logged.output

    result = runner.invoke(app, ["--config", str(config_path), "update", "1", "--room-type", value])

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.room_type == expected
    store.close()


# --- list ---


def test_list_shows_logged_entries(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
            "--venue",
            "Grand Vista Cinema",
        ],
    )

    result = runner.invoke(app, ["--config", str(config_path), "list"])

    assert result.exit_code == 0, result.output
    assert "Dune" in result.output
    assert "cinema" in result.output
    assert "Grand Vista Cinema" in result.output


def test_list_shows_release_year_when_known(
    config_path: Path, calendar: FakeCalendar, omdb_match: None
) -> None:
    runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )

    result = runner.invoke(app, ["--config", str(config_path), "list"])

    assert result.exit_code == 0, result.output
    assert "(2021)" in result.output


def test_list_filtered_by_chain(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    _log(config_path, "Dune", "2026-01-01", venue="Tuschinski")
    _log(config_path, "Solstice Run", "2026-01-02", venue="Eye")

    result = runner.invoke(app, ["--config", str(config_path), "list", "--chain", "Pathé"])

    assert result.exit_code == 0, result.output
    assert "Dune" in result.output
    assert "Solstice Run" not in result.output


def test_list_limit_shows_only_the_most_recent_n(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    _log(config_path, "Dune", "2026-01-01")
    _log(config_path, "Arrival", "2026-01-02")
    _log(config_path, "Solstice Run", "2026-01-03")

    result = runner.invoke(app, ["--config", str(config_path), "list", "--limit", "2"])

    assert result.exit_code == 0, result.output
    assert "Dune" not in result.output
    assert "Arrival" in result.output
    assert "Solstice Run" in result.output


def test_list_limit_combines_with_an_existing_filter(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    _log(config_path, "Dune", "2026-01-01", venue="Tuschinski")
    _log(config_path, "Arrival", "2026-01-02", venue="Tuschinski")
    _log(config_path, "Solstice Run", "2026-01-03", venue="Eye")

    result = runner.invoke(
        app, ["--config", str(config_path), "list", "--chain", "Pathé", "--limit", "1"]
    )

    assert result.exit_code == 0, result.output
    assert "Dune" not in result.output
    assert "Arrival" in result.output
    assert "Solstice Run" not in result.output


def test_list_no_limit_keeps_full_output(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    _log(config_path, "Dune", "2026-01-01")
    _log(config_path, "Arrival", "2026-01-02")

    result = runner.invoke(app, ["--config", str(config_path), "list"])

    assert result.exit_code == 0, result.output
    assert "Dune" in result.output
    assert "Arrival" in result.output


def test_list_limit_zero_or_negative_is_rejected(config_path: Path) -> None:
    result = runner.invoke(app, ["--config", str(config_path), "list", "--limit", "0"])

    assert result.exit_code != 0


def test_list_omdb_no_match_shows_only_entries_with_no_match(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    _log(config_path, "Not A Real Movie", "2026-01-01")

    result = runner.invoke(app, ["--config", str(config_path), "list", "--omdb-no-match"])

    assert result.exit_code == 0, result.output
    assert "Not A Real Movie" in result.output


def test_list_omdb_no_match_excludes_a_matched_entry(
    config_path: Path, calendar: FakeCalendar, omdb_match: None
) -> None:
    _log(config_path, "Dune", "2026-01-01")

    result = runner.invoke(app, ["--config", str(config_path), "list", "--omdb-no-match"])

    assert result.exit_code == 0, result.output
    assert "No entries." in result.output


def test_list_without_the_flag_shows_everything_regardless_of_match_state(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    _log(config_path, "Not A Real Movie", "2026-01-01")

    result = runner.invoke(app, ["--config", str(config_path), "list"])

    assert result.exit_code == 0, result.output
    assert "Not A Real Movie" in result.output


def test_list_filtered_by_city_with_no_matching_venues_reports_no_entries(
    config_path: Path,
) -> None:
    result = runner.invoke(app, ["--config", str(config_path), "list", "--city", "Nowhere"])

    assert result.exit_code == 0, result.output
    assert "no entries" in result.output.lower()


# --- list --json: issue #363, a machine-readable dump for external tooling ---


def test_list_json_returns_every_field_for_every_entry(
    config_path: Path, calendar: FakeCalendar, omdb_match_with_imdb_id: None
) -> None:
    _log(config_path, "Dune", "2026-01-01", venue="Tuschinski")

    result = runner.invoke(app, ["--config", str(config_path), "list", "--json"])

    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert isinstance(data, list)
    assert len(data) == 1
    assert data[0]["title"] == "Dune"
    assert data[0]["medium"] == "cinema"
    assert data[0]["venue"] == "Tuschinski"
    assert data[0]["venue_chain"] == "Pathé"
    assert data[0]["director"] == "Denis Villeneuve"
    assert data[0]["imdb_id"] == "tt1160419"
    assert data[0]["letterboxd_url"] is None


def test_list_json_respects_existing_filters(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    _log(config_path, "Dune", "2026-01-01", venue="Tuschinski")
    _log(config_path, "Solstice Run", "2026-01-02", venue="Eye")

    result = runner.invoke(
        app, ["--config", str(config_path), "list", "--chain", "Pathé", "--json"]
    )

    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert [row["title"] for row in data] == ["Dune"]


def test_list_json_with_no_entries_is_an_empty_array_not_a_message(
    config_path: Path,
) -> None:
    result = runner.invoke(app, ["--config", str(config_path), "list", "--json"])

    assert result.exit_code == 0, result.output
    assert json.loads(result.output) == []


def test_list_json_with_no_matching_venues_is_an_empty_array(
    config_path: Path,
) -> None:
    result = runner.invoke(
        app, ["--config", str(config_path), "list", "--city", "Nowhere", "--json"]
    )

    assert result.exit_code == 0, result.output
    assert json.loads(result.output) == []


def test_list_without_json_flag_is_unchanged_plain_text(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    _log(config_path, "Dune", "2026-01-01")

    result = runner.invoke(app, ["--config", str(config_path), "list"])

    assert result.exit_code == 0, result.output
    assert not result.output.lstrip().startswith("[")


# --- show ---


def test_show_prints_structured_metadata(
    config_path: Path, calendar: FakeCalendar, omdb_match: None
) -> None:
    runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
            "--venue",
            "Grand Vista Cinema",
        ],
    )

    result = runner.invoke(app, ["--config", str(config_path), "show", "1"])

    assert result.exit_code == 0, result.output
    assert "Dune" in result.output
    assert "2026-01-01" in result.output
    assert "cinema" in result.output
    assert "Grand Vista Cinema" in result.output
    assert "8.5/10" in result.output
    assert "Denis Villeneuve" in result.output
    assert "Timothée Chalamet, Rebecca Ferguson, Zendaya" in result.output
    assert "Action, Adventure, Drama" in result.output
    assert "2021" in result.output


def test_show_missing_entry_errors(config_path: Path) -> None:
    result = runner.invoke(app, ["--config", str(config_path), "show", "999"])

    assert result.exit_code != 0
    assert "no entry" in result.output.lower()


def test_show_json_includes_every_field(
    config_path: Path, calendar: FakeCalendar, omdb_match_with_imdb_id: None
) -> None:
    runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
            "--venue",
            "Grand Vista Cinema",
        ],
    )

    result = runner.invoke(app, ["--config", str(config_path), "show", "1", "--json"])

    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert data["id"] == 1
    assert data["title"] == "Dune"
    assert data["date"] == "2026-01-01"
    assert data["medium"] == "cinema"
    assert data["venue"] == "Grand Vista Cinema"
    assert data["director"] == "Denis Villeneuve"
    assert data["actors"] == "Timothée Chalamet, Rebecca Ferguson, Zendaya"
    assert data["genre"] == "Action, Adventure, Drama"
    assert data["release_year"] == 2021
    assert data["imdb_rating"] == "8.5/10"
    assert data["imdb_id"] == "tt1160419"
    assert data["rotten_tomatoes_rating"] == "91%"
    assert data["metacritic_rating"] == "80"
    assert data["notes"] is None
    assert data["letterboxd_url"] is None


def test_show_json_missing_entry_still_errors(config_path: Path) -> None:
    result = runner.invoke(app, ["--config", str(config_path), "show", "999", "--json"])

    assert result.exit_code != 0
    assert "no entry" in result.output.lower()


def test_show_without_json_flag_is_unchanged_plain_text(
    config_path: Path, calendar: FakeCalendar, omdb_match: None
) -> None:
    runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )

    result = runner.invoke(app, ["--config", str(config_path), "show", "1"])

    assert result.exit_code == 0, result.output
    assert not result.output.lstrip().startswith("{")


def test_show_with_no_terminal_protocol_skips_image(
    config_path: Path,
    calendar: FakeCalendar,
    no_omdb_match: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for var in ("KITTY_WINDOW_ID", "TERM", "TERM_PROGRAM"):
        monkeypatch.delenv(var, raising=False)
    runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )

    result = runner.invoke(app, ["--config", str(config_path), "show", "1"])

    assert result.exit_code == 0, result.output
    assert "\033]1337" not in result.output
    assert "\033_G" not in result.output


def test_show_renders_poster_when_protocol_detected(
    config_path: Path,
    calendar: FakeCalendar,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ratings = MovieRatings(
        imdb="8.5/10",
        rotten_tomatoes="91%",
        metacritic="80",
        imdb_id="tt1160419",
        poster="https://m.media-amazon.com/images/dune-poster.jpg",
    )
    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", lambda self, **kw: ratings)
    runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )

    monkeypatch.setenv("TERM_PROGRAM", "iTerm.app")
    monkeypatch.setattr("movie_planner.cli._fetch_poster_bytes", lambda url: b"fake-image-bytes")

    result = runner.invoke(app, ["--config", str(config_path), "show", "1"])

    assert result.exit_code == 0, result.output
    assert "\033]1337;File=" in result.output


def test_show_uses_the_stored_poster_url_without_a_live_lookup(
    config_path: Path,
    calendar: FakeCalendar,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ratings = MovieRatings(
        imdb="8.5/10",
        rotten_tomatoes="91%",
        metacritic="80",
        imdb_id="tt1160419",
        poster="https://m.media-amazon.com/images/dune-poster.jpg",
    )
    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", lambda self, **kw: ratings)
    runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )

    calls = {"n": 0}

    def lookup_again(self: OmdbClient, **kw: object) -> MovieRatings:
        calls["n"] += 1
        return ratings

    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", lookup_again)
    monkeypatch.setenv("TERM_PROGRAM", "iTerm.app")
    monkeypatch.setattr("movie_planner.cli._fetch_poster_bytes", lambda url: b"fake-image-bytes")

    result = runner.invoke(app, ["--config", str(config_path), "show", "1"])

    assert result.exit_code == 0, result.output
    assert "\033]1337;File=" in result.output
    assert calls["n"] == 0


def test_show_gracefully_handles_poster_fetch_failure(
    config_path: Path,
    calendar: FakeCalendar,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ratings = MovieRatings(
        imdb="8.5/10",
        rotten_tomatoes="91%",
        metacritic="80",
        imdb_id="tt1160419",
        poster="https://m.media-amazon.com/images/dune-poster.jpg",
    )
    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", lambda self, **kw: ratings)
    runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )

    monkeypatch.setenv("TERM_PROGRAM", "iTerm.app")

    def raise_error(url: str) -> bytes | None:
        raise httpx.HTTPError("boom")

    monkeypatch.setattr("movie_planner.cli._fetch_poster_bytes", raise_error)

    result = runner.invoke(app, ["--config", str(config_path), "show", "1"])

    assert result.exit_code == 0, result.output
    assert "Dune" in result.output


# --- init ---

_INIT_FLAGS = [
    "--caldav-url",
    "https://baikal.example.com/dav.php/calendars/moviewatcher/movies/",
    "--caldav-username",
    "moviewatcher",
    "--omdb-api-key",
    "abc123",
]


def test_init_writes_a_starter_config(tmp_path: Path) -> None:
    config_path = tmp_path / "config.toml"

    result = runner.invoke(app, ["--config", str(config_path), *_INIT_FLAGS, "init"])

    assert result.exit_code == 0, result.output
    assert config_path.is_file()
    loaded = config_module.load_config(config_path)
    assert loaded.caldav_url == "https://baikal.example.com/dav.php/calendars/moviewatcher/movies/"
    assert loaded.omdb_api_key == "abc123"


def test_init_refuses_to_overwrite_without_force(tmp_path: Path) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text("existing content")

    result = runner.invoke(app, ["--config", str(config_path), *_INIT_FLAGS, "init"])

    assert result.exit_code != 0
    assert config_path.read_text() == "existing content"


def test_init_force_overwrites(tmp_path: Path) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text("existing content")

    result = runner.invoke(app, ["--config", str(config_path), *_INIT_FLAGS, "init", "--force"])

    assert result.exit_code == 0, result.output
    assert config_path.read_text() != "existing content"


def test_init_writes_the_namespaced_section(tmp_path: Path) -> None:
    # issue #157: init writes the new [movie_planner]-namespaced shape,
    # ready to share a config file with pathe-mail-import.
    config_path = tmp_path / "config.toml"

    result = runner.invoke(app, ["--config", str(config_path), *_INIT_FLAGS, "init"])

    assert result.exit_code == 0, result.output
    assert "[movie_planner" in config_path.read_text()


def test_init_adds_its_section_to_an_existing_shared_config_without_force(
    tmp_path: Path,
) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text('[mail_import]\nsource = "mbox"\n')

    result = runner.invoke(app, ["--config", str(config_path), *_INIT_FLAGS, "init"])

    assert result.exit_code == 0, result.output
    text = config_path.read_text()
    assert 'source = "mbox"' in text
    loaded = config_module.load_config(config_path)
    assert loaded.caldav_url


def test_init_refuses_to_overwrite_an_existing_section_without_force(tmp_path: Path) -> None:
    config_path = tmp_path / "config.toml"
    runner.invoke(app, ["--config", str(config_path), *_INIT_FLAGS, "init"])

    result = runner.invoke(app, ["--config", str(config_path), *_INIT_FLAGS, "init"])

    assert result.exit_code != 0


# --- init prompts interactively: issue #144 ---


def test_init_non_interactive_missing_value_fails_clearly(tmp_path: Path) -> None:
    config_path = tmp_path / "config.toml"

    result = runner.invoke(
        app, ["--config", str(config_path), "--caldav-url", "https://example.com", "init"]
    )

    assert result.exit_code == 1
    assert (
        "No --caldav-username given and not running interactively; "
        "pass --caldav-username explicitly." in result.output
    )
    assert not config_path.exists()


def test_init_interactive_prompts_for_missing_values(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config_path = tmp_path / "config.toml"
    monkeypatch.setattr("movie_planner.cli._is_interactive", lambda: True)

    result = runner.invoke(
        app,
        ["--config", str(config_path), "init"],
        input="https://baikal.example.com/dav.php/calendars/moviewatcher/movies/\nmoviewatcher\nabc123\n",
    )

    assert result.exit_code == 0, result.output
    assert "CalDAV URL" in result.output
    assert "CalDAV username" in result.output
    assert "OMDb API key" in result.output
    loaded = config_module.load_config(config_path)
    assert loaded.caldav_url == "https://baikal.example.com/dav.php/calendars/moviewatcher/movies/"
    assert loaded.caldav_username == "moviewatcher"
    assert loaded.omdb_api_key == "abc123"


def test_write_starter_config_creates_missing_parent_directories(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # `_write_starter_config` (the offer-to-create-it path off a missing
    # config, not `init`'s own separate mkdir) has to be `parents=True` -
    # not a bare `mkdir()`, which would only work one level deep.
    config_path = tmp_path / "a" / "b" / "c" / "config.toml"
    monkeypatch.setattr("movie_planner.cli._is_interactive", lambda: True)

    runner.invoke(app, ["--config", str(config_path), "list"], input="y\n")

    assert config_path.is_file()


def test_init_flag_skips_the_prompt_for_that_value(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config_path = tmp_path / "config.toml"
    monkeypatch.setattr("movie_planner.cli._is_interactive", lambda: True)

    result = runner.invoke(
        app,
        ["--config", str(config_path), "--caldav-url", "https://example.com", "init"],
        # only username and api key are prompted for
        input="moviewatcher\nabc123\n",
    )

    assert result.exit_code == 0, result.output
    loaded = config_module.load_config(config_path)
    assert loaded.caldav_url == "https://example.com"


def test_missing_config_non_interactively_points_at_init(tmp_path: Path) -> None:
    config_path = tmp_path / "config.toml"

    result = runner.invoke(app, ["--config", str(config_path), "list"])

    assert result.exit_code == 1
    assert (
        f"No config file found at {config_path}. Run 'movie-planner init' to create a starter one."
        in result.output
    )


def test_missing_config_non_interactively_message_goes_to_stderr(tmp_path: Path) -> None:
    config_path = tmp_path / "config.toml"

    result = runner.invoke(app, ["--config", str(config_path), "list"])

    assert "movie-planner init" in result.stderr
    assert "movie-planner init" not in result.stdout


def test_missing_config_interactively_offers_to_create_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config_path = tmp_path / "config.toml"
    monkeypatch.setattr("movie_planner.cli._is_interactive", lambda: True)

    result = runner.invoke(app, ["--config", str(config_path), "list"], input="y\n")

    assert result.exit_code == 1
    assert f"No config file found at {config_path}. Create a starter one now?" in result.output
    assert config_path.is_file()
    assert (
        f"Wrote a starter config to {config_path}. Edit it with your CalDAV "
        "credentials and OMDb API key, then run this command again." in result.output
    )


def test_missing_config_interactively_blank_answer_defaults_to_creating_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The confirm's own default (True) - just pressing Enter accepts it,
    # same as a real terminal would show "[Y/n]" and take a bare Enter
    # as "yes".
    config_path = tmp_path / "config.toml"
    monkeypatch.setattr("movie_planner.cli._is_interactive", lambda: True)

    runner.invoke(app, ["--config", str(config_path), "list"], input="\n")

    assert config_path.is_file()


def test_missing_config_interactively_declined_does_not_write_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config_path = tmp_path / "config.toml"
    monkeypatch.setattr("movie_planner.cli._is_interactive", lambda: True)

    result = runner.invoke(app, ["--config", str(config_path), "list"], input="n\n")

    assert result.exit_code == 1
    assert not config_path.is_file()


def test_config_load_error_shows_the_error_and_exits_1(tmp_path: Path) -> None:
    # A config file that exists but is missing a required section hits
    # _cfg's ConfigError branch, distinct from "file doesn't exist" above.
    config_path = tmp_path / "config.toml"
    config_path.write_text('[omdb]\napi_key = "abc123"\n\n[storage]\ndb_path = "movies.db"\n')

    result = runner.invoke(app, ["--config", str(config_path), "list"])

    assert result.exit_code == 1
    assert "config is missing required key 'caldav'" in result.output


def test_config_load_error_message_goes_to_stderr(tmp_path: Path) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text('[omdb]\napi_key = "abc123"\n\n[storage]\ndb_path = "movies.db"\n')

    result = runner.invoke(app, ["--config", str(config_path), "list"])

    assert "config is missing required key 'caldav'" in result.stderr
    assert "config is missing required key 'caldav'" not in result.stdout


# --- error paths ---


def test_log_without_title_fails_non_interactively(
    config_path: Path, calendar: FakeCalendar
) -> None:
    result = runner.invoke(
        app, ["--config", str(config_path), "log", "--date", "2026-01-01", "--medium", "cinema"]
    )

    assert result.exit_code != 0
    assert "title is required" in result.output.lower()


def test_log_with_invalid_date_fails(config_path: Path, calendar: FakeCalendar) -> None:
    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "not-a-date",
            "--medium",
            "cinema",
        ],
    )

    assert result.exit_code != 0
    assert "not a valid date" in result.output.lower()


def test_log_with_invalid_start_time_fails(config_path: Path, calendar: FakeCalendar) -> None:
    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
            "--start-time",
            "not-a-time",
        ],
    )

    assert result.exit_code != 0
    assert "'not-a-time' is not a valid time (expected HH:MM)" in result.output


def test_update_unknown_entry_fails(config_path: Path) -> None:
    result = runner.invoke(app, ["--config", str(config_path), "update", "999", "--title", "X"])

    assert result.exit_code != 0
    assert "999" in result.output


def test_delete_unknown_entry_fails(config_path: Path) -> None:
    result = runner.invoke(app, ["--config", str(config_path), "delete", "999"])

    assert result.exit_code != 0
    assert "999" in result.output


def test_locations_media_add_duplicate_fails(config_path: Path) -> None:
    runner.invoke(app, ["--config", str(config_path), "locations", "media", "add", "cinema"])

    result = runner.invoke(
        app, ["--config", str(config_path), "locations", "media", "add", "cinema"]
    )

    assert result.exit_code != 0
    assert "cinema" in result.output.lower()


def test_locations_venues_remove_unknown_fails(config_path: Path) -> None:
    result = runner.invoke(
        app, ["--config", str(config_path), "locations", "venues", "remove", "Nowhere"]
    )

    assert result.exit_code != 0
    assert "nowhere" in result.output.lower()


def test_import_unsupported_file_type_fails(config_path: Path, tmp_path: Path) -> None:
    bad_path = tmp_path / "movies.txt"
    bad_path.write_text("not a csv or json")

    result = runner.invoke(app, ["--config", str(config_path), "import", str(bad_path)])

    assert result.exit_code != 0
    assert "unsupported" in result.output.lower()
    # Names the formats the registry actually supports (issue #252) -
    # not a hardcoded ".csv or .json" string that could drift from it.
    assert ".csv" in result.output
    assert ".json" in result.output


# --- update / delete: task 7.2 ---


def test_update_changes_entry_and_propagates_to_calendar(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )
    store = _store(config_path)
    (entry,) = store.list_entries()
    store.close()

    result = runner.invoke(
        app,
        ["--config", str(config_path), "update", str(entry.id), "--title", "Dune Part Two"],
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    updated = store.get_entry(entry.id)
    assert updated.title == "Dune Part Two"
    assert updated.caldav_uid is not None
    assert "Dune Part Two" in calendar.events_by_uid[updated.caldav_uid].data
    store.close()


def test_update_pushes_the_full_venue_shape_to_the_calendar(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None, known_street_address: None
) -> None:
    # `update` re-pushes via _push_update_or_warn, a separate code path
    # from `log`'s own _push_new_or_warn - every venue-derived field has
    # to be threaded through there too, not just re-proven for create.
    runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
            "--venue",
            "Tuschinski",
        ],
    )
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.caldav_uid is not None
    store.close()

    result = runner.invoke(
        app,
        ["--config", str(config_path), "update", str(entry.id), "--title", "Dune Part Two"],
    )

    assert result.exit_code == 0, result.output
    ical_text = calendar.events_by_uid[entry.caldav_uid].data
    cal = icalendar.Calendar.from_ical(ical_text)
    (event,) = [c for c in cal.subcomponents if c.name == "VEVENT"]
    assert (
        str(event["location"])
        == "Tuschinski, Reguliersbreestraat 26-34, 1017 CN Amsterdam, Netherlands"
    )
    assert "Chain: Pathé" in ical_text
    assert "GEO:52.3665062;4.8947073" in ical_text
    assert "X-CITY:Amsterdam" in ical_text
    assert "X-COUNTRY:Netherlands" in ical_text
    assert "X-STREET-ADDRESS:Reguliersbreestraat 26-34" in ical_text
    assert "X-POSTAL-CODE:1017 CN" in ical_text


def test_update_recovers_when_the_calendar_uid_no_longer_exists(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    # push_update's own NotFoundError recovery (movie-planner#166)
    # recreates the event via the *real* store passed through
    # _push_update_or_warn - not a placeholder - since it has to record
    # the fresh caldav_uid before creating the new event.
    runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )
    store = _store(config_path)
    (entry,) = store.list_entries()
    old_uid = entry.caldav_uid
    assert old_uid is not None
    store.close()
    del calendar.events_by_uid[old_uid]

    result = runner.invoke(
        app,
        ["--config", str(config_path), "update", str(entry.id), "--title", "Dune Part Two"],
    )

    assert result.exit_code == 0, result.output
    assert "Warning" not in result.output
    store = _store(config_path)
    updated = store.get_entry(entry.id)
    store.close()
    assert updated.caldav_uid is not None
    assert updated.caldav_uid != old_uid
    assert updated.caldav_uid in calendar.events_by_uid
    assert "Dune Part Two" in calendar.events_by_uid[updated.caldav_uid].data


def test_update_shows_the_exact_calendar_push_failure_message(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )
    store = _store(config_path)
    (entry,) = store.list_entries()
    store.close()

    calendar.fail_next = True
    result = runner.invoke(
        app,
        ["--config", str(config_path), "update", str(entry.id), "--title", "Dune Part Two"],
    )

    assert result.exit_code == 0, result.output
    assert (
        "Warning: could not sync the update to 'Dune Part Two' to the calendar: "
        "could not sync the update to 'Dune Part Two' to the calendar: simulated failure"
        in result.output
    )


def test_update_refresh_metadata_fetches_ratings_for_that_entry_alone(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    _log(config_path, "Dune", "2026-01-01")
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.imdb_rating is None
    store.close()

    ratings = MovieRatings(imdb="8.5/10", rotten_tomatoes="91%", metacritic="80")
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("movie_planner.cli.OmdbClient.lookup", lambda self, **kw: ratings)
        result = runner.invoke(
            app, ["--config", str(config_path), "update", str(entry.id), "--refresh-metadata"]
        )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    refreshed = store.get_entry(entry.id)
    assert refreshed.imdb_rating == "8.5/10"
    store.close()


def test_update_refresh_metadata_overwrites_existing_ratings(
    config_path: Path, calendar: FakeCalendar
) -> None:
    old_ratings = MovieRatings(imdb="1.0/10", rotten_tomatoes="1%", metacritic="1")
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("movie_planner.cli.OmdbClient.lookup", lambda self, **kw: old_ratings)
        _log(config_path, "Dune", "2026-01-01")
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.imdb_rating == "1.0/10"
    store.close()

    new_ratings = MovieRatings(imdb="8.5/10", rotten_tomatoes="91%", metacritic="80")
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("movie_planner.cli.OmdbClient.lookup", lambda self, **kw: new_ratings)
        result = runner.invoke(
            app, ["--config", str(config_path), "update", str(entry.id), "--refresh-metadata"]
        )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    refreshed = store.get_entry(entry.id)
    assert refreshed.imdb_rating == "8.5/10"
    store.close()


def test_update_refresh_metadata_leaves_sibling_entries_on_the_same_date_untouched(
    config_path: Path, calendar: FakeCalendar
) -> None:
    dune_ratings = MovieRatings(imdb="8.5/10", rotten_tomatoes="91%", metacritic="80")
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("movie_planner.cli.OmdbClient.lookup", lambda self, **kw: dune_ratings)
        _log(config_path, "Dune", "2026-01-01")
        _log(config_path, "Arrival", "2026-01-01")
    store = _store(config_path)
    entries = {e.title: e for e in store.list_entries()}
    dune = entries["Dune"]
    arrival = entries["Arrival"]
    store.close()

    new_ratings = MovieRatings(imdb="9.9/10", rotten_tomatoes="99%", metacritic="99")
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("movie_planner.cli.OmdbClient.lookup", lambda self, **kw: new_ratings)
        result = runner.invoke(
            app, ["--config", str(config_path), "update", str(dune.id), "--refresh-metadata"]
        )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    assert store.get_entry(dune.id).imdb_rating == "9.9/10"
    assert store.get_entry(arrival.id).imdb_rating == "8.5/10"
    store.close()


def test_delete_removes_entry_and_calendar_event(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.caldav_uid is not None
    uid = entry.caldav_uid
    store.close()

    result = runner.invoke(app, ["--config", str(config_path), "delete", str(entry.id)])

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    assert store.list_entries() == []
    assert calendar.events_by_uid[uid].deleted is True
    store.close()


def test_delete_shows_the_exact_calendar_removal_failure_message(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )
    store = _store(config_path)
    (entry,) = store.list_entries()
    store.close()

    calendar.fail_next = True
    result = runner.invoke(app, ["--config", str(config_path), "delete", str(entry.id)])

    assert result.exit_code == 0, result.output
    assert (
        "Warning: could not remove 'Dune' from the calendar: "
        "could not remove 'Dune' from the calendar: simulated failure" in result.output
    )
    store = _store(config_path)
    assert store.list_entries() == []
    store.close()


# --- locations ---


def test_locations_media_add_list_remove(config_path: Path) -> None:
    add = runner.invoke(
        app, ["--config", str(config_path), "locations", "media", "add", "cinema", "--physical"]
    )
    assert add.exit_code == 0, add.output

    listing = runner.invoke(app, ["--config", str(config_path), "locations", "media", "list"])
    assert "cinema" in listing.output

    remove = runner.invoke(
        app, ["--config", str(config_path), "locations", "media", "remove", "cinema"]
    )
    assert remove.exit_code == 0, remove.output
    listing_after = runner.invoke(app, ["--config", str(config_path), "locations", "media", "list"])
    assert "cinema" not in listing_after.output


def test_locations_venues_add_list_remove(config_path: Path) -> None:
    add = runner.invoke(
        app, ["--config", str(config_path), "locations", "venues", "add", "Grand Vista"]
    )
    assert add.exit_code == 0, add.output

    listing = runner.invoke(app, ["--config", str(config_path), "locations", "venues", "list"])
    assert "Grand Vista" in listing.output

    remove = runner.invoke(
        app, ["--config", str(config_path), "locations", "venues", "remove", "Grand Vista"]
    )
    assert remove.exit_code == 0, remove.output


# --- venues merge-aliases: issue #196 ---


def test_venues_merge_aliases_dry_run_by_default_reports_without_changing(
    config_path: Path,
) -> None:
    store = _store(config_path)
    store._conn.execute("INSERT INTO venues (name) VALUES ('De Munt 4DX')")
    store._conn.commit()
    store.close()

    result = runner.invoke(
        app, ["--config", str(config_path), "locations", "venues", "merge-aliases"]
    )

    assert result.exit_code == 0, result.output
    assert "De Munt 4DX" in result.output
    assert "De Munt" in result.output
    assert "--apply" in result.output
    store = _store(config_path)
    try:
        assert [v.name for v in store.list_venues()] == ["De Munt 4DX"]
    finally:
        store.close()


def test_venues_merge_aliases_apply_actually_merges(config_path: Path) -> None:
    store = _store(config_path)
    store._conn.execute("INSERT INTO venues (name) VALUES ('De Munt 4DX')")
    store._conn.commit()
    store.close()

    result = runner.invoke(
        app, ["--config", str(config_path), "locations", "venues", "merge-aliases", "--apply"]
    )

    assert result.exit_code == 0, result.output
    assert "De Munt 4DX" in result.output
    store = _store(config_path)
    try:
        assert [v.name for v in store.list_venues()] == ["De Munt"]
    finally:
        store.close()


def test_venues_merge_aliases_apply_also_merges_a_baked_address_name(config_path: Path) -> None:
    # movie-planner-web#400: a now-fixed calendar_pull.py bug let `sync
    # pull` create a venue row named after the whole LOCATION string
    # instead of just the venue - exercised end to end through the CLI,
    # not just Store.merge_venue_aliases directly.
    store = _store(config_path)
    store._conn.execute(
        "INSERT INTO venues (name) VALUES "
        "('De Munt, Vijzelstraat 15, 1017 HD Amsterdam, Netherlands')"
    )
    store._conn.commit()
    store.close()

    result = runner.invoke(
        app, ["--config", str(config_path), "locations", "venues", "merge-aliases", "--apply"]
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    try:
        assert [v.name for v in store.list_venues()] == ["De Munt"]
    finally:
        store.close()


def test_venues_merge_aliases_with_nothing_to_merge_says_so(config_path: Path) -> None:
    result = runner.invoke(
        app, ["--config", str(config_path), "locations", "venues", "merge-aliases"]
    )

    assert result.exit_code == 0, result.output
    assert "nothing to merge" in result.output.lower()


def test_locations_remove_medium_in_use_is_rejected(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )

    result = runner.invoke(
        app, ["--config", str(config_path), "locations", "media", "remove", "cinema"]
    )

    assert result.exit_code != 0
    assert "cinema" in result.output.lower()


# --- import: tasks 3.4, 7.1, 7.3 ---


def test_import_csv_persists_rows_and_syncs_to_calendar(
    config_path: Path, calendar: FakeCalendar, tmp_path: Path
) -> None:
    csv_path = tmp_path / "movies.csv"
    csv_path.write_text(
        "title,date,start_time,end_time,medium,venue,imdb_url\n"
        "Dune,2026-01-01,,,cinema,Grand Vista Cinema,\n"
    )

    result = runner.invoke(app, ["--config", str(config_path), "import", str(csv_path)])

    assert result.exit_code == 0, result.output
    assert "1 imported" in result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.caldav_uid in calendar.events_by_uid
    store.close()


def test_import_records_a_blank_medium_row_that_matched_nothing(
    config_path: Path, calendar: FakeCalendar, tmp_path: Path
) -> None:
    json_path = tmp_path / "export.json"
    json_path.write_text(
        '[{"title": "Dune", "date": "2026-01-01", "medium": "", "uid": "abc@example.com"}]'
    )

    result = runner.invoke(app, ["--config", str(config_path), "import", str(json_path)])
    listed = runner.invoke(app, ["--config", str(config_path), "import-failures", "list"])

    assert "1 failed" in result.output
    assert "row 1: medium is required" in listed.output


def test_import_csv_persists_notes(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None, tmp_path: Path
) -> None:
    csv_path = tmp_path / "movies.csv"
    csv_path.write_text("title,date,medium,notes\nDune,2026-01-01,cinema,Enjoyed the soundtrack\n")

    result = runner.invoke(app, ["--config", str(config_path), "import", str(csv_path)])

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.notes == "Enjoyed the soundtrack"
    store.close()


def test_import_csv_fetches_omdb_ratings(
    config_path: Path, calendar: FakeCalendar, omdb_match: None, tmp_path: Path
) -> None:
    csv_path = tmp_path / "movies.csv"
    csv_path.write_text("title,date,medium\nDune,2026-01-01,cinema\n")

    result = runner.invoke(app, ["--config", str(config_path), "import", str(csv_path)])

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.imdb_rating == "8.5/10"
    store.close()


def test_import_no_metadata_skips_omdb(
    config_path: Path, calendar: FakeCalendar, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = {"n": 0}

    def lookup(self: OmdbClient, **kw: object) -> MovieRatings | None:
        calls["n"] += 1
        return MovieRatings(imdb="8.5/10", rotten_tomatoes="91%", metacritic="80")

    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", lookup)
    csv_path = tmp_path / "movies.csv"
    csv_path.write_text("title,date,medium\nDune,2026-01-01,cinema\n")

    result = runner.invoke(
        app, ["--config", str(config_path), "import", str(csv_path), "--no-metadata"]
    )

    assert result.exit_code == 0, result.output
    assert calls["n"] == 0
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.imdb_rating is None
    assert entry.caldav_uid is not None
    store.close()


def test_import_skips_omdb_lookup_when_row_supplies_every_field(
    config_path: Path, calendar: FakeCalendar, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = {"n": 0}

    def lookup(self: OmdbClient, **kw: object) -> MovieRatings | None:
        calls["n"] += 1
        return MovieRatings(imdb="8.5/10", rotten_tomatoes="91%", metacritic="80")

    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", lookup)
    csv_path = tmp_path / "movies.csv"
    csv_path.write_text(
        "title,date,medium,imdb_rating,poster_url,director,actors,genre,release_year\n"
        "Dune,2026-01-01,cinema,8.5/10,"
        "https://m.media-amazon.com/images/dune-poster.jpg,Denis Villeneuve,"
        "Timothée Chalamet,Action,2021\n"
    )

    result = runner.invoke(app, ["--config", str(config_path), "import", str(csv_path)])

    assert result.exit_code == 0, result.output
    assert calls["n"] == 0
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.director == "Denis Villeneuve"
    store.close()


def test_import_still_fetches_omdb_when_row_supplies_only_some_fields(
    config_path: Path, calendar: FakeCalendar, omdb_match: None, tmp_path: Path
) -> None:
    csv_path = tmp_path / "movies.csv"
    csv_path.write_text("title,date,medium,director\nDune,2026-01-01,cinema,Denis Villeneuve\n")

    result = runner.invoke(app, ["--config", str(config_path), "import", str(csv_path)])

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.imdb_rating == "8.5/10"
    store.close()


def test_import_fills_gaps_from_omdb_but_keeps_what_the_row_carried(
    config_path: Path, calendar: FakeCalendar, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def lookup(self: OmdbClient, **kw: object) -> MovieRatings | None:
        return MovieRatings(
            imdb="8.5/10",
            rotten_tomatoes="91%",
            metacritic="80",
            plot="OMDb's plot",
            rated="PG-13",
            awards="OMDb awards",
        )

    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", lookup)
    csv_path = tmp_path / "movies.csv"
    csv_path.write_text(
        "title,date,medium,synopsis,rated,budget,popularity,awards\n"
        "Dune,2026-01-01,cinema,My edited synopsis,R,165000000,87.5,\n"
        "Arrival,2026-01-02,cinema,,Unrated,,,\n"
    )

    result = runner.invoke(app, ["--config", str(config_path), "import", str(csv_path)])

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    dune, arrival = sorted(store.list_entries(), key=lambda e: e.title, reverse=True)
    assert (dune.plot, dune.rated, dune.budget, dune.popularity) == (
        "My edited synopsis",
        "R",
        165000000,
        87.5,
    )
    assert dune.awards == "OMDb awards"
    assert (arrival.plot, arrival.rated) == ("OMDb's plot", "Unrated")
    store.close()


def test_import_fails_a_row_whose_csv_budget_is_not_a_number(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None, tmp_path: Path
) -> None:
    csv_path = tmp_path / "movies.csv"
    csv_path.write_text("title,date,medium,budget\nDune,2026-01-01,cinema,1;000\n")

    result = runner.invoke(app, ["--config", str(config_path), "import", str(csv_path)])

    assert "0 imported, 0 skipped, 1 failed" in result.output
    assert "budget must be a number" in result.output


def test_import_never_overwrites_an_imported_imdb_url_on_later_fetch(
    config_path: Path, calendar: FakeCalendar, omdb_match: None, tmp_path: Path
) -> None:
    csv_path = tmp_path / "movies.csv"
    csv_path.write_text(
        "title,date,medium,imdb_url\nDune,2026-01-01,cinema,https://www.imdb.com/title/tt-manual/\n"
    )

    result = runner.invoke(app, ["--config", str(config_path), "import", str(csv_path)])

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.imdb_url == "https://www.imdb.com/title/tt-manual/"
    store.close()


def test_import_reports_skipped_duplicates_in_summary(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None, tmp_path: Path
) -> None:
    runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )
    csv_path = tmp_path / "movies.csv"
    csv_path.write_text("title,date,medium\nDune,2026-01-01,cinema\n")

    result = runner.invoke(app, ["--config", str(config_path), "import", str(csv_path)])

    assert result.exit_code == 0, result.output
    assert "1 skipped" in result.output
    store = _store(config_path)
    assert len(store.list_entries()) == 1
    store.close()


def test_import_records_a_failure_for_a_bad_row(
    config_path: Path, calendar: FakeCalendar, tmp_path: Path
) -> None:
    csv_path = tmp_path / "movies.csv"
    csv_path.write_text("title,date,medium\nSolstice Run,not-a-date,cinema\n")

    result = runner.invoke(app, ["--config", str(config_path), "import", str(csv_path)])

    assert result.exit_code == 0, result.output
    assert "1 failed" in result.output
    store = _store(config_path)
    (failure,) = store.list_import_failures()
    assert failure.source == str(csv_path)
    assert failure.row_number == 2
    store.close()


def test_import_failures_list_shows_a_recorded_failure(
    config_path: Path, calendar: FakeCalendar, tmp_path: Path
) -> None:
    csv_path = tmp_path / "movies.csv"
    csv_path.write_text("title,date,medium\nSolstice Run,not-a-date,cinema\n")
    runner.invoke(app, ["--config", str(config_path), "import", str(csv_path)])

    result = runner.invoke(app, ["--config", str(config_path), "import-failures", "list"])

    assert result.exit_code == 0, result.output
    assert str(csv_path) in result.output
    assert "row 2" in result.output


def test_import_failures_list_empty_says_so(config_path: Path) -> None:
    result = runner.invoke(app, ["--config", str(config_path), "import-failures", "list"])

    assert result.exit_code == 0, result.output
    assert "no import failures" in result.output.lower()


def test_import_failures_clear_removes_them(
    config_path: Path, calendar: FakeCalendar, tmp_path: Path
) -> None:
    csv_path = tmp_path / "movies.csv"
    csv_path.write_text("title,date,medium\nSolstice Run,not-a-date,cinema\n")
    runner.invoke(app, ["--config", str(config_path), "import", str(csv_path)])

    result = runner.invoke(app, ["--config", str(config_path), "import-failures", "clear"])

    assert result.exit_code == 0, result.output
    assert "1" in result.output
    store = _store(config_path)
    assert store.list_import_failures() == []
    store.close()


def test_import_force_persists_duplicates(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None, tmp_path: Path
) -> None:
    runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )
    csv_path = tmp_path / "movies.csv"
    csv_path.write_text("title,date,medium\nDune,2026-01-01,cinema\n")

    result = runner.invoke(app, ["--config", str(config_path), "import", str(csv_path), "--force"])

    assert result.exit_code == 0, result.output
    assert "1 imported" in result.output
    store = _store(config_path)
    assert len(store.list_entries()) == 2
    store.close()


# --- import from stdin: task 8.3 (add-imap-pathe-mail-import) ---


def test_import_from_stdin_single_object(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    row = '{"title": "Dune", "date": "2026-01-01", "medium": "cinema"}'

    result = runner.invoke(app, ["--config", str(config_path), "import"], input=row)

    assert result.exit_code == 0, result.output
    assert "1 imported" in result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.title == "Dune"
    assert entry.caldav_uid in calendar.events_by_uid
    store.close()


def test_import_from_stdin_array(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    rows = (
        '[{"title": "Dune", "date": "2026-01-01", "medium": "cinema"}, '
        '{"title": "Solstice Run", "date": "2026-01-02", "medium": "cinema"}]'
    )

    result = runner.invoke(app, ["--config", str(config_path), "import"], input=rows)

    assert result.exit_code == 0, result.output
    assert "2 imported" in result.output
    store = _store(config_path)
    assert len(store.list_entries()) == 2
    store.close()


def test_import_with_a_path_argument_does_not_read_stdin(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None, tmp_path: Path
) -> None:
    csv_path = tmp_path / "movies.csv"
    csv_path.write_text("title,date,medium\nDune,2026-01-01,cinema\n")

    result = runner.invoke(app, ["--config", str(config_path), "import", str(csv_path)])

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.title == "Dune"
    store.close()


# --- from-pathe-email: tasks 5.1-5.4 ---


def test_from_pathe_email_via_file_creates_new_entry(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None, tmp_path: Path
) -> None:
    email_path = tmp_path / "ticket.eml"
    email_path.write_text(PATHE_EMAIL_PLAIN)

    result = runner.invoke(
        app, ["--config", str(config_path), "from-pathe-email", str(email_path)], input="y\n"
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.title == "The Dog Stars"
    assert entry.booking_ref == PATHE_BOOKING_REF
    assert entry.caldav_uid in calendar.events_by_uid
    assert entry.row == "5"
    assert entry.seat == "17"
    store.close()


def test_from_pathe_email_echoes_the_parsed_booking_before_confirming(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None, tmp_path: Path
) -> None:
    email_path = tmp_path / "ticket.eml"
    email_path.write_text(PATHE_EMAIL_PLAIN)

    result = runner.invoke(
        app, ["--config", str(config_path), "from-pathe-email", str(email_path)], input="y\n"
    )

    assert result.exit_code == 0, result.output
    assert f"Booking {PATHE_BOOKING_REF}:" in result.output
    assert "  The Dog Stars" in result.output
    assert "  2026-08-29 12:40:00-14:58:00" in result.output
    assert "  Pathé De Munt" in result.output
    assert "  Original Version, Auditorium 1 DOLBY - Row 5 Seat 17" in result.output


def test_from_pathe_email_matching_by_booking_ref_updates_row_and_seat(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None, tmp_path: Path
) -> None:
    # A re-sent confirmation (movie-planner#166's own matching logic)
    # should refresh row/seat too, same as every other Pathé-sourced
    # field already does.
    first_path = tmp_path / "first.eml"
    first_path.write_text(PATHE_EMAIL_PLAIN)
    runner.invoke(app, ["--config", str(config_path), "from-pathe-email", str(first_path), "--yes"])

    second_path = tmp_path / "second.eml"
    second_path.write_text(PATHE_EMAIL_PLAIN.replace("Row 5 Seat 17", "Row 9 Seat 3"))
    result = runner.invoke(
        app, ["--config", str(config_path), "from-pathe-email", str(second_path), "--yes"]
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.row == "9"
    assert entry.seat == "3"
    assert entry.caldav_uid is not None
    # The re-push (_finalize_entry's update branch, via
    # _push_update_or_warn) has to carry the fresh screening_details
    # through too, not just the row/seat already checked above.
    cal = icalendar.Calendar.from_ical(calendar.events_by_uid[entry.caldav_uid].data)
    (event,) = [c for c in cal.subcomponents if c.name == "VEVENT"]
    assert "Auditorium 1 DOLBY - Row 9 Seat 3" in str(event["description"])
    store.close()


def test_from_pathe_email_via_file_handles_a_real_html_only_confirmation(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None, tmp_path: Path
) -> None:
    # movie-planner#162: a real Pathé confirmation piped/pointed at
    # directly, with no text/plain part at all, still logs the booking
    # instead of failing on "could not find a text/plain part".
    from fixtures import PATHE_EMAIL_HTML_ONLY, PATHE_HTML_BOOKING_REF

    email_path = tmp_path / "ticket.eml"
    email_path.write_text(PATHE_EMAIL_HTML_ONLY)

    result = runner.invoke(
        app, ["--config", str(config_path), "from-pathe-email", str(email_path)], input="y\n"
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.title == "Spider-Man: Brand New Day"
    assert entry.booking_ref == PATHE_HTML_BOOKING_REF
    store.close()


def test_from_pathe_email_via_file_handles_a_mislabeled_attachment(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None, tmp_path: Path
) -> None:
    # movie-planner#193: the same bug #191 fixed in mail_import's own
    # extraction - a PDF ticket mislabeled Content-Type: text/plain by
    # Pathé's own template shouldn't be picked as the body just because
    # Content-Disposition says attachment.
    from fixtures import PATHE_EMAIL_MISLABELED_ATTACHMENT, PATHE_MISLABELED_ATTACHMENT_BOOKING_REF

    email_path = tmp_path / "ticket.eml"
    email_path.write_text(PATHE_EMAIL_MISLABELED_ATTACHMENT)

    result = runner.invoke(
        app, ["--config", str(config_path), "from-pathe-email", str(email_path)], input="y\n"
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.title == "Spider-Man: Brand New Day"
    assert entry.booking_ref == PATHE_MISLABELED_ATTACHMENT_BOOKING_REF
    store.close()


def test_from_pathe_email_via_stdin_uses_tty_confirmation(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("movie_planner.cli._confirm_via_tty", lambda message: True)

    result = runner.invoke(
        app, ["--config", str(config_path), "from-pathe-email"], input=PATHE_EMAIL_PLAIN
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.booking_ref == PATHE_BOOKING_REF
    store.close()


def test_from_pathe_email_declined_confirmation_creates_nothing(
    config_path: Path, calendar: FakeCalendar, tmp_path: Path
) -> None:
    email_path = tmp_path / "ticket.eml"
    email_path.write_text(PATHE_EMAIL_PLAIN)

    result = runner.invoke(
        app, ["--config", str(config_path), "from-pathe-email", str(email_path)], input="n\n"
    )

    assert result.exit_code != 0
    store = _store(config_path)
    assert store.list_entries() == []
    store.close()


def test_from_pathe_email_yes_flag_skips_confirmation(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None, tmp_path: Path
) -> None:
    email_path = tmp_path / "ticket.eml"
    email_path.write_text(PATHE_EMAIL_PLAIN)

    result = runner.invoke(
        app, ["--config", str(config_path), "from-pathe-email", str(email_path), "--yes"]
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    assert len(store.list_entries()) == 1
    store.close()


def test_from_pathe_email_matches_by_booking_ref_updates_existing(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None, tmp_path: Path
) -> None:
    first_path = tmp_path / "first.eml"
    first_path.write_text(PATHE_EMAIL_PLAIN)
    runner.invoke(app, ["--config", str(config_path), "from-pathe-email", str(first_path), "--yes"])

    rescheduled = PATHE_EMAIL_PLAIN.replace(
        "Saturday 29/08/26, 12:40 Expected to end at 14:58",
        "Saturday 29/08/26, 15:00 Expected to end at 17:18",
    )
    second_path = tmp_path / "second.eml"
    second_path.write_text(rescheduled)

    result = runner.invoke(
        app, ["--config", str(config_path), "from-pathe-email", str(second_path), "--yes"]
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.start_time == time(15, 0)
    assert entry.booking_ref == PATHE_BOOKING_REF
    store.close()


def test_from_pathe_email_falls_back_to_fuzzy_match(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None, tmp_path: Path
) -> None:
    runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "The Dog Stars",
            "--date",
            "2026-08-29",
            "--medium",
            "cinema",
        ],
    )
    email_path = tmp_path / "ticket.eml"
    email_path.write_text(PATHE_EMAIL_PLAIN)

    result = runner.invoke(
        app, ["--config", str(config_path), "from-pathe-email", str(email_path), "--yes"]
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    assert len(store.list_entries()) == 1  # attached, not duplicated
    (entry,) = store.list_entries()
    assert entry.booking_ref == PATHE_BOOKING_REF
    store.close()


def test_from_pathe_email_parse_failure_reports_error(config_path: Path, tmp_path: Path) -> None:
    bad_path = tmp_path / "garbage.eml"
    bad_path.write_text("this is not a Pathé booking confirmation at all")

    result = runner.invoke(app, ["--config", str(config_path), "from-pathe-email", str(bad_path)])

    assert result.exit_code != 0
    store = _store(config_path)
    assert store.list_entries() == []
    store.close()


def test_from_pathe_email_fetches_omdb_ratings(
    config_path: Path, calendar: FakeCalendar, omdb_match: None, tmp_path: Path
) -> None:
    email_path = tmp_path / "ticket.eml"
    email_path.write_text(PATHE_EMAIL_PLAIN)

    result = runner.invoke(
        app, ["--config", str(config_path), "from-pathe-email", str(email_path), "--yes"]
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.imdb_rating == "8.5/10"
    store.close()


def test_from_pathe_email_description_includes_screening_details(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None, tmp_path: Path
) -> None:
    email_path = tmp_path / "ticket.eml"
    email_path.write_text(PATHE_EMAIL_PLAIN)

    result = runner.invoke(
        app, ["--config", str(config_path), "from-pathe-email", str(email_path), "--yes"]
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.caldav_uid is not None
    # Parsed rather than a raw substring check on the wire text: a long
    # enough DESCRIPTION gets RFC 5545 line-folded, and where the fold
    # lands shifts with unrelated content (LOCATION length, other
    # description lines) - parsing unfolds it the same way a real
    # CalDAV client would.
    cal = icalendar.Calendar.from_ical(calendar.events_by_uid[entry.caldav_uid].data)
    (event,) = [c for c in cal.subcomponents if c.name == "VEVENT"]
    assert "Auditorium 1 DOLBY - Row 5 Seat 17" in str(event["description"])
    store.close()


# --- sync retry ---


def test_sync_retry_pushes_unsynced_entries(config_path: Path, no_omdb_match: None) -> None:
    # Created directly via the store, not `log` - a failed push now
    # records a UID too (issue #246), so it's no longer `log` failing
    # against an unreachable calendar that produces a genuinely
    # never-attempted entry the way it used to. This is what `sync
    # retry` still targets: an entry nothing has ever tried to push.
    store = _store(config_path)
    medium = store.add_medium("cinema", is_physical_place=True)
    entry = store.create_entry(title="Dune", date=date(2026, 1, 1), medium_id=medium.id)
    assert entry.caldav_uid is None
    store.close()

    fake = FakeCalendar()
    import pytest as _pytest

    with _pytest.MonkeyPatch.context() as mp:
        mp.setattr(CalendarClient, "connect", classmethod(lambda cls, **kw: CalendarClient(fake)))
        result = runner.invoke(app, ["--config", str(config_path), "sync", "retry"])

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (retried,) = store.list_entries()
    assert retried.caldav_uid is not None
    assert retried.caldav_uid in fake.events_by_uid
    store.close()


# --- sync refresh: tasks 6.1, 6.2 ---


def test_refresh_backfills_missing_ratings_and_pushes(
    config_path: Path, calendar: FakeCalendar, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", lambda self, **kw: None)
    runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.imdb_rating is None
    store.close()

    calls = {"n": 0}

    def lookup(self: OmdbClient, **kw: object) -> MovieRatings:
        calls["n"] += 1
        return MovieRatings(imdb="8.5/10", rotten_tomatoes="91%", metacritic="80")

    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", lookup)

    result = runner.invoke(app, ["--config", str(config_path), "sync", "refresh"])

    assert result.exit_code == 0, result.output
    assert calls["n"] == 1
    store = _store(config_path)
    (refreshed,) = store.list_entries()
    assert refreshed.imdb_rating == "8.5/10"
    assert refreshed.caldav_uid is not None
    assert "IMDb: 8.5/10" in calendar.events_by_uid[refreshed.caldav_uid].data
    store.close()


def test_refresh_does_not_refetch_entries_that_already_have_ratings(
    config_path: Path, calendar: FakeCalendar, omdb_match: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.imdb_rating == "8.5/10"
    store.close()

    calls = {"n": 0}

    def lookup(self: OmdbClient, **kw: object) -> MovieRatings:
        calls["n"] += 1
        return MovieRatings(imdb="8.5/10", rotten_tomatoes="91%", metacritic="80")

    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", lookup)

    result = runner.invoke(app, ["--config", str(config_path), "sync", "refresh"])

    assert result.exit_code == 0, result.output
    assert calls["n"] == 0


def test_refresh_backfills_a_rated_entry_still_missing_its_poster(
    config_path: Path, calendar: FakeCalendar, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Ratings but no poster - as if logged before poster_url existed.
    monkeypatch.setattr(
        "movie_planner.cli.OmdbClient.lookup",
        lambda self, **kw: MovieRatings(imdb="8.5/10", rotten_tomatoes="91%", metacritic="80"),
    )
    runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.imdb_rating == "8.5/10"
    assert entry.poster_url is None
    store.close()

    calls = {"n": 0}

    def lookup_with_poster(self: OmdbClient, **kw: object) -> MovieRatings:
        calls["n"] += 1
        return MovieRatings(
            imdb="8.5/10",
            rotten_tomatoes="91%",
            metacritic="80",
            poster="https://m.media-amazon.com/images/dune-poster.jpg",
        )

    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", lookup_with_poster)

    result = runner.invoke(app, ["--config", str(config_path), "sync", "refresh"])

    assert result.exit_code == 0, result.output
    assert calls["n"] == 1
    store = _store(config_path)
    (refreshed,) = store.list_entries()
    assert refreshed.poster_url == "https://m.media-amazon.com/images/dune-poster.jpg"
    store.close()


def test_refresh_force_refetches_entries_that_already_have_ratings(
    config_path: Path, calendar: FakeCalendar, omdb_match: None
) -> None:
    runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.imdb_rating == "8.5/10"
    store.close()

    calls = {"n": 0}

    def lookup(self: OmdbClient, **kw: object) -> MovieRatings:
        calls["n"] += 1
        return MovieRatings(imdb="9.0/10", rotten_tomatoes="91%", metacritic="80")

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("movie_planner.cli.OmdbClient.lookup", lookup)
        result = runner.invoke(app, ["--config", str(config_path), "sync", "refresh", "--force"])

    assert result.exit_code == 0, result.output
    assert calls["n"] == 1
    assert "1 metadata fetches" in result.output
    store = _store(config_path)
    (refreshed,) = store.list_entries()
    assert refreshed.imdb_rating == "9.0/10"
    store.close()


def test_refresh_force_respects_date_scoping(
    config_path: Path, calendar: FakeCalendar, omdb_match: None
) -> None:
    _log(config_path, "In Range", "2026-01-15")
    _log(config_path, "Out Of Range", "2026-02-15")

    calls = {"n": 0}

    def lookup(self: OmdbClient, **kw: object) -> MovieRatings:
        calls["n"] += 1
        return MovieRatings(imdb="9.0/10", rotten_tomatoes="91%", metacritic="80")

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("movie_planner.cli.OmdbClient.lookup", lookup)
        result = runner.invoke(
            app,
            [
                "--config",
                str(config_path),
                "sync",
                "refresh",
                "--force",
                "--date",
                "2026-01-15",
            ],
        )

    assert result.exit_code == 0, result.output
    assert calls["n"] == 1


def test_refresh_creates_event_for_a_never_synced_entry(
    config_path: Path, no_omdb_match: None
) -> None:
    runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )
    store = _store(config_path)
    (entry,) = store.list_entries()
    # A failed push during `log` now records a UID too (issue #246) -
    # what this test actually needs is "no real calendar event exists
    # yet", not literally caldav_uid is None, and `sync refresh` self-heals
    # either way since it goes through push_update for every entry.
    assert entry.caldav_uid is not None
    store.close()

    fake = FakeCalendar()
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(CalendarClient, "connect", classmethod(lambda cls, **kw: CalendarClient(fake)))
        result = runner.invoke(app, ["--config", str(config_path), "sync", "refresh"])

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    assert store.get_entry(entry.id).caldav_uid is not None
    store.close()


def test_refresh_reports_a_summary(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )

    result = runner.invoke(app, ["--config", str(config_path), "sync", "refresh"])

    assert result.exit_code == 0, result.output
    assert "1" in result.output


def test_refresh_with_no_entries_reports_nothing_to_do(config_path: Path) -> None:
    result = runner.invoke(app, ["--config", str(config_path), "sync", "refresh"])

    assert result.exit_code == 0, result.output
    assert "no entries" in result.output.lower()


def _log(config_path: Path, title: str, entry_date: str, *, venue: str | None = None) -> None:
    args = [
        "--config",
        str(config_path),
        "log",
        "--title",
        title,
        "--date",
        entry_date,
        "--medium",
        "cinema",
    ]
    if venue:
        args += ["--venue", venue]
    result = runner.invoke(app, args)
    assert result.exit_code == 0, result.output


def test_refresh_from_and_to_only_touches_entries_in_range(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    _log(config_path, "Before", "2025-12-31")
    _log(config_path, "Dune", "2026-01-15")
    _log(config_path, "After", "2026-02-01")

    calls = {"n": 0}

    def lookup(self: OmdbClient, **kw: object) -> MovieRatings | None:
        calls["n"] += 1
        return None

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("movie_planner.cli.OmdbClient.lookup", lookup)
        result = runner.invoke(
            app,
            [
                "--config",
                str(config_path),
                "sync",
                "refresh",
                "--from",
                "2026-01-01",
                "--to",
                "2026-01-31",
            ],
        )

    assert result.exit_code == 0, result.output
    assert "Refreshed 1 " in result.output
    assert calls["n"] == 1


def test_refresh_date_only_touches_that_single_day(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    _log(config_path, "Dune", "2026-01-15")
    _log(config_path, "Other Day", "2026-01-16")

    calls = {"n": 0}

    def lookup(self: OmdbClient, **kw: object) -> MovieRatings | None:
        calls["n"] += 1
        return None

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("movie_planner.cli.OmdbClient.lookup", lookup)
        result = runner.invoke(
            app,
            ["--config", str(config_path), "sync", "refresh", "--date", "2026-01-15"],
        )

    assert result.exit_code == 0, result.output
    assert "Refreshed 1 " in result.output
    assert calls["n"] == 1


def test_refresh_date_combined_with_from_is_rejected(config_path: Path) -> None:
    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "sync",
            "refresh",
            "--date",
            "2026-01-15",
            "--from",
            "2026-01-01",
        ],
    )

    assert result.exit_code != 0
    assert "--date" in result.output


def test_refresh_date_combined_with_to_is_rejected(config_path: Path) -> None:
    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "sync",
            "refresh",
            "--date",
            "2026-01-15",
            "--to",
            "2026-01-31",
        ],
    )

    assert result.exit_code != 0
    assert "--date" in result.output


def test_refresh_range_with_no_matching_entries_reports_nothing_to_do(
    config_path: Path,
) -> None:
    _log(config_path, "Dune", "2026-01-15")

    result = runner.invoke(
        app,
        ["--config", str(config_path), "sync", "refresh", "--date", "2026-06-01"],
    )

    assert result.exit_code == 0, result.output
    assert "no entries" in result.output.lower()


# --- config overrides: flags and env vars take precedence over the config
# file (rules/cli.md), except the CalDAV password, which never gets an
# override surface (kept config-file-only) ---


def test_db_path_flag_overrides_config_file(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None, tmp_path: Path
) -> None:
    override_db_path = tmp_path / "override.db"

    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "--db-path",
            str(override_db_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
            "--venue",
            "Grand Vista Cinema",
        ],
    )

    assert result.exit_code == 0, result.output
    store = Store(override_db_path)
    (entry,) = store.list_entries()
    assert entry.title == "Dune"
    store.close()


def test_db_path_env_var_overrides_config_file(
    config_path: Path,
    calendar: FakeCalendar,
    no_omdb_match: None,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    override_db_path = tmp_path / "override.db"
    monkeypatch.setenv("MOVIE_PLANNER_DB_PATH", str(override_db_path))

    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
            "--venue",
            "Grand Vista Cinema",
        ],
    )

    assert result.exit_code == 0, result.output
    store = Store(override_db_path)
    (entry,) = store.list_entries()
    assert entry.title == "Dune"
    store.close()


def test_caldav_url_flag_overrides_config_file(
    config_path: Path, no_omdb_match: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured: dict[str, str] = {}

    def fake_connect(cls: type[CalendarClient], /, **kw: str) -> CalendarClient:
        captured.update(kw)
        return CalendarClient(FakeCalendar())

    monkeypatch.setattr(CalendarClient, "connect", classmethod(fake_connect))

    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "--caldav-url",
            "https://override.example.com/calendars/movies/",
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
            "--venue",
            "Grand Vista Cinema",
        ],
    )

    assert result.exit_code == 0, result.output
    assert captured["url"] == "https://override.example.com/calendars/movies/"


def test_caldav_username_flag_overrides_config_file(
    config_path: Path, no_omdb_match: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured: dict[str, str] = {}

    def fake_connect(cls: type[CalendarClient], /, **kw: str) -> CalendarClient:
        captured.update(kw)
        return CalendarClient(FakeCalendar())

    monkeypatch.setattr(CalendarClient, "connect", classmethod(fake_connect))

    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "--caldav-username",
            "override-user",
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )

    assert result.exit_code == 0, result.output
    assert captured["username"] == "override-user"


def test_connect_calendar_passes_the_configured_username_and_password(
    config_path: Path, no_omdb_match: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    # config_path's own fixture data: username "moviewatcher", password
    # "secret" - _connect_calendar has to thread both through unchanged,
    # not just url.
    captured: dict[str, str] = {}

    def fake_connect(cls: type[CalendarClient], /, **kw: str) -> CalendarClient:
        captured.update(kw)
        return CalendarClient(FakeCalendar())

    monkeypatch.setattr(CalendarClient, "connect", classmethod(fake_connect))

    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )

    assert result.exit_code == 0, result.output
    assert captured["username"] == "moviewatcher"
    assert captured["password"] == "secret"


def test_omdb_api_key_flag_overrides_config_file(
    config_path: Path, calendar: FakeCalendar, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured: dict[str, str] = {}
    original_init = OmdbClient.__init__

    def capturing_init(
        self: OmdbClient, api_key: str, http_client: httpx.Client | None = None
    ) -> None:
        captured["api_key"] = api_key
        original_init(self, api_key, http_client)

    monkeypatch.setattr(OmdbClient, "__init__", capturing_init)
    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", lambda self, **kw: None)

    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "--omdb-api-key",
            "override-key",
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
            "--venue",
            "Grand Vista Cinema",
        ],
    )

    assert result.exit_code == 0, result.output
    assert captured["api_key"] == "override-key"


def test_log_fetches_trailer_when_tmdb_configured(
    config_path_with_tmdb: Path,
    calendar: FakeCalendar,
    omdb_match_with_imdb_id: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen_imdb_ids: list[str] = []

    def lookup(self: TmdbClient, *, imdb_id: str) -> TmdbMovieDetails | None:
        seen_imdb_ids.append(imdb_id)
        return TmdbMovieDetails(trailer_url="https://www.youtube.com/watch?v=8g18jFHCLXk")

    monkeypatch.setattr("movie_planner.cli.TmdbClient.lookup_movie_details", lookup)

    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path_with_tmdb),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
            "--venue",
            "Grand Vista Cinema",
        ],
    )

    assert result.exit_code == 0, result.output
    assert seen_imdb_ids == ["tt1160419"]
    store = _store(config_path_with_tmdb)
    (entry,) = store.list_entries()
    assert entry.trailer_url == "https://www.youtube.com/watch?v=8g18jFHCLXk"
    assert entry.caldav_uid is not None
    ical_text = calendar.events_by_uid[entry.caldav_uid].data
    assert "X-TRAILER-URL:https://www.youtube.com/watch?v=8g18jFHCLXk" in ical_text
    store.close()


def test_log_fetches_full_tmdb_details_when_configured(
    config_path_with_tmdb: Path,
    calendar: FakeCalendar,
    omdb_match_with_imdb_id: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    details = TmdbMovieDetails(
        trailer_url="https://www.youtube.com/watch?v=8g18jFHCLXk",
        actors="Timothée Chalamet, Rebecca Ferguson, Zendaya, Josh Brolin, Javier Bardem",
        collection="Dune Collection",
        certification="PG-13",
        homepage="https://www.dunemovie.com",
        keywords="desert, prophecy, sandworm",
        budget=165_000_000,
        popularity=245.318,
    )
    monkeypatch.setattr(
        "movie_planner.cli.TmdbClient.lookup_movie_details", lambda self, **kw: details
    )

    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path_with_tmdb),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
            "--venue",
            "Grand Vista Cinema",
        ],
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path_with_tmdb)
    (entry,) = store.list_entries()
    # TMDb's fuller cast/homepage override OMDb's shorter values.
    assert entry.actors == (
        "Timothée Chalamet, Rebecca Ferguson, Zendaya, Josh Brolin, Javier Bardem"
    )
    assert entry.website == "https://www.dunemovie.com"
    assert entry.collection == "Dune Collection"
    assert entry.certification == "PG-13"
    assert entry.keywords == "desert, prophecy, sandworm"
    assert entry.budget == 165_000_000
    assert entry.popularity == 245.318
    assert entry.caldav_uid is not None
    ical_text = calendar.events_by_uid[entry.caldav_uid].data
    assert "X-COLLECTION:Dune Collection" in ical_text
    assert "X-CERTIFICATION:PG-13" in ical_text
    assert r"X-KEYWORDS:desert\, prophecy\, sandworm" in ical_text
    assert "X-BUDGET:165000000" in ical_text
    assert "X-POPULARITY:245.318" in ical_text
    store.close()


def test_log_keeps_omdbs_actors_when_tmdb_has_no_cast(
    config_path_with_tmdb: Path,
    calendar: FakeCalendar,
    omdb_match_with_imdb_id: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # TMDb resolving the title but returning no cast (a thin TMDb entry)
    # must never blank out OMDb's own, shorter actors list.
    details = TmdbMovieDetails(actors=None)
    monkeypatch.setattr(
        "movie_planner.cli.TmdbClient.lookup_movie_details", lambda self, **kw: details
    )

    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path_with_tmdb),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
            "--venue",
            "Grand Vista Cinema",
        ],
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path_with_tmdb)
    (entry,) = store.list_entries()
    assert entry.actors == "Timothée Chalamet, Rebecca Ferguson, Zendaya"
    store.close()


def test_log_skips_trailer_lookup_without_tmdb_configured(
    config_path: Path, calendar: FakeCalendar, omdb_match_with_imdb_id: None
) -> None:
    """`config_path` (unlike `config_path_with_tmdb`) has no [tmdb] section -
    trailer lookup is simply skipped, not an error, and TmdbClient is never
    even constructed.
    """
    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
            "--venue",
            "Grand Vista Cinema",
        ],
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.trailer_url is None
    store.close()


def test_tmdb_api_key_flag_overrides_config_file(
    config_path_with_tmdb: Path, calendar: FakeCalendar, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured: dict[str, str] = {}
    original_init = TmdbClient.__init__

    def capturing_init(
        self: TmdbClient, api_key: str, http_client: httpx.Client | None = None
    ) -> None:
        captured["api_key"] = api_key
        original_init(self, api_key, http_client)

    monkeypatch.setattr(TmdbClient, "__init__", capturing_init)
    monkeypatch.setattr(
        "movie_planner.cli.TmdbClient.lookup_movie_details", lambda self, **kw: None
    )
    ratings = MovieRatings(imdb=None, rotten_tomatoes=None, metacritic=None, imdb_id="tt1160419")
    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", lambda self, **kw: ratings)

    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path_with_tmdb),
            "--tmdb-api-key",
            "override-tmdb-key",
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
            "--venue",
            "Grand Vista Cinema",
        ],
    )

    assert result.exit_code == 0, result.output
    assert captured["api_key"] == "override-tmdb-key"


def test_no_flag_or_env_override_exists_for_the_caldav_password() -> None:
    result = runner.invoke(app, ["--help"])

    assert result.exit_code == 0, result.output
    assert "--caldav-password" not in result.output


# --- sync pull: issue #235, task group 4 ---


def test_sync_pull_nothing_to_pull_when_calendar_matches_store(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )
    assert result.exit_code == 0, result.output

    result = runner.invoke(app, ["--config", str(config_path), "sync", "pull"])

    assert result.exit_code == 0, result.output
    assert "Nothing to pull" in result.output


def test_sync_pull_approved_new_candidate_creates_an_entry(
    config_path: Path, calendar: FakeCalendar
) -> None:
    ical = build_vevent(
        uid="web-uid-1",
        title="Arrival",
        entry_date=date(2026, 2, 1),
        start_time=None,
        end_time=None,
        venue="Grand Vista Cinema",
    )
    calendar.add_event(ical)

    result = runner.invoke(app, ["--config", str(config_path), "sync", "pull"], input="y\ncinema\n")

    assert result.exit_code == 0, result.output
    assert "Log this as a new entry? [y/N]: y\n" in result.output
    assert "Applied 1 of 1 candidates." in result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.title == "Arrival"
    assert entry.date == date(2026, 2, 1)
    assert entry.caldav_uid == "web-uid-1"
    venue = next(v for v in store.list_venues() if v.id == entry.venue_id)
    assert venue.name == "Grand Vista Cinema"
    medium = next(m for m in store.list_media() if m.id == entry.medium_id)
    assert medium.name == "cinema"
    assert medium.is_physical_place is True
    store.close()


def test_sync_pull_new_candidate_medium_defaults_to_cinema_when_venue_present(
    config_path: Path, calendar: FakeCalendar
) -> None:
    ical = build_vevent(
        uid="web-uid-2",
        title="Arrival",
        entry_date=date(2026, 2, 1),
        start_time=None,
        end_time=None,
        venue="Grand Vista Cinema",
    )
    calendar.add_event(ical)

    # Just accepting the default ("cinema") shown on the medium prompt.
    result = runner.invoke(app, ["--config", str(config_path), "sync", "pull"], input="y\n\n")

    assert result.exit_code == 0, result.output
    assert "Medium for this entry [cinema]: " in result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    medium = next(m for m in store.list_media() if m.id == entry.medium_id)
    assert medium.name == "cinema"
    store.close()


def test_sync_pull_new_candidate_no_venue_has_no_default_medium(
    config_path: Path, calendar: FakeCalendar
) -> None:
    ical = build_vevent(
        uid="web-uid-3",
        title="Some Netflix Movie",
        entry_date=date(2026, 2, 1),
        start_time=None,
        end_time=None,
        venue=None,
    )
    calendar.add_event(ical)

    result = runner.invoke(
        app, ["--config", str(config_path), "sync", "pull"], input="y\nnetflix\n"
    )

    assert result.exit_code == 0, result.output
    assert "Medium for this entry: " in result.output
    assert "Medium for this entry [cinema]:" not in result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    medium = next(m for m in store.list_media() if m.id == entry.medium_id)
    assert medium.name == "netflix"
    assert medium.is_physical_place is False
    store.close()


def test_sync_pull_approved_new_candidate_persists_every_parsed_field(
    config_path: Path, calendar: FakeCalendar
) -> None:
    ical = build_vevent(
        uid="web-uid-full",
        title="Arrival",
        entry_date=date(2026, 2, 1),
        start_time=time(19, 30),
        end_time=time(21, 45),
        venue="Grand Vista Cinema",
        extra_properties={
            "X-DIRECTOR": "Denis Villeneuve",
            "X-ACTORS": "Amy Adams",
            "X-GENRE": "Sci-Fi",
            "X-YEAR": "2016",
            "X-POSTER-URL": "https://example.com/poster.jpg",
            "X-ROW": "5",
            "X-SEAT": "12",
            "X-ROOM-TYPE": "IMAX",
        },
    )
    calendar.add_event(ical)

    result = runner.invoke(app, ["--config", str(config_path), "sync", "pull"], input="y\ncinema\n")

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.start_time == time(19, 30)
    assert entry.end_time == time(21, 45)
    assert entry.row == "5"
    assert entry.seat == "12"
    assert entry.room_type == "IMAX"
    assert entry.director == "Denis Villeneuve"
    assert entry.actors == "Amy Adams"
    assert entry.genre == "Sci-Fi"
    assert entry.release_year == 2016
    assert entry.poster_url == "https://example.com/poster.jpg"
    store.close()


def test_sync_pull_declined_new_candidate_creates_nothing(
    config_path: Path, calendar: FakeCalendar
) -> None:
    ical = build_vevent(
        uid="web-uid-4",
        title="Arrival",
        entry_date=date(2026, 2, 1),
        start_time=None,
        end_time=None,
        venue=None,
    )
    calendar.add_event(ical)

    result = runner.invoke(app, ["--config", str(config_path), "sync", "pull"], input="n\n")

    assert result.exit_code == 0, result.output
    assert "Log this as a new entry? [y/N]: n\n" in result.output
    assert "Applied 0 of 1 candidates." in result.output
    store = _store(config_path)
    assert store.list_entries() == []
    store.close()


def test_sync_pull_declined_candidate_is_offered_again_next_run(
    config_path: Path, calendar: FakeCalendar
) -> None:
    ical = build_vevent(
        uid="web-uid-5",
        title="Arrival",
        entry_date=date(2026, 2, 1),
        start_time=None,
        end_time=None,
        venue=None,
    )
    calendar.add_event(ical)

    first = runner.invoke(app, ["--config", str(config_path), "sync", "pull"], input="n\n")
    assert first.exit_code == 0, first.output

    second = runner.invoke(app, ["--config", str(config_path), "sync", "pull"], input="n\n")

    assert second.exit_code == 0, second.output
    assert "Arrival" in second.output


def test_sync_pull_approved_changed_candidate_updates_the_entry(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )
    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.caldav_uid is not None
    uid = entry.caldav_uid
    store.close()

    # movie-planner-web edited the title directly on the calendar.
    ical = build_vevent(
        uid=uid,
        title="Dune: Part One",
        entry_date=date(2026, 1, 1),
        start_time=None,
        end_time=None,
        venue=None,
    )
    calendar.events_by_uid[uid].data = ical

    result = runner.invoke(
        app, ["--config", str(config_path), "sync", "pull"], input="y\nnetflix\n"
    )

    assert result.exit_code == 0, result.output
    assert "Apply this change to the local store? [y/N]: y\n" in result.output
    assert "Applied 1 of 1 candidates." in result.output
    store = _store(config_path)
    (updated,) = store.list_entries()
    assert updated.title == "Dune: Part One"
    store.close()


def test_sync_pull_approved_changed_candidate_persists_every_parsed_field(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )
    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    uid = entry.caldav_uid
    assert uid is not None
    store.close()

    # movie-planner-web edited every field this covers directly on the
    # calendar - the venue is new (not yet in the local store), proving
    # _apply_changed_candidate's own get_or_create_venue call, not just
    # that venue_id gets threaded through.
    ical = build_vevent(
        uid=uid,
        title="Dune: Part Two",
        entry_date=date(2026, 3, 15),
        start_time=time(19, 30),
        end_time=time(21, 45),
        venue="Grand Vista Cinema",
        extra_properties={
            "X-DIRECTOR": "Denis Villeneuve",
            "X-ACTORS": "Zendaya",
            "X-GENRE": "Sci-Fi",
            "X-YEAR": "2024",
            "X-POSTER-URL": "https://example.com/poster2.jpg",
            "X-ROW": "9",
            "X-SEAT": "3",
            "X-ROOM-TYPE": "4DX",
        },
    )
    calendar.events_by_uid[uid].data = ical

    result = runner.invoke(
        app, ["--config", str(config_path), "sync", "pull"], input="y\nnetflix\n"
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (updated,) = store.list_entries()
    assert updated.title == "Dune: Part Two"
    assert updated.date == date(2026, 3, 15)
    assert updated.start_time == time(19, 30)
    assert updated.end_time == time(21, 45)
    assert updated.row == "9"
    assert updated.seat == "3"
    assert updated.room_type == "4DX"
    assert updated.director == "Denis Villeneuve"
    assert updated.actors == "Zendaya"
    assert updated.genre == "Sci-Fi"
    assert updated.release_year == 2024
    assert updated.poster_url == "https://example.com/poster2.jpg"
    venue = next(v for v in store.list_venues() if v.id == updated.venue_id)
    assert venue.name == "Grand Vista Cinema"
    store.close()


def test_sync_pull_declined_changed_candidate_leaves_entry_unchanged(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )
    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    uid = entry.caldav_uid
    assert uid is not None
    store.close()

    ical = build_vevent(
        uid=uid,
        title="Dune: Part One",
        entry_date=date(2026, 1, 1),
        start_time=None,
        end_time=None,
        venue=None,
    )
    calendar.events_by_uid[uid].data = ical

    result = runner.invoke(app, ["--config", str(config_path), "sync", "pull"], input="n\n")

    assert result.exit_code == 0, result.output
    assert "Applied 0 of 1 candidates." in result.output
    store = _store(config_path)
    (unchanged,) = store.list_entries()
    assert unchanged.title == "Dune"
    store.close()


def test_sync_pull_missing_x_property_diff_shown_as_unknown(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )
    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    uid = entry.caldav_uid
    assert uid is not None
    store.update_entry(entry.id, row="5", seat="17")
    store.close()

    # No X-ROW/X-SEAT on the re-pushed event at all.
    ical = build_vevent(
        uid=uid,
        title="Dune",
        entry_date=date(2026, 1, 1),
        start_time=None,
        end_time=None,
        venue=None,
    )
    calendar.events_by_uid[uid].data = ical

    result = runner.invoke(app, ["--config", str(config_path), "sync", "pull"], input="n\n")

    assert result.exit_code == 0, result.output
    assert "unknown" in result.output.lower()
    assert "'5'" in result.output


def test_sync_pull_approved_removed_candidate_deletes_the_entry(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )
    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    uid = entry.caldav_uid
    assert uid is not None
    store.close()
    del calendar.events_by_uid[uid]

    result = runner.invoke(
        app, ["--config", str(config_path), "sync", "pull"], input="y\nnetflix\n"
    )

    assert result.exit_code == 0, result.output
    assert f"Removed entry {entry.id}: 'Dune' ({entry.date}) - no longer on the calendar" in (
        result.output
    )
    assert "Remove this entry from the local store? [y/N]: y\n" in result.output
    assert "Applied 1 of 1 candidates." in result.output
    store = _store(config_path)
    assert store.list_entries() == []
    store.close()


def test_sync_pull_declined_removed_candidate_keeps_the_entry(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )
    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    uid = entry.caldav_uid
    assert uid is not None
    store.close()
    del calendar.events_by_uid[uid]

    result = runner.invoke(app, ["--config", str(config_path), "sync", "pull"], input="n\n")

    assert result.exit_code == 0, result.output
    assert "Applied 0 of 1 candidates." in result.output
    store = _store(config_path)
    (kept,) = store.list_entries()
    assert kept.id == entry.id
    store.close()


def test_sync_pull_does_not_write_to_the_store_when_no_candidates_are_approved(
    config_path: Path, calendar: FakeCalendar
) -> None:
    ical = build_vevent(
        uid="web-uid-6",
        title="Arrival",
        entry_date=date(2026, 2, 1),
        start_time=None,
        end_time=None,
        venue=None,
    )
    calendar.add_event(ical)

    result = runner.invoke(app, ["--config", str(config_path), "sync", "pull"], input="n\n")

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    assert store.list_entries() == []
    assert store.list_venues() == []
    assert store.list_media() == []
    store.close()


def test_list_and_show_do_not_touch_the_calendar(
    config_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """sync pull is the only command that reads the calendar back
    (task 4.4) - `list` never even connects to it.
    """

    def fail_connect(*args: object, **kwargs: object) -> None:
        raise AssertionError("list should never connect to the calendar")

    monkeypatch.setattr(CalendarClient, "connect", classmethod(fail_connect))

    result = runner.invoke(app, ["--config", str(config_path), "list"])

    assert result.exit_code == 0, result.output


# --- X-IMPORTER/X-IMPORTER-VERSION: issue #257 ---


def test_log_stamps_x_importer_and_version(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    from importlib.metadata import version

    result = runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.caldav_uid is not None
    ical_text = calendar.events_by_uid[entry.caldav_uid].data
    assert "X-IMPORTER:log" in ical_text
    assert f"X-IMPORTER-VERSION:{version('movie-planner')}" in ical_text
    store.close()


def test_import_csv_stamps_x_importer_with_the_format(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None, tmp_path: Path
) -> None:
    csv_path = tmp_path / "movies.csv"
    csv_path.write_text("title,date,medium\nDune,2026-01-01,cinema\n")

    result = runner.invoke(app, ["--config", str(config_path), "import", str(csv_path)])

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.caldav_uid is not None
    ical_text = calendar.events_by_uid[entry.caldav_uid].data
    assert "X-IMPORTER:import:csv" in ical_text
    store.close()


def test_update_stamps_x_importer(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )
    store = _store(config_path)
    (entry,) = store.list_entries()
    store.close()

    result = runner.invoke(
        app, ["--config", str(config_path), "update", str(entry.id), "--title", "Dune Part Two"]
    )

    assert result.exit_code == 0, result.output
    assert entry.caldav_uid is not None
    ical_text = calendar.events_by_uid[entry.caldav_uid].data
    assert "X-IMPORTER:update" in ical_text


def test_refresh_stamps_x_importer_on_the_repush(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    # `sync refresh` re-pushes an already-synced entry through
    # _finalize_entry's update branch (_push_update_or_warn), a
    # different importer value and a different call site from `log`'s
    # own create push above.
    runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.caldav_uid is not None
    store.close()

    result = runner.invoke(app, ["--config", str(config_path), "sync", "refresh"])

    assert result.exit_code == 0, result.output
    ical_text = calendar.events_by_uid[entry.caldav_uid].data
    assert "X-IMPORTER:sync-refresh" in ical_text


# --- --verbose: issue #258 ---


def test_help_documents_verbose_once_at_the_top_level() -> None:
    top_level = runner.invoke(app, ["--help"])
    subcommand = runner.invoke(app, ["log", "--help"])

    assert "--verbose" in top_level.stdout
    assert "--verbose" not in subcommand.stdout


def _log_args(config_path: Path) -> list[str]:
    return [
        "--config",
        str(config_path),
        "log",
        "--title",
        "Dune",
        "--date",
        "2026-01-01",
        "--medium",
        "cinema",
    ]


def test_verbose_does_not_change_stdout(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    plain = runner.invoke(app, _log_args(config_path))
    store = _store(config_path)
    store.delete_entry(store.list_entries()[0].id)
    store.close()

    verbose = runner.invoke(app, ["--verbose", *_log_args(config_path)])

    assert plain.exit_code == verbose.exit_code == 0
    assert plain.stdout == verbose.stdout


def test_verbose_prints_the_calendar_payload_and_duplicate_check_to_stderr(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    # OMDb/TMDb debug logging is covered directly against the real HTTP
    # layer in test_omdb.py/test_tmdb.py - the no_omdb_match fixture here
    # replaces OmdbClient.lookup wholesale, bypassing that logging, so
    # this only checks the two paths this fixture setup can actually
    # exercise: the calendar push and duplicate detection.
    result = runner.invoke(app, ["--verbose", *_log_args(config_path)])

    assert result.exit_code == 0, result.output
    assert "BEGIN:VCALENDAR" in result.stderr
    assert "no duplicate found" in result.stderr


def test_without_verbose_nothing_is_printed_to_stderr(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    result = runner.invoke(app, _log_args(config_path))

    assert result.exit_code == 0, result.output
    assert result.stderr == ""


def test_configure_logging_verbose_formats_a_debug_record_as_the_bare_message(
    capsys: pytest.CaptureFixture[str],
) -> None:
    import logging

    from movie_planner.cli import _configure_logging

    logger = logging.getLogger("movie_planner")
    try:
        _configure_logging(True)
        assert logger.level == logging.DEBUG
        assert logger.propagate is False
        logger.debug("hello from the debug handler")
    finally:
        _configure_logging(False)

    captured = capsys.readouterr()
    assert captured.err == "hello from the debug handler\n"


def test_configure_logging_not_verbose_clears_handlers_and_propagates(
    capsys: pytest.CaptureFixture[str],
) -> None:
    import logging

    from movie_planner.cli import _configure_logging

    logger = logging.getLogger("movie_planner")
    try:
        _configure_logging(True)  # dirty the state first
        _configure_logging(False)
        assert logger.handlers == []
        assert logger.level == logging.WARNING
        assert logger.propagate is True
        logger.warning("should propagate to the root logger's own handling")
    finally:
        _configure_logging(False)

    # Nothing of movie_planner's own writes it directly to stderr any more -
    # a handler-less, propagating logger is root's problem now, not this
    # one's own StreamHandler(sys.stderr).
    captured = capsys.readouterr()
    assert "should propagate" not in captured.err


# --- activity: issue #276 ---


def test_activity_shows_a_logged_entry(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    runner.invoke(app, _log_args(config_path))

    result = runner.invoke(app, ["--config", str(config_path), "activity"])

    assert result.exit_code == 0, result.output
    assert "create" in result.output
    assert "Dune" in result.output


def test_activity_shows_field_changes_on_an_update(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    runner.invoke(app, _log_args(config_path))
    store = _store(config_path)
    (entry,) = store.list_entries()
    store.close()

    runner.invoke(
        app, ["--config", str(config_path), "update", str(entry.id), "--title", "Dune Part Two"]
    )

    result = runner.invoke(app, ["--config", str(config_path), "activity"])

    assert result.exit_code == 0, result.output
    assert "update" in result.output
    assert "Dune" in result.output
    assert "Dune Part Two" in result.output


def test_activity_shows_a_delete(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    runner.invoke(app, _log_args(config_path))
    store = _store(config_path)
    (entry,) = store.list_entries()
    store.close()

    runner.invoke(app, ["--config", str(config_path), "delete", str(entry.id)])

    result = runner.invoke(app, ["--config", str(config_path), "activity"])

    assert result.exit_code == 0, result.output
    assert "delete" in result.output


def test_activity_empty_says_so(config_path: Path) -> None:
    result = runner.invoke(app, ["--config", str(config_path), "activity"])

    assert result.exit_code == 0, result.output
    assert "no activity" in result.output.lower()


# --- private helpers exercised directly: pure/isolated logic the CLI-level
# tests above can't reach a mutation of on their own (mutmut gaps, #290) ---


def test_format_activity_formats_the_header_and_diff_exactly() -> None:
    from datetime import datetime

    from movie_planner.cli import _format_activity
    from movie_planner.store import ActivityLogEntry

    activity_entry = ActivityLogEntry(
        id=1,
        action="update",
        entry_id=7,
        entry_title="Dune",
        changes={"title": ("Dune", "Dune Part Two"), "notes": (None, "great")},
        created_at=datetime(2026, 1, 1, 12, 30, 45),
    )

    result = _format_activity(activity_entry)

    assert result == (
        "[1] 2026-01-01T12:30:45 update #7 'Dune': "
        "title: 'Dune' -> 'Dune Part Two', notes: None -> 'great'"
    )


def test_format_time_range_with_only_a_start_time() -> None:
    from movie_planner.calendar_pull import ParsedEvent
    from movie_planner.cli import _format_time_range

    parsed = ParsedEvent(
        uid="u1",
        title="Dune",
        date=date(2026, 1, 1),
        start_time=time(19, 30),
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

    assert _format_time_range(parsed) == " 19:30"


def test_format_time_range_with_a_start_and_end_time() -> None:
    from movie_planner.calendar_pull import ParsedEvent
    from movie_planner.cli import _format_time_range

    parsed = ParsedEvent(
        uid="u1",
        title="Dune",
        date=date(2026, 1, 1),
        start_time=time(19, 30),
        end_time=time(21, 45),
        venue_name=None,
        director=None,
        actors=None,
        genre=None,
        release_year=None,
        poster_url=None,
        row=None,
        seat=None,
    )

    assert _format_time_range(parsed) == " 19:30-21:45"


def test_format_time_range_with_neither_time() -> None:
    from movie_planner.calendar_pull import ParsedEvent
    from movie_planner.cli import _format_time_range

    parsed = ParsedEvent(
        uid="u1",
        title="Dune",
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

    assert _format_time_range(parsed) == ""


def test_describe_new_candidate_without_a_venue() -> None:
    from movie_planner.calendar_pull import ParsedEvent
    from movie_planner.cli import _describe_new_candidate

    parsed = ParsedEvent(
        uid="u1",
        title="Dune",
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

    assert _describe_new_candidate(parsed) == "New entry: 'Dune' on 2026-01-01"


def test_describe_new_candidate_with_a_venue() -> None:
    from movie_planner.calendar_pull import ParsedEvent
    from movie_planner.cli import _describe_new_candidate

    parsed = ParsedEvent(
        uid="u1",
        title="Dune",
        date=date(2026, 1, 1),
        start_time=None,
        end_time=None,
        venue_name="Grand Vista Cinema",
        director=None,
        actors=None,
        genre=None,
        release_year=None,
        poster_url=None,
        row=None,
        seat=None,
    )

    assert _describe_new_candidate(parsed) == "New entry: 'Dune' on 2026-01-01 @ Grand Vista Cinema"


def test_format_diff_value_none_is_rendered_as_unknown() -> None:
    from movie_planner.cli import _format_diff_value

    assert _format_diff_value(None) == "unknown"


def test_format_diff_value_non_none_uses_repr() -> None:
    from movie_planner.cli import _format_diff_value

    assert _format_diff_value("Dune") == "'Dune'"


def test_describe_changed_candidate_formats_every_diff_line() -> None:
    from movie_planner.calendar_pull import ChangedCandidate, FieldDiff, ParsedEvent
    from movie_planner.cli import _describe_changed_candidate
    from movie_planner.store import Entry

    entry = Entry(id=3, title="Dune", date=date(2026, 1, 1), medium_id=1)
    parsed = ParsedEvent(
        uid="u1",
        title="Dune: Part One",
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
    candidate = ChangedCandidate(
        entry=entry,
        parsed=parsed,
        diffs=[
            FieldDiff(field="title", stored="Dune", calendar="Dune: Part One"),
            FieldDiff(field="row", stored=None, calendar="5"),
        ],
    )

    result = _describe_changed_candidate(candidate)

    assert result == (
        "Changed entry 3: 'Dune'\n  title: 'Dune' -> 'Dune: Part One'\n  row: unknown -> '5'"
    )


def test_fetch_poster_bytes_requests_with_redirects_and_a_ten_second_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from movie_planner.cli import _fetch_poster_bytes

    class _FakeResponse:
        def __init__(self) -> None:
            self.content = b"poster-bytes"
            self.raise_for_status_called = False

        def raise_for_status(self) -> None:
            self.raise_for_status_called = True

    fake_response = _FakeResponse()
    calls: dict[str, object] = {}

    def fake_get(url: str, **kwargs: object) -> _FakeResponse:
        calls["url"] = url
        calls["kwargs"] = kwargs
        return fake_response

    monkeypatch.setattr("movie_planner.cli.httpx.get", fake_get)

    result = _fetch_poster_bytes("https://example.com/poster.jpg")

    assert calls["url"] == "https://example.com/poster.jpg"
    assert calls["kwargs"] == {
        "follow_redirects": True,
        "timeout": 10,
        "headers": USER_AGENT_HEADER,
    }
    assert fake_response.raise_for_status_called is True
    assert result == b"poster-bytes"


def test_poster_url_for_falls_back_to_a_live_omdb_lookup_by_imdb_id(
    config_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # `show` normally never reaches this path (the poster URL is already
    # cached on the entry from `log`'s own fetch) - `_fetch_poster_bytes`
    # is what's monkeypatched away there. This exercises the fallback
    # live lookup itself directly.
    from movie_planner.cli import _poster_url_for

    store = _store(config_path)
    medium = store.add_medium("cinema", is_physical_place=True)
    entry = store.create_entry(title="Dune", date=date(2026, 1, 1), medium_id=medium.id)
    entry = store.update_entry(entry.id, imdb_url="https://www.imdb.com/title/tt1160419/")
    cfg = config_module.load_config(config_path)
    store.close()

    captured: dict[str, object] = {}

    class _SpyClient(OmdbClient):
        def __init__(self, api_key: str) -> None:
            captured["api_key"] = api_key
            super().__init__(api_key)

        def lookup(self, **kw: object) -> MovieRatings:
            captured["imdb_id"] = kw["imdb_id"]
            return MovieRatings(
                imdb="8.5/10",
                rotten_tomatoes=None,
                metacritic=None,
                poster="https://example.com/poster.jpg",
            )

    monkeypatch.setattr("movie_planner.cli.OmdbClient", _SpyClient)

    result = _poster_url_for(cfg, entry)

    assert result == "https://example.com/poster.jpg"
    assert captured["api_key"] == "test-key"
    assert captured["imdb_id"] == "tt1160419"


@pytest.mark.parametrize(
    "failure",
    [
        httpx.ConnectError("unreachable"),
        httpx.HTTPStatusError(
            "500", request=httpx.Request("GET", "https://example.com"), response=httpx.Response(500)
        ),
    ],
)
def test_poster_url_for_gives_no_poster_when_the_omdb_lookup_fails(
    config_path: Path, monkeypatch: pytest.MonkeyPatch, failure: httpx.HTTPError
) -> None:
    from movie_planner.cli import _poster_url_for

    store = _store(config_path)
    medium = store.add_medium("cinema", is_physical_place=True)
    entry = store.create_entry(title="Dune", date=date(2026, 1, 1), medium_id=medium.id)
    entry = store.update_entry(entry.id, imdb_url="https://www.imdb.com/title/tt1160419/")
    cfg = config_module.load_config(config_path)
    store.close()

    def _fail(self: OmdbClient, **kw: object) -> MovieRatings:
        raise failure

    monkeypatch.setattr(OmdbClient, "lookup", _fail)

    assert _poster_url_for(cfg, entry) is None


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        ("y\n", True),
        ("Y\n", True),
        ("yes\n", True),
        ("YES\n", True),
        ("n\n", False),
        ("no\n", False),
        ("\n", False),
        ("maybe\n", False),
    ],
)
def test_confirm_via_tty_interprets_the_typed_answer(
    monkeypatch: pytest.MonkeyPatch, answer: str, expected: bool
) -> None:
    from movie_planner.cli import _confirm_via_tty

    class _FakeTty:
        def __init__(self, mode: str) -> None:
            self.mode = mode

        def __enter__(self) -> _FakeTty:
            return self

        def __exit__(self, *exc: object) -> None:
            return None

        def write(self, _: str) -> None:
            pass

        def flush(self) -> None:
            pass

        def readline(self) -> str:
            return answer

    monkeypatch.setattr("builtins.open", lambda path, mode="r": _FakeTty(mode))

    assert _confirm_via_tty("Proceed?") is expected


def test_confirm_via_tty_writes_the_exact_prompt_to_dev_tty(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from movie_planner.cli import _confirm_via_tty

    calls: list[tuple[str, str]] = []
    written: list[str] = []

    class _FakeTty:
        def __init__(self, mode: str) -> None:
            self.mode = mode

        def __enter__(self) -> _FakeTty:
            return self

        def __exit__(self, *exc: object) -> None:
            return None

        def write(self, s: str) -> None:
            written.append(s)

        def flush(self) -> None:
            pass

        def readline(self) -> str:
            return "y\n"

    def fake_open(path: str, mode: str = "r") -> _FakeTty:
        calls.append((path, mode))
        return _FakeTty(mode)

    monkeypatch.setattr("builtins.open", fake_open)

    _confirm_via_tty("Apply this change?")

    assert calls == [("/dev/tty", "r"), ("/dev/tty", "w")]
    assert written == ["Apply this change? [y/N] "]


def test_confirm_via_tty_no_controlling_terminal_exits_with_a_clear_message(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import typer

    from movie_planner.cli import _confirm_via_tty

    def fake_open(path: str, mode: str = "r") -> None:
        raise OSError("no such device")

    monkeypatch.setattr("builtins.open", fake_open)

    with pytest.raises(typer.Exit) as exc_info:
        _confirm_via_tty("Proceed?")

    assert exc_info.value.exit_code == 1
    captured = capsys.readouterr()
    assert (
        captured.out
        == "No controlling terminal available to confirm. Pass --yes to skip confirmation.\n"
    )


def test_confirm_from_stdin_delegates_to_confirm_via_tty(monkeypatch: pytest.MonkeyPatch) -> None:
    from movie_planner.cli import _confirm

    captured: dict[str, object] = {}

    def fake_confirm_via_tty(message: str) -> bool:
        captured["message"] = message
        return True

    monkeypatch.setattr("movie_planner.cli._confirm_via_tty", fake_confirm_via_tty)

    result = _confirm("Proceed?", from_stdin=True)

    assert result is True
    assert captured["message"] == "Proceed?"


def test_confirm_not_from_stdin_delegates_to_typer_confirm(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from movie_planner.cli import _confirm

    captured: dict[str, object] = {}

    def fake_confirm(message: str, **kw: object) -> bool:
        captured["message"] = message
        return True

    monkeypatch.setattr("movie_planner.cli.typer.confirm", fake_confirm)

    result = _confirm("Proceed?", from_stdin=False)

    assert result is True
    assert captured["message"] == "Proceed?"


def test_fetch_tmdb_details_or_warn_skips_without_a_tmdb_api_key(
    config_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # `not cfg.tmdb_api_key or not entry.imdb_url` - a *missing tmdb key
    # alone* has to skip too, not only "neither is known".
    from movie_planner.cli import _fetch_tmdb_details_or_warn

    constructed = {"called": False}

    class _SpyClient:
        def __init__(self, api_key: str) -> None:
            constructed["called"] = True

        def lookup_movie_details(self, **kw: object) -> None:
            return None

    monkeypatch.setattr("movie_planner.cli.TmdbClient", _SpyClient)

    store = _store(config_path)
    cfg = config_module.load_config(config_path)
    medium = store.add_medium("cinema", is_physical_place=True)
    entry = store.create_entry(title="Dune", date=date(2026, 1, 1), medium_id=medium.id)
    entry = store.update_entry(entry.id, imdb_url="https://www.imdb.com/title/tt1160419/")

    result = _fetch_tmdb_details_or_warn(cfg, store, entry)

    assert result == entry
    assert constructed["called"] is False
    store.close()


# --- purge: issue #405 ---


def _calendar_with_events(calendar: FakeCalendar, *uids: str) -> None:

    for uid in uids:
        calendar.events_by_uid[uid] = FakeEvent(data=uid)


def _purge(config_path: Path, *args: str, input: str | None = None):  # type: ignore[no-untyped-def]
    return runner.invoke(app, ["--config", str(config_path), "purge", *args], input=input)


def test_purge_with_yes_deletes_every_event(config_path: Path, calendar: FakeCalendar) -> None:
    _calendar_with_events(calendar, "a", "b")

    result = _purge(config_path, "--yes")

    assert result.exit_code == 0, result.output
    assert all(e.deleted for e in calendar.events_by_uid.values())
    assert "Deleted 2 events" in result.output


def test_purge_asks_for_the_word_and_deletes_when_it_is_typed(
    config_path: Path, calendar: FakeCalendar, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("movie_planner.cli._is_interactive", lambda: True)
    _calendar_with_events(calendar, "a")

    result = _purge(config_path, input="DELETE\n")

    assert result.exit_code == 0, result.output
    assert calendar.events_by_uid["a"].deleted


@pytest.mark.parametrize("answer", ["delete\n", "yes\n", "\n", "nope\n"])
def test_purge_deletes_nothing_for_any_other_answer(
    config_path: Path,
    calendar: FakeCalendar,
    monkeypatch: pytest.MonkeyPatch,
    answer: str,
) -> None:
    monkeypatch.setattr("movie_planner.cli._is_interactive", lambda: True)
    _calendar_with_events(calendar, "a")

    result = _purge(config_path, input=answer)

    assert result.exit_code != 0
    assert not calendar.events_by_uid["a"].deleted


def test_purge_refuses_without_a_terminal_or_yes(config_path: Path, calendar: FakeCalendar) -> None:
    _calendar_with_events(calendar, "a")

    result = _purge(config_path)

    assert result.exit_code != 0
    assert "--yes" in result.output
    assert not calendar.events_by_uid["a"].deleted


def test_purge_exits_non_zero_when_some_events_fail(
    config_path: Path, calendar: FakeCalendar
) -> None:
    from test_calendar_sync import _FailingEvent

    _calendar_with_events(calendar, "ok")
    calendar.events_by_uid["bad"] = _FailingEvent(data="bad")

    result = _purge(config_path, "--yes")

    assert result.exit_code != 0
    assert "Deleted 1 event" in result.output
    assert "1 failed" in result.output
    assert calendar.events_by_uid["ok"].deleted


def test_purge_leaves_local_entries_alone(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None
) -> None:
    runner.invoke(
        app,
        [
            "--config",
            str(config_path),
            "log",
            "--title",
            "Dune",
            "--date",
            "2026-01-01",
            "--medium",
            "cinema",
        ],
    )

    _purge(config_path, "--yes")

    store = _store(config_path)
    assert len(store.list_entries()) == 1
    store.close()


_FRESH = MovieRatings(
    imdb="8.5/10",
    rotten_tomatoes="91%",
    metacritic="80",
    imdb_id="tt9999999",
    plot="OMDb's plot",
    awards="OMDb awards",
)


def _log_with_edited_plot(config_path: Path) -> int:
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("movie_planner.cli.OmdbClient.lookup", lambda self, **kw: None)
        _log(config_path, "Dune", "2026-01-01")
    store = _store(config_path)
    (entry,) = store.list_entries()
    store.update_entry(entry.id, plot="My own synopsis", imdb_url="https://www.imdb.com/title/tt1/")
    store.close()
    return entry.id


@pytest.mark.parametrize("flag", [["--refresh-metadata"], ["--imdb-id", "tt9999999"]])
def test_update_replaces_an_entrys_values_when_asked_for_a_fresh_copy(
    config_path: Path, calendar: FakeCalendar, monkeypatch: pytest.MonkeyPatch, flag: list[str]
) -> None:
    entry_id = _log_with_edited_plot(config_path)
    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", lambda self, **kw: _FRESH)

    result = runner.invoke(app, ["--config", str(config_path), "update", str(entry_id), *flag])

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    entry = store.get_entry(entry_id)
    assert (entry.plot, entry.imdb_url) == (
        "OMDb's plot",
        "https://www.imdb.com/title/tt9999999/",
    )
    store.close()


def test_a_plain_sync_refresh_fills_gaps_and_a_forced_one_replaces(
    config_path: Path, calendar: FakeCalendar, monkeypatch: pytest.MonkeyPatch
) -> None:
    entry_id = _log_with_edited_plot(config_path)
    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", lambda self, **kw: _FRESH)

    plain = runner.invoke(app, ["--config", str(config_path), "sync", "refresh"])

    assert plain.exit_code == 0, plain.output
    store = _store(config_path)
    entry = store.get_entry(entry_id)
    assert (entry.plot, entry.awards, entry.imdb_url) == (
        "My own synopsis",
        "OMDb awards",
        "https://www.imdb.com/title/tt1/",
    )
    store.close()

    forced = runner.invoke(app, ["--config", str(config_path), "sync", "refresh", "--force"])

    assert forced.exit_code == 0, forced.output
    store = _store(config_path)
    assert store.get_entry(entry_id).plot == "OMDb's plot"
    store.close()


_TMDB_DETAILS = TmdbMovieDetails(
    trailer_url="https://www.youtube.com/watch?v=tmdb",
    actors="TMDb cast",
    collection="TMDb collection",
    homepage="https://tmdb.example",
    budget=1,
)


def _log_with_edited_tmdb_fields(config_path: Path) -> int:
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("movie_planner.cli.OmdbClient.lookup", lambda self, **kw: None)
        _log(config_path, "Dune", "2026-01-01")
    store = _store(config_path)
    (entry,) = store.list_entries()
    store.update_entry(
        entry.id, actors="My cast", website="https://mine.example", trailer_url="https://mine"
    )
    store.close()
    return entry.id


def test_a_plain_refresh_keeps_edited_tmdb_fields_and_fills_the_empty_ones(
    config_path_with_tmdb: Path,
    calendar: FakeCalendar,
    omdb_match_with_imdb_id: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    entry_id = _log_with_edited_tmdb_fields(config_path_with_tmdb)
    monkeypatch.setattr(
        "movie_planner.cli.TmdbClient.lookup_movie_details", lambda self, **kw: _TMDB_DETAILS
    )

    result = runner.invoke(app, ["--config", str(config_path_with_tmdb), "sync", "refresh"])

    assert result.exit_code == 0, result.output
    store = _store(config_path_with_tmdb)
    entry = store.get_entry(entry_id)
    assert (entry.actors, entry.website, entry.trailer_url) == (
        "My cast",
        "https://mine.example",
        "https://mine",
    )
    assert (entry.collection, entry.budget) == ("TMDb collection", 1)
    store.close()


def test_a_refresh_that_overwrites_replaces_the_tmdb_fields_too(
    config_path_with_tmdb: Path,
    calendar: FakeCalendar,
    omdb_match_with_imdb_id: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    entry_id = _log_with_edited_tmdb_fields(config_path_with_tmdb)
    monkeypatch.setattr(
        "movie_planner.cli.TmdbClient.lookup_movie_details", lambda self, **kw: _TMDB_DETAILS
    )

    result = runner.invoke(
        app,
        ["--config", str(config_path_with_tmdb), "update", str(entry_id), "--refresh-metadata"],
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path_with_tmdb)
    entry = store.get_entry(entry_id)
    assert (entry.actors, entry.website, entry.trailer_url) == (
        "TMDb cast",
        "https://tmdb.example",
        "https://www.youtube.com/watch?v=tmdb",
    )


def _refusing_lookup(calls: dict[str, int]) -> Callable[..., MovieRatings | None]:
    def lookup(self: OmdbClient, **kw: object) -> MovieRatings | None:
        calls["n"] += 1
        raise OmdbRefusedError("Request limit reached!")

    return lookup


def test_sync_refresh_stops_asking_omdb_after_a_refusal_but_still_pushes(
    config_path: Path, calendar: FakeCalendar, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("movie_planner.cli.OmdbClient.lookup", lambda self, **kw: None)
        for day, title in (("01", "Dune"), ("02", "Arrival"), ("03", "Heat")):
            _log(config_path, title, f"2026-01-{day}")
    seeded = _store(config_path)
    for seeded_entry in seeded.list_entries():
        seeded.update_entry(seeded_entry.id, omdb_last_no_match=None)
    seeded.close()
    calls = {"n": 0}
    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", _refusing_lookup(calls))

    result = runner.invoke(app, ["--config", str(config_path), "sync", "refresh"])

    assert result.exit_code == 0, result.output
    assert calls["n"] == 1
    assert "OMDb refused the request: Request limit reached!" in result.output
    assert "Stopped looking up OMDb after 0 of 3" in result.output
    store = _store(config_path)
    entries = store.list_entries()
    assert [e.omdb_last_no_match for e in entries] == [None, None, None]
    assert all(e.caldav_uid is not None for e in entries)
    store.close()


def test_import_stops_asking_omdb_after_a_refusal_but_still_imports(
    config_path: Path, calendar: FakeCalendar, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = {"n": 0}
    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", _refusing_lookup(calls))
    csv_path = tmp_path / "movies.csv"
    csv_path.write_text("title,date,medium\nDune,2026-01-01,cinema\nArrival,2026-01-02,cinema\n")

    result = runner.invoke(app, ["--config", str(config_path), "import", str(csv_path)])

    assert result.exit_code == 0, result.output
    assert calls["n"] == 1
    assert "Stopped looking up OMDb after 0 of 2" in result.output
    store = _store(config_path)
    assert len(store.list_entries()) == 2
    assert all(e.caldav_uid is not None for e in store.list_entries())
    store.close()


def test_log_carries_on_without_metadata_when_omdb_refuses(
    config_path: Path, calendar: FakeCalendar, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = {"n": 0}
    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", _refusing_lookup(calls))

    _log(config_path, "Dune", "2026-01-01")

    store = _store(config_path)
    (entry,) = store.list_entries()
    assert (entry.imdb_rating, entry.omdb_last_no_match) == (None, None)
    assert entry.caldav_uid is not None
    store.close()


def _match_then_refuse(calls: dict[str, int]) -> Callable[..., MovieRatings | None]:
    def lookup(self: OmdbClient, **kw: object) -> MovieRatings | None:
        calls["n"] += 1
        if calls["n"] > 1:
            raise OmdbRefusedError("Request limit reached!")
        return MovieRatings(imdb="8.5/10", rotten_tomatoes="91%", metacritic="80")

    return lookup


def test_sync_refresh_reports_how_far_it_got_and_finalises_each_entry_once(
    config_path: Path, calendar: FakeCalendar, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("movie_planner.cli.OmdbClient.lookup", lambda self, **kw: None)
        for day, title in (("01", "Dune"), ("02", "Arrival"), ("03", "Heat")):
            _log(config_path, title, f"2026-01-{day}")
    calls = {"n": 0}
    pushed: list[str] = []
    original = cli_module._push_update_or_warn

    def counting_push(cfg: object, store: Store, entry: Entry, **kw: object) -> bool:
        pushed.append(entry.title)
        return original(cfg, store, entry, **kw)  # type: ignore[arg-type]

    monkeypatch.setattr("movie_planner.cli._push_update_or_warn", counting_push)
    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", _match_then_refuse(calls))

    result = runner.invoke(app, ["--config", str(config_path), "sync", "refresh"])

    assert result.exit_code == 0, result.output
    assert calls["n"] == 2
    assert (
        "Stopped looking up OMDb after 1 of 3; the remaining 2 were not looked up." in result.output
    )
    assert sorted(pushed) == ["Arrival", "Dune", "Heat"]


def test_import_reports_how_far_it_got_and_finalises_each_entry_once(
    config_path: Path, calendar: FakeCalendar, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = {"n": 0}
    pushed: list[str] = []
    original = cli_module._push_new_or_warn

    def counting_push(cfg: object, store: Store, entry: Entry, **kw: object) -> Entry:
        pushed.append(entry.title)
        return original(cfg, store, entry, **kw)  # type: ignore[arg-type]

    monkeypatch.setattr("movie_planner.cli._push_new_or_warn", counting_push)
    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", _match_then_refuse(calls))
    csv_path = tmp_path / "movies.csv"
    csv_path.write_text(
        "title,date,medium\nDune,2026-01-01,cinema\nArrival,2026-01-02,cinema\n"
        "Heat,2026-01-03,cinema\n"
    )

    result = runner.invoke(app, ["--config", str(config_path), "import", str(csv_path)])

    assert result.exit_code == 0, result.output
    assert calls["n"] == 2
    assert (
        "Stopped looking up OMDb after 1 of 3; the remaining 2 were not looked up." in result.output
    )
    assert sorted(pushed) == ["Arrival", "Dune", "Heat"]


def test_log_and_update_say_why_there_is_no_metadata_when_omdb_refuses(
    config_path: Path, calendar: FakeCalendar, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = {"n": 0}
    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", _refusing_lookup(calls))

    logged = runner.invoke(
        app,
        ["--config", str(config_path), "log", "--title", "Dune", "--date", "2026-01-01",
         "--medium", "cinema"],
    )  # fmt: skip
    store = _store(config_path)
    (entry,) = store.list_entries()
    store.close()
    updated = runner.invoke(
        app, ["--config", str(config_path), "update", str(entry.id), "--refresh-metadata"]
    )

    for result in (logged, updated):
        assert result.exit_code == 0, result.output
        assert (
            "Warning: could not fetch ratings: OMDb refused the request: Request limit reached!"
            in result.output
        )


def test_show_skips_the_poster_when_omdb_refuses(
    config_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from movie_planner.cli import _poster_url_for

    store = _store(config_path)
    medium = store.add_medium("cinema", is_physical_place=True)
    entry = store.create_entry(title="Dune", date=date(2026, 1, 1), medium_id=medium.id)
    entry = store.update_entry(entry.id, imdb_url="https://www.imdb.com/title/tt1160419/")
    cfg = config_module.load_config(config_path)
    store.close()
    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", _refusing_lookup({"n": 0}))

    assert _poster_url_for(cfg, entry) is None


# --- sync refresh leaves out titles OMDb answered without completing: issue #458 ---


def _log_dune_without_metadata(config_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", lambda self, **kw: None)
    runner.invoke(
        app,
        ["--config", str(config_path), "log", "--title", "Dune", "--date", "2026-01-01"]
        + ["--medium", "cinema"],
    )


def _count_lookups(monkeypatch: pytest.MonkeyPatch, answer: MovieRatings | None) -> dict[str, int]:
    calls = {"n": 0}

    def lookup(self: OmdbClient, **kw: object) -> MovieRatings | None:
        calls["n"] += 1
        return answer

    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", lookup)
    return calls


# What OMDb says for a film it knows but has no poster or plot for.
_THIN_ANSWER = MovieRatings(imdb="6.0/10", rotten_tomatoes=None, metacritic=None)


def test_refresh_does_not_resend_a_title_omdb_answered_without_completing(
    config_path: Path, calendar: FakeCalendar, monkeypatch: pytest.MonkeyPatch
) -> None:
    _log_dune_without_metadata(config_path, monkeypatch)
    calls = _count_lookups(monkeypatch, _THIN_ANSWER)
    runner.invoke(app, ["--config", str(config_path), "sync", "refresh"])
    assert calls["n"] == 1

    result = runner.invoke(app, ["--config", str(config_path), "sync", "refresh"])

    assert result.exit_code == 0, result.output
    assert calls["n"] == 1
    assert "1 left out" in result.output
    assert "--force" in result.output


def test_refresh_asks_again_once_the_marker_has_expired(
    config_path: Path, calendar: FakeCalendar, monkeypatch: pytest.MonkeyPatch
) -> None:
    _log_dune_without_metadata(config_path, monkeypatch)
    calls = _count_lookups(monkeypatch, _THIN_ANSWER)
    runner.invoke(app, ["--config", str(config_path), "sync", "refresh"])
    store = _store(config_path)
    store._conn.execute("UPDATE omdb_answered_incomplete SET marked_on = '2000-01-01'")
    store._conn.commit()
    store.close()

    runner.invoke(app, ["--config", str(config_path), "sync", "refresh"])

    assert calls["n"] == 2


def test_refresh_force_asks_even_for_a_marked_title(
    config_path: Path, calendar: FakeCalendar, monkeypatch: pytest.MonkeyPatch
) -> None:
    _log_dune_without_metadata(config_path, monkeypatch)
    calls = _count_lookups(monkeypatch, _THIN_ANSWER)
    runner.invoke(app, ["--config", str(config_path), "sync", "refresh"])

    runner.invoke(app, ["--config", str(config_path), "sync", "refresh", "--force"])

    assert calls["n"] == 2


def test_refresh_of_one_date_asks_even_for_a_marked_title(
    config_path: Path, calendar: FakeCalendar, monkeypatch: pytest.MonkeyPatch
) -> None:
    _log_dune_without_metadata(config_path, monkeypatch)
    calls = _count_lookups(monkeypatch, _THIN_ANSWER)
    runner.invoke(app, ["--config", str(config_path), "sync", "refresh"])

    runner.invoke(app, ["--config", str(config_path), "sync", "refresh", "--date", "2026-01-01"])

    assert calls["n"] == 2


def test_refresh_marks_nothing_when_omdb_has_no_match(
    config_path: Path, calendar: FakeCalendar, monkeypatch: pytest.MonkeyPatch
) -> None:
    _log_dune_without_metadata(config_path, monkeypatch)
    calls = _count_lookups(monkeypatch, None)
    runner.invoke(app, ["--config", str(config_path), "sync", "refresh"])

    runner.invoke(app, ["--config", str(config_path), "sync", "refresh"])

    assert calls["n"] == 2


def test_refresh_marks_nothing_when_omdb_refuses(
    config_path: Path, calendar: FakeCalendar, monkeypatch: pytest.MonkeyPatch
) -> None:
    _log_dune_without_metadata(config_path, monkeypatch)
    calls = {"n": 0}

    def refuse(self: OmdbClient, **kw: object) -> MovieRatings:
        calls["n"] += 1
        raise OmdbRefusedError("Request limit reached!")

    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", refuse)
    runner.invoke(app, ["--config", str(config_path), "sync", "refresh"])

    runner.invoke(app, ["--config", str(config_path), "sync", "refresh"])

    assert calls["n"] == 2


def test_refresh_marks_nothing_when_the_lookup_fails(
    config_path: Path, calendar: FakeCalendar, monkeypatch: pytest.MonkeyPatch
) -> None:
    _log_dune_without_metadata(config_path, monkeypatch)
    calls = {"n": 0}

    def fail(self: OmdbClient, **kw: object) -> MovieRatings:
        calls["n"] += 1
        raise httpx.ConnectError("offline")

    monkeypatch.setattr("movie_planner.cli.OmdbClient.lookup", fail)
    runner.invoke(app, ["--config", str(config_path), "sync", "refresh"])

    runner.invoke(app, ["--config", str(config_path), "sync", "refresh"])

    assert calls["n"] == 2


def test_refresh_drops_the_marker_once_the_title_is_complete(
    config_path: Path, calendar: FakeCalendar, monkeypatch: pytest.MonkeyPatch
) -> None:
    _log_dune_without_metadata(config_path, monkeypatch)
    _count_lookups(monkeypatch, _THIN_ANSWER)
    runner.invoke(app, ["--config", str(config_path), "sync", "refresh"])
    full = MovieRatings(
        imdb="8.5/10",
        rotten_tomatoes=None,
        metacritic=None,
        poster="https://example.com/p.jpg",
        director="Denis Villeneuve",
        actors="Zendaya",
        genre="Sci-Fi",
        release_year=2021,
    )
    _count_lookups(monkeypatch, full)

    runner.invoke(app, ["--config", str(config_path), "sync", "refresh", "--force"])

    store = _store(config_path)
    assert store.omdb_answered_incomplete_ids(today=date.today()) == set()
    store.close()


# --- update clears a stale answered-incomplete marker: issue #460 ---


def _marked_dune(config_path: Path, monkeypatch: pytest.MonkeyPatch) -> int:
    _log_dune_without_metadata(config_path, monkeypatch)
    _count_lookups(monkeypatch, _THIN_ANSWER)
    runner.invoke(app, ["--config", str(config_path), "sync", "refresh"])
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert store.omdb_answered_incomplete_ids(today=date.today()) == {entry.id}
    store.close()
    return entry.id


def test_update_with_a_new_imdb_id_that_gets_no_answer_clears_the_marker(
    config_path: Path, calendar: FakeCalendar, monkeypatch: pytest.MonkeyPatch
) -> None:
    entry_id = _marked_dune(config_path, monkeypatch)
    _count_lookups(monkeypatch, None)

    runner.invoke(
        app, ["--config", str(config_path), "update", str(entry_id), "--imdb-id", "tt1160419"]
    )

    store = _store(config_path)
    assert store.omdb_answered_incomplete_ids(today=date.today()) == set()
    store.close()


def test_update_that_renames_the_title_clears_the_marker(
    config_path: Path, calendar: FakeCalendar, monkeypatch: pytest.MonkeyPatch
) -> None:
    entry_id = _marked_dune(config_path, monkeypatch)

    runner.invoke(
        app, ["--config", str(config_path), "update", str(entry_id), "--title", "Dune: Part Two"]
    )

    store = _store(config_path)
    assert store.omdb_answered_incomplete_ids(today=date.today()) == set()
    store.close()


def test_update_that_changes_only_the_notes_keeps_the_marker(
    config_path: Path, calendar: FakeCalendar, monkeypatch: pytest.MonkeyPatch
) -> None:
    entry_id = _marked_dune(config_path, monkeypatch)

    runner.invoke(app, ["--config", str(config_path), "update", str(entry_id), "--notes", "IMAX"])

    store = _store(config_path)
    assert store.omdb_answered_incomplete_ids(today=date.today()) == {entry_id}
    store.close()


def test_update_refresh_metadata_marks_a_new_incomplete_answer(
    config_path: Path, calendar: FakeCalendar, monkeypatch: pytest.MonkeyPatch
) -> None:
    entry_id = _marked_dune(config_path, monkeypatch)
    store = _store(config_path)
    store.clear_omdb_answered_incomplete(entry_id)
    store.close()
    _count_lookups(monkeypatch, _THIN_ANSWER)

    runner.invoke(
        app, ["--config", str(config_path), "update", str(entry_id), "--refresh-metadata"]
    )

    store = _store(config_path)
    assert store.omdb_answered_incomplete_ids(today=date.today()) == {entry_id}
    store.close()


@pytest.mark.parametrize(
    ("room", "expected"), [("IMAX", "IMAX"), ("DOLBY", "Dolby Cinema"), ("", None)]
)
def test_from_pathe_email_fills_a_named_room_type(
    config_path: Path,
    calendar: FakeCalendar,
    no_omdb_match: None,
    tmp_path: Path,
    room: str,
    expected: str | None,
) -> None:
    email_path = tmp_path / "ticket.eml"
    email_path.write_text(PATHE_EMAIL_PLAIN.replace("DOLBY", room))

    result = runner.invoke(
        app, ["--config", str(config_path), "from-pathe-email", str(email_path), "--yes"]
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.room_type == expected
    store.close()


def test_a_resent_confirmation_keeps_a_room_type_typed_by_hand(
    config_path: Path, calendar: FakeCalendar, no_omdb_match: None, tmp_path: Path
) -> None:
    email_path = tmp_path / "ticket.eml"
    email_path.write_text(PATHE_EMAIL_PLAIN)
    args = ["--config", str(config_path), "from-pathe-email", str(email_path), "--yes"]
    runner.invoke(app, args)
    store = _store(config_path)
    (entry,) = store.list_entries()
    store.update_entry(entry.id, room_type="Dolby Cinema")
    store.close()

    result = runner.invoke(app, args)

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (entry,) = store.list_entries()
    assert entry.room_type == "Dolby Cinema"
    store.close()


@pytest.mark.parametrize("existing", [False, True])
def test_sync_pull_stores_the_web_apps_notes(
    config_path: Path, calendar: FakeCalendar, existing: bool
) -> None:
    if existing:
        store = _store(config_path)
        medium = store.get_or_create_medium("cinema", is_physical_place=True)
        entry = store.create_entry(title="Dune", date=date(2026, 2, 1), medium_id=medium.id)
        store.update_entry(entry.id, caldav_uid="web-notes", notes="fine")
        store.close()
    calendar.add_event(
        build_vevent(
            uid="web-notes",
            title="Dune",
            entry_date=date(2026, 2, 1),
            start_time=None,
            end_time=None,
            venue=None,
            extra_properties={"X-NOTES": "loved it", "X-LAST-MODIFIED-BY": "web"},
        )
    )

    result = runner.invoke(app, ["--config", str(config_path), "sync", "pull"], input="y\ncinema\n")

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (stored,) = store.list_entries()
    assert stored.notes == "loved it"
    store.close()


@pytest.mark.parametrize("saved_by_web", [False, True], ids=["cli-event", "web-event"])
def test_sync_pull_accepting_a_linked_event_only_changes_the_uid(
    config_path: Path, calendar: FakeCalendar, saved_by_web: bool
) -> None:
    store = _store(config_path)
    medium = store.get_or_create_medium("cinema", is_physical_place=True)
    venue = store.get_or_create_venue("Rex")
    entry = store.create_entry(
        title="Arrival",
        date=date(2026, 2, 1),
        medium_id=medium.id,
        start_time=time(20, 0),
        venue_id=venue.id,
        row="5",
    )
    before = store.update_entry(
        entry.id, caldav_uid="old-uid", notes="kept", director="Villeneuve", imdb_rating="8.0"
    )
    store.close()
    calendar.add_event(
        build_vevent(
            uid="new-uid",
            title="Arrival",
            entry_date=date(2026, 2, 1),
            start_time=None,
            end_time=None,
            venue=None,
            extra_properties={"X-LAST-MODIFIED-BY": "web"} if saved_by_web else {},
        )
    )

    result = runner.invoke(
        app, ["--config", str(config_path), "sync", "pull"], input="y\nnetflix\n"
    )

    assert result.exit_code == 0, result.output
    assert f"Entry {entry.id}: 'Arrival' (2026-02-01) is on the calendar under a new UID" in (
        result.output
    )
    assert "Applied 1 of 1 candidates." in result.output
    store = _store(config_path)
    assert store.list_entries() == [replace(before, caldav_uid="new-uid")]
    store.close()


def test_sync_pull_declining_a_link_leaves_the_entry_alone(
    config_path: Path, calendar: FakeCalendar
) -> None:
    store = _store(config_path)
    medium = store.get_or_create_medium("cinema", is_physical_place=True)
    entry = store.create_entry(title="Arrival", date=date(2026, 2, 1), medium_id=medium.id)
    store.close()
    calendar.add_event(
        build_vevent(
            uid="new-uid",
            title="Arrival",
            entry_date=date(2026, 2, 1),
            start_time=None,
            end_time=None,
            venue=None,
        )
    )

    result = runner.invoke(app, ["--config", str(config_path), "sync", "pull"], input="n\n")

    assert "Applied 0 of 1 candidates." in result.output
    store = _store(config_path)
    assert store.list_entries() == [entry]
    store.close()


@pytest.mark.parametrize("logged", [True, False], ids=["changed-entry", "new-entry"])
def test_sync_pull_stores_the_events_details(
    config_path: Path, calendar: FakeCalendar, logged: bool
) -> None:
    if logged:
        store = _store(config_path)
        medium = store.get_or_create_medium("cinema", is_physical_place=True)
        entry = store.create_entry(title="Arrival", date=date(2026, 2, 1), medium_id=medium.id)
        store.update_entry(entry.id, caldav_uid="uid")
        store.close()
    calendar.add_event(
        build_vevent(
            uid="uid",
            title="Arrival",
            entry_date=date(2026, 2, 1),
            start_time=None,
            end_time=None,
            venue=None,
            extra_properties={"X-RATED": "PG-13", "X-POPULARITY": "1.5"},
        )
    )

    result = runner.invoke(app, ["--config", str(config_path), "sync", "pull"], input="y\ncinema\n")

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    (pulled,) = store.list_entries()
    assert (pulled.rated, pulled.popularity) == ("PG-13", 1.5)
    store.close()


def _event_ics(uid: str, title: str, *, venue: str | None = None) -> str:
    return build_vevent(
        uid=uid,
        title=title,
        entry_date=date(2026, 2, 1),
        start_time=None,
        end_time=None,
        venue=venue,
    )


def _store_with_a_change_a_link_and_two_orphans(config_path: Path) -> None:
    store = _store(config_path)
    medium = store.get_or_create_medium("netflix", is_physical_place=False)
    for title, uid in [
        ("Stale title", "changed"),
        ("Arrival", "old-uid"),
        ("Gone from calendar", "gone"),
        ("Never pushed", None),
    ]:
        entry = store.create_entry(title=title, date=date(2026, 2, 1), medium_id=medium.id)
        if uid:
            store.update_entry(entry.id, caldav_uid=uid, notes="kept")
    store.close()


def _add_overwrite_events(calendar: FakeCalendar) -> None:
    calendar.add_event(_event_ics("changed", "Dune"))
    # Linked to "Arrival" by date and title, and differs from it too.
    calendar.add_event(_event_ics("new-uid", "Arrival", venue="Rex"))
    calendar.add_event(_event_ics("added", "Heat", venue="Rex"))
    calendar.add_event(_event_ics("at-home", "Tron"))


def _pull_overwrite(config_path: Path, *args: str, answer: str | None = None) -> Result:
    return runner.invoke(
        app, ["--config", str(config_path), "sync", "pull", "--overwrite", *args], input=answer
    )


def test_sync_pull_overwrite_asks_once_and_matches_the_calendar(
    config_path: Path, calendar: FakeCalendar
) -> None:
    _store_with_a_change_a_link_and_two_orphans(config_path)
    _add_overwrite_events(calendar)

    result = _pull_overwrite(config_path, answer="y\n")

    assert result.exit_code == 0, result.output
    assert "Overwrite the local store: 2 to add, 2 to change, 2 to delete." in result.output
    assert result.output.count("[y/N]") == 1
    assert "Medium" not in result.output
    assert "Added 2, changed 2, deleted 2." in result.output
    store = _store(config_path)
    entries = {e.title: e for e in store.list_entries()}
    media = {m.id: m for m in store.list_media()}
    venues = {v.id: v.name for v in store.list_venues()}
    store.close()
    assert sorted(entries) == ["Arrival", "Dune", "Heat", "Tron"]
    assert entries["Arrival"].caldav_uid == "new-uid"
    assert entries["Arrival"].notes == "kept"
    assert venues[entries["Arrival"].venue_id or 0] == "Rex"
    assert media[entries["Heat"].medium_id].name == "cinema"
    assert media[entries["Heat"].medium_id].is_physical_place
    assert media[entries["Tron"].medium_id].name == "unknown"
    assert not media[entries["Tron"].medium_id].is_physical_place
    again = runner.invoke(app, ["--config", str(config_path), "sync", "pull"])
    assert "Nothing to pull" in again.output


def test_sync_pull_overwrite_copies_the_database_first(
    config_path: Path, calendar: FakeCalendar, tmp_path: Path
) -> None:
    _store_with_a_change_a_link_and_two_orphans(config_path)
    _add_overwrite_events(calendar)
    store = _store(config_path)
    before = store.list_entries()
    store.close()

    result = _pull_overwrite(config_path, "--yes")

    assert result.exit_code == 0, result.output
    assert "[y/N]" not in result.output
    (backup,) = tmp_path.glob("movies.db.*.bak")
    assert f"Database copied to {backup}" in result.output.replace("\n", "")
    copy = Store(backup)
    assert copy.list_entries() == before
    copy.close()


def test_sync_pull_overwrite_declined_writes_nothing(
    config_path: Path, calendar: FakeCalendar, tmp_path: Path
) -> None:
    _store_with_a_change_a_link_and_two_orphans(config_path)
    _add_overwrite_events(calendar)
    store = _store(config_path)
    before = store.list_entries()
    store.close()

    result = _pull_overwrite(config_path, answer="n\n")

    assert result.exit_code == 0, result.output
    assert "Nothing was changed." in result.output
    assert list(tmp_path.glob("*.bak")) == []
    store = _store(config_path)
    assert store.list_entries() == before
    store.close()


def test_sync_pull_overwrite_refuses_an_empty_calendar(
    config_path: Path, calendar: FakeCalendar, tmp_path: Path
) -> None:
    _store_with_a_change_a_link_and_two_orphans(config_path)

    result = _pull_overwrite(config_path, "--yes")

    assert result.exit_code == 1
    assert "The calendar has no events" in result.output
    store = _store(config_path)
    assert len(store.list_entries()) == 4
    store.close()


def test_sync_pull_overwrite_with_nothing_to_do_copies_nothing(
    config_path: Path, calendar: FakeCalendar, tmp_path: Path
) -> None:
    store = _store(config_path)
    medium = store.get_or_create_medium("netflix", is_physical_place=False)
    entry = store.create_entry(title="Tron", date=date(2026, 2, 1), medium_id=medium.id)
    store.update_entry(entry.id, caldav_uid="a")
    store.close()
    calendar.add_event(_event_ics("a", "Tron"))

    result = _pull_overwrite(config_path)

    assert "Nothing to pull" in result.output
    assert list(tmp_path.glob("*.bak")) == []


def test_sync_pull_yes_needs_overwrite(config_path: Path, calendar: FakeCalendar) -> None:
    result = runner.invoke(app, ["--config", str(config_path), "sync", "pull", "--yes"])

    assert result.exit_code == 2


def test_sync_pull_overwrite_keeps_the_database_copy_private(
    config_path: Path, calendar: FakeCalendar, tmp_path: Path
) -> None:
    _store_with_a_change_a_link_and_two_orphans(config_path)
    _add_overwrite_events(calendar)

    _pull_overwrite(config_path, "--yes")

    (backup,) = tmp_path.glob("movies.db.*.bak")
    assert backup.stat().st_mode & 0o777 == 0o600


def _push_overwrite(config_path: Path, *args: str, answer: str | None = None) -> Result:
    return runner.invoke(
        app, ["--config", str(config_path), "sync", "push", "--overwrite", *args], input=answer
    )


def _events(calendar: FakeCalendar) -> dict[str, icalendar.cal.Component]:
    found = (
        icalendar.Calendar.from_ical(e.data).walk("VEVENT")[0]
        for e in calendar.events()
        if not e.deleted
    )
    return {str(v["SUMMARY"]): v for v in found}


def _store_and_calendar_that_differ(config_path: Path, calendar: FakeCalendar) -> None:
    store = _store(config_path)
    medium = store.get_or_create_medium("netflix", is_physical_place=False)
    for title, uid in [
        ("Dune", "matched"),
        ("Arrival", "stale"),
        ("Heat", None),
    ]:
        entry = store.create_entry(title=title, date=date(2026, 2, 1), medium_id=medium.id)
        if uid:
            store.update_entry(entry.id, caldav_uid=uid)
    store.close()
    calendar.add_event(_event_ics("matched", "Stale title"))
    # The same viewing as "Arrival" under a UID the store doesn't know.
    calendar.add_event(
        build_vevent(
            uid="other-uid",
            title="Arrival",
            entry_date=date(2026, 2, 1),
            start_time=None,
            end_time=None,
            venue=None,
            extra_properties={"X-SOMEONE-ELSE": "stays"},
        )
    )
    calendar.add_event(_event_ics("orphan", "Gone from store"))


def test_sync_push_overwrite_asks_once_and_matches_the_store(
    config_path: Path, calendar: FakeCalendar, monkeypatch: pytest.MonkeyPatch
) -> None:
    _store_and_calendar_that_differ(config_path, calendar)

    def _no_lookups(*args: object, **kwargs: object) -> None:
        raise AssertionError("no OMDb or TMDb request may be made")

    monkeypatch.setattr(httpx.Client, "send", _no_lookups)

    result = _push_overwrite(config_path, answer="y\n")

    assert result.exit_code == 0, result.output
    assert "Overwrite the calendar: 1 to add, 2 to update, 1 to delete." in result.output
    assert result.output.count("[y/N]") == 1
    assert "Added 1, updated 2, deleted 1." in result.output
    events = _events(calendar)
    assert sorted(events) == ["Arrival", "Dune", "Heat"]
    assert str(events["Dune"]["UID"]) == "matched"
    assert str(events["Arrival"]["UID"]) == "other-uid"
    assert str(events["Arrival"]["X-SOMEONE-ELSE"]) == "stays"
    assert str(events["Arrival"]["X-IMPORTER"]) == "sync-push"
    store = _store(config_path)
    uids = {e.title: e.caldav_uid for e in store.list_entries()}
    store.close()
    assert uids == {title: str(v["UID"]) for title, v in events.items()}


def test_sync_push_overwrite_copies_the_calendar_first(
    config_path: Path, calendar: FakeCalendar, tmp_path: Path
) -> None:
    _store_and_calendar_that_differ(config_path, calendar)

    result = _push_overwrite(config_path, "--yes")

    assert result.exit_code == 0, result.output
    assert "[y/N]" not in result.output
    (copy,) = tmp_path.glob("calendar-*.ics")
    assert f"Calendar copied to {copy}" in result.output.replace("\n", "")
    saved = icalendar.Calendar.from_ical(copy.read_bytes()).walk("VEVENT")
    assert sorted(str(v["SUMMARY"]) for v in saved) == [
        "Arrival",
        "Gone from store",
        "Stale title",
    ]


def test_sync_push_overwrite_declined_writes_nothing(
    config_path: Path, calendar: FakeCalendar, tmp_path: Path
) -> None:
    _store_and_calendar_that_differ(config_path, calendar)
    before = [e.data for e in calendar.events()]
    store = _store(config_path)
    entries = store.list_entries()
    store.close()

    result = _push_overwrite(config_path, answer="n\n")

    assert "Nothing was changed." in result.output
    assert [e.data for e in calendar.events()] == before
    assert list(tmp_path.glob("*.ics")) == []
    store = _store(config_path)
    assert store.list_entries() == entries
    store.close()


def test_sync_push_overwrite_refuses_an_empty_store(
    config_path: Path, calendar: FakeCalendar
) -> None:
    calendar.add_event(_event_ics("a", "Dune"))

    result = _push_overwrite(config_path, "--yes")

    assert result.exit_code == 1
    assert "The local store has no entries" in result.output
    assert len(calendar.events()) == 1


def test_sync_push_overwrite_reports_what_failed(
    config_path: Path, calendar: FakeCalendar, monkeypatch: pytest.MonkeyPatch
) -> None:
    _store_and_calendar_that_differ(config_path, calendar)

    def _refuse(self: CalendarClient, ical_text: str) -> None:
        raise ConnectionError("simulated failure")

    monkeypatch.setattr(CalendarClient, "create_event", _refuse)

    result = _push_overwrite(config_path, "--yes")

    assert result.exit_code == 1
    # The event with no entry may be the only copy of what didn't get added.
    assert "Added 0, updated 2, deleted 0." in result.output
    assert "Nothing was deleted" in result.output
    assert "1 failed" in result.output
    assert not any(e.deleted for e in calendar.events_by_uid.values())


def test_sync_push_overwrite_does_not_count_a_failed_update(
    config_path: Path, calendar: FakeCalendar, monkeypatch: pytest.MonkeyPatch
) -> None:
    _store_and_calendar_that_differ(config_path, calendar)

    def _refuse(self: CalendarClient, uid: str, **kwargs: object) -> None:
        raise ConnectionError("simulated failure")

    monkeypatch.setattr(CalendarClient, "update_event", _refuse)

    result = _push_overwrite(config_path, "--yes")

    assert result.exit_code == 1
    assert "Added 1, updated 0, deleted 1." in result.output
    assert "2 failed" in result.output


def test_sync_push_overwrite_does_not_count_a_failed_delete(
    config_path: Path, calendar: FakeCalendar, monkeypatch: pytest.MonkeyPatch
) -> None:
    _store_and_calendar_that_differ(config_path, calendar)

    def _refuse(self: CalendarClient, uid: str) -> None:
        raise ConnectionError("simulated failure")

    monkeypatch.setattr(CalendarClient, "delete_event", _refuse)

    result = _push_overwrite(config_path, "--yes")

    assert result.exit_code == 1
    assert "Added 1, updated 2, deleted 0." in result.output
    assert "1 failed" in result.output


def test_sync_push_needs_overwrite(config_path: Path, calendar: FakeCalendar) -> None:
    result = runner.invoke(app, ["--config", str(config_path), "sync", "push"])

    assert result.exit_code == 2


def test_sync_push_overwrite_keeps_the_calendar_copy_private(
    config_path: Path, calendar: FakeCalendar, tmp_path: Path
) -> None:
    _store_and_calendar_that_differ(config_path, calendar)

    _push_overwrite(config_path, "--yes")

    (copy,) = tmp_path.glob("calendar-*.ics")
    assert copy.stat().st_mode & 0o777 == 0o600


def _odd_event(kind: str, uid: str, title: str) -> str:
    """An event some other app wrote, in a shape this CLI never does."""
    head = "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//other//EN\r\n"
    event = f"BEGIN:VEVENT\r\nUID:{uid}\r\nSUMMARY:{title}\r\nDTSTAMP:20260101T000000Z\r\n"
    bodies = {
        "all-day": f"{event}DTSTART;VALUE=DATE:20260301\r\n"
        "DTEND;VALUE=DATE:20260302\r\nEND:VEVENT\r\n",
        "recurring": f"{event}DTSTART:20260301T100000\r\nRRULE:FREQ=WEEKLY;COUNT=2\r\n"
        f"END:VEVENT\r\n{event}RECURRENCE-ID:20260308T100000\r\n"
        "DTSTART:20260308T110000\r\nEND:VEVENT\r\n",
        "no-title": f"BEGIN:VEVENT\r\nUID:{uid}\r\nDTSTAMP:20260101T000000Z\r\n"
        "DTSTART;VALUE=DATE:20260301\r\nEND:VEVENT\r\n",
    }
    return f"{head}{bodies[kind]}END:VCALENDAR\r\n"


@pytest.mark.parametrize(
    ("kind", "name"), [("all-day", "Birthday"), ("recurring", "Birthday"), ("no-title", "odd")]
)
def test_sync_pull_names_an_unreadable_event_and_offers_the_rest(
    config_path: Path, calendar: FakeCalendar, kind: str, name: str
) -> None:
    calendar.add_event(_odd_event(kind, "odd", "Birthday"))
    calendar.add_event(_event_ics("added", "Heat"))

    result = runner.invoke(
        app, ["--config", str(config_path), "sync", "pull"], input="y\nnetflix\n"
    )

    assert result.exit_code == 0, result.output
    assert f"Skipping an event that can't be read: {name}" in result.output
    store = _store(config_path)
    assert [e.title for e in store.list_entries()] == ["Heat"]
    store.close()


def _store_with_entries(config_path: Path, *entries: tuple[str, str]) -> None:
    store = _store(config_path)
    medium = store.get_or_create_medium("netflix", is_physical_place=False)
    for title, uid in entries:
        entry = store.create_entry(title=title, date=date(2026, 3, 1), medium_id=medium.id)
        store.update_entry(entry.id, caldav_uid=uid)
    store.close()


def test_sync_pull_overwrite_keeps_entries_whose_event_cannot_be_read(
    config_path: Path, calendar: FakeCalendar
) -> None:
    _store_with_entries(
        config_path, ("By uid", "odd"), ("Birthday", "stale"), ("Really gone", "gone")
    )
    calendar.add_event(_odd_event("all-day", "odd", "Birthday"))
    calendar.add_event(_event_ics("added", "Heat"))

    result = runner.invoke(
        app, ["--config", str(config_path), "sync", "pull", "--overwrite", "--yes"]
    )

    assert result.exit_code == 0, result.output
    assert "Skipping an event that can't be read: Birthday" in result.output
    store = _store(config_path)
    assert sorted(e.title for e in store.list_entries()) == ["Birthday", "By uid", "Heat"]
    store.close()


def test_sync_pull_overwrite_deletes_nothing_for_an_event_without_a_uid(
    config_path: Path, calendar: FakeCalendar
) -> None:
    _store_with_entries(config_path, ("Really gone", "gone"))
    calendar.add_event(_event_ics("added", "Heat"))

    calendar.events_by_uid["broken"] = FakeEvent(data="not a calendar")

    result = runner.invoke(
        app, ["--config", str(config_path), "sync", "pull", "--overwrite", "--yes"]
    )

    assert result.exit_code == 0, result.output
    assert "Skipping an event that can't be read: unknown" in result.output
    store = _store(config_path)
    assert sorted(e.title for e in store.list_entries()) == ["Heat", "Really gone"]
    store.close()


def test_sync_pull_overwrite_refuses_when_no_event_can_be_read(
    config_path: Path, calendar: FakeCalendar
) -> None:
    _store_with_entries(config_path, ("Really gone", "gone"))
    calendar.add_event(_odd_event("all-day", "odd", "Birthday"))

    result = runner.invoke(
        app, ["--config", str(config_path), "sync", "pull", "--overwrite", "--yes"]
    )

    assert result.exit_code == 1
    assert "The calendar has no events that can be read" in result.output
    store = _store(config_path)
    assert len(store.list_entries()) == 1
    store.close()


def test_sync_push_overwrite_leaves_unreadable_events_alone(
    config_path: Path, calendar: FakeCalendar
) -> None:
    _store_with_entries(config_path, ("Has odd event", "odd"), ("Mine", "mine"))
    calendar.add_event(_odd_event("all-day", "odd", "Birthday"))
    calendar.add_event(_odd_event("recurring", "other", "Standup"))
    calendar.add_event(_event_ics("mine", "Mine"))
    before = {uid: calendar.events_by_uid[uid].data for uid in ("odd", "other")}

    result = runner.invoke(
        app, ["--config", str(config_path), "sync", "push", "--overwrite", "--yes"]
    )

    assert result.exit_code == 0, result.output
    assert "Skipping an event that can't be read: Standup" in result.output
    assert "0 to add, 1 to update, 0 to delete" in result.output
    for uid, data in before.items():
        event = calendar.events_by_uid[uid]
        assert (event.data, event.deleted) == (data, False)


def _junk_event() -> FakeEvent:

    return FakeEvent(data="not a calendar")


def _store_with_unpushed(config_path: Path, title: str) -> None:
    store = _store(config_path)
    medium = store.get_or_create_medium("netflix", is_physical_place=False)
    store.create_entry(title=title, date=date(2026, 2, 1), medium_id=medium.id)
    store.close()


def test_sync_push_overwrite_keeps_unpushed_entries_beside_an_event_without_a_uid(
    config_path: Path, calendar: FakeCalendar
) -> None:
    _store_with_unpushed(config_path, "Arrival")
    calendar.add_event(_event_ics("theirs", "Arrival"))
    calendar.events_by_uid["junk"] = _junk_event()

    result = runner.invoke(
        app, ["--config", str(config_path), "sync", "push", "--overwrite", "--yes"]
    )

    assert result.exit_code == 0, result.output
    assert "0 to add, 1 to update, 0 to delete" in result.output
    assert calendar.events_by_uid["theirs"].deleted is False


@pytest.mark.parametrize("direction", ["pull", "push"])
def test_sync_overwrite_leaves_an_entry_whose_own_event_cannot_be_read(
    config_path: Path, calendar: FakeCalendar, direction: str
) -> None:
    _store_with_entries(config_path, ("Arrival", "odd"))
    calendar.add_event(_odd_event("all-day", "odd", "Arrival"))
    twin = _event_ics("twin", "Arrival").replace("20260201", "20260301")
    calendar.add_event(twin)
    calendar.add_event(_event_ics("added", "Heat"))

    result = runner.invoke(
        app, ["--config", str(config_path), "sync", direction, "--overwrite", "--yes"]
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    # A pull adds the twin as its own entry; the skipped one keeps its event.
    arrivals = [e.caldav_uid for e in store.list_entries() if e.title == "Arrival"]
    assert sorted(arrivals, key=str) == (["odd", "twin"] if direction == "pull" else ["odd"])
    store.close()
    assert calendar.events_by_uid["twin"].deleted is False


def test_sync_pull_overwrite_reads_every_title_of_an_unreadable_event(
    config_path: Path, calendar: FakeCalendar
) -> None:
    _store_with_entries(config_path, ("Series", "stale"))
    head, override = _odd_event("recurring", "odd", "Series").split("END:VEVENT\r\n", 1)
    override = override.replace("SUMMARY:Series", "SUMMARY:Moved").replace("END:VCALENDAR\r\n", "")
    begin = head.index("BEGIN:VEVENT")
    calendar.add_event(f"{head[:begin]}{override}{head[begin:]}END:VEVENT\r\nEND:VCALENDAR\r\n")
    calendar.add_event(_event_ics("added", "Heat"))

    result = runner.invoke(
        app, ["--config", str(config_path), "sync", "pull", "--overwrite", "--yes"]
    )

    assert result.exit_code == 0, result.output
    store = _store(config_path)
    assert sorted(e.title for e in store.list_entries()) == ["Heat", "Series"]
    store.close()


def test_sync_pull_does_not_call_entries_removed_beside_an_event_without_a_uid(
    config_path: Path, calendar: FakeCalendar
) -> None:
    _store_with_entries(config_path, ("Maybe there", "lost"))
    calendar.events_by_uid["junk"] = _junk_event()

    result = runner.invoke(app, ["--config", str(config_path), "sync", "pull"])

    assert result.exit_code == 0, result.output
    assert "Maybe there" not in result.output
