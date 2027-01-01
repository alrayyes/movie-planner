"""Dependabot can't open a pull request for a Dockerfile under .github/.

Only its github-actions ecosystem may write there, so GitHub refuses the others
with a 400 (dependabot/dependabot-core#15237).
"""

import re
from pathlib import Path

ROOT = Path(__file__).parent.parent
CONFIG = (ROOT / ".github/dependabot.yml").read_text()
TOOLS = ["archlinux", "debian", "fedora", "gitleaks", "hadolint", "ltex", "nfpm", "vale"]


def test_dependabot_watches_every_tool_image_outside_dot_github() -> None:
    watched = re.findall(r"package-ecosystem: docker\n\s+directory: /(\S+)", CONFIG)
    pinned = [str(f.parent.relative_to(ROOT)) for f in ROOT.glob("docker/*/Dockerfile")]
    assert sorted(watched) == sorted(pinned)
    assert sorted(pinned) == [f"docker/{name}" for name in TOOLS]


def test_no_dockerfile_is_left_under_dot_github() -> None:
    assert not list(ROOT.glob(".github/**/Dockerfile"))
