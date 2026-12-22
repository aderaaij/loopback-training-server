import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.auth import CurrentUser
from app.database import DbSession
from app.models.action import WorkoutAction
from app.models.inventory import WorkoutInventory
from app.models.queue import WorkoutQueue
from app.routes.queue import _scheduled_date_from_data, queue_item_for_session_id
from app.schemas.action import ActionCreate, ActionRead
from app.tenancy import get_owned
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
    composition = None if payload.composition is None else {**payload.composition, "id": str(target)}
    return WorkoutAction(user_id=user.id, workout_id=target, action=payload.action, composition=composition)


@router.get("", response_model=list[ActionRead])
def get_pending_actions(db: DbSession, user: CurrentUser):
    q = select(WorkoutAction).where(WorkoutAction.user_id == user.id).order_by(WorkoutAction.created_at)
    return db.scalars(q).all()


@router.post("", response_model=ActionRead, status_code=status.HTTP_201_CREATED)
def create_action(payload: ActionCreate, db: DbSession, user: CurrentUser):
    action = _new_action(db, user, payload)
    db.add(action)
    db.commit()
    db.refresh(action)
    return action


@router.post("/batch", response_model=list[ActionRead], status_code=status.HTTP_201_CREATED)
def create_actions_batch(payload: list[ActionCreate], db: DbSession, user: CurrentUser):
    actions = []
    # A microsecond apart: the phone applies them in the order of created_at,
    # and the database would give the whole batch the same one.
    now = datetime.now(timezone.utc)
    for n, item in enumerate(payload):
        action = _new_action(db, user, item)
        action.created_at = now + timedelta(microseconds=n)
        db.add(action)
        actions.append(action)
    db.commit()
    for action in actions:
        db.refresh(action)
    return actions


@router.delete("/{action_id}", status_code=status.HTTP_200_OK)
def acknowledge_action(action_id: uuid.UUID, db: DbSession, user: CurrentUser):
    action = get_owned(db, WorkoutAction, action_id, user)
    # The app acks an action only after applying it on the watch — mirror the
    # confirmed change onto the queue item so validation, /context, and future
    # edits don't keep reading pre-action state.
    # By the id the watch has it under, which is not always the queue
    # item's own (see _id_on_watch).
    item = queue_item_for_session_id(db, user.id, action.workout_id)
    if item is not None:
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
            set_composition(item, action.composition)
            item.scheduled_date = _scheduled_date_from_data(action.composition) or item.scheduled_date
        elif action.action == "delete" and item.status != "completed":
            # Removed from the watch: retire the item like a skipped session
            # so it stops counting as a scheduled run or schedule collision.
            item.status = "skipped"
    db.delete(action)
    db.commit()
    return {"ok": True}
