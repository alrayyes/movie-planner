"""Ruff catches swallowed exceptions and logging mistakes, so review needn't."""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

BLIND_EXCEPT = """
try:
    open("x")
except Exception:
    pass
"""
ROOT_LOGGER = """
import logging

logging.Logger("x")
"""
EAGER_FORMAT = """
import logging

logging.info("value %s" % 1)
"""
LOST_TRACEBACK = """
import logging

try:
    open("x")
except OSError:
    logging.error("failed")
"""
MUTABLE_DEFAULT = """
def add(items=[]):
    return items
"""


@pytest.mark.parametrize(
    ("rule", "source"),
    [
        ("B006", MUTABLE_DEFAULT),
        ("BLE001", BLIND_EXCEPT),
        ("LOG001", ROOT_LOGGER),
        ("G002", EAGER_FORMAT),
        ("TRY400", LOST_TRACEBACK),
    ],
)
def test_ruff_rejects_the_mistake(rule: str, source: str) -> None:
    ruff = shutil.which("ruff")
    assert ruff is not None

    result = subprocess.run(
        [ruff, "check", "--stdin-filename", "src/movie_planner/example.py", "-"],
        input=source,
        capture_output=True,
        text=True,
        check=False,
        cwd=ROOT,
    )

    assert rule in result.stdout
