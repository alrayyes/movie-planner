# slim (Debian, glibc), not alpine: a transitive dependency (lxml, via
# icalendar's recurring-events extra) ships manylinux wheels built against
# glibc, so alpine's musl would force a from-source compile instead of
# using the prebuilt wheel.
FROM ghcr.io/astral-sh/uv:0.14.0@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f AS uv
FROM python:3.14-slim-bookworm@sha256:416f0db2a2b561945630cef9877a7ea0581b27449eb9fd9df42f03e1b74b5b63 AS builder

COPY --from=uv /uv /usr/local/bin/uv

WORKDIR /build
COPY pyproject.toml uv.lock README.md ./
COPY src/ src/

# Built at its final runtime path (not the default /build/.venv) so the
# console-script shebangs uv bakes in still resolve after the venv is
# copied into the runtime stage below.
ENV UV_PROJECT_ENVIRONMENT=/opt/venv
RUN uv sync --frozen --no-dev --no-editable

# Not part of the shipped image — `docker build .` never reaches this
# stage since it isn't an ancestor of the final one below. Built with
# `docker build --target pyinstaller` by scripts/build-binary.sh, to
# freeze the CLI into one binary for .deb/.rpm packaging on the same
# glibc floor this runtime image already targets (see the header
# comment above).
FROM builder AS pyinstaller
# PyInstaller shells out to objdump to inspect the shared libraries it
# bundles; not part of the slim base image.
RUN apt-get update && apt-get install -y --no-install-recommends binutils=2.40-2 \
  && rm -rf /var/lib/apt/lists/*
# No development dependencies: PyInstaller follows optional imports, so any
# tool installed here can end up in the binary. --no-sync stops uv run putting
# them back. PyInstaller itself depends on setuptools, which nothing at runtime
# does: left in, its vendored copies stand in for optional imports.
RUN uv sync --frozen --no-editable --no-dev --group build && \
  uv run --no-sync pyinstaller --onefile --exclude-module setuptools \
    --name movie-planner --distpath /dist /opt/venv/bin/movie-planner

# Its own image, sharing no runtime container with movie-planner's own -
# separate credentials, separate mounted config, separate least-privilege
# footprint. See openspec/changes/add-imap-pathe-mail-import/design.md's
# "Separate Docker image" decision. Not the default `docker build .`
# target - build with `--target pathe-mail-import` explicitly; the
# movie-planner stage below stays last so the existing default build
# (and the release job that publishes it) is unaffected by this stage
# existing at all.
FROM python:3.14-slim-bookworm@sha256:416f0db2a2b561945630cef9877a7ea0581b27449eb9fd9df42f03e1b74b5b63 AS pathe-mail-import

RUN useradd --create-home --uid 1000 pathemailimport
COPY --from=builder --chown=pathemailimport:pathemailimport /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

USER pathemailimport
WORKDIR /home/pathemailimport
ENTRYPOINT ["pathe-mail-import"]

FROM python:3.14-slim-bookworm@sha256:416f0db2a2b561945630cef9877a7ea0581b27449eb9fd9df42f03e1b74b5b63

RUN useradd --create-home --uid 1000 movieplanner
COPY --from=builder --chown=movieplanner:movieplanner /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

USER movieplanner
WORKDIR /home/movieplanner
ENTRYPOINT ["movie-planner"]
