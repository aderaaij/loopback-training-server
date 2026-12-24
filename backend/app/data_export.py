"""An athlete's own data as a zip, for GET /api/me/export.

Only whoever runs the server has its database dumps, and a dump holds
everybody. This is the other thing: one account's history in files a person
can open and another program can read. What is in it is `TABLES`, what is
kept out and why is `LEFT_OUT`, and test_data_export.py fails when a table
is in neither, so a new one cannot be forgotten.

How it is made, and why:

- **It is streamed, and never exists on the server.** The zip is compressed
  as it is sent. A few thousand runs of a megabyte each would otherwise have
  to fit in memory or on the server's disk, a proxy would give up waiting for
  the first byte, and a file with somebody's whole history in it would need
  cleaning up after every client that went away. The price is that the size
  is not known beforehand, and that a failure halfway cannot become an error
  status: the connection is cut, and a zip without its end does not open.
- **One workout at a time, everything else a page at a time.** The samples of
  a run are the only big thing. They are copied as the database writes them
  out (`data::text`); only the route is read, for the GPX file.
- **No database connection is held while anything is sent.** Every read has a
  session of its own that is closed before the next chunk leaves. A phone on
  a slow line can take many minutes over a big export, and there are twenty
  connections for everybody. The request's turn (app/database.py) is given
  back before the first byte too. So the export is not one snapshot: a
  workout that arrives halfway may be missing from it.
- **Columns come from the models**, so a column added later is exported
  without anyone thinking of it. `HIDDEN` holds the exceptions, and the test
  refuses a column whose name reads like a secret.
"""

import csv
import io
import json
import math
import re
import uuid
import zipfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import date, datetime, tzinfo
from decimal import Decimal
from typing import Any
from xml.sax.saxutils import escape

from sqlalchemy import Column, Engine, Table, Text, cast, select, tuple_
from sqlalchemy.orm import Session

from app.local_day import UTC, workout_day
from app.models import (
    DailyHealthMetrics,
    DailyNutrition,
    FuelEntry,
    FuelProduct,
    Plan,
    PlanNote,
    PlanReview,
    Setback,
    SetbackCheckin,
    Shoe,
    SleepSample,
    User,
    Workout,
    WorkoutAction,
    WorkoutAnalysis,
    WorkoutFeedback,
    WorkoutInventory,
    WorkoutQueue,
)
from app.step_results import without_history

# Rows read from the database at once, and bytes gathered before they are sent.
_PAGE = 500
_CHUNK = 64 * 1024


@dataclass(frozen=True)
class Exported:
    """One table in the export. `by` is the column its rows are ordered by,
    one that is never empty."""

    table: Table
    name: str
    by: str
    about: str
    csv: bool = False


TABLES: tuple[Exported, ...] = (
    Exported(User.__table__, "account", "created_at", "your account and its settings"),
    Exported(Workout.__table__, "workouts", "start_date", "every workout, without its samples", csv=True),
    Exported(WorkoutAnalysis.__table__, "workout_analyses", "created_at", "what your coach concluded about a workout"),
    Exported(DailyHealthMetrics.__table__, "health_daily", "date", "health figures per day", csv=True),
    Exported(SleepSample.__table__, "sleep_samples", "start_at", "the sleep stages behind the nights"),
    Exported(DailyNutrition.__table__, "nutrition_daily", "date", "food and drink per day", csv=True),
    Exported(Plan.__table__, "plans", "start_date", "training plans"),
    Exported(PlanReview.__table__, "plan_reviews", "created_at", "your coach's look back on a plan"),
    Exported(PlanNote.__table__, "plan_notes", "created_at", "what your coach remembers"),
    Exported(WorkoutQueue.__table__, "planned_sessions", "created_at", "sessions planned for you, done or not"),
    Exported(WorkoutFeedback.__table__, "missed_sessions", "scheduled_date", "what you said about missed sessions"),
    Exported(WorkoutAction.__table__, "watch_changes", "created_at", "changes waiting to go to the watch"),
    Exported(WorkoutInventory.__table__, "on_the_watch", "synced_at", "sessions last seen on the watch"),
    Exported(Setback.__table__, "setbacks", "start_date", "illnesses and injuries"),
    Exported(SetbackCheckin.__table__, "setback_checkins", "date", "how you felt during a setback"),
    Exported(Shoe.__table__, "shoes", "created_at", "pairs of shoes"),
    Exported(FuelProduct.__table__, "fuel_products", "created_at", "the gels and drinks you saved"),
    Exported(FuelEntry.__table__, "fuel_entries", "created_at", "what you took on a workout, or planned to"),
)

# Tables that are not in the export, and why not.
LEFT_OUT: dict[str, str] = {
    "api_tokens": "keys to the server rather than history; Settings lists them",
    "auth_events": "the server's audit trail, kept for whoever runs it",
    "oauth_authorizations": "an assistant's sign-in while it is going on, gone within minutes",
    "pairing_codes": "codes for connecting a phone, good for minutes",
    "garmin_link": "the key of your Garmin Connect, a credential for another service",
    "garmin_activity": "which Garmin activities the sync has looked at; the workouts themselves are in",
    "invites": "invitations an admin handed out, about somebody else's account",
}

# Columns left out of the tables above. `user_id` is the same on every row.
HIDDEN: dict[str, frozenset[str]] = {"users": frozenset({"password_hash"})}
_HIDDEN_EVERYWHERE = frozenset({"user_id"})


def exported_columns(table: Table) -> list[Column]:
    hidden = _HIDDEN_EVERYWHERE | HIDDEN.get(table.name, frozenset())
    return [c for c in table.columns if c.name not in hidden]


def _belongs_to(table: Table, user_id: uuid.UUID):
    if table is User.__table__:
        return table.c.id == user_id
    if table is SetbackCheckin.__table__:
        # The one table that belongs to an athlete through another.
        return table.c.setback_id.in_(select(Setback.id).where(Setback.user_id == user_id))
    return table.c.user_id == user_id


# ── reading ──


def _rows(engine: Engine, spec: Exported, columns: list[Column], user_id: uuid.UUID) -> Iterator[list[dict]]:
    """The athlete's rows in order, a page at a time, each page read with a
    connection that is given back before the page is handed on."""
    # Where the key is the athlete and an id, the id alone tells their rows apart.
    (key,) = (c for c in spec.table.primary_key.columns if c.name != "user_id")
    order = (spec.table.c[spec.by], key)
    after = None
    while True:
        stmt = (
            select(*columns, order[0].label("_by"), key.label("_key"))
            .where(_belongs_to(spec.table, user_id))
            .order_by(*order)
            .limit(_PAGE)
        )
        if after is not None:
            stmt = stmt.where(tuple_(*order) > tuple_(*after))
        with Session(engine) as db:
            page = [dict(row) for row in db.execute(stmt).mappings()]
        if not page:
            return
        after = (page[-1]["_by"], page[-1]["_key"])
        for row in page:
            del row["_by"], row["_key"]
        yield page
        if len(page) < _PAGE:
            return


# ── writing ──


def _plain(value: Any) -> Any:
    """A column's value as JSON can hold it. Instants are written in UTC."""
    if isinstance(value, datetime):
        return (value.astimezone(UTC) if value.tzinfo else value).isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, Decimal):
        value = float(value)
    if isinstance(value, float) and not math.isfinite(value):
        return None  # JSON has no word for it
    return value


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


# A spreadsheet reads a cell that starts with one of these as a formula, and a
# formula can fetch an address with the other cells in it. Names and titles
# here come from other apps and from the coach. The last four are the
# full-width forms, which some spreadsheets read the same way.
_FORMULA_START = ("=", "+", "-", "@", "\t", "\r", "\n", "＝", "＋", "－", "＠")


def csv_cell(value: Any) -> Any:
    """A value for a CSV file. Text that a spreadsheet would run gets an
    apostrophe in front, which is how a spreadsheet writes "this is text";
    a number, negative ones included, stays a number."""
    value = _plain(value)
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (dict, list)):
        value = _json(value)
    if isinstance(value, str) and value.startswith(_FORMULA_START):
        return "'" + value
    return value


def _xml(text: str) -> str:
    # XML cannot hold control characters at all, not even escaped.
    return escape("".join(c for c in text if c.isprintable()))


def _number(value: Any, limit: float) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    return value if abs(value) <= limit else None


def _instant(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    try:
        moment = datetime.fromisoformat(value)
        if moment.tzinfo is None:
            return None
        return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")
    except (ValueError, OverflowError):
        return None


def gpx(route: Any, name: str, activity: str) -> bytes | None:
    """A route as a GPX 1.1 track, or None when there is none to write. Points
    without a usable position are skipped, and so is (0, 0), which is what a
    watch without a fix reports."""
    if not isinstance(route, list):
        return None
    points: list[str] = []
    for point in route:
        if not isinstance(point, dict):
            continue
        lat = _number(point.get("latitude"), 90)
        lon = _number(point.get("longitude"), 180)
        if lat is None or lon is None or (lat == 0 and lon == 0):
            continue
        # Fixed decimals: XML's decimal type has no 1e-05.
        inside = ""
        altitude = _number(point.get("altitude"), 100_000)
        if altitude is not None:
            inside += f"<ele>{altitude:.2f}</ele>"
        moment = _instant(point.get("timestamp"))
        if moment is not None:
            inside += f"<time>{moment}</time>"
        points.append(f'<trkpt lat="{lat:.7f}" lon="{lon:.7f}">{inside}</trkpt>\n')
    if not points:
        return None
    head = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<gpx version="1.1" creator="Loopback" xmlns="http://www.topografix.com/GPX/1/1">\n'
        f"<trk><name>{_xml(name)}</name><type>{_xml(activity)}</type><trkseg>\n"
    )
    return (head + "".join(points) + "</trkseg></trk>\n</gpx>\n").encode()


def _workout_stem(row: dict, tz: tzinfo) -> str:
    """The name of a workout's files, without the ending. The activity is
    whatever the upload called it, so only letters and digits of it are used:
    a name in a zip is a path where it is unpacked."""
    day = workout_day(row["start_date"], row["time_zone"], tz)
    activity = re.sub(r"[^A-Za-z0-9]+", "", row["activity_type"])[:40] or "workout"
    return f"{day.isoformat()}-{activity}-{row['id']}"


class _Outbox:
    """What the zip has written and nobody has sent yet. It cannot seek, and
    `zipfile` then writes each entry's size behind it instead of in front."""

    def __init__(self) -> None:
        self._parts: list[bytes] = []
        self._size = 0

    def write(self, data) -> int:
        self._parts.append(bytes(data))
        self._size += len(data)
        return len(data)

    def flush(self) -> None:
        pass

    def take(self, at_least: int = 1) -> Iterator[bytes]:
        if self._size >= at_least:
            out = b"".join(self._parts)
            self._parts.clear()
            self._size = 0
            yield out


def export_zip(engine: Engine, user_id: uuid.UUID, tz: tzinfo, made_on: date, version: str) -> Iterator[bytes]:
    """The zip, in chunks. Takes plain values and no user row or session: it
    runs after the request's own session was given back."""
    outbox = _Outbox()

    # What the lists of workouts say on top of the row's own columns.
    def with_day_and_file(row: dict) -> dict:
        stem = _workout_stem(row, tz)
        return {"local_date": stem[:10], **row, "file": f"workouts/{stem}.json"}

    def without_steps_history(row: dict) -> dict:
        return {**row, "workout_data": without_history(row["workout_data"])}

    def same(row: dict) -> dict:
        return row

    # The lightest compression: on a year of runs it was four times as fast as
    # the usual level for a file an eighth bigger, and packing is most of the
    # time an export takes.
    with zipfile.ZipFile(outbox, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as archive:
        archive.writestr("README.txt", readme(tz, made_on, version))

        for spec in TABLES:
            columns = exported_columns(spec.table)
            extend: Callable[[dict], dict] = same
            if spec.table is Workout.__table__:
                columns = [c for c in columns if c.name != "data"]
                extend = with_day_and_file
            elif spec.table is WorkoutQueue.__table__:
                extend = without_steps_history

            with archive.open(f"json/{spec.name}.json", "w") as entry:
                between = "[\n"
                for page in _rows(engine, spec, columns, user_id):
                    for row in page:
                        entry.write((between + _json({k: _plain(v) for k, v in extend(row).items()})).encode())
                        between = ",\n"
                    yield from outbox.take(_CHUNK)
                entry.write(b"[]\n" if between == "[\n" else b"\n]\n")

            if spec.csv:
                with archive.open(f"csv/{spec.name}.csv", "w") as entry:
                    names = [c.name for c in columns]
                    if spec.table is Workout.__table__:
                        names = ["local_date", *names, "file"]
                    entry.write(_csv_lines([names]))
                    for page in _rows(engine, spec, columns, user_id):
                        entry.write(_csv_lines([csv_cell(v) for v in extend(row).values()] for row in page))
                        yield from outbox.take(_CHUNK)
            yield from outbox.take(_CHUNK)

        for name, content in _workout_files(engine, user_id, tz):
            archive.writestr(name, content)
            yield from outbox.take(_CHUNK)

    yield from outbox.take()


def _csv_lines(rows) -> bytes:
    text = io.StringIO(newline="")
    csv.writer(text).writerows(rows)
    return text.getvalue().encode()


def _workout_files(engine: Engine, user_id: uuid.UUID, tz: tzinfo) -> Iterator[tuple[str, bytes]]:
    table = Workout.__table__
    columns = [c for c in exported_columns(table) if c.name != "data"]
    with Session(engine) as db:
        ids = db.scalars(select(table.c.id).where(table.c.user_id == user_id).order_by(table.c.start_date)).all()
    for workout_id in ids:
        with Session(engine) as db:
            row = db.execute(
                select(*columns, cast(table.c.data, Text).label("_data"), table.c.data["route"].label("_route")).where(
                    table.c.id == workout_id, table.c.user_id == user_id
                )
            ).mappings().first()
        if row is None:
            continue  # deleted since the list was read
        row = dict(row)
        samples, route = row.pop("_data"), row.pop("_route")
        stem = _workout_stem(row, tz)
        about = _json({"local_date": stem[:10], **{k: _plain(v) for k, v in row.items()}})
        # The samples go in as the database wrote them: reading all of them
        # only to write them again would be most of the work.
        yield f"workouts/{stem}.json", (about[:-1] + ', "data": ' + samples + "}\n").encode()
        track = gpx(route, f"{stem[:10]} {row['activity_type']}", row["activity_type"])
        if track is not None:
            yield f"gpx/{stem}.gpx", track


def readme(tz: tzinfo, made_on: date, version: str) -> str:
    files = "\n".join(f"  {spec.name:<18}{spec.about}{' (also in csv/)' if spec.csv else ''}" for spec in TABLES)
    return f"""Your Loopback data
==================

Made on {made_on.isoformat()} by Loopback Server {version}, for one account: yours.

KEEP THIS SOMEWHERE PRIVATE. The routes in gpx/ and workouts/ show where you
live and when you are usually out, and the rest is your health history. Nothing
in this file is encrypted.

What is in it
-------------

workouts/   One JSON file per workout with everything stored for it. "data"
            holds what the phone sent along: the GPS route, heart rate and
            other samples, splits, intervals.
gpx/        The route of every workout that has one, for a map or another app.
csv/        Lists to open in a spreadsheet.
json/       Every list, for a program to read:

{files}

The date in a file's name is the day you did the workout, and the long code
after it is the workout's id, which the lists use as well.

Units
-----

Everything is metric, whatever units you chose to read in.

  distances               metres (total_distance, start_distance, at_distance)
  durations               seconds (workouts, sleep, sleep stages); the stage
                          "unspecified" is sleep of which no stage was recorded.
                          Garmin gives the time in each stage and not when it
                          was, so the order of the samples whose source is
                          com.garmin.connect.totals means nothing
  energy                  kilocalories
  heart rate              beats per minute; hrv_sdnn in milliseconds. From
                          Garmin it is the night's average as Garmin gives it,
                          another measure than the SDNN of Apple Health
  effort scores           1 to 10; effort_score is yours, estimated_effort_score
                          the watch's
  weight, lean_body_mass  kilograms
  body_fat_percentage     percent, and so is spo2
  vo2_max                 mL/kg/min
  respiratory_rate        breaths per minute
  wrist_temperature       degrees Celsius
  food                    the unit is in the name: _kcal, _g, _mg, _ml
  samples in "data"       heartRate bpm, cadence steps/min, power watts, speed
                          m/s, strideLength m, verticalOscillation cm,
                          groundContactTime ms

An empty value means nothing was recorded, never zero. Of the food figures only
energy, carbohydrates, protein and fat are whole totals: food apps record the
others for some foods only, so read those as "at least".

Days and times
--------------

A time with +00:00 or Z behind it is in UTC. In workouts, time_zone is the zone
the workout was recorded in, when the phone said which, and local_date is the
day it was there. Workouts without a zone are counted in the time zone of your
account: {tz}.
A date without a time (health, food, plans, setbacks) is a calendar day as your
phone or your coach gave it. created_at and updated_at in health_daily and
nutrition_daily carry no zone: they are the clock of the server's database.

In csv/, a text that a spreadsheet would take for a formula has an apostrophe in
front of it. The JSON files have the text as it is.

What is not in it
-----------------

Your password and the tokens of your devices (the server keeps only a
scrambled form of them, of no use outside it), the key of your Garmin Connect
when you connected it, the server's sign-in log, and anything of other people
on the same server.
"""
