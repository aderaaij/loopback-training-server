# Training API

Personal workout tracking API with Apple Watch integration queue, training plans, health metrics, and a web dashboard.

The companion iOS app lives at [aderaaij/loopback-training-app](https://github.com/aderaaij/loopback-training-app); a working copy is usually checked out as a sibling directory (`../loopback-training-app`). Cross-reference it for the client side of the API contract (`WorkoutAPIClient.swift`, `SessionStore.swift`, `WorkoutScheduleManager.swift`) before changing wire formats — and `git pull` it first, since development happens elsewhere.

## Tech Stack

- **Backend:** FastAPI (Python 3.13) with Uvicorn
- **Database:** PostgreSQL 16 with SQLAlchemy 2.0 ORM, Alembic migrations
- **Package manager:** uv
- **Frontend:** React 19 + TypeScript SPA ("Loopback", in `frontend/`) — Vite 8, React Compiler, TanStack Query, react-router, hand-rolled SVG charts, Leaflet route maps
- **MCP Server:** FastMCP (in `mcp/`; 3.1.1, pinned together with the MCP SDK in `backend/pyproject.toml`)
- **Infrastructure:** Docker Compose (`docker-compose.yml`)

## Project Structure

```
backend/
  app/
    main.py              # FastAPI app entry point (+ serves the SPA build, see below)
    auth.py              # Bearer token auth
    config.py            # Pydantic-settings
    database.py          # SQLAlchemy setup
    models/              # ORM models
    routes/              # API route handlers
    schemas/             # Pydantic request/response schemas
  migrations/            # Alembic migrations
  Dockerfile             # Multi-stage build: Node (frontend) + uv (backend); context = repo root
frontend/
  src/
    lib/                 # api client, wire types, auth context, query hooks, formatters
    components/          # layout, shared UI, SVG chart primitives, route map
    screens/             # one file per screen (Overview, Calendar, Workouts, Plans, Notes, Health, Queue, Settings, Users, System; Login, Join and OAuthConsent stand outside the layout)
    styles/              # global design tokens + per-screen CSS
mcp/
  training_mcp/          # Python package (NOT `app` — see MCP Server below)
    main.py              # FastMCP server; standalone entry point
    config.py            # MCP settings
    coaching/            # Coaching playbook content (core.md + goals/*.md) + loader
    tools/               # MCP tool routers (workouts, shoes, fuel, queue, actions, feedback, health, plans, coaching, pace)
    services/            # HTTP client for backend API
```

## Frontend (web dashboard)

The authenticated React dashboard replaces the old unauthenticated server-rendered one.
It is served **same-origin by FastAPI**: the Docker build bakes `frontend/dist` into the
image at `/app/static` (`SPA_DIST` env var), `main.py` serves it at `/` with an SPA
fallback for client-side routes. No CORS needed; the Tailscale Serve setup is unchanged.

```bash
cd frontend
npm run dev        # Vite dev server on :5173, proxies /api → localhost:8001
npx tsc -b         # typecheck
npm run build      # production build (also run inside the Docker build)
npm run lint       # oxlint
npm test           # the helpers in src/lib, with Node's own test runner
npm run i18n       # what each translation is missing or no longer uses (a report, not a gate)
```

**Tests cover the helpers in `src/lib`, not the screens** (since 2026-12-10).
`npm test` runs `frontend/tests/*.test.ts` with `node --test`. Node strips the types
itself (22.18 or newer), so there is no test dependency; the one piece added is
`tests/resolve.mjs`, loaded with `--import`: the source imports its neighbours without
an extension, Node looks for exactly the file named, so a relative import that is not
found is tried again with `.ts`. Things worth not re-deriving:
- **Only `.ts` files can be loaded.** Node does not read JSX, so a helper whose imports
  reach a `.tsx` file cannot be tested this way. The chart arithmetic in
  `components/charts.tsx` is in that position until it moves to a `.ts` file.
- **There is no browser.** A helper that reads `localStorage`, `navigator`, `window` or
  `document` gets a stand-in put on `globalThis` before it is imported
  (`language.test.ts`). Node has a `navigator` of its own, with the machine's language.
- **Each test file is its own process and pins what the machine would otherwise
  decide.** The language: `setLanguageChoice('en')`, or it follows the machine. The time
  zone: `process.env.TZ` at the top of the file, one zone per file, because `format.ts`
  keeps its `Intl` formatters and a formatter keeps the zone it was made in
  (`dates.test.ts` is New York, `dates-east.test.ts` is Cairo).
- **Expected translations are read from the catalog**, not repeated, so a translator
  can reword without touching a test. `locales.test.ts` checks every catalog for a
  lost or misspelled `{placeholder}`.
- The tests are a TypeScript project of their own (`tsconfig.test.json`), so
  `npm run build` typechecks them, inside the Docker build too.
- **A request in the dashboard writes its path out in the call** (``api.get(`/api/plans/${id}`)``): `backend/tests/test_dashboard_calls.py` reads the calls from `frontend/src` and checks each against the app's routes. A placeholder that picks between routes instead of standing for an id goes in `CHOICES` there.
- **A day without a time is not a moment.** The API sends plan dates, calendar entries
  and health days as `2026-06-30`, and `new Date` reads that as midnight UTC: the day
  before in the Americas, and a time nobody set east of Greenwich. `parseDate` in
  `format.ts` reads it as local midnight; the first tests found this.

**Wire-casing warning:** the API's JSON casing is inconsistent per resource — auth,
feedback and calendar are camelCase; workouts, queue, plans and health-metrics are
snake_case; plan-notes are mixed. `frontend/src/lib/types.ts` mirrors this exactly on
purpose. Don't "normalize" one side without the other.

**Dashboard text goes through `t()`.** Write it in English and wrap it:
`t('Daily steps')`, `t('Last synced {when}', { when })`, and
`tn('{n} workout', '{n} workouts', n)` for counted text (all from
`frontend/src/lib/language.ts`). The English text is the key, and text
without a translation shows in English. A change that adds or rewords text brings Dutch,
Spanish and Portuguese with it, in `frontend/src/lib/locales/`, in the words each catalog
already uses for the same thing; `npm run i18n` lists what is missing. An outside
contributor doesn't have to write them: we add them before the change is released.
Call `t()` while rendering or in a handler, never at module scope: a label built when the
file loads keeps the language it loaded in. Don't
glue a sentence together from translated pieces or pick a plural by hand; give `t()`
the whole sentence with `{placeholders}`. Screens are being converted one pull request
at a time, so many still hold bare English text: wrap what you add or change, and leave
the rest of the screen to its own PR. Text the API sends (`detail` in an error) stays
English.

**Every colour is a variable in `styles/themes.css`** (since 0.1.57). Write `var(--…)` or a `color-mix` of one, in CSS and TSX alike; `tests/themes.test.ts` fails on a colour written anywhere else (allowed: the QR codes, Strava's dot). Things worth not re-deriving:
- **The palettes are the phone app's** (`OpenHealthSync/DesignSystem/Palettes.swift`), value for value; a palette changed there is changed here too. The dashboard's own colours (teal, gold, orange, steel, the chart sets) have one value per mode, not per theme. Loopback dark keeps its two purples from before.
- **`<html>` carries `data-theme` and `data-mode`**, and any element may: that is how Settings shows a theme on a swatch. Variables worked out from others are therefore set on `[data-theme]`, not on `:root`.
- **Coloured text on a tint of the same colour uses the `-ink` variable** (`--green-ink` on 14% green): on light the plain colour drops under 4.5:1. Glows multiply by `--glow`, which is 0 on light.
- **`--load-*`, `--macro-*` and `--energy-*` are sets** validated for colour blindness on every theme's cards. Change a set as a whole; the test measures it.
- **The choice is `lib/appearance.ts`**, per browser like the language. `boot/theme.js` repeats its rules and the twelve page colours, because it has to run before the first paint, outside the bundle (the CSP allows no inline script; the plugin in `vite.config.ts` puts it in the head). `appearance.test.ts` holds the two together: a new theme needs a line in both.
- **Leaflet draws the route as SVG**, so `var(--accent)` works as a line colour and follows a change by itself. Only the tiles are swapped (`lib/mapTiles.ts`: CARTO's `dark_` to `light_`, any other address untouched).

**Charts are hand-rolled SVG in `components/charts.tsx`** (no charting library), and
every one stretches a fixed viewBox to the container with `preserveAspectRatio="none"`.
⚠️ **That means viewBox units are NOT screen pixels** — a pointer event's SVG coordinate
is meaningless, so `useChartHover` resolves the pointer against the *wrapper element's*
rect and hands back a data index the chart maps to its own geometry. Hover is one
primitive (`useChartHover` + `ChartTooltip` + `TipRow` + `Crosshair`), not one per chart;
`'band'` mode for bars, `'point'` mode for lines/dots. Three things worth not
re-deriving: (1) the tooltip **pins to the top corner away from the mark** rather than
tracking it — centred on the mark it covers the mark whenever the card is short (150px
card vs ~140px tooltip), and a tracking tooltip has no width it can clamp itself to
without measuring, so it overflows on a narrow screen; (2) **`useChartHover` must be
called before a chart's early `return null`**, or the hook count changes with the data
and React throws; (3) sparse series (weight) snap to the nearest real reading resolved
in **full-day index space** — indexing only the days that have a reading spaces them
evenly, which they are not, and the marker drifts off the line. Don't add SVG `<title>`
tooltips back: they're a slow one-line native popup that never fires on a line chart's
individual points, which is what this replaced.
**The Health charts place rows by position**, and the API sends no row for a day without
data: `everyDay` (`lib/everyDay.ts`, since 0.1.56) puts the blank days in, and a new
chart of daily or weekly rows needs it too. The daily nutrition charts do without on
purpose: they show logged days only.

**Screens and languages are files of their own (since 0.1.56).** A screen is listed in
`lib/screens.ts` with its route, a language in `lib/catalogs.ts`. Every `import()` goes
through `loadChunk` (`lib/chunks.ts`), which reloads the page when the file is gone
because the server was upgraded: once per build at most, and never when the server's page
is still the same build. The screens' stylesheets are imported in `screens.ts`, in a fixed
order, because they build on each other. `setLanguageChoice` takes effect when the catalog
has arrived; in the tests they are all there from the start (`tests/resolve.mjs`).

**The page is sent with `script-src 'self'`** (`_DASHBOARD_HEADERS` in `main.py`, since
0.1.56), so an inline script or one from a CDN will not run: import it, so that it is in
the build. `npm run dev` does not send the header, so such a mistake only shows on a
served build.

**`Modal` (`components/ui.tsx`) is a `<dialog>` opened with `showModal()`** (since 0.1.56);
give it its title as `label`. Anything that has to show above an open dialog is rendered
inside it: the dialog is in the browser's top layer and no z-index reaches over it.

Login is rate-limited (5/min/IP). On any 401 the SPA wipes its token and returns to
the login screen. The bearer token lives in localStorage (`loopback.*` keys). Because
of that 401 contract, *authenticated* endpoints that check a password signal "wrong
password" with **400, never 401** (e.g. `POST /api/auth/password` on a wrong current
password). Login itself 401s on bad credentials — there is no token to wipe yet.

**One browser, one session, in every tab (since 0.1.36, 2026-11-30):** the
token is in localStorage, which all tabs share, and every request reads it from there.
Who the dashboard *shows* is React state per tab, and what it fetched sits in the
TanStack Query cache. Three things keep those together, all through `show()` in
`lib/auth.tsx`:
- **Every change of session drops the cached account data** (`forgetAccountData`).
  Before, signing out and in as someone else showed the previous account (Settings
  named it and listed its tokens) until each query happened to refetch.
- **A `storage` listener makes a tab follow another tab's sign-out or sign-in.** It
  only changes what the tab holds in memory, **never storage**: a clear from the
  following tab, arriving late, would wipe the session the other tab just started.
  `authStorage.save` writes the user last, which the listener takes to mean the
  session is all there.
- **`RequireAuth` (`App.tsx`) keys the signed-in screens by session.** Removing a query
  tells a mounted screen nothing: on a build without the key, a tab switched under a
  mounted Plans screen kept showing the earlier athlete's plan under the new name.
- A query asked without a token marks itself `meta: { sessionless: true }` and is kept.
  Today that is only `useInviteCheck`: accepting an invitation signs the earlier session
  out with the page still open, and the query, dropped then, would ask again about the
  code that was just used and write an `invite_failed`.
- **Known gap, left on purpose** (the user's call, 2026-11-30): a 401 for the *old*
  token that arrives after a switch still wipes the new session, because `request` in
  `lib/api.ts` does not compare the token it sent with the one now stored. It needs a
  request in flight during a switch made by code (an invitation accepted in another tab).
- Checked in Chrome on 2026-11-30 with two tabs against a local server: sign-out,
  sign-in, an accepted invitation and a session written over a live one, each followed
  by the other tab. The dashboard's tests cover only the helpers in `lib/`, so nothing
  automated guards it.

Account management is fully in the dashboard (admin CRUD on `/api/admin/users` —
role-guarded, deactivation revokes all tokens, deletion see "Deleting an account"
below; invitation links, see "Invitation
links" below; self-service `POST /api/auth/password` + `POST /api/auth/tokens`). New passwords require ≥8 chars; the CLI (`app.cli`)
remains as a fallback. Remaining dashboard work (polish list):
see `docs/dashboard-next-steps.md` (`docs/` is gitignored — local working notes
and handoff docs, not part of the shared repo).

**Admin vs athlete dashboard (2026-07-17):** an admin (role `admin`) manages accounts
and is not an athlete, so the athlete screens (Overview/Calendar/Workouts/Plans/Notes/
Health/Queue) are hidden for them — the `AthleteOnly` guard in `App.tsx` redirects
those routes (incl. `/`) to `/users`, and `Layout.tsx` swaps to an admin-only nav
(Users + System). The athlete experience is byte-for-byte unchanged. Admins keep
`/settings` (own password/tokens). The two **admin-only screens**:
- **Users** (`screens/Users.tsx`) — the existing member CRUD, now with an expandable
  per-user **token list** (`GET/DELETE /api/admin/users/{id}/tokens[/{tid}]`, revoke a
  single stolen device without nuking the whole account) and a **sync-freshness** line
  per athlete (`lastWorkoutSyncAt` = when the last workout row arrived, `lastHealthDate`
  = newest health day). Metadata only — never workout content — so it respects the
  athlete/admin data boundary. Admins show no sync line (they have no data).
- **System** (`screens/System.tsx`, `/system`) — backup freshness card (reads the
  read-only `/backups` mount, green<26h / amber<50h / red), DB size + row counts +
  Alembic head, and an **auth-activity feed** (`GET /api/admin/events`).

**Auth audit trail:** `auth_events` table (`models/auth_event.py`) + `record_auth_event`
helper (`app/auth_events.py`) log login success/failed/rate-limited, password
change/reset, token create/revoke, and user create/deactivate/reactivate/delete. FKs are
`SET NULL` (trail survives user deletion) and the attempted username is kept as text
(failed logins never resolve to a user). Events stage on the caller's session so they
commit atomically with the change they describe; the rate-limit handler (`main.py`)
uses its own short-lived session. The events endpoint opportunistically prunes rows
>365d on read (no timer). A login endpoint that may be publicly exposed (Funnel, Caddy) made this the
genuinely monitoring-shaped addition — failed-login/rate-limit visibility.

**What a stranger can do to the server (since 0.1.55, 2026-12-22):** the reasoning is in the docstrings of `app/hashing.py`, `app/body_limit.py`, `app/rate_limit.py` and `app/account_lock.py`; the tests are in `backend/tests/test_auth_limits.py`. Things worth not re-deriving:
- **No route hashes a password by itself.** `hash_for_member` and `verify_for_member` (`app/hashing.py`) do, after ending the transaction, so call them before anything is staged or locked, and check again afterwards what was checked before. `security.hash_password` is for the CLI and tests. The login runs whole on threads of its own (two at a time, eight waiting, then a 503 with `Retry-After`): merely making logins wait for each other on the shared threads held up a signed-in request for 40 seconds.
- **An address where a full token was used in the last week signs in through the other lane** (`vouch`), so a flood does not keep the owner out at home. From a new address, signing in during a flood mostly gets the 503. A phone can still be connected with a QR code, which checks no password. Neither client shows the 503's own text at sign-in: the dashboard has a sentence of its own, the app says it could not reach the server.
- **Anything that makes a session, a code or an account calls `hold_session` or `hold_account` first** (`app/account_lock.py`), or it can outlive a password change made at the same moment. Build the answer before the commit, not from a `refresh` after it: the row may be gone by then.
- **Bodies:** 1 MB for everyone; beyond it the token is looked at before the rest is read. A dead token gets 401 at any size, because the app signs out on that and on nothing else; a read-only account 403; a coach token 413. A full token stops at 16 MB, with a line in the log. The phone's largest upload is about 1.5 MB; a 24-hour ride was modelled at 5.2 MB. A route that needs more has to raise `CEILING`. The two paths of an assistant's sign-in that read a form (`/oauth/token`, `/oauth/authorize`) stop at 64 KB for everyone (`FORM_LIMIT`, since 0.1.58), because the form is parsed on the event loop; `python-multipart` has a lower bound in `constraint-dependencies` of both pyproject files.
- **Limits:** IPv6 counts per /64. The login has a second limit per /48, which only counts what the /64 limit let through: slowapi checks the decorator nearest the function first, so **the order of the two is what makes it work**. There is no limit per username on purpose, since anyone who knows a name could lock its owner out. The current password is limited per account.
- All of this state is per process, like the rate limits.
- **Left open:** guessing from many networks at once is only slowed by the queue, and someone with a stolen session can use up the ten password changes a minute of its account.

**Read-only accounts (since 0.1.35, 2026-11-29):** `users.read_only`, for the public demo's account,
whose password is published. `app/read_only.py` has the reasoning; the check is two lines
in `get_current_user` (`app/auth.py`): any request from such an account that is not a GET,
HEAD or OPTIONS gets a 403. It goes by method on purpose, so a route added later is closed
without anyone listing it — which also means **a GET that writes would let a read-only
account write**. Today the only one is the admin event feed's pruning, and an admin cannot
be read-only (`_refuse_read_only_admin` in `routes/admin.py`). `tests/test_read_only.py`
walks every route for the refusal. Two things follow the flag elsewhere: `GET /api/auth/me`
lists only the token that asked (visitors share the account), and `UserOut.read_only`
(`readOnly` in the login and `/me` answers) is what makes `Layout.tsx` show its notice.
It is set through the admin API only (`readOnly` on create and PATCH), by
`scripts/seed_demo.py --read-only` after the data is in; the Users screen shows a tag
and has no switch. The status is 403 and never 401, for the same reason as everywhere
else: a 401 signs the dashboard and the app out.

**MCP Registry record (2026-11-29):** `server.json` at the repository root is the
coach's entry in registry.modelcontextprotocol.io. Three things have to agree, and
`backend/tests/test_registry_manifest.py` checks them: its `name`, the
`io.modelcontextprotocol.server.name` label in `backend/Dockerfile` (the registry reads
it from the image to prove the record's author owns the image), and the image the
`oci` package points at. The remote is `https://{host}/mcp` with `host` as a declared
variable, because every user has their own address. The `registry` job in
`docker-publish.yml` publishes on a `v*` tag, signing in with the workflow's own
identity (`login github-oidc`, no secret) and writing the tag's version into the file
first, so **`server.json`'s version in the repository lags and is not bumped by
hand**. The description may not exceed 100 characters. `glama.json` only names the
maintainer, for claiming the listing on glama.ai; Glama builds the standalone coach in
`mcp/` (`uv run start`, stdio), which lists its tools without a server to talk to.

## Documentation

Two places describe how the server is installed, reached, connected and kept running, and a change to any of that goes in both:

- **`README.md` here**, versioned with the code: someone on an older release reads the README at that tag. It stays complete; it is not shortened in favour of the site.
- **The site, <https://loopback.ardenlab.dev/docs/>** (repository `aderaaij/loopback.ardenlab.dev`, usually checked out at `~/projects/web/loopback.ardenlab.dev`; the pages are Markdown in `src/pages/docs/`, and its README says how they are put together). It describes the latest release only, and walks through the whole product: server, phone app and assistant.

What needs the site changed too: the install steps, a setting in `.env` (its Configuration page lists them all), the ways to expose the server and the add-ons under `deploy/`, hosting on Railway or Render (`render.yaml`, `deploy/railway/`), invitations and accounts, connecting the phone or an assistant, what a coach token may do, backups and restore, upgrading, and the name of any button or screen those pages quote. That is a separate pull request in the site's repository, and merging it deploys it.

Run a command against a real server before writing it into either place. The README's restore command only worked on an empty database, and nobody knew until it was run against one holding data (PR #64).

## Development

```bash
make up                          # Start containers (postgres + app)
make down                        # Stop containers
make build                       # Rebuild images
make logs                        # Tail logs
make migrate                     # Run Alembic migrations
make create_migration m="desc"   # Create new migration
```

The API runs on port **8001**. Auth is per-user: `POST /api/auth/login` mints opaque `tapi_` bearer tokens (argon2 passwords, SHA-256-hashed tokens); only `/api/health`, `/api/auth/login`, first-run setup, `/api/auth/pairing/redeem` (the phone trading in a QR code, below), `/api/auth/invite/check` and `/api/auth/invite/accept` (someone joining with an invitation link, below) and the OAuth endpoints an assistant calls before it has a token (`/.well-known/oauth-*`, `/oauth/authorize`, `/oauth/token`; see "Signing in from an assistant") are unauthenticated.

**Connecting the phone app with a QR code (since 0.1.34, 2026-11-28):** `backend/app/pairing.py`, whose docstring has the reasoning; routes at the end of `routes/auth.py`; the dashboard's panel is `components/ConnectPhoneModal.tsx` (Settings → Phone app) with the link built in `lib/phonePairing.ts`. The app's half is `PairingLink.swift`, `PairingScannerSheet.swift` and `SessionStore.connect(with:)` in the app repo, and **the two sides have to agree on the link**: `https://loopback.ardenlab.dev/connect/#server=<address>&user=<username>&code=<code>`, each value percent-encoded and all three required. A third repo is involved since: the site (`~/projects/web/loopback.ardenlab.dev`, public repo `loopback.ardenlab.dev`) serves `/.well-known/apple-app-site-association`, which names the app's team and bundle id and the `/connect` path, and the landing page for a phone without the app.
- `POST /api/auth/pairing` (a full token, not an admin) makes a code: 32 random bytes, stored as a SHA-256 hash in `pairing_codes`, good once and for five minutes (`CODE_TTL`). `POST /api/auth/pairing/redeem` takes no token and answers in the shape of a login with an ordinary full `api_tokens` row named after the phone. `GET /api/auth/pairing/{id}` is the dashboard asking what became of its code, every two seconds while the panel is open.
- **Redeeming is one `UPDATE … RETURNING`**, so two phones cannot both get a token from one code. A code of an account that went inactive is refused with a rollback, which leaves the row as it was.
- **What cancels a waiting code:** a newer code of the same athlete (`create` deletes their earlier rows, and everyone's expired ones, which is all the tidying the table gets), a password change or reset (dashboard and `app.cli set-password`), deactivation. If another place ever changes a password or shuts an account, it needs `pairing.forget` too, and `invites.forget` next to it (invitation links, below).
- **Coach tokens are closed out by default**, not by a check here: the routes are not in `COACH_ROUTES`. It matters more than for most routes, since a coach token that could make a code could trade it for a full token; `test_pairing.py` has a test saying so. `redeem` had to be added to `PUBLIC` in `test_token_scope.py`.
- **The address is the dashboard's business, not the server's.** The panel fills in `window.location.origin` and lets the athlete change it; `checkPhoneAddress` refuses `localhost` and friends. `PUBLIC_URL` is deliberately not used: on a Tailscale add-on install it is the coach's public address, which is not where the app should go.
- **The link names the account, and the app holds the server to it.** The app asks "Account … Server …, connect?" before it sends anything, because on a server with several athletes the address alone does not say whose code it is, and a phone in the wrong account uploads its owner's health data there. A link can claim any name, so after redeeming the app compares the answer's username with the link's and drops the session when they differ (`pairingAccountMismatch`). The token made by that redeem is left behind in the account whose owner made the code.
- **A failed redeem writes an auth event** (`pairing_failed`), at most one per address every ten minutes (`_record_pairing_failed` in `routes/auth.py`, in-process like the `token_rejected` throttle; `conftest.py` clears it between tests). Ten a minute would push everything else off the admin's feed. A success is a `login_success` with `detail.method = "pairing"`, which the System feed words differently. The rate-limit event (`login_rate_limited`, one name for every limit) now carries `detail.path`, and the feed names the limit from it.
- **The redeem request declares no limits on `code`**, and `pairing.redeem` checks its shape instead (`_CODE_SHAPE`). FastAPI's 422 quotes the offending value back, and a value that cannot be encoded (half a surrogate pair) failed while that answer was written, as a 500. **That 500 is closed for every route by `app/request_errors.py`**, one handler for request validation errors registered in `main.py`: FastAPI's own answer first, so an ordinary 422 is byte for byte what it was, and when that cannot be written, the same answer with the unwritable input replaced (U+FFFD for half a pair). `NaN` and `Infinity` in a body, and a body that is not UTF-8 and not sent as JSON, failed the same way and are covered too (`backend/tests/test_request_errors.py`). The shape check stays, since it keeps a code out of a 422 altogether. **Text that passes validation and cannot be looked up or stored is a 422 too, on every route (since 0.1.56):** `unstorable` and `unencodable` in the same file answer the failed statement, by Postgres' error code, so an ordinary request pays nothing. A route that drops such characters itself goes on doing so (`deviceName` here); one that catches `DataError` or `UnicodeEncodeError` steps round them.
- **The dashboard's request for a code belongs to the card that opens the dialog, not to the dialog** (`PhoneAppCard` in `components/ConnectCards.tsx`, which Settings and the Welcome page both show; it was in `Settings` itself until invitations), and starts on the click that opens it. Started from an effect inside the dialog it worked in a build and hung on "Making a code…" under `npm run dev`: StrictMode's second mount detaches the first mount's mutation observer, and a guard against asking twice then leaves nobody listening.
- **The link is on the app's site, not on the app's URL scheme** (it was `loopbacktraining://connect?…` for a day, never released). It carries a live code, and iOS hands a scheme to any app that claims it; a link on a domain goes only to the app the domain vouches for. The values sit after the `#` so that when the link opens the site's page (no app installed), the site is sent neither the server's address nor the code. The panel's "Open in Loopback" link has `rel="noreferrer"` for the same reason: without it the site would be told the dashboard's address. Neither the server nor the app ever contacts the site. A fork of the app under another bundle id has to change the host in three places: `APP_LINK` here, `PairingLink.swift` and its entitlements, and serve its own association file.
- **Known gap:** if the phone's request is answered but the answer never arrives, the token exists and the phone does not have it. The dashboard says "connected", the phone says it failed, and the stray token sits under Devices & tokens until revoked.
- Checked on 2026-11-28 against a local server and the simulator, in two rounds. **With the link still on the app's URL scheme:** the panel's QR code decoded (with Apple's Vision, which is what the app scans with) to the right link; opening that link in the app signed it in and the panel said which phone connected; a used code, an address with nothing behind it, an address that is not a Loopback server and a link naming another account than the code's were each refused with their own message, the non-Loopback one before the code was sent anywhere. The panel was also run under `npm run dev`. **After the move to the site link:** the panel's QR code decodes to the `https://loopback.ardenlab.dev/connect/#…` form and the app's parser, compiled from its source, reads that decoded link; the site served the way Cloudflare serves it gives the association file as JSON and a `/connect/` page that sends and shows nothing from the link. With the site deployed that evening (Apple's servers had the association file within minutes), the link was opened in the simulator: iOS started the app with it, with no stop in Safari, the app asked for the account and server, and the dashboard's own code signed it in; the same link with the app already signed in only said so. **Not checked: the camera** (the simulator has none, so the scanner has only been compiled), and a build for a real phone with the associated-domains entitlement.

**Deleting an account (since 0.1.36, 2026-11-30):** `DELETE /api/admin/users/{id}` in `routes/admin.py`, the **Delete** action on a deactivated row in `screens/Users.tsx`. Before this an account could only be deactivated, and a deactivated account keeps its username for good. Things worth not re-deriving:
- **The route deletes one row and the database does the rest.** Every table with an athlete's data points at `users` with `ON DELETE CASCADE`; `auth_events` keeps its rows with `SET NULL` and the name as text. `test_user_delete.py` has two tests on the schema itself: no foreign key anywhere may be without a delete rule, and no table may have a `user_id` column that is not a foreign key to `users`. A new table that fails either would make the delete fail or leave rows nobody owns. The tests build the schema from the models; the migrations were checked once by hand on a database made with `alembic upgrade head` (27 links, 22 cascade, 5 set null).
- **Only a deactivated account** (409 otherwise). Deactivating is the step that can be taken back, and it has already removed the tokens, so no phone is uploading while the rows go. An admin's own account is refused by its own check (400), which matters only for the message: an admin who is signed in is never deactivated.
- **The event carries what the feed needs, because the account is gone:** `user_deleted` with the username as text, `detail.role` and `detail.workouts`, and no `user_id`.
- **`workoutCount` on the admin's user list** exists for the confirmation dialog, which says how many workouts go. A number, never content, like `lastWorkoutSyncAt` beside it.
- **Deleting an admin takes their waiting invitations along** (`invites.created_by` cascades), which is what deactivating them had already done through `invites.forget`.
- **`cli.cmd_bootstrap` no longer treats a missing account as a fresh install.** It runs on every start, and with `BOOTSTRAP_ADMIN_PASSWORD` still in `.env` it would have re-created a deleted first admin with that password. It now makes the account only while no admin has a password (`_has_working_admin`, the same question as `_setup_required` in `routes/auth.py`). First-run setup cannot reopen through a delete either: the admin doing the deleting has a password and cannot delete themselves.
- **Backups are not touched.** Dumps made earlier still hold the account; the dialog and the README say so.
- Checked on 2026-11-30 in headless Chromium against a local server on a database built by the migrations: Delete is offered only on deactivated rows and never on the admin's own; an athlete with workouts, an empty account and a second admin were each deleted from the dialog; their rows were gone from every table while the audit trail kept all three names; the System feed worded each one; the same usernames were then created again. **Not checked: on ardencore**, and a phone that is still signed in to an account when it is deactivated and deleted (it should get a 401 and sign out, as for any dead token).

**Invitation links (since 0.1.35, 2026-11-29):** an admin hands out a link instead of choosing a username and password for someone; whoever opens it picks their own. `backend/app/invites.py`, whose docstring has the reasoning; the admin's routes are in `routes/admin.py` (`GET`/`POST /api/admin/invites`, `DELETE /api/admin/invites/{id}`), the two that take no token at the end of `routes/auth.py` (`POST /api/auth/invite/check`, `POST /api/auth/invite/accept`). In the dashboard: `components/InviteModal.tsx` (Users → Invite someone), `screens/Join.tsx` (`/join`, the page behind the link, no session needed), `screens/Welcome.tsx` (`/welcome`, where a new account lands), the link built in `lib/invite.ts`. No change in the app. Things worth not re-deriving:
- **The link is `<dashboard address>/join#code=<code>`**, a page of the dashboard itself. The code sits after the `#` and the page hands it over in the body of a POST, so it is in no access log and no referrer. That is also why "is this code good?" is `POST …/check` and not a GET.
- **A row in `invites` is an invitation nobody has used yet.** 32 random bytes stored as a SHA-256 hash, good once and for seven days (`INVITE_TTL`). Nothing exists for the person until they accept. A used invitation leaves no row: what happened is `user_created` in the audit trail, with `detail.method = "invite"` and the inviting admin as actor. The rows that ran out are deleted when the next invitation is made, never by the list (`GET /api/admin/invites` only reads, which the read-only rule about GETs depends on).
- **Accepting is one `DELETE … RETURNING`**, so two people with the same link cannot both get an account. When the account then cannot be made (username taken, password too short) the rollback puts the invitation back, and `test_invites.py` checks it is still good.
- **What cancels a waiting invitation:** the admin withdrawing it, seven days, and the admin who made it having their password changed or reset (dashboard and `app.cli set-password`) or being deactivated: `invites.forget` sits next to every `pairing.forget`, for the same reason. `find` and `accept` also check that the maker is still an active admin, for the case where that changed some other way.
- **An invitation only ever makes a `user`.** Another admin is made by hand (the old form, now "Create by hand" on the Users screen). What a leaked link is worth is one empty ordinary account that every admin sees appear.
- **Never a 401** from the two open routes: 404 for a code that is not good (one answer for used, withdrawn, expired, unknown), 409 for a taken username, 400 for a username or password that cannot be used. The person opening a link may be signed in as someone else in that browser, and the dashboard reads a 401 as "signed out". The page sends both requests with `auth: false` as well.
- **The two open requests declare no limits on their fields**, and `invites.py` checks what was typed, for the reason given for the pairing code: FastAPI's 422 quotes the value back and failed as a 500 on text that cannot be encoded (closed since for every route, see the pairing note above). A password that cannot be encoded would fail the same way inside argon2, so it is refused in words first.
- **Usernames picked there are plain** (`[a-z0-9._-]{1,32}`), narrower than what an admin may type by hand. The person types it again on a phone to sign in, where an accented letter can arrive in two encodings and then not match; login does not normalize. `lib/invite.ts` mirrors the rule and suggests a name from what the admin wrote ("Zoë Åkesson" gives `zoe`).
- **The address is the dashboard's business**, as for pairing: the dialog fills in `window.location.origin` and lets the admin change it, and refuses `localhost` for the link to send. "Open the link in this browser" always uses the address the dashboard is open at, `localhost` included: that is the solo user making their own athlete account, since an admin has no training screens.
- **Accepting in a browser that is signed in signs the earlier session out on the server** (`logout()`, then `adoptSession`), so the admin who opens their own invitation leaves no token behind that no browser holds. The page says so before they submit.
- **On the Tailscale add-on the link only works on the tailnet entrance.** `/join` and `/api/auth/invite/*` are not in `serve.json`, on purpose: a page that takes a password stays private. So a household member has to be on the tailnet before the link opens, which is a bigger step for them than the password ever was.
- **A refused code writes `invite_failed`**, at most one per address every ten minutes, counted apart from `pairing_failed` (`_record_refused_code` in `routes/auth.py`; `conftest.py` clears both). It is usually someone opening the link they already used, which is the one address they were sent: the page then offers "Sign in" (or the dashboard, when they are signed in), and the System feed shows it as a caution, not an alarm.
- **`PhoneAppCard` and `CoachCard` (`components/ConnectCards.tsx`) are what Settings and the Welcome page both show**, so the Welcome page offers nothing that could drift from Settings. `ConnectCoachModal` and `CopyButton` moved out of `Settings.tsx` into `components/` for that. The empty Overview and Workouts screens link to `/welcome`.
- **`/join` grows with its form and scrolls** (`.join-wrap` in `login.css`). The sign-in screen is exactly one screen high and cuts off what does not fit, which a four-field form on a small phone would not survive.
- **No email.** Decided on 2026-11-29 to leave it for later: the server has no mail settings and `users` has no address column, and a home server cannot deliver mail without someone's relay. The link is the admin's to pass on.
- Checked on 2026-11-29 in Chrome against a local stack built from the branch: an invitation made on the Users screen, its QR code and link shown for a network address and withheld for `127.0.0.1`; the link opened in the admin's own browser, a taken username refused with the invitation still good, then the account made and landed on `/welcome` as the new athlete with the admin's session revoked; the same link opened again said it cannot be used and left the session alone; an invitation withdrawn from the list; the System feed's wording for all of it. **Not checked: on a phone** (the window could not be narrowed, so `/join` at phone width was only checked by making the form taller than the screen), the share sheet, and anything behind Tailscale.

**Export (`GET /api/me/export`, since 0.1.56)** - `backend/app/data_export.py`, whose docstring has the reasoning; route in `routes/export.py`, card in `components/DataExportCard.tsx`, receiving in `lib/download.ts`. Things worth not re-deriving:
- **A new table goes into `TABLES` or `LEFT_OUT`**, which `test_data_export.py` enforces. Columns follow the models by themselves, and one whose name reads like a secret fails a test.
- **The route gives its connection and its turn back before the first byte** (`done_with` in `database.py`). FastAPI closes a session dependency only after the answer was sent, so any streaming route would otherwise hold both for the whole download. The export is therefore not one snapshot.
- The samples are copied as text (`data::text`) and only the route is parsed; compression level 1 is on purpose, packing is most of the time.
- The limit is per account and shared by both spellings of the path (`shared_limit`; `limit` counts each path apart).
- A read-only account is refused in the route itself, since the general check lets every GET through.

**Demo stack:** `docker compose -f docker-compose.demo.yml up -d && python3 scripts/seed_demo.py` boots a fully isolated demo instance on **:8011** (own compose project `training-api-demo`, own volume, hardcoded throwaway creds: `admin`/`demo-admin`, athlete `sofia`/`sofia-demo`) and seeds ~16 weeks of synthetic training through the public API (stdlib-only seeder, deterministic per `--seed`, anchored to today). The README screenshots are captures of exactly this seed. Reset: `docker compose -f docker-compose.demo.yml down -v`. The seeder creates the run plan *last* on purpose — plan-note context resolves to the most recently created active plan. `--skip-workouts` seeds everything except workout rows (queue completions and all other state stay) — for the combined simulator demo where the iOS app's DEBUG HealthKit seeder (`DebugWorkoutSeeder.swift` in the app repo) uploads the same story and workout ids match end-to-end; this script is the canonical spec for that seeder.

**Configuration (since Phase 6, 2026-07-18):** a containerized install is configured entirely from the repo-root `.env` (template `.env.example`) — compose derives `DATABASE_URL` from the same `POSTGRES_*` variables the db service uses and passes `BOOTSTRAP_ADMIN_USERNAME`/`BOOTSTRAP_ADMIN_PASSWORD` through only when set. `backend/config/.env` is optional (compose `env_file` is `required: false`): it's for running the backend outside Docker, and on upgraded pre-auth installs it may still hold the legacy `API_KEY` (now optional in `Settings`; when present the seed migration registers it as an admin-owned token). First boot with no admin password logs a loud warning with the fix.

## Database

Models live in `backend/app/models/`. Key tables:
- **Workout** - recorded workouts with splits, heart rate, JSONB metadata. Aggregates *all* HealthKit workouts by source — running (Apple), Strava rides, Bend flexibility, Garmin, and **Hevy strength** (source `com.hevyapp.hevy`, activity `traditionalStrength`). There is **no Hevy API integration**; strength sessions arrive via HealthKit sync like everything else, and which app an athlete logs strength in is a setting of theirs (see "Strength app" below). **`Workout.data` is deferred on the model**: it holds a run's route and every sample series (about 600 kB for a GPS run), and a query for workout rows does not fetch it. Reading the attribute still works and fetches it for that one row, so a loop over workouts that reads `.data` is a query per row: a query that needs it asks with `undefer(Workout.data)`, as the detail, splits and heart-rate routes do (`_WITH_SAMPLES` in `routes/workouts.py`). Before this the phone's list of 200 workouts on launch pulled 87 MB from the database. **`HKWeatherHumidity` in the metadata is stored as the phone sent it**, for a watch reportedly "5600 %" for 56%: `strip_samples` corrects it for the coach only, and the full answer has to stay as stored, because clients correct it themselves. `backend/tests/test_workout_data_deferred.py` watches the SQL of each request; a new route that returns samples belongs in its second list, any other in its first.
- **Workout recovery heart rate and VO2 max** - four nullable columns on `workout` (`end_heart_rate`, `heart_rate_after_1min`, `heart_rate_after_2min`, `vo2_max`), sent by the app as `endHeartRate`, `heartRateAfter1Min`, `heartRateAfter2Min`, `vo2Max` and overwritten on every upload, like the effort scores. The app sends a workout a second time a while after it ended, because the watch delivers those minutes late. `vo2_max` is a `body` figure: `_for_coach` in `routes/workouts.py` blanks it on coach-scoped reads when `body` is withheld; a new route returning a workout to the coach has to go through it.
- **Setback** - an illness or injury (`/api/setbacks`, camelCase, calendar days as `YYYY-MM-DD`): `kind`, `severity`, `start_date`, `end_date` (NULL = still going on), `body_part`, `note`, plus **SetbackCheckin** rows (one per day: worse/same/better/fine). Routes and the plan-context helpers live in `backend/app/routes/setbacks.py`. Three things worth not re-deriving: (1) it is gated by the **`recovery`** consent domain at the router (403 for a consent-scoped caller), in `GET /api/plan-notes/context` (`setbacks` + `setback_hint`, empty when not shared) and in the MCP's `TOOL_DOMAINS`, so the setback tools must not be named in `instructions.py` (`mcp/tests/test_setbacks.py` asserts it); (2) one open illness at a time and one open injury per body part, enforced in the route with a 409 that names the existing id, because both the app's missed-run sheet and the coach's `log_setback` would otherwise open duplicates; (3) `workout_feedback.reason` has a **database check constraint** that the models did not mirror until this feature, so the test schema accepted "sick" while the real database answered 500. The constraint is now on the model too; a new reason needs the model, the schema `Literal` and a migration. Open setbacks also carry a **`recovery`** read (`backend/app/setback_recovery.py`, pure and unit-tested; thresholds and their reasons are in its docstring): metrics against the athlete's own 28-day pre-setback median for illnesses, the daily status for both kinds. It only ever suggests; nothing closes a setback but the athlete. **A deleted setback that had moved a plan stays as a row of kind `removed`** (since 0.1.56; `REMOVED` in `models/setback.py`), holding only the move: a query that lists setbacks leaves it out, and `_lost_from` in `plan_return_service.py` reads it on purpose, so logging the same days again does not move the plan twice.
- **Going on with the plan after a setback** (since 0.1.54, 2026-12-22) - `GET`/`POST /api/setbacks/{id}/plan-return`: rules and arithmetic in `backend/app/plan_return.py` (pure), the database side in `plan_return_service.py`, the choice and what it did in `setback.plan_return` (JSONB). Whole weeks go into the plan before the week that comes again, so `start_date` and the numbers of the weeks already run never change. Worth not re-deriving: (1) the plan moves once per setback, because the arithmetic starts from the setback's first day and a second pass would count the lost weeks twice; (2) a lost session keeps its row as `skipped` and is planned again as a new one, so the plan's history stays true; (3) a session already on the watch gets an `edit` action beside its new date, built on an edit the phone has not picked up yet when there is one; (4) with a race ahead nothing moves and `setback_hint` hands the rework to the coach; (5) a strength plan is never moved; (6) a plan can be moved again for a *later* setback, and then the week that comes again is never one before the last `resumesOn` (`goes_on` in `plan_return.shifts`): the weeks up to it were left empty and their sessions are already planned again. A relapse that is over before that day gets no options; (7) a repeated session is a new row, so what hangs on the old one by its id has to be copied: the planned shoe and the fuelling plan are. The coach's tools for it are gated by `recovery` like the other setback tools.
- **Shoe** - pairs of running shoes (`/api/shoes`, camelCase, meters). Mileage is never stored: `start_distance` + the `total_distance` of workouts whose `shoe_id` points at the pair. One default per user (partial unique index); a **new** run is assigned to it in `create_workout`, only when the run started after the pair was created (earlier distance is what `start_distance` is for, and a reinstall re-uploads old runs). The upsert branch leaves `shoe_id` alone, so a re-upload can't undo a pair the athlete picked or took off; the one exception is a planned pair arriving with a later upload (next entry). The coach's tools are in `mcp/training_mcp/tools/shoes.py` (`get_shoes`, `add_shoe`, `update_shoe`, `assign_shoe`, `plan_shoe`); no consent domain, shoes are part of training.
- **Planned shoe** (since 0.1.45, 2026-12-14; app issue #100) - `workout_queue.planned_shoe_id`: the pair picked for a session ahead of the run, the way a fuelling plan is put on a session. `PUT /api/workouts/queue/{id}/shoe` (`{"shoeId": …}`, the field of `PUT /api/workouts/{id}/shoe`; `null` takes it off) and `GET` on the same path, both answering camelCase `{sessionId, plannedShoeId}`. Things worth not re-deriving: (1) **the two routes are on `workout_queue_router` in `routes/queue.py`, not on fuel's `session_router`** although the paths sit side by side: that router refuses a coach who is not shared `nutrition`, and shoes follow the shoe routes, which nothing gates. (2) **A column, not a key in `workout_data`**: an acked edit and `PATCH /api/queue/{id}` replace the composition as a whole, and the pair has to stay through a move, an edit and a skip, as the fuelling plan (rows of its own) does. `_as_composition` writes `plannedShoeId` from the column over whatever a stored composition says under that key. (3) **Casing follows the payload it rides on**: `planned_shoe_id` on `QueueItemRead` (every `/api/queue` answer and a plan's workouts) and on `queue_item` in a workout's context; `plannedShoeId` on the compositions the phone reads (`/api/workouts/queue`, `/scheduled`) and on the calendar's run entries (null on a strength entry). (4) **When a workout takes it** (`_planned_shoe_id` and `_take_planned_shoe` in `routes/workouts.py`): on its first upload, in place of the default pair; on a later upload or a manual `plan-link` only when the session the workout counts for *changes* and `shoe_confirmed` is false. The phone uploads a run two or three times and the session can come with a later one, after the first upload gave the run the default pair. The workout is then marked `shoe_confirmed` (decided 2026-12-14: a pair chosen ahead needs no "which pair was it?" afterwards), which is also what keeps a pair that came from one session where it is when the link changes again. A pair set or taken off by hand is never touched, and planning a pair on a session whose run is already uploaded changes nothing on that run: its pair is set on the run. (5) Any activity, unlike the default pair (runs only): someone chose this pair for this session. The default's rule about time holds, though: a workout that started before the pair was added does not take it, because that distance is in the pair's `start_distance`. (6) **A retired pair is refused (409), and retiring a pair takes it off every session it was planned on** (`update_shoe`), finished sessions included; bringing the pair back does not plan it again. Deleting a pair clears it through the foreign key (`SET NULL`). The upload still checks `retired_at`, for a row that got there some other way. (7) The coach: `plan_shoe`, the PUT in `COACH_ROUTES`, the GET not (the coach reads `planned_shoe_id` on the queue items and nothing in its client calls the GET). (8) The dashboard does not show or set it. Checked on 2026-12-14 against a local server on a database built by the migrations: the two routes and each refusal with curl, a first upload and a second upload taking the planned pair, retiring the pair, and `plan_shoe` through `/mcp` with a coach token (planned, read back in `list_queued_workouts` and `get_training_calendar`, a retired pair refused, taken off; the GET refused for that token). **Not checked: the phone app's half, and a real assistant deciding to use `plan_shoe`.** Tests: `backend/tests/test_planned_shoe.py`, `mcp/tests/test_shoes.py`.
- **FuelProduct / FuelEntry** - fuelling entered by hand (`backend/app/routes/fuel.py`, camelCase; ml, g, mg, meters). A product is a saved gel or drink. An entry belongs to **exactly one** of a recorded workout (what was taken, `/api/workouts/{id}/fuel`) or a queue item (the plan, `/api/workouts/queue/{id}/fuel`); the check constraint `ck_fuel_entry_one_owner` holds that, and it is in the model as well as the migration because the test schema is built from the models. A workout reads its plan through `plan_workout_id`. Entries copy the product's name and figures (a drink's in proportion to the volume), so product edits never rewrite history. Gated for the coach under the `nutrition` consent domain, like the daily nutrition totals it is otherwise unrelated to.
- **Plan deviation** (since 0.1.38, 2026-12-06) - `workout.plan_deviation`, one nullable JSONB object whose keys are `PlanDeviationRead` (`backend/app/schemas/workout.py`): how a run differed from the session it counts for (`kind` shorter / longer / different, `measure`, `planned`, `actual`) and the athlete's `reason` and `note`. **The phone makes the comparison, not the server**: it compares against the session as the watch ran it, which the server does not always hold (for a session edited under its inner id before 0.1.37, the queue row still has the plan from before the edit; see Session ids below). The app sends it with `PUT /api/workouts/{id}/plan-deviation` (camelCase body, snake_case answer; an upsert, sent after every upload of the run) and withdraws it with `DELETE`. Things worth not re-deriving: (1) a body without `reason` keeps a stored answer, unless the kind changed; (2) it describes the link, so the upload upsert and `plan-link` clear it whenever `plan_workout_id` changes, and the upload otherwise leaves it alone; (3) `reason` is a slug the app chooses, deliberately not a closed list or a check constraint, so a new reason needs no server release; the known ones are listed for the coach in `get_recent_runs` and for the dashboard in `WorkoutDetail.tsx`; (4) it rides on the workout responses, so the coach needs no new route and `COACH_ROUTES` is unchanged; the two write routes are the app's only; (5) it is not gated by a consent domain, like the missed-run check-in whose reasons also include illness and injury. Tests: `backend/tests/test_plan_deviation.py`.
- **Workout analysis** (2026-12-10) - `workout_analysis`, one row per workout, keyed by the workout's id (`WorkoutAnalysis` in `models/workout.py`): what the coach concluded about a run, written to the athlete, as a `summary` (1 to 6000 characters) and an optional `headline` (140). The coach saves it with `save_workout_analysis` at the end of a conversation that went through one run; the dashboard (`CoachTextCard`, shared with the plan review, in `WorkoutDetail.tsx`, a mark on the `Workouts.tsx` list) and the phone app show it on the run, and `get_workout_context` hands it back in a later conversation. `PUT /api/workouts/{id}/analysis` (an upsert; the answer is snake_case `{headline, summary, created_at, updated_at}`) and `DELETE`; it is read as `analysis` in `GET /api/workouts/{id}/context` and has no GET of its own; workout rows carry `has_analysis`. Things worth not re-deriving: (1) it is a table of its own and not columns on `workout`, so the upload upsert in `create_workout` cannot touch it, lists never load the text, and saving one leaves the workout's `updated_at` alone; it goes with the workout and with the account by `ON DELETE CASCADE`; (2) `has_analysis` is a `column_property` on `Workout` (an `EXISTS`), so every route that returns a workout row has it without doing anything. It is read when the row is loaded: a route that saves an analysis and then returns the workout would have to refresh the row first; (3) the coach writes and replaces, the athlete removes: the PUT is in `COACH_ROUTES`, the DELETE is not; (4) the same text saved again changes nothing, `updated_at` included, so an assistant repeating a tool call does not make the run read as rewritten. The save is one `INSERT … ON CONFLICT` for that, which also lets two saves arriving together both succeed. The clients say "updated" only when the two stamps differ; (5) the text is plain text or light Markdown (paragraphs, `**bold**`, `*italic*`, `- ` bullets) and the server stores it as given. The subset is stated in three places that have to agree: the tool's description, `frontend/src/lib/lightMarkdown.ts`, and the app's renderer. Each client shows anything else as written; the dashboard builds no HTML from the text and uses no Markdown library; (6) no consent domain: it is the coach's own text about a workout, workouts are always shared, and `GET …/context` is not consent-filtered; (7) a NUL and half a surrogate pair are dropped from the text (`_storable` in `schemas/workout.py`): Postgres holds neither and the save would be a 500; (8) most of the feature is the description of `save_workout_analysis`: when to call it without being asked, to write to the athlete in the second person, and that saving replaces. `mcp/tests/test_workout_analysis.py` checks those sentences are still there. Checked on 2026-12-10 against a local server on a database built by the migrations: an analysis saved and replaced through `/mcp` with a coach token, read back by `get_workout_context`, shown and removed in the dashboard in headless Chromium, and a coach token refused the DELETE. **Not checked: a real assistant deciding to call the tool on its own** (the description is untested against Claude or ChatGPT), and the phone app's half. Tests: `backend/tests/test_workout_analysis.py`.
- **Climbing** (since 0.1.58; `backend/app/elevation.py`, whose docstring has the reasoning): two sources, never mixed. The watch's own total (`HKElevationAscended`, text with a unit, absent on many workouts) is `data.watchElevationGainM` in the compact view and the figure on the workout page (`frontend/src/lib/elevation.ts` reads the same text). The route's, per split and in total, leaves out moves under 2 m and can be far too low on rolling ground. `elevationGain` and `elevationLoss` in the stored splits are the phone's sum of every change: `/splits` and `strip_samples` replace them on read, the full answer and the export have them as sent, so do not show those.
- **Best efforts** (since 0.1.43, 2026-12-11) - the athlete's fastest 1 km, 5 km, 10 km, half marathon and marathon, worked out on request from `Workout.data["splits"]`. No table, no column, nothing stored. `backend/app/best_efforts.py` is the arithmetic (pure, its docstring has the reasoning), `GET /api/workouts/best-efforts` in `routes/workouts.py` reads the runs and picks the best (snake_case; `all_time` over every run, `recent` over `days`, default 90, or `start_after`/`start_before`; `activity_type` defaults to running). The coach's tool is `get_best_efforts` (`mcp/training_mcp/tools/workouts.py`, `training` data, one line in `COACH_ROUTES`), the dashboard's card is `components/BestEfforts.tsx` on the Workouts screen. Things worth not re-deriving: (1) **the splits come from the phone** (`WorkoutExtractor.swift` in the app): cut from the GPS route each time it passes a kilometre, so a full split is a few metres over 1000, the last one is whatever is left, and a run without a route has none. The server cannot make splits for a run that has none. (2) **Time is the clock between a split's `startDate` and `endDate`, not its `duration`.** `duration` leaves paused time out while the route goes on during a pause, so a kilometre with a pause in it can look far faster than it was. Splits without usable dates fall back on `duration` for the whole run. (3) **Split distances are scaled to add up to `total_distance`**, the watch's figure that every other screen shows; the route's sum differs from it by about a percent either way, and without the scaling a run recorded as just over 10 km can hold no 10 km. Stretching is capped at 2% (`_MAX_STRETCH`) so a route with a gap does not flatter the rest. (4) A stretch starts or ends on a split boundary and the part of a split is taken at that split's average pace: exact for whole kilometres, slightly slow for an effort shorter than its splits. Say so wherever the numbers are shown. (5) A split faster than 2:00/km on foot is a GPS fault and breaks the run in two; it never joins a stretch. (6) **Cost.** Postgres has to unpack a run's whole blob to hand over one key of it. Measured on a laptop with 1,500 runs of about 1.2 MB each: reading `data->'splits'` for all of them took 1.3 s (11 s when the database had none of it cached and read it from disk), the arithmetic 0.07 s, and the columns alone 5 ms. So the route keeps each run's efforts in memory (`RunEffortsMemo`, keyed by workout id and `updated_at`, 5,000 runs at most) and reads only the runs it has not seen or that changed: about 20 ms a call after the first. The memo is per process and lost on restart, which is why this still counts as nothing stored; a second worker process would keep its own. The route selects columns, never the `Workout` entity, so it does not depend on whether `data` is deferred. (7) `new_best` means the recent best is faster than every effort from **before** the window, and is false when there is nothing from before (a first effort is not a record). (8) The card is not rendered for an account without runs (the screen has its own empty state), and says what it needs when there are runs but no efforts. (9) The backend's virtualenv holds a built copy of `training_mcp`, so a local server does not see a new coach tool until `uv pip install --python .venv/bin/python --no-deps --reinstall ../mcp` (in `backend/`); the tests read the checkout and pass either way. Not checked: timing on a small home server, and real account data through the endpoint. Tests: `backend/tests/test_best_efforts.py`, `mcp/tests/test_best_efforts.py`.
- **Session ids** (fixed in 0.1.37, 2026-12-05) - a session's id is its queue item's. `workout_data` carries a second id inside (the coach's `create_workout` generates one), the app never sees it (`_as_composition` overwrites it), but the coach reads both in `list_queued_workouts`, and an action sent under the inner one used to put a second copy of the session on the watch under an id no queue item has. Two helpers keep that from mattering: `queue_item_for_session_id` (`routes/queue.py`) finds a queue item by its own id or, failing that, by an inner id exactly one of the athlete's items carries; uploads (`_session_id` in `routes/workouts.py`), action acks and, since 0.1.56, check-ins go through it. `_id_on_watch` (`routes/actions.py`) settles which id an action is addressed to, by what `workout_inventory` last reported, and an edit's composition always gets that id. Do not "tidy" the inner ids of old rows: for a session edited before the fix, the inner id is the one the watch has it under and the only way its run finds it. Tests: `backend/tests/test_session_inner_id.py`.
- **Plan link (manual)** - `PUT /api/workouts/{id}/plan-link` (`planWorkoutId`, camelCase body; returns the snake_case context) lets the athlete count any workout for any queue item, or unlink one. It sets `workout.plan_link_manual`, and from then on the upsert in `create_workout` no longer writes `plan_workout_id`: the app re-uploads workouts carrying only its own automatic match (same activity, ±6h, exactly one candidate), which would otherwise erase the link or restore one the athlete removed. Linking sets the queue item to `completed` with `completed_at` = the workout's end, and unlinks any other workout from that item (flagged manual too, so its re-upload can't come back). A session left without a workout, also because the workout was deleted (since 0.1.56), reopens as `synced`, or `skipped` if it was skipped before (see Queue state). No matching rules on purpose: another day, another activity and a skipped session are all linkable. `GET /api/workouts/inventory` ORs the queue item's `completed` into `complete`, because the device never marks such a session complete and the coach's `get_missed_workouts` reads the inventory.
- **WorkoutQueue** - structured workouts queued for Apple Watch sync (status: pending/fetched/synced/completed/skipped). Posting missed-workout feedback with `action: "skip"` retires the queue item to `skipped` (feedback `workoutId` is the queue item's id, or its inner one): the watch endpoints stop serving it and it no longer counts as a schedule collision. One-way; never downgrades `completed`. `scheduled_date` is a first-class indexed column (kept in sync with `workout_data.scheduledDate`, which the iOS app still reads) so the schedule is queryable and can be conflict-checked. ⚠️ **`synced` is per account, not per device:** once any install confirms an item, `GET /api/workouts/queue` never offers it again, so a reinstall or a new phone restores its watch from `GET /api/workouts/queue/scheduled?from=` (fetched/synced items due from `from` on) by diffing against its WorkoutKit schedule (0.1.14). Anything that should stay off the watch must therefore leave those statuses (skip → `skipped`, acked coach delete → `skipped`); an item left `synced` comes back. Feedback `action: "move"` re-dates the item (column + `workout_data.scheduledDate`) so the restore puts it on the new day.
- **Queue state** (since 0.1.56) - both sync confirmations go through `_confirm_on_watch` (`routes/queue.py`), which never takes a session out of completed or skipped. A date is always written with `dated_composition`, so the column and the composition's own `scheduledDate` stay on the same instant. A change to or from completed goes through `set_status` (`app/was_skipped.py`) and a new composition through `set_composition`, which keep the `skippedBefore` marker: without it a session the coach took off the watch comes back when the workout that counted for it goes. Batches stamp `created_at` a microsecond apart, because `func.now()` is one instant for the whole transaction and the phone applies edits in that order. `_schedule_check` never fails a create: the rows are committed by then. Tests: `backend/tests/test_queue_session_state.py`.
- **A session's date on the phone** (since 0.1.56) - the app decodes `scheduledDate` with `.iso8601` (whole seconds, `Z` or `±hh:mm`), and one date it cannot read fails the whole list. `backend/app/session_dates.py` has the rules: a time without an offset is the athlete's own when it comes in, and `_as_composition`, `QueueItemRead` and `_readable_edit` repair on the way out what was stored before. A new route that hands the phone a composition goes through one of them; on the coach's side `IsoDateTime` (`mcp/training_mcp/schemas.py`) refuses such a date, and a new tool that writes one uses it. `warning` on a new action says that neither the queue nor the watch inventory knows its workout; it is no refusal, because the inventory can be behind. An acknowledged edit is not written to a session that was surely run before the edit was queued (`_ran_before` in `routes/actions.py`); `completed` alone would not say which version was run. Tests: `backend/tests/test_phone_can_read_the_queue.py`.
- **Step results** (since 0.1.56) - `GET /api/workouts/{id}/steps` (snake_case) joins the watch's step records (`data.activities`, keyed by `WOIntervalStepKeyPath`) to the queue item's composition. Pure in `backend/app/step_results.py`, whose docstring has the reasoning; route in `routes/steps.py`; the coach reads it in `get_workout_activities`, the dashboard shows `components/StepResults.tsx`. Worth not re-deriving: (1) the key is `part.repeat.step` from 0, and **the warmup is part 0**; a warmup or cooldown the session lacks takes no number. (2) Distance alerts cut long steps on the watch and the server is not told, so each choice the app offers is laid out and held against the records; a new choice in the app's `DistanceAlert.swift` needs a line in `_ALERTS`. (3) Records that do not fit are `matched: false` with a reason, never a best guess. (4) **Code that replaces `workout_data` with other steps goes through `with_edit_noted`**, and a copy for a new session through `without_history`: the composition holds `stepsHistory`, the versions before this one with the moments between which the watch can have changed over, and a run is only joined when no other version was possible at its start. The time of the acknowledgement alone would not do, because it can come after the run. The key never leaves the server (`StoredComposition` in `schemas/queue.py`). (5) It judges steps, never the run: that is `plan_deviation`, the phone's. (6) Heart rate is not judged under five minutes, and paces are judged in the athlete's units, as shown. Tests: `backend/tests/test_step_results.py`, `mcp/tests/test_workout_steps.py`, `frontend/tests/workoutSteps.test.ts`.
- **Plan** - training plans with JSONB metadata (goals, guardrails, phases). Metadata may also hold a **`schedule`** — a recurring weekly cadence `{startDate, weeks, days: {mon: {title, routineId}, ...}, time, timezone}`. Used for strength cycles: each weekday slot can reference a **routine in the athlete's strength app** (opaque `routineId` + title; the coach looks these up through that app's own connector and passes them in — this API never resolves them). Strength slots are plan markers only; they are **not** pushed to the Apple Watch. Completed strength sessions auto-match to schedule dates via the `traditionalStrength` workouts the strength app writes to Health. The schedule can also carry **individual dated `sessions`** (`[{date, title, routineId}]`) next to or instead of the weekly pattern, for an athlete without fixed gym days, and **`skipDates`** that take single occurrences out of the pattern. ⚠️ `startDate`, `weeks` and `days` are always stored, derived from the sessions when there is no pattern (`normalize_schedule`): iOS builds up to 1.0 (15) decode all three as required and drop the whole plan without them.
- **Plan week numbers** (convention settled 2026-12-10) - `metadata.phases[].weeks` (a list) and `metadata.goals[].by_week` name a plan's weeks by number. **They are 1-based, and week 1 is the seven days that begin on `start_date`** (not the calendar week: a plan that starts on a Thursday has weeks from Thursday to Wednesday). The server reads none of these numbers and checks none of them; the coach writes them and the app and the dashboard read them, so the convention lives in the text the coach reads: in full in `create_plan`, in short in `update_plan`, `get_plan`, the instructions and playbook §10 (`mcp/tests/test_plan_week_numbering.py` holds them to it, examples included). Things worth not re-deriving: (1) **plans that count from 0 exist** and are not migrated: where the coach did that, week 0 was a short first week ahead of the first full one. A reader has to take both, by the app's rule (`TrainingPlanMetadata.zeroBased`): a plan with a week 0 in its phases counts from 0, any other from 1. The coach is told to keep the numbering such a plan has. (2) **These are not the validator's weeks.** `week` on a warning and `week_start` on a week summary are the Monday of a calendar week, whatever day the plan started. (3) The dashboard reads the numbers in `frontend/src/lib/planWeeks.ts` (since 0.1.56), by the app's rule, and shows them counted from 1 (a `by_week` too). Only a plan whose phases name no weeks at all has its days divided evenly over its phases.
- **PlanNote** - cross-conversation continuity notes (decisions, preferences, life context). LLM reads via `get_plan_context`, writes via `append_plan_note`. `GET /api/plan-notes/context` carries the notes of the last 60 days and, since 0.1.56, on top of its `limit` up to ten older ones whose `expires_at` is still ahead (a trip mentioned months before it), those that run out first; they do not count for `last_note_age_days`.
- **DailyHealthMetrics** - daily HealthKit data (sleep, HR, HRV, weight, VO2Max, etc.)
- **DailyNutrition** - daily dietary totals from HealthKit (energy, carbs, protein, fat, saturated fat, fiber, sugar, sodium, potassium, cholesterol, water, caffeine + an open `micros` JSONB for the long tail). Kept out of `daily_health_metrics` on purpose: written by food-logging apps rather than the watch, sparse by nature (**an absent row means "not tracked", never "ate nothing"**), and keeping it separate keeps the health-metrics payload lean. `partial: true` marks a day synced while still in progress — excluded from every average until a later sync completes it. `entry_count`/`sources` record logging adherence and which app wrote the day.
- **WorkoutAction** - edit/delete actions for on-device workouts
- **WorkoutFeedback** - missed workout feedback
- **WorkoutInventory** - current on-device workout snapshot

### Plan completion
- Plan reads (list/get) carry computed `progress` (queue-derived run counts, plus scheduled strength sessions for plans with a recurring schedule — completed via the same date-matching to synced `traditionalStrength` workouts the calendar uses, past-unmatched counted as skipped; the `runs_*` wire names are historical) and `finishable` — an active, started plan whose window has passed or whose sessions are all retired (≥1 actually completed) with no end date still ahead. Nothing flips status automatically: the dashboard shows a celebration banner/modal (Overview, Plans, PlanDetail) for finishable plans and the user confirms.
- `POST /api/plans/{id}/complete` (400 if not active) — sets status `completed`, stamps `metadata.completion` `{completed_on, rating?, feedback?}`, stores feedback/rating as a **kind:"feedback" PlanNote** (the coach LLM sees it via `get_plan_context`), and returns `next_plan` — another already-active same-activity plan, or null, which the UI turns into a "chat with your coach to shape the next block" nudge.

### Plan start (2026-12-17)
- Starting is automatic, completing is not. `backend/app/plan_start.py` (its docstring has the reasoning) makes an "upcoming" plan active on its start date in the athlete's zone, once no other plan of its activity is active and still running; an active plan whose end date has passed does not hold it back (it is finishable, and the app already expects its successor active beside it). Of two due blocks of one activity the earlier starts.
- It runs after `POST /api/plans`, `PATCH /api/plans/{id}` and `POST /api/plans/{id}/complete` (so `next_plan` comes back already active), and once an hour for every athlete from a lifespan task (`start_plans_hourly`, first pass a minute after start-up). **Never on a GET**, for the read-only accounts' sake.
- Setting "upcoming" on a block whose date has come does not hold it back; moving its start date does (`update_plan` takes `start_date` for that). Before this, a block stayed "upcoming" until the coach was asked to start it, and nothing asked: the app had no active plan to match runs to, its plan-complete screen called the block "Already underway", and the dashboard listed it under Past.

### Plan races (0.1.51, 2026-12-21)
- **A race is a goal of `metadata.goals`**: `{"type": "race", "name", "race_date": "YYYY-MM-DD", "priority": "A"|"B", …}`, "A" the race the plan builds to, "B" one on the way. `backend/app/plan_races.py` (pure, its docstring has the reasoning) is the one reader: race goals, plus the places older plans wrote a date (`goals` as an object with `race_date`, `race_date` next to the goals, `goals.tune_up_races`); with nothing marked A, the plan's last race is the A race. Plan reads carry the computed `races` (`[{name, date, priority}]`, soonest first, past ones too) through `_plan_read`, and the validator's taper check reads the A race (`extract_race_date`).
- **Why a goal and not `goals.race_date`**, which the playbook asked for until this change: that makes `goals` an object, and the app's plan screen, `PlanDetail.tsx` and the plan summary read `goals` only as a list, so a coach that followed it hid every goal of the plan. The validator in turn missed a race written as a goal of the list, as the demo seed writes it. The text the coach reads settles the shape (`create_plan`, `update_plan`, `get_plan`, playbook step 3; `mcp/tests/test_plan_races.py`).
- The dashboard lists the plan's `races` first among its goals, one line each (name, date, A or B race), with the other keys of the race goal of that day after it (`lib/planGoals.ts`, `fmtRace` in `PlanDetail.tsx`); a race goal the server could not read stays an ordinary goal. A plan that wrote its race as `goals` the object shows its races and nothing else of `goals`.
- **What a race aims for (0.1.52, 2026-12-21):** each race on a plan read also carries `distance` (metres), `target_time` (seconds) and `target_pace` (seconds per km), from the race goal's optional `distance` (a name such as "half_marathon", or a number with a unit; a bare number is km, from 1000 up metres), `target_time` ("H:MM:SS"; two parts are M:SS; a leading "sub" or "<" is dropped) and `target_pace` ("M:SS" per km, or per mile with "/mi"); without a pace the server works it out from time and distance, so a client shows one figure in its own units. What can't be read is null, never guessed. The phone app's Race Countdown widget shows them beside the count.
- Tests: `backend/tests/test_plan_races.py`, `mcp/tests/test_plan_races.py`.

### Plan summary and review (2026-12-12)
- `GET /api/plans/{id}/summary` (snake_case, metres and seconds) says how a plan went. Pure and unit-tested in `backend/app/plan_summary.py`, whose docstring holds the reasoning; `_summary` in `routes/plans.py` only reads rows. Nothing is stored, so there is no migration for the figures and every old plan has a summary. The phone app shows it on a finished plan; the coach reads it with `get_plan_summary` before writing a review. The dashboard shows it on a closed plan's page (since 0.1.56; `components/PlanSummary.tsx`, the goal rules in `lib/planSummary.ts`). `measured.week` of a goal that was met is the week the target was first reached, `actual` the plan's best: never write them as one fact ("28 km in week 4").
- **A plan's weeks here are seven days from `start_date`**, week 1 first: the numbering of the plan's own phases and goals ("Plan week numbers" above), not the Monday-to-Sunday weeks of training load, the weekly summary and plan validation. For a plan that does not start on a Monday the two give different weekly totals; the tool's description says so.
- **The days counted** run from `start_date` to `end_date`, to `metadata.completion.completed_on` when the plan was wrapped up before its end date, and to today for a plan that has not ended (`in_progress`). A plan closed by its status alone (the coach set it to completed or archived, which leaves no stamp) stops on the day it was last changed (`updated_at`) when that is before its end date: it was over by then, and counted to an end date weeks ahead it would take in the next block's runs (`plan_summary.stopped_on`). Every workout of the plan's activity in those days counts, planned or not (`totals.planned_workouts` and `extra_workouts` tell them apart); a strength plan counts `traditionalStrength` workouts. A workout's day is its own (see "Days and time zones").
- **Goals: three kinds are measured, the rest are returned as written.** `weekly_volume` (a week's distance), `long_run` (the longest single workout) and `frequency` (workouts in a week), when `target` is a number and, for the first two, `unit` is km or miles. A plan is not held to `by_week`. Distances are compared at one decimal in the goal's unit, the precision they are shown at, so no screen says "13.0 of 13, not met". Each goal carries its `position` in `metadata.goals` (from 1; an entry that is not an object keeps its number and is left out), which is how the coach's verdict finds it. Goals are free-form: a list is not guaranteed (`goals` as an object holds none) and plans word a goal under `description`, `detail` or `name`.
- **Consent:** `vo2_max` is `body`; `resting_heart_rate` and `setbacks` are `recovery`. For a consent-scoped caller those keys are absent (a `JSONResponse`, as for the daily metrics), not null, which here means "no reading". The tool is offered to every athlete, so its description says what an absent key means, and `instructions.py` names none of the three (`mcp/tests/test_plan_review.py` asserts it).
- **Plan review** - `plan_review`, one row per plan keyed by the plan's id (`PlanReview` in `models/plan.py`): the coach's look back on a block, written to the athlete, as `summary` (1 to 6000 characters), an optional `headline` (140) and optional `goal_outcomes` (`[{position, outcome: met|partly|missed, note}]`). `PUT /api/plans/{id}/review` (an upsert; the whole review is replaced, outcomes included) and `DELETE`; it is read as `review` in the summary, each outcome is also put on its goal there, and plan reads carry `has_review` (a `column_property`, like `has_analysis`). It mirrors the workout analysis, and the same things hold: a table of its own because the coach rewrites a plan's metadata as a whole (`test_rewriting_the_plans_metadata_keeps_it`); the coach writes and replaces (`PUT` is in `COACH_ROUTES`), the athlete removes (`DELETE` is not); the same review saved again changes nothing, `updated_at` included; one `INSERT … ON CONFLICT`; light Markdown stored as given; no consent domain. One thing is its own: an outcome that names a position the plan has no goal at is refused with a 422 that says how many goals there are, because a verdict on the wrong goal would be shown to the athlete.
- **`review_hint` in `GET /api/plan-notes/context`** (`_review_hint` in `routes/plan_notes.py`) names the plan to look back on: the active or completed non-strength plan without a review whose last day is latest, when that day is between three days ahead and four weeks back. Ahead, because the next block is usually planned in the last days of the current one. Archived and abandoned plans are never named.
- Most of the feature is again the tool text: `save_plan_review` says when to save (after looking back with the athlete, not unasked on a plan they have not talked through), to write to the athlete, and to give an outcome only for goals without a measured figure. `mcp/tests/test_plan_review.py` checks those sentences are still there. **Not checked: a real assistant deciding to offer a review from the hint.** Tests: `backend/tests/test_plan_summary.py`, `backend/tests/test_plan_review.py`.

### Plan validation (deterministic, no AI)
- `backend/app/plan_validation.py` (pure, unit-tested) + `validation_service.py`
  (DB assembly): a "linter" for the athlete's upcoming schedule. Checks the coaching
  playbook's numeric invariants against queued compositions + real workout history:
  weekly ramp vs the 4-week baseline (warn >1.3×, critical >1.5×), volume with no
  history baseline, missing down weeks, long-run share >35%, back-to-back hard days,
  no rest day, frequency jumps, taper shape before the plan's A race (see "Plan races"),
  strength-day collisions (via plan schedules), and the plan's own
  `metadata.guardrails` (`max_sessions_per_week`, `max_weekly_km` — breaches are
  critical). Warn-don't-block throughout.
- Surfaced four ways: `POST /api/queue` gains an additive `validation` key,
  `POST /api/queue/batch` now returns an **envelope** `{items, validation}`
  (shape change — only the MCP consumed the old bare array),
  `POST /api/plans/{id}/validate` returns `{plan_id, warnings, weeks}` with
  per-week summaries (MCP tool: `validate_plan`), and the dashboard's
  **PlanDetail "Schedule check" card** (active plans only; severity-colored
  warnings + per-week rows; snake_case wire, unlike the camelCase schedule
  endpoint). Deliberately **not** in the iOS app — warnings are planning-time
  info; the athlete acts on them via the coach, not the app.
- PlanDetail renders `metadata.guardrails` in **both** LLM-authored shapes:
  legacy array of goal-like entries and the validator-readable dict
  (`{max_weekly_km: 30}`).
- Estimation: time-goal steps convert to km via the step's pace alert, else the
  athlete's median historical speed (`estimated: true` flags assumption-based
  numbers). "Hard" = interval structure (work + rest/recovery × 2+) or a pace alert
  faster than easy — so C25K walk/run sessions classify hard (harmless: they're
  never scheduled on consecutive days).

### Training load
- `GET /api/workouts/load` (snake_case; `weeks` 1 to 53, default 12, or `start_date`/`end_date`; `timezone`; `daily=false` drops the day series). Pure and unit-tested in `backend/app/training_load.py`, whose docstring holds the reasoning; the route in `routes/workouts.py` only reads rows. **Registered before `/{workout_id}`**, like `/summary`, or FastAPI takes "load" for an id. MCP: `get_training_load`. Dashboard: `frontend/src/components/TrainingLoadCard.tsx` on the Overview.
- **Load = effort (1 to 10) × minutes, per workout, summed per local day** (session-RPE, Foster 2001). Effort is `effort_score` (the athlete's rating) when there is one, else `estimated_effort_score` (the watch's). Minutes are `duration`, else the clock time between start and end. Weeks run Monday to Sunday, as in plan validation and the nutrition summary, and do not follow the `week_start` display setting.
- **A workout without a score is left out of `load` and counted** (`unscored_workouts`, `unscored_minutes`, per activity too). ⚠️ That is most of what another app writes to Health: Hevy, Strava and stretching apps send no effort, only what the watch records itself has one. So load is mostly the watch-recorded cardio, and a week of gym work has a small load with a large `unscored_minutes`. Do not fill the gap with a made-up effort or with heart rate: there is no heart-rate column (it would mean reading every `data` blob), and heart rate says little about strength work. Every answer carries `minutes` for all workouts so the gap stays visible.
- **The comparison keeps its two windows apart**: `recent` is the last 7 complete days (today is left out, so a morning's request does not read as a light week), `baseline` the 28 days before those, brought to a week (`load_per_week`). A baseline that contained the last week would pull the ratio towards 1. The baseline is cut at the athlete's first workout and must be at least 21 days, so under 28 days of history the status is `not_enough_history` and there is no ratio; `no_baseline` when nothing in the baseline has a score.
- ⚠️ **The ratio is a description, not a risk score, and nothing may dress it up as one.** The acute:chronic ratio's "safe zone" has not held up (Impellizzeri et al. 2020), so there are no thresholds, zones or colours anywhere: not in the API, the tool description, the playbook or the card. The tool tells the coach to say "about 40% more than your usual week" and ask how the athlete feels; `mcp/tests/test_training_load.py` fails if the usual band numbers appear in the description. Monotony and strain are left out for the same reason: they sharpen a figure that is already coarse.
- **Computed on each request, nothing stored, no migration.** Two statements: seven columns of the window's workouts, and the first workout's date and zone. Days follow "Days and time zones": a workout in the zone it was recorded in, a zone-less one and today in the athlete's, for which `timezone` stands in when given. A test captures the SQL and fails if `workout.data` is read. Measured on 2,200 workouts over five years each with 225 KB of JSON in `data`: 6 ms for the default 12 weeks, 10 ms for 53.
- The card's four activity colours are darker steps of the activity colours, checked for every pair (any two can be neighbours in a stack); a fifth hue did not pass, so the rest is "Other". The reasoning is in the component's header.

### Nutrition
- `POST /api/nutrition` (bulk upsert, non-null fields only — same contract as health metrics), `GET /api/nutrition` (daily rows, newest first, bounded by `limit`), `GET /api/nutrition/summary?period=week|month&timezone=` — **the analysis endpoint**: per-period intake averages (partial days excluded), `protein_g_per_kg`, body-weight start/end/change, and training load, all aligned on the same buckets so diet-vs-weight-vs-performance needs one call instead of three plus date arithmetic.
- Period bucketing is pure + unit-tested in `backend/app/nutrition_summary.py`. It buckets in Python rather than SQL `date_trunc` because nutrition is keyed by local date while workouts carry an instant — truncating a timestamptz in the session timezone drifts a late-evening workout into the neighbouring week. A workout is attributed to its own day (see "Days and time zones"); `timezone` is the zone for workouts that carry none and defaults to the athlete's.
- `days_logged` / `days_in_period` accompanies every average on purpose: an average over 2 logged days is an anecdote, and the LLM instructions plus the dashboard both say so.
- Whole-day totals + field-by-field overwrite means **the client must compute them over a complete local day**; a window edge landing mid-day would store that day's tail (the July 2026 sleep/steps corruption, `docs/sleep-data-handoff.md`). The app side shipped 2026-07-30 (all 16 HealthKit dietary types, midnight-snapped window, `partial`/`entry_count`/`sources`).
- ⚠️ **Only `energy_kcal`, `carbs_g`, `protein_g` and `fat_g` are daily totals. `sodium_mg`, `fiber_g`, `sugar_g`, `saturated_fat_g`, `cholesterol_mg`, `potassium_mg` and every key in `micros` are LOWER BOUNDS** — food-logging databases carry energy/macros on nearly every entry but the rest on only a fraction, so those columns sum just the foods that happened to record the field. Measured on real Lose It! data 2026-07-30: potassium 23–206 mg and iron 0.2–2.8 mg on 1,100–2,600 kcal days, ~5–12% of plausible intake (206 mg potassium is under half a banana), while macro-derived kcal reconciles with reported kcal within ±11%. **Nothing in the wire marks the bounded fields** — they ship ungated on purpose, since a lower bound is still useful — so the classification lives in the MCP instructions and must be applied there. **A plausible-looking value is not evidence of completeness**: sodium at 3,000 mg means "≥3,000 mg from the entries that recorded it". Never infer a deficiency *or* an excess from a bounded field; "at least X" is sound, the reverse never is, and their trends track logging detail as much as diet. An earlier version of this note wrongly listed sodium/fiber/sugar/saturated fat as trustworthy — that was inferred from values merely looking plausible, which proves nothing. `water_ml`/`caffeine_mg` are usually null — Lose It! doesn't write them.
- **Retraction: omitted fields never overwrite, so a client that STOPS reporting something cannot take it back** — stale values would outlive the decision. `clear: ["micros", …]` on an upsert day nulls named fields explicitly (omission = "no opinion", `clear` = "known absent"); naming a field that is also given a value is a 422 rather than a silent guess. `DELETE /api/nutrition/{date}` drops a whole day (a stray day a backfill swept in). Neither is exposed through the MCP — the coach reads nutrition, it does not edit it.
- MCP: `get_nutrition` (daily rows) and `get_nutrition_summary` (the aligned table — the tool the server instructions push the LLM toward). Dashboard: the Nutrition block on the Health screen (`frontend/src/components/NutritionCards.tsx`).

### Energy expenditure / balance (2026-07-31)
- The energy-out side of the Lose It!-style "leeway" question. `daily_health_metrics` holds **`active_energy_burned`** (movement + exercise, already synced) and **`basal_energy_burned`** (resting, added 2026-07-31, migration `a7b8c9d0e1f2`). **TDEE = active + basal, full stop** — `active_energy_burned` already includes workout calories, so adding `workout.total_energy_burned` on top double-counts every session. **The app shipped the basal sync and backfilled** (`docs/app-basal-energy-handoff.md`): as of 2026-08-01 this DB has basal on 367 of 375 days, everything from 2025-07-31 on — only the 8 oldest days (2025-07-23…30) lack it. Code still degrades to active-only where basal is missing, but that path is now the exception, not the state of the world. ⚠️ **Do not "fall back to active alone" when presenting a balance** — active is roughly a third of TDEE here (~1,200 vs ~3,300 kcal), so pairing intake against it invents a ~2,000 kcal deficit out of a missing column. No TDEE → no balance for that day.
- `GET /api/nutrition/summary` gained an **`expenditure`** block per period: `active_kcal_avg`, `basal_kcal_avg`, `tdee_kcal_avg`, `balance_kcal_avg`, each with its own day count. **The counts are not decoration** — the three cover different day sets, and `balance_kcal_avg` is averaged only over days holding *both* a complete intake and a complete TDEE. Differencing the two period averages instead would silently compare a 3-day mean against a 7-day one; that's why `summarize()` pairs per-day before averaging.
- **Health metrics have no `partial` flag** (unlike nutrition), so a day still in progress stores only the hours elapsed and reads as a genuine low-burn day. The route passes `complete_through` = the athlete's local yesterday, and expenditure/balance exclude anything later. Never compute a balance for today.
- ⚠️ **A step-count jump is not evidence of truncation — verify against `workout` before claiming corruption.** `active_energy_burned`/`steps` are `fetchSumByDay` quantities that *can* truncate if a sync window opens mid-day (`docs/sleep-data-handoff.md` flags active energy on those grounds; the midnight snapping at `HealthMetricsSyncer.swift:107` is what prevents it). This history has a big discontinuity at **2026-07-24** — 84 days averaging 3,356 steps / 546 kcal, then 8 days averaging 12,150 / 1,195, with the two ranges not overlapping — and **it is real: the athlete walked more.** It was misread here as the window-fix landing purely because it sat near a redeploy date; "the distributions don't overlap" restates the observation, it does not discriminate between the two causes. **The test that does:** join `workout` to `daily_health_metrics` on the day and check whether a recorded run's distance alone exceeds that day's step count — only truncation-to-a-tail produces that, and `workout` rows come from `WorkoutExtractor`, an independent code path. Every day here passes (a 6.2 km run on a 7,618-step day, 7.3 km on 8,886), and post-07-24 days show the same run volume with much more walking on top. Run it before reading any expenditure history as corrupt.
- MCP instructions changed shape here: the old blanket *"do not compute an energy balance and present it as fact"* is replaced by a calibrated rule — report **direction, not a measured quantity**, because under-reported intake biases the computed deficit **larger** while basal is an estimate, so the errors compound rather than cancel.
- ⚠️ **`weight_change` is a least-squares fit across the readings' span, NOT last-minus-first** (fixed 0.1.11), and `body` also carries **`weigh_ins`** + **`weight_sd`**. Weigh-in conditions vary systematically — clothed or not, before or after a meal — so differencing two arbitrary readings reports the gap between two *conditions* as a trend: a real six-day series alternating between conditions ~2.4 kg apart, mean flat throughout, gave **+2.9 kg** that way vs **+1.78** fitted. **The fit is not a fix and must not be sold as one** — where conditions correlate with time (here the heavier readings fell ~1.3 days later on average) the condition is confounded with the trend and *no* estimator separates them from the readings alone; weighing under consistent conditions is what would. `weight_sd` (1.37 on that series, i.e. the same order as the change) is what makes "this hasn't separated from noise" visible, and matters more than the point estimate.
- **Dashboard surface (0.1.12):** the Health screen's Nutrition block leads with an **"Energy in vs out"** chart (`NutritionCards.tsx`), and the week-by-week table carries **In / Out / Balance**. It is a **bullet chart** — burn is the container, food is how much of it got filled — because the first version shaded the difference as its own block and that reads as a second *stacked* segment, i.e. as something added to intake rather than the room left above it. Colour marks direction only (`ENERGY_IN` warm / `ENERGY_OUT` cool, validated as a pair): **deficit is not green**, since for a runner under-fuelling is not a win. ⚠️ **The table's Balance column is NOT `In − Out` of the two cells beside it** — it is averaged over paired days only, which is why it carries its own `·Nd` day count; expect them to disagree and don't "fix" it.
- **Design rule this repo follows for LLM-facing payloads: put it in the data, not the prose.** The 0.1.10 instructions told the model what to *conclude* ("prefer `weight_change` when it disagrees with the balance"), which on noisy weight data means preferring one artifact over another. 0.1.11 trims that: instructions now carry only what the payload cannot reveal — that `weight_change` is a fit rather than a difference, that basal is an estimate, that today is excluded — and the judgement calls are handed to the model as numbers (`weigh_ins`, `weight_sd`, `days_logged`, `days_with_balance`). A capable client works out that a 1.78 kg change on 6 readings with 1.37 scatter means nothing; it *cannot* work out how a field was computed.

### Sleep times, metrics against the usual, data coverage (since 0.1.56)
- **Metrics against the usual** - `GET /api/health/metrics/usual` (snake_case; `timezone` decides what today is), pure in `backend/app/metrics_usual.py`, coach tool `get_metrics_vs_usual`, dashboard `components/UsualCharts.tsx` + `lib/usualRange.ts`. The recent window (7 complete days) and the usual (28 days before) do not overlap. Median and spread come from `usual_and_spread` in `setback_recovery.py`; the tolerance floors there are not used here, because they serve a decision and this makes none. ⚠️ **It describes, nothing more**: no combined figure, no verdict words, no warning colours, in the API, the tool text or the charts. Adding a metric is a line in `METRICS`; it needs a `recovery` or `activity` column, or the route's `consent.require` and the tool's `TOOL_DOMAINS` entry change too.
- **Sleep times** - `GET /api/health/sleep/nights` (snake_case, `recovery`), pure in `backend/app/sleep_timing.py`, whose docstring has the rules; coach tool `get_sleep_nights`, dashboard `components/SleepTimesChart.tsx` + `lib/sleepTiming.ts`. Worked out per request from `sleep_samples`. Worth not re-deriving: (1) a sleep is filed on the day it ended, whole; the daily rollup cuts at noon, so the two can differ for a sleep past noon or an evening nap; (2) usual clock times are circular (mean direction as the cut, then the median), never averaged as numbers; (3) `fell_asleep` is not bedtime, and `in_bed` samples are ignored; (4) `sleep_samples` has no zone column, so nights on a trip show home time. The app does send its zone with each upload; storing it per sample would lift the limit and needs a migration; (5) the dashboard passes the browser's zone only when the account has none, so the nights do not move with a laptop on a trip. No sleep score.
- **`sleep_stages.unspecified` is sleep of which no stage was recorded**, and part of `sleep_duration`: whoever adds up the stages adds it too. Up to 0.1.57 it was folded into `core`, and nights stored then keep that until their samples are sent again or rederived. The Health chart's bars are made in `frontend/src/lib/sleepBars.ts`: stages are averaged over the nights that have any, sleep over all of them.
- **Deletions from Apple Health** (since 0.1.59): `deleted` on `POST /api/health/sleep/samples` and `clear` on a day of `POST /api/health/metrics`. Only what the app names goes: an empty or shorter list is never evidence, because a refused permission and a locked phone look the same. A night is emptied only when the request removed sleep from it (`removed` in `rederive_sleep`); rederive never erases one. `deleted` and `cleared` in the answers are how the app sees that a server knows this, so they are always there. A new column on `daily_health_metrics` can be cleared as soon as it is in `HealthMetricsCreate`. Setting a JSONB column to nothing takes `null()`: `None` stores JSON's own null, which `IS NOT NULL` counts.
- **Data coverage** - `GET /api/me/data-coverage` (camelCase), `backend/app/data_coverage.py`, the card in `components/DataCoverageCard.tsx`. It reports days and never a verdict: the server cannot tell a refused permission from something the athlete does not track, so neither the API nor the card may call a kind missing or stale. A new column on `daily_health_metrics` that is a kind of data needs a line in `HEALTH_KINDS` and a label in the card.

### Per-domain data consent (2026-07-31)
- The athlete chooses in the iOS app which categories of health data the coach may
  read. Five wire values — `training`, `recovery`, `body`, `activity`, `nutrition`
  — **shared API surface with `DataDomains.wireValue` in the app; renaming one
  silently revokes a domain.** Vocabulary, the domain→column map and the request
  scoping live in `backend/app/data_consent.py`; the app reports the whole set to
  `PUT /api/me/data-consent` on every launch (`GET` reads it back).
- **The default is all five, and that is deliberate.** An absent record means "not
  yet reported", never "restricted" — an install predating consent had no way to
  limit anything. Because a permissive default hides a broken push, both stamps
  exist: `data_consent_reported_at` (every report) and `data_consent_updated_at`
  (only on change). One column cannot answer both "is the app still telling us?"
  and "when did this change?" — with only the latter, an athlete whose choice
  equals the default is indistinguishable from one who never reported. The admin
  Users screen flags "not reported" in amber for the same reason.
- **Two layers, and only together do they enforce anything.** The MCP drops
  unshared tools from `tools/list` (`mcp/training_mcp/{consent,middleware}.py`) — filtering
  the *advertised list*, never refusing an advertised call, because a tool that
  errors makes the coach apologise and tell the athlete to go enable tracking,
  which is the nagging the app's surfaces exist to avoid. The backend then filters
  what a shared tool returns: **`recovery`, `body` and `activity` are columns of
  one `daily_health_metrics` row**, so tool-level filtering alone would disclose
  all three at once. Unshared columns are **absent, not null** — null already
  means "not tracked" in this payload.
- **The trigger is the `X-Consent-Scope` header**, sent by the MCP client on
  *every* request centrally (`api_client._headers`) so a tool added later is
  filtered without anyone opting it in. No header = the athlete themself asking
  (dashboard, iOS app) = never filtered. **For a coach token (since 0.1.33,
  see "Coach tokens" under MCP Server) this is enforced**: such a token is
  consent-scoped on every request, header or not. For a *full* token it is
  still only a disclosure boundary: one pasted into an assistant (every coach
  token from before 0.1.33) can call the REST API directly, without the
  header, and get everything.
- ⚠️ **`GET /api/nutrition/summary` spans four domains despite its name** —
  `body` is weight, `expenditure` is active/basal energy, `training` is workouts.
  Gating it on `nutrition` alone discloses the other two, and `protein_g_per_kg`
  goes with `body` (weight data wearing a nutrition name — derived fields cross
  domain boundaries).
- **Server instructions cannot be filtered.** FastMCP fixes them when the
  connection opens, before middleware runs; `on_initialize` looks like the hook
  and is not (the inner handler has already responded by the time middleware sees
  the result). So domain guidance lives on the tool descriptions, which ship only
  when their tool does. Anything domain-specific added back to
  `mcp/training_mcp/instructions.py` is read by every athlete regardless of what they
  share — `mcp/tests/test_consent_filter.py` asserts it stays out. The date in them
  is set again for each session (since 0.1.56) by `DatedInstructions`, ASGI middleware that
  both ways of serving over HTTP pass on (`HTTP_MIDDLEWARE` in `main.py`). It works because
  a session copies `server.instructions` inside the request that opens it, and only because
  the date is the same for every athlete: the server object is shared, so nothing per
  athlete can go in this way.
- ⚠️ **No API path in this app gets FastAPI's automatic trailing-slash redirect** —
  the SPA catch-all (`main.py`, `@app.get("/{full_path:path}")`) matches first, so
  `/api/…/thing/` finds a GET-only route and any non-GET method to it returns
  **405**, which is indistinguishable from "endpoint not implemented". That is the
  same 405 the iOS app saw while `/api/me/data-consent` genuinely didn't exist, so
  it would have looked like the deploy had changed nothing. Both spellings of the
  consent path are registered for that reason; a new client-facing route should do
  the same, or the client must be sure it never appends a slash.
- **`/.well-known/*` is a JSON 404, not the dashboard** (unless a real file exists in the
  build). The same catch-all used to answer it with `index.html` and a 200, which an MCP
  client looking for OAuth metadata after the 401 from `/mcp` reads as a broken metadata
  document instead of "no OAuth here" (`backend/tests/test_spa_fallback.py`). The OAuth
  discovery documents are routes of their own (`routes/oauth.py`), included in `main.py`
  ahead of the catch-all for that reason; `openid-configuration` stays a 404.
- Not built yet: `DELETE /api/me/data/{domain}` (per-domain deletion at the moment
  consent is withdrawn — the app currently promises only that syncing stops).

### Days and time zones
- **Workouts and planned sessions are stored as instants, and every calendar day made
  from one goes through `backend/app/local_day.py`**, whose docstring has the rules.
  In short: a recorded workout is read in the zone it was recorded in
  (`workout.time_zone`); one that names no zone, every planned session
  (`workout_queue.scheduled_date`) and "today" are read in the athlete's zone
  (`users.timezone`); with no zone on the account that is UTC, which is what every day
  was until this (a late-evening run in New York landed on tomorrow, a morning run in
  Sydney on yesterday). Do not call `.date()` on a timestamp from the database or
  `date.today()` in a route: the first is the UTC date and the second the server's.
  Tests: `backend/tests/test_local_days.py`.
- **`workout.time_zone` comes from the upload**: an optional `timeZone`, else
  `metadata.HKTimeZone`, which HealthKit writes for Apple Watch workouts and the app has
  always sent along (it uploads the workout's whole metadata dictionary). Other apps'
  workouts (Hevy, Bend, most likely Strava and Garmin) carry none. A name that is not a
  zone is dropped and never refuses the upload, and a re-upload without one keeps what is
  known. The migration filled the column from the stored metadata. **Read it from the
  column, never from `data`**: a run's `data` is several hundred kB, and the calendar,
  plan progress and the summaries select only the columns they need for that reason.
- **The athlete's zone is where they live, set by hand** (`GET`/`PUT /api/me/timezone`,
  camelCase `{timezone, updatedAt, today}`, `null` clears; Settings → Calendar in the
  dashboard, athletes only). The phone already sends its current zone with every sleep
  upload, and the server deliberately does not adopt it: a zone that follows the phone
  moves on a trip, and with it the day of every zone-less workout and planned session,
  and back afterwards. A race abroad is right anyway, by the workout's own zone. Zones
  are IANA names, so a past day does not move when the clocks change.
- **Days are worked out when read, never stored**, so setting or changing the zone
  rewrites nothing and takes effect everywhere at once. `local_date` on the workout
  responses is computed per request (`_dated` in `routes/workouts.py`).
- **Grouping is done in Python, not with `date_trunc` or `AT TIME ZONE`**
  (`/api/workouts/summary` used `date_trunc` until this): SQL can only cut all rows in
  one zone, and a zone name Postgres does not know would fail the whole query. The
  summary's `period` is still the text `YYYY-MM-DD 00:00:00+00:00`: the app reads its
  first ten characters as a date and the dashboard compares the whole string.
- **Queries take a window a day wider on each side** (`instants_around`) and keep the
  rows whose own day is in range, because a day in UTC+14 starts ten hours before the
  UTC date and one in UTC-12 ends twelve hours after it.
- **The coach** reads `timezone`, `today` and `timezone_hint` in `get_plan_context`
  (put in the data, like units), and `GET /api/me/timezone` for the two places its own
  clock was used (`get_missed_workouts`, the default day of `log_setback_status`); that
  route is in `COACH_ROUTES` for it. The date in the MCP instructions is the server's, on the
  day the session opened.
- **What still runs on another clock:** the dashboard formats timestamps and marks
  "today" in the browser's zone (the athlete's own browser, usually, so the same); the
  phone puts a session on the watch by its own current zone; `scheduledDate` written
  as `…T07:00:00Z` is 23:00 the day before for an athlete at UTC-8, on the watch and now
  on the calendar too, which is why the hint tells the coach to write local time with
  the offset (the app decodes `Z` and `±hh:mm`; a time with no zone at all fails to
  decode there, so the server gives it the athlete's; see "A session's date on the phone"). `plan.metadata.schedule.timezone` is stored and read by nothing.

### Scheduling / calendar
- `GET/PUT/DELETE /api/plans/{id}/schedule` — read/set/clear a plan's recurring cadence; the response resolves it to concrete dated `sessions` and flags any that **collide with a queued run** (`warnings`, surfaced not blocked). Weekday keys validated against `mon..sun`.
- `GET /api/schedule/calendar?from=&to=` — unified timeline merging scheduled runs (queue) + strength sessions (active plan schedules), each with a `conflict` flag; at most two years at a time. Shared by the dashboard **Schedule** page and the MCP. Its days are the athlete's (see "Days and time zones" above): a run is on the day its scheduled instant falls on in their zone, and a strength session is completed by a strength workout whose own day is the session's date.
- `POST /api/plans/{id}/schedule/sessions` (`{date, title, routineId}`) adds one dated session and starts a schedule if the plan has none; `DELETE /api/plans/{id}/schedule/sessions/{date}` removes the sessions on a date (a weekly occurrence is skipped for that date only, a schedule left empty is removed); `POST /api/plans/{id}/schedule/sessions/{date}/move` (`{to}`) moves them, keeping title and routine. Each returns the same response as the schedule read, where a session's `recurring` tells a weekly occurrence from a dated one.
- Expansion/conflict logic is in `backend/app/schedule_utils.py` (pure) + `routes/schedule.py`. A stored schedule is read through `readable_schedule` there and nowhere else (since 0.1.56): the metadata can be written as a whole, past the schedule routes' checks, and the plan list, the calendar and the plan check read it for every plan, so a reader that raises takes all of them down over one plan.
- MCP tools (`mcp/training_mcp/tools/plans.py`): `set_strength_schedule`, `add_strength_session`, `move_strength_session`, `remove_strength_session`, `get_plan_schedule`, `clear_plan_schedule`, `get_training_calendar`. Workflow: routines from the connector of the athlete's strength app (`strength_hint` in the plan context says which app, if any) → `get_training_calendar` to see runs → `set_strength_schedule` placing sessions on free days.

When adding/changing models, create a migration with `make create_migration m="description"`. Migrations auto-run on container startup.

**The migrations are tested** (`backend/tests/test_migrations.py`), which matters because the rest of the suite builds its schema from the models and never runs one. The file checks the graph from the source (one head, no revision id used twice, every `down_revision` exists: the ids are written by hand, and two branches that each add a migration merge without a conflict), runs every migration on an empty database, and compares that database with the one the models make: tables, columns, types, defaults, constraints and indexes. A model changed without a migration fails there, and so does a constraint a migration makes that the model does not mirror (the `workout_feedback.reason` 500 was one). The differences that exist and do no harm are listed in `_KNOWN` in that file with the reason for each; the test also fails when a listed one is gone. Do not add to that list to get a branch green: write the migration, or mirror it on the model.

### Connections, overlapping requests and dates (since 0.1.56)
- **Every engine goes through `use_utc`** (`app/database.py`; the server's, `migrations/env.py`, the tests'), because Postgres hands instants over in the session's zone. It is a `SET` on connect, not `options`: that would replace the ones in `DATABASE_URL`, and PgBouncer refuses it.
- **A request waits for its turn before it gets a session** (`_turn`, 15 at once): it holds its connection across several worker-thread steps, so without the turns 40 threads waiting for a connection leave none for the requests that have one, and everything stops until the pool's timeout. The pool must stay larger than the number of turns, for sessions opened inside a request (`_touch_last_used`). A route that waits for something other than the database takes `UnqueuedDbSession`.
- **A route that decides what to write by what it read** loads the row with `get_owned(..., lock=True)`; one that rewrites several of an athlete's rows calls `one_at_a_time` first. There are two of that name with the same lock on the athlete's row in `users`: `app/tenancy.py`, and `app/daily_writes.py` for bulk uploads of `daily_health_metrics`, `daily_nutrition` or `sleep_samples` (a night is derived from every stored sample, so two uploads that do not see each other's store half a night). A plan's metadata is one JSON value written as a whole, and assistants send their tool calls in parallel, so a route that changes it from what is in it takes the plan through `_plan_to_change` (`routes/plans.py`).
- `create_workout` stores the upload again after an `IntegrityError`, because two first uploads both find no row. A plan link locks the session before the workout, so of two workouts linked at once the second displaces the first. Tests: `test_simultaneous_requests.py`, `test_daily_writes.py`, `test_plan_parallel_writes.py`, `test_database_connections.py`.
- **A date in a request that goes into a `timestamptz` column is an `Instant`** (`schemas/bounds.py`, the years 1900 to 2199), not a `datetime`. One at the end of Python's calendar can be stored and not read back, or falls off it in another zone, and then every list with that row in it fails. Sleep samples check for themselves. **Still open:** `expiresAt` of `POST /api/auth/tokens`.
- **JSON is compressed as it is sent** (`app/compression.py`), the dashboard's files by `npm run build` (`scripts/compress.mjs`). A GET under `/api/` that answers with a secret next to text a caller chose belongs under a prefix in `_WITH_SECRETS`. A route that sets an ETag on JSON is not compressed, because the two forms would share it.

### Strength app (0.1.50, 2026-12-17)
- **The athlete says which app they log strength training in, and the coach is told about that app only.** Until this the coach's tool text told every coach that strength means Hevy and that routine ids come from `hevy-mcp`. `users.strength_app` holds a key of `backend/app/strength_apps.py`, the registry: each entry has its key, name, the start of the source bundle id of what it writes to Health, the metadata keys of its own workout id and of the title, and its hint for the coach. Hevy is the one entry (`com.hevyapp`, `HEVY_CLIENT_ID_WORKOUT_METADATA_KEY`, `HKWorkoutBrandName`); **adding an app is adding an entry**.
- **Loopback never calls the app** (no outgoing connections, `SECURITY.md`). The coach reads the exercises, sets, reps and weights through the app's own connector in the same assistant; Loopback's part is to know the choice, tell the coach, and hand it what finds a session there. The hint names no tool of the connector, because the official one and the community ones differ.
- `GET`/`PUT /api/me/strength-app`, camelCase `{strengthApp, updatedAt}`, built like units (trailing-slash twin, a key the registry does not have is a 422). The key is required in the body and **null is a choice** (none of the listed apps): `updatedAt` is stamped then, and null only for "never chosen". The routes are **not in `COACH_ROUTES`**: the coach reads `strength_app` and `strength_hint` in `GET /api/plan-notes/context` (the hint is empty when no app is chosen), the call it makes first, as for units.
- **`GET /api/workouts/{id}/context` gained two fields.** `strength_app_workout` (`{app, workout_id, title}`) is set only when the athlete chose an app and the workout's `source` starts with that app's prefix; the id and title come from `data.metadata` and either is null when the upload did not carry it. They are read as two JSON paths (`#>>`) in the database, never the column, which also holds the heart rate samples (`test_workout_data_deferred.py` checks the SQL). `strength_sessions` lists the planned strength sessions the workout counts for, whatever the app: it asks `build_calendar` (`routes/schedule.py`) for the workout's own day and keeps the strength entries whose `workoutId` is this workout, so the rule (the first `traditionalStrength` workout of the day completes the sessions of that day) stays in one place.
- **The migration (`d8e2f4a6c1b3`) keeps what the coach was told before**: an account with any workout whose `source` starts with `com.hevyapp` gets `hevy`, stamped at migration time; every other account stays NULL, and its coach stops hearing about Hevy. The way down drops both columns.
- The coach's text: no tool description, schema field or playbook line says strength means Hevy (`mcp/tests/test_strength_app.py`). `get_recent_runs` and `get_training_load` still name Hevy as an example of a source, and `get_plan_context` as a value of `strength_app`. `get_workout_context` no longer calls a strength workout with no queued session an unplanned run; `save_workout_analysis` says what an analysis of a strength session is about.
- Not built: a dashboard screen for it (the phone app sets it), and counting `functionalStrength` workouts for a session. Tests: `backend/tests/test_strength_app.py` (the migration's backfill too), `mcp/tests/test_strength_app.py`.
- Checked on 2026-12-17 against a local server on a database built by the migrations: the migration up, down and up again with an account holding a Hevy workout staged before it; both routes and each refusal over HTTP; a strength workout's context before and after choosing Hevy; and `get_plan_context` and `get_workout_context` called through `/mcp` with a coach token. **Not checked: the phone app's half, and a real assistant with a Hevy connector following the hint.**

## MCP Server

The MCP server (`mcp/`) exposes training data to Claude via FastMCP. It talks to the backend API over HTTP.

- **Built into the backend image, served at `/mcp` on :8001** (since 0.1.17).
  `backend/app/mcp_mount.py` builds `mcp.http_app(path="/")` and `MCPDispatch`, an ASGI
  wrapper added to the FastAPI app, routes `/mcp` and `/mcp/` to it; `main.py`'s lifespan
  enters the MCP's own lifespan (its session manager only runs there, and only once per
  process — hence the module-scoped fixture in `backend/tests/test_mcp_mount.py`).
  `MCP_ENABLED=false` turns it off. Things worth not re-deriving:
  - **Not `app.mount("/mcp", …)`**: a Starlette mount matches only `/mcp/…`, so a POST to
    the bare `/mcp` falls to the GET-only SPA catch-all and returns 405 — the same
    trailing-slash trap described under data consent.
  - **The package is `training_mcp`, not `app`**, because it is imported into the backend
    process, which already owns `app`. For the same reason nothing in it may do
    process-wide setup at import (logging config and the missing-key warning moved into
    `main()`).
  - **It is a path dependency of the backend** (`[tool.uv.sources]` → `../mcp`), so the
    image runs it from `backend/uv.lock` while its tests run from `mcp/uv.lock`.
    `constraint-dependencies` in `backend/pyproject.toml` holds `fastmcp` and `mcp` to the
    tested versions (unconstrained, the resolver also dragged starlette to 1.x under the
    API). Bump both locks together.
  - **Still HTTP, still the caller's token**: embedded, the MCP calls the API over loopback
    (`TRAINING_API_URL` default `http://localhost:8001`) rather than touching the DB, so
    auth, user scoping and the `X-Consent-Scope` filtering are one code path either way.
  - **The door checks the token itself** (`token_is_live` in `app/auth.py`, 401 otherwise),
    although the API verifies it again on every call. Until OAuth it only checked that one
    was sent, so a bogus token opened a session and listed tool schemas. That had to go: an
    assistant that signed in only learns it must sign in again from a 401 at `/mcp`, and
    the endpoint is now meant to be reachable by strangers. The check only reads; the
    last-used stamp and the `token_rejected` event still come from the API calls.
- **Claude Desktop extension (`.mcpb`), since 0.1.29.** Claude Desktop cannot
  send a bearer token to a remote server, and its connector dialog calls from Anthropic's
  servers, which cannot reach a tailnet. `GET /api/coach/claude-desktop.mcpb`
  (`routes/coach.py`, builder in `app/coach_extension.py`) zips `app/desktop_extension/`
  into an extension Claude Desktop installs with the Node it ships; the dashboard's Connect
  modal offers it instead of the old `mcp-remote` config (still in the README, collapsed).
  Things worth not re-deriving:
  - **The relay (`desktop_extension/server/relay.js`, started by `index.js`) has no
    dependencies on purpose**, so
    the bundle is zipped from the files as they are: no npm install, no node_modules, no
    build step in the image. It is a stdio-to-streamable-HTTP bridge for exactly what `/mcp`
    uses (POST, JSON or SSE answers); it opens no listening GET stream because no tool makes
    server-initiated requests. A tool that starts using sampling or elicitation outside a
    request's own answer stream needs that added.
  - **Built per request, not at image build**, so the server address can be filled in. The
    address comes from the dashboard (`serverUrl` = `window.location.origin`), because behind
    Tailscale Serve or a proxy the server only sees its own loopback address. That parameter
    is why the route is authenticated: a link cannot carry the bearer header, so nobody can
    hand out a link to this server that downloads a bundle pointing somewhere else.
  - **The token is never in the file.** It sits in a downloads folder and gets passed on in
    a household; with a token inside, whoever installs it acts as that athlete.
  - **The server forgets its MCP sessions on restart and answers 404 for the old id**
    (measured against fastmcp 3.1.1). Claude Desktop cannot be told to start over, so the
    relay re-sends the client's own `initialize` and repeats the request. Without that every
    upgrade breaks the coach until Claude Desktop is restarted.
  - **Each stdio message is its own HTTP request, so order is not preserved for free.** The
    relay holds a request until the notifications written before it are delivered, so a
    `tools/list` cannot overtake the `notifications/initialized` written just ahead of it.
    This is a precaution: the protocol lets a server refuse such a request, but this one
    answers it anyway (checked against fastmcp 3.1.1).
  - **A 202 for a notification is labelled `application/json` and has an empty body**, which
    must not reach the JSON parser.
  - A wrong token fails `initialize` with a 401 (the door checks it, see above), which the
    relay reports as "The Loopback server refused the token". An unreachable server fails
    `initialize` too, and either reason goes to the extension's log.
  - Tests: `backend/tests/desktop_extension/relay.test.js` (Node's own runner, a stand-in
    HTTP server, its own CI job) and `backend/tests/test_coach_extension.py` (what goes in
    the zip). The manifest is `manifest_version` 0.3 and validates against the published
    schema (`schemas/mcpb-manifest-v0.3.schema.json` in `modelcontextprotocol/mcpb`).
  - ⚠️ **Claude Desktop does not run the extension as `node server/index.js`.** With "Use
    built-in Node.js for MCP" on (the default) it starts its own host script in a helper
    process (`mcp-runtime/nodeHost.js` in its `app.asar`, read in 6.28899), which loads the
    entry point with `import()`. So `require.main === module` is **false** in the entry
    point: the first version guarded its start with that, never started, and Claude Desktop
    timed out on `initialize` with nothing in the log and no request reaching the server.
    That is why `index.js` only calls `main()` and the logic sits in `relay.js`, which the
    tests can load without starting anything. The same host gives the extension no real
    stdin: it swaps `on`, `once`, `resume` and a few more methods of `process.stdin` for
    those of a stream it feeds, so stdin is read with plain `'data'` events (what the MCP
    SDK does) and not through `readline`. It also exits on SIGTERM itself, so the relay's
    session `DELETE` does not run there; the server forgets the session when it restarts.
    `backend/tests/desktop_extension/claude_host.js` is a stand-in for that host, and the
    suite runs the relay under it as well as a plain program. Before the real connection
    Claude Desktop starts a second copy and asks it `server/discover` with four seconds to
    answer; the coach endpoint refuses that (400, no session) and the relay passes the
    refusal on as an error, which reads as "older protocol" and is what should happen.
  - **Installed and working in Claude Desktop 6.28899 on macOS (2026-11-27)**, against a
    local server and, by the user's report, over the tailnet. Windows is untested.
  - **Claude Desktop shows an "access your computer" warning and "Unknown developer"** for
    it, as for any extension it records as `source: local` and `unsigned`
    (`extensions-installations.json`; Anthropic's own directory extensions are unsigned
    too, with `source: registry`). The manifest's author is read correctly and is not what
    the label shows. A signature only counts with a certificate the OS trusts for code
    signing (`security verify-cert -p codeSign` on macOS), and covers the whole file, so it
    would mean a paid certificate and one fixed bundle per release without the filled-in
    address. Not done; the Connect dialog and the README say what to expect instead.
  - To see what Claude Desktop did: `~/Library/Logs/Claude/mcp-server-Loopback Coach.log`
    and `main.log` on macOS, next to whether a `POST /mcp` reached the server at all.
- **Signing in from an assistant (OAuth, since 0.1.30).** claude.ai, the Claude
  phone apps and Claude Desktop's connector dialog cannot be given a header, so `/mcp` also
  accepts an assistant that signs in: paste the address, approve in the dashboard. The flow
  and the reasoning are in the docstring of `backend/app/oauth.py`; routes in
  `routes/oauth.py`, the approval page in `frontend/src/screens/OAuthConsent.tsx`, one table
  (`oauth_authorizations`, a row per sign-in run, deleted when its code is used). Things
  worth not re-deriving:
  - **The token it ends in is an `api_tokens` row** named `Coach · <client>`, listed and
    revoked under Settings like any other. No expiry and no refresh tokens, on purpose:
    that is what every other coach token is, and a refresh that fails disconnects the
    coach for a reason the athlete cannot see. Since 0.1.33 it is a *coach token* (next
    section), good for what the coach's tools call and nothing else. In 0.1.30 to 0.1.32
    it was a full token that could call the whole REST API, and tokens issued then still
    are.
  - **The request handling is the MCP SDK's** (`AuthorizationHandler`, `TokenHandler` from
    `mcp.server.auth`, pinned with fastmcp in `backend/pyproject.toml`): parameter
    validation, the redirect comparison and the PKCE check are theirs. `CoachOAuthProvider`
    supplies storage and decisions. Not FastMCP's `auth=`: the MCP app is dispatched under
    `/mcp`, and the discovery documents have to sit at the root of the site.
  - **Clients identify themselves with a metadata document** (the client id is the https
    address of a JSON file, "CIMD"), fetched with FastMCP's `CIMDFetcher`, which refuses
    anything but public https and pins the resolved address. There is no registration
    endpoint and no table of clients. Claude picks this over registering only when the
    server metadata carries both `client_id_metadata_document_supported: true` and `none`
    in `token_endpoint_auth_methods_supported`. A client that expects to register itself
    is not supported.
  - **A client whose document declares `private_key_jwt` is accepted as a public client**,
    its signature not looked at. ChatGPT's document does (one per connector,
    `https://chatgpt.com/oauth/<id>/client.json`, which also lists `none` in a
    non-standard `token_endpoint_auth_methods_supported`). 0.1.30 refused such clients
    ("Client ID … not found" in the browser, a "uses private_key_jwt" warning in the log)
    on the idea that an unchecked signature is worse than none. It is not: the code only
    goes to an address the client's own document lists and cannot be traded without the
    PKCE verifier. Checking the signature would mean advertising `private_key_jwt` in the
    server metadata, at which point Claude switches to a second, signing client document,
    i.e. a different flow from the one that was tested.
  - **Checked with ChatGPT on 2026-11-27**, on this deployment after 0.1.32: sign-in,
    approval and token exchange, then `initialize`, `tools/list` and a question in a chat
    that the coach answered from `/api/workouts`. It sent `ui_locales` on the authorize request (ignored), made
    no difficulty about a token without expiry or refresh token, and opened the GET
    stream on `/mcp`, which Claude does not. Its token request came from `70.156.152.105`,
    outside Anthropic's range: an allowlist of that range would have kept it out.
  - ⚠️ **A redirect address being on the client's own list is not enough.** FastMCP's
    document model and its own redirect check both accept `javascript://host/%0Aalert(1)`,
    and the approval page sends the browser to that address on Allow *and* on Cancel, which
    would run the client's script in the dashboard with the athlete's token in reach.
    `redirect_allowed` allows https, or http to this computer (any port, RFC 8252, which is
    what Claude Code uses), and the page checks again before navigating. So an app that
    wants its code on a scheme of its own (`cursor://`) cannot sign in.
  - **The approval page can live at another address than everything the assistant calls**
    (`OAUTH_AUTHORIZATION_ORIGIN`, or `OAUTH_AUTHORIZATION_PORT` when only the port
    differs), because only the athlete's browser loads it. That lets a
    server publish `/mcp`, `/oauth/token` and the two discovery documents while the
    dashboard, and every page that takes a password, stays private. `/oauth/authorize`
    redirects to the approval page with a relative address so the browser stays on
    whichever address it came in on.
  - **The server describes itself by the address the request arrived at** (`public_origin`:
    `X-Forwarded-Proto`, `X-Forwarded-Host`, `Host`), read without asking whether the peer
    may set them. In Docker the peer is the bridge gateway, never loopback, so uvicorn's
    own proxy handling trusts nothing and would say `http`. A caller who lies gets
    documents describing the wrong server and nobody else does (they are `no-store`);
    nothing is decided on that address. `PUBLIC_URL` overrides it.
  - **Checked against claude.ai on 2026-11-27**, with a build of this branch behind
    Tailscale Funnel (443) and tailnet-only Serve (8443, the approval page). What Claude
    does: it follows the `resource_metadata` address in the 401, sends no `scope`, sends
    `resource=<the address as entered>` to both endpoints, and after connecting first
    POSTs a `server/discover` (protocol `2026-07-28`) that this server answers with its
    usual HTTP 400 for a request without a session; Claude then falls back to `initialize`.
    All its server-side calls came from `160.79.104.0/21`, a different address each time.
    Claude only connects to port 443 (its help pages say so), and a login page on a host
    with no public DNS record at all is the one arrangement not tried.
  - **Publishing only the coach works with Tailscale's per-path forwarding** (tried
    2026-11-27 on the same build: `tailscale funnel --https=443 --set-path /mcp …/mcp`, and
    the same for `/oauth/token` and the two `/.well-known/oauth-*` documents, with the
    dashboard on tailnet-only Serve). Tailscale answers every other path itself with a 404,
    and `..`, `%2e%2e` and `//` do not get out of a forwarded path. A forwarded path is a
    prefix though, so `/mcp/anything` reaches the app: the catch-all in `main.py` answers
    those with a 404 (`_NOT_DASHBOARD`) instead of the dashboard's HTML. Packaged as
    `deploy/tailscale/tailscale.yml` (see Deployment).
  - The dashboard pages are sent with `X-Frame-Options: DENY` since this: a site that could
    frame the approval page could dress up its Allow button.
  - `fastapi run` wraps long access-log lines, so a `grep` for `/oauth/authorize` in the
    container log finds nothing although the request is there.
- **Coach tokens (since 0.1.33).** `api_tokens.scope` is `full` or `coach`
  (`backend/app/token_scope.py`, whose docstring has the reasoning). A coach token is
  refused with 403 on every route that is not in `COACH_ROUTES`, and is consent-scoped
  without the `X-Consent-Scope` header. Signing in (OAuth) and the dashboard's Connect
  dialog make coach tokens; logging in and Settings, New token make full ones;
  `POST /api/auth/tokens` takes `scope`, `app.cli create-token` takes `--coach`. Things
  worth not re-deriving:
  - **The check is in `get_current_user`**, not a dependency on `api_router`: the auth
    router (`/api/auth/me`, `/tokens`, `/password`) is mounted without that router-level
    dependency, and those are the routes that matter most. Every authenticated request
    passes through `get_current_user`, so a route added later is closed to coach tokens
    until it is listed.
  - **It compares the path the matched route was registered under** (`route_path` in
    `app/route_paths.py`, e.g. `/api/plans/{plan_id}`), with the method. Nothing in that is
    shaped by the caller. Do not read `request.scope["route"].path` for it: since FastAPI
    0.137 that lacks what `include_router` put before it, and every coach token got a 403.
    List routes with `iter_route_contexts`, not `router.routes`. A router included twice
    gives its routes no path, so a coach token is refused on them. The trailing-slash twins some routes
    have (`/api/me/data-consent/`) are separate routes and are not listed.
  - **`COACH_ROUTES` is exactly what `mcp/training_mcp/services/api_client.py` calls**
    (68 method and path pairs out of 145 that take a token, 2026-12-23).
    `backend/tests/test_token_scope.py` reads that file's `self._request(…)` and
    `self._delete(…)` calls, resolves each through the app's router and compares both
    ways; it also checks that every such call is written so it can be read, and that
    nothing else in the package uses `httpx`. **A new coach tool that calls a new endpoint
    needs a line in `COACH_ROUTES`**: without it the tool works with a full token and
    answers 403 for everyone who signed in, and that test is what says so.
  - **The same test file walks every route in the app** (those that answer FastAPI's own
    "Not authenticated" without a token) and requires a 403 for a coach token on each one
    that is not listed, so the refusal is not checked on a hand-picked few.
  - **403, never 401.** A 401 at `/mcp` tells an assistant to sign in again, and the SPA
    wipes its token on one; the token is fine, it is the request that is not for it. The
    first refusal per token in six hours is recorded as `token_rejected` with reason
    `scope` (method and route in the detail), shown on the System screen.
  - **Tokens from before 0.1.33 were left as they are** (`full`), at the user's request
    on 2026-11-27 ("for now"). The migration does not narrow tokens named `Coach · …`,
    although sign-in and the Connect dialog are what produce that name, because someone
    may be using such a token for something else. Narrowing one means revoking it and
    connecting again.
  - **An older image does not run on the upgraded database at all**, so coach tokens
    cannot quietly become full ones by setting `IMAGE_TAG` back: `start.sh` runs
    `alembic upgrade head`, which stops on a revision it does not know ("Can't locate
    revision identified by 'a9b0c1d2e3f4'", tried with the 0.1.32 image on 2026-11-27;
    the container exits and nothing is served). That holds for every release with a
    migration: going back is the pre-migration dump, or the migration's downgrade run
    from the newer image first. This migration's downgrade deletes coach tokens, because
    without the column they would come out as full ones. An earlier version of this note
    claimed the opposite (older image serves and widens the tokens); the reviewer of the
    change doubted it and trying it settled it.
  - **Anything that is not `full` is treated as a coach token** in both checks
    (`!= FULL` in `get_current_user` and `get_consent_scope`), so a third kind added
    later is refused and filtered until someone decides otherwise, and a request on
    which no kind was noted is filtered too.
  - The backend's environment holds a *built copy* of `training_mcp`, which on a
    developer's machine can be older than `mcp/` (it lacked the shoe, fuel and setback
    calls on 2026-11-27 and the comparison failed for that reason alone). The test reads
    the file in the checkout (`/mcp` in the image) and only falls back to the installed
    one.
  - Checked on 2026-11-27 on a stack upgraded from the released 0.1.32 image with tokens
    already in it: those stayed full and kept working everywhere, a new sign-in and a new
    Connect token were coach tokens, all 59 tools called through `/mcp` with a coach
    token were answered (none refused), and each of the 56 listed routes was let through.
    Not yet done from claude.ai or ChatGPT themselves.
- Standalone mode remains (`cd mcp && uv run start`): stdio by default, `MCP_TRANSPORT=http`
  for its own port (8590). Env: `mcp/config/.env` (`TRAINING_API_URL`, `TRAINING_API_KEY`).
- **Coaching playbook:** `get_coaching_playbook(goal?, experience?)` serves the running-coach
  methodology any LLM client should follow before creating/revising a plan (server
  `instructions` direct models to call it). Content is plain markdown in `mcp/training_mcp/coaching/`:
  `core.md` (evidence-based principles + API mapping, always included) + `goals/<goal>.md`
  modules (`first_5k` = C25K walk/run, `5k`, `10k`, `half_marathon`, `marathon`,
  `general_fitness`). Goal files may have top-level `## Beginner/Intermediate/Advanced`
  sections — the loader returns only the requested level. Adding a goal = dropping a new
  `goals/<name>.md` **plus** adding the value to the `Goal` Literal in `tools/coaching.py`.
  Served as a tool (not an MCP prompt) deliberately: tools are the one primitive every MCP
  client supports, and content updates ship server-side with no client changes.
- **Token passthrough (multi-user):** an `Authorization` header on the incoming MCP request is forwarded to the backend as-is, so each caller acts as their own Training API user; any presented header disables the fallback (a bad token fails, never silently downgrades). With no header, `TRAINING_API_KEY` (an athlete token, not admin) is the fallback — set `REQUIRE_AUTH_HEADER=true` in the unit/env to disable the fallback once multiple users have network access to :8590. Note: FastMCP's `get_http_headers()` strips `authorization` unless included explicitly (`include={"authorization"}`).
- **Text-only tool results (2026-07-23):** every tool is wrapped with `@text_result` (`mcp/training_mcp/wire.py`) so results ship as one compact-JSON text block — no `structuredContent`, which FastMCP otherwise duplicates the entire payload into (and which made empty lists render as `{"result": []}`). New tools must add the decorator **under** `@router.tool`. **That one declares what kind of tool it is** (since 0.1.56) with `reads`, `adds`, `sets` or `replaces` from `mcp/training_mcp/annotations.py` (`@router.tool(**reads("Title"))`), and the tool gets a line in `mcp/tests/test_annotations.py`. Overwriting text, a plan or a session counts as destructive (`replaces`); setting a value that can be set back does not (`sets`). LLM-facing payload trimming lives server-side in `backend/app/workout_summary.py`: `strip_samples` (sample arrays → `samplesSummary`, segment-event pruning, float rounding; the arrays are listed in `_SAMPLE_ARRAYS`, so a series the app starts to upload gets a line there, and until it has one any top-level list of `{timestamp, value}` points is summarised under its own key) plus `downsample_timed`/`round_floats` used by the heartrate/splits endpoints; `get_training_summary` and `get_workout_heartrate` are bounded by default (`limit=52` rows / `max_samples=500`).
- **A coach tool with a `limit` goes through `up_to` in `mcp/training_mcp/cut_lists.py`** (since 0.1.58). It asks for one row more and answers `{"truncated", "items"}` when that row is there, a bare list otherwise. Give it the API's own maximum, above which the API answers 422, and add the tool to `LISTS` in `mcp/tests/test_cut_lists.py`.
- **The coach's client sends through `_send` in `api_client.py` only** (since 0.1.56). It refuses a path an argument bent out of shape, passes the server's `detail` on for every error, and puts words to a timeout. It does not reuse connections, on purpose.

## Deployment

Managed via Docker Compose. The backend container auto-runs migrations on startup.

**Releases (since v0.1.0, 2026-07-23):** the version's single source of truth is `backend/app/version.py` (`pyproject.toml` reads it via hatchling; surfaced at `/api/health` and the admin System screen as `appVersion`). Cutting a release = bump it + CHANGELOG entry + `git tag -a vX.Y.Z` + push — the Docker workflow then publishes GHCR images tagged `X.Y.Z` and `X.Y` alongside `latest` (which tracks `main`). Compose pins via `IMAGE_TAG` in the root `.env` (default `latest`). SemVer with the 0.x caveat: breaking changes bump the minor. The workflow builds main one push at a time, and only main sets `latest` (`flavor: latest=false`, since 0.1.56): side by side, an earlier commit's build could finish last and take `latest` back. A push that is overtaken while it waits gets no image.

**Dependabot moves patch and minor versions weekly** (`.github/dependabot.yml`), in the lock files only for Python. fastmcp, mcp, starlette and every major version are raised by hand. FastAPI and SQLAlchemy come as a pull request each: read their release notes, since their minor versions change behaviour.

**FastAPI's OpenTelemetry support is off in `main.py` on purpose** (since 0.1.60): variables in the environment could otherwise switch it on, and SECURITY.md says there is no telemetry.

**A Postgres that is not Compose's own (since 0.1.53, 2026-12-22):** hosted databases and hosting platforms differ from the Compose setup in four ways, each handled at start-up. Things worth not re-deriving:
- **They hand out `postgresql://`** (`postgres://` turns up too). SQLAlchemy reads the first as psycopg2, which is not installed, and does not know the second. `Settings._psycopg_driver` (`app/config.py`) rewrites both to `postgresql+psycopg://`, once, so `migrations/env.py`, the engine, `db_host` and `backup.py` all see one value; an address that names a driver is left alone and the query (`?sslmode=require`) is kept, which `backup._pg_uri` passes on to `pg_dump`. Tests that patch `settings.database_url` bypass the validator (no `validate_assignment`); they pass a psycopg address anyway.
- **`migrations/env.py` doubles `%`** before `set_main_option`: Alembic's config is a ConfigParser, and a percent-encoded password (`p%40ss`) failed with "invalid interpolation syntax".
- **`start.sh` waits up to 90 s for the database** (`python -m app.db_wait`), through `get_settings().db_uri` so the rewrite applies, and never fails itself: when time is up `alembic upgrade head` shows the error. Compose has `depends_on: service_healthy` and never waits here.
- **With `BOOTSTRAP_ADMIN_PASSWORD` set, a failed bootstrap stops the start** (without it, it is logged and the server starts, as before). `cmd_bootstrap` returns normally in every usual case (made, password set, already has one, deleted admin with another admin present); it exits non-zero on a database error, and when the named account is an ordinary one with a password and no admin has one, the one normal-looking path that left setup open (`tests/test_setup.py`).

`start.sh` ends in `exec` (since 0.1.56), so the server is the container's first process and gets the signal from `docker stop`; anything added after that line never runs.

**Server-managed backups (since v0.1.1):** `backend/app/backup.py` — nightly `pg_dump` at `BACKUP_TIME` (container time) into `BACKUP_DIR=/backups`, keeping `BACKUP_KEEP`; a catch-up dump after downtime; a pre-migration dump on startup when migrations are pending (`python -m app.backup pre-migrate` in `start.sh`, warn-don't-block; "pending" means the database's revision is one this version has and is not its head: a revision it does not have is a database from a newer version, which `alembic upgrade` then refuses in a restart loop, and a dump per restart would prune the real pre-upgrade one, as versions up to 0.1.38 did); and `POST /api/admin/backup` behind the System screen's "Back up now". **This deployment disables all of it** — `docker-compose.override.yml` sets `BACKUP_ENABLED=false` and keeps the NAS mount `:ro`, because the host's `training-api-backup.timer` remains the canonical backup path here. Since 0.1.56 a pre-migration dump carries the revision it was taken at in its name, and when the newest two dumps are both of the same revision the next one replaces the newest (`_repeated`), so a restart loop on a failing migration cannot prune the nightly dumps; the first of the series always stays.

**The image's `pg_dump` is PostgreSQL's client 18 from PGDG** (since 0.1.53, 2026-12-22), PostgreSQL's own apt repository, not Debian trixie's 17 (`backend/Dockerfile`). `pg_dump` refuses to dump a server of a newer major version than its own, and Render and Railway default to Postgres 18, so with 17 a server there could not back itself up. **The client's major version has to be at least the newest Postgres anyone runs the server on**: Postgres 19 (released 2026-11-19) on a platform means raising `PG_CLIENT_MAJOR` in the Dockerfile. Only that one client package is installed, never the `postgresql-client` metapackage (it follows PGDG's newest version) or Debian's client beside it: `pg_dump` on `PATH` is Debian's `pg_wrapper`, which with no local cluster runs the newest client under `/usr/lib/postgresql/`: with one installed, that is the one. The build stops when `pg_dump --version` reports another major. The repository key is the one Debian's `postgresql-client-common` ships at the path the PGDG wiki uses (byte for byte the key on postgresql.org), and the suite is `$VERSION_CODENAME-pgdg` from `/etc/os-release`, so it follows the base image to the next Debian. A plain dump by `pg_dump` 18 of a Postgres 16 database differs from `pg_dump` 16's only by `SET transaction_timeout = 0;`, the one error line the README's restore names (statistics are dumped only with `--statistics`). Checked on 2026-12-19 with Homebrew's 16.16 and 18.7: `python -m app.backup now` against 16 and 18, the README's restore into an empty database and into one holding data with every table's rows equal, the server started on each. The dev Mac has no Docker, so the image is tried in CI: `.github/workflows/image-check.yml` builds it, without publishing it, on a pull request that touches the Dockerfile, `.dockerignore` or `app/backup.py`, for amd64 and arm64, and has the built image back up a Postgres 16 and a Postgres 18. `docker-publish.yml` builds only on main and tags.

```bash
docker compose up -d --build     # Deploy changes
docker compose logs -f backend   # Check logs
```

**Built-in HTTPS (`deploy/https/caddy.yml`, unreleased after 0.1.18):** an add-on compose
file enabled with `COMPOSE_FILE=docker-compose.yml:deploy/https/caddy.yml` + `DOMAIN=` in
`.env` (override files with `!override`, same pattern as `deploy/demo`; not compose
profiles, because a profile cannot change the `app` service's ports). Things worth not
re-deriving:
- **Caddy does NOT share the app's network namespace** (`network_mode: service:app`),
  tempting as it is (the API would see a loopback peer and trust `X-Forwarded-For` with no
  config). Tested: when the app container restarts on its own — crash, `docker restart` —
  the sidecar is left in a dead namespace and the site stays down until someone restarts
  the sidecar; a plain `docker compose up -d` does not fix it. Any future sidecar
  (Tailscale, cloudflared) has the same problem.
- **Client addresses come from uvicorn's proxy-header handling, not app code**:
  `client_ip()` and slowapi both read `request.client.host`, which uvicorn rewrites from
  `X-Forwarded-For` only for peers in `FORWARDED_ALLOW_IPS` (default: loopback only). The
  Caddy file sets `*`, which is sound only because the same file makes port 8001
  loopback-only; the two settings must stay together.

**Tailscale add-on (`deploy/tailscale/tailscale.yml` + `serve.json`, since 0.1.30):** enabled with `COMPOSE_FILE=docker-compose.yml:deploy/tailscale/tailscale.yml`.
A `tailscale/tailscale` container that is a tailnet device of the server's own, with two
entrances on one name: 8443 for the tailnet (everything) and 443 through Funnel (the
coach's four paths only). Things worth not re-deriving:
- **What is public is the list in `serve.json`**, which Tailscale applies itself
  (`TS_SERVE_CONFIG`; `${TS_CERT_DOMAIN}` in it is filled in by the container, so no name
  is written down). Every other path gets Tailscale's own 404. A path there is a prefix,
  which is why `main.py` refuses `/mcp/…` and friends instead of serving the dashboard.
  A new endpoint an assistant has to call needs a line in that file.
- **No hostname is configured anywhere.** The add-on sets `OAUTH_AUTHORIZATION_PORT=8443`,
  from which the server derives both directions: the approval page is the requesting
  host on 8443 (`approval_origin`), and the coach's public address shown in the
  dashboard's Connect dialog is the dashboard's host without the port
  (`coach_url_for_dashboard`, served as `coachUrl` in `/api/config`). The discovery
  documents themselves are never rewritten: asked on 8443 the server describes the 8443
  entrance, or a client on the tailnet would be told a resource address that is not the
  one it was given.
- **What a new person's device needs is said in the dashboard, from the address alone**
  (`frontend/src/lib/reach.ts`): a Tailscale address, a private one, or a name, which is
  left alone because a public name asks nothing of anybody and cannot be told apart from
  one that only resolves on a VPN. A link to a server a device cannot reach opens no
  page at all, so the invite dialog is the only place this can be said. The approval
  page's address is served as `coachSignInOrigin` in `/api/config`
  (`sign_in_origin_for_dashboard`); it is the dashboard's own unless `PUBLIC_URL` or
  `OAUTH_AUTHORIZATION_ORIGIN` says otherwise, and only then do the invite and Connect
  dialogs name it and try it from the browser. The app has the same test of what a
  Tailscale address is (`ServerReach.swift`): change the two together.
- **It is its own container on the compose network, not a sidecar in the app's network
  namespace**, for the reason given for Caddy above; `serve.json` proxies to `app:8001`.
  It runs Tailscale's userspace networking (the image's default), so it needs no
  `NET_ADMIN` and no `/dev/net/tun`; Serve and Funnel work in that mode.
- **Same pair of settings as the Caddy file**, for the same reason: port 8001 on the
  host's loopback only, and `FORWARDED_ALLOW_IPS=*`. Tailscale overwrites a forged
  `X-Forwarded-For` (checked), so the audit trail showed the real public address for a
  Funnel caller and the 100.x address for a tailnet one.
- **Joining the tailnet needs no auth key**: without `TS_AUTHKEY` the container logs a
  login link. The device's identity is in the `tailscale_state` volume.
- ⚠️ **The image's own start-up (`containerboot`) gives a person 60 seconds to use that
  link**, then exits with "tailscale up failed: context deadline exceeded"; the restart
  makes a new node key and a new link. A link approved late signs in the *old* key: the
  tailnet gains a dead device by the chosen name and the next real one becomes
  `<name>-1`. 0.1.30 shipped with this, because the one test of the link flow was
  approved after 51 seconds; it failed on first real use. Since 0.1.31 the service's
  `command` signs in first with a plain `tailscaled` + `tailscale login` (no time
  limit), only when the state says `NeedsLogin` and there is no `TS_AUTHKEY`, and then
  `exec`s containerboot. Not `tailscale up` for that step: on a node that containerboot
  has already configured it refuses to run without all the flags containerboot used.
- Funnel has to be allowed for the device by the tailnet's policy (`funnel` node
  attribute) and HTTPS certificates enabled; without Funnel the tailnet entrance still
  works. A new Funnel name is found by scanners within a minute of its certificate.
- Tested 2026-11-27 with the repo's own compose file plus the add-on on the dev Mac: a
  whole sign-in through the two entrances with curl (Claude's real client document,
  token, tool call), and the public side probed for everything else. Not repeated from
  claude.ai itself with the container in the path; the same server build was, behind
  host Tailscale.
- With Tailscale already on the host (ardencore), the add-on's device is a second,
  separate one: the host's own Serve entries keep working, since they point at
  `127.0.0.1:8001`, which stays published.

**Railway and Render (since 0.1.54; written 2026-12-18, cut down 2026-12-22):** offered as an option for others and marked in the README as community-supported and not tried; the maintainer runs neither. `render.yaml` at the repository root is a Render Blueprint, set up from a fork, and `deploy/railway/README.md` is the recipe for a Railway template, which only a Railway account can create. **Neither has a button in the README until somebody has deployed it once** (Render's would be `https://render.com/deploy?repo=…`): a click costs a stranger about $16 a month and puts their health data there. When one has been tried, the README's note on that platform goes too. What the server itself does for a hosted database is in the section above. README "Hosting on Railway or Render" is what users read. Things worth not re-deriving:
- **The image tag is `0.1` in both**, not `latest` (unreleased `main`) and not an exact release: it follows the patch releases the README calls always safe, works from the first 0.1.x that has the rewrite whatever it is numbered, and leaves the file alone until a 0.2. Render never pulls a new image by itself ("Image-backed services do not automatically redeploy"; every deploy re-pulls the tag). Railway offers image updates, and applies them on a schedule when the user switches that on; how it reads `0.1` was not tried. It sends template updates only for templates built on a repository.
- ⚠️ **`render.yaml` may be live on other people's servers.** Blueprints follow later pushes to their file by default (Auto Sync). The README has people fork, so a change here reaches them when they update the fork; a Blueprint made from a deploy link would presumably follow this repository itself (Render's docs do not say). A change here, the tag to `0.2`, a plan, the disk, can therefore reach running services. Change it knowingly, at a minor bump, and say so in the CHANGELOG. `generateValue` only fills a variable that does not exist.
- **Postgres 16 on both, pinned.** It is what Compose installs run, so a dump moves between the two. 18, the default on Render and in Railway's database template, is backed up too since 0.1.53. Unpinned, a platform's move to 19 would break every backup until the image's client follows.
- **`PORT=8001` on both:** `start.sh` ignores `PORT` and listens on 8001; the variable tells the platform where to send requests (Railway also health-checks the port in `PORT`).
- **`WEB_CONCURRENCY=1` on Render.** Render sets it on web services made after 2025-12-08, by the plan's CPUs: 1 on the Blueprint's `0.5c-512mb`, 2 on `2c-4g` ([its env var docs](https://render.com/docs/environment-variables)), so the variable is there for whoever moves to a bigger plan; uvicorn starts that many processes when `fastapi run` gets no `--workers` (checked: 2 gave two server processes). The coach's MCP sessions (FastMCP is stateful by default), the rate-limit counters, the auth-event throttles, `RunEffortsMemo` and the backup and plan-start loops are each per process. A session landing on the other worker did not show on macOS, where every request reached one worker; nothing here is built for two.
- **`FORWARDED_ALLOW_IPS`: unset on both.** uvicorn with `*` takes the leftmost `X-Forwarded-For` entry; with a list it walks from the right past trusted hops. Render reportedly keeps a client-sent header and adds the real address after it (its feedback board, 2021 and 2024, not its docs; its DDoS article tells Express to trust one hop), its own FastAPI article says never `*`, it publishes no load-balancer ranges, and any service in the same workspace and region can reach any port over the private network. Unset costs one login bucket for everybody and Render's addresses in the audit trail; whoever logs `request.client.host` on a real Render service and finds a stable private range could list it instead, which gives the right address (the walk from the right, checked below). Railway's staff say in its forum (2026-10-04, 2026-11-18) that the edge overwrites `X-Forwarded-For`, `X-Real-IP`, `X-Forwarded-Proto` and `X-Forwarded-Host`; its documentation names only `X-Real-IP`, one user reported a forged `X-Real-IP` getting through (2026-09-12), and `*.railway.internal` traffic skips the edge. A first draft set `*` on Railway; the review on 2026-12-18 took it out: with `*` a wrong guess means unlimited password guessing through the login limit, and the README's own rule (never `*` while 8001 is reachable by anything but the proxy) does not hold inside a Railway project. The recipe's forged-header check (run with `*` on a project of one's own) is the condition for adding `*` to the template, in the same change as the button.
- **No `PUBLIC_URL`:** `oauth.public_origin` reads `Host`/`X-Forwarded-Host` and `X-Forwarded-Proto` itself, whatever `FORWARDED_ALLOW_IPS` says. Railway documents both headers (`X-Forwarded-Proto` always `https`); for Render it is implied by its FastAPI article, not documented, and its forum did not resolve from here. A fixed `PUBLIC_URL` would break a domain added later. A proxy that sends `Host` alone gets `http://` addresses, which the README's check catches.
- **The admin password is generated** (Render `generateValue`, Railway `${{secret(32, …)}}` with letters and digits): on a public address the first-run setup screen is open to whoever finds it first. `cmd_bootstrap` only acts while no admin has a password, so the variable can stay after the admin changes it.
- **A disk or volume at `/backups`:** Render's needs a paid service and turns off zero-downtime deploys; Railway's Free plan allows one 0.5 GB volume in all and this needs two. The dumps sit with the same company as the database.
- `/api/health` answers 200 with `"database": "error"` when the database is down, so both health checks prove the process, not the database.
- **No `railway.json`:** config as code is read from a service's repository (both services here are images), is deprecated, new services cannot opt in, and existing files stop on 2027-01-01.
- Tried on 2026-12-18 on the dev Mac (no Docker), against Homebrew Postgres 16: the test suite; the worktree's server on fresh databases with `postgresql://`, `postgres://` and `…?sslmode=disable` addresses (`pre-migrate`, `alembic upgrade head`, `app.cli bootstrap`, `app.backup now`: a valid dump each time), then `fastapi run`, `/api/health` and a login; three proxy shapes with the peer untrusted, `*` and trusted: the OAuth documents, `/api/config` and the `/mcp` 401 gave `https://` and the forwarded host in every case where `X-Forwarded-Proto` was sent, and `http://` with `Host` alone; the audit trail took the forged leftmost address under `*` and the rightmost under a trusted list, and six logins "from" six made-up addresses all got through under `*` while the others hit 429; `render.yaml` against Render's published schema (`https://render.com/schema/render.yaml.json`); after the review, a copy of `start.sh` with a database that came up 8 s late (waited, then started), one that never came (gave up, the migration's error, exit 1), a bootstrap that could not close setup with and without the password set (exit 1; started), and a second start with the password still set (started). **Nothing was tried on Render or Railway:** no account was used, so the Blueprint, the template composer, the headers either platform really sends, Railway's reading of `0.1` and `pg_dump` against `postgres-ssl:16` are all unchecked.

This deployment has two ways in since 2026-11-27, both Tailscale:

- **The host's own Tailscale Serve, tailnet-only** (HTTPS on :8443 → `127.0.0.1:8001`, Let's Encrypt cert managed by Tailscale), which is what the iPhone app and Claude Desktop use. That hostname has no public DNS record and is not on Funnel (verified 2026-11-13 with `tailscale serve status` on the host; earlier versions of this file said Funnel).
- **The Tailscale add-on** (`deploy/tailscale/tailscale.yml`, above), as a second tailnet device of the server's own. Through Funnel it puts the coach, and only the coach, on the internet (`/mcp`, `/oauth/token` and the two discovery documents), which is how claude.ai reaches it; the same device serves everything on its port 8443 to the tailnet. The host's `.env` lists the gitignored `docker-compose.override.yml` in `COMPOSE_FILE` next to the add-on, and sets `PUBLIC_URL` to the add-on device's address, because the dashboard is also opened at the host's own name, whose port 443 belongs to another service.

Port 8001 is published on the host's loopback only since the add-on, so the plain `http://<host>:8001` no longer answers from other devices.
