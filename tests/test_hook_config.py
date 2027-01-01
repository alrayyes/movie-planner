"""The hooks stay quiet and judge only what's being committed."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _lines(name: str) -> list[str]:
    return (ROOT / name).read_text().splitlines()


def test_lefthook_prints_only_failures() -> None:
    lines = _lines("lefthook.yml")

    assert lines[lines.index("output:") + 1] == "  - failure"


def test_the_commit_hook_lints_only_the_staged_markdown() -> None:
    # Without --no-globs the config's own globs lint the whole tree as well.
    assert "      run: bunx markdownlint-cli2 --no-globs {staged_files}" in _lines("lefthook.yml")


def test_lock_files_stay_out_of_diffs() -> None:
    assert "flake.lock -diff" in _lines(".gitattributes")
