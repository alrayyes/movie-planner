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

# git shows no patch for a merge unless it's asked to, so a line typed while
# resolving one would go unread.
commit_line() {
	echo "$1" >"$repo/f"
	git -C "$repo" add f
	git -C "$repo" commit -q -m "$1"
}
commit_line base
git -C "$repo" branch -q other
commit_line ours
ours=$(git -C "$repo" rev-parse HEAD)
git -C "$repo" checkout -q other
commit_line theirs
git -C "$repo" checkout -q --detach "$ours"
git -C "$repo" merge -q other >/dev/null 2>&1 || :
commit_line 'typed while resolving'
# Without a second parent there was no conflict to resolve and nothing is proved.
git -C "$repo" rev-parse -q --verify 'HEAD^2' >/dev/null

# shellcheck disable=SC2086 # the options are several words
if ! git -C "$repo" log -p -U0 --format= $opts | grep -qx '+typed while resolving'; then
	echo "gitleaks.yml: --log-opts=\"$opts\" skips what a merge resolution adds" >&2
	exit 1
fi
echo "ok: the secret scan reads what a merge resolution adds"

# gitleaks exits 0 when git fails under it, so a guard reads its log.
guard="$(dirname "$0")/fail-on-git-error.sh"
status=0
sh "$guard" sh -c 'echo "ERR [git] fatal: no objects" >&2' >/dev/null 2>&1 || status=$?
if [ "$status" -ne 1 ]; then
	echo "fail-on-git-error.sh: a scan git failed in passed" >&2
	exit 1
fi
sh "$guard" true
status=0
sh "$guard" sh -c 'exit 3' >/dev/null 2>&1 || status=$?
if [ "$status" -ne 3 ]; then
	echo "fail-on-git-error.sh: the scan's own exit code was lost" >&2
	exit 1
fi
if ! grep -Eq 'fail-on-git-error.sh (\./scripts/gitleaks\.sh git)' "$(dirname "$0")/../.github/workflows/gitleaks.yml"; then
	echo ".github/workflows/gitleaks.yml: the scan doesn't run through fail-on-git-error.sh" >&2
	exit 1
fi
echo "ok: the secret scan fails when git does"

# The hooks and CI scan through one wrapper, which has to fail on a staged
# secret. The token is made up here, so none is ever committed.
wrapper=$(cd "$(dirname "$0")" && pwd -P)/gitleaks.sh
token=ghp_$(LC_ALL=C tr -dc 'A-Za-z0-9' </dev/urandom | head -c 36)
git -C "$repo" checkout -q -f --detach
echo "token = \"$token\"" >"$repo/leak"
git -C "$repo" add leak
if (cd "$repo" && "$wrapper" git --staged --redact --no-banner) >/dev/null 2>&1; then
	echo "gitleaks.sh: a staged secret passed" >&2
	exit 1
fi
git -C "$repo" rm -q -f leak
if ! (cd "$repo" && "$wrapper" git --staged --redact --no-banner) >/dev/null 2>&1; then
	echo "gitleaks.sh: a clean index failed" >&2
	exit 1
fi
echo "ok: the pinned scanner fails on a staged secret"

# The pre-commit hook has to fail when git fails under gitleaks, which exits 0
# then. An alternate object store that isn't there is one way to get that.
if ! grep -q 'run: ./scripts/fail-on-git-error.sh ./scripts/gitleaks.sh git --staged' "$(dirname "$0")/../lefthook.yml"; then
	echo "lefthook.yml: the staged scan doesn't run through fail-on-git-error.sh" >&2
	exit 1
fi
echo "ok: the pre-commit scan is guarded against a git failure"

# A tool that commits through its own index may keep it outside the repository.
outside=$(mktemp -d)
trap 'rm -rf "$repo" "$outside"' EXIT
export GIT_INDEX_FILE="$outside/index"
git -C "$repo" read-tree HEAD
echo "token = \"$token\"" >"$repo/leak"
git -C "$repo" add leak
if (cd "$repo" && "$wrapper" git --staged --redact --no-banner) >/dev/null 2>&1; then
	echo "gitleaks.sh: a secret staged in an index outside the repository passed" >&2
	exit 1
fi
unset GIT_INDEX_FILE
echo "ok: the scan reads an index outside the repository"
