"""A secret written in the config, or printed by a command it names."""

import shlex

# The config's *_command settings intentionally run a program.
import subprocess  # nosec B404


def read_secret(
    table: dict[str, object], key: str, dotted_path: str, error: type[Exception]
) -> str | None:
    """The first line `<key>_command` prints, else `<key>`, else None.

    The command wins over a written value, so a stale one left beside it
    is never used. A command that cannot run raises `error`.
    """
    command_key = f"{key}_command"
    if command_key in table:
        try:
            # No shell=True; command is user-configured, not untrusted input.
            result = subprocess.run(  # nosec B603
                shlex.split(str(table[command_key])),
                capture_output=True,
                text=True,
                check=True,
            )
        # IndexError and ValueError: an empty command, an unclosed quote.
        except (OSError, subprocess.CalledProcessError, IndexError, ValueError) as e:
            raise error(f"{dotted_path}_command failed: {e}") from e
        lines = result.stdout.splitlines()
        return lines[0] if lines else ""
    if key in table:
        return str(table[key])
    return None
