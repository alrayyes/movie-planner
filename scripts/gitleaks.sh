#!/bin/sh
# Runs gitleaks from the image docker/gitleaks/Dockerfile pins, over the
# repository the caller is in. The hooks and CI share it so they cannot run
# different versions. No Docker, no gitleaks.
set -eu
pin=$(cd "$(dirname "$0")/.." && pwd -P)/docker/gitleaks/Dockerfile
image=$(sed -n 's/^FROM //p' "$pin")
if ! command -v docker >/dev/null 2>&1; then
  echo "gitleaks runs from a container image, and docker is not installed" >&2
  exit 127
fi
dir=$(git rev-parse --show-toplevel)
# A linked worktree keeps its objects outside its own directory. Writable,
# because --diff-merges=remerge writes temporary objects.
common=$(cd "$(git rev-parse --git-common-dir)" && pwd -P)
# A hook may point git at a temporary index, and the scan has to read that one.
exec docker run --rm --network=none --cap-drop=ALL \
  --security-opt=no-new-privileges --user "$(id -u):$(id -g)" \
  --volume "$dir:$dir" --volume "$common:$common" --workdir "$dir" \
  ${GIT_INDEX_FILE:+--env "GIT_INDEX_FILE=$GIT_INDEX_FILE"} "$image" "$@"
