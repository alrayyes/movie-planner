## Why

A viewing records the venue and the seat but not the kind of room, so IMAX,
Dolby Cinema and 4DX screenings can't be told apart afterwards
([issue](https://github.com/alrayyes/movie-planner/issues/604)).

## What Changes

- An entry gains an optional free-text room type, set with `--room-type` on
  `log` and `update`.
- The calendar event carries it as `X-ROOM-TYPE`, a property shared with
  movie-planner-web, and `sync pull` reads it back.
- `show`, `export` and `import` carry it as `room_type`.

## Capabilities

### Modified Capabilities

- `movie-log`: an entry can record a room type.
