# Loopback Server as a Railway template

A Railway template is made in a Railway account and published from there; nothing in this repository creates one. This file is the recipe for the maintainer who creates it, and it works the same for anyone who wants to set Loopback up by hand in a Railway project of their own. What a user reads is the README's [Hosting on Railway or Render](../../README.md#hosting-on-railway-or-render).

**Not tried on Railway yet.** This was written from Railway's documentation and checked against the server on a computer, not on Railway itself. If you set it up, the checks under [Trying it once](#trying-it-once-before-the-button-goes-in) tell you whether it works, and [an issue](https://github.com/aderaaij/loopback-training-server/issues) with what you found helps the next person.

It needs Loopback Server 0.1.53 or newer, the first release that reads the plain `postgresql://` address Railway hands out (`app/config.py`).

## Why there is no railway.json

Railway's config as code (`railway.json` / `railway.toml`) is read from a service's repository, and both services here run a published image, with no repository to read it from. It is also on its way out: [Railway's page](https://docs.railway.com/config-as-code) says "New services cannot opt into Config as Code", and existing files stop working on 2027-01-01. Its successor, [Infrastructure as Code](https://docs.railway.com/infrastructure-as-code) (`.railway/railway.ts`), describes a project of one's own, not a template other people deploy. So every setting below is made in the template composer.

## The two services

### `Postgres`

Railway's own Postgres image, version 16, added as a Docker image so that every value is one written here. The database Railway offers from its menu runs `postgres-ssl:18` today (the [template page](https://railway.com/deploy/postgres) names the image). The server backs that up too since 0.1.53, but nothing newer than 18. Compose installs run 16, so with 16 here a dump moves between the two.

| Setting | Value |
|---|---|
| Name | `Postgres` (the reference in the other service uses this name) |
| Source | Docker image `ghcr.io/railwayapp-templates/postgres-ssl:16` |
| Volume | mounted at `/var/lib/postgresql/data` |
| Public networking | none: the database is reached over the project's private network only |

Variables:

| Variable | Value |
|---|---|
| `POSTGRES_USER` | `loopback` |
| `POSTGRES_DB` | `loopback` |
| `POSTGRES_PASSWORD` | `${{secret(32, "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")}}` |
| `PGDATA` | `/var/lib/postgresql/data/pgdata` |
| `DATABASE_URL` | `postgresql://${{POSTGRES_USER}}:${{POSTGRES_PASSWORD}}@${{RAILWAY_PRIVATE_DOMAIN}}:5432/${{POSTGRES_DB}}` |

The password's alphabet is letters and digits because it goes into `DATABASE_URL` as it is: a `/`, `@` or `:` would break the address. `PGDATA` is a directory inside the volume rather than the volume itself: the official image, which this one is built on, asks for a subdirectory when the mount point is the root of a filesystem, as a volume is. `secret()` runs once, when someone deploys the template.

### `loopback`

| Setting | Value |
|---|---|
| Name | `loopback` |
| Source | Docker image `ghcr.io/aderaaij/loopback-training-server:0.1` |
| Volume | mounted at `/backups` |
| Public networking | HTTP, port `8001` (gives the service a `*.up.railway.app` address) |
| Healthcheck path | `/api/health` |
| Start command | none: the image's own (`backend/scripts/start.sh`) |

Variables:

| Variable | Value | Why |
|---|---|---|
| `DATABASE_URL` | `${{Postgres.DATABASE_URL}}` | The database above, on the private network |
| `PORT` | `8001` | The server always listens on 8001. Railway health-checks the port in `PORT`, and fails the check when nothing listens there |
| `ENVIRONMENT` | `PRODUCTION` | As Compose sets it: `start.sh` runs `fastapi run`, not the development server |
| `BOOTSTRAP_ADMIN_PASSWORD` | `${{secret(32, "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")}}` | The admin's first password, so that the first-run setup screen is never open on a public address. The user reads it under the service's Variables and changes it after signing in. While it is set, the server does not start if it cannot make sure of that |

No `FORWARDED_ALLOW_IPS`, as on Render: every client then looks like Railway's proxy, so the login limit is one limit for everybody and the activity feed shows Railway's addresses. `*` would give real addresses only if Railway's edge replaces an `X-Forwarded-For` the client wrote. Its staff say so in its forum, but its [specs page](https://docs.railway.com/networking/public-networking/specs-and-limits) names only `X-Real-IP`, `X-Forwarded-Proto` and `X-Forwarded-Host`, and a user reported a forged `X-Real-IP` getting through. With `*` and a wrong guess, anyone could choose the address the login limit counts, which means guessing passwords without a limit. Check 5 below is the condition for adding it.

No `PUBLIC_URL`: Railway passes on `X-Forwarded-Host` and `X-Forwarded-Proto: https` ([its specs page](https://docs.railway.com/networking/public-networking/specs-and-limits)), and the server builds its address from those for each request. Set to the `up.railway.app` address it would be wrong as soon as someone adds a domain of their own. `BACKUP_DIR` (`/backups`), `BACKUP_ENABLED` and `MCP_ENABLED` keep their defaults; every other setting in the README's Configuration table can be added the same way.

Why the image tag is `0.1`: it follows every 0.1.x release, which the README calls always safe, and nothing from a 0.2 that may break things; `latest` follows unreleased `main`. Templates built on an image get no updates from the template itself (Railway sends those [only for templates built on a repository](https://docs.railway.com/templates/updates)), so a user upgrades through the service itself: Railway watches an image and offers an update, or applies it on a schedule if the user switches that on, and for a tag that names no version it redeploys the tag to fetch the newest image ([its services page](https://docs.railway.com/services)). How it reads a tag like `0.1` was not tried.

## Creating the template

1. In Railway, open the workspace's **Templates** page and choose **New Template**.
2. Add a service with a **Docker Image** source, `ghcr.io/railwayapp-templates/postgres-ssl:16`, name it `Postgres`, give it the variables above, and attach a volume (right-click the service, **Attach Volume**) at `/var/lib/postgresql/data`. Leave public networking off.
3. Add a second Docker image service, `ghcr.io/aderaaij/loopback-training-server:0.1`, name it `loopback`, give it the variables above, attach a volume at `/backups`, and in its settings switch on public networking over HTTP on port `8001` and set the healthcheck path to `/api/health`.
4. **Create Template**, then **Publish** if it should be listed in Railway's marketplace (a template works from its address without that).
5. Copy the template's address from the Templates page. Railway's form for it is `https://railway.com/new/template/<code>` ([publishing guide](https://docs.railway.com/templates/publish-and-share)).

## Trying it once before the button goes in

Deploy the template into a project of your own and check, with your service's address for `<address>`:

1. The deploy log shows the migrations, `bootstrap: set password for admin 'admin'.` and uvicorn on port 8001, and the healthcheck passes.
2. `curl https://<address>/api/health` answers with the version and `"database": "ok"`.
3. `curl https://<address>/.well-known/oauth-protected-resource/mcp` gives `"resource": "https://<address>/mcp"`. With `http://` there, set `PUBLIC_URL` to `https://<address>` in the template after all.
4. Sign in as `admin` with the password from the `loopback` service's Variables. On the **System** screen, **Back up now** writes a dump: that is `pg_dump` talking to the Postgres 16 service.
5. Whether Railway's edge replaces an `X-Forwarded-For` the client wrote, which its staff say in their forum and its documentation does not. This check is the condition for adding `FORWARDED_ALLOW_IPS=*` to the template. For the check only, set `FORWARDED_ALLOW_IPS` to `*` on the `loopback` service of your own project (without it the server ignores the header, and the check shows nothing), then:

   ```bash
   curl -X POST https://<address>/api/auth/login -H 'Content-Type: application/json' \
     -H 'X-Forwarded-For: 203.0.113.9' -d '{"username":"nobody","password":"wrong-password"}'
   ```

   The failed login in the **System** screen's activity feed should carry your own address. If it says `203.0.113.9`, Railway passed the made-up address on: remove the variable again, and the template stays without it, as Render's does. If it carries your own address, `FORWARDED_ALLOW_IPS=*` can go into the template's `loopback` variables, in the same change that adds the button, with the README's Railway paragraph on client addresses rewritten to match. Keep its warning that services added to the same project reach the server without passing the edge, and could then send any address.

Then the button goes into the README's Railway section in place of the sentence that says there is none yet, and on the site's page for it:

```markdown
[![Deploy on Railway](https://railway.com/button.svg)](https://railway.com/new/template/<code>?utm_medium=integration&utm_source=button&utm_campaign=loopback)
```
