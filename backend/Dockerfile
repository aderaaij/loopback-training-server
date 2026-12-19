# Build context is the REPO ROOT (see docker-compose.yml) so this image can
# bake in the React dashboard from ../frontend alongside the backend.

# --platform=$BUILDPLATFORM: the frontend output is static files, so this stage
# always runs on the build host's native arch (no QEMU emulation of npm when
# cross-building the multi-arch image in CI).
FROM --platform=$BUILDPLATFORM node:22-slim AS frontend
WORKDIR /fe
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ .
RUN npm run build

FROM python:3.13-slim AS builder

RUN apt-get update && \
    apt-get install -y --no-install-recommends build-essential libpq-dev && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

ENV VIRTUAL_ENV=/opt/venv
RUN uv venv $VIRTUAL_ENV
ENV PATH="$VIRTUAL_ENV/bin:$PATH"

# The coach MCP is a path dependency of the backend (../mcp in pyproject), so
# it has to sit beside /app before the sync. uv builds it into a wheel in
# /opt/venv, which is the only thing the final stage takes from here.
COPY mcp/ /mcp/
COPY backend/pyproject.toml backend/uv.lock ./
# Exactly what uv.lock pins, installed into /opt/venv. Resolving the pyproject
# ranges instead is how an upstream release (fastmcp 4.0) broke CI with no
# change here. --locked fails the build if the lock has drifted from
# pyproject. The app isn't installed as a package (and isn't copied yet),
# hence --no-install-project — which still installs the MCP path dependency.
ENV UV_PROJECT_ENVIRONMENT=$VIRTUAL_ENV
RUN uv sync --locked --no-install-project --extra test

COPY backend/ .

FROM python:3.13-slim

# pg_dump for the server's own backups (app/backup.py). pg_dump refuses to dump
# a server of a newer major version than its own, so this is client 18 from
# PostgreSQL's own apt repository (PGDG, https://wiki.postgresql.org/wiki/Apt)
# rather than Debian trixie's 17: it backs up Postgres 16 (the compose
# default), 17 and 18 (the default on Render and Railway). A database on a
# newer Postgres needs a newer client: raise PG_CLIENT_MAJOR.
# - The repository key is the one Debian's postgresql-client-common ships, at
#   the path the PGDG page uses, so nothing is fetched outside apt. The suite
#   is the base image's codename from /etc/os-release (trixie today), so a new
#   Debian under python:3.13-slim gets its own suite. No deb-src: no sources
#   are built here.
# - One client package and nothing else: not Debian's client, and not the
#   postgresql-client metapackage, which follows PGDG's newest version. pg_dump
#   on PATH is Debian's pg_wrapper, which runs the newest client installed;
#   with one installed that is this one, and the build stops if pg_dump
#   reports another major version.
# - libpq5 and postgresql-client-common come from PGDG too. psycopg[binary]
#   carries its own libpq and does not load the system one.
ARG PG_CLIENT_MAJOR=18
RUN apt-get update && \
    apt-get install -y --no-install-recommends postgresql-client-common && \
    . /etc/os-release && \
    printf '%s\n' \
        'Types: deb' \
        'URIs: https://apt.postgresql.org/pub/repos/apt' \
        "Suites: ${VERSION_CODENAME}-pgdg" \
        "Architectures: $(dpkg --print-architecture)" \
        'Components: main' \
        'Signed-By: /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc' \
        > /etc/apt/sources.list.d/pgdg.sources && \
    apt-get update && \
    apt-get install -y --no-install-recommends \
        libpq5 postgresql-client-common "postgresql-client-${PG_CLIENT_MAJOR}" && \
    pg_dump --version | grep -q "^pg_dump (PostgreSQL) ${PG_CLIENT_MAJOR}\." && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY --from=builder /app /app
COPY --from=frontend /fe/dist /app/static
ENV VIRTUAL_ENV=/opt/venv
ENV PATH="/opt/venv/bin:$PATH"

EXPOSE 8001

# Ties the image to its record in the MCP Registry (server.json at the
# repository root): the registry only accepts a record whose name is on the
# image it points at. tests/test_registry_manifest.py keeps the two the same.
LABEL io.modelcontextprotocol.server.name="io.github.aderaaij/loopback-training-server"

CMD ["bash", "scripts/start.sh"]
