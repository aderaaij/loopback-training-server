"""When the athlete slept: each night's start and end, how often it was
broken, and the usual clock times over a stretch of nights.

The daily metrics say how long somebody slept and in which stages. This says
when, from the same raw samples and with the same rule for overlapping
sources (app/sleep_merge.py), so a night two apps recorded is one night here
too, and an app that only guessed at a night the watch followed is left out.

**One sleep.** Samples are joined into a sleep for as long as something was
recorded: an awake stretch inside the night does not end it, however long it
is, because the watch was still following the night. A hole in the recording
of more than an hour does (`MAX_HOLE`): that is what separates a doze on the
sofa from the night after it. A sleep starts where the athlete first fell
asleep and ends where they last woke up. That is not when they went to bed;
the samples of a watch do not say that.

**A sleep belongs to the day it ended on**, and the main sleep of a day is the
one with the most time asleep; what else was slept is in
`other_sleep_seconds`. For a night that is the date the daily totals use. They
go by the clock, from noon to noon, and differ in two places: a sleep past
noon is cut in two there and stays whole here, and a doze in the evening
counts there towards the night after it and here towards its own day.

**Clock times go around.** 23:50 and 00:10 are twenty minutes apart, and
averaging the numbers gives noon. The times are put on a circle first, their
mean direction is where the circle is cut open, and the usual time is the
median from there. No fixed cut works for everybody: noon does for most, and
not for somebody who sleeps after a night shift. Clock times are read in the
zone at that moment, so a night on which the clocks change keeps
the times the alarm clock showed, while durations are real elapsed time.

**Which nights count towards the usual times.** Not a date still going on
(before noon the phone may have sent half a night), and not one whose main
sleep is under three hours (`MIN_COUNTED`): that is a nap, or a watch that
ran out. They are in the list with `counted` false. Under five nights there
is no usual time.

**Where it was slept.** A sample sent soon after the night carries the zone the
phone was in, unless it can have travelled since (routes/sleep.py), and a night is read in the zone of
its last such sample: 23:00 in Tokyo is 23:00. Without one it is read in the
zone passed in, the athlete's own. That holds for nights stored before the
zone was, and for a history sent in one go, so an old trip shows home time.

There is no score, and "regular" is not called good.

Pure: the route loads the samples and passes them in.
"""

import math
from dataclasses import dataclass
from datetime import date, datetime, timedelta, tzinfo
from statistics import median, pstdev
from typing import Iterable

from app.local_day import zone
from app.sleep_merge import Sample, merge_slices, night_window, without_outvoted

MAX_HOLE = timedelta(hours=1)
MIN_COUNTED = timedelta(hours=3)
MIN_NIGHTS = 5

_DAY = 24 * 60
# In bed is not sleep, as in sleep_merge.py.
_NOT_FOLLOWED = "in_bed"
_AWAKE = "awake"


@dataclass(frozen=True)
class Sleep:
    """One sleep, from first falling asleep to last waking up."""

    start: datetime
    end: datetime
    asleep: float  # seconds
    awake: float
    awakenings: int
    zone: str | None = None  # where it was slept, when known

    @property
    def unrecorded(self) -> float:
        """Seconds between start and end that no sample covers."""
        return max((self.end - self.start).total_seconds() - self.asleep - self.awake, 0.0)


def _recordings(samples: Iterable[Sample]) -> list[list[Sample]]:
    """The samples in groups with more than `MAX_HOLE` of nothing between them."""
    groups: list[list[Sample]] = []
    reach: datetime | None = None
    for s in sorted((s for s in samples if s.stage != _NOT_FOLLOWED), key=lambda s: s.start):
        if reach is None or s.start - reach > MAX_HOLE:
            groups.append([])
            reach = s.end
        groups[-1].append(s)
        reach = max(reach, s.end)
    return groups


def _sleep_of(recording: list[Sample]) -> Sleep | None:
    """The sleep in one recording, or None when nobody slept in it."""
    slices = merge_slices(recording, min(s.start for s in recording), max(s.end for s in recording))
    asleep_at = [i for i, (_, _, stage) in enumerate(slices) if stage != _AWAKE]
    if not asleep_at:
        return None
    # Lying awake before falling asleep and after waking up is not in it.
    slices = slices[asleep_at[0] : asleep_at[-1] + 1]

    asleep = awake = 0.0
    awakenings = 0
    before = None
    for start, end, stage in slices:
        seconds = (end - start).total_seconds()
        if stage == _AWAKE:
            awake += seconds
            # Two sources can cut one awake stretch into several slices.
            awakenings += before != _AWAKE
        else:
            asleep += seconds
        before = stage
    known = [s for s in recording if s.zone]
    where = max(known, key=lambda s: s.end).zone if known else None
    return Sleep(slices[0][0], slices[-1][1], asleep, awake, awakenings, where)


def sleeps_in(samples: Iterable[Sample]) -> list[Sleep]:
    """Every sleep in the samples, in order."""
    return [s for r in _recordings(samples) if (s := _sleep_of(r)) is not None]


def usual_clock_time(minutes: list[float]) -> tuple[float, float]:
    """The middle of some clock times (minutes after midnight) and their
    standard deviation in minutes, on a clock that goes around."""
    angles = [2 * math.pi * m / _DAY for m in minutes]
    toward = math.atan2(sum(map(math.sin, angles)), sum(map(math.cos, angles)))
    cut = toward * _DAY / (2 * math.pi)
    away = [(m - cut + _DAY / 2) % _DAY - _DAY / 2 for m in minutes]
    return (cut + median(away)) % _DAY, pstdev(away)


def _clock_minutes(moment: datetime) -> float:
    return moment.hour * 60 + moment.minute + moment.second / 60


def _hhmm(minutes: float) -> str:
    whole = round(minutes) % _DAY
    return f"{whole // 60:02d}:{whole % 60:02d}"


def nights(samples: Iterable[Sample], first: date, last: date, tz: tzinfo, now: datetime) -> list[dict]:
    """The dates from `first` to `last` that have a sleep, newest first. `tz`
    is for a sleep of which it is not known where it was. When `last` is
    today, it is today where the athlete slept."""
    up_to_now = last >= now.astimezone(tz).date()
    by_date: dict[date, list[Sleep]] = {}
    for sleep in sleeps_in(without_outvoted(list(samples), tz)):
        there = zone(sleep.zone) or tz
        day = sleep.end.astimezone(there).date()
        if first <= day <= (max(last, now.astimezone(there).date()) if up_to_now else last):
            by_date.setdefault(day, []).append(sleep)

    out = []
    for day in sorted(by_date, reverse=True):
        main = max(by_date[day], key=lambda s: s.asleep)
        there = zone(main.zone) or tz
        over = now >= night_window(day, there)[1]
        out.append(
            {
                "date": day,
                "fell_asleep": main.start.astimezone(there),
                "woke_up": main.end.astimezone(there),
                "time_zone": str(there),
                "asleep_seconds": main.asleep,
                "awake_seconds": main.awake,
                "unrecorded_seconds": main.unrecorded,
                "awakenings": main.awakenings,
                "other_sleep_seconds": sum(s.asleep for s in by_date[day] if s is not main),
                "counted": over and main.asleep >= MIN_COUNTED.total_seconds(),
            }
        )
    return out


def typical(rows: list[dict]) -> dict:
    """The usual clock times over the nights that count."""
    counted = [r for r in rows if r["counted"]]
    out = {
        "status": "not_enough_nights",
        "nights": len(counted),
        "min_nights": MIN_NIGHTS,
        "fell_asleep": None,
        "fell_asleep_spread_minutes": None,
        "woke_up": None,
        "woke_up_spread_minutes": None,
    }
    if len(counted) < MIN_NIGHTS:
        return out
    out["status"] = "ok"
    for key in ("fell_asleep", "woke_up"):
        middle, spread = usual_clock_time([_clock_minutes(r[key]) for r in counted])
        out[key] = _hhmm(middle)
        out[f"{key}_spread_minutes"] = round(spread)
    return out
