# Changelog

Notable changes to Loopback Server. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow
[Semantic Versioning](https://semver.org/) — with the usual 0.x caveat that
**breaking changes bump the minor version** until 1.0.

Each release `vX.Y.Z` is a git tag and publishes multi-arch Docker images
tagged `X.Y.Z` and `X.Y` to GHCR (see README "Releases & upgrading").
The running server reports its version at `/api/health` and on the admin
System screen.

## [Unreleased]

## [0.1.67] — 2026-12-30

A step the watch saw through to its goal no longer reads as cut short. There is
no migration.

### Fixed

- **A step that ran to its goal is no longer called cut short.** The watch can
  record a short step that ran its time as a fraction of a second less, and
  the server took that for a step ended early: the dashboard showed "Cut
  short" and the coach read `short` for it. The watch marks a step it saw
  through itself, and the server now goes by that mark for a step within 2
  seconds or 15 meters under its goal. A step ended by hand has no mark and
  reads as before.

## [0.1.66] — 2026-12-29

A workout with an effort of 0 arrives now, where the server used to refuse it.
There is no migration.

### Changed

- FastAPI and a few other libraries of the server and the dashboard are on
  their newest patch versions (FastAPI 0.168.3, Vite 8.4.5, TanStack Query
  5.108.9).

### Fixed

- **A workout with an effort of 0 is stored.** Apple Health holds an effort of
  0 for some workouts, and the server refused the whole workout for it, so it
  never arrived. Such a workout is now stored without that effort, and so is
  one with any other effort off the scale of 1 to 10. The phone app leaves
  such a figure out itself since 1.0.1; this is for phones still on 1.0 and
  for apps built on the Health SDK, which send what Health holds.

## [0.1.65] — 2026-12-28

A session the coach plans as optional is not a missed one when you leave it.
This changes the database, which happens by itself at the first start.

### Added

- **Optional sessions.** The coach can plan a session as one you may leave out,
  such as an extra easy run for a week that goes well. It is on the watch like
  any other and counts when you do it. When its day passes without it, it is
  not a missed session: the coach does not find it among the missed workouts,
  the calendar shows it as optional, and the plan counts it with the sessions
  you let go, so a plan is not kept open by one. Ask the coach to make a run
  optional; it can do that for one that is already on the watch. The schedule
  check still counts an optional session, so a week is sound when you do run
  it. The phone app goes by it from its next version; an older one still asks
  why the run was missed.

## [0.1.64] — 2026-12-25

Workouts from a file, so runs recorded without an iPhone can be in Loopback
too. There is no migration.

### Added

- **Import workouts from FIT and GPX files.** The Workouts screen has an
  **Import workouts** button that takes files from Garmin, Strava, Wahoo, Coros
  and other watches and apps, as many at once as you like, also zipped the way
  Garmin Connect hands them out. An imported workout gets kilometre and mile
  splits, charts, best efforts and training load like any other. A workout that
  is already there is not added twice, and when the phone app later sends one
  you imported, its version takes over and keeps your shoes, fuelling and plan
  link and the coach's analysis. FIT support was tried with sample files from
  several devices and not with a watch of our own, so tell us about a file that
  does not come out right.

### Changed

- The workout list shows the year on dates from other years.
- Hikes and swims are called that on the dashboard. They showed as the raw
  type.

## [0.1.63] — 2026-12-23

The coach runs on patched libraries. Nothing it says or can do should change,
and there is no migration.

### Security

- **The two libraries behind the coach are on patched versions** (FastMCP
  3.4.16, MCP SDK 1.30.0). Most of what was fixed in them is in parts Loopback
  does not use. Two things did concern it, and both needed a valid login:
  - A session at `/mcp` can only be used with the token that opened it.
  - Sessions nobody uses are closed after 30 minutes. They used to stay in
    memory until the server restarted. An assistant opens a new one, as
    it does after a server update.

## [0.1.62] — 2026-12-23

Sleep is what your watch recorded. There is no migration.

### Fixed

- **Another sleep app no longer makes your nights longer than your watch says.**
  Apps that take sitting still for sleep had those hours added to the night.
  When a watch has recorded at least three hours of a night in stages, only the
  sources with stages count for that night, in the totals and in the sleep
  times. Nights the watch did not record still come from the other app. Recent
  nights correct themselves as the phone sends them again; older ones keep
  their figures until they are worked out again with
  `POST /api/health/sleep/rederive`.

## [0.1.61] — 2026-12-23

The server keeps more of what was true at the time: the session you ran, and
the time zone you slept in. This release changes the database, which happens by
itself at the first start. Going back to 0.1.60 afterwards takes the backup
from before the upgrade.

### Added

- **A workout keeps the planned session as it was when you ran it.** Editing or
  deleting the session later no longer leaves the run's steps without their
  plan. The copy is only made when it is certain which version the watch had.
- **Nights are shown in the time zone you slept in,** for nights synced soon
  after they were slept, from now on. Earlier nights stay in your home time
  zone.
- **An illness or injury that comes back can be recorded as a relapse** of the
  earlier one, by the coach. The healthy days in between are not counted as
  ill, the plan can be moved again, and recovery is measured against the weeks
  before the first episode. The phone app does not show this yet.

### Changed

- The coach follows the long-run distances of the goal, also where they are
  more than 30% of the week. The plan check notes the share and no longer warns
  about it.
- Two libraries the server uses were updated (authlib, markdown-it-py).

### Fixed

- An access token with an extreme expiry date broke its owner's account page.
  Such a date is now refused.
- The list of workouts on the watch was refused when another account on the
  server had reported the same id.

## [0.1.60] — 2026-12-23

The libraries the server and the dashboard are built on, brought up to date.
Nothing should look or work differently. There is no migration.

### Changed

- **FastAPI, Starlette, SQLAlchemy and about eighty other packages are on
  current versions.** Security fixes for the web framework mostly come out for
  its latest versions only, and those can now be taken as they appear. The
  framework can also report requests to a monitoring service these days; that
  is switched off in the code, so the server still sends no telemetry.

## [0.1.59] — 2026-12-23

What you delete in Apple Health can go from the server too. There is no
migration.

### Added

- **The server can remove sleep and daily values that were deleted in Apple
  Health.** It takes a version of the phone app that reports them; until then
  nothing changes. Only what the phone names as deleted goes. A reading that is
  merely missing from an upload never removes anything.

## [0.1.58] — 2026-12-23

A security release, with a few fixes to what the coach and the Health screen
say. Upgrade soon if anyone you do not know can reach your server: an address
on the internet, or the coach made public through Tailscale Funnel. There is no
migration, and nobody has to sign in again.

### Security

- **A single request without an account could keep the server busy for many
  seconds,** during which nobody else got an answer. The cause was in the
  library that reads forms (python-multipart, GHSA-5rvq-cxj2-64vf), which the
  sign-in of an assistant uses. It is upgraded, and the server now refuses a
  form over 64 KB there. No data could be read or changed with it.

### Added

- The workout page shows the elevation gain the watch recorded, and the coach
  reads it as well.

### Changed

- The coach is told when a list it asked for was cut short, and how to get the
  rest. Before, ten workouts out of fifty looked like all of them.

### Fixed

- Sleep recorded without stages is no longer reported as core sleep. The Health
  screen shows it as "Stage unknown", and the coach is told what it is. To
  correct earlier nights, use "Re-upload health history" in the phone app.
- The coach no longer sees climbing in a flat kilometre. The climb per split is
  worked out from the route without the wavering of GPS altitude, for older runs
  too.

## [0.1.57] — 2026-12-23

Colour themes for the dashboard. There is no migration.

### Added

- **The app's colour themes on the dashboard, in light and dark.** Settings → Appearance has Loopback, Wild Rose, Sea, Dusk, Volt and Ink, and light, dark or whatever your device is set to. The choice is kept in the browser and does not change the phone app's. Without a choice the dashboard looks as it did. Route maps use CARTO's light tiles on a light page; a map of your own (`MAP_TILE_URL`) stays as it is.

## [0.1.56] — 2026-12-23

Several additions for athletes and a long list of fixes. There is no migration.

### Added

- **Download your own data.** Settings → Your data gives every athlete a zip
  with everything stored for them: workouts with their samples, a GPX file per
  route, spreadsheets of workouts, daily health and nutrition, and their
  plans, notes, shoes, setbacks and fuelling. Also as `GET /api/me/export`.
  The file shows where you live and is not encrypted, so keep it somewhere
  private. Refused for coach tokens and read-only accounts.
- **Interval sessions, step by step.** The workout page shows a structured
  session as it was planned and as it was run, and whether each rep was inside
  its target. The coach reads the same through `get_workout_activities`, whose
  description also had the numbering of steps wrong.
- **The last week against your usual.** The Health screen shows your own usual
  range behind resting heart rate and HRV, and has charts for breathing rate,
  blood oxygen and wrist temperature. The coach reads the same comparison with
  `get_metrics_vs_usual` instead of averaging raw days itself. It is a
  description, not a readiness score.
- **When you slept.** The Health screen has a chart of falling asleep and
  waking up per night, with your usual times and how much they vary. The coach
  reads the same with `get_sleep_nights`. Times are in your home time zone,
  also for nights on a trip.
- **Data received.** Settings shows, per kind of data, since when it arrives,
  the latest day, and on how many of the last 30 days there was any, so a
  permission that was switched off does not go unnoticed for weeks. Also as
  `GET /api/me/data-coverage`.
- **A finished plan shows how it went.** Its page on the dashboard has the
  totals, a bar per week, start against end, what became of each goal,
  setbacks and your wrap-up, with your coach's review below. You can remove
  the review there.
- **More on the workout page:** heart rate one and two minutes after the end,
  the workout's VO2 max, the pair of shoes, and what was taken on the way.
- **The coach's tools say what they are.** They carry a title and the MCP
  hints (read-only, destructive, repeatable), so an assistant can tell reading
  your runs from deleting one when it decides what to ask you about.
- **The coach sees more of the plan from the start of a conversation:** its
  races, how far along it is and whether it is ready to wrap up.
- An edit or delete for a workout that is neither in the queue nor on the
  watch is answered with a warning.

### Changed

- **The dashboard opens faster.** The first page needs about half as much, and
  only the language you use; the other screens follow in the background. The
  server also compresses its scripts, styles and large answers itself, for the
  phone app as well: files are about a quarter of the size over https (a third
  over http), large answers a fifth or less.
- **A time sent without a UTC offset is read in the athlete's time zone** when
  it is a planned session's, and a `scheduledDate` that is not a date is
  refused.
- **The training calendar answers for at most two years at a time.**
- **The coach reads at most 120 days of health metrics at a time** unless it
  asks for more, and loads slightly smaller tool descriptions.
- A plan can no longer end before it starts, and an illness or injury can no
  longer start in the future.
- Dialogs in the dashboard close with Escape, keep the keyboard inside and
  give focus back when they close. Form fields and filters are named for
  screen readers. The members list and the coach notes fit a phone screen.
- Recomputing sleep over a long history is much faster.

### Fixed

- **One planned session could keep the whole queue off the phone.** A session
  whose time has no UTC offset no longer does, and sessions already stored
  that way load again. The coach can no longer queue or edit one with a time
  the phone cannot read.
- **Planned sessions keep their state, their date and their order.** A skipped
  or completed session no longer returns to the watch when an older app build
  confirms it; a date sent next to a session's composition also changes the
  date the watch uses; deleting a workout reopens the planned session it
  counted for; the pages of the queue hold every session once, in the order
  they were sent; and queueing no longer fails after the sessions are stored
  when the schedule check cannot read one.
- **Going on with a plan after an illness or injury.** A relapse no longer
  plans the same sessions twice, and deleting a setback and logging it again
  no longer moves the plan a second time. A session that is planned again
  keeps its fuelling plan, and an edit the phone had not picked up keeps its
  new name and date. A run done on the day you choose is planned again with
  its week. A session the coach took out no longer comes back, and sessions
  brought forward after the plan had moved are no longer lost at the next
  illness. The coach is no longer asked to sort out a plan that does not
  exist, and hears when the plan runs into a next block that has already
  started.
- **Requests that arrive at the same moment.** A run, a watch snapshot, a
  change of default shoes or a fuelling list sent twice at once no longer
  fails or is stored twice. An upload no longer undoes a plan link or a pair
  of shoes set by hand while it was coming in, and an athlete's reason for a
  run that differed from its plan is no longer lost to a second comparison.
  Workouts that trade planned sessions at once are all linked.
- **Two uploads of sleep at once could store half a night,** and two
  overlapping uploads of health metrics or nutrition could fail with a 500. An
  athlete's uploads of daily data are now handled one after the other.
- **Changes to a plan that arrive together are all kept.** Strength sessions
  the coach added, moved or removed at the same time could be lost silently.
  Wrapping up a plan with a double tap no longer saves your feedback twice.
- **Many requests at once no longer make the server stop answering for 30
  seconds,** and after a restart of the database the first requests no longer
  fail.
- **The API answers in UTC whatever time zone the database is set to,** and
  reads a time without a zone as UTC. On a Postgres that is not in UTC,
  timestamps used to come back in its own zone.
- **Stopping, restarting and upgrading the container** no longer takes 10
  seconds and no longer kills the server mid-request.
- **Backups:** a stuck `pg_dump` is stopped after 10 minutes without output,
  leftovers of an interrupted backup are removed, a full disk is reported as
  such, a migration that keeps failing no longer pushes the nightly dumps out,
  and `BACKUP_TIME` holds when the clocks change.
- **What the database cannot store is refused with a 422 that says so,** on
  every route and on the login too. Text with a NUL or half of an emoji,
  `NaN` inside free-form data, numbers too large for their field, overlong time
  zone names and an impossible page number used to end in a 500. A workout,
  planned session, check-in or coach note dated at the edge of the calendar is
  refused too; once stored, it made every list it was on fail. A workout uploaded with a distance or duration that is not a number
  is stored without that figure and no longer empties the weekly totals.
- **One oddly written plan no longer takes the others down.** A strength
  schedule of an unexpected shape made the plan list, the calendar and the
  plan check fail for all your plans. Queueing a session with an unexpected
  shape no longer reports an error after saving it, and weekly limits the
  coach wrote as text are now checked.
- **Two admins deactivating each other at the same moment** can no longer
  leave the server without an admin, and creating the same username twice at
  once is refused properly instead of failing with a 500.
- **The dashboard shows the phase a plan is really in.** It reads the weeks
  the coach gave each phase, as the phone app does, where it used to divide
  the plan evenly over its phases. Phase weeks read "W1–3", and week numbers
  no longer move on the evening before for athletes west of Greenwich.
- **After an upgrade the browser asks for the new dashboard right away,** where
  it could keep showing the old one, and a tab left open during the upgrade
  loads the new version by itself when it needs to. Scripts, styles and fonts
  are kept by the browser and not downloaded again.
- **The dashboard updates right after a change:** a deleted workout leaves the
  list, and signed-out sessions leave Settings. When something cannot be
  deleted, revoked or saved, it says why. "This month" on the workouts page is
  the current month, the average pace over a run's splits counts a short last
  split for its length, and editing a coach note no longer moves its expiry
  date a day for people west of Greenwich.
- Days without data show as a gap on the Health charts. Before, the days
  around them closed up.
- The workout page says that the effort estimate comes from the watch, not
  from the coach, and a strength session's routine is no longer labelled Hevy.
- **The coach is told when something went wrong:** when a change to a session
  did not reach the watch, why something was not found, and that a change
  without an answer may still have been saved. It finds gym sessions when it
  asks for "strength", refuses to work with a half marathon in "1:45" minutes,
  and no longer logs fuelling twice when it retries a list that was partly
  refused.
- **The coach no longer forgets what is still ahead.** It starts a
  conversation with the notes of the last 60 days, so a trip you mentioned
  three months early was gone by the time it came. A note that has yet to
  expire now stays with it, however old.
- The coach is told today's date when it connects, not the day the server was
  last started.
- The coach reads a run's humidity as 56% where the watch's own notation made
  it 5600%.
- The `latest` image no longer goes back to an older commit when two changes
  are merged shortly after each other.

### Security

- The dashboard only runs scripts that come from the server itself.

## [0.1.55] — 2026-12-22

A security release. Upgrade soon if anyone you do not know can reach your
server: an address on the internet, or the coach made public through
Tailscale Funnel. On a private network or tailnet only the people on it could
have used what is fixed here. There is no migration, and nobody has to sign
in again.

### Security

- **Requests of any size were read before the server looked at who sent
  them.** Someone without an account could make a server run out of memory.
  This also holds for servers that publish only the coach. A request without a
  token, or with a coach's or read-only account's token, now stops at 1 MB,
  and an athlete's or admin's own at 16 MB, several times the largest workout
  the phone app sends. A refusal at that ceiling is written to the server's
  log.
- **Changing a password now closes every other session, whatever they are
  doing at that moment.** A session that was open elsewhere could, with the
  right timing, leave itself a way back in. This matters if you changed your
  password because someone else was in your account. If you did, look through
  Settings → Devices & tokens, and as an admin through the list of users, for
  anything you do not recognise.
- **The limit on sign-in attempts could be avoided over IPv6,** which made
  guessing passwords easier. It now counts by network. Trying to guess the
  current password from a session that is already signed in is limited too,
  per account.
- **How long a refused sign-in took told whether the username exists.** It now
  takes the same time either way.
- **Many sign-ins at once no longer weigh on the server.** Only a few
  passwords are checked at a time. When too many are waiting, a sign-in is
  told to try again in a moment, and everyone already signed in goes on as
  usual.
- **The coach could read VO2 max from some older workouts without being shared
  Body data.** This affects workouts uploaded before the server had a field of
  its own for it, for athletes who have Body switched off.

### Fixed

- A password with a character that cannot be stored is refused with a message
  instead of a server error.
- Making a QR code for the phone while the password was being changed could
  end in a server error.
- The dashboard's sign-in page no longer calls a password wrong when the
  server was too busy to check it.

## [0.1.54] — 2026-12-22

### Added

- **Going on with a plan after an illness or injury.** A plan's weeks count
  from its start date, so two weeks ill used to mean coming back two weeks
  further into the plan. `GET /api/setbacks/{id}/plan-return` now says how the
  plan can go on once a setback is closed, and `POST` carries out the choice:
  continue from the week the athlete fell ill in, go back one more week, or
  keep the dates. The first two move the phases, the end date and the sessions
  on by whole weeks, plan the lost weeks' sessions again and leave up to two
  easy weeks before them for the coach to fill. The weeks already run keep
  their numbers. With a race still ahead the plan stays as it is and the coach
  is told what the athlete chose. The coach has the same through
  `get_plan_return_options` and `return_to_plan`, and its playbook now says
  not to resume at the calendar week.
- **Instructions for hosting on Render or Railway.** For someone without a
  machine of their own to run the server on. `render.yaml` at the repository
  root is a Render Blueprint, and `deploy/railway/README.md` lists what to
  set in a Railway project: the published image of the 0.1 line, Postgres 16,
  a disk for the server's own backups and a generated admin password, so the
  first-run setup screen is never open on a public address. The README's new
  section says what each costs, why their free plans do not fit, and what to
  check after the first deploy. Neither setup has been tried on the platform
  itself yet, and the section says so.

## [0.1.53] — 2026-12-22

### Changed

- **With `BOOTSTRAP_ADMIN_PASSWORD` set, the server does not start when the
  admin cannot be set up.** The variable is there so that the first-run
  setup screen is never open, which matters most on a public address, but a
  failed bootstrap used to be logged and the server started anyway, setup
  screen and all. It now stops instead, and also when the name in
  `BOOTSTRAP_ADMIN_USERNAME` belongs to an ordinary account with a password
  of its own while no admin has one, which bootstrap does not take over.
  Without the variable nothing changes, and the usual starts (admin made,
  password set, admin already has one) pass as before.

### Fixed

- **A plain `postgresql://` or `postgres://` `DATABASE_URL` works.**
  Railway, Render and most hosted databases hand out such an address, and the
  server did not start with one: SQLAlchemy took it to mean the psycopg2
  driver, which is not installed, and does not know `postgres://` at all. It
  is now read as `postgresql+psycopg://`, with `?sslmode=require` and other
  parameters kept, and the backups turn it back into an address `pg_dump`
  reads. An address that names a driver is left as it is. Compose installs
  are not affected: their address already names the driver.
- **A database password written percent-encoded works.** Hosted databases
  write a password with characters such as `@` or `/` percent-encoded in the
  address (`p%40ss`), and the migrations stopped on it at start-up ("invalid
  interpolation syntax"), so the server did not start.
- **A database that is still starting no longer stops the first start.**
  Compose waits for Postgres before it starts the server; Railway and Render
  do not, and on a first deploy the migrations could reach a database that
  was not up yet and stop the container. Start-up now waits up to 90 seconds
  for the database to answer, then carries on as before.
- **Backups of a database on Postgres 18.** The image's `pg_dump` is now
  version 18, from PostgreSQL's own package repository; it was Debian's
  version 17. `pg_dump` refuses to dump a server of a newer version than its
  own, so a server whose database ran Postgres 18, the default on Render and
  Railway, could not back itself up: the nightly dump, the one before
  migrations and **Back up now** all failed, with an error naming the two
  versions. Postgres 16, 17 and 18 are backed up now; a newer Postgres than 18
  still is not. Nothing changes for an install on the compose file's Postgres
  16: a dump from the new `pg_dump` restores with the same steps (README
  "Backups"), with the same one expected line of output about
  `transaction_timeout`.
- **The phone's QR button, named as it reads in Portuguese.** The dialog that
  connects the phone told a Portuguese reader to tap "Scan QR code"; on a
  phone set to Portuguese the button reads "Ler código QR", and the dialog
  now says so.
- **A plan's races in Portuguese.** The race lines among a plan's goals,
  new in 0.1.51, were the three texts still in English in Portuguese. A race
  is a "prova" there ("Prova A", "Prova B"), since "corrida" already means a
  run on the dashboard, and Portuguese is complete again.

## [0.1.52] — 2026-12-21

### Added

- **What a race aims for.** Each race on a plan read now carries its
  distance (metres), its goal time (seconds) and its goal pace (seconds per
  km), read from the race goal's optional `distance` ("half_marathon",
  "10k", "15k"…), `target_time` ("1:55:00") and `target_pace` ("5:27/km");
  without a pace of its own, the pace is worked out from the time and the
  distance. Each is null when the race goal doesn't say. The coach's
  `create_plan`, `get_plan` and playbook say how to write them; the phone
  app shows them with the race countdown.

## [0.1.51] — 2026-12-21

### Added

- **A plan's races.** A race is a goal of the plan:
  `{"type": "race", "name", "race_date", "priority": "A"|"B"}`, "A" the race
  the plan builds to, "B" a race on the way. Plan reads list the plan's races
  (`races`: name, date and priority, soonest first, past ones too), read from
  race goals and from the places older plans wrote a date (`goals.race_date`,
  `race_date` next to the goals, `goals.tune_up_races`); with nothing marked
  "A", the plan's last race is the one it builds to. The dashboard shows each
  race on a line of its own among a plan's goals, with its date and whether it
  is the A or a B race, also for a plan that wrote its race the older way,
  whose goals it did not show at all before.

- **The rest of the dashboard in Portuguese.** After the everyday screens,
  the others go through the translation layer and are translated: Plans and
  a plan's page, Coach notes, Health with the nutrition cards, the welcome
  and invitation pages, the page where an assistant is approved, the dialogs
  that connect the phone and the coach, and the admin's Users and System
  screens. Portuguese is complete with this. A note's kind is translated
  wherever it shows, and the numbers on these screens follow the language.
  The note that goes out with an invitation link is written in the language
  of the admin who sends it. Sentences that were put together from parts are
  whole now, so a few read slightly differently in English: counts take
  their singular ("1 plan", "1 day"), and the activity feed on System no
  longer glues its lines together. Text the server or the coach wrote stays
  as it was written, and a token made for the coach keeps its English name.
- **The rest of the dashboard in Dutch and Spanish.** The screens that went
  through the translation layer for Portuguese are in Dutch and Spanish too:
  Plans and a plan's page, Coach notes, Health with the nutrition cards, the
  welcome and invitation pages, the page where an assistant is approved, the
  dialogs that connect the phone and the coach, and the admin's Users and
  System screens. Both languages are complete with this. Words follow the
  phone app's where both have them (schema, sessie, coach in Dutch;
  entrenador, carrera, sesión in Spanish), and the button on the phone's
  sign-in screen is named as the app shows it ("Scan QR-code", "Escanear
  código QR"). The buttons and pages of Claude and of Tailscale's admin
  console keep their English names, as those products show them.

### Changed

- **The coach writes a race as a goal.** Its playbook asked for
  `goals.race_date`, which made `goals` an object, while the phone app, the
  dashboard and the plan summary read goals only as a list, so every goal of
  such a plan went unseen. The coach's tool texts now ask for a race goal, and
  the schedule check's taper rule reads the plan's A race, which it missed
  when the race was written as a goal of the list.

## [0.1.50] — 2026-12-17

### Added

- **Which app you log strength in.** An athlete can say which app they log
  strength training in, Hevy for now, or that they use none
  (`GET`/`PUT /api/me/strength-app`). The coach is told in the plan context
  (`strength_app`, `strength_hint`): Loopback holds a strength session's
  time, energy and heart rate, the exercises, sets and weights are in that
  app, to be read through its own connector in the same assistant, and
  without one nothing is made up. Loopback never calls the app.
- **A strength workout's context.** `GET /api/workouts/{id}/context` names
  the planned strength sessions a strength workout counts for
  (`strength_sessions`, by the calendar's own rule), and, for a workout from
  the athlete's strength app, that app's id and title for it
  (`strength_app_workout`), by which the coach finds the session there.

### Changed

- **The coach no longer assumes Hevy.** Its tool descriptions and playbook
  told every coach that strength means Hevy and that routine ids come from
  Hevy's connector. They now speak of the athlete's strength app and point at
  the plan context for which one. On upgrade, an account that already has a
  workout from Hevy is set to Hevy, so its coach is told what it was told
  before; every other account starts with no app chosen.
- The coach no longer reads a strength workout without a queued session as
  an unplanned run, and its analysis of a workout can be about a strength
  session too.

## [0.1.49] — 2026-12-17

### Changed

- **A block built ahead of time starts on its start date.** A plan the coach
  created as "upcoming" now becomes the active plan by itself on its start
  date (the athlete's own day), once no other plan of its activity is still
  running; a plan whose end date has passed does not hold it back. Completing
  the previous block starts it at once. Until now it stayed "upcoming" until
  the coach was asked to start it, and nothing asked: the phone app then had
  no active plan to match finished runs to, called the block "Already
  underway" when the previous one was completed, and the dashboard listed it
  under Past. The check runs after every change to a plan and once an hour.
- The coach's `update_plan` can move a plan's start date (`start_date`),
  which is how it holds a block back now.

## [0.1.48] — 2026-12-15

### Added

- **The everyday screens in Portuguese.** Overview, Workouts, a workout's
  detail, Calendar and the watch queue go through the translation layer and
  are translated to Portuguese, with the plan-complete banner and its dialog.
  Portuguese also catches up on what landed in English meanwhile: the time
  zone setting, the coach's analysis, best efforts, training load and the
  counted texts on the nutrition cards. The calendar takes the names of
  months and weekdays from the language ("Dezembro de 2026", "S T Q Q S S D"),
  and the numbers on these screens follow it too ("63,1 kg"). The names of
  activity types and the status on a pill (pending, completed, planned) are
  translated wherever they show, the Plans screens included. Text the server
  or the coach wrote stays as it was written.
- **Dutch catches up.** Everything the dashboard translates so far is now in
  Dutch too: the menu, Settings and the connect cards, and the everyday
  screens above. Words follow the phone app's Dutch (run, training, schema,
  coach), and where Dutch speakers use the English word it stays English
  (token, feedback, setup).
- **Spanish catches up.** The everyday screens above and the plan-complete
  banner are in Spanish too, so Spanish now has everything the dashboard
  translates. Words follow the phone app's Spanish (carrera, sesión,
  entrenador, parciales), and the reasons a run went differently read the
  same as in the app.

### Fixed

- **The watch queue fits a phone screen.** A card with several steps made its
  column wider than the window, which pushed the status and the delete button
  towards the edge, or off it with longer step names. A column now keeps to
  the window and a step name that does not fit is cut short.
- **A workout's figures fit a phone screen.** The row of figures at the top of
  a workout (distance, duration, pace, heart rate, energy) kept one column per
  figure at any width, so on a phone the last ones were cut off or not shown at
  all. Below 900 pixels they now sit two to a row, and a fifth takes the whole
  last row.

## [0.1.47] — 2026-12-14

### Added

- **Spanish on the dashboard.** The third translation after Portuguese and
  Dutch, covering the same ground as Dutch (the sign-in and first-run setup
  screen, the language and time zone settings, the coach's analysis, best
  efforts and training load) plus the navigation, the connect cards and the
  Settings screen. A browser set to Spanish (`es`, any region) gets it
  on its own, and **Settings → Language** offers it by name. Anything without a
  translation shows in English.

## [0.1.46] — 2026-12-14

### Fixed

- **The coach no longer gets a run's running series whole.**
  `get_workout_detail` reads a workout with `include_samples=false`, where the
  sample arrays are replaced by a short summary. Only the route, cadence and
  heart rate were on that list. A run can also carry power, speed, stride
  length, vertical oscillation and ground contact time, up to 1800 points
  each, and those were passed on as they were: several hundred kilobytes in
  one tool answer. They are now summarised like the others, under
  `data.samplesSummary` (`power`, `speed`, `strideLength`,
  `verticalOscillation`, `groundContactTime`: count, average, lowest and
  highest), and so is any other series of `{timestamp, value}` points a newer
  phone app may send. No workout from the phone app has carried these five so
  far, because the app never asked Apple Health for them; the app build that
  does needs this server version. The dashboard and
  `GET /api/workouts/{id}` without the parameter still get every array.

## [0.1.45] — 2026-12-14

### Added

- **Settings and the sidebar in Portuguese.** Settings with its dialogs (new
  token, revoke, change password, log out), the sidebar and the read-only
  banner go through the translation layer and are translated to Portuguese.
  For contributors: `tx()` takes a sentence with an element inside it, such as
  bold text, so a translation can move the words around it.
- **A pair of shoes can be picked for a run before the run.** A planned
  session can carry the pair the athlete means to wear, the way it can carry
  a fuelling plan: `PUT /api/workouts/queue/{id}/shoe` with
  `{"shoeId": "…"}` plans it, `{"shoeId": null}` takes it off, and `GET` on
  the same path reads it. The workout that counts for the session takes that
  pair when it is uploaded, in place of the default one, and counts as
  checked (`shoe_confirmed`), so nobody is asked about it afterwards. A pair
  set on the workout by hand always wins, and a run that was already
  uploaded keeps the pair it has. A retired pair cannot be planned (409),
  and retiring or deleting a pair takes it off the sessions it was planned
  on. Sessions carry the pair wherever they are read: `planned_shoe_id` on
  queue items, `plannedShoeId` on the workouts the phone fetches for the
  watch and on the calendar's runs. One new column,
  `workout_queue.planned_shoe_id`; the migration adds it and changes nothing
  else. The phone app shows the choice from build 1.0 (29).
- **The coach can plan the pair too.** `plan_shoe` puts a pair on a queued
  session or takes it off, for when the athlete says which shoes a coming
  run is for. `list_queued_workouts`, `get_pending_workouts`,
  `get_workout_context` and `get_training_calendar` show the planned pair.

## [0.1.44] — 2026-12-12

### Added

- **A plan can be looked back on.** `GET /api/plans/{id}/summary` says how a
  plan went, worked out from the workouts and daily figures already stored:
  what was done in each of its weeks, the first week against the best and the
  last, the longest run, VO2 max and resting heart rate over its days, the
  illnesses and injuries that fell inside it, and each of its goals with what
  the workouts say about it (a week's distance, the longest run and runs per
  week are measured; other goals are returned as written). Nothing is stored,
  so every plan there ever was has one. A plan stops on its end date, or
  earlier on the day it was wrapped up; one closed without a wrap-up stops
  on the day it was last changed. A plan's weeks are counted from its
  start date, as its own phases and goals count them. The phone app shows the
  summary on a finished plan from its next build.
- **The coach's review of a plan is kept on the plan.** The coach saves what
  it concluded about a block with the new `save_plan_review` tool, after
  reading the figures with `get_plan_summary` and talking them through: a
  text written to the athlete, an optional headline, and a verdict (met,
  partly, missed) on the goals no figure can answer. It is read back with the
  summary, the athlete can remove it (`DELETE /api/plans/{id}/review`), and
  plan reads carry `has_review`. `get_plan_context` now tells the coach when a
  plan that just ended, or is in its last days, has no review yet
  (`review_hint`). One new table, `plan_review`; the migration adds it and
  changes nothing else.

### Changed

- **Dutch covers the time zone setting and the nutrition averages.** The texts
  of **Settings → Calendar → Time zone** and the counted lines under the Health
  screen's nutrition charts came in 0.1.43 in English only. The training load
  card now says "training" for a workout, as the phone app and the workout's
  page do; it said "workout".

### Fixed

- **A date too far back gets a 400, not a 500, from training load and best
  efforts.** `GET /api/workouts/load` with a date in the first weeks of year 1,
  and `GET /api/workouts/best-efforts` with a `start_before` there, failed
  while working out their window and answered "Internal Server Error".
- **Best efforts no longer fail when a run is deleted while they are read.**
  The run is left out of the answer.
- **One split without a time on the clock no longer takes the pauses out of a
  run's best efforts.** A run's splits are timed on the clock, pauses
  included. When one of them had no usable dates (a last sliver that starts
  and ends in the same instant, say), the whole run was timed by its moving
  time instead, so a 5 km with ten minutes of standing still in it read ten
  minutes fast. Such a split now ends a stretch, as a split nobody could have
  run does, and the rest of the run stays on the clock. The phone app does not
  write such splits; this is for runs that arrive another way.
- **The training load card says so when its request fails.** It used to stay
  away, which reads as nothing to show.

## [0.1.43] — 2026-12-11

### Added

- **Training load over time, on the dashboard and for the coach.** The server works out
  how hard the athlete has actually been training from the workouts it
  already holds: a workout's load is its effort (1 to 10, the athlete's own
  rating when there is one, otherwise the watch's estimate) times its minutes,
  added up per day and per week over every activity, with each activity also
  given on its own. It compares the last seven complete days with the average
  week of the 28 days before them, which the seven days are not part of.
  `GET /api/workouts/load` returns it, the dashboard's overview shows twelve
  weeks of it as bars with one sentence about the last week, and the coach
  reads it with a new `get_training_load` tool. A workout without an effort score (most of what
  another app writes to Apple Health: Hevy, Strava, a stretching app) is not
  in the load; it is counted, with its minutes, so a week of gym work does
  not read as a quiet one. The figure is context ("about 40% more than your
  usual week"), not a risk score: there is no safe zone and no threshold, the
  tool tells the coach not to speak of one, and under four weeks of history
  there is no comparison at all. Nothing is stored and there is no
  migration: it is computed on each request from seven columns.
- **Best efforts: your fastest 1 km, 5 km, 10 km, half marathon and marathon.**
  The server works them out from the runs it already holds, and the Workouts
  screen shows them in a card: the all-time best next to the best of the last
  90 days, each with its pace, its date and a link to the run, and a "New best"
  mark when a recent effort beat everything before it. The coach reads the same
  numbers through a new tool, `get_best_efforts`, so it can set paces from a
  performance that happened. `GET /api/workouts/best-efforts` is the endpoint
  (`days`, or `start_after` and `start_before`, for the recent window;
  `activity_type` for something other than running). What the numbers are: the
  fastest stretch of that length inside any run, timed on the clock with pauses
  counted, and measured along the run's kilometre splits. So a best is exact
  for whole kilometres and slightly slow for an effort shorter than the splits
  around it, such as a fast 400 m inside a kilometre. A run without a GPS route
  (a treadmill run, for one) has no splits and is not counted; the card says
  how many were left out. It is not a race result and not a prediction. Nothing
  is stored and no table changes.
- **The coach's analysis of a run stays on that run.** When you talk a run
  through with your assistant, what it concluded used to live in that
  conversation only. It now saves a short analysis on the run, written to you:
  what the run showed, how it compared with the plan or with earlier runs, and
  one thing to take into the next session. The dashboard shows it on the
  workout's page, with a mark on the list for runs that have one, and a later
  conversation gets it back, so the coach knows what it concluded before. One
  analysis per workout: a new one replaces the old. You can remove one from the
  workout's page; the coach can only write and replace. For the coach this is
  a new tool, `save_workout_analysis`, with the saved text returned by
  `get_workout_context` and a `has_analysis` flag on `get_recent_runs`. In the
  API: `PUT` and `DELETE /api/workouts/{id}/analysis`, `analysis` in
  `GET /api/workouts/{id}/context`, and `has_analysis` on workout rows. The
  phone app shows it from a build that knows about it; older builds are
  unaffected. The demo seed gives two runs an analysis.
- **A time zone on the account**, under **Settings → Calendar → Time zone** in
  the dashboard (`GET`/`PUT /api/me/timezone`). It is where you live, and the
  server counts your days there: which day a planned session is on, which day
  a workout from an app that does not say where it was recorded is on (Hevy,
  Strava, Garmin), and what "today" is for plan progress and for your coach.
  Not set, days are counted in UTC, as they always were, so nothing changes
  until you choose one; the dashboard offers your browser's zone. Your coach
  is told the zone and the date there at the start of a conversation, and
  suggests setting it when it is missing.
- Workouts carry `local_date`, the calendar day they were done on, and
  `time_zone`, where they were recorded when the recording says. The upload
  takes an optional `timeZone`.
- **Dutch on the dashboard.** The second translation, covering the same ground
  as Portuguese: the sign-in and first-run setup screen, and the language
  setting. A browser set to Dutch (`nl`, also `nl-BE`) gets it on its own, and
  **Settings → Language** offers it by name. The names of weekdays and months
  follow ("WO 9 DEC"), and numbers take a comma ("8,10 km").

### Changed

- **The coach numbers a plan's weeks from 1.** A plan's phases and goals name
  its weeks by number, and the coach had no rule for which number the first
  week gets: some plans began at week 0, others at week 1, and the example in
  `create_plan` set a goal for week 8 of a plan it gave two weeks. The plan
  tools, the playbook and the instructions now say the same thing: week 1 is
  the plan's first week, the seven days that begin on its start date, and
  there is no week 0. A plan that already counts from 0 stays as it is; the
  coach is told how to read one and not to renumber it. `validate_plan` now
  says that the weeks in its answer are calendar weeks from Monday, not plan
  weeks. Nothing stored changes.
- **A list of workouts no longer loads every workout's samples from the
  database.** A workout's route and sample series (about 600 kB for a GPS run)
  came along with every workout row a request touched, also where only its
  date and distance were wanted: the list the phone asks for on every launch,
  the dashboard's Workouts page, the coach's recent runs, the calendar, the
  schedule check that runs whenever the coach queues a workout, and the
  requests about one workout that return no samples. With four years of
  training in the database (1,164 workouts) the phone's list of 200 made
  Postgres send 87 MB for an answer of 117 kB and took 2.1 seconds on a fast
  machine; it is now 0.08 MB and 6 ms, and the server's peak memory after
  answering it went from 420 MB to 155 MB. A second upload of a run no longer
  reads the stored samples it is about to replace. The answers are the same,
  byte for byte, and nothing changes in the database.

### Fixed

- **Workouts land on the day and in the week they were done, far from UTC
  too.** Every day the server worked out was the UTC date. In New York a run
  started after 20:00 fell on tomorrow and a Sunday evening run in next
  week's total; in Sydney a morning run fell on yesterday; a gym session at
  those hours missed its planned date and was counted as skipped. An Apple
  Watch workout has always been uploaded with the zone it was recorded in,
  and its day is now read there, for the workouts already stored as well and
  with nothing to set: the weekly, monthly and yearly totals, the schedule
  check and the nutrition summary follow. A race abroad stays on the day it
  was run. Planned sessions, workouts from other apps and "today" follow the
  time zone on the account (above), once one is set. Upgrading runs a
  migration that adds two columns and fills one from what is stored; the
  phone app needs no update.
- **A request the server cannot quote back gets a 422, not a 500.** A request
  with a missing or mistyped field is answered with a 422 that quotes what was
  sent. When that held text or numbers the answer cannot carry (half of a
  two-part character such as an emoji, `NaN` or `Infinity`, or a body that is
  neither JSON nor UTF-8), the answer failed while it was written and the
  caller got "Internal Server Error", with a traceback in the server's log.
  That was true of every route that takes a body, the sign-in included. Such
  a request now gets the same 422 as any other, with the unreadable part
  replaced. Every other 422 is unchanged.
- **The language choice in Settings fits a phone screen.** With four choices the
  row was wider than its card and ran off the side of a phone. The choices now
  go onto a second row when they do not fit.
- **The Health screen's nutrition averages follow the 1y range.** The macro
  averages and the energy balance were worked out over the days their charts
  draw, and the charts draw at most the 90 most recent logged days. For someone
  who logs food on most days, 90d and 1y therefore showed the same averages.
  They now cover every logged day in the selected range. At 1y the charts
  still draw only the most recent days, since one bar per logged day stops
  being readable beyond that, and say how many of the logged days that is.
  The oldest day of a 30d or 90d range, which was left out for someone who
  logs every day, is drawn and counted as well. Sleep, steps and the other
  figures on the screen already followed the range.
- **A date shows as the same day in every time zone.** The dashboard read a
  day that has no time (a plan's start and end, a calendar entry, a day on the
  Health screen, a strength session) as midnight UTC. In a browser west of
  Greenwich that is the evening before, so in the Americas these dates showed
  one day early: a plan starting 30 June said "29 JUN". East of Greenwich the
  day was right, but **Next up** on the Overview and **Next sessions** on a
  plan added a time nobody had set ("THU 2 JUL · 02:00"). Frontend only;
  nothing stored changes.

## [0.1.42] — 2026-12-09

### Added

- **The dashboard can be translated, and Portuguese is the first language.** It
  follows the browser's language list, taking the first language it has, and
  **Settings → Language** overrides that for this browser. English is the source
  and the fallback: a text without a translation shows in English, so a screen
  can be partly English after a feature lands. Translated so far: the sign-in
  and first-run setup screen, and the language setting itself. Numbers and the
  names of months and weekdays that go through the shared formatters follow the
  language too ("8,10 km", "7 DEZ"); the layout of dates is unchanged. Frontend
  only, no setting on the server. For contributors: text goes through `t()` from
  `frontend/src/lib/language.ts`, catalogs live in `frontend/src/lib/locales/`,
  and `npm run i18n` lists what is missing or no longer used.

## [0.1.41] — 2026-12-08

### Fixed

- **Plan validation counts a distance goal written in miles.** A goal in miles
  was read as that many meters, so a 3-mile run counted as 3 m. The coach is
  told to write miles for an athlete on imperial units, so for those athletes
  the planned weekly distance came out near zero and the checks on ramp rate,
  long-run share, volume without a baseline and the plan's `max_weekly_km`
  never fired, neither from `validate_plan` nor when a workout was queued.
  Goals in kilometers and meters were read correctly. Nothing stored changes:
  the checks are worked out on each call.

## [0.1.40] — 2026-12-07

### Added

- **The Health screen draws VO2 max.** A line of the `vo2_max` the app already
  syncs, over the selected range, with the latest value and the change across the
  range in its header. Apple records VO2 max only on some outdoor runs, so most
  days have no reading: the line joins the readings that exist rather than
  dropping to zero, and hover snaps to the nearest one. The chart is left out when
  the range holds fewer than two readings. Frontend only; the API already returns
  the field.

### Fixed

- **The Weight chart's fill stays under its line.** When the selected range did
  not start or end on a weigh-in, the fill ran on to the bottom corners of the
  chart, past both ends of the line.

## [0.1.39] — 2026-12-06

### Fixed

- **An older version no longer fills the backup directory when it is started
  on a newer database.** Going back a version without restoring leaves the
  older one unable to start, and Docker restarts it over and over. At every
  start it took a "pre-migration" dump, because the database's revision was
  not its own: on a test server, seven in thirteen seconds, each a copy of
  the newer database under a `-premigrate` name. Each also pruned the oldest
  dump beyond `BACKUP_KEEP`, so in time the real dump from before the upgrade
  was gone, and with it the way back. The server now takes that dump only
  when the database is behind it, and when the database is ahead it says so
  in the log, with what to do. This helps when going back *to* a version
  that has the fix; versions up to 0.1.38 behave as before.

## [0.1.38] — 2026-12-06

### Added

- **The coach sees why a run did not match the plan.** A run that was cut
  short, carried on after the session's last step, or was run without the
  planned intervals now carries a `plan_deviation` on the workout: how it
  differed (`shorter`, `longer`, `different`), planned against actual, and
  the athlete's own reason and note. The phone app compares the run with the
  session as the watch ran it and asks the athlete afterwards; the server
  keeps both. The coach reads it in `get_recent_runs`, `get_workout_detail`
  and `get_workout_context` without an extra call, and the dashboard shows it
  on a workout's planned-session card. New: `PUT` and
  `DELETE /api/workouts/{id}/plan-deviation` for the app, and a nullable
  `plan_deviation` on the workout list, detail and context responses. It is
  cleared when a workout is linked to another session or to none. Needs an
  app build that sends it; older builds change nothing. Migration
  `e4f5a6b7c8d9` adds one nullable column.

## [0.1.37] — 2026-12-05

### Added

- **An invitation says what the invited person needs before the link opens.**
  A link to a server someone's device cannot reach opens nothing, not even a
  page that says why, and on a tailnet with access rules of its own "they are
  on the tailnet" is not enough. For a Tailscale address, **Users → Invite
  someone** now lists what it takes above the QR code: Tailscale on each of
  their devices, a place on the tailnet, and access to the name and port in
  the link. For a private address (`192.168.…`, `10.…`, a `.local` name) it
  says their device has to be on that network, or on a VPN that leads to it.
  Their part of either can be copied as a note with the link, and goes along
  when the link is shared. A public address (built-in HTTPS, a Cloudflare
  Tunnel, a reverse proxy) asks nothing of them and gets no list. The QR code
  dialog for the phone app says the same about the phone. README: "What each
  person needs", for every way of exposing the server.
- **The dashboard names the address an assistant signs you in at, and tries
  it.** On a server whose sign-in page is at another address than the
  dashboard (`PUBLIC_URL`, `OAUTH_AUTHORIZATION_ORIGIN`), connecting Claude
  could end on an empty page for a device that reaches the dashboard and not
  that address. The dialog now names the address, says whether the device it
  is open on gets an answer there, and the invitation dialog lists it as one
  more address to give access to. `GET /api/config` gained
  `coachSignInOrigin` for this. Servers with one address see no change.

### Changed

- **The MCP Registry listing is titled "Loopback Running Coach".** It was
  "Loopback Server", which in a list of MCP servers says nothing about
  running and reads like a network tool. Its description now says what an
  assistant does through it: reads Apple Health history, writes plans and
  sends workouts to Apple Watch. The registry name
  (`io.github.aderaaij/loopback-training-server`) is unchanged, so nothing
  that points at the listing breaks. Goes out with the next release.
- **Three coach tools say more about themselves.** `get_workout_splits`,
  `list_plans` and `get_plan_workouts` had descriptions of a line or two. They
  now tell an assistant when to use the tool instead of the ones next to it,
  where the id it takes comes from, what comes back, in which order and
  whether anything is left out, and what an empty answer means. The splits
  description said "per-km or per-mile"; splits are always per kilometre.
  Nothing changes in what the tools return.

### Fixed

- **An edited session could come loose from its run.** A queued session has
  its own id, and the composition stored with it carries a second one
  inside; `list_queued_workouts` shows both. An edit the coach sent under the
  inner id replaced nothing on the watch: it put the edited session there as
  a second copy, under an id no queue item has. The run that fulfilled the
  copy then showed no planned session, and the session itself stayed open
  and came up as missed. Now an action is addressed to the id
  the watch has the session under, whichever of the two was used (the
  phone's last report of what is on the watch decides, and the queue item's
  own id when there is no report), and an edit's replacement keeps that id.
  An upload naming an inner id counts for the session that carries it, so
  sessions edited before the fix link up when they are run. Migration
  `f5a6b7c8d9e0` repairs the past: a workout whose session id matches no
  queue item is pointed at the one item of the same athlete that carries the
  id, and that session is marked completed at the workout's end. It leaves
  alone every case with more than one candidate. A watch is not tidied:
  where the bug left a session there twice, delete the copy that is not
  wanted with `delete_scheduled_workout`.
- **The README's restore steps work on a server that holds data.** The one
  command it gave loads a dump into the database as it is, which only works
  when the database is empty: loaded into one with data in it, nearly every
  statement fails and nothing is put back. The steps now stop the server and
  empty the database first. "Going back" says which dump to use and in which
  order, and warns that an older version left running on a newer database
  writes a new `-premigrate` dump at every restart.

## [0.1.36] — 2026-11-30

### Added

- **Delete an account.** Until now an account could only be deactivated: it
  stayed in the list for good and kept its username, so the name could not be
  given to anyone else. **Users** now shows **Delete** next to **Reactivate**
  on a deactivated account. It removes the account with everything stored for
  it (workouts, health data, plans, notes, shoes, fuelling, tokens), cannot be
  undone, and frees the username for a new account or an invitation. Only a
  deactivated account can be deleted, so nobody is signed in to it while it
  goes, and an admin cannot delete the account they are using. The System
  feed records who deleted which account and how many workouts it held.
  Backups made earlier still contain the account until newer ones replace
  them. `DELETE /api/admin/users/{id}` is the route; an account that is still
  active gets a 409.
- **A record for the MCP Registry.** `server.json` describes the coach
  endpoint for [registry.modelcontextprotocol.io](https://registry.modelcontextprotocol.io),
  the list MCP clients and directories read: the Docker image, and
  `https://{host}/mcp` with the address of your own server to fill in, since
  there is no hosted Loopback. From the next release on, the release workflow
  publishes it. The image carries a label with the record's name, which the
  registry checks. `glama.json` lets the maintainer claim the listing on
  Glama, which re-publishes the registry. Nothing changes in the server
  itself.
- **Open in Claude.** Connecting Claude (web, phone, desktop) started with
  finding "Add custom connector" in Claude's settings and pasting the
  server's address there. The dashboard's Connect dialog now has an **Open in
  Claude** button that opens that form with the name and the address filled
  in. Claude still shows the form and you still add the connector yourself;
  the by-hand steps remain as the fallback.

### Changed

- **A restart no longer re-creates a deleted first admin.** With
  `BOOTSTRAP_ADMIN_PASSWORD` left in `.env`, the server made the
  `BOOTSTRAP_ADMIN_USERNAME` account at every start when it did not exist.
  That was only ever a fresh install; now it can also be an account another
  admin deleted. The account is made only while no admin has a password,
  which is the same rule the first-run setup screen follows.

### Fixed

- **Signing out and in as someone else showed the previous account.** The
  dashboard kept what it had loaded in the browser tab: Settings named the
  previous account and listed its tokens, and the training screens showed its
  workouts, until each screen fetched again. The server only ever answered
  for the account that was signed in, and reloading the page cleared it. The
  dashboard now forgets everything it loaded when a session ends or starts.
- **A second tab did not notice the first one signing out or in.** A browser
  holds one session for all its tabs, so after signing in as someone else in
  one tab, another tab still named the earlier account while everything it
  fetched and saved from then on was the new account's. Every tab now follows:
  signing out in one signs the others out, and signing in shows the new
  account in all of them.

## [0.1.35] — 2026-11-29

### Added

- **Inviting someone with a link, instead of making their account for them.**
  Under **Users → Invite someone** an admin gets a link to copy, share, or
  show as a QR code. Whoever opens it picks their own username and password,
  is signed in at once, and lands on a page that walks them through getting
  the app, connecting their phone and connecting their coach. The admin never
  sees the password, and nothing exists for the person until they accept.
  - The link works once and for seven days. Invitations nobody has used yet
    are listed on the Users screen, where each can be withdrawn. Its link
    cannot be shown again: the server keeps only a hash of the code.
  - An invitation only ever makes an ordinary account. Another admin is still
    added by hand (**Users → Create by hand**, the form that was there
    before).
  - Changing or resetting an admin's password, or deactivating that admin,
    cancels the invitations they made that are still waiting, as it already
    did for their phone's QR code.
  - A solo user makes their own athlete account the same way: the dialog has
    a link that opens the invitation in the browser they are in, also on
    `localhost`.
  - The link opens the dashboard (`<address>/join#code=…`), so it works
    where the dashboard does. On an install that publishes only the coach
    (the Tailscale add-on), the person invited has to be on the tailnet.
  - New endpoints: `GET`/`POST /api/admin/invites`,
    `DELETE /api/admin/invites/{id}`, and two that take no token,
    `POST /api/auth/invite/check` and `POST /api/auth/invite/accept` (each
    10/min per address). New audit events: `invite_created`,
    `invite_withdrawn`, `invite_failed`, and `user_created` now says when an
    account came from an invitation.
  - The empty Overview and Workouts screens link to the same getting-started
    page (`/welcome`), which was the missing pointer to the phone's QR code.
  - Adds the `invites` table (migration `d3e4f5a6b7c8`). No email is sent:
    the link is yours to pass on.
- **Read-only accounts, for a demo anyone can sign in to.** An admin can mark
  an account read-only (`PATCH /api/admin/users/{id}` with
  `{"readOnly": true}`; there is no switch for it in the dashboard). Such an
  account can sign in and read everything it holds, and every request from it
  that would change something is refused with a 403: training data, its
  password, tokens, a QR code for a phone, approving an assistant, uploads
  from the app. The dashboard shows a notice on every screen, and each person
  signed in sees only their own session under Devices & tokens. An admin
  account cannot be made read-only. Existing accounts are unaffected.
  - `scripts/seed_demo.py --read-only` locks the demo athlete once the data is
    in, and the script can now seed a second athlete on the same server.
  - The public demo (`deploy/demo/`) can seed such an account next to the
    reviewers' one (`DEMO_PUBLIC_USERNAME`, `DEMO_PUBLIC_PASSWORD`), and now
    counts the login rate limit per visitor instead of for all visitors
    together.

### Changed

- **The public demo is closed off from the machine it runs on**
  (`deploy/demo/`). Its app could reach whatever its host could: other
  services on the host, the LAN, the internet. Now the app and its database
  sit on a network with no route out and no host on it, only the tunnel
  container can reach Cloudflare, the app runs as an ordinary user on a
  read-only filesystem without Linux capabilities, and each container has a
  ceiling on memory, CPU and processes. The app no longer has a port on the
  host (`DEMO_API_PORT` is gone), and `reset.sh` seeds it from inside its
  own container. Nothing changes for an ordinary install. If you run a
  public demo: `git pull`, run `deploy/demo/reset.sh`, then the check in
  `deploy/demo/README.md`.

## [0.1.34] — 2026-11-28

### Added

- **Connect the phone app with a QR code.** Signing the app in used to mean
  typing the server's address, a username and a password on the phone. Now
  **Settings → Phone app → Show QR code** in the dashboard shows a code, and
  **Scan QR Code** on the app's sign-in screen reads it: the app is signed in
  as you, with a token of its own that is listed under Devices & tokens like
  any other. This needs app build 1.0 (20) or later, which has the scanner;
  older builds sign in with a password as before.
  - The code works **once** and for **five minutes**, and what it is traded
    for never appears on screen, so a photo of the screen is worth nothing
    after the phone has connected. Making a new code, changing or resetting
    the password, and deactivating the account each cancel a code that is
    still waiting.
  - Before it connects, the app shows **which account on which server** it is
    about to sign in to, and waits for a yes. On a server with several
    athletes that is what keeps a phone from ending up in someone else's
    account: a code that turns out to belong to another account than the one
    shown is dropped, and the phone stays signed out.
  - The dashboard says which phone connected. If that is not yours, revoke it
    under Devices & tokens.
  - The QR code carries the address the dashboard is open at. Opened at
    `localhost`, the dashboard asks for the address the phone can reach
    instead of showing a code that could not work.
  - On the phone itself there is nothing to scan: the same panel shows an
    **Open in Loopback** button there.
  - The QR code is a link to the app's site (`loopback.ardenlab.dev/connect/`),
    which iOS opens in Loopback and in no other app. On a phone without the
    app it opens a page that says how to install it. Your server's address
    and the code come after the `#` in that link, which a browser does not
    send, so the site is told neither; your server never contacts it.
  - Admin accounts and coach tokens cannot make a code. A code that was
    refused shows up in the admin's auth activity feed, at most once per
    address every ten minutes.
  - For API users: `POST /api/auth/pairing`, `GET /api/auth/pairing/{id}` and
    the unauthenticated `POST /api/auth/pairing/redeem` (10 a minute per
    address). New table `pairing_codes`.

### Changed

- **The auth activity feed says which rate limit tripped.** Every limit was
  listed as "Login rate limit tripped", including an assistant's sign-in. The
  event now records the path, and the feed names the login, the phone's QR
  code or an assistant's sign-in. Events from before this release read as
  they did.

## [0.1.33] — 2026-11-27

### Added

- **Coach tokens: an assistant's token now works for the coach and nothing
  else.** Until now there was one kind of token. The one Claude or ChatGPT was
  given when you approved it, or the one the Connect dialog made, could do
  everything you can, including making more tokens and changing what you share.
  Tokens handed to an assistant are now *coach tokens*: the server accepts them
  for the requests the coach's tools make and answers 403 to everything else.
  With one, nobody can change your password, create or revoke tokens, change
  what you share, approve another assistant, or upload data as if they were
  your phone. It can still do everything the coach can, which includes
  rewriting a plan and deleting a workout.
  - **What you share with the coach is now enforced for these tokens.** The
    sharing setting in the app used to shape what the coach was handed, while a
    direct call to the API with the same token got everything. A coach token is
    filtered on every request.
  - Signing in from an assistant and **Settings → AI coach → Connect** both
    make coach tokens. They are marked **Coach only** under Devices & tokens
    and in the admin's token list. **New token** still makes a full token, for
    a script of your own. For API users: `POST /api/auth/tokens` takes
    `"scope": "coach"`, token lists carry `scope`, and
    `app.cli create-token` takes `--coach`.
  - A coach token used for anything else shows up in the admin's auth activity
    feed as a refused token, once per token every six hours.
  - **Tokens you already have are not changed.** Every token from before this
    release stays a full token, including the ones assistants hold. To swap one
    for a coach token, revoke it under Devices & tokens and connect that
    assistant again; Claude and ChatGPT then ask you to sign in once more.
  - This release changes the database. As with any such release, an older
    version does not start on the upgraded database, so going back means
    restoring a backup from before the upgrade (the server makes one before
    it migrates, unless its backups are switched off).

### Changed

- The page that asks you to approve an assistant now also says what it cannot
  do, and **New token** points to Connect for assistants.

### Fixed

- **A scheduled workout could be attached to another athlete's plan**, and the
  calendar then showed that plan's name. It took knowing the plan's id, which
  is random and shown to nobody else, so on a household server this was
  unlikely to have been used. A workout can now only be attached to a plan of
  your own, and the calendar only names your own plans.

## [0.1.32] — 2026-11-27

### Fixed

- **ChatGPT was turned away when signing in**, with "Client ID … not found".
  Its client document says it can sign its token requests, and the server
  refused every client that says so, because it does not check such
  signatures. That refusal protected nothing: a code is only sent to the
  address in the client's own document and cannot be used without the proof
  that already guards every sign-in. Such a client is now accepted like any
  other, and ChatGPT is shown by name on the approval page.

### Changed

- The Connect dialog's entry for signing in is now called **Claude (web,
  phone, desktop)** and says that one sign-in covers all of Claude's apps. It
  read as if the web, the phone and the desktop app each needed setting up.

## [0.1.31] — 2026-11-27

### Fixed

- **The Tailscale add-on's sign-in link only worked for a minute.** The
  container gave up waiting after 60 seconds, restarted and printed a new
  link. A link opened later than that signed in a key that no longer existed:
  the Tailscale admin console gained a dead device called `loopback`, and the
  server was still not on the tailnet. The add-on now waits on one link for as
  long as it takes. If you were caught by this, remove the dead `loopback`
  device in the admin console before signing in again, or the real one is
  named `loopback-1`. Setting `TS_AUTHKEY` was not affected.

## [0.1.30] — 2026-11-27

### Added

- **Connect Claude on the web and phone by signing in.** claude.ai and the
  Claude phone apps cannot be given a token, so until now they could not use
  the coach at all. They can now be connected the way they expect: add the
  server's address as a custom connector, click Connect, and approve it on a
  page in the Loopback dashboard. Claude is handed a token of its own, which
  shows up as **Coach · Claude** under **Settings → Devices & tokens** and is
  revoked there like any other. Claude never sees a password.
  - This is OAuth 2.1 with PKCE on the coach endpoint: discovery documents
    under `/.well-known/`, `/oauth/authorize` and `/oauth/token`. A client
    identifies itself with a published client metadata document; registering a
    client with the server is not supported. Tokens do not expire and there are
    no refresh tokens, as for every other coach token.
  - Claude connects from Anthropic's servers, so this needs a server that can
    be reached from the internet over HTTPS on port 443. A server on a home
    network or tailnet keeps using the Claude Desktop extension.
  - Only the coach has to be public. The pages you sign in and approve on are
    opened by your own browser only, and `OAUTH_AUTHORIZATION_ORIGIN` puts
    them on another address than the one the assistant connects to, so a
    server can publish `/mcp`, `/oauth/token` and the two discovery documents
    and keep its dashboard private.
  - The server reads its own address from each request. `PUBLIC_URL` sets it
    for a proxy that does not pass the original `Host` header on.
  - **Settings → AI coach → Connect** has a **Claude (web & phone)** entry
    with the address to paste.
- **A Tailscale add-on that puts only the coach on the internet**
  (`deploy/tailscale/tailscale.yml`, enabled with one `COMPOSE_FILE` line in
  `.env`). For a home server with no domain and no open ports: it gives the
  server a Tailscale device of its own, with the dashboard, API and coach at
  `https://<name>:8443` for devices on your tailnet, and the coach alone at
  `https://<name>/mcp` for assistants that connect from the cloud. Everything
  else is refused by Tailscale before it reaches the server, so no page that
  takes a password is public. The device joins your tailnet through a link in
  its log, or a `TS_AUTHKEY`.
  - `OAUTH_AUTHORIZATION_PORT` tells the server that the pages you sign in and
    approve on are on another port of the same name. The add-on sets it, so
    there is no address to write down.

### Changed

- **`/mcp` checks the token before opening a session.** It used to check only
  that one was sent, and a wrong or revoked token found out from its first
  tool call. It now answers 401 straight away, which is how an assistant that
  signed in learns it has to do so again, and means a made-up token no longer
  gets a session. The 401's `WWW-Authenticate` header names the discovery
  document.
- The dashboard's pages are sent with headers that stop another site from
  showing them inside a frame.
- Signing in after being sent to the login page returns you to the page you
  were headed for.

## [0.1.29] — 2026-11-27

### Added

- **A Claude Desktop extension for the coach.** Connecting Claude Desktop
  meant installing Node.js, editing a config file by hand and quitting the
  app. The dashboard's **Settings → AI coach → Connect** now offers an
  extension for it instead: download `loopback-coach.mcpb`, open it and paste
  the token. Claude Desktop runs it with the Node.js it ships and keeps the
  token in the system keychain.
  - The server address is filled in by the download. The token never is, so
    the file can be passed on to someone else in the household, who pastes
    their own.
  - When the server restarts while Claude Desktop is open (an upgrade, a
    reboot), the extension opens a new session by itself.
  - `GET /api/coach/claude-desktop.mcpb` returns the extension. It needs a
    token like the rest of the API, takes an optional `serverUrl` to fill in
    the address, and answers 404 when `MCP_ENABLED=false`.
  - The by-hand setup with `mcp-remote` still works and is in the README.

### Fixed

- **`/.well-known/*` answered with the dashboard's HTML and a 200.** An MCP
  client that looked there for OAuth metadata after the 401 from `/mcp`, as
  Claude's "Add custom connector" does, got HTML where it expected a metadata
  document. Those paths are now a JSON 404, unless a real file exists in the
  build.

### Notes

- No migration, and nothing changes on the wire for the iOS app.
- The extension was tested in Claude Desktop on macOS. Windows is untested;
  the by-hand setup is the fallback there.
- Claude Desktop warns that an extension can access the computer and lists
  the developer as unknown. It shows both for an extension that is installed
  from a file and is not signed. This one reads no files: it passes messages
  between Claude Desktop and the server.
- An installed extension does not update itself. A later fix to it reaches
  people who download it again.
- If the server cannot be reached when Claude Desktop starts, the extension
  fails until Claude Desktop is restarted.

## [0.1.28] — 2026-11-25

### Added

- **Calendar entries are clickable.** A run or strength session on the
  calendar, in the month grid or the week list, now opens its details: the
  recorded workout when there is one, otherwise the plan for a strength
  session, or the watch queue with that item highlighted for a run that is
  still waiting. `GET /api/schedule/calendar` entries gain two nullable
  fields, `queueId` (the queue item behind a run) and `workoutId` (the
  workout recorded for it). A strength session's `workoutId` is the strength
  workout on the same day, the earliest if there are several.

### Notes

- Additive on the wire, and no migration. The iOS app ignores the two new
  fields.

## [0.1.27] — 2026-11-25

### Added

- **Fuelling on a workout.** The athlete can record what they drank and ate
  on a workout, and a planned session can carry a fuelling plan. This is
  entered by hand and is separate from the nutrition sync, which is daily
  totals read from Health.
  - **Saved products**, `/api/fuel/products` (list, create, change, delete):
    a gel or a drink mix saved once, with its carbohydrates and caffeine, and
    for a drink the serving those are for.
  - **The log on a workout**, `/api/workouts/{id}/fuel`: `GET` returns what
    was taken with its totals and hourly rates, next to the plan of the
    session the workout counts for. `POST` adds one entry, `PUT` replaces the
    list.
  - **The plan on a session**, `/api/workouts/queue/{id}/fuel`, with the same
    three methods.
  - `GET /api/fuel/history` lists the latest workouts that have a log.
  - A drink is one entry with the total volume; a gel or anything else is an
    entry of its own, with where in the workout it was taken (meters). An
    entry made from a product copies its name and figures, so changing or
    deleting the product leaves the record as it was.
- **Seven coach tools:** `get_fuel_products`, `add_fuel_product`,
  `get_fuel_history`, `get_workout_fuel`, `log_workout_fuel`, `get_fuel_plan`
  and `set_fuel_plan`. The coach can read how a long run was fuelled, log
  what the athlete tells it, and write the plan for the next one from the
  athlete's own products and earlier logs.
- **A pace calculator for the coach.** New coach tool `calculate_pace`: give
  two of a distance (`race` or `distance_m`), a `time` and a `pace`, and it
  returns the third, the pace per km and per mile, the speed in m/s for a
  workout's pace alert, and the split times at every km or mile and at 5K,
  10K, half and 30K. The coach is told to use it for every target pace,
  finish time and split it quotes, rather than doing the arithmetic itself.
  It converts between the numbers and does not judge whether a pace is
  realistic. The iOS app has the same calculator.

### Notes

- Shared with the coach under the existing **nutrition** category: without
  it the seven tools are not offered and the endpoints answer 403 to the
  coach. The app and the dashboard are not filtered.
- Migration `e7f8a9b0c1d2` adds `fuel_product` and `fuel_entry`. Nothing
  existing changes, and older app builds are unaffected.
- Fuelling is camelCase on the wire; volumes in ml, carbohydrates in g,
  caffeine in mg, positions in meters.
- `calculate_pace` has no endpoint and stores nothing, and it is offered
  whatever the athlete shares.

## [0.1.26] — 2026-11-25

### Added

- **Strength sessions on individual dates.** A strength plan's schedule could
  only repeat weekly, so an athlete without fixed gym days got every session
  on the wrong date, and none were ticked off because completion is matched
  by date. `metadata.schedule` can now hold `sessions`
  (`[{date, title, routineId}]`) next to or instead of the weekly pattern,
  and `skipDates` that take single occurrences out of the pattern.
  `PUT /api/plans/{id}/schedule` accepts dated sessions with or without a
  pattern.
- **Add, move or remove one session.**
  `POST /api/plans/{id}/schedule/sessions` adds a session on a date, and
  starts a schedule on a plan without one.
  `DELETE /api/plans/{id}/schedule/sessions/{date}` removes the sessions on
  a date, and `POST /api/plans/{id}/schedule/sessions/{date}/move` moves
  them (`{"to": "YYYY-MM-DD"}`). Removing or moving an occurrence of the
  weekly pattern changes that week only.
- Each session in a resolved schedule has **`recurring`**: false for a
  session on its own date, true for an occurrence of the weekly pattern.
- **Three new coach tools:** `add_strength_session`, `move_strength_session`
  and `remove_strength_session`. The coaching playbook tells the coach to ask
  whether the athlete lifts on fixed days, and to place individual sessions
  after looking at the week's runs when they do not.

### Changed

- The dashboard's plan screen shows a plan without a weekly pattern as
  "Sessions" with the number scheduled, instead of an empty weekday grid.

### Notes

- Additive on the wire, and no migration. `startDate`, `weeks` and `days` are
  always stored, derived from the sessions when there is no weekly pattern,
  because iOS builds up to 1.0 (15) need all three to read the plan.
- On those builds a plan made only of dated sessions shows them in the
  calendar, but its card and detail screen have no line for them. iOS build
  1.0 (16) names the next sessions there.
- Completion still matches by date: a dated session done on another day
  stays open.

## [0.1.25] — 2026-11-23

### Added

- **Illness and injury tracking ("setbacks").** A setback is an illness or
  injury with a first day, a severity, an optional body part and note, and a
  last day once it is over. The athlete can record how they felt on each day
  of it (worse, same, better, fine). New endpoints under `/api/setbacks`
  (camelCase, dates as `YYYY-MM-DD`): list, create, read, change, delete, and
  `PUT /api/setbacks/{id}/checkins/{date}` for the daily status. One illness
  can be open at a time, and one injury per body part.
- **The coach knows about a setback from the first message.**
  `get_plan_context` now returns `setbacks` (open ones, plus those that ended
  in the last three weeks) and a `setback_hint` telling the coach what to do
  about them. Four new coach tools: `get_setbacks`, `log_setback`,
  `update_setback` and `log_setback_status`, so an illness mentioned in
  conversation is recorded too. The coaching playbook has a new
  "Return to running after illness or injury" section.
- **A recovery check on every open setback.** Each open setback carries a
  `recovery` object saying whether it looks over: `looks_recovered`,
  `not_yet` or `insufficient_data`, with a one-sentence summary and the
  numbers behind it. For an illness, resting heart rate, HRV, breathing
  rate and sleeping wrist temperature are compared with the athlete's own median over the four weeks before
  it started; all comparable metrics (at least two) must be back within
  their usual range for two readings in a row. "Fine" on two consecutive
  days also counts, for injuries too, and a fresh "worse" or "same" holds
  the suggestion back. The app and the coach use it to ask the athlete;
  nothing closes a setback automatically.
- **Sleeping wrist temperature** as a daily health metric
  (`wrist_temperature`, °C, filed on the day the athlete woke up). It belongs
  to the recovery data domain, the coach reads it through
  `get_health_metrics`, and the recovery check uses it. Migration
  `d6e7f8a9b0c1`.
- A missed-run check-in can give **"sick"** or **"injured"** as its reason.

### Notes

- Setbacks are shared with the coach under the existing **recovery** data
  domain. An athlete who does not share recovery data keeps them to
  themselves: the coach tools are not offered and the plan context leaves
  setbacks out. The app and dashboard always show them.
- Migration `c5d6e7f8a9b0` adds the `setback` and `setback_checkin` tables
  and widens the check constraint on `workout_feedback.reason`.
- The iOS app needs this release for illness and injury tracking. An older
  app is unaffected.

## [0.1.24] — 2026-11-23

### Added

- **The calendar can start its weeks on Sunday.** Settings has a new "Week
  starts on" choice (Monday / Sunday), and the dashboard calendar's month
  grid, week view and weekday labels follow it. Like units, it is stored per
  user (`GET`/`PUT /api/me/week-start`), so it follows the athlete across
  browsers. Unset means Monday, so existing installs look exactly as before.

### Changed

- Calendar entries show how each session went instead of striking through
  completed ones. A completed session gets a check, a missed one (scheduled
  before today, neither completed nor skipped) gets an ✗, and only a skipped
  session is struck through. The "This week" list says missed and skipped the
  same way. A session scheduled today is never shown as missed.
- On the calendar's month grid, a day where a run and a strength session
  collide is now marked with a small warning icon next to the day number
  instead of an amber border, which looked too much like today's highlight.
  Today is the only cell with a highlighted border. The legend shows the
  same icon.

## [0.1.23] — 2026-11-23

### Added

- **Heart rate recovery and VO2 max on a workout.** A workout upload can
  carry `endHeartRate`, `heartRateAfter1Min` and `heartRateAfter2Min` (bpm as
  the workout ended and one and two minutes later) and `vo2Max` (the estimate
  Health recorded for that workout). They are stored on the workout and
  returned by the workout list and detail as `end_heart_rate`,
  `heart_rate_after_1min`, `heart_rate_after_2min` and `vo2_max`, so the
  coach sees them in `get_recent_runs` and `get_workout_detail`. VO2 max
  follows the athlete's `body` sharing choice, like the daily figure: a coach
  read gets it blank when `body` is withheld. Needs an app build that sends
  them; existing workouts stay empty until the app sends them again
  (migration `a3b4c5d6e7f8`).

## [0.1.22] — 2026-11-21

### Fixed

- A plan is no longer offered as complete when every queued session is done
  but its end date is still ahead. A plan that is filled in a week at a time
  was reported `finishable` at the end of each week. A plan past its end
  date, or without one and with every session done, is offered as before.

## [0.1.21] — 2026-11-21

### Added

- **The coach can work with the athlete's shoes.** `get_shoes` lists the
  pairs with the distance on each, the replacement target, the default pair
  and which are retired. `add_shoe` adds a pair, `update_shoe` renames it,
  corrects its distances, makes it the default, retires it or brings it back,
  and `assign_shoe` puts a pair on a workout or takes it off. `get_recent_runs`
  takes a `shoe_id` to list the runs done in one pair, and `GET /api/workouts`
  takes the same filter. Deleting a pair stays in the app.
- **A run knows whether its shoes were checked.** Workouts carry
  `shoe_confirmed`: false while the pair is still the one assigned
  automatically, true once it was picked, changed or taken off by hand
  (`PUT /api/workouts/{id}/shoe`, from the app or the coach). The coach is
  told to ask about recent unchecked runs when more than one pair is in
  rotation. Runs from before this version all start unchecked.

## [0.1.20] — 2026-11-19

### Added

- **Link a workout to a planned session afterwards.** A run recorded without
  starting the planned session from the watch, on another day, or as
  something else than was planned can now be counted for that session
  (`PUT /api/workouts/{id}/plan-link`, `planWorkoutId: null` to unlink).
  Linking completes the session, so it counts towards the plan and is no
  longer reported as missed; unlinking reopens it. A session counts one
  workout: linking another takes the first one off. A link made or removed
  by hand is marked `plan_link_manual` on the workout and survives the app
  re-uploading it. The coach sees the flag in `get_workout_context`. Needs a
  version of the app with linking.

### Fixed

- `GET /api/workouts/inventory` reports a session as complete when its queue
  item is completed, not only when the watch says so. The coach's missed-run
  list is built from it.

## [0.1.19] — 2026-11-17

### Added

- **Shoe tracking.** Add pairs of shoes with a starting mileage and an
  optional target (`/api/shoes`), and see the distance on each: the starting
  mileage plus every workout run in the pair. One pair can be the default,
  which new runs are assigned to as they sync; any workout can be given a
  different pair, or none (`PUT /api/workouts/{id}/shoe`). Runs from before a
  pair was added are not assigned to it, since that distance is what the
  starting mileage is for. Needs a version of the app with shoe tracking.
- **Built-in HTTPS for a server with a domain.** Two lines in `.env`
  (`COMPOSE_FILE=docker-compose.yml:deploy/https/caddy.yml` and `DOMAIN=`)
  add a Caddy container that obtains and renews a Let's Encrypt certificate
  and serves the dashboard, API and coach at `https://<DOMAIN>`. It also
  closes plain-HTTP port 8001 to everything but the host.
- **`FORWARDED_ALLOW_IPS`** passes through to the server, for installs behind
  their own reverse proxy. Without it every proxied client appears as the
  proxy: the login rate limit is one bucket shared by everyone and the audit
  trail shows the proxy's address on every event. The Caddy file sets it.

## [0.1.18] — 2026-11-13

### Added

- **"Connect your coach" in the dashboard.** Settings has an AI coach card for
  athletes: pick Claude Desktop, Claude Code, Cursor, VS Code or another client,
  and it creates a token and shows the setup with the server address and token
  already filled in, ready to copy. Hidden for admins and when
  `MCP_ENABLED=false`; `/api/health` now reports `mcp` so the dashboard can
  tell. Each app gets its own token, named after it, so one can be revoked
  without touching the others.

### Fixed

- **Setup instructions for Claude Desktop and Claude Code.** Node.js 20.18 is
  the stated minimum (what the `mcp-remote` helper's dependencies now declare;
  the instructions said 18), and the Claude Code
  command now uses `--scope user`: without it the server was registered only
  for the folder the command happened to be run in.

## [0.1.17] — 2026-11-12

### Added

- **The coach MCP is built into the server.** It is served at `/mcp` on the
  same port as the API and dashboard, from the same container, with no
  configuration: wherever the dashboard is reachable, the coach is too. Each
  caller still authenticates with their own token (`Authorization: Bearer`),
  and a request without one gets a 401. `MCP_ENABLED=false` turns the endpoint
  off.

### Changed

- **Running the MCP as a separate process is now optional** — only needed for
  a stdio client that launches it, or to run it on a different machine. If you
  run one today (default port 8590), point your clients at
  `http://<server>:8001/mcp` and retire it; nothing else changes.
- The MCP's Python package is renamed `app` → `training_mcp` so it can share a
  process with the backend. `uv run start` is unaffected. A standalone
  install that runs `.venv/bin/start` directly needs one `uv sync` after
  pulling (the old script still points at `app.main`), and anything calling
  the module path (`python -m app.main`) needs `training_mcp.main`.

## [0.1.16] — 2026-11-12

### Added

- **Configurable route-map tiles.** CARTO now serves an "API key required"
  watermark for keyless tile requests, which broke the route maps. Set
  `CARTO_API_KEY` (CARTO's free key) to use the keyed dark tiles, or
  `MAP_TILE_URL` (plus `MAP_TILE_ATTRIBUTION` / `MAP_TILE_SUBDOMAINS`) to use
  any other provider. The dashboard reads it at runtime from the new
  authenticated `GET /api/config`, so the published image needs no rebuild.
  With neither set, behaviour is unchanged (and, until you add a key, still
  watermarked).
- **Metric / imperial display units in the dashboard.** Distance, pace and
  weight can be shown in miles, min/mi and lb. Metric is the default; imperial
  is opt-in under **Settings → Units**. Display only: the API still speaks
  metric.
- **The units choice is stored on your account**, not in the browser, behind
  the new `GET/PUT /api/me/units`. The dashboard follows it on every device,
  and a choice already made in a browser is carried over the first time you
  open the dashboard after upgrading. The coach reads it too: `get_plan_context`
  now returns `units` and a `units_hint`, so an athlete on miles is coached in
  miles and gets distance goals authored in miles. Unset (`null`) until
  someone chooses, so the iOS app can keep defaulting from the phone's region.
  Splits stay 1 km splits (only their pace converts), and server-written
  warning text on the plan screen is shown as written.

## [0.1.15] — 2026-09-20

### Added

- **`upcoming` plan status, and the distinction it forces.** A block built
  ahead of its start date used to be `active`, so it competed with the block
  actually being run: it won "which plan am I on" lookups by being newest, and
  the dashboard's hero card computed "week 1 of N" off a future start date.
  `upcoming` separates the two — but only half the readers wanted the new
  status. Anything reasoning over the *future timeline* (calendar, strength
  collisions, `next_plan`) needs those sessions, because they are real and
  dated; only "which plan is current" wants `active` alone. That split is now
  a named constant (`SCHEDULED_STATUSES`) rather than a literal repeated at
  each call site, since getting it wrong is silent: the sessions simply don't
  appear, and a check that finds nothing looks exactly like a check that
  passed. The MCP `create_plan` gained a `status` argument, without which
  every plan a coach built landed `active` by default.

### Changed

- **The coach can tell a plan change from a miss.** The iOS app now lets the
  athlete move or skip a run before it lapses, through the same feedback
  endpoint as a missed-run check-in. The MCP feedback tools and instructions
  say how to tell the two apart: an entry acknowledged on or before its
  scheduled day was filed ahead of time, while a missed-run check-in always
  comes on a later day. A skip with reason `other` and a note like "Made room
  for <run>" was cleared off the day another run moved onto.

### Fixed

- **A schedule could be attached to a running plan, and everything downstream
  mis-typed itself.** Nothing enforced the docstring's "create it with
  `activity_type: 'strength'`": the plan's session counts absorbed the gym days
  (a running plan reporting 27 sessions — 15 queued runs plus 12 strength),
  calendar entries for gym sessions were stamped `activityType: "running"`, and
  the iOS app rendered the run block as a gym cycle purely because a schedule
  was present. `PUT /api/plans/{id}/schedule` now 400s on a non-strength plan.
  Guarded on write only, so an existing plan can't start 404-ing on read.

- **Calendar strength entries carried the plan's activity type, not the
  session's.** One entry could claim two vocabularies at once: `activityType:
  "strength"` beside a `completed` flag computed against
  `traditionalStrength`. They now agree.

- **An edit ack updated the composition but not the item title.** `title` is a
  column and `displayName` a key inside `workout_data`; writing only the blob
  left the list title describing the previous session ("Easy 35 min" on a
  30-minute run) with nothing marking which of the two was stale. The ack now
  re-syncs the title — but **only when it was tracking the composition**. A
  title that already diverged is a deliberate label (coaches annotate the list
  title, "… (cap 140) — OPTIONAL", while the watch name stays terse), and
  overwriting it on every ack destroys that. The old blob is still in hand at
  ack time, so "was it tracking?" is an exact question rather than a guess.

- **Ramp warnings nobody could act on.** A layoff inside the 4-week baseline
  window drags the baseline down and inflates every ratio measured against it:
  after a 9-day break, a return at 19 km against a true 17.6 km/wk base scored
  1.71× and three `critical`s that could only be cleared by prescribing
  detraining. Zero weeks are still counted — dropping them would silently
  redefine the average as "the weeks you happened to run", and let a two-week
  layoff resume at full volume with no warning at all — but a degenerate
  window now caps severity at `warn` and the warning ships its constituent
  weeks (`baseline_weeks`) so the number can be checked instead of trusted.
  The check was also non-monotonic in break length: one week longer and
  `MIN_BASELINE_KM` disabled it entirely, so a *longer* layoff produced
  *fewer* warnings.

- **`update_queued_workout` destroyed data on any item past `pending`.** It
  read the current composition back from the pending-only endpoint, so for a
  synced item it started from `{}` and the PATCH then dropped `displayName`,
  `activityType`, `location`, `warmup` and `cooldown`, and nulled
  `scheduled_date`. It now reads through the full listing and refuses to write
  at all when the item isn't found, rather than writing a partial blob.

- **Plan create/update responses left `progress` and `finishable` at their
  defaults.** `progress: null` reads as "not computed", but `finishable: false`
  is a plausible-looking value indistinguishable from a real one — the same
  plan in the same second answered `true` on `get`. Both are now computed on
  every response that returns a plan.

- **MCP tool inputs.** Optional object/array params render as `anyOf` with no
  top-level `"type"`, and a client reading `schema["type"]` to decide whether a
  value is structured finds nothing and sends JSON as a string — so `metadata`
  and `blocks` arrived as `str` and were rejected. The annotations and the
  emitted schema were both already correct; the string arrives anyway, and it
  arrives from the model composing the call, which no server-side schema change
  can reach. All nine affected params now accept a JSON string. Separately,
  `summary`'s 280-character limit lived only in prose, so it 422'd at the
  backend instead of failing tool validation, and `PlanStatus` omitted
  `archived` — a value already in use.

- **`get_missed_workouts` lost a moved run for good.** Any feedback entry hid
  the run, so one that was moved and then also went past its new day was
  never reported. A move's entry now only settles the day the run left.

## [0.1.14] — 2026-09-19

### Added

- **`GET /api/workouts/queue/scheduled?from=<ISO datetime>` — the watch
  schedule a device should have.** Delivered queue items (`fetched`/`synced`)
  scheduled at or after `from`, as compositions in the same shape as the
  pending endpoint, ordered by date. `synced` is recorded per account, not per
  device: once one install confirms an item, the pending endpoint never offers
  it again. So a reinstall or a new phone came up with an empty watch
  schedule, an empty calendar and no upcoming runs, while the plan still
  listed every run. The iOS app now diffs this list against its WorkoutKit
  schedule on every sync and re-schedules what's missing. Completed and
  skipped items are excluded, which is what keeps an acknowledged coach delete
  (→ `skipped`) from coming back.

### Fixed

- **Moving a missed run now re-dates its queue item.** Feedback with
  `action: "move"` recorded the new date only on the feedback row, while the
  app re-dated the run on the watch. The queue item kept the old day, so the
  calendar, schedule validation and the coach all saw the run where it no
  longer was, and a restore on a new phone would have skipped it as past. The
  item's `scheduled_date` and `workout_data.scheduledDate` now follow the move
  (normalised to whole-second UTC for the app's decoder). Dismissed moves and
  completed or skipped items are left alone, as with skip.

### Changed

- **The Docker image installs exactly what `uv.lock` pins** (`uv sync --locked`)
  instead of resolving the `pyproject.toml` ranges at build time. Every build
  used to pick up whatever versions were newest that day. That is how fastmcp
  4.0 broke CI with no change in this repo, and the image was exposed the same
  way. The build now also fails if the lock has drifted from `pyproject.toml`.
  CI installs the same way.

## [0.1.13] — 2026-08-01

### Fixed

- **The Health screen's range toggle moved the data but not the numbers.**
  Every summary stat was computed over a hardcoded tail rather than the
  selected range — sleep over the last 14 nights, steps over the last 30 days,
  macros and energy over the last 21 logged days, the protein dots over 12
  weeks, the table over 8 rows. Switching 30d → 1y refetched a year and then
  averaged the same trailing window, so only the recovery and weight *line
  shapes* changed. On this data the steps average read 6,711 at all three
  settings; it should read 6,711 / 4,208 / 5,397.

  Sleep and steps now cover the whole selected range, and **aggregate into ISO
  weeks beyond 30 days** — 365 daily bars in a 1080-unit viewBox is a ~3px
  slot, which is neither readable nor a usable hover target. Their headings
  say so (`Sleep · weekly`, `Steps · weekly average`) and the tooltip reports
  how many days back each bar.

  Two averaging traps that the weekly view makes easy to fall into, avoided:
  the headline is averaged over **days in range, not over the bars**, since a
  bar is already a mean and a 3-day week would otherwise weigh the same as a
  7-day one; and a sleep stage is averaged over the nights that **recorded
  stages**, not all nights, or a night with no breakdown drags every stage
  down and the stack falls short of its own total.

  Nutrition charts scale their window with the range but are deliberately
  **not** bucketed into weeks: they plot *logged* days, which are sparse, and
  a weekly mean over two logged days is an anecdote wearing the costume of a
  summary. The week-by-week table now states its cap ("most recent 12 of 31
  weeks") instead of silently stopping, which reads as "that is all the data
  there is".

## [0.1.12] — 2026-08-01

### Added

- **Per-domain data consent.** The athlete chooses in the iOS app which
  categories of health data the coach may read — `training`, `recovery`,
  `body`, `activity`, `nutrition` — and the app reports the set on every
  launch. `PUT /api/me/data-consent` stores it (`GET` reads it back); the set
  replaces wholesale rather than merging, `training` is always included, and
  unknown domain strings are stored rather than rejected so a newer app can't
  have its consent push broken by an older server.

  The default for an athlete who has never reported is **all five domains**.
  An absent record means "not yet reported", not "restricted": an install
  predating consent had no way to limit anything, and reading that silence as
  a restriction would strip a working coach of its context. The window where a
  failed push leaves a domain shared is one app launch.

- **The MCP advertises only the tools the athlete shares.** `get_nutrition`,
  `get_nutrition_summary` and `get_health_metrics` are dropped from
  `tools/list` when their domains aren't shared. Filtering the list rather
  than refusing the call is the point: a tool that is listed and then errors
  produces a coach that retries, apologises and tells the athlete to go enable
  sleep tracking — the nagging the app's own surfaces exist to avoid. A tool
  that was never listed is never reasoned about.

- **Reads are column-filtered, not just tool-filtered.** `recovery`, `body`
  and `activity` are columns of one `daily_health_metrics` row, so tool-level
  filtering alone would disclose all three together. Requests carrying
  `X-Consent-Scope` (which the MCP sends on every call it makes) get the row
  with unshared columns **absent** — not null, since null already means "not
  tracked" and the coach would report a gap the athlete doesn't have. The
  athlete's own dashboard and the iOS app send no such header and are
  unaffected. `GET /api/nutrition*` and the sleep-sample read answer 403 when
  their domain isn't shared, with a message that says *not shared*, never
  *not recorded*.

- Admin **Users** screen shows what each athlete shares, flagging
  **"not reported"** in amber — otherwise a consent push that never lands is
  indistinguishable from an athlete who chose everything.

- **Dashboard: "Energy in vs out" on the Health screen.** The energy-balance
  numbers the API has computed since 0.1.10 were never surfaced anywhere. The
  Nutrition block now leads with a per-day chart of food logged against energy
  burned, and the week-by-week table gained **In / Out / Balance** columns
  (`expenditure.tdee_kcal_avg` and `balance_kcal_avg`, each with the day count
  backing it).

  Drawn as a bullet chart — burn is the container, food is how much of it got
  filled — because shading the difference as its own block made it read as a
  second *stacked* segment, i.e. as something added to intake rather than the
  room left above it. A day is paired only when it holds both a complete
  intake and a complete TDEE: **today is always excluded** (health metrics
  carry no `partial` flag, so a day in progress stores the hours elapsed and
  looks like a genuinely low-burn day), and a day missing basal gets no burn
  line rather than falling back to active alone — active is about a third of
  the total, so that fallback would invent a ~2000 kcal deficit out of a
  missing column.

- **Dashboard: hover tooltips on every chart.** All nine hand-rolled SVG charts
  (recovery, sleep, weight, steps, energy balance, macros, protein per kg,
  heart-rate trace, cadence) now report the value under the pointer, with the
  hovered mark highlighted and the rest dimmed. Line and dot charts also get a
  crosshair and an on-line marker. They previously carried SVG `<title>`
  elements, which the browser renders as a slow native tooltip that can't show
  more than one line and never appears on a line chart's individual points.

  One primitive in `components/charts.tsx` (`useChartHover` + `ChartTooltip`)
  rather than nine implementations. It resolves the pointer against the wrapper
  element's rect, not the SVG: every chart here stretches a fixed viewBox with
  `preserveAspectRatio="none"`, so viewBox units are not screen pixels and the
  event's SVG coordinate is meaningless. The tooltip pins to the top corner
  *away* from the hovered mark instead of tracking it — a tooltip centred on
  the mark covers it whenever the card is short (150px card vs ~140px
  tooltip), and one that tracks horizontally has no width it can clamp itself
  to without measuring, so it overflows on a narrow screen.

### Changed

- **`GET /api/nutrition/summary` respects consent per block.** The payload is
  named for nutrition but carries `body` (weight) and `expenditure`
  (active/basal energy) too, so gating it on `nutrition` alone would have
  disclosed both. `body` and the weight-derived `protein_g_per_kg` need
  `body`; `expenditure` — including the balance, which is not reportable
  without a TDEE — needs `activity`.

- **Domain guidance moved from the server instructions onto the tools.** The
  instructions are fixed when a connection opens, before any middleware runs,
  so they reach every athlete regardless of what they share — a page about
  nutrition tooling for a coach with no nutrition tool. Tool descriptions ship
  only when their tool does, and they already carried most of the same text in
  near-identical words. The instructions keep what holds for every athlete
  (training, continuity, plans, queue, units); the health and nutrition
  guidance now lives on `get_health_metrics` and `get_nutrition_summary`.

- `auth_events` gained `data_consent_changed`, written only when the reported
  set actually differs. `data_consent_reported_at` is stamped on every report
  so "never reported" stays distinguishable from "reported, unchanged" — one
  timestamp cannot answer both questions.

## [0.1.11] — 2026-07-31

### Fixed

- **`weight_change` is a fitted trend, not last-minus-first.** Weigh-in
  conditions vary systematically — clothed or not, before or after a meal —
  so differencing the first and last reading reports the gap between two
  arbitrary conditions as a trend. On a real six-day series alternating
  between two conditions ~2.4 kg apart, with the mean flat throughout, that
  yielded **+2.9 kg**; a least-squares fit across the readings' span gives
  +1.78. The `body` block now also carries **`weigh_ins`** (how many readings
  back the numbers — the coverage count every other average in this response
  already had) and **`weight_sd`** (the scatter the fit sits in).

  `weight_sd` matters more than the improved point estimate, and the fit is
  deliberately not sold as a fix: where weigh-in conditions correlate with
  time — as they do here, the heavier readings falling ~1.3 days later on
  average — the condition is confounded with the trend and no estimator can
  separate them from the readings alone. Reporting the scatter alongside is
  what makes a change of the same order as its own noise visible as such.
  `weight_start`/`weight_end` are unchanged; they remain raw facts.

### Changed

- **Nutrition MCP instructions trimmed in favour of signal.** The energy-balance
  guidance told the model what to conclude ("prefer `weight_change` when the two
  disagree"), which on noisy weight data means preferring one artifact over
  another. It now states only what the payload cannot reveal — that
  `weight_change` is a fit rather than a difference, that basal is an estimate,
  and that under-reported intake biases the computed deficit larger — and
  points at `weigh_ins`/`weight_sd` so the model can judge coverage itself.

## [0.1.10] — 2026-07-31

### Added

- **Energy expenditure, so intake has something to be weighed against.**
  `daily_health_metrics` already held `active_energy_burned` — movement plus
  exercise, the "leeway you earned" figure a food logger shows — but total
  daily expenditure also needs the resting half, so this adds
  **`basal_energy_burned`** (HealthKit estimates it directly; no BMR formula
  over a profile). `GET /api/nutrition/summary` gains an **`expenditure`**
  block per period: average active, basal, TDEE and energy balance, aligned on
  the same buckets as intake, body weight and training load, so "am I eating
  for my training?" stays one call. `get_nutrition_summary` and
  `get_health_metrics` surface it to the coach.

  Three things the shape is deliberate about. **TDEE is active + basal and
  nothing else** — active already includes workout calories, so adding
  `training.energy_kcal` on top double-counts every session. **Balance is
  averaged over days holding both a complete intake and a complete TDEE**,
  not by differencing the two period averages, which would silently compare a
  3-day mean against a 7-day one; each average carries its own day count for
  the same reason `days_logged` accompanies intake. And **today is excluded**:
  health metrics have no `partial` flag, so a day still in progress stores
  only the hours elapsed and would read as a genuinely low-burn day.

  Basal is null until a syncing client sends it, in which case TDEE and
  balance are null too and active reports alone — degraded, not broken.

### Changed

- **The MCP's blanket "do not compute an energy balance" is now a calibrated
  rule.** That instruction was written when only the intake side existed;
  with expenditure available the useful answer is a direction, not a refusal.
  The coach is now told to report balance directionally and never as a
  measured quantity, because the two error sources compound rather than
  cancel — self-reported intake skews low, which biases the *computed* deficit
  larger, so a "500 kcal deficit" is routinely nearer 200 — and that scale
  weight over 3–4 weeks is the arbiter, being the one number in the block that
  isn't modelled. When weight and balance disagree, the balance is wrong.

## [0.1.9] — 2026-07-30

### Added

- **`clear` on the nutrition upsert, and `DELETE /api/nutrition/{date}`.**
  Omitted fields never overwrite — the rule that lets an older client ship
  fewer fields safely — but that left a client unable to retract what it has
  *stopped* reporting: gating a field app-side froze the stored value instead
  of removing it. `clear: ["micros", "potassium_mg"]` on a day nulls the named
  fields explicitly (omission means "no opinion", `clear` means "known
  absent"); sending a value for a field also named in `clear` is a 422 rather
  than a silent guess, and non-clearable names are rejected. The DELETE drops
  a whole day, for rows that should never have been stored — a stray day a
  backfill swept in. Neither is exposed through the MCP: the coach reads
  nutrition, it does not edit it.

### Fixed

- **Six more nutrition fields reclassified as lower bounds, not totals.**
  0.1.8 called out `micros` and `potassium_mg` but listed sodium, fiber, sugar
  and saturated fat as reliable — inferred from their values merely looking
  plausible, which proves nothing about completeness. In fact only
  `energy_kcal`, `carbs_g`, `protein_g` and `fat_g` are daily totals;
  `sodium_mg`, `fiber_g`, `sugar_g`, `saturated_fat_g`, `cholesterol_mg`,
  `potassium_mg` and every key in `micros` sum only those logged foods whose
  database entry carried the field. They ship ungated on purpose — a lower
  bound is still useful — and nothing in the wire format marks them, so the
  MCP instructions and tool docs now carry the classification: "at least X" is
  sound, inferring a deficiency or an excess never is, and trends in a bounded
  field track logging detail as much as diet.

## [0.1.8] — 2026-07-30

### Fixed

- **Micronutrient sums are no longer presented as intake.** Verified against
  real food-logger data on 2026-07-30: potassium read 23–206 mg and iron
  0.2–2.8 mg on 1,100–2,600 kcal days — 5–12% of any plausible intake. The
  cause is upstream of this server and of the syncing app: food databases carry
  energy and macros on nearly every entry but micronutrients on only a
  fraction, so a day's `micros` and `potassium_mg` faithfully sum a sparse
  subset of what was eaten. Macros are sound over the same rows
  (macro-derived kcal reconciles with reported kcal within ±11%). The MCP
  server instructions and both nutrition tool docstrings now state which
  fields are reliable (energy, carbs, protein, fat, saturated fat, fiber,
  sugar, sodium) and forbid inferring a deficiency from the rest — without
  this, the first coaching conversation to read those numbers would report a
  severe deficiency that does not exist. Also documents that null
  `water_ml`/`caffeine_mg` means unreported, never zero intake.

### Notes

- MCP-side and documentation only. The Docker image is unchanged from 0.1.7
  apart from the version string; self-hosters running the MCP should pull the
  repo, others have nothing to gain from upgrading.

## [0.1.7] — 2026-07-30

### Added

- **Nutrition.** Daily dietary totals synced from HealthKit — energy, carbs,
  protein, fat, saturated fat, fiber, sugar, sodium, potassium, cholesterol,
  water, caffeine, plus an open `micros` map for anything else a food-logging
  app writes. New `daily_nutrition` table (migration `c3n4u5t6r7i8`),
  `POST/GET /api/nutrition` with the same "null fields never overwrite"
  upsert contract as health metrics, and `entry_count`/`sources` recording
  logging adherence. An absent row means *not tracked*, never *ate nothing*;
  `partial: true` marks a day synced while still in progress and keeps it out
  of every average until a later sync completes it.
- **`GET /api/nutrition/summary`** — intake, body weight and training load
  aligned on the same weeks or months, with `protein_g_per_kg` and
  `days_logged`/`days_in_period` coverage on every row. Diet against
  performance is the question this feature exists for, and answering it
  previously meant three queries and re-deriving week boundaries by hand.
  Bucketing is pure and unit-tested (`app/nutrition_summary.py`), done in
  Python rather than SQL `date_trunc` because nutrition is keyed by local date
  while workouts carry an instant — pass `timezone` to attribute a
  late-evening workout to the day the athlete actually ran it.
- **MCP tools `get_nutrition` and `get_nutrition_summary`**, with server
  instructions that push the coach toward the summary and spell out how to
  read the data honestly: check coverage before averaging, treat
  self-reported intake as trend-not-total, and judge weight against diet over
  3–4 weeks rather than week to week.
- **Dashboard: a Nutrition block on the Health screen** — macro composition,
  energy intake, protein per kg against the 1.6–2.0 g/kg band, and a
  week-by-week table carrying intake, weight change and training load
  together. Partial days are dimmed rather than hidden.
- The demo seeder now seeds nutrition, deliberately imperfect (a fifth of days
  unlogged, one week missed entirely, today partial) so the demo exercises the
  coverage signals rather than an unrealistically complete log.

### Notes

- The iOS app does not yet ship nutrition; until it does, the tables and
  screens stay empty. App-side spec: `docs/app-nutrition-handoff.md`.

## [0.1.6] — 2026-07-24

### Fixed

- **`POST /api/plan-notes` now accepts `kind: "feedback"`.** The plan-completion
  flow wrote feedback notes ORM-side and the MCP's `append_plan_note` advertised
  the kind, but the request schema's pattern predated it — so authoring one via
  the API 422'd. Note kinds are now single-sourced in `NOTE_KINDS` (used by both
  the create and update schemas).
- **The MCP surfaces the API's error detail instead of a bare status code.**
  A validation failure used to reach the LLM as an opaque
  `Client error '422 Unprocessable Content'`, leaving it to retry the same
  payload blindly. The MCP's HTTP client now parses the response body (including
  FastAPI's field-level validation errors) into the raised message, e.g.
  `Training API returned 422 for POST /api/plan-notes: summary: String should
  have at most 280 characters`.

## [0.1.5] — 2026-07-23

### Added

- **Sample-free workout detail.** `GET /api/workouts/{id}?include_samples=false`
  replaces the raw per-second arrays in `data` (GPS `route`, `cadence`,
  `heartRate`) with a compact `data.samplesSummary` — per-series count and
  avg/min/max, plus jitter-filtered elevation gain/loss for the route. A GPS
  run's detail response shrinks from ~650 kB to a few kB. The MCP's
  `get_workout_detail` and `get_workout_activities` now always request the
  compact form (the full payload, doubled by MCP text+structured serialization,
  exceeded 1 MB and broke LLM clients); `get_workout_heartrate` and
  `get_workout_splits` still serve the raw series. The default response is
  unchanged, so the dashboard's route map and charts are unaffected.

## [0.1.4] — 2026-07-23

### Added

- **Per-token client visibility.** Each API token now remembers the last
  client `User-Agent` seen on it (written alongside the existing throttled
  `last_used_at` bookkeeping — an agent change, e.g. an app update, always
  writes immediately). Token lists in the dashboard (admin Users screen and
  own Settings) show a compact client label — e.g. `Loopback iOS 1.0`,
  `browser` — with the full string on hover, and the `lastUserAgent` field is
  on both token wire shapes. Groundwork for the iOS app's version handshake:
  once the app sends `Loopback-iOS/<version>`, the admin can answer "which
  devices still run an old app" before shipping a breaking change.

## [0.1.3] — 2026-07-23

### Added

- **Stranded-device visibility.** A device still presenting a revoked,
  expired, or deactivated-account bearer token used to fail with silent 401s;
  those rejections now appear as `token_rejected` events in the admin
  auth-activity feed. Expired/inactive rejections name the user and token
  ("alice's token 'iPhone' rejected — expired"); unknown tokens can't be
  attributed and show a short token fingerprint instead, so repeats are
  recognizable. Events are throttled per device (per source IP for unknown
  tokens) to at most one per 6 hours, so a retrying device or a scanner can't
  flood the feed.

## [0.1.2] — 2026-07-23

### Added

- **First-run setup screen.** A fresh install now greets the browser with a
  create-admin-account screen instead of a dead login form: the dashboard
  detects that no admin password exists (`GET /api/auth/setup`) and walks you
  through creating the account (`POST /api/auth/setup`), landing you signed
  in. The endpoints close permanently once a passworded admin exists — a
  deactivated admin keeps them closed, and an existing passworded account can
  never be taken over; lockout recovery stays the CLI. The POST is
  rate-limited like login and completing setup shows up in the admin
  auth-activity feed. `BOOTSTRAP_ADMIN_PASSWORD` works unchanged for
  headless/scripted installs and skips the screen entirely.

## [0.1.1] — 2026-07-23

### Added

- **Server-managed backups.** The server now backs itself up: a nightly
  `pg_dump` into the `/backups` mount (`BACKUP_TIME`, default 03:30 container
  time; newest `BACKUP_KEEP` dumps retained, default 30), a catch-up backup
  shortly after startup when the newest dump is stale, and — new safety net —
  an automatic dump **right before pending database migrations** run on an
  upgrade. The admin System screen gains a **Back up now** button
  (`POST /api/admin/backup`). Set `BACKUP_ENABLED=false` to keep managing
  backups yourself; freshness reporting works either way.

### Changed

- The compose `/backups` mount is read-write by default now (was `:ro`).
  Host-managed setups should add `:ro` back in an override file alongside
  `BACKUP_ENABLED=false`.
- The Docker image includes `postgresql-client` (pg_dump).

## [0.1.0] — 2026-07-23

First tagged release — everything before this shipped straight from `main`.

### Highlights

- **Workout storage & analytics** for all HealthKit workout types (running,
  cycling, strength, …) with splits, heart-rate samples, cadence, GPS routes,
  and summary aggregation by week/month/year
- **Apple Watch training queue**: structured workouts (intervals, pace alerts)
  served as WorkoutKit compositions to the companion iOS app, with device
  inventory, edit/delete actions, and missed-workout feedback
- **Training plans** with goals, guardrails, and phases; recurring weekly
  strength schedules; a unified calendar merging runs and strength sessions
  with conflict flags; an explicit plan-completion flow
- **Plan validation** — a deterministic schedule "linter": weekly-ramp and
  taper checks, missing down weeks, back-to-back hard days, guardrail breaches
- **Daily health metrics**: sleep, heart rate, HRV, weight, VO₂max, steps,
  body composition
- **Multi-user auth**: argon2 passwords, per-device revocable API tokens,
  rate-limited login, and an auth audit trail
- **Web dashboard** (React SPA served same-origin by the API): athlete screens
  for overview/calendar/workouts/plans/notes/health/queue, plus an admin
  console for user/token management and system monitoring
- **MCP server** so any MCP client can act as an AI running coach over your
  own data (stdio or streamable HTTP, per-user token passthrough, coaching
  playbook)
- **Self-host niceties**: single `.env` configuration, GHCR multi-arch images
  (amd64/arm64), automatic migrations on startup, backup-freshness reporting,
  and an isolated demo stack with a synthetic-athlete seeder

[0.1.1]: https://github.com/aderaaij/loopback-training-server/releases/tag/v0.1.1
[0.1.0]: https://github.com/aderaaij/loopback-training-server/releases/tag/v0.1.0
