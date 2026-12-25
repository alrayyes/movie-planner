#!/usr/bin/env bash
# Fails if the frozen binary holds development tools. Run inside the
# Dockerfile's pyinstaller stage, which has pyi-archive_viewer.
set -euo pipefail

found=$(pyi-archive_viewer -r -l "$1" |
  grep -oE "'(_pytest|pytest|mypy|mutmut|ruff|bandit|testcontainers)[.']" | sort -u || true)
if [ -n "$found" ]; then
  echo "development tools in $1: $(echo "$found" | tr -d "'." | tr '\n' ' ')" >&2
  exit 1
fi
