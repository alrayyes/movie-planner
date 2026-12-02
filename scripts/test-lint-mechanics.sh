#!/usr/bin/env bash
# lint-mechanics.sh checks the whole tree when run bare (CI), and only the
# Markdown it is given when the pre-push hook passes the pushed files, so a push
# that changed one document doesn't start a JVM over all of them. A fake docker
# on PATH records what it was handed. The tool comes from the image pinned in
# .github/ltex/Dockerfile and from nowhere else: no host binary, no download.
# The hook's glob and the pins are checked statically.
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

failed=0
fail() {
  echo "FAIL: $1"
  failed=1
}

export HOME="$tmp/home" XDG_CACHE_HOME="$tmp/home/.cache"
mkdir -p "$HOME" "$tmp/bin" "$tmp/repo/scripts" "$tmp/repo/.github/ltex"
cp "${SCRIPT:-$root/scripts/lint-mechanics.sh}" "$tmp/repo/scripts/lint-mechanics.sh"
cp "$root/.github/ltex/Dockerfile" "$tmp/repo/.github/ltex/Dockerfile"
# The fake records the whole command line, then the files after the image
# (everything past the image that is not a --flag), and exits as told.
cat >"$tmp/bin/docker" <<FAKE
#!/usr/bin/env bash
printf '%s\n' "\$@" >"$tmp/argv"
seen=0
: >"$tmp/seen"
for a in "\$@"; do
  if [ "\$seen" = 1 ]; then case "\$a" in --*) ;; *) echo "\$a" >>"$tmp/seen" ;; esac; fi
  case "\$a" in ghcr.io/*) seen=1 ;; esac
done
exit "\${FAKE_DOCKER_EXIT:-0}"
FAKE
chmod +x "$tmp/bin/docker"
# A host ltex that must never be reached.
printf '#!/bin/sh\ntouch "%s/host-ltex-called"\n' "$tmp" >"$tmp/bin/ltex-cli-plus"
chmod +x "$tmp/bin/ltex-cli-plus"

cd "$tmp/repo"
git init -q
echo '{}' >.ltex.json
for f in README.md docs.md CHANGELOG.md openspec/changes/x.md openspec/specs/y.md .claude/z.md; do
  mkdir -p "$(dirname "$f")"
  echo hi >"$f"
done
echo hi >docs.md.bak
git add -A

# run [args…]: what the fake ltex saw, space-joined and sorted.
run() {
  rm -f "$tmp/seen"
  PATH="$tmp/bin:$PATH" scripts/lint-mechanics.sh "$@" >/dev/null 2>&1
  echo "$?" >"$tmp/status"
  if [ -f "$tmp/seen" ]; then LC_ALL=C sort "$tmp/seen" | tr '\n' ' '; else echo none; fi
}

[ "$(run)" = "README.md docs.md " ] || fail "bare run is not the whole tree minus exclusions: $(run)"
[ "$(run docs.md)" = "docs.md " ] || fail "a pushed file is not the only one checked: $(run docs.md)"
[ "$(run docs.md src/main.go)" = "docs.md " ] || fail "a non-Markdown file reached ltex: $(run docs.md src/main.go)"
[ "$(run CHANGELOG.md openspec/changes/x.md openspec/specs/y.md .claude/z.md)" = "none" ] || fail "excluded files were checked"
[ "$(run README.md docs.md)" = "README.md docs.md " ] || fail "only the first of two pushed files was checked: $(run README.md docs.md)"
[ "$(run docs.md.bak)" = "none" ] || fail "a file that merely contains a Markdown name was checked"
run CHANGELOG.md >/dev/null
[ "$(cat "$tmp/status")" = 0 ] || fail "a push with no prose must exit 0"
[ "$(run README.md .ltex.json)" = "README.md docs.md " ] || fail "a push with Markdown and .ltex.json did not check the whole tree: $(run README.md .ltex.json)"
[ "$(run docs.md scripts/lint-mechanics.sh)" = "README.md docs.md " ] || fail "a push with Markdown and the script did not check the whole tree"
[ "$(run .ltex.json)" = "README.md docs.md " ] || fail "a config-only push did not check the whole tree: $(run .ltex.json)"
[ "$(run scripts/lint-mechanics.sh)" = "README.md docs.md " ] || fail "a script-only push did not check the whole tree"

[ ! -e "$tmp/host-ltex-called" ] || fail "a host ltex-cli-plus was used instead of the image"

# The pinned image, as the user, with the real working directory mounted.
run >/dev/null
pin=$(sed -n 's/^FROM //p' .github/ltex/Dockerfile)
case "$pin" in *:*@sha256:*) ;; *) fail "the Dockerfile pin is not tag and digest: $pin" ;; esac
grep -Fxq -- "$pin" "$tmp/argv" || fail "docker was not run with the pinned image"
grep -Fxq -- "$(id -u):$(id -g)" "$tmp/argv" || fail "docker was not run as the host user"
grep -Fxq -- "$(pwd -P):$(pwd -P)" "$tmp/argv" || fail "the physical working directory was not mounted"

# A nonzero exit from the container fails the script.
FAKE_DOCKER_EXIT=3 PATH="$tmp/bin:$PATH" scripts/lint-mechanics.sh >/dev/null 2>&1 &&
  fail "a failing container did not fail the script"

# No Docker: exit 127 with a message, however a host ltex or curl might help.
mkdir -p "$tmp/nobin"
for t in git grep dirname sed id head tr sort cat; do ln -s "$(command -v "$t")" "$tmp/nobin/$t"; done
printf '#!/bin/sh\ntouch "%s/curl-called"\n' "$tmp" >"$tmp/nobin/curl"
cp "$tmp/bin/ltex-cli-plus" "$tmp/nobin/ltex-cli-plus"
chmod +x "$tmp/nobin/curl"
set +e
msg=$(PATH="$tmp/nobin" "$(command -v bash)" scripts/lint-mechanics.sh 2>&1)
status=$?
set -e
[ "$status" = 127 ] || fail "no Docker did not exit 127 (got $status)"
grep -qi docker <<<"$msg" || fail "no Docker did not say so"
[ ! -e "$tmp/curl-called" ] || fail "a download was attempted"
[ ! -e "$tmp/host-ltex-called" ] || fail "a host ltex-cli-plus was used without Docker"
[ ! -e "$XDG_CACHE_HOME/ltex-ls-plus" ] || fail "an ltex cache was created"

cd "$root"
job=$(awk '/^    - name: mechanics$/{p=1;print;next} /^    - name:/{p=0} p' lefthook.yml)
grep -q 'glob:' <<<"$job" || fail "the mechanics hook has no glob, so every push starts a JVM"
grep -Fq '{push_files}' <<<"$job" || fail "the mechanics hook does not pass the pushed files"
grep -Fq '.ltex.json' <<<"$job" || fail "the mechanics hook ignores a change to .ltex.json"
grep -Fq 'lint-mechanics.sh' <<<"$job" || fail "the mechanics hook does not run lint-mechanics.sh"

# The script carries no tier but the image.
for word in 'command -v ltex' curl 'tar ' JAVA_HOME; do
  ! grep -Fq -- "$word" scripts/lint-mechanics.sh || fail "lint-mechanics.sh still has a '$word' tier"
done

# One pin each, in a Dockerfile Dependabot moves; hooks and CI read it.
hl=$(sed -n 's/^FROM //p' .github/hadolint/Dockerfile)
case "$hl" in hadolint/hadolint:*@sha256:*) ;; *) fail "the hadolint pin is not tag and digest: $hl" ;; esac
for f in lefthook.yml .github/workflows/*.yml scripts/*.sh; do
  case "$f" in scripts/test-lint-mechanics.sh) continue ;; esac
  ! grep -Eq 'ltex-cli-plus:[0-9]|hadolint/hadolint:[a-z0-9]' "$f" || fail "$f writes an image pin of its own"
done
grep -Fq 'scripts/hadolint.sh' lefthook.yml || fail "lefthook does not run hadolint from the pinned image"
grep -Fq 'scripts/hadolint.sh' .github/workflows/ci.yml || fail "CI does not run hadolint from the pinned image"
! grep -Eq '^ *container:' .github/workflows/prose.yml || fail "prose.yml runs mechanics in its own container, a second pin"
grep -Fq 'scripts/lint-mechanics.sh' .github/workflows/prose.yml || fail "CI does not run lint-mechanics.sh"
grep -Fq '/.github/ltex' .github/dependabot.yml || fail "Dependabot does not watch the ltex pin"
grep -Fq '/.github/hadolint' .github/dependabot.yml || fail "Dependabot does not watch the hadolint pin"

exit "$failed"
