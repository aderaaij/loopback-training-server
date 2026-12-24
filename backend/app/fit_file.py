"""Activities out of a .fit file, what Garmin, Wahoo, Coros, Suunto and others record.

One file can hold several: a triathlon has a session per sport, and each
becomes a workout. The changes between them ("transition") do not.

A FIT file says more than a GPX one, and what it says is used as it is: the
device's own distance and time, its pauses, and how hard the athlete said it
was (`workout_rpe`, asked by newer Garmins after a workout).
"""

import io
from datetime import datetime, timedelta, timezone
from typing import Any

import fitdecode

from app.recording import ON_FOOT, Point, Recording, Series, Span, UnreadableFile, number

# Two and a half days at a record a second. A longer file would keep the
# server busy for minutes.
_MAX_MESSAGES = 250_000
_DEGREES = 180 / 2**31  # a position is stored in parts of half a turn

_BY_SUB_SPORT = {
    "treadmill": "running",
    "indoor_running": "running",
    "indoor_walking": "walking",
    "strength_training": "traditionalStrength",
    "flexibility_training": "flexibility",
    "cardio_training": "mixedCardio",
    "yoga": "yoga",
    "pilates": "pilates",
    "elliptical": "elliptical",
    "stair_climbing": "stairClimbing",
    "indoor_rowing": "rowing",
    "hiit": "hiit",
    "amrap": "hiit",
    "emom": "hiit",
    "tabata": "hiit",
    "indoor_climbing": "climbing",
    "bouldering": "climbing",
    "badminton": "badminton",
    "table_tennis": "tableTennis",
}
_BY_SPORT = {
    "running": "running",
    "cycling": "cycling",
    "e_biking": "cycling",
    "swimming": "swimming",
    "walking": "walking",
    "hiking": "hiking",
    "mountaineering": "hiking",
    "snowshoeing": "hiking",
    "rowing": "rowing",
    "basketball": "basketball",
    "soccer": "soccer",
    "tennis": "tennis",
    "volleyball": "volleyball",
    "golf": "golf",
    "boxing": "boxing",
    "mixed_martial_arts": "martialArts",
    "cross_country_skiing": "crossCountrySkiing",
    "alpine_skiing": "downhillSkiing",
    "snowboarding": "snowboarding",
    "inline_skating": "skating",
    "ice_skating": "skating",
    "rock_climbing": "climbing",
    "floor_climbing": "stairs",
    "surfing": "surfing",
    "hiit": "hiit",
    "jump_rope": "jumpRope",
    "dance": "cardioDance",
    "meditation": "mindAndBody",
    "wheelchair_push_walk": "wheelchairWalk",
    "wheelchair_push_run": "wheelchairRun",
}
# A sport that says nothing about what was done.
_UNSAID = {None, "generic", "all", "training", "fitness_equipment", "multisport"}


def _activity(sport: Any, sub_sport: Any) -> str | None:
    if sub_sport in _BY_SUB_SPORT:
        return _BY_SUB_SPORT[sub_sport]
    if sport in _UNSAID:
        return None
    return _BY_SPORT.get(sport, "other")


def _get(message: Any, *names: str) -> Any:
    """The first of these fields that the message has a value for."""
    for name in names:
        value = message.get_value(name, fallback=None)
        if value is not None:
            return value
    return None


def _moment(message: Any, name: str) -> datetime | None:
    value = _get(message, name)
    return value.astimezone(timezone.utc) if isinstance(value, datetime) else None


def _recorded_by(message: Any) -> str | None:
    words = [w for w in (_get(message, "manufacturer"), _get(message, "garmin_product", "product")) if isinstance(w, str)]
    return " ".join(words).replace("_", " ")[:100] or None


def _messages(content: bytes) -> tuple[dict[str, list], list["Row"]]:
    wanted: dict[str, list] = {n: [] for n in ("file_id", "sport", "session", "lap", "event")}
    rows: list[Row] = []
    read = 0
    try:
        # A checksum that is off is left alone: some devices write none, and
        # what cannot be read fails by itself.
        with fitdecode.FitReader(
            io.BytesIO(content),
            check_crc=fitdecode.CrcCheck.DISABLED,
            error_handling=fitdecode.ErrorHandling.IGNORE,
        ) as reader:
            for frame in reader:
                if frame.frame_type != fitdecode.FIT_FRAME_DATA:
                    continue
                read += 1
                if read > _MAX_MESSAGES:
                    raise UnreadableFile("The file is too long to import.")
                if frame.name == "record":
                    row = _row(frame)
                    if row is not None:
                        rows.append(row)
                elif frame.name in wanted:
                    wanted[frame.name].append(frame)
    except UnreadableFile:
        raise
    except Exception as error:  # the reader raises more than its own errors on a damaged file
        raise UnreadableFile("The FIT file is damaged or breaks off halfway.") from error
    return wanted, rows


def _pauses(events: list) -> list[Span]:
    out: list[Span] = []
    since: datetime | None = None
    for event in events:
        at = _moment(event, "timestamp")
        if _get(event, "event") != "timer" or at is None:
            continue
        kind = str(_get(event, "event_type"))
        if kind.startswith("stop"):
            since = since or at
        elif kind == "start" and since is not None:
            out.append((since, at))
            since = None
    return out


_SERIES = ("heartRate", "cadence", "power", "strideLength", "verticalOscillation", "groundContactTime")
Row = tuple[Point, tuple[float | None, ...]]


def _row(record: Any) -> Row | None:
    """A record as its point and its figures in the order of `_SERIES`. Done
    while reading: the reader's own object for a record is many times as big,
    and a day out has 86,000 of them."""
    at = _moment(record, "timestamp")
    if at is None:
        return None
    lat = number(_get(record, "position_lat"))
    lon = number(_get(record, "position_long"))
    lat = number(lat * _DEGREES, -90, 90) if lat is not None else None
    lon = number(lon * _DEGREES, -180, 180) if lon is not None else None
    if lat is None or lon is None or (lat == 0 and lon == 0):
        lat = lon = None
    point = Point(
        at=at,
        latitude=lat,
        longitude=lon,
        altitude=number(_get(record, "enhanced_altitude", "altitude"), -500, 20_000),
        speed=number(_get(record, "enhanced_speed", "speed"), 0, 200),
        distance=number(_get(record, "distance"), 0, 10_000_000),
    )
    cadence = number(_get(record, "cadence"), 0, 300)
    if cadence is not None:
        cadence += number(_get(record, "fractional_cadence"), 0, 1) or 0.0
    step = number(_get(record, "step_length"), 1, 5000)
    bounce = number(_get(record, "vertical_oscillation"), 1, 1000)
    return point, (
        number(_get(record, "heart_rate"), 20, 254),
        cadence,
        number(_get(record, "power"), 0, 5000),
        step / 1000 if step is not None else None,  # mm to m
        bounce / 10 if bounce is not None else None,  # mm to cm
        number(_get(record, "stance_time"), 1, 5000),
    )


def _points_and_series(rows: list[Row], activity: str | None) -> tuple[list[Point], dict[str, Series]]:
    points = [point for point, _ in rows]
    series: dict[str, Series] = {
        name: [(point.at, figures[i]) for point, figures in rows if figures[i] is not None]
        for i, name in enumerate(_SERIES)
    }
    # As the phone does: a speed series for a run. Anything else has its speed
    # on the points of its route, so it only needs one when it has no route.
    if activity in ON_FOOT or all(p.latitude is None for p in points):
        series["speed"] = [(p.at, p.speed) for p in points if p.speed is not None]
    return points, series


def read_fit(content: bytes) -> list[Recording]:
    messages, rows = _messages(content)
    kind = next((_get(m, "type") for m in messages["file_id"]), None)
    if kind not in (None, "activity"):
        raise UnreadableFile("This FIT file is not a recorded workout. It can be a course, a planned session or settings.")

    by_moment: dict[datetime, Row] = {}
    for row in rows:
        by_moment.setdefault(row[0].at, row)
    timed = [by_moment[at] for at in sorted(by_moment)]
    laps = [
        (start, end)
        for m in messages["lap"]
        if (start := _moment(m, "start_time")) and (end := _moment(m, "timestamp")) and end > start
    ]
    pauses = _pauses(messages["event"])
    recorded_by = next((_recorded_by(m) for m in messages["file_id"]), None)

    sessions = []
    for message in messages["session"]:
        elapsed = number(_get(message, "total_elapsed_time"), 0, 100 * 86400)
        start, written = _moment(message, "start_time"), _moment(message, "timestamp")
        if start is None and written is not None and elapsed:
            start = written - timedelta(seconds=elapsed)
        if start is not None:
            sessions.append((start, elapsed, message))
    sessions.sort(key=lambda s: s[0])

    if not sessions:
        # The battery ran out before the device wrote its summary.
        if len(timed) < 2:
            raise UnreadableFile("There is no recorded workout in this FIT file.")
        sport = messages["sport"][0] if messages["sport"] else None
        activity = _activity(_get(sport, "sport"), _get(sport, "sub_sport")) if sport else None
        points, series = _points_and_series(timed, activity)
        return [
            Recording(
                kind="fit", activity=activity, start=timed[0][0].at, end=timed[-1][0].at, points=points, series=series,
                pauses=pauses, laps=laps, distance=_covered(points), recorded_by=recorded_by, one_leg=True,
            )
        ]

    out = []
    for i, (start, elapsed, message) in enumerate(sessions):
        if _get(message, "sport") == "transition" or str(_get(message, "sub_sport")).endswith("_transition"):
            continue
        since = start if len(sessions) > 1 else datetime.min.replace(tzinfo=timezone.utc)
        until = sessions[i + 1][0] if i + 1 < len(sessions) else datetime.max.replace(tzinfo=timezone.utc)
        own = [r for r in timed if since <= r[0].at < until]
        activity = _activity(_get(message, "sport"), _get(message, "sub_sport"))
        points, series = _points_and_series(own, activity)
        end = start + timedelta(seconds=elapsed) if elapsed else (own[-1][0].at if own else start)
        rpe = number(_get(message, "workout_rpe"), 10, 100)  # tens: 70 is a 7
        out.append(
            Recording(
                kind="fit",
                activity=activity,
                start=start,
                end=end,
                points=points,
                series=series,
                pauses=[p for p in pauses if start <= p[0] and p[1] <= end],
                laps=[lap for lap in laps if since <= lap[0] < until],
                duration=number(_get(message, "total_timer_time"), 1, 100 * 86400),
                distance=number(_get(message, "total_distance"), 1, 10_000_000) or _covered(points),
                energy=number(_get(message, "total_calories"), 1, 100_000),
                ascent=number(_get(message, "total_ascent"), 0, 50_000),
                effort=round(rpe / 10, 1) if rpe is not None else None,
                recorded_by=recorded_by,
                one_leg=True,
            )
        )
    if not out:
        raise UnreadableFile("There is no recorded workout in this FIT file.")
    return out


def _covered(points: list[Point]) -> float | None:
    distances = [p.distance for p in points if p.distance is not None]
    return (max(distances) - min(distances)) or None if distances else None
