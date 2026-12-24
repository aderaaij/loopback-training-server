import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select

from app import session_as_run, session_dates
from app.auth import CurrentUser
from app.database import DbSession
from app.garmin_watch import only_garmin
from app.local_day import athlete_zone
from app.models.action import WorkoutAction
from app.models.inventory import WorkoutInventory
from app.models.queue import WorkoutQueue
from app.models.workout import Workout
from app.routes.queue import _scheduled_date_from_data, queue_item_for_session_id, with_readable_date
from app.schemas.action import ActionCreate, ActionCreatedRead, ActionRead
from app.step_results import WATCH_LAG, surely_ran, with_dropped_edit_noted, with_edit_noted
from app.tenancy import get_owned, one_at_a_time
from app.was_skipped import set_composition

router = APIRouter()


def _inner_id(item: WorkoutQueue) -> uuid.UUID | None:
    raw = (item.workout_data or {}).get("id")
    try:
        return uuid.UUID(str(raw)) if raw else None
    except ValueError:
        return None


def _id_on_watch(db, user, sent: uuid.UUID) -> uuid.UUID:
    """The id the watch has a session under, for an action that names the
    session by either of the two ids the coach can read.

    A queue item has its own id, and its composition carries another one
    inside. The app schedules a session under the first, and takes an
    action's workout id at its word: an edit sent under the inner id removed
    nothing, and put a second copy of the session on the watch under an id
    no queue item has. The run that fulfilled it then counted for nothing
    and the session read as missed.

    So the id is settled here. Whichever of the two the phone last reported
    on the watch is the one; sessions edited before this was fixed are there
    under the inner id. With both reported, the action goes where it was
    sent. With neither (nothing reported yet), it is the queue item's own,
    which is where a session is put.
    """
    item = queue_item_for_session_id(db, user.id, sent)
    if item is None:
        return sent
    ids = {item.id, _inner_id(item) or item.id}
    reported = set(
        db.scalars(
            select(WorkoutInventory.id).where(WorkoutInventory.user_id == user.id, WorkoutInventory.id.in_(ids))
        ).all()
    )
    if len(reported) == 1:
        return reported.pop()
    if sent in reported:
        return sent
    return item.id


def _new_action(db, user, payload: ActionCreate) -> WorkoutAction:
    """The action, addressed to the id the watch has, with an edit's
    replacement under that same id: the app schedules a composition under
    the composition's own, so the two must not differ."""
    target = _id_on_watch(db, user, payload.workout_id)
    composition = None
    if payload.composition is not None:
        composition = {**with_readable_date(payload.composition, user), "id": str(target)}
        composition = _readable_edit(db, user, target, composition)
    return WorkoutAction(user_id=user.id, workout_id=target, action=payload.action, composition=composition)


def _readable_edit(db, user, workout_id: uuid.UUID, composition: dict) -> dict:
    """An edit's composition with a date the phone can read. One it cannot
    fails the whole list of edits and deletes. A time without an offset is the
    athlete's own, as in a new edit; an edit without a date keeps the
    session's."""
    raw = composition.get("scheduledDate")
    if session_dates.readable(raw):
        return composition
    when = session_dates.read(raw, athlete_zone(user))
    if when is None:
        item = queue_item_for_session_id(db, user.id, workout_id)
        when = item.scheduled_date if item is not None else None
    return session_dates.repaired(composition, when)


def _created(db, user, action: WorkoutAction) -> ActionCreatedRead:
    """The action, saying so when its workout is neither in the athlete's
    queue nor on the watch as the phone last reported it. Not refused: a
    session can be on the watch before the phone has reported it, and deleting
    one that is not there is harmless. But the coach took the plain answer to
    mean that the change was made."""
    out = ActionCreatedRead.model_validate(action)
    if queue_item_for_session_id(db, user.id, action.workout_id) is None:
        if db.get(WorkoutInventory, (user.id, action.workout_id)) is None:
            out.warning = (
                "No queued workout has this id, and the watch has not reported one. "
                "The action is stored, but it probably changes nothing: check the id "
                "against the queue and the watch inventory."
            )
    return out


@router.get("", response_model=list[ActionRead])
def get_pending_actions(db: DbSession, user: CurrentUser):
    q = select(WorkoutAction).where(WorkoutAction.user_id == user.id).order_by(WorkoutAction.created_at)
    actions = [ActionRead.model_validate(a) for a in db.scalars(q).all()]
    for a in actions:
        if a.composition is not None:
            a.composition = _readable_edit(db, user, a.workout_id, a.composition)
    return actions


@router.post("", response_model=ActionCreatedRead, status_code=status.HTTP_201_CREATED)
def create_action(payload: ActionCreate, db: DbSession, user: CurrentUser):
    [created] = _store(db, user, [_new_action(db, user, payload)])
    return created


@router.post("/batch", response_model=list[ActionCreatedRead], status_code=status.HTTP_201_CREATED)
def create_actions_batch(payload: list[ActionCreate], db: DbSession, user: CurrentUser):
    actions = []
    # A microsecond apart: the phone applies them in the order of created_at,
    # and the database would give the whole batch the same one.
    now = datetime.now(timezone.utc)
    for n, item in enumerate(payload):
        action = _new_action(db, user, item)
        action.created_at = now + timedelta(microseconds=n)
        actions.append(action)
    return _store(db, user, actions)


def _ran_before(db, user, item: WorkoutQueue, action: WorkoutAction) -> bool:
    """Whether the session was run before this edit of it was even queued, so
    that the stored one is what was run. The phone can acknowledge an edit
    long after the run, and the coach then compared the run with a session
    nobody ran.

    `completed` alone does not say it: an edit can reach the watch, be run,
    and be acknowledged after that. Only the start of the runs that count for
    the session does. With none, or one that started later, it is unknown
    which version was run, and the edit is taken as it always was. So it is
    when the stored one may not be what the watch had at the start of the run
    (app/step_results.py): there is nothing to protect then, and the edit may
    be the one that puts it right.
    """
    last_start = db.scalar(
        select(func.max(Workout.start_date)).where(Workout.user_id == user.id, Workout.plan_workout_id == item.id)
    )
    return last_start is not None and last_start < action.created_at and surely_ran(item.workout_data, last_start)


def _apply(db, user, action: WorkoutAction) -> None:
    """Make the change an action asks for on the queue item, and drop the
    action. The caller holds the athlete (`one_at_a_time`) and commits."""
    # The app acks an action only after applying it on the watch — mirror the
    # confirmed change onto the queue item so validation, /context, and future
    # edits don't keep reading pre-action state.
    # By the id the watch has it under, which is not always the queue
    # item's own (see _id_on_watch).
    item = queue_item_for_session_id(db, user.id, action.workout_id)
    if item is not None:
        db.refresh(item, with_for_update=True)
    # Before the edit replaces what earlier runs were of, and after it for
    # the runs that waited to know whether the watch had it.
    session_as_run.keep(db, item)
    if item is not None and action.action == "edit" and _ran_before(db, user, item, action):
        item.workout_data = with_dropped_edit_noted(
            item.workout_data,
            action.composition,
            since=action.created_at,
            until=datetime.now(timezone.utc) + WATCH_LAG,
        )
    elif item is not None:
        if action.action == "edit" and action.composition is not None:
            # `title` is a column, `displayName` a key inside workout_data —
            # writing only the blob left the list title describing the *old*
            # session ("Easy 35 min" on a 30-minute run) with no way to tell
            # which one was stale.
            #
            # Only re-sync a title that was *tracking* the composition. A title
            # that already diverged is a deliberate label — coaches annotate
            # them ("… (cap 140) — OPTIONAL") where the watch name stays terse —
            # and blindly overwriting it destroys that on every edit ack. The
            # old blob is still in hand here, so "was it tracking?" is an exact
            # question, not a guess.
            old_name = (item.workout_data or {}).get("displayName")
            new_name = action.composition.get("displayName")
            # Both cut to the column: an edit that cannot be acknowledged is
            # applied on the watch again at every sync, and a title that was
            # cut is still tracking the name it was cut from.
            tracking = item.title == (old_name[:255] if isinstance(old_name, str) else old_name)
            if isinstance(new_name, str) and new_name and tracking:
                item.title = new_name[:255]
            # The phone may have put it on the watch at any moment since the
            # action was queued.
            set_composition(
                item,
                with_edit_noted(
                    item.workout_data,
                    action.composition,
                    since=action.created_at,
                    until=datetime.now(timezone.utc) + WATCH_LAG,
                ),
            )
            item.scheduled_date = _scheduled_date_from_data(action.composition) or item.scheduled_date
        elif action.action == "delete" and item.status != "completed":
            # Removed from the watch: retire the item like a skipped session
            # so it stops counting as a scheduled run or schedule collision.
            item.status = "skipped"
    db.delete(action)
    session_as_run.keep(db, item)


def settle(db, user) -> None:
    """Make every waiting change now, in the order the phone would have, for
    an athlete without one (app/garmin_watch.py): no phone will ever come to
    say that it did. The caller commits."""
    one_at_a_time(db, user)
    db.flush()
    waiting = select(WorkoutAction).where(WorkoutAction.user_id == user.id)
    for action in db.scalars(waiting.order_by(WorkoutAction.created_at, WorkoutAction.id)).all():
        if action.composition is not None:
            action.composition = _readable_edit(db, user, action.workout_id, action.composition)
        _apply(db, user, action)
        # The next one may be of the same session.
        db.flush()


def _store(db, user, actions: list[WorkoutAction]) -> list[ActionCreatedRead]:
    """Store new actions and say what became of them."""
    at_once = only_garmin(db, user)
    if at_once:
        one_at_a_time(db, user)
    db.add_all(actions)
    db.flush()
    for action in actions:
        db.refresh(action)
    out = [_created(db, user, action) for action in actions]
    if at_once:
        for answer in out:
            item = queue_item_for_session_id(db, user.id, answer.workout_id)
            answer.applied = item is not None
            if item is None:
                answer.warning = "No queued workout has this id, so nothing was changed. Check it against the queue."
            elif answer.action == "edit" and item.status in ("completed", "skipped"):
                answer.warning = (
                    f"This session is already {item.status}, so the watch does not show it and this change "
                    "does not bring it back. Queue a new session if the athlete should do it."
                )
        settle(db, user)
    db.commit()
    return out


@router.delete("/{action_id}", status_code=status.HTTP_200_OK)
def acknowledge_action(action_id: uuid.UUID, db: DbSession, user: CurrentUser):
    # See app/session_as_run.py.
    one_at_a_time(db, user)
    action = get_owned(db, WorkoutAction, action_id, user)
    if action.composition is not None:
        # As the phone was handed it, which is what it applied.
        action.composition = _readable_edit(db, user, action.workout_id, action.composition)
    _apply(db, user, action)
    db.commit()
    return {"ok": True}
