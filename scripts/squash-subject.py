"""Print the squash subject for a Dependabot pull request.

Dependabot counts a transitive uv dependency as production, so a bump that only
touches development tooling arrives as `fix:` and would cut a release.

usage: squash-subject.py TITLE BASE_LOCK HEAD_LOCK
"""

import re
import sys
import tomllib
from pathlib import Path
from typing import Any

# Development dependencies whose code ends up inside the released binary: the
# bootloader, the runtime hooks and the modules PyInstaller pulls in with them
# (check with `pyi-archive_viewer`). Its other dependencies are build-time only.
BUNDLED = {"pyinstaller", "pyinstaller-hooks-contrib", "packaging"}


def read(path: str) -> list[dict[str, Any]]:
    packages: list[dict[str, Any]] = tomllib.loads(Path(path).read_text())["package"]
    return packages


def versions(packages: list[dict[str, Any]]) -> set[tuple[str, str]]:
    # The project itself has its own version, which release-please bumps.
    return {(p["name"], p.get("version", "")) for p in packages if not is_project(p)}


def is_project(package: dict[str, Any]) -> bool:
    source = package.get("source", {})
    return "." in (source.get("editable"), source.get("virtual"))


def shipped(packages: list[dict[str, Any]]) -> set[str]:
    """Names reachable from what the project depends on, dev groups excluded."""
    projects = list(filter(is_project, packages))
    if not projects:
        raise ValueError("uv.lock has no entry for the project itself")
    todo = []
    for project in projects:
        todo += project.get("dependencies", [])
        for extra in project.get("optional-dependencies", {}).values():
            todo += extra
    seen: set[tuple[str, str]] = set()
    while todo:
        wanted = todo.pop()
        for extra in ["", *wanted.get("extra", [])]:
            if (wanted["name"], extra) in seen:
                continue
            seen.add((wanted["name"], extra))
            for package in packages:
                if package["name"] != wanted["name"]:
                    continue
                if extra:
                    todo += package.get("optional-dependencies", {}).get(extra, [])
                else:
                    todo += package.get("dependencies", [])
    return {name for name, _ in seen}


def main(title: str, base_path: str, head_path: str) -> None:
    base, head = read(base_path), read(head_path)
    changed = {name for name, _ in versions(base) ^ versions(head)}
    if changed & (shipped(base) | shipped(head) | BUNDLED):
        # A development bump can drag a shipped package along with it.
        title = re.sub(r"^chore(\([^)]*\))?:", "fix(deps):", title)
    elif changed:
        title = re.sub(r"^fix(\([^)]*\))?:", "chore(deps-dev):", title)
    print(title)


if __name__ == "__main__":
    main(*sys.argv[1:])
