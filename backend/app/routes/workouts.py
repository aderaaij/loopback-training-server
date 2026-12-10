import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select

from app.auth import CurrentUser
from app.best_efforts import DISTANCES, RunEfforts, RunEffortsMemo, run_efforts
from app.data_consent import BODY, ConsentScope, CurrentConsent
from app.database import DbSession
from app.models.feedback import WorkoutFeedback
from app.models.plan import Plan
from app.models.queue import WorkoutQueue
from app.models.shoe import Shoe
from app.models.workout import Workout
from app.routes.queue import _scheduled_date_from_data, queue_item_for_session_id
from app.schemas.workout import (
    BestEffort,
    BestEffortDistance,
    BestEffortsRead,
    BestEffortsWindow,
    BestEffortWorkout,
    PlanDeviationRead,
    PlanDeviationUpdate,
    WorkoutContextQueueItem,
    WorkoutContextRead,
    WorkoutCreate,
    WorkoutList,
    WorkoutPlanLinkUpdate,
    WorkoutRead,
    WorkoutShoeUpdate,
    WorkoutSummary,
)
from app.tenancy import get_owned
from app.workout_summary import downsample_timed, round_floats, strip_samples

router = APIRouter()

RUNNING_ACTIVITY = "running"

# What each run holds in best efforts, kept while the run stays as it is
# (app/best_efforts.py says why).
_efforts_memo = RunEffortsMemo()


def _default_shoe_id(db: DbSession, user, payload: WorkoutCreate) -> uuid.UUID | None:
    """The pair a newly arrived run is assigned to: the athlete's default,
    for runs only. A run from before the pair was added gets nothing, because
    that distance is already in the pair's starting mileage; without this, a
    reinstall that re-uploads a year of runs would put them all on it."""
    if payload.activity_type != RUNNING_ACTIVITY:
        return None
    shoe = db.scalars(
        select(Shoe).where(Shoe.user_id == user.id, Shoe.is_default.is_(True), Shoe.retired_at.is_(None))
    ).first()
    if shoe is None:
        return None
    started = payload.start_date
    if started.tzinfo is None:
        started = started.replace(tzinfo=timezone.utc)
    return shoe.id if started >= shoe.created_at else None


def _session_id(db, user, sent: uuid.UUID | None) -> uuid.UUID | None:
    """The session an upload says a workout counts for, as the queue knows
    it. An id that names nothing here is kept as sent, as it always was."""
    if sent is None:
        return None
    item = queue_item_for_session_id(db, user.id, sent)
    return item.id if item is not None else sent


def _for_coach(workout: Workout, consent: ConsentScope, schema):
    """The workout as this caller may see it. Workouts are always shared, but
    VO2 max is a `body` figure: a coach-scoped read by an athlete who withholds
    `body` gets the workout with it blanked, the same choice that hides the
    daily figure."""
    if consent.allows(BODY):
        return workout
    read = schema.model_validate(workout)
    read.vo2_max = None
    return read


@router.post("", response_model=WorkoutRead, status_code=status.HTTP_201_CREATED)
def create_workout(payload: WorkoutCreate, db: DbSession, user: CurrentUser):
    existing = db.get(Workout, payload.id)
    if existing and existing.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Workout id belongs to another user")
    session_id = _session_id(db, user, payload.plan_workout_id)
    if existing:
        existing.activity_type = payload.activity_type
        existing.start_date = payload.start_date
        existing.end_date = payload.end_date
        existing.duration = payload.duration
        existing.total_distance = payload.total_distance
        existing.total_energy_burned = payload.total_energy_burned
        existing.source = payload.source
        # A link the athlete made or removed by hand outlives a re-upload,
        # which only carries the app's automatic match.
        if not existing.plan_link_manual:
            if existing.plan_workout_id != session_id:
                # Whatever was noted about the old session says nothing
                # about the new one.
                existing.plan_deviation = None
            existing.plan_workout_id = session_id
        existing.effort_score = payload.effort_score
        existing.estimated_effort_score = payload.estimated_effort_score
        existing.end_heart_rate = payload.end_heart_rate
        existing.heart_rate_after_1min = payload.heart_rate_after_1min
        existing.heart_rate_after_2min = payload.heart_rate_after_2min
        existing.vo2_max = payload.vo2_max
        existing.data = payload.data
        # shoe_id and shoe_confirmed are left alone: the app re-uploads
        # workouts, and that must not undo a pair the athlete picked or took
        # off, nor forget that they did. plan_deviation likewise: it comes in
        # through its own endpoint.
        db.commit()
        db.refresh(existing)
        return existing

    workout = Workout(
        id=payload.id,
        user_id=user.id,
        activity_type=payload.activity_type,
        start_date=payload.start_date,
        end_date=payload.end_date,
        duration=payload.duration,
        total_distance=payload.total_distance,
        total_energy_burned=payload.total_energy_burned,
        source=payload.source,
        plan_workout_id=session_id,
        effort_score=payload.effort_score,
        estimated_effort_score=payload.estimated_effort_score,
        end_heart_rate=payload.end_heart_rate,
        heart_rate_after_1min=payload.heart_rate_after_1min,
        heart_rate_after_2min=payload.heart_rate_after_2min,
        vo2_max=payload.vo2_max,
        data=payload.data,
        shoe_id=_default_shoe_id(db, user, payload),
    )
    db.add(workout)
    db.commit()
    db.refresh(workout)
    return workout


@router.get("", response_model=list[WorkoutList])
def list_workouts(
    db: DbSession,
    user: CurrentUser,
    consent: CurrentConsent,
    activity_type: str | None = None,
    start_after: datetime | None = None,
    start_before: datetime | None = None,
    plan_workout_id: uuid.UUID | None = None,
    shoe_id: uuid.UUID | None = None,
    limit: int = Query(default=50, le=200),
    offset: int = 0,
):
    q = select(Workout).where(Workout.user_id == user.id).order_by(Workout.start_date.desc())

    if activity_type:
        q = q.where(Workout.activity_type == activity_type)
    if start_after:
        q = q.where(Workout.start_date >= start_after)
    if start_before:
        q = q.where(Workout.start_date <= start_before)
    if plan_workout_id:
        q = q.where(Workout.plan_workout_id == plan_workout_id)
    if shoe_id:
        q = q.where(Workout.shoe_id == shoe_id)

    q = q.offset(offset).limit(limit)
    return [_for_coach(w, consent, WorkoutList) for w in db.scalars(q).all()]


@router.get("/summary", response_model=list[WorkoutSummary])
def workout_summary(
    db: DbSession,
    user: CurrentUser,
    activity_type: str | None = None,
    period: str = Query(default="month", pattern="^(week|month|year)$"),
    start_after: datetime | None = None,
    start_before: datetime | None = None,
    limit: int | None = Query(default=None, ge=1, le=500),
):
    trunc = func.date_trunc(period, Workout.start_date)

    q = (
        select(
            trunc.label("period"),
            Workout.activity_type,
            func.count().label("count"),
            func.sum(Workout.total_distance).label("total_distance"),
            func.sum(Workout.duration).label("total_duration"),
            func.avg(Workout.total_distance).label("avg_distance"),
            func.avg(Workout.duration).label("avg_duration"),
            func.sum(Workout.total_energy_burned).label("total_energy_burned"),
        )
        .where(Workout.user_id == user.id)
        .group_by(trunc, Workout.activity_type)
        .order_by(trunc.desc())
    )

    if activity_type:
        q = q.where(Workout.activity_type == activity_type)
    if start_after:
        q = q.where(Workout.start_date >= start_after)
    if start_before:
        q = q.where(Workout.start_date <= start_before)
    if limit:
        # Rows are ordered newest-first, so a limit keeps the most recent
        # (period × activity_type) rows and history stays reachable via
        # start_before. Without it the response grows forever.
        q = q.limit(limit)

    rows = db.execute(q).all()
    return [
        WorkoutSummary(
            period=str(row.period),
            activity_type=row.activity_type,
            count=row.count,
            total_distance=round(row.total_distance, 1) if row.total_distance is not None else None,
            total_duration=round(row.total_duration, 1) if row.total_duration is not None else None,
            avg_distance=round(float(row.avg_distance), 1) if row.avg_distance else None,
            avg_duration=round(float(row.avg_duration), 1) if row.avg_duration else None,
            total_energy_burned=round(row.total_energy_burned, 1) if row.total_energy_burned is not None else None,
        )
        for row in rows
    ]


def _utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _held_by_each_run(db: DbSession, rows: list) -> dict[uuid.UUID, RunEfforts]:
    """What each of these runs holds, reading the splits only of runs that
    are new or changed since they were last asked about."""
    held: dict[uuid.UUID, RunEfforts] = {}
    unread: dict[uuid.UUID, object] = {}
    for row in rows:
        kept = _efforts_memo.get(row.id, row.updated_at)
        if kept is not None:
            held[row.id] = kept
        else:
            unread[row.id] = row

    ids = list(unread)
    for at in range(0, len(ids), 500):
        # Only the one key of the blob comes back. The route and the sample
        # series stay in the database.
        splits_of = db.execute(
            select(Workout.id, Workout.data["splits"]).where(Workout.id.in_(ids[at : at + 500]))
        ).all()
        for workout_id, splits in splits_of:
            row = unread[workout_id]
            run = RunEfforts(
                has_splits=isinstance(splits, list) and len(splits) > 0,
                efforts=run_efforts(splits, row.total_distance, row.activity_type),
            )
            _efforts_memo.put(workout_id, row.updated_at, run)
            held[workout_id] = run
    return held


@router.get("/best-efforts", response_model=BestEffortsRead)
def best_efforts(
    db: DbSession,
    user: CurrentUser,
    activity_type: str = RUNNING_ACTIVITY,
    days: int = Query(default=90, ge=1, le=3650),
    start_after: datetime | None = None,
    start_before: datetime | None = None,
):
    """The athlete's fastest 1 km, 5 km, 10 km, half marathon and marathon,
    over every run (`all_time`) and over a recent window (`recent`), so a
    current reference can be told from an old peak.

    The window is the runs that started in the last `days` days, or between
    `start_after` and `start_before` when those are given (`start_before`
    alone moves the end, with `days` counted back from it). How an effort is
    measured, and what it leaves out, is in app/best_efforts.py: it is read
    from each run's kilometre splits, on the clock, and a run without splits
    holds none.
    """
    until = _utc(start_before) if start_before is not None else None
    since = _utc(start_after) if start_after is not None else (until or datetime.now(timezone.utc)) - timedelta(days=days)

    rows = db.execute(
        select(
            Workout.id,
            Workout.start_date,
            Workout.updated_at,
            Workout.total_distance,
            Workout.activity_type,
            Workout.plan_workout_id,
        )
        .where(Workout.user_id == user.id, Workout.activity_type == activity_type)
        # Oldest first, so of two equal times the one that was run first stands.
        .order_by(Workout.start_date, Workout.id)
    ).all()
    held = _held_by_each_run(db, rows)

    def in_window(row) -> bool:
        return row.start_date >= since and (until is None or row.start_date <= until)

    def best_of(key: str, chosen: list):
        """The fastest effort over this distance among `chosen`, the run it
        is from, and how many of them hold one."""
        best, count = None, 0
        for row in chosen:
            effort = held[row.id].efforts.get(key)
            if effort is None:
                continue
            count += 1
            if best is None or effort.time < best[0].time:
                best = (effort, row)
        return best, count

    recent_rows = [r for r in rows if in_window(r)]
    earlier_rows = [r for r in rows if r.start_date < since]
    found = [
        (key, metres, best_of(key, rows), best_of(key, recent_rows), best_of(key, earlier_rows)[0])
        for key, metres in DISTANCES
    ]

    session_ids = {
        best[1].plan_workout_id
        for _, _, all_time, recent, _ in found
        for best, _ in (all_time, recent)
        if best is not None and best[1].plan_workout_id is not None
    }
    titles = (
        dict(
            db.execute(
                select(WorkoutQueue.id, WorkoutQueue.title).where(
                    WorkoutQueue.user_id == user.id, WorkoutQueue.id.in_(session_ids)
                )
            ).all()
        )
        if session_ids
        else {}
    )

    def read(metres: float, of) -> BestEffort | None:
        best, count = of
        if best is None:
            return None
        effort, row = best
        return BestEffort(
            time=round(effort.time, 1),
            pace=round(effort.time / (metres / 1000.0), 1),
            start_distance=round(effort.start_distance, 1),
            started_at=effort.started_at,
            runs=count,
            workout=BestEffortWorkout(
                id=row.id,
                start_date=row.start_date,
                title=titles.get(row.plan_workout_id),
                total_distance=round(row.total_distance, 1) if row.total_distance is not None else None,
            ),
        )

    efforts = []
    for key, metres, all_time, recent, earlier in found:
        gained = earlier[0].time - recent[0][0].time if earlier is not None and recent[0] is not None else None
        new_best = gained is not None and gained > 0
        efforts.append(
            BestEffortDistance(
                distance=key,
                distance_m=metres,
                all_time=read(metres, all_time),
                recent=read(metres, recent),
                new_best=new_best,
                improved_by=round(gained, 1) if new_best else None,
            )
        )

    return BestEffortsRead(
        activity_type=activity_type,
        window=BestEffortsWindow(start_after=since, start_before=until),
        runs=len(rows),
        runs_with_splits=sum(held[r.id].has_splits for r in rows),
        recent_runs=len(recent_rows),
        recent_runs_with_splits=sum(held[r.id].has_splits for r in recent_rows),
        efforts=efforts,
    )


@router.get("/{workout_id}", response_model=WorkoutRead)
def get_workout(
    workout_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser,
    consent: CurrentConsent,
    include_samples: bool = True,
):
    """Full workout detail. With `include_samples=false` the raw sample
    arrays in `data` (route GPS points, cadence, heart rate — ~600 kB for a
    GPS run) are replaced by a compact `data.samplesSummary`, and float noise
    is rounded away — root columns included, not just the blob."""
    workout = get_owned(db, Workout, workout_id, user)
    if include_samples:
        return _for_coach(workout, consent, WorkoutRead)
    read = WorkoutRead.model_validate(workout)
    if not consent.allows(BODY):
        read.vo2_max = None
    read.data = strip_samples(read.data)
    # The ORM float columns carry the same double-precision noise as the blob.
    for name, value in list(read):
        if isinstance(value, float):
            setattr(read, name, round(value, 2))
    return read


@router.get("/{workout_id}/splits")
def get_workout_splits(workout_id: uuid.UUID, db: DbSession, user: CurrentUser):
    workout = get_owned(db, Workout, workout_id, user)
    return round_floats(workout.data.get("splits", workout.data.get("events", [])))


@router.get("/{workout_id}/heartrate")
def get_workout_heartrate(
    workout_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser,
    max_samples: int | None = Query(default=None, ge=16, le=5000),
):
    """Heart rate series. `max_samples` caps the series length by averaging
    over evenly-sized buckets — a workout's sample count is otherwise bounded
    only by its duration (a 3 h run is ~2000 samples)."""
    workout = get_owned(db, Workout, workout_id, user)
    samples = workout.data.get("heartRate", workout.data.get("heartRateSamples", []))
    if max_samples and isinstance(samples, list):
        samples = downsample_timed(samples, max_samples)
    return samples


def _context(db: DbSession, user, workout: Workout) -> WorkoutContextRead:
    queue_item = plan = feedback = None
    if workout.plan_workout_id is not None:
        queue_row = db.scalars(
            select(WorkoutQueue).where(
                WorkoutQueue.id == workout.plan_workout_id,
                WorkoutQueue.user_id == user.id,
            )
        ).first()
        if queue_row is not None:
            queue_item = WorkoutContextQueueItem.model_validate(queue_row)
            if queue_item.scheduled_date is None:
                queue_item.scheduled_date = _scheduled_date_from_data(queue_row.workout_data)
            if queue_row.plan_id is not None:
                plan = db.scalars(
                    select(Plan).where(Plan.id == queue_row.plan_id, Plan.user_id == user.id)
                ).first()
        # Feedback is keyed by the queue item id, so it survives queue deletion.
        feedback = db.scalars(
            select(WorkoutFeedback).where(
                WorkoutFeedback.workout_id == workout.plan_workout_id,
                WorkoutFeedback.user_id == user.id,
            )
        ).first()

    return WorkoutContextRead(
        workout_id=workout.id,
        plan_workout_id=workout.plan_workout_id,
        plan_link_manual=workout.plan_link_manual,
        queue_item=queue_item,
        plan=plan,
        feedback=feedback,
        plan_deviation=workout.plan_deviation,
    )


@router.get("/{workout_id}/context", response_model=WorkoutContextRead)
def get_workout_context(workout_id: uuid.UUID, db: DbSession, user: CurrentUser):
    """Server-held linkage for a recorded workout: the queue item it fulfilled
    (via plan_workout_id), the plan behind that item, and any feedback filed
    against it. Every key is null for a workout that never matched a queued
    session, so clients can call this unconditionally."""
    return _context(db, user, get_owned(db, Workout, workout_id, user))


def _reopen_if_unfulfilled(db: DbSession, user, item_id: uuid.UUID) -> None:
    """A session that just lost its workout goes back to what it was before
    one counted for it: skipped if the athlete skipped it, otherwise delivered
    and not done. A session another workout still fulfils stays completed."""
    item = db.scalars(
        select(WorkoutQueue).where(WorkoutQueue.id == item_id, WorkoutQueue.user_id == user.id)
    ).first()
    if item is None or item.status != "completed":
        return
    still_fulfilled = db.scalars(
        select(Workout.id).where(Workout.user_id == user.id, Workout.plan_workout_id == item_id)
    ).first()
    if still_fulfilled is not None:
        return
    skipped = db.scalars(
        select(WorkoutFeedback.id).where(
            WorkoutFeedback.user_id == user.id,
            WorkoutFeedback.workout_id == item_id,
            WorkoutFeedback.action == "skip",
            WorkoutFeedback.dismissed.is_(False),
        )
    ).first()
    item.status = "skipped" if skipped is not None else "synced"
    item.completed_at = None


@router.put("/{workout_id}/plan-link", response_model=WorkoutContextRead)
def set_workout_plan_link(workout_id: uuid.UUID, body: WorkoutPlanLinkUpdate, db: DbSession, user: CurrentUser):
    """Count a recorded workout for a planned session, or stop counting it
    with `planWorkoutId: null`. This is the athlete correcting the record, so
    nothing about the two has to match: not the day, not the activity, not
    what was prescribed. A skipped session can be linked too.

    Linking completes the session, stamped with the workout's end. A session
    counts one workout, so whichever workout was linked to it before is
    unlinked. A session this workout leaves behind is reopened. Either way
    the link is marked manual and later uploads of the workout leave it alone.
    """
    workout = get_owned(db, Workout, workout_id, user)
    item = get_owned(db, WorkoutQueue, body.plan_workout_id, user) if body.plan_workout_id is not None else None
    previous_id = workout.plan_workout_id

    if item is not None:
        displaced = db.scalars(
            select(Workout).where(
                Workout.user_id == user.id,
                Workout.plan_workout_id == item.id,
                Workout.id != workout.id,
            )
        ).all()
        for other in displaced:
            other.plan_workout_id = None
            other.plan_link_manual = True
            other.plan_deviation = None
        item.status = "completed"
        item.completed_at = workout.end_date

    workout.plan_workout_id = item.id if item is not None else None
    workout.plan_link_manual = True
    if workout.plan_workout_id != previous_id:
        # It compared the workout with the session it has just left. The
        # phone compares again for the new one.
        workout.plan_deviation = None
    db.flush()

    if previous_id is not None and previous_id != workout.plan_workout_id:
        _reopen_if_unfulfilled(db, user, previous_id)

    db.commit()
    db.refresh(workout)
    return _context(db, user, workout)


@router.put("/{workout_id}/plan-deviation", response_model=PlanDeviationRead)
def set_workout_plan_deviation(workout_id: uuid.UUID, body: PlanDeviationUpdate, db: DbSession, user: CurrentUser):
    """Record how a workout differed from the session it counts for, and
    the athlete's reason once they have given one.

    The phone makes the comparison, against the session as the watch ran it,
    and sends it after every upload of the workout, so this is an upsert. An
    answer already stored stays when the body carries none, unless the kind
    of difference changed: the old answer was about something else. The
    stored record comes back, which is how the phone learns of an answer it
    does not hold itself.

    409 for a workout that counts for no session: there is nothing for it to
    differ from.
    """
    workout = get_owned(db, Workout, workout_id, user)
    if workout.plan_workout_id is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Workout counts for no planned session")

    now = datetime.now(timezone.utc)
    previous = workout.plan_deviation or {}
    same = previous.get("kind") == body.kind and previous.get("difference") == body.difference
    kept = previous if same else {}
    record = PlanDeviationRead(
        kind=body.kind,
        difference=body.difference,
        measure=body.measure,
        planned=round(body.planned, 1),
        actual=round(body.actual, 1),
        estimated=body.estimated,
        steps_planned=body.steps_planned,
        steps_completed=body.steps_completed,
        session_name=body.session_name,
        reason=kept.get("reason"),
        note=kept.get("note"),
        detected_at=kept.get("detected_at") or now,
        answered_at=kept.get("answered_at"),
    )
    if body.reason is not None and (body.reason, body.note) != (record.reason, record.note):
        record.reason = body.reason
        record.note = body.note
        record.answered_at = now

    workout.plan_deviation = record.model_dump(mode="json")
    db.commit()
    return record


@router.delete("/{workout_id}/plan-deviation", status_code=status.HTTP_204_NO_CONTENT)
def clear_workout_plan_deviation(workout_id: uuid.UUID, db: DbSession, user: CurrentUser):
    """Forget the difference noted for a workout, answer included: the phone
    compared again and the workout now matches its session. Nothing to clear
    is not an error."""
    workout = get_owned(db, Workout, workout_id, user)
    workout.plan_deviation = None
    db.commit()


@router.put("/{workout_id}/shoe", response_model=WorkoutList)
def set_workout_shoe(
    workout_id: uuid.UUID, body: WorkoutShoeUpdate, db: DbSession, user: CurrentUser, consent: CurrentConsent
):
    """Assign a pair to a workout, or take it off with `shoeId: null`. Any
    activity type and a retired pair are both fine: this is the athlete
    correcting the record, not the automatic default. Either way the pair
    counts as checked from here on, including when it is set to the one the
    workout already had."""
    workout = get_owned(db, Workout, workout_id, user)
    if body.shoe_id is not None:
        get_owned(db, Shoe, body.shoe_id, user)  # 404s if the pair isn't the caller's
    workout.shoe_id = body.shoe_id
    workout.shoe_confirmed = True
    db.commit()
    db.refresh(workout)
    return _for_coach(workout, consent, WorkoutList)


@router.delete("/{workout_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_workout(workout_id: uuid.UUID, db: DbSession, user: CurrentUser):
    workout = get_owned(db, Workout, workout_id, user)
    db.delete(workout)
    db.commit()
