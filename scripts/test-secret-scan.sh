#!/bin/sh
# On pull_request the checkout is a detached merge commit: no branch or tag
# reaches it, so gitleaks.yml's --log-opts has to name HEAD or the pull
# request's own commits go unread.
set -eu

# A hook exports GIT_DIR, which would point every git call below at this repo.
# shellcheck disable=SC2046 # one variable name per word
unset $(git rev-parse --local-env-vars)
export GIT_CONFIG_GLOBAL=/dev/null GIT_AUTHOR_NAME=test GIT_COMMITTER_NAME=test
export GIT_AUTHOR_EMAIL=test@example.invalid GIT_COMMITTER_EMAIL=test@example.invalid

opts=$(sed -n 's/.*--log-opts="\([^"]*\)".*/\1/p' "$(dirname "$0")/../.github/workflows/gitleaks.yml")
repo=$(mktemp -d)
trap 'rm -rf "$repo"' EXIT
git -C "$repo" init -q -b main
git -C "$repo" commit -q --allow-empty -m base
git -C "$repo" checkout -q --detach
git -C "$repo" commit -q --allow-empty -m 'from the pull request'
git -C "$repo" branch -q -D main

# shellcheck disable=SC2086 # the options are several words
if [ -z "$opts" ] || ! git -C "$repo" log --format=%s $opts | grep -qx 'from the pull request'; then
	echo "gitleaks.yml: --log-opts=\"$opts\" skips a commit only HEAD reaches" >&2
	exit 1
fi
echo "ok: the secret scan reads a commit only HEAD reaches"
