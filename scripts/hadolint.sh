#!/bin/sh
# Runs hadolint from the image .github/hadolint/Dockerfile pins, over the
# Dockerfile paths it is given, with the repository mounted read-only. The hooks
# and CI share it so they cannot run different versions. No Docker, no hadolint.
set -eu
cd "$(dirname "$0")/.."
if ! command -v docker >/dev/null 2>&1; then
  echo "hadolint runs from a container image, and docker is not installed" >&2
  exit 127
fi
image=$(sed -n 's/^FROM //p' .github/hadolint/Dockerfile)
dir=$(pwd -P)
exec docker run --rm --user "$(id -u):$(id -g)" \
  --volume "$dir:$dir:ro" --workdir "$dir" "$image" hadolint "$@"
