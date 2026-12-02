#!/usr/bin/env bash
# Grammar, spelling and the phonetic article, over the prose this repository
# owns. The tier with a right answer, so it fails rather than advises.
#
# Runs ltex-cli-plus from the image .github/ltex/Dockerfile pins, in the
# pre-push hook and in CI alike. There is no host-binary tier and no download
# tier: without Docker the script exits 127 and says so.
set -uo pipefail

cd "$(dirname "$0")/.."

if ! command -v docker >/dev/null 2>&1; then
  echo "ltex-cli-plus runs from a container image, and docker is not installed" >&2
  exit 127
fi

IMAGE=$(sed -n 's/^FROM //p' .github/ltex/Dockerfile)
DIR=$(pwd -P)

# CHANGELOG.md is written by the release job, and OpenSpec's generated
# artifacts and Claude Code's own scaffolding follow their own
# conventions; correcting any of them is not this script's business.
all=$(git ls-files '*.md' | grep -v '^CHANGELOG.md$' | grep -v '^openspec/' | grep -v '^\.claude/')

# Run bare (CI, `bun run lint:mechanics`), it checks all of them. The pre-push
# hook passes the files in the push: only the Markdown among them is checked,
# so a push that changed one document doesn't start a JVM over every one. A push
# that includes .ltex.json or this script, which can change the verdict on any
# file, checks them all, as CI would.
files=$all
if [ $# -gt 0 ]; then
  if printf '%s\n' "$@" | grep -Eq '^(\.ltex\.json|scripts/lint-mechanics\.sh)$'; then
    files=$all
  else
    pushed=$(printf '%s\n' "$@" | grep -Fx -f <(printf '%s\n' "$all") || true)
    if [ -z "$pushed" ]; then
      echo "No prose in this push for ltex to check."
      exit 0
    fi
    files=$pushed
  fi
fi

# The image's own entrypoint is ltex-cli-plus. Run as the host user so nothing
# it writes is root-owned, with the physical working directory mounted at the
# same path.
run_ltex() {
  docker run --rm --user "$(id -u):$(id -g)" -v "$DIR:$DIR" -w "$DIR" "$IMAGE" "$@"
}

echo "Checking:"
echo "$files"

# shellcheck disable=SC2086
run_ltex --client-configuration=.ltex.json $files
status=$?

# ltex-cli-plus exits 3 when it finds something, not 1. Testing for a specific
# code would pass a failing document, so this tests for non-zero.
if [ $status -ne 0 ]; then
  echo "ltex found grammar or spelling problems (exit $status)" >&2
  exit 1
fi
