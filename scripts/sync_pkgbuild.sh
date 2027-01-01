#!/usr/bin/env bash
# Commit the released version to PKGBUILD on main. release-please can't: the
# checksum is of a tarball that only exists once the tag does.
#
# Same rule as sync_uv_lock.sh: each attempt starts from the latest branch tip,
# and a failure warns and exits 0, because the publish jobs need this job.
#
# usage: sync_pkgbuild.sh <tag> [branch]   (default branch: main)
set -euo pipefail

tag="${1:?usage: sync_pkgbuild.sh <tag> [branch]}"
branch="${2:-main}"
bump="$(cd "$(dirname "$0")" && pwd)/bump_pkgbuild.sh"

for attempt in 1 2 3; do
  git fetch --quiet origin "$branch"
  git reset --quiet --hard "origin/$branch"
  if ! "$bump" "$tag"; then
    echo "Could not bump PKGBUILD (attempt $attempt of 3)."
    continue
  fi
  if git diff --quiet -- PKGBUILD; then
    echo "PKGBUILD already records $tag."
    exit 0
  fi
  git config user.name 'movie-planner release job'
  git config user.email 'alrayyes@users.noreply.github.com'
  git add PKGBUILD
  git commit --quiet -m "chore(aur): sync PKGBUILD to the release [skip ci]"
  if git push --quiet origin "HEAD:$branch"; then
    exit 0
  fi
  echo "Push rejected (attempt $attempt of 3), retrying from the latest $branch."
done

echo "::warning::PKGBUILD was not synced to $tag. Run scripts/bump_pkgbuild.sh $tag and commit it."
exit 0
