"""The answer of `GET /api/workouts/load`. snake_case, like the rest of the
workouts family. How each figure is worked out is in `app/training_load.py`.
"""

from datetime import date
from typing import Literal

from pydantic import BaseModel


class LoadTally(BaseModel):
    # Effort (1 to 10) times minutes, summed over the workouts that have an
    # effort score. No unit; only comparable within one athlete.
    load: float
    # Minutes of every workout, scored or not.
    minutes: float
    workouts: int
    # Workouts without an effort score, which are not in `load`, and how long
    # they were.
    unscored_workouts: int
    unscored_minutes: float


class ActivityLoad(LoadTally):
    activity_type: str


class LoadTotals(LoadTally):
    scored_workouts: int
    # Of the scored ones: how many used the athlete's own rating, and how
    # many the watch's estimate because there was no rating.
    rated_workouts: int
    estimated_workouts: int
    by_activity: list[ActivityLoad]


class DailyLoad(BaseModel):
    date: date
    load: float
    minutes: float
    workouts: int
    unscored_workouts: int
    # Load per activity done that day; null for one done without a score.
    load_by_activity: dict[str, float | None]


class WeeklyLoad(LoadTally):
    # Monday to Sunday, cut off at the window's edges.
    week_start: date
    week_end: date
    days: int
    # False for the week today falls in, and for one the window cuts short.
    complete: bool
    days_without_workout: int
    by_activity: list[ActivityLoad]


class LoadWindow(LoadTally):
    start_date: date
    end_date: date
    days: int
    days_without_workout: int


class LoadBaseline(LoadWindow):
    # The window's totals brought to seven days: the usual week.
    load_per_week: float
    minutes_per_week: float


class ActivityComparison(BaseModel):
    activity_type: str
    recent_load: float
    baseline_load_per_week: float
    # Null when the baseline has no load for this activity.
    ratio: float | None
    recent_minutes: float
    baseline_minutes_per_week: float


class LoadComparison(BaseModel):
    # ok: `ratio` is there. not_enough_history: under 28 days between the
    # athlete's first workout and the end of `recent`. no_baseline: nothing
    # with an effort score in the baseline window.
    status: Literal["ok", "not_enough_history", "no_baseline"]
    history_days: int
    # The last seven complete days.
    recent: LoadWindow
    # The 28 days before those; fewer, down to 21, when history is shorter.
    baseline: LoadBaseline | None
    # recent.load / baseline.load_per_week, and the same as a percentage
    # above or below the usual week. Context, not a risk score.
    ratio: float | None
    change_percent: int | None
    by_activity: list[ActivityComparison]


class TrainingLoadRead(BaseModel):
    start_date: date
    end_date: date
    timezone: str
    totals: LoadTotals
    comparison: LoadComparison
    # Both newest first. `daily` is null when it was not asked for.
    weekly: list[WeeklyLoad]
    daily: list[DailyLoad] | None
