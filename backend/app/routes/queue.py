import logging
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select, update

from app.auth import CurrentUser
from app.database import DbSession
from app.models.plan import Plan
from app.models.queue import WorkoutQueue
from app.models.shoe import Shoe
from app.schemas.queue import (
    QueueBatchCreatedResponse,
    QueueItemCreate,
    QueueItemCreatedRead,
    QueueItemRead,
    QueueItemUpdate,
    QueueStatusUpdate,
    SessionShoeRead,
    SessionShoeUpdate,
)
from app.schemas.validation import ValidationWarning
from app.tenancy import get_owned
from app.validation_service import owned_plan_or_none, run_validation

logger = logging.getLogger(__name__)

router = APIRouter()


def _scheduled_date_from_data(workout_data: dict | None) -> datetime | None:
    """Parse scheduledDate out of a workout composition, if present."""
    raw = (workout_data or {}).get("scheduledDate")
    if not isinstance(raw, str):
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None


def dated_composition(workout_data: dict | None, when: datetime | None) -> dict | None:
    """The composition with `when` as its own date, which is the one the app
    puts the session on the watch by. A date given next to the composition
    (`scheduledDate` on a create or an update) would otherwise move the
    session in every list and not on the watch.

    Whole seconds with a Z: the app's ISO 8601 decoder rejects fractional
    seconds. A composition already on that instant is left as it was written.
    """
    if workout_data is None or when is None:
        return workout_data
    when = when if when.tzinfo else when.replace(tzinfo=timezone.utc)
    written = _scheduled_date_from_data(workout_data)
    if written is not None and written.tzinfo is not None and written == when:
        return workout_data
    return {**workout_data, "scheduledDate": when.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}


def _new_item(user, payload: QueueItemCreate, created_at: datetime | None = None) -> WorkoutQueue:
    return WorkoutQueue(
        user_id=user.id,
        activity_type=payload.activity_type,
        title=payload.title,
        description=payload.description,
        workout_data=dated_composition(payload.workout_data, payload.scheduled_date),
        plan_id=payload.plan_id,
        scheduled_date=payload.scheduled_date or _scheduled_date_from_data(payload.workout_data),
        # Left out, the database fills it in.
        **({"created_at": created_at} if created_at is not None else {}),
    )


def _schedule_check(db, user, plan_id: uuid.UUID | None) -> list[ValidationWarning]:
    """The warnings that go with a create. By now the sessions are stored, so
    a check that fails must not fail the request: the coach would read that as
    nothing queued and queue everything again."""
    try:
        warnings, _ = run_validation(db, user, owned_plan_or_none(db, user, plan_id))
        return [ValidationWarning.model_validate(w) for w in warnings]
    except Exception:
        logger.exception("The schedule check failed; the queued sessions are stored")
        return []


# In a session's composition while a workout counts for a session that had been
# skipped. The status alone forgets that, and a session the coach took off the
# watch has no check-in to say so either.
_SKIPPED_BEFORE = "skippedBefore"


def was_skipped(item: WorkoutQueue) -> bool:
    return bool((item.workout_data or {}).get(_SKIPPED_BEFORE))


def set_status(item: WorkoutQueue, status: str) -> None:
    """Every change to or from completed goes through here, so a skipped
    session that a workout counted for can go back to being skipped."""
    if status != "completed" or item.status != "completed":
        _mark_skipped(item, status == "completed" and item.status == "skipped")
    item.status = status


def set_composition(item: WorkoutQueue, workout_data: dict) -> None:
    """A new composition for a session, which says nothing about whether it
    had been skipped, whatever it was copied from."""
    skipped = was_skipped(item)
    item.workout_data = workout_data
    _mark_skipped(item, skipped)


def _mark_skipped(item: WorkoutQueue, skipped: bool) -> None:
    if skipped:
        item.workout_data = {**(item.workout_data or {}), _SKIPPED_BEFORE: True}
    elif was_skipped(item):
        item.workout_data = {k: v for k, v in item.workout_data.items() if k != _SKIPPED_BEFORE} or None


def queue_item_for_session_id(db, user_id: uuid.UUID, session_id: uuid.UUID) -> WorkoutQueue | None:
    """The queue item a session id from the phone stands for.

    That id is the queue item's own: the app puts a session on the watch
    under the id this server hands it, and names it again when a run counts
    for it. An edit sent under the other id the coach can read, the one
    inside the stored composition, used to put the session on the watch
    under that one, and sessions edited then are still on watches. So an id
    that names no queue item is also looked for inside the compositions. It
    counts when exactly one of the athlete's items carries it; two is a
    guess, and nobody is served by a guess about which session a run was.
    """
    item = db.get(WorkoutQueue, session_id)
    if item is not None:
        return item if item.user_id == user_id else None
    carrying = db.scalars(
        select(WorkoutQueue)
        .where(
            WorkoutQueue.user_id == user_id,
            func.lower(WorkoutQueue.workout_data["id"].astext) == str(session_id),
        )
        .limit(2)
    ).all()
    return carrying[0] if len(carrying) == 1 else None


@router.get("/pending", response_model=list[QueueItemRead])
def get_pending(db: DbSession, user: CurrentUser):
    q = (
        select(WorkoutQueue)
        .where(WorkoutQueue.user_id == user.id, WorkoutQueue.status == "pending")
        .order_by(WorkoutQueue.created_at, WorkoutQueue.scheduled_date, WorkoutQueue.id)
    )
    return db.scalars(q).all()


@router.get("", response_model=list[QueueItemRead])
def list_queue(
    db: DbSession,
    user: CurrentUser,
    queue_status: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=0, le=200),
    offset: int = Query(default=0, ge=0, le=1_000_000),
):
    # Ties are broken by id, or a session created in the same instant as
    # others could be on two pages and another on none.
    q = (
        select(WorkoutQueue)
        .where(WorkoutQueue.user_id == user.id)
        .order_by(WorkoutQueue.created_at.desc(), WorkoutQueue.id)
    )

    if queue_status:
        q = q.where(WorkoutQueue.status == queue_status)

    q = q.offset(offset).limit(limit)
    return db.scalars(q).all()


def _own_plan(db, user, plan_id: uuid.UUID | None) -> None:
    """404 unless the plan a run is being hung on is the caller's own.

    The column is a plain foreign key, so without this a run could point at
    another athlete's plan, and the calendar would then show that plan's name.
    A plan that does not exist gets the same answer as someone else's.
    """
    if plan_id is not None:
        get_owned(db, Plan, plan_id, user)


@router.post("", response_model=QueueItemCreatedRead, status_code=status.HTTP_201_CREATED)
def create_queue_item(payload: QueueItemCreate, db: DbSession, user: CurrentUser):
    _own_plan(db, user, payload.plan_id)
    item = _new_item(user, payload)
    db.add(item)
    db.commit()
    db.refresh(item)
    out = QueueItemCreatedRead.model_validate(item)
    out.validation = _schedule_check(db, user, item.plan_id)
    return out


@router.post("/batch", response_model=QueueBatchCreatedResponse, status_code=status.HTTP_201_CREATED)
def create_queue_items_batch(payload: list[QueueItemCreate], db: DbSession, user: CurrentUser):
    # Before anything is added: one bad plan refuses the whole batch.
    for plan_id in {p.plan_id for p in payload}:
        _own_plan(db, user, plan_id)
    # A microsecond apart, so the lists keep them in the order they were sent.
    # The database would give the whole batch one and the same instant.
    now = datetime.now(timezone.utc)
    items = [_new_item(user, p, now + timedelta(microseconds=n)) for n, p in enumerate(payload)]
    db.add_all(items)
    db.commit()
    for item in items:
        db.refresh(item)

    out = [QueueItemRead.model_validate(i) for i in items]
    plan_ids = {i.plan_id for i in out if i.plan_id is not None}
    return QueueBatchCreatedResponse(
        items=out,
        validation=_schedule_check(db, user, plan_ids.pop() if len(plan_ids) == 1 else None),
    )


@router.patch("/{item_id}", response_model=QueueItemRead)
def update_queue_item(item_id: uuid.UUID, payload: QueueItemUpdate, db: DbSession, user: CurrentUser):
    item = get_owned(db, WorkoutQueue, item_id, user)

    if payload.activity_type is not None:
        item.activity_type = payload.activity_type
    if payload.title is not None:
        item.title = payload.title
    if payload.description is not None:
        item.description = payload.description
    if payload.workout_data is not None:
        set_composition(item, payload.workout_data)
        item.scheduled_date = _scheduled_date_from_data(payload.workout_data)
    if payload.scheduled_date is not None:
        item.scheduled_date = payload.scheduled_date
        item.workout_data = dated_composition(item.workout_data, payload.scheduled_date)
    if payload.plan_id is not None:
        _own_plan(db, user, payload.plan_id)
        item.plan_id = payload.plan_id

    db.commit()
    db.refresh(item)
    return item


@router.patch("/{item_id}/status", response_model=QueueItemRead)
def update_queue_status(item_id: uuid.UUID, payload: QueueStatusUpdate, db: DbSession, user: CurrentUser):
    item = get_owned(db, WorkoutQueue, item_id, user)

    now = datetime.now(timezone.utc)
    set_status(item, payload.status)

    if payload.status == "fetched" and item.fetched_at is None:
        item.fetched_at = now
    elif payload.status == "completed" and item.completed_at is None:
        item.completed_at = now
    if payload.status != "completed":
        # Not done after all. Kept, it would also be the stamp of the next
        # time the session is completed.
        item.completed_at = None

    db.commit()
    db.refresh(item)
    return item


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_queue_item(item_id: uuid.UUID, db: DbSession, user: CurrentUser):
    item = get_owned(db, WorkoutQueue, item_id, user)
    db.delete(item)
    db.commit()


# App-facing router: GET /api/workouts/queue returns pending items,
# DELETE /api/workouts/queue/{id} removes them.
workout_queue_router = APIRouter()


def _as_composition(item: WorkoutQueue) -> dict:
    """An item's workout_data with the queue item's id injected, so the app
    can decode it as a QueuedWorkoutComposition, and the pair of shoes
    planned on it (`plannedShoeId`, null when none is)."""
    composition = dict(item.workout_data or {})
    # Use the queue item's ID so the app can DELETE /api/workouts/queue/{id}
    composition["id"] = str(item.id)
    # Held in a column, never in workout_data: whatever a stored composition
    # says under this key is not the planned pair.
    composition["plannedShoeId"] = str(item.planned_shoe_id) if item.planned_shoe_id else None
    return composition


@workout_queue_router.get("")
def app_get_pending(db: DbSession, user: CurrentUser):
    """Return pending queue items as workout compositions for the iOS app.

    Each item's workout_data is returned directly with the queue item's
    id injected, so the app can decode QueuedWorkoutComposition objects.
    """
    q = (
        select(WorkoutQueue)
        .where(WorkoutQueue.user_id == user.id, WorkoutQueue.status == "pending")
        .order_by(WorkoutQueue.created_at, WorkoutQueue.scheduled_date, WorkoutQueue.id)
    )
    return [_as_composition(item) for item in db.scalars(q).all()]


@workout_queue_router.get("/scheduled")
def app_get_scheduled(
    db: DbSession,
    user: CurrentUser,
    from_: datetime = Query(alias="from", description="Earliest scheduled date to include: the device's local start of today"),
):
    """Delivered items that are still due, as compositions (same shape as the
    pending endpoint), ordered by scheduled date.

    `synced` is per account, not per device: once one install confirms an
    item, the pending endpoint never offers it again, so a reinstall or a new
    phone starts with an empty watch schedule. The app diffs this list against
    its WorkoutKit schedule and re-schedules whatever is missing, without
    confirming anything again. Completed and skipped items are excluded, which
    is what keeps a coach delete (acked → skipped) from coming back.
    """
    q = (
        select(WorkoutQueue)
        .where(
            WorkoutQueue.user_id == user.id,
            WorkoutQueue.status.in_(("fetched", "synced")),
            WorkoutQueue.scheduled_date >= from_,
        )
        .order_by(WorkoutQueue.scheduled_date)
    )
    return [_as_composition(item) for item in db.scalars(q).all()]


def _confirm_on_watch(db, item: WorkoutQueue) -> None:
    """The app has put the session on the watch: `synced`, unless it is past
    that. A session completed or skipped stays so, or `/scheduled` would hand
    it to the watch again. The database decides, by the status at that moment:
    the athlete can be skipping the session while the confirmation comes in."""
    db.execute(
        update(WorkoutQueue)
        .where(WorkoutQueue.id == item.id, WorkoutQueue.status.in_(("pending", "fetched")))
        .values(status="synced", fetched_at=func.coalesce(WorkoutQueue.fetched_at, datetime.now(timezone.utc)))
        .execution_options(synchronize_session=False)
    )
    db.commit()


@workout_queue_router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def app_mark_queue_item_synced(item_id: uuid.UUID, db: DbSession, user: CurrentUser):
    """Mark a queue item as synced to Apple Watch (previously deleted it).
    Older app builds confirm with this one."""
    _confirm_on_watch(db, get_owned(db, WorkoutQueue, item_id, user))


@workout_queue_router.patch("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def app_mark_queue_item_synced_patch(item_id: uuid.UUID, db: DbSession, user: CurrentUser):
    """PATCH variant of the sync confirmation — newer app builds send this.

    No body is parsed: whatever the app sends, a confirmed install means
    `synced`. Statuses past `synced` (completed/skipped) are never downgraded.
    """
    _confirm_on_watch(db, get_owned(db, WorkoutQueue, item_id, user))


def _session_shoe(item: WorkoutQueue) -> SessionShoeRead:
    return SessionShoeRead(session_id=item.id, planned_shoe_id=item.planned_shoe_id)


@workout_queue_router.get("/{item_id}/shoe", response_model=SessionShoeRead)
def app_get_session_shoe(item_id: uuid.UUID, db: DbSession, user: CurrentUser):
    """The pair of shoes planned on a session, `plannedShoeId: null` when
    none is."""
    return _session_shoe(get_owned(db, WorkoutQueue, item_id, user))


@workout_queue_router.put("/{item_id}/shoe", response_model=SessionShoeRead)
def app_set_session_shoe(item_id: uuid.UUID, body: SessionShoeUpdate, db: DbSession, user: CurrentUser):
    """Plan a pair of shoes on a session ahead of the run, or take the plan
    off with `shoeId: null`.

    The workout that comes to count for the session takes the pair when it is
    uploaded, in place of the athlete's default one (`_planned_shoe_id` in
    routes/workouts.py has the rule). Nothing here touches a workout that
    already counts for the session: its pair is set on the workout.

    Any activity and a session in any status are fine, as for the fuelling
    plan next to this. 409 for a retired pair: it is not going to be worn, and
    retiring a pair takes it off the sessions it was planned on for the same
    reason (routes/shoes.py).
    """
    item = get_owned(db, WorkoutQueue, item_id, user)
    if body.shoe_id is not None:
        shoe = get_owned(db, Shoe, body.shoe_id, user)  # 404s if the pair isn't the caller's
        if shoe.retired_at is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail="A retired pair can't be planned on a session"
            )
    item.planned_shoe_id = body.shoe_id
    db.commit()
    db.refresh(item)
    return _session_shoe(item)
