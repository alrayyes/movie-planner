"""The hooks stay quiet and judge only what's being committed."""

import json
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


def test_the_commit_hook_sorts_package_json() -> None:
    lines = _lines("lefthook.yml")
    job = lines.index("    - name: sort-package-json")

    assert lines[job + 1 : job + 4] == [
        '      glob: "package.json"',
        "      run: bunx sort-package-json {staged_files}",
        "      stage_fixed: true",
    ]


def test_push_and_ci_fail_on_an_unsorted_package_json() -> None:
    scripts = json.loads((ROOT / "package.json").read_text())["scripts"]
    assert scripts["sort:check"] == "sort-package-json --check"

    assert "      run: bun run sort:check" in _lines("lefthook.yml")
    assert "bun run sort:check" in (ROOT / ".github/workflows/ci.yml").read_text()
