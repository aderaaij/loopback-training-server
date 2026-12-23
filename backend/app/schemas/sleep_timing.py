"""The answer of `GET /api/health/sleep/nights`. snake_case, like the rest of
the sleep routes. How each figure is worked out is in `app/sleep_timing.py`.
"""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel


class SleepNight(BaseModel):
    # The day the athlete woke up.
    date: date
    # First falling asleep and last waking up of the main sleep, with the
    # offset of the night's own zone. Not when they went to bed.
    fell_asleep: datetime
    woke_up: datetime
    # Where the night was slept, or `timezone` when that is not known.
    time_zone: str
    # These three add up to the time from fell_asleep to woke_up.
    asleep_seconds: float
    awake_seconds: float
    unrecorded_seconds: float
    # Recorded awake stretches between falling asleep and waking up, however
    # short.
    awakenings: int
    # Naps, and any other sleep of the date.
    other_sleep_seconds: float
    # False for a night still going on or with under three hours of sleep;
    # those are left out of `typical`.
    counted: bool


class TypicalNight(BaseModel):
    status: Literal["ok", "not_enough_nights"]
    # Nights behind the figures, and how many it takes.
    nights: int
    min_nights: int
    # Clock times ("23:12"); null without enough nights.
    fell_asleep: str | None
    fell_asleep_spread_minutes: int | None
    woke_up: str | None
    woke_up_spread_minutes: int | None


class SleepNightsRead(BaseModel):
    # The zone of the nights of which it is not known where they were slept.
    timezone: str
    # Whether that zone is the athlete's own setting. False: it is the one the
    # request named, or UTC because nothing said otherwise.
    timezone_is_athletes: bool
    start_date: date
    end_date: date
    typical: TypicalNight
    nights: list[SleepNight]
