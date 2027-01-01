#!/usr/bin/env bash
# Point ./PKGBUILD at a release: its version, and the checksum of its tarball.
# The release job runs this twice, for the AUR push and for the copy on main.
#
# usage: bump_pkgbuild.sh <tag>   (e.g. movie-planner-v1.2.3)
set -euo pipefail

tag="${1:?usage: bump_pkgbuild.sh <tag>}"
repository="${GITHUB_REPOSITORY:-alrayyes/movie-planner}"

tarball="$(mktemp)"
trap 'rm -f "$tarball"' EXIT
curl -fsSL --retry 3 --max-time 60 -o "$tarball" "https://github.com/$repository/archive/$tag.tar.gz"
sha256="$(sha256sum "$tarball" | cut -d' ' -f1)"

sed -i \
  -e "s/^pkgver=.*/pkgver=${tag##*-v}/" \
  -e "s/^pkgrel=.*/pkgrel=1/" \
  -e "/^sha256sums=(/{n;s/'[0-9a-f]\{64\}'/'$sha256'/}" \
  PKGBUILD
