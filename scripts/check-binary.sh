#!/usr/bin/env bash
# Fails if the frozen binary could hold development tools. Run inside the
# Dockerfile's pyinstaller stage, with its virtualenv on PATH.
set -euo pipefail

# PyInstaller picks up whatever is installed, so none of it may be there.
if python -c 'import pytest' 2>/dev/null; then
  echo "development dependencies are installed in the build stage" >&2
  exit 1
fi

listing=$(pyi-archive_viewer -r -l "$1")
# A listing without the project's own package means nothing was inspected.
name=$(basename "$1")
if ! grep -qF "'${name//-/_}" <<<"$listing"; then
  echo "cannot read the contents of $1" >&2
  exit 1
fi

tools='_pytest|pytest|mypy|mutmut|ruff|bandit|testcontainers|vulture|coverage|pip_audit|click_man'
found=$(grep -oE "'($tools)[.']" <<<"$listing" | sort -u || true)
if [ -n "$found" ]; then
  echo "development tools in $1: $(echo "$found" | tr -d "'." | tr '\n' ' ')" >&2
  exit 1
fi
