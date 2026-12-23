"""The planned session a workout counts for, as it stood when it was run.

A session can be edited, or deleted, after somebody ran it, and the run was
then held against steps nobody ran, or against nothing. So a workout keeps a
copy (`workout.session_as_run`: `title` and `composition`).

**Only when it is certain.** Step_results.py knows which versions of a session
the watch can have had at a moment (`surely_ran`). The copy is made when only
the stored one was possible, and no edit was still waiting for the phone that
it may already have put on the watch. Otherwise there is no copy, and the
steps are read from the session as it is, with the same check, as before.

**When.** As a workout comes to count for a session, before the session
changes or goes, and once the phone has confirmed something about it, which
is what can settle a doubt. The first copy stays for as long as the workout
counts for that session.

**Who calls `keep` holds the athlete (`tenancy.one_at_a_time`) before any
row, and loads the session after that.** It writes workouts from a session and
an upload does the reverse, and a session read before somebody else's edit
would be judged by what it no longer is.

A copy is about the link, like `plan_deviation`: whoever changes
`plan_workout_id` clears it.
"""

import uuid

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models.action import WorkoutAction
from app.models.queue import WorkoutQueue
from app.models.workout import Workout
from app.step_results import surely_ran, without_history
from app.was_skipped import without_mark


def _ids(item: WorkoutQueue) -> set[uuid.UUID]:
    """The ids an action can name the session by (app/routes/actions.py)."""
    ids = {item.id}
    try:
        ids.add(uuid.UUID(str((item.workout_data or {}).get("id"))))
    except ValueError:
        pass
    return ids


def keep(db: Session, item: WorkoutQueue | None) -> None:
    """Give the workouts that count for this session their copy of it, those
    that have none yet and are certain to be of what is stored now. Does not
    commit."""
    if item is None or not item.workout_data:
        return
    db.flush()
    without = db.execute(
        select(Workout.id, Workout.start_date).where(
            Workout.user_id == item.user_id,
            Workout.plan_workout_id == item.id,
            Workout.session_as_run.is_(None),
        )
    ).all()
    if not without:
        return
    waiting = db.scalar(
        select(func.min(WorkoutAction.created_at)).where(
            WorkoutAction.user_id == item.user_id,
            WorkoutAction.action == "edit",
            WorkoutAction.workout_id.in_(_ids(item)),
        )
    )
    certain = [
        w.id for w in without
        if surely_ran(item.workout_data, w.start_date) and (waiting is None or w.start_date < waiting)
    ]
    if certain:
        copy = {"title": item.title, "composition": without_mark(without_history(item.workout_data))}
        db.execute(
            update(Workout)
            .where(
                Workout.id.in_(certain),
                Workout.plan_workout_id == item.id,
                Workout.session_as_run.is_(None),
            )
            # Nothing about the workout itself changed.
            .values(session_as_run=copy, updated_at=Workout.updated_at)
            .execution_options(synchronize_session=False)
        )
