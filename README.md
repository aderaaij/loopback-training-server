# Loopback Server

[![CI](https://github.com/aderaaij/loopback-training-server/actions/workflows/ci.yml/badge.svg)](https://github.com/aderaaij/loopback-training-server/actions/workflows/ci.yml)
[![Docker image](https://github.com/aderaaij/loopback-training-server/actions/workflows/docker-publish.yml/badge.svg)](https://github.com/aderaaij/loopback-training-server/actions/workflows/docker-publish.yml)

**A self-hosted running coach for Claude, ChatGPT or another AI assistant.** The assistant you already use connects to the built-in MCP endpoint and does more than read your data: the training plan it writes becomes structured workouts on your Apple Watch, and each finished run comes back linked to the workout it was planned as. Loopback Server keeps your runs, sleep and recovery data from Apple Health next to your plans, and a web dashboard shows the same data to athletes and admins.

It is the server half of **Loopback – Running Coach**, an open-source app for iPhone and Apple Watch.

**Website: [loopback.ardenlab.dev](https://loopback.ardenlab.dev/)**

Built with FastAPI, PostgreSQL, SQLAlchemy, and React. The MCP (Model Context Protocol) endpoint is part of the same container and needs no setup of its own.

> **This is the server half of a two-part system — you also need the [Loopback iOS app](https://github.com/aderaaij/loopback-training-app).** The app is what feeds the server: it syncs Apple HealthKit workouts and daily health metrics to it, and installs queued workouts on Apple Watch. The server runs fine on its own (API, dashboard, MCP), but without the app only what you import from files gets in, there is no daily health data, and nothing gets workouts onto your watch. For a Garmin watch there is a [beta](#garmin-connect) that does without the app. The app installs from the **[public TestFlight beta](https://testflight.apple.com/join/fV73tucs)** (iOS 26), or builds from source.

> **Naming note:** this is the companion server for the Loopback running app — no relation to the [LoopBack](https://loopback.io) Node.js framework or Rogue Amoeba's Loopback audio tool. The technical name used throughout the codebase (packages, containers, DB) is `training-api`.

![Overview — health snapshot, upcoming sessions, active plan](.github/assets/overview.png)

| Workout detail | Health trends |
|---|---|
| ![Workout detail — heart rate, splits, cadence](.github/assets/workout.png) | ![Health trends — recovery, sleep, weight, steps](.github/assets/health.png) |

*Demo data shown; every screen is scoped to the signed-in athlete.*

## Features

- **MCP server** — Built in at `/mcp`: let AI assistants query your training data, create workouts and plans, and correlate health metrics via natural language. Claude and ChatGPT connect by signing in with OAuth (paste the address once and approve in the dashboard; for Claude that covers the web, the phone and the desktop app); other tools, and Claude Desktop on a server that is not reachable from the internet, use a token
- **Workouts onto Apple Watch** — Queue structured workouts (intervals, warm-up and cooldown, pace alerts); the Loopback iOS app schedules them on the watch through WorkoutKit
- **Workouts onto a Garmin watch (beta)** — The same planned workouts in a small Loopback app on the watch, no iPhone needed ([how](#planned-workouts-on-a-garmin-watch))
- **Workout actions** — Edit or delete workouts already synced to Apple Watch via pending action queue
- **Import from FIT and GPX files** — Add workouts from another watch or app (Garmin, Strava, Wahoo, Coros and others export them) on the dashboard's Workouts screen, as many files at once as you like. They get splits, charts, best efforts and training load like any other workout, and a workout that is already there is not added again
- **Garmin Connect (beta)** — With a Garmin watch, connect Garmin Connect under Settings and your workouts come in by themselves, and your sleep and daily health data if you want, no iPhone needed ([how](#garmin-connect))
- **Workout storage** — CRUD API for workouts with activity type, distance, duration, heart rate, splits, and arbitrary JSONB data
- **Analytics** — Summary endpoints with aggregation by week, month, or year
- **Best efforts** — Your fastest 1 km, 5 km, 10 km, half marathon and marathon, all-time and over the last 90 days, worked out from the kilometre splits of the runs the server already holds. Shown on the dashboard's Workouts screen and given to the coach, so paces are set from a performance that happened. Exact to the kilometre splits; runs without a GPS route are not counted
- **Training load** — How hard the weeks actually were, worked out from the workouts already stored: effort (1–10) times minutes, per day and per week over every activity, and the last seven days against the athlete's usual week. On the dashboard's overview and for the coach (`get_training_load`). It describes what was done; it is not a risk score, and workouts without an effort score are counted beside it instead of guessed
- **Device inventory** — Track what workouts are currently on the user's Apple Watch
- **Missed workout feedback** — Record and query feedback when users miss scheduled workouts, with pattern detection for coaching
- **Training plans** — Create and manage training plans with goals, guardrails, phases, and athlete context stored as flexible JSONB metadata (a race the plan builds to is one of its goals, and plan reads list the plan's races), plus an explicit completion flow (rating + feedback fed back to the coaching context); a block built ahead of time starts by itself on its start date
- **Looking back on a plan** — A summary of any plan, worked out from what was recorded: each week's distance, the first week against the best and the last, the longest run, VO2 max and resting heart rate over the plan, and its goals with what was measured for them (`GET /api/plans/{id}/summary`). The coach reads the same figures (`get_plan_summary`) and saves its review of the block on the plan (`save_plan_review`). The phone app and the dashboard show both on a finished plan
- **Scheduling & calendar** — Attach a recurring weekly cadence to a plan and query a unified calendar that merges queued runs with scheduled strength sessions, flagging conflicts
- **Strength app** — Each athlete can say which app they log strength training in (Hevy for now), or that they use none. The coach is then told that the sets, reps and weights are in that app, to read them through the app's own connector in the same assistant, and how to find each session there; a strength workout's context names the planned strength sessions it counts for. Loopback never calls the app
- **Plan validation** — A deterministic "linter" for upcoming schedules: weekly-ramp and taper checks, missing down weeks, back-to-back hard days, guardrail breaches, strength-day collisions — warnings, never blocks (`POST /api/plans/{id}/validate`, also returned when queueing)
- **Health metrics** — Bulk upsert daily HealthKit metrics (sleep, HR, HRV, weight, VO2Max, steps, body composition) with date-based upsert
- **Sleep times and your usual** — When you fell asleep and woke up per night, with your usual times, and the last week of resting heart rate, HRV and other daily metrics against the four weeks before. On the dashboard's Health screen and for the coach (`get_sleep_nights`, `get_metrics_vs_usual`). A description, not a readiness score
- **Data received** — Settings shows, per kind of data, since when it arrives, the latest day and on how many of the last 30 days there was any, so a permission that was switched off does not go unnoticed for weeks. iOS does not tell an app that a permission was refused, so it shows the days and leaves the reason to you
- **Nutrition** — Daily dietary totals from HealthKit (energy, macros, fiber, sodium, water, caffeine + open-ended micronutrients), and a summary endpoint that aligns intake with body weight and training load per week or month, including protein g/kg — so diet can be read against performance in one query. Only energy and the macros are true daily totals; the rest are lower bounds, because food databases record them on a fraction of entries — the MCP tells the coach so it can't read a sparse sum as a deficiency
- **Plan-workout linking** — Link queued workouts to plans (`plan_id`) and recorded workouts to their planned counterpart (`plan_workout_id`) for planned-vs-actual analysis
- **Interval results** — The workout page shows a structured session step by step, as planned and as run, and whether each rep was inside its target; the coach reads the same
- **Run analysis** — When you talk a run through with your assistant, it saves what it concluded on that run: a short analysis written to you, shown on the run in the dashboard and the phone app, and handed back to the assistant in a later conversation
- **Multi-user** — Username/password accounts with per-device API tokens (`POST /api/auth/login`); all data is scoped per user. The admin invites people with a link, and each picks their own username and password. The phone app connects by scanning a QR code in the dashboard, with nothing to type
- **Your data is yours to take** — Every athlete can download everything stored for them from **Settings → Your data**, without asking whoever runs the server: a zip with JSON, CSV and a GPX file per route
- **Web dashboard** — Authenticated React SPA served same-origin by the API: overview, calendar, workouts, plans, health charts, and queue for athletes; user management and system monitoring for admins
- **Admin & monitoring** — Per-user token inspection/revoke (cut off one stolen device), sync-freshness per athlete, an auth audit trail (logins, password/token/user changes), and a system screen reporting DB size and backup freshness

## Quick Start

No machine of your own to run it on? See [Hosting on Railway or Render](#hosting-on-railway-or-render) instead.

### Prerequisites

- Docker with Docker Compose v2.24 or newer

### 1. Clone and configure

```bash
git clone https://github.com/aderaaij/loopback-training-server.git
cd loopback-training-server
cp .env.example .env
```

Everything in `.env` has a sensible default (the comments in the file explain each one) — for a first install you don't need to edit anything.

### 2. Start

```bash
docker compose up -d      # or: make up
```

The first start pulls a prebuilt multi-arch image from GHCR (amd64/arm64; if the pull fails it builds from source instead, which takes a few minutes — `docker compose build` forces that) and runs the database migrations. The API and dashboard are then at `http://localhost:8001` (verify with `curl http://localhost:8001/api/health`).

### 3. Create your admin account

Open `http://localhost:8001` — a fresh install greets you with a **setup screen**. Create the `admin` account there and you land signed in. Admins get the management console (Users + System); regular accounts get the training dashboard.

For headless or scripted installs, set `BOOTSTRAP_ADMIN_PASSWORD` in `.env` before the first start instead — the account is created at boot and the setup screen never appears. Either way, setup closes permanently once the admin has a password; if you ever lock yourself out, recovery is the CLI (`docker compose exec app python -m app.cli set-password admin`).

### 4. Add your household

One instance serves a household: a handful of accounts, all data scoped per user, and no open registration — nobody gets an account without the admin.

1. As `admin`, open **Users → Invite someone**. You get a link, which you can copy, share, or show as a QR code to someone next to you. It works once and for seven days, and you can withdraw it under **Waiting invitations** until it is used. The admin account itself has no training screens, so for your own training **invite yourself**: the dialog has a link that opens the invitation in the browser you are in.
2. Whoever opens the link picks **their own username and password** and is signed in to the dashboard at once, on a page that walks them through the next two steps. The admin never sees the password. The link opens the dashboard, so it works where the dashboard does: the device opening it has to be able to reach the server (same network, or your VPN on), and the address in the link is the one your dashboard is open at unless you change it in the dialog. A link to a server their device cannot reach opens nothing at all, not even a page that says why, so check what your way of exposing the server asks of them before you send it: nothing for a public address, a good deal for a tailnet or another VPN (see [What each person needs](#what-each-person-needs)). The dialog reads the address in the link and lists what it can tell from it.
3. Each athlete connects the **[iOS app](https://github.com/aderaaij/loopback-training-app)** ([TestFlight beta](https://testflight.apple.com/join/fV73tucs)). The quick way is a QR code: in the dashboard, open **Settings → Phone app → Show QR code**, then tap **Scan QR Code** on the app's sign-in screen and point it at the screen. Nothing is typed: the app shows the account and the server it is about to connect to, and on your say-so gets a token of its own. The code works once and for five minutes, and the address in it is the one the dashboard is open at, so open the dashboard at an address the phone can reach too (not `localhost`), or correct the address shown under the code. Typing the server URL, username and password into the app works as before.
4. Optional AI-coach access: each athlete connects their own assistant from the dashboard (**Settings → AI coach → Connect**; see [MCP Server](#mcp-server)).

An account can still be made by hand (**Users → Create by hand**, where you choose the username and the password and pass them on). That is how another admin is added: an invitation only ever makes an ordinary account.

Passwords, per-device tokens (revoke one stolen device without touching the rest), and deactivation are all managed in the dashboard. Changing or resetting an admin's password, or deactivating that admin, also cancels the invitations they made that are still waiting.

A deactivated account keeps its data and its username and can be reactivated. To remove one for good, deactivate it and then choose **Delete** on its row: the account goes with everything stored for it, the username becomes free again, and it cannot be undone. Backups made before that still contain the account until newer ones replace them (see [Backups](#backups)).

Creating accounts, setting passwords and making tokens also exist as a CLI fallback:

```bash
docker compose exec app python -m app.cli --help
```

## Try it with demo data

Want to see a filled-in dashboard before wiring up your own data? A disposable demo stack ships with the repo — its own compose project, database volume, and port, fully isolated from a real deployment:

```bash
docker compose -f docker-compose.demo.yml up -d
python3 scripts/seed_demo.py        # stdlib only, no dependencies
```

The seeder creates a synthetic athlete and ~16 weeks of realistic training through the public API: runs with splits, heart rate, cadence and GPS routes along the Lisbon riverfront, Hevy-style strength sessions, daily health metrics, nutrition logs (deliberately imperfect: a fifth of days unlogged, one week missed, today still in progress), a completed and an active training plan with a strength schedule, queued watch sessions (one skipped, with feedback), and coaching notes. The screenshots above are this data.

Then open `http://localhost:8011` and sign in as athlete `sofia` / `sofia-demo` (or admin `admin` / `demo-admin` for the management console). The seeder also prints an API token you can point an MCP client at.

To put a demo where other people can reach it, see [deploy/demo](deploy/demo/README.md). `seed_demo.py --read-only` locks the athlete's account once the data is in, so its password can be published: it can be signed in to and looked at, and nothing in it can be changed.

Tear it down (wipes the demo database, touches nothing else):

```bash
docker compose -f docker-compose.demo.yml down -v
```

## Exposing the server

The iOS app syncs in the background, so the server has to be reachable from wherever the phone is — over HTTPS, or over HTTP on a network you trust. Dashboard, API and coach (`/mcp`) all share the one port, so whichever option you pick covers all three.

### Built-in HTTPS (a server with a public IP and a domain)

Point a domain's DNS at the server, make sure ports 80 and 443 are open, and add two lines to `.env`:

```ini
COMPOSE_FILE=docker-compose.yml:deploy/https/caddy.yml
DOMAIN=loopback.example.com
```

Then `docker compose up -d`. This adds a [Caddy](https://caddyserver.com) container that obtains and renews a Let's Encrypt certificate by itself and serves everything at `https://<DOMAIN>`. It also closes plain-HTTP port 8001 to everything but the host itself, and makes the server see each client's real address, so the login rate limit applies per client and the audit trail shows who connected.

`COMPOSE_FILE` replaces Compose's automatic file discovery: if you keep a `docker-compose.override.yml`, add it to the list (`docker-compose.yml:docker-compose.override.yml:deploy/https/caddy.yml`). On Windows the separator is `;`.

### Tailscale (a home server: no domain, no open ports)

[Tailscale](https://tailscale.com) puts the server on a private network of your own devices (a "tailnet"). The add-on below gives the server a Tailscale device of its own, with HTTPS and a name, and nothing to configure on your router. Add one line to `.env`:

```ini
COMPOSE_FILE=docker-compose.yml:deploy/tailscale/tailscale.yml
```

Then `docker compose up -d`, and `docker compose logs tailscale`: the log shows a link that adds the server to your tailnet. Open it and approve; there is no hurry, the link waits until you use it. (To skip the link, put an [auth key](https://tailscale.com/kb/1085/auth-keys) in `.env` as `TS_AUTHKEY`.) The device is called `loopback`; set `TS_HOSTNAME` for another name.

The server then has two entrances, both at `loopback.<your-tailnet>.ts.net`:

| Address | Who can reach it | What is there |
|---|---|---|
| `https://loopback.<your-tailnet>.ts.net:8443` | Devices on your tailnet | Everything: dashboard, API (the phone app), coach |
| `https://loopback.<your-tailnet>.ts.net/mcp` | The internet | The coach alone, for assistants that connect from the cloud ([claude.ai](#signing-in-from-an-assistant)) |

Install Tailscale on each phone and point the app at the first address.

#### Adding a person on Tailscale

Everything a person does with the server happens on the first address: opening their invitation, connecting the app, the app's syncing, and signing in to approve an assistant. So each device they use has to get there, and three things have to be true for that:

1. **Tailscale on each of their devices**, installed, signed in and switched on. That is the phone the app runs on, and whatever they open the invitation on.
2. **A place on your tailnet.** In the Tailscale admin console, invite them on the **Users** page, or share the server's device with them from the **Machines** page (for someone with a tailnet of their own, who then sees that one device and nothing else of yours).
3. **Access to the server's device on TCP port 8443.** A tailnet starts out letting every device reach every other, and then there is nothing to do. If yours has rules of its own (the **Access controls** page), being on the tailnet is not enough: add a rule for them. As a grant, with the Tailscale IP address of the server's device from the Machines page:

   ```json
   { "src": ["sam@example.com"], "dst": ["100.101.102.103"], "ip": ["tcp:8443"] }
   ```

When one of the three is missing, nothing says which: the invitation link does not load, the app reports that it could not reach the server, and an assistant's sign-in page stays empty. The dashboard therefore says it up front: **Users → Invite someone** lists the three with the name and the port from the link.

Each name on your tailnet is a device with rules of its own. If the server can also be reached under another one (Tailscale on the host itself next to the add-on, say), hand out one address, or give people access to both. With `PUBLIC_URL` set to the add-on's address (`https://loopback.<your-tailnet>.ts.net`), a dashboard opened under the other name knows where assistants send people to sign in, lists that address in the invitation dialog as well, and checks it from the device before someone sets off to connect Claude.

Only the coach is public, and it answers nothing without a token. What reaches the server from the internet is listed in [`deploy/tailscale/serve.json`](deploy/tailscale/serve.json): `/mcp`, `/oauth/token` and two small documents that tell an assistant where to sign in. Tailscale answers every other path itself with a 404, so the dashboard, the API and every page that takes a password stay on your tailnet. Signing in to approve an assistant happens on the first address, in your own browser. The page behind an [invitation link](#4-add-your-household) is one of those pages: someone you invite has to be on your tailnet before the link opens for them.

Two settings in your tailnet make this work, both in the Tailscale admin console and both one-time: [HTTPS certificates](https://tailscale.com/kb/1153/enabling-https) (with MagicDNS), and [Funnel](https://tailscale.com/kb/1223/funnel) allowed for the device, which is what makes the second address public. Without Funnel the first address works all the same and only assistants in the cloud cannot connect.

The add-on also closes plain-HTTP port 8001 to everything but the host itself, and makes the server see each client's real address. If your phones were using `http://<machine-name>:8001`, move them to the first address above. `COMPOSE_FILE` replaces Compose's automatic file discovery: if you keep a `docker-compose.override.yml`, add it to the list.

### Other ways

- **Tailscale on the host, without the add-on:** install Tailscale on the server and each phone; clients use `http://<machine-name>:8001` inside the tailnet and nothing is exposed to the internet. `tailscale serve --bg --https 8443 8001` adds HTTPS. An assistant in the cloud cannot connect to such a server; that is what the add-on above is for.
- **Cloudflare Tunnel:** also works from behind a home router, with a domain on Cloudflare. Be aware that Cloudflare terminates the TLS connection, so it can read the health data passing through; with Caddy or Tailscale it is only ever decrypted on your own machine. [`deploy/demo/docker-compose.public.yml`](deploy/demo/docker-compose.public.yml) shows the pattern.
- **Your own reverse proxy:** put nginx / Traefik / Caddy with a real certificate in front and forward to `127.0.0.1:8001`. Set `FORWARDED_ALLOW_IPS` in `.env` to the address the proxy connects from, or every client shares one rate limit (see [Configuration](#configuration)).
- **LAN only:** fine for trying it out, but a phone that leaves the house stops syncing.

### What each person needs

The way you expose the server decides what has to be in place on the devices of the people you invite, before their invitation link opens at all. A link to a server a device cannot reach opens nothing, not even a page that says why, so this is worth a look before you send one.

| The server's address is | Each of their devices needs | You arrange |
|---|---|---|
| Public: built-in HTTPS, a Cloudflare Tunnel, a reverse proxy of your own, Railway or Render | Nothing | Nothing |
| On Tailscale | Tailscale installed, signed in and switched on | A place on your tailnet, and access to the server's port: [Adding a person on Tailscale](#adding-a-person-on-tailscale) |
| On another VPN (WireGuard, ZeroTier and the like) | That VPN set up and switched on | Their device as a peer, let through to the server's address and port |
| On your home network and nowhere else | To be on that network | Nothing. Their phone syncs only at home |

"Their devices" is the phone the app runs on, and whatever they open the invitation or approve an assistant on.

Two things hold whichever row is yours:

- **No login page in front of the server.** Cloudflare Access, Authelia, a proxy's own password and the like stop the phone app and every assistant: those can sign in to Loopback and to nothing else. Loopback has its own accounts, and nobody gets one without you; let its address through.
- **A certificate their devices trust**, when the address starts with `https`. Certificates from Let's Encrypt (the built-in HTTPS), Tailscale and Cloudflare are trusted everywhere. One your server signed itself, or one from a certificate authority of your own, has to be installed and trusted on each device first: without that a browser warns, and the app does not connect.

The dashboard says what it can tell from the address when you invite someone (**Users → Invite someone**): for a Tailscale address the list above with the name and the port filled in, for a private address (`192.168.…`, `10.…`, a `.local` name) that their device has to be on that network or on a VPN that leads to it. For both it offers the invited person's part as a note to send with the link. A public name gets no list, since it asks nothing of them. On the phone, the app's sign-in screen says the same when nothing answers at a Tailscale address.

If the server ends up publicly reachable: login is rate-limited (5/min per client address), there is no registration endpoint (the first-run setup endpoint closes permanently once the admin account exists), and the admin System screen shows an auth audit trail — but public exposure still means **strong passwords on every account**.

[SECURITY.md](SECURITY.md) says what the server protects and from whom, what leaves it (your AI assistant, map tiles), where its protection stops, and how to report a problem.

## Hosting on Railway or Render

No machine of your own to run it on? Loopback Server is set up to run on [Render](https://render.com) or [Railway](https://railway.com): the same image as in the Quick Start, a Postgres database from the platform, and an `https://` address on the internet, so there is nothing to expose and no certificate to look after. It costs money every month, and your health data is then stored on that company's machines; a server at home keeps it in your house. This needs Loopback Server 0.1.53 or newer: older versions cannot read the database address these platforms give the server.

> **Community-supported, and not tried on either platform yet.** These setups were written from the platforms' documentation, and the server was tested with the kind of database address and settings they use, but nobody has deployed one and reported back. The maintainer runs Loopback at home and does not run it on Render or Railway. Go through the checks after the first deploy before you rely on it, and please [open an issue](https://github.com/aderaaij/loopback-training-server/issues) with what worked and what didn't.

Both set up the same things:

- **The image of the 0.1 line**, `ghcr.io/aderaaij/loopback-training-server:0.1`, which follows every 0.1.x release and none of a 0.2 that may break things (see [Releases & upgrading](#releases--upgrading)).
- **Postgres 16**, the version Docker Compose installs run, so a dump moves between the two. Both platforms default to 18 today, which the server backs up too, but nothing newer than 18.
- **A disk at `/backups`** for the server's nightly and pre-upgrade dumps, so the **System** screen's backup check and **Back up now** work as they do at home. The dumps are kept by the same company as the database, so they protect you from a bad upgrade, not from losing the account.
- **A generated admin password** (`BOOTSTRAP_ADMIN_PASSWORD`), so the setup screen, which lets whoever opens it first create the admin account, is never open on a public address.

After the first deploy:

1. Copy the admin password from the platform (each platform's section below says where).
2. Open the service's address, sign in as `admin` with it, click your name at the bottom of the sidebar to open **Settings**, and choose **Change password**. The variable can stay: it is only used while the admin has no password.
3. On the **System** screen, choose **Back up now** and check that a backup appears.
4. Carry on with [4. Add your household](#4-add-your-household). The service's `https://` address is the one for the phone app and for assistants; the coach is at `/mcp` on it.

The settings under [Configuration](#configuration) work the same, set in the platform's variables instead of `.env`. Those that belong to Docker Compose (`IMAGE_TAG`, `API_PORT`, `POSTGRES_*`, `BACKUP_HOST_DIR`, `COMPOSE_FILE`, `DOMAIN`, `TS_*`) do nothing there. `PUBLIC_URL` should not be needed: going by their documentation both platforms pass on the address and the `https` a request came in with, and the server reads its own address from each request, which keeps working when you add a domain of your own. Should an assistant fail to connect, open `https://<your address>/.well-known/oauth-protected-resource/mcp`: the `resource` in it should be your `https://` address followed by `/mcp`. If it starts with `http://`, set `PUBLIC_URL` to your `https://` address.

### Render

There is no Deploy to Render button until this has been tried once. To set it up:

1. Fork this repository on GitHub. Your fork is where Render reads [`render.yaml`](render.yaml), and later changes here reach your server only when you update the fork.
2. In Render, choose **New → Blueprint**, connect the fork, and check what it is about to create and what that costs before you approve it:

| What | Plan | Price (December 2026) |
|---|---|---|
| Web service `loopback`, running the image | `0.5c-512mb` (0.5 CPU, 512 MB) | $7 a month |
| Disk `backups`, 5 GB at `/backups` | | $1.25 a month |
| Postgres 16 `loopback-db`, not reachable from the internet | `0.1c-256mb`, 5 GB of storage | $6 + $1.50 a month |

That is about $16 a month ([render.com/pricing](https://render.com/pricing)), in Render's Oregon region, its default. A region cannot be changed afterwards: for another one, add `region: frankfurt` (or `ohio`, `virginia`, `singapore`) to both entries in your fork's `render.yaml` before you create the Blueprint.

**The free plan does not fit**, going by Render's own page ([render.com/docs/free](https://render.com/docs/free), read on 18 December 2026):

- A free web service goes to sleep after 15 minutes without a request and takes about a minute to wake up. The phone app gives up on several of its requests after 15 to 20 seconds, and the nightly backup does not happen while the server sleeps.
- A free Postgres database expires 30 days after it was made, and Render deletes it 14 days later, with everything in it.
- A free web service cannot have a disk, so the server has nowhere to keep its backups.

**The admin password** is under the `loopback` service's **Environment**, as `BOOTSTRAP_ADMIN_PASSWORD`. Render made it up when it created the service.

**Upgrading:** **Manual Deploy → Deploy latest reference** on the service pulls the newest 0.1.x. Render pulls the image again on every deploy and never on its own. With a disk attached the server is down for the moment the new one takes to start, and an upgrade that changes the database writes a dump to the disk first. Render also applies later changes to your fork's `render.yaml` (Auto Sync, on by default); turn Auto Sync off on the Blueprint's settings page to decide every change yourself.

**Client addresses:** Render's proxy is reported to pass on an `X-Forwarded-For` header the client wrote itself instead of replacing it (on [Render's feedback board](https://feedback.render.com/features/p/send-the-correct-xforwardedfor); its documentation does not say), and Render's own [FastAPI guide](https://render.com/articles/fastapi-production-best-practices) calls `*` a way to let anyone spoof their address. So `render.yaml` leaves `FORWARDED_ALLOW_IPS` unset: with `*`, anyone could choose the address the login limit counts. The price is that every client looks like Render's proxy: the login limit (5 a minute) is one limit shared by everybody, and the **System** screen's activity feed shows Render's addresses rather than people's. The same guide's way out is to trust only the address range Render's load balancers connect from; Render does not publish it, and once it is known, `FORWARDED_ALLOW_IPS` set to that range would give the server real addresses. Do not set it to `*` here.

### Railway

There is no Deploy on Railway button yet: a Railway template is created and published from a Railway account, and Loopback's has not been made. [`deploy/railway/README.md`](deploy/railway/README.md) is its recipe, and lists the same settings for a Railway project you set up by hand. Two services, both from an image:

| Service | Image | Volume | Settings |
|---|---|---|---|
| `Postgres` | `ghcr.io/railwayapp-templates/postgres-ssl:16` | `/var/lib/postgresql/data` | Private only; its variables are in the recipe |
| `loopback` | `ghcr.io/aderaaij/loopback-training-server:0.1` | `/backups` | Public HTTP on port 8001, healthcheck `/api/health`; `DATABASE_URL=${{Postgres.DATABASE_URL}}`, `PORT=8001`, `ENVIRONMENT=PRODUCTION`, a generated `BOOTSTRAP_ADMIN_PASSWORD` |

**Plan:** Hobby, $5 a month with $5 of usage included; beyond that Railway charges by the minute, $10 per GB of memory and $20 per vCPU a month and $0.15 per GB of volume (prices of December 2026, [docs.railway.com/pricing](https://docs.railway.com/pricing)). The server took about 220 MB of memory when tried on a laptop, about $2 a month at that price, with the database on top. The Free plan does not fit: it allows one volume of 0.5 GB in all and this needs two, its services and databases sleep after 5 to 10 minutes without outgoing traffic, and everything stops once the month's $5 is used up ([docs.railway.com/pricing/free-plan](https://docs.railway.com/pricing/free-plan)).

**The admin password** is under the `loopback` service's **Variables**, as `BOOTSTRAP_ADMIN_PASSWORD`.

**Upgrading:** Railway watches the image and offers an update in the service's settings when there is a newer one; for a tag that names no version it redeploys the tag to fetch the newest image. Whether it counts `0.1` as a version, and what it then offers, has not been tried: a version outside 0.1.x deserves the changelog first.

**Client addresses:** as on Render, `FORWARDED_ALLOW_IPS` stays unset, at the same price: one login limit for everybody, and Railway's addresses in the activity feed. Railway's staff say in its forum that its edge replaces any `X-Forwarded-For` header the client sent, but its documentation names only `X-Real-IP`, `X-Forwarded-Proto` and `X-Forwarded-Host` ([specs page](https://docs.railway.com/networking/public-networking/specs-and-limits)), and a user there reported a forged `X-Real-IP` getting through. If that were wrong, `*` would let anyone choose the address the login limit counts, and so guess passwords without a limit; and services added to the same project reach the server without passing the edge at all. The recipe has the check that settles the first part. Do not set it to `*` before that check has passed on a real deploy.

## Backups

The server backs itself up. A nightly `pg_dump` (03:30 container time by default) is written into the `BACKUP_HOST_DIR` mount (default `./backups`), keeping the newest 30 dumps; if the server was off at backup time it catches up shortly after starting. Upgrades that include database migrations take an extra dump right before migrating. The admin **System** screen reports backup freshness (green < 26 h old) and has a **Back up now** button. Tune with `BACKUP_TIME`, `BACKUP_KEEP`, and `TZ` in `.env`.

The dumps are plain `pg_dump | gzip` files — point `BACKUP_HOST_DIR` at (or sync it to) somewhere off-machine and you're covered. One caveat for NAS setups: the **database volume itself must live on local disk** — Postgres data over NFS/SMB is the classic self-hoster corruption trap; syncing the dump directory to the NAS is the safe way to get backups off-machine.

**Restoring.** A dump holds the whole database and loads into an empty one, so restoring empties the database first, and everything stored since the dump was made is gone afterwards:

```bash
docker compose stop app
docker exec postgres__training-api dropdb -U training-api training-api
docker exec postgres__training-api createdb -U training-api training-api
gunzip -c backups/<dump>.sql.gz | docker exec -i postgres__training-api psql -U training-api training-api
docker compose up -d
```

The first line stops the server so nothing writes while the dump loads, the next two empty the database, and the last starts the server again, which brings a dump from an older version up to date. Do not skip the two in the middle: loaded into a database that still holds data, nearly every statement fails because the tables are already there, nothing is put back, and `psql` does not say so at the end. One line of output is expected, `ERROR:  unrecognized configuration parameter "transaction_timeout"`: the dump is written by a newer `pg_dump` than the PostgreSQL 16 it is loaded into, and that setting is all that is lost. On a new machine the steps are the same after a first `docker compose up -d`, and there is no admin account to create, since the accounts are in the dump.

Prefer to manage backups yourself? Set `BACKUP_ENABLED=false`, mount the directory read-only (`:ro` in an override file), and run something like this on the host — the System screen reports freshness on whatever `training-api-*.sql.gz` files it finds either way:

```bash
# crontab -e
30 3 * * * docker exec postgres__training-api pg_dump -U training-api training-api | gzip > /path/to/backups/training-api-$(date +\%F).sql.gz
```

### Downloading your own data

A dump is the whole server and only its host has it. An athlete takes their own history away under **Settings → Your data → Download my data**, or with a full token of their own:

```bash
curl -OJ -H "Authorization: Bearer <token>" https://<your server>/api/me/export
```

The zip holds every workout with its samples (JSON), a GPX file for each one that has a route, spreadsheets (CSV) of workouts, daily health and nutrition, and lists of everything else: plans, notes, planned sessions, shoes, setbacks and fuelling. A `README.txt` inside explains the files, the units and the time zones. It is for reading and for other programs, not a backup: nothing loads it back into a server.

**The file shows where you live**: it holds your GPS routes, next to your health history, and it is not encrypted. Keep it somewhere private.

Years of GPS runs make a big file (1,500 one-hour runs came to about 600 MB). It is packed while it is sent, so the size is not known beforehand, and a download that breaks off does not open: start it again.

## Releases & upgrading

Releases are git tags (`vX.Y.Z`) with notes in [CHANGELOG.md](CHANGELOG.md); each one publishes multi-arch Docker images to GHCR. Three kinds of image tags exist:

| Image tag | Meaning |
|-----------|---------|
| `0.1.0` | An exact release — immutable |
| `0.1` | The latest patch release of a minor line |
| `latest` | Every push to `main` — may be ahead of any release |

Compose runs `latest` by default. Once you depend on the server day-to-day, pin a release in `.env` — especially if something like Watchtower auto-pulls your containers, since `latest` tracks unreleased `main`:

```bash
IMAGE_TAG=0.1
```

To upgrade: skim the changelog, then

```bash
docker compose pull && docker compose up -d
```

Database migrations run automatically on startup, and an upgrade with pending migrations dumps the database first (see [Backups](#backups)). The running version is reported by `GET /api/health` and on the admin **System** screen. Versioning is semantic, with the usual 0.x caveat: **breaking changes bump the minor version** until 1.0, so `0.1 → 0.2` deserves a changelog read while `0.1.x → 0.1.y` is always safe.

Going back is not the same as upgrading in reverse. After a release that changed the database, an older version refuses to start on it (the log says it cannot locate a revision), so setting `IMAGE_TAG` back is not enough: the backup from before the upgrade has to go back as well. Set `IMAGE_TAG` to the older version, then follow the restore steps under [Backups](#backups) with the dump the upgrade made, the `…-premigrate.sql.gz` file with the time of the upgrade in its name. Their last line starts the server on the version you set. Do not leave an older version running on the newer database in the meantime: it cannot start, and restarts over and over. Versions up to 0.1.38 also write another `-premigrate` dump at every one of those restarts, of the newer database, which pushes your older dumps out once there are more than `BACKUP_KEEP`; later versions say in the log what is wrong and take no dump.

## Configuration

Everything is configured through environment variables in the root `.env` (read by Docker Compose):

| Variable | Default | Purpose |
|----------|---------|---------|
| `BOOTSTRAP_ADMIN_PASSWORD` | *(unset)* | Headless alternative to the browser setup screen: pre-sets the first-run admin password. Applied only while the admin has none, so rotating it later is a no-op. If that account was deleted and another admin exists, it is not made again. While it is set, the server does not start when that step fails, rather than start with the setup screen open |
| `BOOTSTRAP_ADMIN_USERNAME` | `admin` | First-run admin username |
| `POSTGRES_PASSWORD` / `POSTGRES_USER` / `POSTGRES_DB` | `training-api` | Database credentials (not published outside the compose network; also fed to the app as `DATABASE_URL`). Use letters, digits and hyphens: they become part of an address, and an `@` in the password, for instance, keeps the server from starting |
| `API_PORT` | `8001` | Host port for the API + dashboard |
| `MCP_ENABLED` | `true` | Serve the coach MCP at `/mcp` on the same port (see [MCP Server](#mcp-server)). `false` removes the endpoint |
| `PUBLIC_URL` | *(unset)* | The server's address as an assistant reaches it, e.g. `https://loopback.example.com`. Only needed behind a proxy that does not pass the original `Host` header on: the server otherwise reads its address from each request (see [Signing in from an assistant](#signing-in-from-an-assistant)) |
| `OAUTH_AUTHORIZATION_ORIGIN` | *(unset)* | Where the page that asks you to sign in and approve an assistant lives, when that is not the address the assistant connects to: a coach endpoint that is public next to a dashboard that is not |
| `OAUTH_AUTHORIZATION_PORT` | *(unset)* | The same, when the two differ only in the port: the coach on the standard port and the dashboard on this one. `deploy/tailscale/tailscale.yml` sets it to 8443 for you |
| `TS_HOSTNAME` | `loopback` | Name of the server's device on your tailnet, used with `deploy/tailscale/tailscale.yml` (see [Exposing the server](#exposing-the-server)) |
| `TS_AUTHKEY` | *(unset)* | A Tailscale auth key, to add that device to your tailnet without opening the link from its log |
| `FORWARDED_ALLOW_IPS` | *(unset)* | Behind a reverse proxy: the address(es) or CIDR the proxy connects from, whose `X-Forwarded-For` the server trusts for the client address (login rate limit, audit trail). Unset, only loopback is trusted and every proxied client looks like the proxy. `deploy/https/caddy.yml` sets this for you. Never use `*` while port 8001 is reachable by anything but the proxy |
| `DOMAIN` | *(unset)* | Hostname for built-in HTTPS, used with `deploy/https/caddy.yml` (see [Exposing the server](#exposing-the-server)) |
| `BACKUP_HOST_DIR` | `./backups` | Host directory the server writes its `pg_dump` backups to (and reports freshness from) |
| `BACKUP_ENABLED` | `true` | Server-managed backups: nightly dump, catch-up after downtime, pre-migration dump. `false` = bring your own (see [Backups](#backups)) |
| `BACKUP_TIME` | `03:30` | Nightly backup time, container-local (set `TZ` to make it your local time) |
| `BACKUP_KEEP` | `30` | How many dumps to keep — older `training-api-*.sql.gz` files in the backup dir are pruned |
| `TZ` | UTC | Container timezone (e.g. `Europe/Lisbon`), used by `BACKUP_TIME` |
| `CARTO_API_KEY` | *(unset)* | Route maps use CARTO's tiles, dark or light with the dashboard, which now require a free API key (non-commercial, up to 5M requests/month, from CARTO); without one the map shows an "API key required" watermark. Setting this switches to the keyed CARTO URL |
| `MAP_TILE_URL` | *(unset)* | Use any other tile provider: a [Leaflet URL template](https://leafletjs.com/reference.html#tilelayer) (`{s}` `{z}` `{x}` `{y}` `{r}` and a `?key=…` query are fine). Overrides `CARTO_API_KEY`; the same tiles are then used in dark and in light |
| `MAP_TILE_ATTRIBUTION` | `&copy; OpenStreetMap &copy; CARTO` | Attribution line shown on the map (HTML allowed); set it to match your provider |
| `MAP_TILE_SUBDOMAINS` | `abcd` | Only used when `MAP_TILE_URL` contains `{s}` |
| `IMAGE_TAG` | `latest` | Docker image tag for the app service — pin a release like `0.1` or `0.1.0` (see [Releases & upgrading](#releases--upgrading)) |

Running the backend outside Docker reads `backend/config/.env` instead (template: `backend/config/.env.example`).

**Upgrading from a pre-auth version:** keep your old `API_KEY` set in `backend/config/.env` — the migration seeds it as a token owned by the admin account, so existing clients keep working while you move them to per-user tokens.

## Web dashboard

The `frontend/` directory holds the React 19 + TypeScript SPA (Vite, TanStack Query, hand-rolled SVG charts, Leaflet route maps). The Docker build bakes `frontend/dist` into the image and FastAPI serves it at `/` with an SPA fallback — same origin, no CORS.

Signing in as a regular user shows the athlete screens (overview, calendar, workouts, plans, notes, health, queue). Admins get a management console instead: **Users** (account CRUD, per-device token revoke, sync freshness) and **System** (backup freshness, DB size, auth activity feed).

```bash
cd frontend
npm run dev        # Vite dev server on :5173, proxies /api → localhost:8001
npx tsc -b         # typecheck
npm run build      # production build (also run inside the Docker build)
```

### Garmin Connect

Beta: it was built from Garmin's documentation and tried against a stand-in, not yet with a real account.

1. In Garmin Connect on the web, open **Settings → Personal API Token** and make a key. Garmin lets you choose how long it works, up to a year.
2. In the dashboard, open **Settings → Garmin Connect → Connect**, paste the key and choose how far back to fetch.

The server then looks for new workouts every 20 minutes. A run on the day of a planned run counts for it.

**Health data** has a switch of its own, off to begin with. It brings in a year of steps, energy, resting heart rate, HRV, breathing rate, blood oxygen, VO2 max, weight, sleep, and the food and water you log in Garmin Connect, and looks again every two hours. Menstrual cycle data is not read. Leave the switch off when the iPhone app sends your health data: with both, the last one to write a day wins. Garmin measures HRV in another way than an Apple Watch, so after changing watches Garmin's HRV starts counting after five weeks. Garmin says how long each sleep stage lasted and not when.

When the key runs out, Settings says so and asks for a new one.

Garmin gives the key to you, for your own use, and asks you not to share it. The server has to keep it to use it ([what that means](SECURITY.md)). The key can only read, so planned workouts reach the watch another way.

### Planned workouts on a Garmin watch

Beta, and not yet tried on a real watch. It needs the Loopback app for Garmin watches, which is not in Garmin's store yet.

1. In the dashboard, open **Settings → Connect a Garmin watch** and create a watch token.
2. Copy the token and your server's address into the settings of the Loopback app in Garmin Connect on your phone.

The app lists the planned workouts from yesterday to a week ahead, ten at most. Choose one and it opens as an ordinary workout on the watch. The watch asks through your phone, so the address has to start with `https://` and be reachable from there. An address on your own network or a VPN such as Tailscale may not work. Pool swims cannot be sent.

Without the iPhone app, the coach's changes to a planned workout count at once. A workout that is already on the watch stays as it was until you download it again.

## API

All `/api` endpoints except `/api/health`, `/api/auth/login`, `/api/auth/pairing/redeem` and the two under `/api/auth/invite/` require a `Bearer` token in the `Authorization` header. Tokens are issued per device by `POST /api/auth/login` (username + password, rate-limited 5/min/IP), by trading in the code from the dashboard's QR code, or by accepting an invitation; `/api/admin/*` additionally requires the `admin` role. A token is either *full* (everything its owner can do) or a *coach token*, which gets a 403 on every endpoint the coach's tools do not call ([what that covers](#what-an-assistant-can-do-with-its-token)).

> **Wire casing:** JSON casing varies by resource — auth, admin, feedback, and calendar are camelCase; workouts, queue, plans, and health metrics are snake_case.

### Auth

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/auth/setup` | Whether first-run setup is open (`{"required": bool}`; unauthenticated) |
| `POST` | `/api/auth/setup` | Create the first admin account (returns a signed-in session; 409 once an admin exists) |
| `POST` | `/api/auth/login` | Log in, mint a per-device token (bad credentials → 401) |
| `GET` | `/api/auth/me` | Current user + their tokens (each with its `scope`: `full` or `coach`) |
| `POST` | `/api/auth/password` | Change own password (revokes every *other* token) |
| `POST` | `/api/auth/tokens` | Mint a named token (shown once; optional `expiresAt`; `"scope": "coach"` makes a coach token, the default is `full`) |
| `DELETE` | `/api/auth/tokens/{id}` | Revoke one of your own tokens |
| `POST` | `/api/auth/pairing` | Make a code for connecting the phone app: `{id, code, expiresAt, expiresIn}`. Good once, for five minutes; replaces your earlier code. The dashboard shows it as a QR code holding `https://loopback.ardenlab.dev/connect/#server=<address>&user=<username>&code=<code>`, a link iOS opens in the app (403 for an admin account or a coach token) |
| `GET` | `/api/auth/pairing/{id}` | What became of your code: `status` is `waiting`, `connected` (with the phone's `deviceName`) or `expired` |
| `POST` | `/api/auth/pairing/redeem` | Trade a code for a full per-device token (`{code, deviceName}`; unauthenticated, 10/min/IP; answers like a login; 401 for a code that is used, expired, unknown or not shaped like one) |
| `POST` | `/api/auth/invite/check` | Whether the code of an invitation link is still good, and who it is from: `{displayName, invitedBy, expiresAt}` (`{code}` in the body; unauthenticated, 10/min/IP; 404 for a code that is used, withdrawn, expired or unknown) |
| `POST` | `/api/auth/invite/accept` | Make the account an invitation is for and sign in to it (`{code, username, password, displayName?}`; unauthenticated, 10/min/IP; answers like a login). The username is 1 to 32 lower-case letters, digits, dots, hyphens or underscores; the password at least 8 characters. 404 for a code that is no longer good, 409 for a taken username, 400 for a username or password that cannot be used; after a 409 or 400 the invitation is still good |
| `GET` | `/api/coach/claude-desktop.mcpb` | The Claude Desktop extension for the coach, as a file (optional `serverUrl` fills in the server address; never contains a token) |
| `GET` | `/api/me/garmin` | Whether Garmin Connect is connected, when it was last checked and what went wrong, if anything. The key is in no answer |
| `PUT` | `/api/me/garmin` | Connect it (`{"apiKey": …, "days": 30}`; `days` is how far back to fetch the first time, `null` for everything), or go on with a new key |
| `PATCH` | `/api/me/garmin` | Bring in health data too (`{"health": true}`), or stop. What is in stays |
| `POST` | `/api/me/garmin/sync` | Look for new workouts now |
| `DELETE` | `/api/me/garmin` | Forget the key. What came in stays |
| `GET` | `/api/watch/workouts` | The planned workouts as the Garmin watch app lists them. With `/api/watch/workouts/{id}/fit`, all a watch token may call |
| `GET` | `/api/watch/workouts/{id}/fit` | One of them as a FIT workout file |
| `GET` | `/api/me/export` | Everything stored for you, as a zip ([what is in it](#downloading-your-own-data)). Five per ten minutes for an account; 403 for a coach token and for a read-only account |
| `GET` | `/api/me/strength-app` | The app you log strength training in: `{strengthApp, updatedAt}`, `strengthApp` being `hevy` or null (none of the listed apps). `updatedAt` null means never chosen. The coach reads it in the plan context instead (403 for a coach token) |
| `PUT` | `/api/me/strength-app` | Choose it (`{"strengthApp": "hevy"}`) or say you use none (`{"strengthApp": null}`); anything else is a 422 |

Signing in from an assistant (OAuth 2.1 with PKCE; see [MCP Server](#signing-in-from-an-assistant)). The first four take no token; the last three are the dashboard's approval page acting as the signed-in athlete.

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/.well-known/oauth-protected-resource` | Which server issues tokens for `/mcp` (also at `…/oauth-protected-resource/mcp`) |
| `GET` | `/.well-known/oauth-authorization-server` | Where to send the athlete and where to trade the code |
| `GET` | `/oauth/authorize` | Checks an assistant's request and passes the browser on to the approval page |
| `POST` | `/oauth/token` | Trades the one-time code for a token (a coach token; no refresh tokens) |
| `GET` | `/api/oauth/requests/{id}` | The request waiting for an answer (404 once answered or after 10 minutes) |
| `POST` | `/api/oauth/requests/{id}/approve` | Approve as yourself; returns where to send the browser (403 for an admin account) |
| `POST` | `/api/oauth/requests/{id}/deny` | Decline; returns where to send the browser |

### Admin

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/admin/users` | List users with token stats + sync freshness |
| `POST` | `/api/admin/users` | Create a user by hand, with a username and password you choose |
| `GET` | `/api/admin/invites` | The invitations nobody has used yet (never their codes) |
| `POST` | `/api/admin/invites` | Make an invitation: `{id, code, displayName, createdBy, createdAt, expiresAt}` (optional `displayName` says who it is for). Good once, for seven days. The `code` is shown only here; the dashboard puts it in a link to its own page, `<address>/join#code=<code>` |
| `DELETE` | `/api/admin/invites/{id}` | Withdraw an invitation that is still waiting |
| `PATCH` | `/api/admin/users/{id}` | Activate/deactivate (deactivation revokes all tokens), or make read-only with `{"readOnly": true}`: the account can then be read and every change is refused with a 403 (not for admins) |
| `DELETE` | `/api/admin/users/{id}` | Delete an account for good, with all its data. Only a deactivated account (409 otherwise), never your own (400) |
| `POST` | `/api/admin/users/{id}/password` | Reset a user's password |
| `GET` | `/api/admin/users/{id}/tokens` | List a user's tokens |
| `DELETE` | `/api/admin/users/{id}/tokens/{tid}` | Revoke a single token (one stolen device) |
| `GET` | `/api/admin/events` | Auth audit trail (logins, password/token/user changes; prunes >365d on read) |
| `GET` | `/api/admin/system` | Backup freshness, DB size, row counts, migration head |

### Workouts

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/workouts` | Create or upsert a workout |
| `POST` | `/api/workouts/import` | Add the workouts in a `.fit` or `.gpx` file, sent as the body as it is (`Content-Type: application/octet-stream`, 16 MB at most; also packed as `.gz` or `.zip`). Answers per workout whether it was `added`, `already_there`, `filled_in` (it was there without a route or splits and has the file's now) or `needs_activity` (the file does not say what it is: send it again with `?activity_type=`) |
| `GET` | `/api/workouts` | List workouts (filters: `activity_type`, `start_after`, `start_before`, `plan_workout_id`, `limit`, `offset`) |
| `GET` | `/api/workouts/summary` | Aggregated stats by period (`week`/`month`/`year`) and activity type |
| `GET` | `/api/workouts/best-efforts` | The fastest 1 km, 5 km, 10 km, half marathon and marathon inside the athlete's runs, all-time and over a recent window (`days`, default 90, or `start_after` and `start_before`; `activity_type`, default `running`). Each with its time, pace, the run it came from and where in that run it started. Read from the runs' kilometre splits, timed on the clock |
| `GET` | `/api/workouts/load` | Training load (effort × minutes) per day and per week, by activity, and the last 7 days against the average week of the 28 days before (`weeks`, `start_date`, `end_date`, `timezone`, `daily`) |
| `GET` | `/api/workouts/{id}` | Get workout detail |
| `GET` | `/api/workouts/{id}/splits` | Get per-split breakdown |
| `GET` | `/api/workouts/{id}/heartrate` | Get heart rate samples |
| `GET` | `/api/workouts/{id}/steps` | Each step of the planned session against what was run, and whether it was inside its target. `matched: false` with a reason when the two do not fit |
| `PUT` | `/api/workouts/{id}/shoe` | Assign a pair of shoes to a workout (`{"shoeId": null}` takes it off) |
| `PUT` | `/api/workouts/{id}/plan-deviation` | Record how a workout differed from its planned session (`kind`, `measure`, `planned`, `actual`) and the athlete's `reason` and `note`; sent by the phone app |
| `DELETE` | `/api/workouts/{id}/plan-deviation` | Forget that record (the workout matches its session after all) |
| `GET` | `/api/workouts/{id}/context` | What the server holds about a workout besides its data: the planned session and plan behind it, missed-run feedback, the plan deviation, and the coach's `analysis`. For a strength workout also the planned strength sessions it counts for (`strength_sessions`), and, when it came from the athlete's strength app, that app's id and title for it (`strength_app_workout`) |
| `PUT` | `/api/workouts/{id}/analysis` | Save the coach's analysis of a workout (`summary`, optional `headline`; plain text or light Markdown). One per workout: a second save replaces the first |
| `DELETE` | `/api/workouts/{id}/analysis` | Remove that analysis (the athlete's to do; refused for a coach token) |
| `DELETE` | `/api/workouts/{id}` | Delete a workout |
| `GET` | `/api/shoes` | List pairs of shoes with their mileage (meters), in use first |
| `POST` | `/api/shoes` | Add a pair (`name`, `startDistance`, `targetDistance`, `isDefault`) |
| `PATCH` | `/api/shoes/{id}` | Change a pair: rename, set distances, make it the default, retire it (which also takes it off the sessions it was planned on) |
| `DELETE` | `/api/shoes/{id}` | Delete a pair (its workouts stay, without a pair, and so do the sessions it was planned on) |

### Training Queue

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/queue` | Queue a structured workout (response carries an additive `validation` key with schedule warnings) |
| `POST` | `/api/queue/batch` | Queue several workouts at once → `{items, validation}` envelope |
| `GET` | `/api/queue` | List queue items (filter by `status`) |
| `GET` | `/api/queue/pending` | List pending items |
| `PATCH` | `/api/queue/{id}` | Edit a queue item's fields |
| `PATCH` | `/api/queue/{id}/status` | Update item status (`pending` / `fetched` / `synced` / `completed` / `skipped`) |
| `DELETE` | `/api/queue/{id}` | Delete a queue item |
| `GET` | `/api/workouts/queue` | App-facing: get pending workouts as WorkoutKit compositions |
| `GET` | `/api/workouts/queue/scheduled?from=` | App-facing: delivered, still-due workouts as compositions; the app restores missing ones onto a new or reinstalled phone's watch |
| `PATCH` | `/api/workouts/queue/{id}` | App-facing: confirm install → `synced` (never downgrades completed/skipped) |
| `DELETE` | `/api/workouts/queue/{id}` | App-facing: mark item as synced (persists the record) |
| `GET` | `/api/workouts/queue/{id}/shoe` | The pair of shoes planned on a session: `{sessionId, plannedShoeId}`, `null` when none is |
| `PUT` | `/api/workouts/queue/{id}/shoe` | Plan a pair on a session ahead of the run (`{"shoeId": null}` takes it off). The workout that comes to count for the session takes the pair in place of the default one. 409 for a retired pair |

### Workout Actions

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/workouts/actions` | List pending edit/delete actions |
| `POST` | `/api/workouts/actions` | Create an edit or delete action |
| `POST` | `/api/workouts/actions/batch` | Create multiple actions at once |
| `DELETE` | `/api/workouts/actions/{id}` | Acknowledge a processed action |

### Device Inventory

| Method | Endpoint | Description |
|--------|----------|-------------|
| `PUT` | `/api/workouts/inventory` | Sync full on-device workout snapshot (idempotent replace) |
| `GET` | `/api/workouts/inventory` | Get stored inventory |

### Missed Workout Feedback

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/workouts/feedback` | Record feedback for a missed workout (upsert by `workoutId`; `action: "skip"` retires the queue item) |
| `GET` | `/api/workouts/feedback` | Retrieve feedback history (filters: `since`, `limit`, `action`) |

### Training Plans

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/plans` | Create a training plan |
| `GET` | `/api/plans` | List plans (filters: `status`, `activity_type`; includes computed `progress`, `finishable` and `races`) |
| `GET` | `/api/plans/{id}` | Get plan with metadata |
| `PATCH` | `/api/plans/{id}` | Update plan fields |
| `POST` | `/api/plans/{id}/complete` | Complete an active plan (rating/feedback stored as a coaching note) |
| `POST` | `/api/plans/{id}/validate` | Deterministic schedule check → `{plan_id, warnings, weeks}` (ramp, taper, collisions, guardrails) |
| `DELETE` | `/api/plans/{id}` | Delete a plan (queue items keep `plan_id` set to null) |
| `GET` | `/api/plans/{id}/workouts` | Get all queued workouts for a plan |
| `GET` | `/api/plans/{id}/schedule` | Read the plan's recurring weekly cadence, resolved to dated sessions |
| `PUT` | `/api/plans/{id}/schedule` | Set the cadence (collisions with queued runs are warned, not blocked) |
| `DELETE` | `/api/plans/{id}/schedule` | Clear the cadence |

### Calendar

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/schedule/calendar?from=&to=` | Unified timeline merging queued runs + scheduled strength sessions, each with a `conflict` flag. At most two years at a time |

### Plan Notes

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/plan-notes` | Add a cross-conversation coaching note |
| `GET` | `/api/plan-notes` | List notes (filters: `plan_id`, `kind`, `conversation_id`, `since_days`, `limit`) |
| `GET` | `/api/plan-notes/context` | Condensed coaching context (plans + notes) for LLM consumption, with what the coach should know about the athlete's units, time zone, setbacks and strength app |
| `GET` | `/api/plan-notes/{id}` | Get a note |
| `PATCH` | `/api/plan-notes/{id}` | Update a note |
| `DELETE` | `/api/plan-notes/{id}` | Delete a note |

### Health Metrics

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/health/metrics` | Bulk upsert daily health metrics (null fields preserved; `clear` names columns to empty) |
| `GET` | `/api/health/metrics` | Query metrics (required: `start_date`, optional: `end_date`) |
| `GET` | `/api/health/metrics/usual` | The last 7 complete days of the daily metrics against the 28 days before (optional: `timezone`) |
| `GET` | `/api/health/sleep/nights` | When you slept, night by night, and your usual times (optional: `start_date`, `end_date`, `timezone`) |
| `GET` | `/api/me/data-coverage` | What has been arriving, workouts and nutrition included: `{today, windowDays, kinds: [{kind, firstDay, lastDay, recentDays}]}` (camelCase). `recentDays` counts days with data in the last 30; a kind that never arrived has nulls and a 0 (403 for a coach token) |

### Nutrition

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/nutrition` | Bulk upsert daily dietary totals (null fields preserved) |
| `GET` | `/api/nutrition` | Query daily rows (required: `start_date`; optional: `end_date`, `limit`) |
| `GET` | `/api/nutrition/summary` | Intake, body weight and training load per period (optional: `period=week\|month`, `timezone`) |
| `DELETE` | `/api/nutrition/{date}` | Remove a whole day's row |

## MCP Server

The server ships with an [MCP](https://modelcontextprotocol.io) endpoint that exposes training data to AI assistants (Claude or ChatGPT, for example), so one can act as your running coach. **It is part of the same container and needs no setup**: wherever the dashboard is reachable, the coach is at `/mcp` on the same address.

```
http://<machine-name>:8001/mcp
```

Each person connects as **themselves**, so the data is scoped to their account — this is the "point your own Claude (or any LLM) at it" path. There are two ways to do that. An assistant that can be given a header sends a token of that person's as `Authorization: Bearer` (the dashboard's **Connect** dialog makes one). An assistant that cannot, such as claude.ai, [signs in with OAuth](#signing-in-from-an-assistant): you approve it in the dashboard and it is given a token of its own. Either way the assistant holds a *coach token*, which works for the coach and [nothing else](#what-an-assistant-can-do-with-its-token). A request without a valid token gets a 401. Set `MCP_ENABLED=false` in `.env` to serve no coach endpoint at all.

### Connect a client

The quickest way: in the dashboard, **Settings → AI coach → Connect** shows the setup for your client: an extension to install for Claude Desktop, the address to paste for Claude on the web and phone, and for the others a snippet with the server address and a new token already filled in. The sections below are the same thing by hand; substitute your server's address and your token.

There are two ways to connect, and for any one assistant you only need one of them:

| | Sign in (OAuth) | A token |
|---|---|---|
| **Covers** | Claude everywhere at once: on the web, in the phone apps and in Claude Desktop. The connection belongs to your Claude account, so you set it up once. ChatGPT connects the same way | The one app you set it up in: Claude Desktop (through the Loopback extension), Claude Code, Cursor, VS Code and other clients on your computer |
| **You do** | Paste the server's address in Claude and approve in the dashboard ([steps](#signing-in-from-an-assistant)) | Create a token in the dashboard and give it to that app (below) |
| **Your server needs** | To be reachable from the internet over HTTPS: [built-in HTTPS](#built-in-https-a-server-with-a-public-ip-and-a-domain) on a server with a domain, or the [Tailscale add-on](#tailscale-a-home-server-no-domain-no-open-ports) on a home server | To be reachable from the computer the app runs on; a home network or tailnet is enough |

So: if your server can be reached from the internet, sign in once from Claude and you are done for the web, your phone and Claude Desktop. ChatGPT signs in the same way, from its own connector settings. The token route is for Claude Desktop on a server that cannot be reached from the internet, and for tools that run on your computer.

Signing in is new in 0.1.30. Everything that worked with a token before still does, unchanged.

**Claude Code**

```bash
claude mcp add training --scope user --transport http \
  http://<machine-name>:8001/mcp \
  --header "Authorization: Bearer <your-token>"
```

`--scope user` makes the server available in every folder. To replace an existing entry (for example after rotating the token), run `claude mcp remove training --scope user` first; `add` refuses to overwrite.

**Claude Desktop** (with the extension, for a server that is not reachable from the internet)

Claude Desktop cannot send a bearer token to a remote server by itself, so Loopback hands out a small **extension** that does it. Nothing else has to be installed, and no config file is edited.

1. In the Loopback dashboard go to **Settings → AI coach → Connect**, pick **Claude Desktop** and create the token.
2. Click **Download** and open the file (`loopback-coach.mcpb`). Claude Desktop shows it with an **Install** button. If the file does not open in Claude Desktop, use **Settings → Extensions → Advanced settings → Install Extension…** there and pick it.
3. Install it. When it asks for settings, the server address is already filled in; paste the token into **Token**. Claude Desktop keeps it in the system keychain.

   Claude Desktop warns that an extension can access your computer, and lists the developer as unknown. That is expected: it shows both for an extension that is installed from a file and is not signed. This one reads no files. It only passes messages between Claude Desktop and your server, and its two small scripts are readable in [`backend/app/desktop_extension/server`](backend/app/desktop_extension/server).
4. Ask in a new chat: *"What did I run this week?"*

You need the extension only when your server cannot be reached from the internet. If it can, [sign in from Claude](#signing-in-from-an-assistant) instead: that one connection also covers Claude Desktop, and you can skip this section. (Do one or the other in Claude Desktop, not both, or the coach is there twice.)

The extension is one small script that passes messages between Claude Desktop and `/mcp` on your server, run by the Node.js that Claude Desktop ships. If the server restarts while Claude Desktop is open (an upgrade, a reboot), the extension reconnects by itself. The download is the same for everyone on the server: it holds the address but never a token, so it is safe to pass on to someone else in the household, who then pastes their own.

If it does not connect:

- **Claude says the token was rejected:** it was mistyped or revoked. Create a new one (step 1) and paste it under **Settings → Extensions → Loopback Coach** in Claude Desktop.
- **The extension shows an error or its tools are missing:** this computer cannot reach the server. Open the dashboard address in a browser on the same computer to confirm; on a tailnet, check that Tailscale is on. The extension writes the exact reason to its log in Claude Desktop. Once the address is reachable again, restart Claude Desktop.
- **The address changed:** edit it in the extension's settings; the dashboard address is enough, `/mcp` is added for you.

<details>
<summary>By hand, without the extension (<code>mcp-remote</code>)</summary>

The same connection through a config file and [`mcp-remote`](https://github.com/geelen/mcp-remote), for a Claude Desktop where extensions are switched off.

1. **Install [Node.js](https://nodejs.org)** (20.18 or newer) if you don't have it. The helper runs through `npx`, which comes with Node.
2. **Create a token.** In the Loopback dashboard go to **Settings → AI coach → Connect**, pick **Claude Desktop**, create the token and copy it. It is shown only once. (You do not need the download it also offers.)
3. **Open the config file.** In Claude Desktop: **Settings → Developer → Edit config**. This opens `claude_desktop_config.json`:
   - macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`
   - Windows: `%APPDATA%\Claude\claude_desktop_config.json`
4. **Add the server.** If the file is empty, paste this whole block. If it already has an `mcpServers` section, add only the `"training": { … }` entry inside it.

   ```json
   {
     "mcpServers": {
       "training": {
         "command": "npx",
         "args": [
           "-y", "mcp-remote",
           "https://<your-server>/mcp",
           "--header", "Authorization:${AUTH_HEADER}"
         ],
         "env": { "AUTH_HEADER": "Bearer <your-token>" }
       }
     }
   }
   ```

   Replace `https://<your-server>/mcp` with the address you open the dashboard at, plus `/mcp`, and `<your-token>` with the token from step 2 (keep the word `Bearer` and the space in front of it).

   If your address starts with `http://` (for example `http://<machine-name>:8001` inside a tailnet), add one more line to `args`, or the helper refuses to connect:

   ```json
           "--header", "Authorization:${AUTH_HEADER}",
           "--allow-http"
   ```

5. **Quit Claude Desktop completely and reopen it.** The config is only read at startup, and closing the window is not enough (macOS: Cmd+Q; Windows: quit from the system tray icon).
6. **Check it works.** **Settings → Developer** should list `training` with the status **Running**. Then ask in a new chat: *"What did I run this week?"*

If it does not connect:

- **`training` shows Failed or Not responding:** click **View logs** next to it (the file is `mcp-server-training.log`, in `~/Library/Logs/Claude/` on macOS or `%APPDATA%\Claude\logs\` on Windows). The usual causes are invalid JSON (a missing comma) or Node.js not being found.
- **`npx` not found although Node.js is installed:** Claude Desktop does not read your shell profile, so a Node.js installed through a version manager (nvm, fnm, asdf) is invisible to it. Run `which npx` in a terminal and use that full path as `"command"` in place of `"npx"`.
- **401 errors in the log:** the token is wrong, was revoked, or `Bearer ` is missing in front of it.
- **Timeouts:** this computer cannot reach the server. Open the dashboard address in a browser on the same computer to confirm.

Why the config looks like this: the token goes in `env` and is referenced as `${AUTH_HEADER}` because Claude Desktop on Windows mishandles spaces inside `args` values (on macOS a plain `"Authorization: Bearer <your-token>"` argument also works). `--allow-http` is needed because `mcp-remote` refuses plain HTTP to anything but localhost; that is acceptable inside a tailnet, where traffic is already encrypted by WireGuard, and not on the open internet.

</details>

<a id="signing-in-from-an-assistant"></a>**Claude: web, phone and desktop** (signing in with OAuth)

claude.ai and the Claude phone apps cannot be given a token. They sign in instead, with OAuth: you paste the server's address, approve the connection in the Loopback dashboard, and Claude is handed a token of its own.

1. In the Loopback dashboard, open **Settings → AI coach → Connect**, pick the entry for Claude and click **Open in Claude**. Claude opens its **Add custom connector** form with the name and your server's address filled in. Add it.
   By hand it is the same form: in Claude, **Settings → Connectors → Add custom connector**, then paste your server's address followed by `/mcp` (the dashboard shows it in that same entry).
2. Click **Connect**. Your browser opens the Loopback dashboard, which asks you to sign in if you are not, and then whether to let Claude act as your coach. Choose **Allow**.
3. Ask in a new chat: *"What did I run this week?"*

That is the whole setup for Claude. The connector belongs to your Claude account, so it is there in the Claude phone apps and in Claude Desktop too, with nothing to repeat on them. (In Claude Desktop you can also start from its own **Settings → Connectors**; it is the same connector.)

The connection then shows up as **Coach · Claude** under **Settings → Devices & tokens**, where **Revoke** disconnects it. Claude never sees your password.

What this needs:

- **A server Claude can reach.** Claude connects from Anthropic's servers, so the address has to work from the internet, over HTTPS, on the standard port (443). The [built-in HTTPS](#built-in-https-a-server-with-a-public-ip-and-a-domain) setup gives you that for a server with a domain, and the [Tailscale add-on](#tailscale-a-home-server-no-domain-no-open-ports) for a home server, where it publishes the coach and nothing else. A server that is only on your home network or tailnet cannot be connected this way; use Claude Desktop with the extension for that one.
- **Nothing to configure.** The server tells Claude where to sign in, and reads its own address from the request Claude makes, which is right behind Tailscale and Caddy. Behind a proxy that replaces the `Host` header, set `PUBLIC_URL` (see [Configuration](#configuration)).

Only the coach has to be public for this, not the dashboard. Everything Anthropic's servers call is `/mcp`, `/oauth/token` and two documents under `/.well-known/`. The pages you sign in and approve on are opened by your own browser only, so they can stay on a private address, and no page that takes a password is then on the internet. The Tailscale add-on is set up this way. To do the same behind a proxy of your own, publish only those paths and tell the server where the dashboard is: `OAUTH_AUTHORIZATION_PORT` if it is the same name on another port, `OAUTH_AUTHORIZATION_ORIGIN` if it is another name.

This has been used with claude.ai and, since 0.1.32, with ChatGPT: add the same address as a connector there and approve it the same way. Other assistants that sign in with OAuth can connect too, as long as they identify themselves with a published client document (the newer of the two ways an MCP client can introduce itself; Claude Code does, though signing in from it has not been tried here). An assistant Loopback does not know is shown by its web address on the approval page, with a warning. Assistants that expect to register themselves with the server first are not supported yet, and neither are ones that want the answer sent to an address scheme of their own instead of https.

**Cursor** (`~/.cursor/mcp.json`)

```json
{
  "mcpServers": {
    "training": {
      "url": "http://<machine-name>:8001/mcp",
      "headers": { "Authorization": "Bearer <your-token>" }
    }
  }
}
```

**VS Code** (`.vscode/mcp.json` — the `inputs` block prompts for the token on first use and keeps it out of the file, which matters if you commit `.vscode/`)

```json
{
  "inputs": [
    {
      "type": "promptString",
      "id": "training-token",
      "description": "Training API token",
      "password": true
    }
  ],
  "servers": {
    "training": {
      "type": "http",
      "url": "http://<machine-name>:8001/mcp",
      "headers": { "Authorization": "Bearer ${input:training-token}" }
    }
  }
}
```

Any other MCP client works the same way — a streamable-HTTP URL plus a bearer
header (Cline, the OpenAI Agents SDK's `MCPServerStreamableHttp`, LangChain's
`langchain-mcp-adapters`, and so on). The server speaks plain MCP, so the model
behind the client is your choice. Sanity-check a new setup with
`npx @modelcontextprotocol/inspector`.

<a id="reachability"></a>**Reachability:** clients that run on your own machine (Claude Desktop with the
extension, Claude Code, Cursor, VS Code) reach the server directly, at the same
address as the dashboard. Cloud-hosted connectors — claude.ai's connectors,
OpenAI's *hosted* MCP tool — call from the provider's servers instead, so they
need an address that works from the internet, over HTTPS on port 443.

### What an assistant can do with its token

A token an assistant gets by signing in, and one the **Connect** dialog makes, is a **coach token**. The server accepts it for the requests the coach's tools make and answers 403 to everything else. So whoever holds one, whether that is Anthropic's or OpenAI's servers or a config file on a laptop:

- **can** read your workouts, plans and notes and the health data you share with the coach, and create or change plans, watch workouts, notes, shoes, fuelling and illness or injury entries. That includes deleting a recorded workout. It can also save its analysis of a run on that run, and replace it. It has no tool for removing one, though an analysis goes with its workout when that is deleted.
- **cannot** change your password, create or revoke tokens, change what you share with the coach, approve another assistant, download your data as a file, or upload data as if it were your phone.
- **cannot read what you chose not to share**, also not by calling the API directly. For a coach token the sharing setting in the app is enforced by the server on every request.

It does not expire. If one leaks, or you stop using an assistant, revoke it under **Settings → Devices & tokens**, where coach tokens are marked **Coach only**.

A Garmin watch gets a **watch token**, which can read the coming planned workouts and nothing else.

Every other token is a **full** token, which can do everything you can: the ones the dashboard and the phone get when you log in, and the ones you make with **New token** for a script of your own. Tokens from before 0.1.33 are full tokens too, including those an assistant was given; nothing was taken away from them in the upgrade. To swap one for a coach token, revoke it and connect that assistant again.

### Running the MCP on its own

Only needed for a client that launches the server itself over stdio, or to run
the MCP on a different machine than the API. It needs
[uv](https://docs.astral.sh/uv/).

```bash
cd mcp
cp config/.env.example config/.env   # TRAINING_API_URL + TRAINING_API_KEY
uv run start
```

`TRAINING_API_KEY` is a token for the account the MCP acts as when the caller
sends no `Authorization` header (always the case over stdio). The default
transport is stdio; `MCP_TRANSPORT=http` (with optional `MCP_HOST` /
`MCP_PORT`, default 8590) serves streamable HTTP at `/mcp` instead, forwarding
each caller's own `Authorization` header to the API. Set
`REQUIRE_AUTH_HEADER=true` there to disable the `TRAINING_API_KEY` fallback.

## Development

Want to contribute? See [CONTRIBUTING.md](CONTRIBUTING.md).

```bash
make up       # Start containers
make down     # Stop containers
make build    # Rebuild images
make logs     # Tail container logs
make migrate  # Run database migrations manually

# Create a new migration after changing models
make create_migration m="add new column"

# Backend tests (inside the container)
docker compose exec app python -m pytest

# The Claude Desktop extension's relay script (Node 18+, no install)
node --test backend/tests/desktop_extension/relay.test.js
```

### Cutting a release (maintainers)

1. Bump `__version__` in `backend/app/version.py` — the single source of truth (`pyproject.toml`, `/api/health`, and the dashboard all derive from it) — and add a `CHANGELOG.md` entry.
2. Commit, then tag and push:

   ```bash
   git tag -a v0.1.0 -m "v0.1.0"
   git push origin main v0.1.0
   ```

3. The [Docker workflow](.github/workflows/docker-publish.yml) builds and publishes `ghcr.io/aderaaij/loopback-training-server:{0.1.0, 0.1}`.
4. The same workflow then lists the release in the [MCP Registry](https://registry.modelcontextprotocol.io) from `server.json`. It fills in the version and the image tag from the git tag, so that file needs no bump. If this job fails the image is still published; the registry simply keeps showing the previous release.

### Project Structure

```
├── docker-compose.yml          # PostgreSQL + API orchestration
├── .env.example                # Compose configuration template (copy to .env)
├── .github/                    # CI + GHCR image workflows, README screenshots
├── Makefile                    # Dev shortcuts
├── backend/
│   ├── Dockerfile              # Multi-stage build: Node (frontend) + Python 3.13 (uv); context = repo root
│   ├── pyproject.toml          # Dependencies (uv/hatch)
│   ├── config/.env.example     # Env template for running outside Docker
│   ├── app/
│   │   ├── main.py             # FastAPI app (+ serves the SPA build)
│   │   ├── config.py           # Settings (pydantic-settings)
│   │   ├── auth.py             # Bearer token auth
│   │   ├── auth_events.py      # Audit trail recording helper
│   │   ├── cli.py              # User/token admin CLI
│   │   ├── coach_extension.py  # Builds the Claude Desktop extension (.mcpb) on request
│   │   ├── desktop_extension/  # Its contents: manifest + the stdio-to-/mcp relay (server/relay.js)
│   │   ├── database.py         # SQLAlchemy setup
│   │   ├── models/             # ORM models
│   │   ├── routes/             # API endpoints
│   │   └── schemas/            # Pydantic request/response models
│   ├── migrations/             # Alembic migrations
│   └── tests/                  # API tests (run in-container)
├── frontend/
│   └── src/
│       ├── components/         # Layout, shared UI, chart primitives, route map
│       ├── lib/                # API client, wire types, auth context, query hooks
│       ├── screens/            # One file per screen (athlete + admin)
│       └── styles/             # Design tokens + per-screen CSS
└── mcp/
    ├── pyproject.toml          # MCP dependencies (a path dependency of the backend)
    ├── config/.env.example     # Environment template for running it standalone
    └── training_mcp/           # Mounted by the backend at /mcp (backend/app/mcp_mount.py)
        ├── main.py             # FastMCP server (+ standalone stdio / HTTP entry point)
        ├── tools/              # MCP tool definitions
        └── services/           # API client
```

## Thanks

To the people who have made the server better:

- [@johnzanussi](https://github.com/johnzanussi) added to the dashboard's calendar: entries marked as completed, missed or skipped ([#28](https://github.com/aderaaij/loopback-training-server/pull/28)), an icon for days with a conflict ([#29](https://github.com/aderaaij/loopback-training-server/pull/29)), the setting for the first day of the week ([#30](https://github.com/aderaaij/loopback-training-server/pull/30)) and a click on an entry to see its details ([#34](https://github.com/aderaaij/loopback-training-server/pull/34)). Also metric and imperial units on the dashboard ([#9](https://github.com/aderaaij/loopback-training-server/pull/9)) and the CARTO API key in the Docker configuration ([#8](https://github.com/aderaaij/loopback-training-server/pull/8)).
- [@chrisheckey](https://github.com/chrisheckey) reported that plan validation read a distance goal in miles as meters, traced it to the line, and proposed the fix that shipped in 0.1.41 ([#74](https://github.com/aderaaij/loopback-training-server/issues/74)).

The [app](https://github.com/aderaaij/loopback-training-app#thanks) has its own list.

A bug report or an idea is as welcome as code: [open an issue](https://github.com/aderaaij/loopback-training-server/issues), or see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT
