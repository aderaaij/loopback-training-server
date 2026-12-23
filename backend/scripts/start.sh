#!/bin/bash
set -e

# Compose starts this container once Postgres answers; hosting platforms
# often do not wait, so give a database that is still starting up to 90 seconds.
# Never fails: when it is still not there, the steps below say why.
echo "Waiting for the database..."
python -m app.db_wait 90 || true

# Safety net before schema changes: dumps only when migrations are pending
# and backups are enabled + writable; warns and continues otherwise.
echo "Pre-migration backup check..."
python -m app.backup pre-migrate || echo "pre-migration backup check failed (continuing)"

echo "Running database migrations..."
alembic upgrade head

echo "Bootstrapping admin user (if configured)..."
if [ -n "${BOOTSTRAP_ADMIN_PASSWORD:-}" ]; then
    # A password is set so that first-run setup is never open, which matters
    # most on a public address. If bootstrap cannot make sure of that, the
    # server does not start.
    python -m app.cli bootstrap || { echo "bootstrap failed: not starting with first-run setup open"; exit 1; }
else
    python -m app.cli bootstrap || echo "bootstrap skipped/failed (non-fatal)"
fi

# exec: the server takes this shell's place as the container's first process,
# the one `docker stop` signals. A shell there passes nothing on: every stop,
# restart and upgrade waited out Docker's 10 seconds and then killed the
# server in the middle of whatever it was doing.
echo "Starting Training API..."
if [ "$ENVIRONMENT" = "LOCAL" ]; then
    exec fastapi dev app/main.py --host 0.0.0.0 --port 8001
else
    exec fastapi run app/main.py --host 0.0.0.0 --port 8001
fi
