"""A workout read from a file, on its way to being stored.

`fit_file.py` and `gpx_file.py` turn a file into a `Recording`, and
`as_upload` turns that into what the phone sends for a workout
(`DetailedWorkout` in the app). So an imported workout is an ordinary one to
everything that reads it: charts, splits, best efforts, the coach.

The phone does work that has to be done here for a file:

- **Splits**, by the rule of `computeSplits` in the app's
  `WorkoutExtractor.swift`: a split ends at the first point past the kilometre
  (or mile), so it is a few metres over, and what is left at the end is a
  split when it is more than 50 m. Its duration leaves pauses out, its dates
  do not. The distance is the device's own where the file has it, which also
  gives a treadmill run its splits; else it is measured along the route.
- **Thinning**, evenly, to as many points as the phone sends.

The climb per split is not worked out: it is on every read
(`app/elevation.py`).
"""

import math
import statistics
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

# What `Workout.source` of an imported workout starts with. The kind of file
# follows. It is how one is told from a workout the phone sent.
IMPORTED = "loopback.import."

KM = 1000.0
MILE = 1609.344
_MIN_LAST_SPLIT_M = 50
_MAX_ROUTE = 2000
_MAX_SERIES = 1800

ON_FOOT = frozenset({"running", "walking", "hiking"})

# The names the phone app has for kinds of workout (`activityMap` in its
# `WorkoutManager.swift`): what a file's sport is translated to, and what may
# be chosen for a file that names none.
ACTIVITIES = frozenset(
    """running walking cycling hiking swimming crossTraining functionalStrength traditionalStrength yoga
    pilates elliptical rowing stairClimbing hiit coreTraining flexibility cooldown mixedCardio cardioDance
    mindAndBody play other socialDance fitnessGaming skating snowSports downhillSkiing crossCountrySkiing
    snowboarding surfing tennis tableTennis badminton soccer basketball volleyball golf boxing kickboxing
    martialArts climbing jumpRope stairs wheelchairWalk wheelchairRun""".split()
)

# Before this a device had not set its clock yet.
_EARLIEST = datetime(2000, 1, 1, tzinfo=timezone.utc)

Span = tuple[datetime, datetime]
Series = list[tuple[datetime, float]]


class UnreadableFile(Exception):
    """Why a file cannot be imported, in words for the athlete."""


@dataclass
class Point:
    at: datetime
    latitude: float | None = None
    longitude: float | None = None
    altitude: float | None = None
    speed: float | None = None
    distance: float | None = None  # metres since the start


@dataclass
class Recording:
    kind: str  # fit | gpx
    activity: str | None  # None when the file does not say
    start: datetime
    end: datetime
    points: list[Point] = field(default_factory=list)
    # Under the names and in the units of the phone's series.
    series: dict[str, Series] = field(default_factory=dict)
    pauses: list[Span] = field(default_factory=list)
    laps: list[Span] = field(default_factory=list)
    duration: float | None = None  # without the pauses
    distance: float | None = None
    energy: float | None = None
    ascent: float | None = None
    effort: float | None = None
    recorded_by: str | None = None
    # Whether cadence on foot counts one leg, as a FIT file's does. None when
    # the format leaves it open.
    one_leg: bool | None = None
    # Tells this workout from every other, and is the same each time the same
    # file is read.
    key: str = ""


def number(value: Any, low: float = -math.inf, high: float = math.inf) -> float | None:
    """A figure from a file, or None when it is none or cannot be right."""
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        figure = float(value)
    except (ValueError, OverflowError):
        return None
    return figure if math.isfinite(figure) and low <= figure <= high else None


def metres_between(a: Point, b: Point) -> float:
    """Between two points close together, on the earth's own shape: a sphere
    is up to half a percent off, which is 50 m in a 10 km run."""
    lat = math.radians((a.latitude + b.latitude) / 2)
    lon_apart = (b.longitude - a.longitude + 180) % 360 - 180
    north = 111132.954 - 559.822 * math.cos(2 * lat) + 1.175 * math.cos(4 * lat)
    east = 111412.84 * math.cos(lat) - 93.5 * math.cos(3 * lat) + 0.118 * math.cos(5 * lat)
    return math.hypot((b.latitude - a.latitude) * north, lon_apart * east)


def workout_id(user_id: uuid.UUID, recording: Recording) -> uuid.UUID:
    """The same file is the same workout, however often it is imported, and
    another workout for another athlete."""
    return uuid.uuid5(user_id, recording.key)


def _iso(at: datetime) -> str:
    return at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _thinned(items: list, target: int) -> list:
    if len(items) <= target:
        return items
    step = (len(items) - 1) / (target - 1)
    return [items[round(i * step)] for i in range(target)]


def _paused(start: datetime, end: datetime, pauses: list[Span]) -> float:
    return sum(max(0.0, (min(end, until) - max(start, since)).total_seconds()) for since, until in pauses)


class _Averages:
    """The average of a series between two moments, pauses left out. The spans
    asked for follow each other, so the series is walked once."""

    def __init__(self, series: Series, pauses: list[Span]) -> None:
        self._series = [(at, v) for at, v in series if not any(since <= at < until for since, until in pauses)]
        self._next = 0

    def until(self, end: datetime) -> float | None:
        first = self._next
        while self._next < len(self._series) and self._series[self._next][0] <= end:
            self._next += 1
        values = [v for _, v in self._series[first : self._next]]
        return sum(values) / len(values) if values else None


def splits(points: list[Point], series: dict[str, Series], pauses: list[Span], every: float) -> list[dict]:
    measured = [p for p in points if p.distance is not None]
    if len(measured) < 2:
        return []
    averages = {
        name: _Averages(series[key], pauses)
        for name, key in (("averageHeartRate", "heartRate"), ("averageCadence", "cadence"), ("averagePower", "power"))
        if series.get(key)
    }
    out: list[dict] = []
    first, covered = measured[0], 0.0

    def close(last: Point) -> None:
        duration = max(0.0, (last.at - first.at).total_seconds() - _paused(first.at, last.at, pauses))
        split = {
            "index": len(out) + 1,
            "distance": covered,
            "duration": duration,
            "pace": duration / (covered / 1000),
            "startDate": _iso(first.at),
            "endDate": _iso(last.at),
        }
        for name, average in averages.items():
            value = average.until(last.at)
            if value is not None:
                split[name] = value
        out.append(split)

    for before, point in zip(measured, measured[1:]):
        covered += max(0.0, point.distance - before.distance)
        if covered >= every:
            close(point)
            first, covered = point, 0.0
    if covered > _MIN_LAST_SPLIT_M:
        close(measured[-1])
    return out


def _merged(spans: list[Span]) -> list[Span]:
    out: list[Span] = []
    for since, until in sorted(s for s in spans if s[1] > s[0]):
        if out and since <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], until))
        else:
            out.append((since, until))
    return out


def _cadence(cadence: Series, activity: str, one_leg: bool | None) -> Series:
    """On foot the phone counts steps, and many files one leg. Where the file
    does not say which, the figure does: nobody runs at under 100 steps."""
    if activity not in ON_FOOT:
        return cadence
    if one_leg is None:
        moving = [v for _, v in cadence if v > 0]
        one_leg = bool(moving) and statistics.median(moving) < 100
    return [(at, v * 2) for at, v in cadence] if one_leg else cadence


def as_upload(recording: Recording, activity: str, athlete: uuid.UUID) -> dict:
    """The body the phone would have sent for this workout."""
    pauses = _merged(recording.pauses)
    series = {name: values for name, values in recording.series.items() if values}
    if "cadence" in series:
        series["cadence"] = _cadence(series["cadence"], activity, recording.one_leg)

    data: dict[str, Any] = {}
    route = []
    for p in _thinned([p for p in recording.points if p.latitude is not None], _MAX_ROUTE):
        point = {"timestamp": _iso(p.at), "latitude": p.latitude, "longitude": p.longitude}
        if p.altitude is not None:
            point["altitude"] = p.altitude
        if p.speed is not None:
            point["speed"] = p.speed
        route.append(point)
    if route:
        data["route"] = route
    for name, values in series.items():
        data[name] = [{"timestamp": _iso(at), "value": value} for at, value in _thinned(values, _MAX_SERIES)]
    for name, every in (("splits", KM), ("mileSplits", MILE)):
        found = splits(recording.points, series, pauses, every)
        if found:
            data[name] = found
    events = [("lap", since, until) for since, until in recording.laps]
    for since, until in pauses:
        events += [("pause", since, since), ("resume", until, until)]
    if events:
        events.sort(key=lambda e: e[1])
        data["events"] = [{"type": kind, "startDate": _iso(a), "endDate": _iso(b)} for kind, a, b in events]
    if recording.recorded_by:
        data["sourceName"] = recording.recorded_by
    if recording.ascent is not None:
        # The device's own figure, where the phone puts the watch's.
        data["metadata"] = {"HKElevationAscended": f"{recording.ascent:g} m"}

    elapsed = (recording.end - recording.start).total_seconds()
    return {
        "id": workout_id(athlete, recording),
        "activityType": activity,
        "startDate": recording.start,
        "endDate": recording.end,
        "duration": recording.duration or max(0.0, elapsed - _paused(recording.start, recording.end, pauses)),
        "totalDistance": recording.distance,
        "totalEnergyBurned": recording.energy,
        "effortScore": recording.effort,
        "source": IMPORTED + recording.kind,
        "data": data,
    }


def checked(recording: Recording) -> Recording:
    if recording.start < _EARLIEST:
        raise UnreadableFile("The file does not say when the workout was: the device's clock was not set.")
    if recording.start > datetime.now(timezone.utc) + timedelta(days=1):
        raise UnreadableFile("The file says the workout is in the future.")
    if recording.end <= recording.start:
        raise UnreadableFile("There is no workout in the file: it ends where it starts.")
    return recording
