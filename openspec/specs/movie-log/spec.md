## Purpose

Lets the user record, list, update, and delete their own log of watched
movies, held locally as the source of truth for everything else in the
system.

## Requirements

### Requirement: Log a watched movie interactively
The system SHALL prompt for title, date, optional start time, optional
end time, medium, and — when medium is a physical place — venue, and
SHALL persist the entry to the local store.

#### Scenario: Logging with a full time range
- **WHEN** the user runs the log command and provides title, date, start
  time, end time, medium "cinema", and venue "Grand Vista Cinema"
- **THEN** a new entry is persisted with all provided fields

#### Scenario: Logging with unknown times
- **WHEN** the user runs the log command and leaves both start and end
  time blank
- **THEN** a new entry is persisted with a date and no start or end time

#### Scenario: Venue not asked for non-physical medium
- **WHEN** the user selects medium "netflix"
- **THEN** the system does not prompt for a venue

### Requirement: User-editable medium and venue lists
The system SHALL let the user add, list, and remove values from the
medium list and the venue list, and SHALL offer only currently-defined
values, plus an option to add a new one, when prompting. A venue whose
name matches a hardcoded chain/location table SHALL have its chain,
city, and country filled in automatically; a venue that doesn't match
gets none of that, never a guess.

#### Scenario: Adding a new venue
- **WHEN** the user adds venue "Starlight Cinema" via the locations command
- **THEN** "Starlight Cinema" appears as a selectable venue on subsequent log
  entries

#### Scenario: Adding a venue matching the chain/location table
- **WHEN** the user adds a venue whose name matches the hardcoded table
- **THEN** the venue's chain, city, and country are set automatically

#### Scenario: Removing a medium in use
- **WHEN** the user attempts to remove a medium that existing entries
  reference
- **THEN** the system rejects the removal and explains which entries
  reference it

### Requirement: List logged entries
The system SHALL let the user list logged entries showing title, date,
medium, and venue, optionally filtered by date range, medium, venue
chain, or venue city.

#### Scenario: Listing all entries
- **WHEN** the user runs the list command with no filters
- **THEN** every logged entry is shown, ordered by date

#### Scenario: Filtering by chain or city
- **WHEN** the user lists entries filtered by a venue chain or city
- **THEN** only entries at a matching venue are shown

### Requirement: Show one entry's full metadata
The system SHALL let the user show a single logged entry's full
metadata - ratings, links, venue (including its chain and location,
when known), times - in a structured, labelled layout, and SHALL
render its poster inline when the terminal supports the iTerm2 or
Kitty inline-image protocol. The poster is fetched live from OMDb at
display time using the entry's stored IMDb ID, not persisted on the
entry.

#### Scenario: Showing an entry with ratings and links
- **WHEN** the user shows an entry with ratings and a Letterboxd link
- **THEN** all of it is printed in a structured, labelled layout

#### Scenario: Showing an entry on a terminal with no supported image protocol
- **WHEN** the user shows an entry on a terminal that supports neither
  the iTerm2 nor the Kitty inline-image protocol
- **THEN** the metadata is still printed, with no poster and no error

#### Scenario: Showing an entry that doesn't exist
- **WHEN** the user shows an entry ID that isn't logged
- **THEN** the command reports that clearly and exits non-zero

### Requirement: Update a logged entry
The system SHALL let the user update the title, date, start/end time,
medium, or venue of an existing entry by identifying it, and SHALL apply
the same medium/venue rules used for initial logging.

#### Scenario: Correcting a wrong date
- **WHEN** the user updates an existing entry's date
- **THEN** the stored entry reflects the new date

### Requirement: Delete a logged entry
The system SHALL let the user delete an existing entry by identifying
it, removing it from the local store.

#### Scenario: Deleting an entry
- **WHEN** the user deletes an existing entry
- **THEN** the entry no longer appears in the list command output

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
