"""Daily health data from Garmin Connect, as the phone would have sent it.

An athlete with a Garmin watch and no iPhone app has their days in Garmin
Connect. This reads them from the Garmin Connect Personal API and stores them
through the code behind the phone's uploads, so the coach, the Health screen
and everything worked out from these tables needs to know nothing of Garmin.
The API's description is a third party's copy: a field that is missing or odd
costs that field, and never the sync.

**Requests.** Five per batch of `BATCH_DAYS` days, each for the whole batch
(daily summaries, sleep, HRV, VO2 max, weight), and one for each day on which
food was logged, because the food log has no range. The daily summary says
which days those are. The newest days go first, so a limit reached halfway
costs the oldest ones.

**What goes where**, and what does not:

- *Resting heart rate.* The summary gives the lowest heart rate of the day
  when there is no resting one, without saying so. A resting value that is not
  above the day's minimum is therefore left out.
- *Energy.* The server's total is active + basal. Garmin's active and resting
  energy are defined the same way (its total is their sum), so they go in as
  they are.
- *A day without the watch.* Garmin still estimates resting energy and reports
  0 steps for it. That is "not tracked", so nothing of a day without wellness
  data is stored.
- *Breathing rate* is the average during sleep. That is what an Apple Watch
  measures and what the column holds; Garmin's daily average includes being
  awake and is higher. *Blood oxygen* is the average of the day's readings, as
  from the phone.
- *VO2 max* is the generic (running) figure. Cycling has one of its own, and
  the two are not comparable.
- *Weight* is the day's last reading, with that day's last body fat
  percentage. Garmin has muscle mass, which is not lean mass, so
  `lean_body_mass` stays empty. So does `wrist_temperature`.
- *Menstrual cycle data* exists in that API and is not read.

**HRV is another measure, in the same column.** Garmin's figure is commonly
described as the night's average RMSSD (Garmin itself does not name the
statistic); Apple Health has SDNN from a few short readings. The numbers
cannot be compared with each other. The server never holds this column against
a norm or another person, only against the athlete's own last weeks
(app/metrics_usual.py, app/setback_recovery.py, the chart), and for an athlete
whose HRV all comes from Garmin that works. A column of its own would leave
those three empty. What must not happen is both in one stretch: changing
watches would then look like a change in the athlete. So Garmin's values are
left out while there is a reading of another origin within `HRV_APART` days,
which is as far as any of those comparisons look. Garmin's are whole numbers
and an average of SDNN readings almost never is, which is how the two are told
apart without a column for it.

**Sleep: totals, not a timeline.** The API says when the sleep began and ended
and how long each stage lasted, and not when each stage was. The samples made
from that (`lay_out`) have the right start, end, time per stage, time awake
and number of awakenings, which is all this server reads from them. The order
of the stages is made up, and their source, `TOTALS_ONLY`, says so. They never
mix with samples whose times are real (app/sleep_merge.py). Time asleep is
`sleepTimeSeconds`, never the length of the window, and what Garmin could not
classify is a gap.

Garmin revises a night (the athlete corrects the times, a nap is removed).
Then the samples made from the earlier version go. A night missing from the
answer proves nothing and stays.

**Where a night was slept.** Garmin gives the start and end in GMT and on the
clock, so the difference with GMT is known and the zone is not. When it is the
difference at home, the night was at home. Otherwise it is one of the fixed
zones (`Etc/GMT-9` is nine hours *ahead*), which shows the right clock times.
There are none for half hours; such a night is read in the athlete's zone.

**Today** is stored while it is going on, as the phone does: what compares
health metrics leaves today out, and nutrition has `partial`. A past day can be
incomplete too, when the watch had not synced yet, so a caller should read the
last days again on every sync.

**Failures.** A refused key (401) or the rate limit (429) holds for everything
and is raised, after storing what was read. Anything else costs that kind of
data for the rest of the sync, and is in `HealthResult.failed`. When nothing
at all was answered the first failure is raised, since then it was not about
one kind.
"""

import logging
import math
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone, tzinfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import local_day
from app.daily_writes import one_at_a_time
from app.models.health_metrics import DailyHealthMetrics
from app.models.sleep_sample import SleepSample
from app.models.user import User
from app.routes.health_metrics import bulk_upsert_metrics
from app.routes.nutrition import bulk_upsert_nutrition
from app.schemas.health_metrics import HealthMetricsBulkCreate, HealthMetricsCreate
from app.schemas.nutrition import NutritionBulkCreate, NutritionCreate
from app.sleep_merge import TOTALS_ONLY, Sample
from app.sleep_service import store_samples
from app.sleep_timing import MAX_HOLE, recordings

logger = logging.getLogger(__name__)

# path, query -> decoded JSON, or None for an empty answer. Raises GarminError
# (an exception with `status: int | None`) when it fails.
Get = Callable[[str, dict | None], object | None]

# The sleep endpoint takes 31 days at most.
BATCH_DAYS = 30
# As far as a comparison looks back: 7 days against the 28 before them.
HRV_APART = timedelta(days=35)
# These answers are about the key, not about the data that was asked for.
FOR_EVERYTHING = frozenset({401, 429})
# Garmin's seconds are rounded one by one, so they may add up to a bit more
# than the night they are in.
ROUNDING = 60
# A vitamin or mineral is stored when this share of the day's foods has it, as
# in the app: added up over a few foods it reads as a deficiency.
COVERED = 0.8
# What the phone sends as the name of the app a food was logged in.
FOOD_SOURCE = "Garmin Connect"


@dataclass
class HealthResult:
    # Days with anything stored, and nights with a sleep.
    days: int = 0
    nights: int = 0
    # Kinds that could not be read: daily, sleep, hrv, vo2_max, weight, food.
    # Without `daily` there is no food or water either.
    failed: list[str] = field(default_factory=list)
    # HRV was left out next to readings of another origin (see above).
    hrv_left_out: bool = False


@dataclass
class _Night:
    start: datetime
    end: datetime
    samples: list[Sample]
    zone: str | None
    # The day whose naps are all in the answer, so that others can go.
    naps_known_for: date | None


@dataclass
class _Batch:
    metrics: dict[date, dict] = field(default_factory=dict)
    nutrition: dict[date, dict] = field(default_factory=dict)
    sleeps: list[_Night] = field(default_factory=list)
    nights: set[date] = field(default_factory=set)


class _Reader:
    def __init__(self, get: Get) -> None:
        self._get = get
        self.failures: dict[str, Exception] = {}
        self.answered = False

    def ask(self, kind: str, path: str, query: dict | None = None) -> object | None:
        """The answer, or None when there is none or this kind has failed."""
        if kind in self.failures:
            return None
        try:
            answer = self._get(path, query)
        except Exception as exc:
            # Without a status it is not an answer from Garmin but a fault here.
            if not hasattr(exc, "status") or exc.status in FOR_EVERYTHING:
                raise
            logger.warning("Garmin: could not read %s (status %s)", kind, exc.status)
            self.failures[kind] = exc
            return None
        self.answered = True
        return answer


def sync_health(db: Session, user: User, get: Get, first: date, last: date) -> HealthResult:
    """Read the athlete's days `first` to `last` and store them. Commits per
    batch, and raises what `get` raises when that holds for everything."""
    today = local_day.today_for(user)
    home, home_name = local_day.athlete_zone(user), user.timezone
    result, reader = HealthResult(), _Reader(get)
    days: set[date] = set()
    nights: set[date] = set()

    end = min(last, today)
    while end >= first:
        start = max(first, end - timedelta(days=BATCH_DAYS - 1))
        # No transaction stays open while waiting for Garmin.
        db.commit()
        batch, stopped = _Batch(), None
        try:
            _read(reader, batch, start, end, home, home_name)
        except Exception as exc:
            stopped = exc
        result.hrv_left_out |= _store(db, user, batch, home, today)
        days |= batch.metrics.keys() | batch.nutrition.keys() | batch.nights
        nights |= batch.nights
        if stopped is not None:
            raise stopped
        if reader.failures and not reader.answered:
            raise next(iter(reader.failures.values()))
        end = start - timedelta(days=1)

    result.days, result.nights, result.failed = len(days), len(nights), list(reader.failures)
    return result


# --- Reading ---------------------------------------------------------------


def _read(reader: _Reader, batch: _Batch, first: date, last: date, home: tzinfo, home_name: str | None) -> None:
    """Fill the batch as the answers come in, so that what was read before a
    failure is there."""
    span = f"{first.isoformat()}/{last.isoformat()}"
    query = {"startDate": first.isoformat(), "endDate": last.isoformat()}

    def add(day: date, **values) -> None:
        known = {k: v for k, v in values.items() if v is not None}
        if known:
            batch.metrics.setdefault(day, {}).update(known)

    water: dict[date, dict] = {}
    eaten: dict[date, float] = {}
    for day, row in _by_day(reader.ask("daily", "/usersummary-service/v2/dailysummaries", query), first, last, "data"):
        add(day, **_daily(row))
        drunk = _number(_in(row, "hydration", "consumedInFractionalMl"), 0, 50_000)
        if drunk:
            water[day] = {"water_ml": drunk}
        energy = _number(_in(row, "calories", "consumedValue"), 0, 50_000)
        if energy:
            eaten[day] = energy
    # A day with food waits for its log. Stored without it, a day that was
    # half done at the last sync would count as finished.
    batch.nutrition.update({day: values for day, values in water.items() if day not in eaten})

    for day, row in _by_day(reader.ask("sleep", "/sleep-service/sleep/dailySleepSummariesByDate", query), first, last):
        add(day, respiratory_rate=_number(row.get("averageRespirationValue"), 1, 100))
        found = _sleeps(row, day, home, home_name)
        if found:
            batch.sleeps += found
            batch.nights.add(day)

    for day, row in _by_day(reader.ask("hrv", f"/hrv-service/hrv/daily/{span}"), first, last, "hrvSummaries"):
        hrv = _number(row.get("lastNightAvg"), 1, 500)
        # Whole, because that is how it is recognised later.
        add(day, hrv_sdnn=float(round(hrv)) if hrv else None)

    answer = reader.ask("vo2_max", f"/metrics-service/metrics/maxmet/daily/{span}")
    for day, row in _by_day([_in(r, "generic") for r in _rows(answer)], first, last):
        precise = _number(row.get("vo2MaxPreciseValue"), 5, 120)
        add(day, vo2_max=precise or _number(row.get("vo2MaxValue"), 5, 120))

    weighed = list(_by_day(reader.ask("weight", f"/weight-service/weight/all/{span}"), first, last))
    # In order, so that the day's last reading is the one that stays.
    for day, row in sorted(weighed, key=lambda entry: _number(entry[1].get("timestampGMT"), 0, 1e14) or 0):
        add(day, weight=_kilograms(row.get("weight")), body_fat_percentage=_number(row.get("bodyFat"), 1, 100))

    for day, energy in sorted(eaten.items(), reverse=True):
        log = reader.ask(
            "food",
            f"/nutrition-service/food/logs/{day.isoformat()}",
            {"includeGoals": "false", "includeMedia": "false"},
        )
        if "food" in reader.failures:
            break
        batch.nutrition[day] = water.get(day, {}) | _food(log, energy)


def _daily(row: dict) -> dict:
    """The columns that come from a daily summary."""
    out = {"spo2": _number(_in(row, "pulseOx", "avgValue"), 1, 100)}
    resting = _number(_in(row, "heartRate", "restingValue"), 20, 250)
    lowest = _number(_in(row, "heartRate", "minValue"), 1, 250)
    if resting and lowest and resting > lowest:
        out["resting_heart_rate"] = resting

    if row.get("includesWellnessData") is False:
        return out
    steps = _number(_in(row, "movement", "steps", "value"), 0, 1_000_000)
    active = _number(_in(row, "calories", "burnedActive"), 0, 50_000)
    if row.get("includesWellnessData") is None and not steps and not active:
        return out
    return out | {
        "steps": None if steps is None else int(steps),
        "active_energy_burned": active,
        "basal_energy_burned": _number(_in(row, "calories", "burnedResting"), 1, 50_000),
    }


def _kilograms(value: object) -> float | None:
    """The description says kilograms, and Garmin's own app is known to pass
    grams around. No athlete is in both ranges."""
    grams = _number(value, 10_000, 700_000)
    return grams / 1000 if grams else _number(value, 10, 700)


def _food(log: object, energy: float) -> dict:
    """A day's totals. `energy` is what the daily summary has, for a day that
    was logged in another app and has no foods here."""
    total = _number(_in(log, "dailyNutritionContent", "calories"), 1, 50_000)
    if total is None:
        return {"energy_kcal": energy}
    out = {"energy_kcal": total}
    for column, key in (("carbs_g", "carbs"), ("protein_g", "protein"), ("fat_g", "fat")):
        out[column] = _number(_in(log, "dailyNutritionContent", key), 0, 10_000)

    foods = [food for meal in _rows(_in(log, "mealDetails")) for food in _rows(meal.get("loggedFoods"))]
    if foods:
        out["entry_count"] = len(foods)
    contents = _contents(foods, total)
    for column, key in _NUTRIENTS:
        found = [c[key] for c in contents if key in c]
        if found:
            out[column] = sum(found)
    micros = {}
    for name, key in _MICROS:
        found = [c[key] for c in contents if key in c]
        if found and len(found) >= COVERED * len(foods):
            micros[name] = sum(found)
    if micros:
        out["micros"] = micros
    return out


_NUTRIENTS = (
    ("saturated_fat_g", "saturatedFat"),
    ("fiber_g", "fiber"),
    ("sugar_g", "sugar"),
    ("sodium_mg", "sodium"),
    ("potassium_mg", "potassium"),
    ("cholesterol_mg", "cholesterol"),
)
# The names the app uses.
_MICROS = (("iron_mg", "iron"), ("calcium_mg", "calcium"), ("vitamin_c_mg", "vitaminC"))


def _contents(foods: list[dict], total: float) -> list[dict[str, float]]:
    """What each food holds, for the amount that was eaten.

    The description does not settle whether a food's figures are for one
    serving or for all of them. The day's energy does: the reading that adds
    up to it is the right one, and when neither does there are no details."""
    raw = []
    for food in foods:
        content = food.get("nutritionContent")
        figures = {k: _number(v, 0, 1e6) for k, v in content.items()} if isinstance(content, dict) else {}
        raw.append((_number(food.get("servingQty"), 0, 10_000), {k: v for k, v in figures.items() if v is not None}))

    for per_serving in (True, False):
        if per_serving and any(quantity is None for quantity, _ in raw):
            continue
        scaled = [{k: v * (quantity if per_serving else 1) for k, v in c.items()} for quantity, c in raw]
        if abs(sum(c.get("calories", 0) for c in scaled) - total) <= max(10, 0.02 * total):
            return scaled
    return []


# --- Sleep -----------------------------------------------------------------


def _sleeps(row: dict, day: date, home: tzinfo, home_name: str | None) -> list[_Night]:
    """The night of a daily sleep summary and its naps."""
    start, end = _instant(row.get("sleepStartTimestampGMT")), _instant(row.get("sleepEndTimestampGMT"))
    asleep = _number(row.get("sleepTimeSeconds"), 0, 86_400)
    naps = row.get("dailyNapDTOS")
    out = []
    if start and end:
        where = _zone_name(end, _offset(row.get("sleepEndTimestampLocal"), end), home, home_name)
        samples = lay_out(
            start,
            end,
            asleep=asleep,
            deep=_number(row.get("deepSleepSeconds"), 0, 86_400) or 0,
            core=_number(row.get("lightSleepSeconds"), 0, 86_400) or 0,
            rem=_number(row.get("remSleepSeconds"), 0, 86_400) or 0,
            awake=_number(row.get("awakeSleepSeconds"), 0, 86_400) or 0,
            awakenings=int(_number(row.get("awakeCount"), 0, 1000) or 0),
            zone=where,
        )
        if samples:
            known = isinstance(naps, list) or row.get("napTimeSeconds") == 0
            out.append(_Night(start, end, samples, where, day if known else None))

    for nap in _rows(naps):
        begin, stop = _instant(nap.get("napStartTimestampGMT")), _instant(nap.get("napEndTimestampGMT"))
        if not begin or not stop or any(begin < s.end and stop > s.start for s in out):
            continue
        minutes = _number(nap.get("napEndTimeOffset"), -12 * 60, 14 * 60)
        where = _zone_name(stop, None if minutes is None else timedelta(minutes=minutes), home, home_name)
        length = _number(nap.get("napTimeSec"), 1, 86_400) or (stop - begin).total_seconds()
        samples = lay_out(begin, stop, asleep=length, zone=where)
        if samples:
            out.append(_Night(begin, stop, samples, where, None))
    return out


def lay_out(
    start: datetime,
    end: datetime,
    *,
    asleep: float | None,
    deep: float = 0,
    core: float = 0,
    rem: float = 0,
    awake: float = 0,
    awakenings: int = 0,
    zone: str | None = None,
) -> list[Sample]:
    """Samples from `start` to `end` that add up to these figures.

    The sleep goes stage by stage from the start to the end. The time awake is
    cut into as many pieces as there were awakenings and spread over it, and
    so is the time of which nothing is known, in pieces too short to end the
    sleep (`MAX_HOLE`). Empty when the figures do not fit in the window."""
    window = int((end - start).total_seconds())
    stages = {"deep": int(deep), "core": int(core), "rem": int(rem)}
    known = sum(stages.values())
    total = known if asleep is None else int(asleep)
    if known > total + ROUNDING:
        # The stages contradict the time asleep, so only that is used.
        stages, known = {}, 0
    total = max(total, known)
    stages["unspecified"] = total - known
    awake = int(awake)
    if not 0 < window <= 86_400 or total <= 0 or total + awake > window + ROUNDING:
        return []
    if (over := total + awake - window) > 0:
        less = min(over, awake)
        awake -= less
        longest = max(stages, key=lambda stage: stages[stage])
        stages[longest] -= over - less
        total -= over - less

    hole = window - total - awake
    longest_hole = int(MAX_HOLE.total_seconds())
    breaks: list[tuple[str | None, int]] = _pieces(None, hole, math.ceil(hole / longest_hole))
    # Sleep comes before and after every break, so there is a limit to them.
    room = total - len(breaks) - 1
    if room < (1 if awake else 0):
        return []
    if awake:
        breaks += _pieces("awake", awake, min(max(awakenings, 1), awake, room))

    out: list[Sample] = []
    at, slept = start, 0
    order = [(stage, seconds) for stage, seconds in stages.items() if seconds > 0]

    def add(stage: str | None, seconds: int) -> None:
        nonlocal at
        until = at + timedelta(seconds=seconds)
        if stage:
            out.append(Sample(at, until, stage, TOTALS_ONLY, zone))
        at = until

    for i in range(len(breaks) + 1):
        due = total * (i + 1) // (len(breaks) + 1) - slept
        slept += due
        while due:
            stage, left = order[0]
            part = min(due, left)
            add(stage, part)
            due -= part
            order[0] = (stage, left - part)
            if part == left:
                order.pop(0)
        if i < len(breaks):
            add(*breaks[i])
    return out


def _pieces(stage: str | None, seconds: int, count: int) -> list[tuple[str | None, int]]:
    return [(stage, seconds * (i + 1) // count - seconds * i // count) for i in range(count)]


def _zone_name(moment: datetime, offset: timedelta | None, home: tzinfo, home_name: str | None) -> str | None:
    if offset is None:
        return None
    if moment.astimezone(home).utcoffset() == offset:
        return home_name
    hours, rest = divmod(offset, timedelta(hours=1))
    if rest or not -12 <= hours <= 14:
        return None
    # The sign is the other way round in these names.
    return f"Etc/GMT{-hours:+d}" if hours else "Etc/GMT"


def _offset(local: object, moment: datetime) -> timedelta | None:
    """How far the clock was ahead of GMT."""
    wall = _instant(local, wall=True)
    if wall is None:
        return None
    offset = wall - moment
    quarters = offset / timedelta(minutes=15)
    return offset if quarters == int(quarters) and abs(offset) <= timedelta(hours=14) else None


# --- Storing ---------------------------------------------------------------


def _store(db: Session, user: User, batch: _Batch, home: tzinfo, today: date) -> bool:
    """Store the batch and commit. Returns whether HRV was left out."""
    if batch.sleeps:
        one_at_a_time(db, user.id)
        gone = _replaced(db, user, batch.sleeps, home)
        by_zone: dict[str | None, list[Sample]] = {}
        for sleep in batch.sleeps:
            by_zone.setdefault(sleep.zone, []).extend(sleep.samples)
        # A night away from home is cut at noon there, as when a phone sends it.
        for name, samples in by_zone.items():
            store_samples(db, user.id, samples, gone, local_day.zone(name) or home)
            gone = []
        db.commit()

    left_out = False
    if any("hrv_sdnn" in values for values in batch.metrics.values()) and _other_hrv_near(db, user, batch):
        left_out = True
        for values in batch.metrics.values():
            values.pop("hrv_sdnn", None)
        batch.metrics = {day: values for day, values in batch.metrics.items() if values}
    if batch.metrics:
        rows = [HealthMetricsCreate(date=day, **values) for day, values in sorted(batch.metrics.items())]
        bulk_upsert_metrics(HealthMetricsBulkCreate(metrics=rows), db, user)
    if batch.nutrition:
        rows = [
            NutritionCreate(date=day, **values, sources=[FOOD_SOURCE], partial=day >= today)
            for day, values in sorted(batch.nutrition.items())
        ]
        bulk_upsert_nutrition(NutritionBulkCreate(days=rows), db, user)
    db.commit()
    return left_out


def _other_hrv_near(db: Session, user: User, batch: _Batch) -> bool:
    days = [day for day, values in batch.metrics.items() if "hrv_sdnn" in values]
    stored = db.scalars(
        select(DailyHealthMetrics.hrv_sdnn).where(
            DailyHealthMetrics.user_id == user.id,
            DailyHealthMetrics.date.between(min(days) - HRV_APART, max(days) + HRV_APART),
            DailyHealthMetrics.hrv_sdnn.is_not(None),
        )
    )
    return any(value != round(value) for value in stored)


def _replaced(db: Session, user: User, sleeps: list[_Night], home: tzinfo) -> list[Sample]:
    """The stored samples made from earlier versions of these sleeps, and of
    naps that are gone. A whole sleep at a time: what is left of a night that
    became shorter would otherwise still be joined to it."""
    around = timedelta(days=1)
    rows = db.execute(
        select(
            SleepSample.start_at, SleepSample.end_at, SleepSample.stage, SleepSample.source, SleepSample.time_zone
        ).where(
            SleepSample.user_id == user.id,
            SleepSample.source == TOTALS_ONLY,
            SleepSample.end_at > min(s.start for s in sleeps) - around,
            SleepSample.start_at < max(s.end for s in sleeps) + around,
        )
    )
    new = {sample for sleep in sleeps for sample in sleep.samples}
    complete = {s.naps_known_for for s in sleeps}
    gone: list[Sample] = []
    for earlier in recordings(Sample(*row) for row in rows):
        start, end = earlier[0].start, max(s.end for s in earlier)
        day = local_day.day_in(end, local_day.zone(earlier[-1].zone) or home)
        if day in complete or any(start < s.end and end > s.start for s in sleeps):
            gone += [s for s in earlier if s not in new]
    return gone


# --- Reading odd answers ---------------------------------------------------


def _rows(answer: object, key: str | None = None) -> list[dict]:
    if key and isinstance(answer, dict):
        answer = answer.get(key)
    return [row for row in answer if isinstance(row, dict)] if isinstance(answer, list) else []


def _by_day(answer: object, first: date, last: date, key: str | None = None) -> Iterator[tuple[date, dict]]:
    """The rows that name a day that was asked for."""
    for row in _rows(answer, key):
        try:
            day = date.fromisoformat(str(row.get("calendarDate"))[:10])
        except ValueError:
            continue
        if first <= day <= last:
            yield day, row


def _in(value: object, *keys: str) -> object:
    for key in keys:
        value = value.get(key) if isinstance(value, dict) else None
    return value


def _number(value: object, low: float, high: float) -> float | None:
    """A number between these, or None. Garmin has negative numbers and zeros
    for "no reading" in places."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
        return None
    return float(value)


def _instant(value: object, wall: bool = False) -> datetime | None:
    """A Garmin timestamp in whole seconds: text without a zone, or
    milliseconds since 1970. A GMT one is an instant. With `wall` it is what
    the clock showed, whatever zone it claims, written as if it were UTC."""
    try:
        if isinstance(value, str):
            moment = datetime.fromisoformat(value)
        elif _number(value, 1e11, 1e13):
            moment = datetime.fromtimestamp(value / 1000, timezone.utc)
        else:
            return None
        if wall or moment.tzinfo is None:
            moment = moment.replace(tzinfo=timezone.utc)
        moment = moment.astimezone(timezone.utc).replace(microsecond=0)
    except (ValueError, OverflowError, OSError):
        return None
    return moment if 2000 <= moment.year <= 2199 else None
