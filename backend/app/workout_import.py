"""Storing a workout that came out of a file, next to the ones the phone sends.

The same outing can reach the server twice: once in a file and once from the
phone, which gets it from Apple Health. The two have nothing in common but
their times, so that is what they are told apart by (`find_twin`).

- **The file comes second:** nothing is added. When the workout from the phone
  has no route or splits and the file does, it gets the file's samples
  (`fill_in`): Garmin's app, for one, writes workouts to Health without them.
- **The phone comes second:** its version takes the place of the imported one,
  because it is the one that is kept up to date, and takes over what the
  athlete and the coach have put on it since (`take_over`). It keeps the
  file's samples where it has none of its own.

A workout with samples from a file carries `FROM_FILE` in its `data`. The phone
sends a workout two or three times, whole; `samples_to_store` then writes over
what it sends and leaves the rest, where it would otherwise replace everything.
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import ColumnElement, bindparam, case, func, select, update
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session

from app.models.fuel import FuelEntry
from app.models.user import User
from app.models.workout import Workout, WorkoutAnalysis
from app.recording import IMPORTED

FROM_FILE = "samplesFromFile"

# Two recordings of one outing start and stop within moments of each other. A
# short watch workout inside a long gym session is not one of those, so the
# time they share is held against the longer of the two. What kind of workout
# they say they are is not: one app's hike is another's walk.
_SHARED = 0.7


def was_imported(source: str | None) -> bool:
    return (source or "").startswith(IMPORTED)


def _shared(a: Workout, start: datetime, end: datetime) -> float:
    longest = max(a.end_date - a.start_date, end - start).total_seconds()
    both = (min(a.end_date, end) - max(a.start_date, start)).total_seconds()
    return both / longest if longest > 0 else 0.0


def find_twin(db: Session, user: User, start: datetime, end: datetime, imported_only: bool = False) -> Workout | None:
    """The athlete's workout that is the same outing as one between these
    moments. Call it holding `one_at_a_time`."""
    query = select(Workout).where(Workout.user_id == user.id, Workout.start_date < end, Workout.end_date > start)
    if imported_only:
        query = query.where(Workout.source.startswith(IMPORTED, autoescape=True))
    found = [w for w in db.scalars(query) if _shared(w, start, end) >= _SHARED]
    return max(found, key=lambda w: _shared(w, start, end), default=None)


def fill_in(db: Session, workout: Workout, data: dict[str, Any]) -> bool:
    """Give a workout the samples of a file when it has no splits and no route
    itself. What it has stays."""
    if not data.get("splits") and not data.get("route"):
        return False
    from_file = bindparam("from_file", {**data, FROM_FILE: True}, type_=JSONB)
    filled = db.execute(
        update(Workout)
        .where(
            Workout.id == workout.id,
            func.coalesce(func.jsonb_typeof(Workout.data["splits"]), "null") == "null",
            func.coalesce(func.jsonb_typeof(Workout.data["route"]), "null") == "null",
        )
        .values(data=from_file.concat(Workout.data))
        .execution_options(synchronize_session=False)
    )
    return filled.rowcount > 0


def samples_to_store(data: dict[str, Any]) -> ColumnElement:
    """What an upload makes of the `data` of a workout that is there already."""
    sent = bindparam("new_data", data, type_=JSONB)
    return case((Workout.data.has_key(FROM_FILE), Workout.data.concat(sent)), else_=sent)


def take_over(db: Session, imported: Workout, workout: Workout) -> None:
    """Put the phone's workout, just added, in the place of the imported one."""
    db.flush()
    fill_in(db, workout, imported.data)
    old: uuid.UUID = imported.id
    for table in (WorkoutAnalysis, FuelEntry):
        db.execute(
            update(table)
            .where(table.workout_id == old)
            .values(workout_id=workout.id)
            .execution_options(synchronize_session=False)
        )
    if imported.plan_link_manual:
        workout.plan_workout_id = imported.plan_workout_id
        workout.plan_link_manual = True
        workout.plan_deviation = imported.plan_deviation
        workout.session_as_run = imported.session_as_run
    elif workout.plan_workout_id is None and imported.plan_workout_id is not None:
        # The phone names no session, so the one found for the import stands.
        # As if made by hand, or the phone's next upload would take it off.
        workout.plan_workout_id = imported.plan_workout_id
        workout.plan_link_manual = True
        workout.session_as_run = imported.session_as_run
    if imported.shoe_confirmed:
        workout.shoe_id = imported.shoe_id
        workout.shoe_confirmed = True
    if workout.effort_score is None:
        workout.effort_score = imported.effort_score
    db.delete(imported)
    db.flush()
