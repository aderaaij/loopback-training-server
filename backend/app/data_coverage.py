"""What data arrives for an athlete, and until when, for GET /api/me/data-coverage.

HealthKit does not tell an app that a permission was refused: it answers as
if there were no data. So the phone cannot say why a figure stopped coming
in, and the athlete sees a chart that ends. What can be said is what did
arrive: per kind of data the first day, the last day, and on how many of the
last 30 days there was any. Whether a gap means a switch that is off, a watch
in a drawer or something never tracked is the athlete's to know, so this
reports days and draws no conclusion.

A kind without any data is in the answer with nulls and a zero, so a client
need not know the list. Days are the athlete's (app/local_day.py): health and
nutrition arrive as the phone's own calendar days, a workout's day is worked
out from where it was recorded, and today is today where the athlete lives.
"""

import uuid
from dataclasses import dataclass
from datetime import date, timedelta, tzinfo

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.local_day import workout_day
from app.models.health_metrics import DailyHealthMetrics
from app.models.nutrition import NUTRIENT_COLUMNS, DailyNutrition
from app.models.workout import Workout

WINDOW_DAYS = 30

# The kinds that are a column of the daily health row, in the order they are
# reported. test_data_coverage.py fails when a new column is in neither this
# nor its own list of columns that are not a kind.
HEALTH_KINDS: dict[str, str] = {
    "sleep": "sleep_duration",
    "restingHeartRate": "resting_heart_rate",
    "hrv": "hrv_sdnn",
    "respiratoryRate": "respiratory_rate",
    "bloodOxygen": "spo2",
    "wristTemperature": "wrist_temperature",
    "steps": "steps",
    "activeEnergy": "active_energy_burned",
    "restingEnergy": "basal_energy_burned",
    "weight": "weight",
    "bodyFat": "body_fat_percentage",
    "leanMass": "lean_body_mass",
    "vo2Max": "vo2_max",
}


@dataclass(frozen=True)
class Coverage:
    kind: str
    first_day: date | None
    last_day: date | None
    # Of the last WINDOW_DAYS days, today included.
    recent_days: int


def coverage(db: Session, user_id: uuid.UUID, tz: tzinfo, today: date) -> list[Coverage]:
    return [
        _workouts(db, user_id, tz, today),
        *_daily(db, user_id, today, DailyHealthMetrics, {k: _has(DailyHealthMetrics, c) for k, c in HEALTH_KINDS.items()}),
        # Water alone is something logged, so any nutrient counts.
        *_daily(
            db, user_id, today, DailyNutrition,
            {"nutrition": or_(*(_has(DailyNutrition, c) for c in NUTRIENT_COLUMNS))},
        ),
    ]


def _has(model, column: str):
    return getattr(model, column).is_not(None)


def _daily(db: Session, user_id: uuid.UUID, today: date, model, kinds: dict) -> list[Coverage]:
    """One pass over the athlete's daily rows for all kinds at once. There is
    a row per day at most, so counting rows counts days."""
    recent = model.date.between(today - timedelta(days=WINDOW_DAYS - 1), today)
    figures = [
        figure
        for present in kinds.values()
        for figure in (
            func.min(model.date).filter(present),
            func.max(model.date).filter(present),
            func.count().filter(present, recent),
        )
    ]
    row = db.execute(select(*figures).where(model.user_id == user_id)).one()
    return [Coverage(kind, *row[i * 3 : i * 3 + 3]) for i, kind in enumerate(kinds)]


def _workouts(db: Session, user_id: uuid.UUID, tz: tzinfo, today: date) -> Coverage:
    # Two small columns of every workout: a day depends on the zone each one
    # was recorded in, which SQL cannot be trusted with (app/local_day.py).
    # Never `Workout` itself or its `data`.
    rows = db.execute(select(Workout.start_date, Workout.time_zone).where(Workout.user_id == user_id)).all()
    days = {workout_day(start, recorded_in, tz) for start, recorded_in in rows}
    if not days:
        return Coverage("workouts", None, None, 0)
    since = today - timedelta(days=WINDOW_DAYS - 1)
    return Coverage("workouts", min(days), max(days), sum(since <= day <= today for day in days))
