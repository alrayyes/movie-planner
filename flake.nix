{
  description = "CLI that logs watched movies and syncs them to a CalDAV calendar";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    flake-utils.url = "github:numtide/flake-utils";
  };

  outputs =
    {
      self,
      nixpkgs,
      flake-utils,
    }:
    flake-utils.lib.eachDefaultSystem (
      system:
      let
        pkgs = import nixpkgs { inherit system; };
        # nixos-unstable's python3 is already 3.14, but its uv-build
        # (0.11.28 as of writing) is older than this project's own
        # `[build-system] requires = ["uv-build>=0.12.5,<1"]` —
        # confirmed live: `buildPythonApplication`'s pypa build hook
        # enforces that range and refuses the older one outright
        # ("Unmet dependencies ... found: 0.11.28"). Overridden here
        # to a version inside that range (CI pins a newer uv for `uv build`;
        # this override only builds the wheel), built the same way nixpkgs' own uv-build
        # derivation is (rustPlatform + maturin), just at a newer tag.
        python3 = pkgs.python3.override {
          # A blanket mapAttrs-based doCheck=false across the whole
          # python3Packages set was tried here and reverted: it silently
          # didn't take effect — httpcore2's own flaky test still ran and
          # failed under it, confirmed live, for reasons not fully
          # understood without a local `nix repl` to inspect the actual
          # fixed-point self-reference. Back to naming each offender
          # explicitly, which has reliably worked every time so far.
          packageOverrides = _self: super: {
            uv-build = super.uv-build.overrideAttrs (old: rec {
              version = "0.12.7";
              src = pkgs.fetchFromGitHub {
                owner = "astral-sh";
                repo = "uv";
                tag = version;
                hash = "sha256-RprHadjzR5LsiYYhryIGOiIQkRKVWJwyE63UXrzN62g=";
              };
              cargoDeps = pkgs.rustPlatform.fetchCargoVendor {
                inherit (old) pname;
                inherit version src;
                hash = "sha256-zEZNPEI7GLkWJ49jd8jS+VsuijaW8/ZMWyus3VFcZPo=";
              };
            });

            # A transitive checkInput of nixpkgs' own `caldav` (via
            # niquests), unrelated to this project. Its own test suite
            # has a flaky asyncio timing assertion
            # (tests/httpcore2/test_cancellations.py::is_idle) that
            # failed a real CI run here — nixpkgs' problem to fix, not
            # this flake's; disabling checks on this one dependency is
            # the least invasive way to stop depending on it passing.
            httpcore2 = super.httpcore2.overrideAttrs (_: {
              doCheck = false;
            });

            # Another transitive checkInput of nixpkgs' own `caldav`
            # (via aiohttp -> proxy-py -> pytest-httpbin), unrelated to
            # this project. Its test suite makes a real SSH connection
            # (test_channel_can_be_used_as_context_manager), which times
            # out in Nix's network-isolated build sandbox — confirmed
            # live ("AuthenticationException: Authentication timeout"),
            # same root cause and same fix as httpcore2 above.
            paramiko = super.paramiko.overrideAttrs (_: {
              doCheck = false;
            });

            # nixpkgs' own `caldav` runs its own upstream test suite as
            # part of building the package — ~15 minutes
            # (895.55s/0:14:55, confirmed live), on every build that
            # can't restore it from a binary cache. It's testing caldav
            # itself, not this project, and movie-planner's own doCheck
            # below already says CI runs the real suite outside Nix —
            # the same reasoning applies one level up the dependency
            # tree.
            caldav = super.caldav.overrideAttrs (_: {
              doCheck = false;
            });

            # A real runtime dependency of caldav (not just a
            # check-time one), so it still gets built regardless of
            # caldav's own doCheck. Its own parser/codec test matrix is
            # large enough to be the dominant cost of the whole build
            # on its own — confirmed live, still running after the
            # three overrides above.
            aiohttp = super.aiohttp.overrideAttrs (_: {
              doCheck = false;
            });
          };
        };
        # Kept in sync with pyproject.toml's [project].version by hand —
        # release-please owns that file, not this one.
        version = "0.8.1";

        # Not in nixpkgs at all (confirmed: no click-man attribute in
        # python3Packages) — a small enough package (its only
        # dependency is click, already in nixpkgs) to vendor directly
        # rather than drop the man-page generation it enables.
        clickMan = python3.pkgs.buildPythonPackage {
          pname = "click-man";
          version = "0.5.1";
          format = "wheel";
          src = pkgs.fetchurl {
            url = "https://files.pythonhosted.org/packages/e1/37/34e03579eb583a587edba458599af6d82715a617e685dbe2ff30e4238930/click_man-0.5.1-py3-none-any.whl";
            sha256 = "ed63caf6d6bf04f2b1fb198a1a764daea9785ad29f303b2962418a417541a6ce";
          };
          propagatedBuildInputs = [ python3.pkgs.click ];
          doCheck = false;
        };
      in
      {
        packages.default = python3.pkgs.buildPythonApplication {
          pname = "movie-planner";
          inherit version;
          pyproject = true;

          src = ./.;

          # This project's own build backend (astral-sh/uv's uv_build),
          # same as every other packaging path in this repo.
          build-system = [ python3.pkgs.uv-build ];

          # Depends on nixpkgs' own versions of these rather than
          # vendoring pyproject.toml's exact pins — nixpkgs versions its
          # Python packages itself, the same tradeoff the AUR PKGBUILD's
          # depends=() already makes for the same reason (see
          # openspec/changes/archive/2026-09-01-add-os-packaging/design.md).
          dependencies = with python3.pkgs; [
            caldav
            httpx
            icalendar
            questionary
            rapidfuzz
            tomlkit
            typer
          ];

          # nixos-unstable's caldav (3.3.0), icalendar (7.2.2), typer
          # (0.25.1), and tomlkit (0.15.0) all lag behind this project's
          # own exact pins (caldav==3.3.1, icalendar==7.3, typer==0.27.2,
          # tomlkit==0.15.1) — confirmed live: pythonRuntimeDepsCheckHook
          # enforces the built wheel's own `==` metadata against what's
          # actually resolved and fails outright otherwise ("caldav==3.3.1
          # not satisfied by version 3.3.0", "icalendar==7.3 not satisfied
          # by version 7.2.2", "tomlkit==0.15.1 not satisfied by version
          # 0.15.0"). Relaxed rather than overridden to non-nixpkgs
          # versions (the way uv-build is, above) — same "use nixpkgs'
          # own versions" tradeoff the `dependencies` list just above
          # already makes.
          #
          # rapidfuzz (issue #330): a different case, not just lagging -
          # nixpkgs has never packaged 3.14.6 at all (its own commit
          # history for pkgs/development/python-modules/rapidfuzz tops
          # out at 3.14.3 -> 3.14.5, no later bump exists yet), so no
          # nixpkgs revision, however recent, satisfies pyproject.toml's
          # rapidfuzz==3.14.6 pin. Same fix as the others above, not a
          # version-override the way uv-build gets one - rapidfuzz is a
          # runtime dependency covered by the same "use nixpkgs' own
          # versions" tradeoff, and 3.14.5 -> 3.14.6 is a patch bump with
          # no behavior this project depends on.
          #
          # httpx (issue #530): pyproject.toml pins httpx==0.29.0 and
          # the pinned nixpkgs ships 0.28.1, so the runtime-deps check
          # failed with "httpx==0.29.0 not satisfied by version 0.28.1".
          # Same lag, same fix. Drop the entry once nixpkgs ships 0.29.
          pythonRelaxDeps = [
            "caldav"
            "httpx"
            "icalendar"
            "rapidfuzz"
            "tomlkit"
            "typer"
          ];

          nativeBuildInputs = [
            clickMan
            pkgs.installShellFiles
            python3.pkgs.pythonRelaxDepsHook
          ];

          # One man page per command and subcommand, generated straight
          # from the just-installed package — the same click-man
          # approach scripts/generate-man.sh uses for the .deb/.rpm/AUR
          # paths, just invoked directly since scripts/generate-man.sh
          # itself is uv-specific and needs network access Nix's
          # sandboxed build doesn't have.
          postInstall = ''
            PYTHONPATH="$out/${python3.sitePackages}:$PYTHONPATH" ${python3.interpreter} -c "
            import datetime
            import typer.main
            from click_man.core import write_man_pages
            from movie_planner.cli import app
            write_man_pages('movie-planner', typer.main.get_command(app), version='${version}', target_dir='.', date=datetime.date.today())
            "
            for page in ./*.1; do
              installManPage "$page"
            done
          '';

          # The test suite spins up a real Baikal container via
          # testcontainers, which needs a Docker daemon Nix's sandboxed
          # build doesn't have. CI already runs the full suite outside
          # Nix; this build only proves the package itself is correct.
          doCheck = false;

          meta = {
            description = "CLI that logs watched movies and syncs them to a CalDAV calendar";
            homepage = "https://github.com/alrayyes/movie-planner";
            license = pkgs.lib.licenses.gpl3Only;
            mainProgram = "movie-planner";
            maintainers = [
              {
                name = "Ryan Kes";
                email = "alias+nix@ryankes.eu";
              }
            ];
          };
        };

        apps.default = flake-utils.lib.mkApp { drv = self.packages.${system}.default; };
      }
    );
}
