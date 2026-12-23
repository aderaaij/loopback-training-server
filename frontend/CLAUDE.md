# Frontend (web dashboard)

Loaded when working in this folder. References to "above", "below" or another section may point to the root `CLAUDE.md`.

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

**`Modal` (`components/ui.tsx`) is a `<dialog>` opened with `showModal()`** (since 0.1.56);
give it its title as `label`. Anything that has to show above an open dialog is rendered
inside it: the dialog is in the browser's top layer and no z-index reaches over it.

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
