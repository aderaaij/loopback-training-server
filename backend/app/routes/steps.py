"""GET /api/workouts/{id}/steps: a structured session's steps, planned against
run. The joining, and when it is refused, is in app/step_results.py."""

import uuid

from fastapi import APIRouter
from sqlalchemy import select

from app.auth import CurrentUser
from app.database import DbSession
from app.models.queue import WorkoutQueue
from app.models.workout import Workout
from app.schemas.steps import WorkoutStepsRead
from app.step_results import NO_SESSION, SESSION_GONE, join
from app.tenancy import get_owned

router = APIRouter()


@router.get("/{workout_id}/steps", response_model=WorkoutStepsRead)
def get_workout_steps(workout_id: uuid.UUID, db: DbSession, user: CurrentUser):
    """Every step of the session a workout counts for: what was asked, what
    was run, and whether it was inside its own target.

    `matched` is false when the watch's records cannot be held against the
    session, and `reason` says why; `steps` is then what the watch recorded,
    with nothing said about what each step was. There is no verdict on the
    run as a whole here: that is `plan_deviation`, which the phone decides.

    The session is looked up by its own id only, unlike an upload's: a link
    that still holds a composition's inner id is from before 0.1.37, when the
    stored session missed the edit the watch ran.
    """
    workout = get_owned(db, Workout, workout_id, user)
    as_run = workout.session_as_run if workout.plan_workout_id is not None else None
    # The one key of `data`, picked in the database: the column also holds the
    # route and every sample series.
    activities = db.scalar(select(Workout.data["activities"]).where(Workout.id == workout.id))
    session = None
    if workout.plan_workout_id is not None:
        session = db.scalars(
            select(WorkoutQueue).where(WorkoutQueue.id == workout.plan_workout_id, WorkoutQueue.user_id == user.id)
        ).first()
    reason, steps = join(
        # As it was run, when that was kept: the session may have been edited
        # or deleted since.
        as_run["composition"] if as_run else session.workout_data if session else None,
        activities,
        started_at=workout.start_date,
        miles=user.units == "imperial",
    )
    if session is None and as_run is None:
        reason = NO_SESSION if workout.plan_workout_id is None else SESSION_GONE
    return WorkoutStepsRead(
        workout_id=workout.id,
        matched=reason is None,
        reason=reason,
        session_id=session.id if session else workout.plan_workout_id if as_run else None,
        session_name=as_run["title"] if as_run else session.title if session else None,
        steps=steps,
    )
