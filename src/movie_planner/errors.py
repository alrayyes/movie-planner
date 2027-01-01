"""The base class of the package's exceptions, and how a failure reaches the user."""

import os
import sys
from collections.abc import Callable

DEBUG_ENV_VAR = "MOVIE_PLANNER_DEBUG"


class MoviePlannerError(Exception):
    """Base class of every exception this package defines."""


class _Debug:
    requested = False


def request_debug() -> None:
    """Called by `--debug`: let this run's traceback through."""
    _Debug.requested = True


def _debugging() -> bool:
    return _Debug.requested or str(os.environ.get(DEBUG_ENV_VAR)).lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def _sentence(error: Exception, hint: str) -> str:
    text = " ".join(str(error).split()).rstrip(".")
    if not isinstance(error, MoviePlannerError):
        name = type(error).__name__
        text = f"{name}: {text}" if text else name
    return f"Error: {text}; {hint} to see the traceback."


def run(command: Callable[[], object], *, hint: str) -> None:
    """Run an entry point, turning an unexpected error into one sentence."""
    _Debug.requested = False
    try:
        command()
    except Exception as e:
        if _debugging():
            raise
        print(_sentence(e, hint), file=sys.stderr)
        raise SystemExit(1) from e
