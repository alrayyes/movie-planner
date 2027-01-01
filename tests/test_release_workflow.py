"""The publish jobs `need` release-please, so a bookkeeping step must not fail it."""

import re
from pathlib import Path

import pytest

WORKFLOW = Path(__file__).resolve().parent.parent / ".github" / "workflows" / "release.yml"


@pytest.mark.parametrize("script", ["sync_uv_lock.sh", "sync_pkgbuild.sh"])
def test_a_sync_step_cannot_stop_the_release(script: str) -> None:
    # Each step starts with a "      - " line.
    steps = re.split(r"^      - ", WORKFLOW.read_text(), flags=re.MULTILINE)
    (step,) = [step for step in steps if f"run: scripts/{script}" in step]

    assert "continue-on-error: true" in step
    assert "timeout-minutes: 3" in step
