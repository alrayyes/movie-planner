"""Reads a local Maildir-format mailbox - one file per message under
`cur`/`new` (and `tmp`, never a delivered message), mutt's own default
local sync format. No network, no credentials. See movie-planner#208 -
`MboxMailClient` only ever reads mbox, and a mutt-synced account with
no separate mbox copy needs this instead.
"""

import mailbox
from collections.abc import Iterable, Sequence
from datetime import datetime
from pathlib import Path

from movie_planner.mail_import.envelope import (
    MailFetchError,
    message_text,
    sender_domain,
    sent_at,
    skip_unreadable,
)

# mutmut leaves these alone: header names ignore case, so it would only
# report changes no test can see.
_FROM = "From"
_DATE = "Date"


class MaildirMailClient:
    def __init__(self, path: Path) -> None:
        self._path = path

    def fetch(
        self,
        sender_domains: Sequence[str],
        *,
        since: datetime | None = None,
        until: datetime | None = None,
    ) -> Iterable[str]:
        wanted = {d.lower() for d in sender_domains}

        if not self._path.is_dir():
            raise MailFetchError(f"Maildir directory not found: {self._path}")

        # Opening reads nothing, and is_dir() above settles all that `create`
        # affects.
        box = mailbox.Maildir(
            str(self._path),
            create=False,  # pragma: no mutate
        )

        # A message is only read as the loop reaches it.
        try:
            for key in box.iterkeys():
                # Reading parses the whole message, as in MboxMailClient.
                try:
                    message = box[key]
                except OSError:
                    raise
                except KeyError:
                    # Moved or deleted since the listing.
                    continue
                except Exception as e:  # noqa: BLE001 - one message mustn't end the run
                    skip_unreadable(f"{key} in {self._path}", e)
                    continue
                domain = sender_domain(str(message[_FROM]))  # pragma: no mutate
                if domain not in wanted:
                    continue

                message_date = sent_at(message[_DATE])
                if message_date is None:
                    continue
                if since is not None and message_date < since:
                    continue
                if until is not None and message_date >= until:
                    continue

                text = message_text(message)
                if text is None:
                    continue
                yield text
        except OSError as e:
            raise MailFetchError(f"could not read Maildir directory {self._path}: {e}") from e
