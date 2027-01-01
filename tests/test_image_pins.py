"""Nothing the build pulls is left floating.

Dependabot reads Dockerfiles, not images written inside a workflow, so each
image a workflow runs is pinned in docker/ and read from there.
"""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
CONFIG = (ROOT / ".github/dependabot.yml").read_text()
WORKFLOWS = sorted(ROOT.glob(".github/workflows/*.yml"))


def _updates(ecosystem: str) -> list[str]:
    blocks = CONFIG.split("\n  - package-ecosystem: ")[1:]
    return [block for block in blocks if block.startswith(f"{ecosystem}\n")]


@pytest.mark.parametrize("ecosystem", ["uv", "github-actions", "bun"])
def test_major_updates_are_grouped(ecosystem: str) -> None:
    [block] = _updates(ecosystem)
    assert "update-types: [major]" in block


def test_dependabot_watches_the_root_dockerfile() -> None:
    assert any("directory: /\n" in block for block in _updates("docker"))


def test_python_is_pinned_to_a_patch_release() -> None:
    assert re.fullmatch(r"3\.\d+\.\d+\n", (ROOT / ".python-version").read_text())


@pytest.mark.parametrize("workflow", WORKFLOWS, ids=lambda path: path.name)
def test_no_workflow_writes_an_image_inline(workflow: Path) -> None:
    text = workflow.read_text()
    assert "@sha256:" not in text
    assert not re.search(r"^\s*(container|image):\s*[a-z]", text, re.MULTILINE)


@pytest.mark.parametrize(
    "dockerfile", sorted(ROOT.glob("docker/*/Dockerfile")), ids=lambda path: path.parent.name
)
def test_every_tool_image_has_a_tag_and_a_digest(dockerfile: Path) -> None:
    [image] = re.findall(r"^FROM (\S+)$", dockerfile.read_text(), re.MULTILINE)
    assert re.fullmatch(r"[^:@]+:[^:@]+@sha256:[0-9a-f]{64}", image)


def test_mutmut_skips_this_file() -> None:
    """Its sandbox has no .github/ or docker/, so collecting this would fail."""
    assert '"--ignore=tests/test_image_pins.py"' in (ROOT / "pyproject.toml").read_text()


@pytest.mark.parametrize("image", ["archlinux", "debian", "fedora", "nfpm"])
def test_an_image_no_required_check_runs_is_not_auto_merged(image: str) -> None:
    workflow = (ROOT / ".github/workflows/dependabot-auto-merge.yml").read_text()
    assert f"'dependabot/docker/docker/{image}/'" in workflow


def test_the_pages_job_waits_for_the_image_job() -> None:
    ci = (ROOT / ".github/workflows/ci.yml").read_text()
    [needs] = re.findall(r"^  pages:\n(?:.*\n)*?    needs:\s*\[([^\]]*)\]", ci, re.MULTILINE)
    assert "arch-image" in needs


def test_a_new_python_release_is_not_taken_by_itself() -> None:
    [root] = [block for block in _updates("docker") if "directory: /\n" in block]
    assert "dependency-name: python" in root
    assert "version-update:semver-minor" in root
    assert "version-update:semver-major" in root
