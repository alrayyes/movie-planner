# Notes for agents

[CONTRIBUTING.md](CONTRIBUTING.md) covers setup, everyday commands, and how the
project fits together. Read it first.

## Test tiers

Put a test in the lowest tier that can prove the behaviour, and write it first.
All the Python tiers live in `tests/`.

- **Unit:** one module, with fakes from `tests/fakes.py`, in
  `tests/test_<module>.py`.
- **Command:** a command through Typer's `CliRunner`, mostly in
  `tests/test_cli.py`. The export, list filter, venue, import, and mail import
  commands have their own files.
- **Process:** the three tools piped together, in
  `tests/test_mail_import_pipe_e2e.py`.
- **Container:** a real CalDAV or IMAP server, in `tests/test_e2e.py` and
  `tests/test_mail_import_imap_e2e.py`. Needs Docker.
- **Repository tooling:** scripts, hooks, workflows, and packaging, in
  `tests/test_<script or file>.py`.
- **Shell:** the secret scan and prose lint wrappers, in `scripts/test-*.sh`. The
  secret scan test needs Docker.

```sh
uv run pytest                      # every Python tier
uv run pytest tests/test_store.py  # one file
# every Python tier that runs without Docker
uv run pytest --ignore=tests/test_e2e.py --ignore=tests/test_mail_import_imap_e2e.py
./scripts/test-secret-scan.sh
./scripts/test-lint-mechanics.sh
```

A new repository tooling test also goes in the `--ignore` list under
`[tool.mutmut]` in `pyproject.toml`: mutation testing can't see those files.
