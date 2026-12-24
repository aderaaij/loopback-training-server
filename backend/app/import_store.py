"""Storing one recording for an athlete: from a file they chose
(app/routes/workout_import.py), or from Garmin Connect (app/garmin_sync.py)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.local_day import athlete_zone, day_in, instants_around
from app.models.queue import WorkoutQueue
from app.models.user import User
from app.models.workout import Workout
from app.recording import Recording, as_upload
from app.routes.workouts import _store_workout
from app.schemas.workout import WorkoutCreate
from app.schemas.workout_import import ImportedWorkout
from app.tenancy import one_at_a_time
from app.was_skipped import set_status
from app.workout_import import fill_in, find_twin


def _session_for(db: Session, user: User, activity: str, recording: Recording) -> WorkoutQueue | None:
    """The planned session this workout was, when only one can be meant: of
    that kind, on that day, and not done yet.

    The phone, which does this for its own workouts, wants the two within six
    hours of each other. Here the day is enough, because someone who trains
    with another watch has no app to put a missed match right with, and the
    time the coach gave a session is often just a time."""
    zone = athlete_zone(user)
    day = day_in(recording.start, zone)
    since, until = instants_around(day, day)
    planned = db.scalars(
        select(WorkoutQueue)
        .where(
            WorkoutQueue.user_id == user.id,
            WorkoutQueue.activity_type == activity,
            WorkoutQueue.status.in_(("pending", "fetched", "synced")),
            WorkoutQueue.scheduled_date >= since,
            WorkoutQueue.scheduled_date < until,
        )
        .with_for_update()
    )
    that_day = [item for item in planned if day_in(item.scheduled_date, zone) == day]
    return that_day[0] if len(that_day) == 1 else None


def store_recording(db: Session, user: User, recording: Recording, chosen: str | None = None) -> ImportedWorkout:
    """`chosen` is what the workout is when the recording does not say. Commits."""
    activity = recording.activity or chosen
    upload = as_upload(recording, activity or "other", user.id)
    about = {
        "activity_type": activity,
        "start_date": recording.start,
        "duration": upload["duration"],
        "total_distance": upload["totalDistance"],
    }
    # Looked for and stored in one go: two imports of a file at once, or one
    # while the phone uploads the same run, must not both find nothing.
    one_at_a_time(db, user)
    there = db.get(Workout, upload["id"]) or find_twin(db, user, recording.start, recording.end)
    if there is not None:
        filled = fill_in(db, there, upload["data"])
        found = {"workout_id": there.id, "activity_type": there.activity_type}
        db.commit()
        return ImportedWorkout(outcome="filled_in" if filled else "already_there", **{**about, **found})
    if activity is None:
        db.rollback()
        return ImportedWorkout(outcome="needs_activity", **about)
    session = _session_for(db, user, activity, recording)
    if session is not None:
        upload["planWorkoutId"] = session.id
        set_status(session, "completed")
        session.completed_at = recording.end
    workout = _store_workout(WorkoutCreate(**upload), db, user)
    return ImportedWorkout(outcome="added", workout_id=workout.id, **about)
