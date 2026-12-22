#!/usr/bin/env python3
"""Fail unless every given sdist uses pax (POSIX) tar headers.

PyPI will require new source distributions to be pax archives. Python's
tarfile can't tell the formats apart on read, so this reads the header
magic: GNU archives carry "ustar  \0", POSIX and pax ones "ustar\0" and
version "00".

Usage: check-sdist-format.py dist/*.tar.gz
"""

import gzip
import sys

POSIX_MAGIC = b"ustar\x0000"
GNU_MAGIC = b"ustar  \x00"
BLOCK = 512


def header_magics(path: str) -> set[bytes]:
    with gzip.open(path) as fh:
        raw = fh.read()
    magics: set[bytes] = set()
    pos = 0
    while pos + BLOCK <= len(raw):
        header = raw[pos : pos + BLOCK]
        if header == b"\x00" * BLOCK:
            break
        magics.add(header[257:265])
        size = int(header[124:135].split(b"\x00")[0] or b"0", 8)
        pos += BLOCK + ((size + BLOCK - 1) // BLOCK) * BLOCK
    return magics


def main(paths: list[str]) -> int:
    if not paths:
        print("usage: check-sdist-format.py FILE.tar.gz...", file=sys.stderr)
        return 2
    status = 0
    for path in paths:
        magics = header_magics(path)
        if magics == {POSIX_MAGIC}:
            print(f"ok: {path} uses pax headers")
        elif GNU_MAGIC in magics:
            print(f"error: {path} uses GNU tar headers; build with uv 0.13.0 or later")
            status = 1
        else:
            print(f"error: {path} has unrecognised tar headers: {sorted(magics)!r}")
            status = 1
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
