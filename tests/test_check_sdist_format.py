"""The sdist format check: PyPI wants pax tar headers, uv 0.12.x wrote GNU ones."""

from __future__ import annotations

import importlib.util
import io
import tarfile
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "check-sdist-format.py"
spec = importlib.util.spec_from_file_location("check_sdist_format", SCRIPT)
assert spec is not None and spec.loader is not None
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


def make_sdist(path: Path, fmt: int) -> Path:
    """Write a tiny sdist whose tar headers use the given tarfile format."""
    with tarfile.open(path, "w:gz", format=fmt) as tar:
        for name, body in (
            ("pkg-1.0/PKG-INFO", b"Metadata-Version: 2.4\n"),
            ("pkg-1.0/" + "deep/" * 30 + "module.py", b"x = 1\n"),
            ("pkg-1.0/empty.txt", b""),
        ):
            info = tarfile.TarInfo(name)
            info.size = len(body)
            tar.addfile(info, io.BytesIO(body))
    return path


def test_a_pax_archive_passes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    sdist = make_sdist(tmp_path / "pkg-1.0.tar.gz", tarfile.PAX_FORMAT)

    assert check.main([str(sdist)]) == 0
    assert "uses pax headers" in capsys.readouterr().out


def test_a_gnu_archive_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    sdist = make_sdist(tmp_path / "pkg-1.0.tar.gz", tarfile.GNU_FORMAT)

    assert check.main([str(sdist)]) == 1
    assert "GNU tar headers" in capsys.readouterr().out


def test_one_gnu_archive_among_several_fails_the_run(tmp_path: Path) -> None:
    good = make_sdist(tmp_path / "good-1.0.tar.gz", tarfile.PAX_FORMAT)
    bad = make_sdist(tmp_path / "bad-1.0.tar.gz", tarfile.GNU_FORMAT)

    assert check.main([str(good), str(bad)]) == 1


def test_no_files_is_a_usage_error() -> None:
    assert check.main([]) == 2
