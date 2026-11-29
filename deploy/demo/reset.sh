#!/usr/bin/env bash
# Wipe the public demo and seed it again.
#
# The seed data is anchored to today's date, so a demo left alone goes stale;
# and the reviewers' account is writable, so anything a reviewer changed
# (including its password) or synced from their own phone stays until the next
# reset. Run this once to bring the demo up, then nightly from the systemd
# timer.
#
# With DEMO_PUBLIC_USERNAME set, a second account with the same data is seeded
# and then locked: read-only, for a password that is published.
set -euo pipefail

repo="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$repo"

env_file="deploy/demo/.env"
if [[ ! -f "$env_file" ]]; then
  echo "error: $env_file not found — copy deploy/demo/.env.example and fill it in" >&2
  exit 1
fi
set -a
# shellcheck disable=SC1090
. "$env_file"
set +a

: "${DEMO_ADMIN_PASSWORD:?set DEMO_ADMIN_PASSWORD in $env_file}"
: "${DEMO_ATHLETE_PASSWORD:?set DEMO_ATHLETE_PASSWORD in $env_file}"

compose=(docker compose --env-file "$env_file"
  -f docker-compose.demo.yml -f deploy/demo/docker-compose.public.yml)

# The app has no port on the host and no way out of its network
# (docker-compose.public.yml), so everything that talks to it runs inside its
# own container, where the API is at 127.0.0.1:8001.
in_app() { "${compose[@]}" exec -T app "$@"; }

# Standard input is closed off: `exec -T` hands it to the container, and would
# swallow the rest of a script this one is being run from.
health() {
  in_app python3 -c 'import urllib.request
print(urllib.request.urlopen("http://127.0.0.1:8001/api/health", timeout=5).read().decode())' \
    </dev/null 2>/dev/null
}

# The seed script is not in the image. It needs nothing but Python, so it is
# fed to the container's interpreter on standard input.
seed() {
  in_app python3 - --url http://127.0.0.1:8001 --admin-password "$DEMO_ADMIN_PASSWORD" "$@" \
    <scripts/seed_demo.py >/dev/null
}

# A registry hiccup must not leave the demo stale: reset with the images
# already on the host and pick up the new one tomorrow.
"${compose[@]}" pull --quiet || echo "warning: image pull failed, reusing local images" >&2
"${compose[@]}" down --volumes
"${compose[@]}" up --detach --no-build

echo "waiting for the API…"
for _ in $(seq 1 60); do
  if health | grep -q '"database": *"ok"'; then
    ready=1
    break
  fi
  sleep 2
done
if [[ -z "${ready:-}" ]]; then
  echo "error: the API did not become healthy" >&2
  "${compose[@]}" logs --tail 40 app >&2
  exit 1
fi

seed --athlete-username "${DEMO_ATHLETE_USERNAME:-sofia}" --athlete-password "$DEMO_ATHLETE_PASSWORD"

if [[ -n "${DEMO_PUBLIC_USERNAME:-}" ]]; then
  : "${DEMO_PUBLIC_PASSWORD:?set DEMO_PUBLIC_PASSWORD in $env_file}"
  seed --athlete-username "$DEMO_PUBLIC_USERNAME" --athlete-password "$DEMO_PUBLIC_PASSWORD" --read-only
fi

echo "demo reset and seeded: $(health)"
