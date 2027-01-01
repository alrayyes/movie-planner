## ADDED Requirements

### Requirement: Record the room type of a viewing
The system SHALL let an entry carry an optional free-text room type, SHALL
share it through the calendar event as `X-ROOM-TYPE`, and SHALL leave both
unset when it is unknown rather than guessing one.

#### Scenario: Logging with a room type
- **WHEN** the user logs or updates a viewing with a room type
- **THEN** the entry stores it and its calendar event carries `X-ROOM-TYPE`

#### Scenario: Room type set on the calendar
- **WHEN** a linked event's `X-ROOM-TYPE` differs from the stored room type
- **THEN** `sync pull` offers the change for approval

#### Scenario: Export then import
- **WHEN** an entry with a room type is exported and imported elsewhere
- **THEN** the imported entry has the same room type
