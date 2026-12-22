import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select

from app import session_dates
from app.auth import CurrentUser
from app.database import DbSession
from app.local_day import athlete_zone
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
from app.tenancy import get_owned
from app.validation_service import owned_plan_or_none, run_validation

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
        .order_by(WorkoutQueue.created_at)
    )
    return db.scalars(q).all()


@router.get("", response_model=list[QueueItemRead])
def list_queue(
    db: DbSession,
    user: CurrentUser,
    queue_status: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, le=200),
    offset: int = 0,
):
    q = select(WorkoutQueue).where(WorkoutQueue.user_id == user.id).order_by(WorkoutQueue.created_at.desc())

    if queue_status:
        q = q.where(WorkoutQueue.status == queue_status)

    q = q.offset(offset).limit(limit)
    return db.scalars(q).all()


def with_readable_date(composition: dict, user) -> dict:
    """A composition as it is stored: its date, if it has one, in the spelling
    the phone reads (app/session_dates.py). 422 for a date that is none."""
    raw = composition.get("scheduledDate")
    if raw is None or session_dates.readable(raw):
        return composition
    when = session_dates.read(raw, athlete_zone(user))
    if when is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="scheduledDate is not a date and time. Write it with its UTC offset, like 2026-03-18T07:00:00+01:00",
        )
    return {**composition, "scheduledDate": session_dates.written(when)}


def _read_dates(payload: QueueItemCreate | QueueItemUpdate, user) -> None:
    """Give both dates a request can carry, its own and the composition's,
    their offset before anything is stored."""
    if payload.scheduled_date is not None:
        payload.scheduled_date = session_dates.with_offset(payload.scheduled_date, athlete_zone(user))
    if payload.workout_data is not None:
        payload.workout_data = with_readable_date(payload.workout_data, user)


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
    _read_dates(payload, user)
    _own_plan(db, user, payload.plan_id)
    item = WorkoutQueue(
        user_id=user.id,
        activity_type=payload.activity_type,
        title=payload.title,
        description=payload.description,
        workout_data=payload.workout_data,
        plan_id=payload.plan_id,
        scheduled_date=payload.scheduled_date or _scheduled_date_from_data(payload.workout_data),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    warnings, _ = run_validation(db, user, owned_plan_or_none(db, user, item.plan_id))
    out = QueueItemCreatedRead.model_validate(item)
    out.validation = warnings
    return out


@router.post("/batch", response_model=QueueBatchCreatedResponse, status_code=status.HTTP_201_CREATED)
def create_queue_items_batch(payload: list[QueueItemCreate], db: DbSession, user: CurrentUser):
    for p in payload:
        _read_dates(p, user)
    # Before anything is added: one bad plan refuses the whole batch.
    for plan_id in {p.plan_id for p in payload}:
        _own_plan(db, user, plan_id)
    items = []
    for p in payload:
        item = WorkoutQueue(
            user_id=user.id,
            activity_type=p.activity_type,
            title=p.title,
            description=p.description,
            workout_data=p.workout_data,
            plan_id=p.plan_id,
            scheduled_date=p.scheduled_date or _scheduled_date_from_data(p.workout_data),
        )
        db.add(item)
        items.append(item)
    db.commit()
    for item in items:
        db.refresh(item)

    plan_ids = {i.plan_id for i in items if i.plan_id is not None}
    plan = owned_plan_or_none(db, user, plan_ids.pop()) if len(plan_ids) == 1 else None
    warnings, _ = run_validation(db, user, plan)
    return QueueBatchCreatedResponse(
        items=[QueueItemRead.model_validate(i) for i in items],
        validation=warnings,
    )


@router.patch("/{item_id}", response_model=QueueItemRead)
def update_queue_item(item_id: uuid.UUID, payload: QueueItemUpdate, db: DbSession, user: CurrentUser):
    item = get_owned(db, WorkoutQueue, item_id, user)
    _read_dates(payload, user)

    if payload.activity_type is not None:
        item.activity_type = payload.activity_type
    if payload.title is not None:
        item.title = payload.title
    if payload.description is not None:
        item.description = payload.description
    if payload.workout_data is not None:
        item.workout_data = payload.workout_data
        item.scheduled_date = _scheduled_date_from_data(payload.workout_data)
    if payload.scheduled_date is not None:
        item.scheduled_date = payload.scheduled_date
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
    item.status = payload.status

    if payload.status == "fetched" and item.fetched_at is None:
        item.fetched_at = now
    elif payload.status == "completed" and item.completed_at is None:
        item.completed_at = now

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
    planned on it (`plannedShoeId`, null when none is). Its date is one the
    app can read, whatever was stored: a single one it cannot fails the whole
    list."""
    composition = dict(session_dates.repaired(item.workout_data or {}, item.scheduled_date))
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
        .order_by(WorkoutQueue.created_at)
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


@workout_queue_router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def app_mark_queue_item_synced(item_id: uuid.UUID, db: DbSession, user: CurrentUser):
    """Mark a queue item as synced to Apple Watch (previously deleted it)."""
    item = get_owned(db, WorkoutQueue, item_id, user)
    item.status = "synced"
    item.fetched_at = item.fetched_at or datetime.now(timezone.utc)
    db.commit()


@workout_queue_router.patch("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def app_mark_queue_item_synced_patch(item_id: uuid.UUID, db: DbSession, user: CurrentUser):
    """PATCH variant of the sync confirmation — newer app builds send this.

    No body is parsed: whatever the app sends, a confirmed install means
    `synced`. Statuses past `synced` (completed/skipped) are never downgraded.
    """
    item = get_owned(db, WorkoutQueue, item_id, user)
    if item.status in ("pending", "fetched"):
        item.status = "synced"
        item.fetched_at = item.fetched_at or datetime.now(timezone.utc)
        db.commit()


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
