import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
SCRIPT = ROOT / "scripts/squash-subject.py"
TITLE = "fix(deps): bump the python-dependencies group with 1 update"
RELEASELESS = "chore(deps-dev): bump the python-dependencies group with 1 update"


def lock(**versions: str) -> str:
    """A uv.lock where app ships typer -> click and develops with pytest -> pluggy."""
    v = {"typer": "1", "click": "1", "rich": "1", "pytest": "1", "pluggy": "1"}
    v |= {"pyinstaller": "1", "pyinstaller-hooks-contrib": "1", "altgraph": "1"}
    v |= dict.fromkeys(("packaging",), "1") | versions
    edges = {"typer": ["click"], "pytest": ["pluggy"], "pyinstaller": ["altgraph", "packaging"]}
    text = """version = 1
[[package]]
name = "app"
version = "1"
source = { editable = "." }
dependencies = [{ name = "typer", extra = ["fancy"] }]
[package.dev-dependencies]
dev = [{ name = "pytest" }, { name = "pyinstaller" }]
"""
    for name, version in v.items():
        deps = ", ".join(f'{{ name = "{d}" }}' for d in edges.get(name, []))
        text += f'[[package]]\nname = "{name}"\nversion = "{version}"\ndependencies = [{deps}]\n'
        if name == "typer":
            text += '[package.optional-dependencies]\nfancy = [{ name = "rich" }]\n'
    return text


def subject(tmp_path: Path, title: str, head: str) -> str:
    (tmp_path / "base.lock").write_text(lock())
    (tmp_path / "head.lock").write_text(head)
    run = subprocess.run(  # noqa: S603
        [sys.executable, "-I", SCRIPT, title, tmp_path / "base.lock", tmp_path / "head.lock"],
        capture_output=True,
        text=True,
        check=True,
    )
    return run.stdout.strip()


@pytest.mark.parametrize("package", ["pytest", "pluggy"])
def test_development_only_bump_does_not_release(tmp_path: Path, package: str) -> None:
    assert subject(tmp_path, TITLE, lock(**{package: "2"})) == RELEASELESS


@pytest.mark.parametrize("package", ["typer", "click", "rich"])
def test_shipped_bump_keeps_its_title(tmp_path: Path, package: str) -> None:
    assert subject(tmp_path, TITLE, lock(**{package: "2", "pluggy": "2"})) == TITLE


def test_shipped_change_in_a_development_bump_releases(tmp_path: Path) -> None:
    assert subject(tmp_path, RELEASELESS, lock(pytest="2", click="2")) == TITLE


@pytest.mark.parametrize("prefix", ["chore:", "chore(deps):"])
def test_any_releaseless_dependency_prefix_releases_a_shipped_change(
    tmp_path: Path, prefix: str
) -> None:
    title = RELEASELESS.replace("chore(deps-dev):", prefix)
    assert subject(tmp_path, title, lock(click="2")) == TITLE


@pytest.mark.parametrize("package", ["pyinstaller", "pyinstaller-hooks-contrib"])
@pytest.mark.parametrize("title", [TITLE, RELEASELESS])
def test_code_bundled_into_the_binary_releases(tmp_path: Path, package: str, title: str) -> None:
    assert subject(tmp_path, title, lock(**{package: "2"})) == TITLE


@pytest.mark.parametrize("package", ["altgraph", "packaging"])
def test_a_build_only_dependency_of_the_bundler_does_not_release(
    tmp_path: Path, package: str
) -> None:
    assert subject(tmp_path, TITLE, lock(**{package: "2"})) == RELEASELESS


def test_a_lock_without_the_project_is_an_error(tmp_path: Path) -> None:
    headless = lock(pluggy="2").replace('editable = "."', 'registry = "x"')
    with pytest.raises(subprocess.CalledProcessError):
        subject(tmp_path, TITLE, headless)


def test_unchanged_lock_keeps_its_title(tmp_path: Path) -> None:
    assert subject(tmp_path, TITLE, lock()) == TITLE


def test_releaseless_title_is_left_alone(tmp_path: Path) -> None:
    title = "ci(deps): bump an action"
    assert subject(tmp_path, title, lock(pluggy="2")) == title


def test_auto_merge_uses_the_subject_and_drops_a_stale_one() -> None:
    workflow = (ROOT / ".github/workflows/dependabot-auto-merge.yml").read_text()
    assert 'fetch scripts/squash-subject.py "$BASE_SHA"' in workflow
    assert '--subject "$SUBJECT"' in workflow
    # Disarmed before anything that can fail, or a stale subject stays armed.
    assert workflow.index("--disable-auto") < workflow.index("fetch scripts/")
    assert "actions/checkout" not in workflow
    # A GITHUB_TOKEN merge starts no workflow on main.
    assert "on: pull_request_target\n" in workflow
    assert "secrets.GITHUB_TOKEN" not in workflow
    # What keeps a fork's pull request from being merged with the token.
    assert "github.event.pull_request.user.login == 'dependabot[bot]' &&" in workflow
    assert "github.event.pull_request.head.repo.full_name == github.repository &&" in workflow
