# Not built into anything shipped. It is the only place the ltex-cli-plus image
# is pinned: scripts/lint-mechanics.sh reads this FROM line for the hooks, the
# package scripts and CI, and Dependabot's docker ecosystem bumps it here.
#
# 18.7.0-fix1 rather than 19.0.0: 19.0.0 shifts spans and reports fragments such
# as " The docke" (ltex-plus/ltex-ls-plus#226). The tag is runnable as a host uid.
FROM ghcr.io/alrayyes/ltex-cli-plus:18.7.0-fix1@sha256:919131c2a3f06ced09bb45b5b34b0ba12e4bf9be74280248596e365cbd0d325c
