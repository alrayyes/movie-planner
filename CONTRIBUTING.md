# Contributing

## Getting set up

- **Python 3.14 or newer.** `.python-version` names the exact patch release,
  which uv downloads if you don't have it.
- **[uv](https://docs.astral.sh/uv/)**. Not installed by default — one-time
  setup:

  ```sh
  curl -LsSf https://astral.sh/uv/install.sh | sh
  ```

  Confirm it worked with `uv --version`. `uv sync` then creates `.venv`
  and installs everything pinned in `uv.lock`.

- **[bun](https://bun.sh)** for the tooling that isn't Python —
  commitlint, Biome, markdownlint, and the
  [lefthook](https://lefthook.dev) that runs the git hooks. There's a
  `package.json`, but nothing here is JavaScript; it exists only so those
  tools resolve and stay pinned.
- **[Vale](https://vale.sh)**, for the style tier of the prose lint, needs
  nothing beyond Docker: `scripts/vale.sh` runs it from a
  [container image](https://github.com/alrayyes/vale) that carries its style
  packages. `docker/vale/Dockerfile` is the one place the image is pinned,
  and Dependabot bumps it there.

  `ltex-cli-plus` and hadolint run the same way, from images pinned in
  `docker/ltex/Dockerfile` and `docker/hadolint/Dockerfile`. Without Docker
  the hooks fail and say so. The pre-push hook checks only the Markdown in
  your push, and all of it when `.ltex.json` or `scripts/lint-mechanics.sh`
  changed. CI, and `bun run lint:mechanics` by hand, check every document.

- **[Docker](https://docs.docker.com/engine/install/)**, running locally,
  for the hooks that scan for secrets, lint and build. gitleaks scans the
  staged changes at commit and the whole history at push, through
  `scripts/gitleaks.sh` from the image `docker/gitleaks/Dockerfile` pins.
  hadolint runs at commit, the plain `docker build` at push.

  The images the workflows run are pinned the same way, under `docker/`, so
  Dependabot can update them. Add a new one there, not in a workflow.
  Bumps to the Arch, Debian, Fedora and `nfpm` images aren't merged
  automatically, because no required check runs them: merge them once `aur`
  and `package-linux` pass. A new Python release is taken by hand.

Two commands install the linters and the git hooks:

```sh
uv sync
bun install
```

An uninstalled hook silently does nothing, which is worse than not having
one, so `bun install`'s `prepare` script runs `lefthook install` for you.
You find out at the pipeline otherwise, not at the commit.

## Everyday commands

Every one of these is what a hook or CI runs — see `lefthook.yml` and
`.github/workflows/*.yml` for exactly which.

```sh
uv run pytest
uv run pytest --cov=movie_planner --cov-report=term-missing
uv run ruff check          # the linter
uv run ruff check --fix    # its fixer
uv run vulture             # unused code, report only
uv run ruff format         # the formatter; add --check for the check-only form
uv run mypy                # strict type checking, src/ and tests/
uv run bandit -r src/movie_planner   # static security scan
uv run mutmut run          # mutation testing, then `uv run mutmut results`
uv run python scripts/help-screenshot.py   # redraw the README screenshot

bun run format:check       # biome format, add --write to fix
bun run lint:md
bun run lint:prose         # vale
bun run lint:mechanics     # ltex-cli-plus
```

`mypy` runs in `strict` mode across both `src/` and `tests/`.
`mutmut run` itself is still non-blocking on its own exit code — it skips
`test_e2e.py` (rerunning a real Baikal container per mutant would make a
25-second check take hours) and always exits 0 regardless of survivor
count. The dotfiles-wide rule says a surviving mutant should always block
a merge, but this repo has 817 pre-existing survivors (checked
2026-09-09, after excluding the known-false-positive class below) and
flipping that switch directly would fail every PR over debt nobody
touched — that backlog is worked down module by module.

**The actual gate is `scripts/check_mutmut_survivors.py`**, run
right after `mutmut run` in both `pre-push` and CI. It compares each file
your branch touches against `.mutmut-baseline.json` — a survivor count
per file — and fails only when a touched file has _more_ survivors now
than the baseline allows. A file you never touched can carry any amount
of pre-existing debt without blocking your PR; a file you did touch can't
gain a new one.

```sh
uv run mutmut run "movie_planner.cli.*"
uv run python scripts/check_mutmut_survivors.py check src/movie_planner/cli.py
```

`pre-push` and CI run only the mutants of the files your branch touches,
because the gate reads nothing else: a full run is about 5,100
mutants and took 17 to 21 minutes on CI. A change with no `src/` file
skips the run. `scripts/check_mutmut_survivors.py mutant-globs <file>...`
prints the glob each file maps to. If your branch has no merge base with
`main`, or touches a package's `__init__.py`, the run covers everything.

If your change genuinely lowers a file's survivor count (you added a test
that kills a mutant nobody had covered before), ratchet the baseline down
in the same PR. Run `uv run mutmut run` in full first: `generate` refuses
when any mutant was never run, because a baseline written from a scoped run
would drop every other file.

```sh
uv run python scripts/check_mutmut_survivors.py generate
```

The baseline only ever needs lowering, never raising — the script itself
refuses to pass a file whose count went up, so there's no legitimate
reason to hand-edit `.mutmut-baseline.json` upward. If you hit one, that's
a sign the new code needs a test, not a bigger number.

**Known false positive**: `movie_planner.venue_locations.x__add`'s mutants are
permanently excluded from every file's count (`EXCLUDED_MUTANT_PREFIXES` in the
script). `mutmut`'s coverage-based test selection attributes any mutant on code
that runs once at import (before any test starts) to whichever test happens to
finish first in the whole suite, not one that actually exercises it. Its
"survived" status doesn't reflect a real gap. Add a future exclusion there only
with the same kind of investigated, documented justification — never to silence
a real one.

### Auditing dependencies by hand

No hook runs the dependency audit. CI's `audit` job does, and fails only on
advisories a pull request adds; a hook can't compare against the base and would
fail on advisories already on `main`. To check by hand, run `bun audit` and
`uv run pip-audit`.

## How it fits together

`src/movie_planner/` holds everything importable — `cli.py` is the
[Typer](https://typer.tiangolo.com) app. No `src/movie_planner/commands/`
tree: that shape earns its keep the day a second command needs its own
file. Tests live in `tests/`, driven through `typer.testing.CliRunner` —
Typer's wrapper over Click's own test runner, invoking the command
in-process rather than shelling out.

## Adding a new import format

`movie-planner import` reads whatever `IMPORT_FORMATS` (in
[`src/movie_planner/importers.py`](src/movie_planner/importers.py))
has registered, keyed by file suffix - `cli.py` never branches on a
specific format, only on whether the suffix is in that dict. The same
shape `pathe-mail-import`'s own ["Adding a second cinema
chain"](docs/pathe-mail-import.md#adding-a-second-cinema-chain) uses:
a registry a new adapter plugs into, not a branch to edit.

Adding a format (a Letterboxd export, XLSX, any other bulk source)
means:

1. Write a function `parse(path, medium=None)` returning a
   `list[ParsedRow]` (`medium` is the `--medium` flag, for a
   format whose file doesn't say where it was watched; raise
   `MediumRequiredError` when you need it and it's missing, and `import`
   stops before writing anything). `parse_csv` and `parse_json` are the
   reference implementations - both end up calling the shared
   `_row_from_dict` helper, worth reusing if your format is also
   naturally row-shaped. A `ParsedRow` is either a populated `ImportRow`
   (see its fields for what a row can carry) or a populated `error`
   string - never both; `run_import` reports every failed row back to the
   caller rather than aborting the whole file on one bad line.
2. Register it: `IMPORT_FORMATS[".xlsx"] = ImportFormat(name="xlsx",
parse=parse_xlsx)`. The `name` is what shows up as the entry's
   provenance later - keep it short and lowercase, same
   style as `"csv"`/`"json"`.
3. Nothing else changes. `movie-planner import <file>` picks up the
   new suffix automatically; the "unsupported file type" error already
   lists every registered format, not a hardcoded string.

A second format with the same suffix, as a Letterboxd `diary.csv` or an IMDb
`ratings.csv` shares `.csv` with a native file, is told apart inside the
suffix's parser by its header, as `parse_csv` does. A row that parses fine but
shouldn't be imported (an IMDb series) comes back as a `ParsedRow` with
`skipped` set to the reason: `run_import` counts it as skipped, not failed.

Test the parser the same way `tests/test_import.py` already tests
`parse_csv`/`parse_json`: valid rows, a row missing a required field,
a row with a bad value (a date that doesn't parse, for example) - each
producing the right `ParsedRow`, not an unhandled exception.

## OMDb usage in issues

OMDb enforces a request cap (1000/day on the free tier this project
uses), and this codebase already avoids unnecessary calls in more than
one place - `run_import` skips the OMDb lookup entirely for a row
that's a detected duplicate, and `OmdbClient` caches a match per
`(title, year)` for the life of one run so the same title looked up
twice in a batch only makes one HTTP call. Any issue or PR touching
`import`, `sync`, or anything else that fetches ratings should state
that minimization explicitly as a testable acceptance criterion or
definition-of-done item - "duplicate/already-logged entries never
trigger a lookup," "a title looked up once in a run is never
re-fetched" - not leave it as an implicit expectation nobody wrote
down. Concrete and testable, the same bar `skills/write-issue/`
already holds every acceptance criterion to.

## TMDb usage (trailer lookup)

TMDb's free tier has no comparable daily cap to OMDb's, so this isn't the
same minimization pressure - but `TmdbClient` still caches by `imdb_id`
for the life of one run, same reasoning as `OmdbClient`. Trailer lookup
only ever runs immediately after a successful OMDb match, reusing the
`imdb_id` that match already returned rather than doing its own title
search - see `_fetch_trailer_or_warn` in `cli.py`. It's opportunistic
throughout: no `tmdb.api_key` configured, no match, or no official
YouTube trailer are all the same "no trailer" outcome, never an error
that blocks the rest of the command.

## Verifying a change against the real setup

Before running a full `sync refresh` (or any other command that touches
every entry) against the real database to confirm a change works, scope
it to the 5 most recently logged entries first - `movie-planner list
--limit 5` to find them, then `--from`/`--to`/`--date` to scope the
verification run to just those. Cheap, fast, and it catches a broken
change before it burns OMDb quota or pushes hundreds of malformed
calendar updates. Only run the full, unscoped command once the small
sample confirms the change does what it's supposed to.

## Dead code

ruff finds unused imports and variables, not a function nothing calls.
[vulture](https://github.com/jendrikseipp/vulture) does: `uv run vulture`. It
runs in CI only, over `src` and never `tests`, so code only a test calls
still shows up. A finding never fails the build. A broken run does. Its settings
are under `[tool.vulture]` in `pyproject.toml`.

The findings that were there when the check arrived are in
`vulture_whitelist.py`: false positives, public API and names not settled yet.
Entries match by name, so one hides every unused name like it. Only remove
entries.

## Commit messages

[Conventional Commits](https://www.conventionalcommits.org/):
`type(scope): description`, types `feat`/`fix`/`docs`/`style`/`refactor`/
`perf`/`test`/`build`/`ci`/`chore`/`revert`. Subject under 50 characters,
lowercase, no trailing full stop. commitlint enforces the shape at
commit-msg and again in CI; the length and case rules are tighter than
what it checks, so hold to them anyway.

## Branching, review, and release

Every change goes through a pull request — nothing is pushed straight to
`main`. Branch protection on `main` enforces that.

The pull request **title** has to be a valid Conventional Commit too —
`pr-title.yml` checks it. commitlint only ever reads commit objects, and a
squash merge defaults its commit message to the pull request title, so this
is the only check standing between a badly titled pull request and a bad
message on `main`.

`fix:` and `feat:` cut a release, so `scripts/check_release_type.py` rejects
either on a change that only touches CI or tests: `tests/`, `.github/`,
`docker/`, `lefthook.yml` and the CI scripts. Use `test:` or `ci:` there. It
runs in the `commit-msg` hook, on every commit of a pull request, and on the
title.

Once a pull request's checks are green, squash-merge it and delete the
branch. [release-please](https://github.com/googleapis/release-please)
reads the Conventional Commits on `main` and keeps a release pull request
open with the next version and changelog entry, read from `pyproject.toml`;
merging that one tags the release. Nobody picks a version by hand.

The release job then commits to `main` twice: `uv.lock`'s recorded version, and
the version and tarball checksum in `PKGBUILD` (`scripts/sync_pkgbuild.sh`).
Neither failing stops the release. `flake.nix` reads its version from
`pyproject.toml`, so it needs no step.

Dependabot titles a transitive `uv` bump `fix:` even when only development
tooling uses it. `dependabot-auto-merge` reads `uv.lock` before and after
(`scripts/squash-subject.py`) and squashes those as `chore(deps-dev):`, so they
don't cut a release. A bump that moves a shipped package stays `fix:`.
`pyinstaller` and `pyinstaller-hooks-contrib` count as shipped, because their
code is inside the binary.

The binary is built from the runtime dependencies plus the `binary` dependency
group, because `pyinstaller` picks up whatever else is installed.
`scripts/check-binary.sh` fails the build if a development tool gets in.
