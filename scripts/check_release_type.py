"""Reject a `fix:` or `feat:` that only touches CI or tests.

Those two types cut a release, and such a change gives a user nothing.

usage: check_release_type.py hook MESSAGE_FILE     (commit-msg)
       check_release_type.py range BASE HEAD       (every commit in a pull request)
       check_release_type.py title TITLE < FILES   (a pull request's title)
"""

import re
import subprocess
import sys
from pathlib import Path

RELEASE_TYPE = re.compile(r"^(fix|feat)(\([^)]*\))?!?:")
# These two scripts build what is released; every other one serves CI.
SHIPPED_SCRIPTS = {"scripts/build-binary.sh", "scripts/generate-man.sh"}


def is_ci_or_test(path: str) -> bool:
    if path.startswith("scripts/"):
        return path not in SHIPPED_SCRIPTS
    # docker/ holds the linters' and CI's images; the root Dockerfile ships.
    return path == "lefthook.yml" or path.startswith(("tests/", ".github/", "docker/"))


def problem(subject: str, files: list[str]) -> str | None:
    if not (RELEASE_TYPE.match(subject) and files and all(map(is_ci_or_test, files))):
        return None
    suggested = "test:" if all(f.startswith("tests/") for f in files) else "ci:"
    return (
        f"'{subject}' only touches CI or tests, so it would cut a release "
        f"with nothing in it. Use {suggested} instead."
    )


def git(*args: str) -> list[str]:
    result = subprocess.run(["git", *args], check=True, capture_output=True, text=True)
    return result.stdout.splitlines()


def staged_files(subject: str) -> list[str]:
    # An amend keeps the subject and stages only the addition, so compare with
    # the commit being replaced.
    amending = git("log", "-1", "--format=%s") == [subject]
    base = "HEAD~1" if amending else "HEAD"
    return git("diff", "--cached", "--no-renames", "--name-only", base)


def main(mode: str, *args: str) -> int:
    if mode == "hook":
        subject = Path(args[0]).read_text().partition("\n")[0]
        found = [problem(subject, staged_files(subject))]
    elif mode == "range":
        commits = git("log", "--no-merges", "--format=%H %s", f"{args[0]}..{args[1]}")
        found = [
            problem(subject, git("diff-tree", "--no-commit-id", "--name-only", "-r", sha))
            for sha, _, subject in (commit.partition(" ") for commit in commits)
        ]
    else:
        found = [problem(args[0], sys.stdin.read().splitlines())]
    for message in filter(None, found):
        print(message, file=sys.stderr)
    return 1 if any(found) else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
