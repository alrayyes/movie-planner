"""The vulture step is report only: findings pass, a broken run fails."""

import os
import re
import subprocess
from pathlib import Path

import pytest

WORKFLOW = (Path(__file__).parent.parent / ".github/workflows/ci.yml").read_text()


@pytest.mark.parametrize(("vulture_exit", "step_passes"), [(0, True), (3, True), (1, False)])
def test_vulture_step_reports_findings_but_fails_a_broken_run(
    tmp_path: Path, vulture_exit: int, step_passes: bool
) -> None:
    command = re.search(r"run: (uv run vulture.*)$", WORKFLOW, re.MULTILINE)
    assert command, "ci.yml has no vulture step"
    uv = tmp_path / "uv"
    uv.write_text(f"#!/bin/sh\nexit {vulture_exit}\n")
    uv.chmod(0o755)
    result = subprocess.run(
        ["bash", "-ec", command[1]], env={"PATH": f"{tmp_path}:{os.environ['PATH']}"}
    )
    assert (result.returncode == 0) is step_passes
