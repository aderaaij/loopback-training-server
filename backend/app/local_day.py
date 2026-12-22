"""Which calendar day a moment belongs to.

Workouts and planned sessions are stored as instants, and the athlete reads
them as days: "Thursday's run", "this week". Every such day used to be the
UTC date of the instant. That is the athlete's own day only near
Greenwich. In New York a run started after 19:00 or 20:00 fell on tomorrow,
in Sydney a run before 10:00 or 11:00 fell on yesterday, and with it a gym
session missed its planned date and a Sunday evening run was counted in the
week after.

The rules, in one place:

- **A recorded workout** is read in the zone it was recorded in
  (`workout.time_zone`), when the upload said which. An Apple Watch workout
  always does: HealthKit keeps the zone as `HKTimeZone` in the workout's
  metadata, which the app has uploaded from the start. So a race abroad stays
  on the day it was run, wherever the athlete lives and whatever the account
  is set to later.
- **A workout that names no zone** (most other apps: Hevy, Strava, Garmin)
  is read in the athlete's zone, `users.timezone`.
- **A planned session** (`workout_queue.scheduled_date`) is read in the
  athlete's zone, which is what the phone does with the same instant when it
  puts the session on the watch.
- **Today** is today in the athlete's zone.
- **With no zone on the account, the athlete's zone is UTC**, which is what
  everything was before, so an install where nobody sets one changes only
  where a workout itself says where it was.

The athlete's zone is where they live, set by them and not followed from the
phone: a zone that moved with a trip would move the days of every zone-less
workout and planned session with it, and move them back afterwards. Zones are
IANA names, which carry their own daylight saving history, so a past day does
not move when the clocks change.

Days that arrive as days (health metrics, nutrition, setbacks, the dates of
a strength schedule, what is on the watch) are the phone's or the coach's
calendar days already and never pass through here.
"""

from datetime import date, datetime, time, timedelta, timezone, tzinfo
from functools import lru_cache
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

UTC = timezone.utc

# The longest name in the IANA database is 32 characters; the columns hold 64.
MAX_ZONE_NAME = 64

PERIODS = ("week", "month", "year")

# A window around a day reaches up to a month past it, and Python's dates end
# at the years 1 and 9999. A day outside these is a mistyped one.
FIRST_YEAR = 2
LAST_YEAR = 9998


@lru_cache(maxsize=1024)
def _load(name: str) -> ZoneInfo | None:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        # OSError: a name that is a directory of the database ("America").
        return None


def zone(name: object) -> ZoneInfo | None:
    """The IANA zone with this name, or None for anything that is not one.

    Never raises: the name can come from a workout's metadata, written by
    whichever app recorded it.
    """
    if not isinstance(name, str) or not name or len(name) > MAX_ZONE_NAME:
        return None
    return _load(name)


def has_room(day: date) -> bool:
    """Whether the days around this one can be worked out. Also takes an
    instant (a `datetime` is a `date`)."""
    return FIRST_YEAR <= day.year <= LAST_YEAR


def athlete_zone(user) -> tzinfo:
    """The zone this athlete's days are counted in: their own, or UTC."""
    return zone(user.timezone) or UTC


def now() -> datetime:
    """The current instant. Its own function so tests can set the clock."""
    return datetime.now(UTC)


def today_for(user) -> date:
    """Today's date where the athlete is."""
    return now().astimezone(athlete_zone(user)).date()


def day_in(instant: datetime, tz: tzinfo) -> date:
    """The calendar day of an instant in a zone."""
    if instant.tzinfo is None:
        instant = instant.replace(tzinfo=UTC)
    return instant.astimezone(tz).date()


def workout_day(start: datetime, recorded_in: str | None, fallback: tzinfo) -> date:
    """The day a workout was done: in its own zone, or failing that in
    `fallback` (the athlete's zone)."""
    return day_in(start, zone(recorded_in) or fallback)


def instants_around(first: date, last: date) -> tuple[datetime, datetime]:
    """Bounds `[lo, hi)` holding every instant that is on one of the days
    `first`..`last` in any zone.

    Zones run from UTC-12 to UTC+14, so a day reaches at most a day past its
    UTC date on either side. A query takes this window and the caller keeps
    the rows whose own day is in range.
    """
    lo = datetime.combine(first - timedelta(days=1), time.min, tzinfo=UTC)
    hi = datetime.combine(last + timedelta(days=2), time.min, tzinfo=UTC)
    return lo, hi


def period_start(day: date, period: str) -> date:
    """First day of the week (Monday), month or year holding `day`."""
    if period == "week":
        return day - timedelta(days=day.weekday())
    if period == "month":
        return day.replace(day=1)
    if period == "year":
        return day.replace(month=1, day=1)
    raise ValueError(f"unknown period: {period!r}")
