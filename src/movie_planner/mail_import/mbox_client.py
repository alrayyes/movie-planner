"""Reads a local mbox-format mailbox - mutt's own storage, or
Thunderbird's default local-folder format, which is also plain mbox
(see design.md's mbox-adapter decision; task 2.8 verifies that claim
against a real Thunderbird file). No network, no credentials.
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
_MESSAGE_ID = "Message-ID"


class MboxMailClient:
    def __init__(self, path: Path, *, extra_paths: Sequence[Path] = ()) -> None:
        self._path = path
        self._extra_paths = tuple(extra_paths)

    def fetch(
        self,
        sender_domains: Sequence[str],
        *,
        since: datetime | None = None,
        until: datetime | None = None,
    ) -> Iterable[str]:
        wanted = {d.lower() for d in sender_domains}
        seen_message_ids: set[bytes | str] = set()
        for path in (self._path, *self._extra_paths):
            yield from self._fetch_one(
                path, wanted=wanted, since=since, until=until, seen_message_ids=seen_message_ids
            )

    def _fetch_one(
        self,
        path: Path,
        *,
        wanted: set[str],
        since: datetime | None,
        until: datetime | None,
        seen_message_ids: set[bytes | str],
    ) -> Iterable[str]:
        if not path.is_file():
            raise MailFetchError(f"mbox file not found: {path}")

        # is_file() above settles all that `create` affects.
        try:
            box = mailbox.mbox(
                str(path),
                create=False,  # pragma: no mutate
            )
        except OSError as e:
            raise MailFetchError(f"could not read mbox file {path}: {e}") from e

        try:
            for number, key in enumerate(box.iterkeys(), start=1):
                # Reading parses the whole message, and broken mail raises
                # whatever the stdlib trips over: a separator line that isn't
                # ASCII, or parts nested past the recursion limit.
                try:
                    message = box[key]
                except OSError:
                    raise
                except Exception as e:  # noqa: BLE001 - one message mustn't end the run
                    skip_unreadable(f"message {number} in {path}", e)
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

                # Only a real, present Message-ID is a reliable enough
                # identity to de-duplicate on (issue #188, for a message
                # that ends up in more than one configured mbox file) -
                # a message with none, or an empty one, is never skipped as seen.
                message_id = message[_MESSAGE_ID]
                identities: set[bytes] = set()
                if message_id is not None and str(message_id).strip():
                    # str() of a non-ASCII header turns every such byte into
                    # the same character; encode() keeps ids apart.
                    identity = message_id.encode()
                    if identity in seen_message_ids:
                        continue
                    identities.add(identity)

                text = message_text(message)
                if text is None:
                    continue
                # Only now, so a readable copy elsewhere still gets its turn.
                seen_message_ids.update(identities)
                yield text
        finally:
            box.close()
