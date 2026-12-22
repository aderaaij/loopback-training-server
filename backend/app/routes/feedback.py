from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.auth import CurrentUser
from app.database import DbSession
from app.models.feedback import WorkoutFeedback
from app.routes.queue import dated_composition, queue_item_for_session_id
from app.schemas.feedback import FeedbackCreate, FeedbackRead

router = APIRouter()


@router.post("", status_code=status.HTTP_201_CREATED)
def submit_feedback(payload: FeedbackCreate, db: DbSession, user: CurrentUser):
    """Record feedback for a missed workout. Idempotent upsert per (user, workout_id)."""
    known = db.get(WorkoutFeedback, payload.id)
    if known is not None and (known.user_id, known.workout_id) != (user.id, payload.workout_id):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Feedback id belongs to another check-in")
    values = {
        "id": payload.id,
        "user_id": user.id,
        "workout_id": payload.workout_id,
        "workout_name": payload.workout_name,
        "scheduled_date": payload.scheduled_date,
        "detected_at": payload.detected_at,
        "acknowledged_at": payload.acknowledged_at,
        "reason": payload.reason,
        "reason_note": payload.reason_note,
        "action": payload.action,
        "new_date": payload.new_date,
        "dismissed": payload.dismissed,
    }
    update_fields = {k: v for k, v in values.items() if k not in ("id", "user_id", "workout_id")}
    stmt = insert(WorkoutFeedback).values(**values)
    stmt = stmt.on_conflict_do_update(
        constraint="uq_workout_feedback_user_workout",
        set_=update_fields,
    )
    db.execute(stmt)

    # The session the check-in is about. The phone names it by the id the
    # watch has it under, which for one edited before 0.1.37 is not the queue
    # item's own. Held, so a sync confirmation cannot write in between.
    item = None
    if payload.action in ("skip", "move") and not payload.dismissed:
        item = queue_item_for_session_id(db, user.id, payload.workout_id)
    if item is not None:
        db.refresh(item, with_for_update=True)
        if item.status in ("completed", "skipped"):
            item = None

    # A skip is a decision about the queued workout itself: retire the queue
    # item so the watch stops being offered a run that was skipped. One-way,
    # and a completed item is never downgraded.
    if item is not None and payload.action == "skip":
        item.status = "skipped"

    # A move is the athlete re-dating the run on their watch (the app does
    # that locally before sending this). Carry the new date onto the queue
    # item, or every server view of the schedule keeps the old day, including
    # /workouts/queue/scheduled, which a fresh install restores the watch from.
    if item is not None and payload.action == "move" and payload.new_date is not None:
        new_date = payload.new_date if payload.new_date.tzinfo else payload.new_date.replace(tzinfo=timezone.utc)
        item.scheduled_date = new_date
        # The composition's own date is what the app schedules from.
        item.workout_data = dated_composition(item.workout_data or {}, new_date)

    db.commit()
    return {"ok": True, "id": str(payload.id)}


@router.get("", response_model=list[FeedbackRead])
def get_feedback(
    db: DbSession,
    user: CurrentUser,
    since: datetime | None = Query(default=None, description="Only entries with scheduledDate on or after this date"),
    limit: int = Query(default=20, ge=1, le=100),
    action: str | None = Query(default=None, description="Filter by action: move, adjust, or skip"),
):
    """Retrieve feedback history, newest first."""
    q = select(WorkoutFeedback).where(WorkoutFeedback.user_id == user.id).order_by(WorkoutFeedback.scheduled_date.desc())

    if since is not None:
        q = q.where(WorkoutFeedback.scheduled_date >= since)
    if action is not None:
        q = q.where(WorkoutFeedback.action == action)

    q = q.limit(limit)
    return db.scalars(q).all()
