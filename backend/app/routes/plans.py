import uuid
from datetime import date, datetime, timezone

from fastapi import APIRouter, HTTPException, Query, status
from fastapi.responses import JSONResponse
from sqlalchemy import and_, case, delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app import plan_races, plan_summary
from app.auth import CurrentUser
from app.data_consent import BODY, RECOVERY, CurrentConsent
from app.database import DbSession
from app.local_day import athlete_zone, day_in, instants_around, today_for, workout_day
from app.models.health_metrics import DailyHealthMetrics
from app.models.plan import SCHEDULED_STATUSES, Plan, PlanReview
from app.models.plan_note import PlanNote
from app.models.queue import WorkoutQueue
from app.models.setback import REMOVED, Setback
from app.models.user import User
from app.models.workout import Workout
from app.plan_start import start_due_plans
from app.routes.schedule import STRENGTH_ACTIVITY
from app.schedule_utils import normalize_schedule, readable_schedule, resolve_sessions
from app.schemas.plan import (
    PlanCompleteRequest,
    PlanCompleteResponse,
    PlanCreate,
    PlanProgress,
    PlanRaceRead,
    PlanRead,
    PlanSchedule,
    PlanScheduleResponse,
    PlanUpdate,
    ScheduledSession,
    ScheduleSession,
    ScheduleSessionMove,
)
from app.schemas.plan_summary import PlanReviewRead, PlanReviewUpdate, PlanSummaryRead
from app.schemas.queue import QueueItemRead
from app.schemas.validation import PlanValidateResponse
from app.tenancy import get_owned
from app.validation_service import run_validation

router = APIRouter()


def _progress_by_plan(db: DbSession, user: User, plans: list[Plan]) -> dict[uuid.UUID, PlanProgress]:
    """Session counts per plan: queued runs (one grouped query for the batch)
    plus, for plans carrying a recurring schedule, the scheduled strength
    sessions — completed when a strength workout landed on the session's date
    (the same date-matching the calendar's `completed` flag uses), skipped
    when the date passed unmatched, remaining otherwise. A workout's date is
    its own day and "passed" is by the athlete's today (app/local_day.py).

    A run the athlete may leave out (`optional`) that is still open after its
    day counts as skipped too: it was let go, and a plan that ends on one is
    not kept waiting for it."""
    if not plans:
        return {}
    tz = athlete_zone(user)
    today = today_for(user)
    rows = db.execute(
        select(WorkoutQueue.plan_id, WorkoutQueue.status, func.count())
        .where(WorkoutQueue.user_id == user.id, WorkoutQueue.plan_id.in_([p.id for p in plans]))
        .group_by(WorkoutQueue.plan_id, WorkoutQueue.status)
    ).all()
    out: dict[uuid.UUID, PlanProgress] = {}
    for plan_id, run_status, count in rows:
        p = out.setdefault(plan_id, PlanProgress())
        p.runs_total += count
        if run_status == "completed":
            p.runs_completed += count
        elif run_status == "skipped":
            p.runs_skipped += count
        else:
            p.runs_remaining += count

    for plan_id, when in db.execute(
        select(WorkoutQueue.plan_id, WorkoutQueue.scheduled_date).where(
            WorkoutQueue.user_id == user.id,
            WorkoutQueue.plan_id.in_([p.id for p in plans]),
            WorkoutQueue.optional.is_(True),
            WorkoutQueue.status.notin_(("completed", "skipped")),
            WorkoutQueue.scheduled_date.is_not(None),
        )
    ):
        if day_in(when, tz) < today:
            out[plan_id].runs_remaining -= 1
            out[plan_id].runs_skipped += 1

    sessions_by_plan = {p.id: resolve_sessions((p.metadata_ or {}).get("schedule")) for p in plans}
    dates = [s["date"] for sessions in sessions_by_plan.values() for s in sessions]
    if dates:
        lo, hi = instants_around(min(dates), max(dates))
        done_dates = {
            workout_day(start, recorded_in, tz)
            for start, recorded_in in db.execute(
                select(Workout.start_date, Workout.time_zone).where(
                    Workout.user_id == user.id,
                    Workout.activity_type == STRENGTH_ACTIVITY,
                    Workout.start_date >= lo,
                    Workout.start_date < hi,
                )
            )
        }
        for plan_id, sessions in sessions_by_plan.items():
            for s in sessions:
                p = out.setdefault(plan_id, PlanProgress())
                p.runs_total += 1
                if s["date"] in done_dates:
                    p.runs_completed += 1
                elif s["date"] < today:
                    p.runs_skipped += 1
                else:
                    p.runs_remaining += 1
    return out


def _is_finishable(plan: Plan, progress: PlanProgress, today: date) -> bool:
    """An active plan that looks done: its window has passed, or every session
    (queued run or scheduled strength day) is retired, with at least one
    actually completed — a fully-skipped plan the day it's created shouldn't
    celebrate.

    An empty queue only counts once the end date is reached. A plan filled in
    a week at a time has every session done at the end of each week, months
    before it is over."""
    if plan.status != "active" or plan.start_date > today:
        return False
    window_over = plan.end_date is not None and plan.end_date < today
    all_runs_done = (
        progress.runs_total > 0
        and progress.runs_remaining == 0
        and progress.runs_completed > 0
    )
    ends_later = plan.end_date is not None and plan.end_date > today
    return window_over or (all_runs_done and not ends_later)


def _plan_read(plan: Plan, progress: PlanProgress, today: date) -> PlanRead:
    out = PlanRead.model_validate(plan)
    out.progress = progress
    out.finishable = _is_finishable(plan, progress, today)
    out.races = [
        PlanRaceRead(
            name=race.name, date=race.day, priority=race.priority,
            distance=race.distance, target_time=race.target_time, target_pace=race.target_pace,
        )
        for race in plan_races.races(plan.metadata_)
    ]
    return out


def _runs_by_date(db: DbSession, user: User, dates: list) -> dict:
    """Map each calendar date in the range to the titles of this user's queued
    workouts (Apple Watch compositions) scheduled that day — the things a
    strength session could collide with."""
    if not dates:
        return {}
    lo, hi = instants_around(min(dates), max(dates))
    rows = db.scalars(
        select(WorkoutQueue).where(
            WorkoutQueue.user_id == user.id,
            WorkoutQueue.status != "skipped",  # a skipped run no longer occupies its day
            WorkoutQueue.scheduled_date.is_not(None),
            WorkoutQueue.scheduled_date >= lo,
            WorkoutQueue.scheduled_date < hi,
        )
    ).all()
    tz = athlete_zone(user)
    out: dict = {}
    for r in rows:
        out.setdefault(day_in(r.scheduled_date, tz), []).append(r.title)
    return out


def _schedule_read(raw) -> PlanSchedule | None:
    """The stored schedule as sent. What can't be read is left out, and so is
    a weekly pattern without a start or a length, which has no sessions."""
    schedule = readable_schedule(raw)
    if "startDate" not in schedule or "weeks" not in schedule:
        schedule.pop("days", None)
    if not schedule.get("days") and not schedule.get("sessions"):
        return None
    return PlanSchedule.model_validate(schedule)


def _build_schedule_response(db: DbSession, user: User, plan: Plan) -> PlanScheduleResponse:
    schedule = (plan.metadata_ or {}).get("schedule")
    raw_sessions = resolve_sessions(schedule)
    runs = _runs_by_date(db, user, [s["date"] for s in raw_sessions])

    sessions: list[ScheduledSession] = []
    warnings: list[str] = []
    for s in raw_sessions:
        conflict_titles = runs.get(s["date"], [])
        sessions.append(ScheduledSession(
            date=s["date"],
            weekday=s["weekday"],
            title=s["title"],
            routine_id=s["routineId"],
            recurring=s["recurring"],
            conflict=bool(conflict_titles),
            conflicts_with=conflict_titles,
        ))
        if conflict_titles:
            warnings.append(
                f"{s['date'].isoformat()} '{s['title']}' overlaps scheduled run(s): "
                f"{', '.join(conflict_titles)}"
            )

    return PlanScheduleResponse(
        plan_id=plan.id,
        schedule=_schedule_read(schedule),
        sessions=sessions,
        warnings=warnings,
    )


def _plan_to_change(db: DbSession, user: User, plan_id: uuid.UUID) -> Plan:
    """The caller's plan, held until this request is done, for a write that
    depends on what the plan holds now. Its metadata is written as a whole,
    so of two sessions added at the same moment (an assistant sends its tool
    calls together) the second write used to drop the first."""
    plan = get_owned(db, Plan, plan_id, user)
    db.refresh(plan, with_for_update=True)
    return plan


@router.post("", response_model=PlanRead, status_code=status.HTTP_201_CREATED)
def create_plan(payload: PlanCreate, db: DbSession, user: CurrentUser):
    plan = Plan(
        user_id=user.id,
        name=payload.name,
        activity_type=payload.activity_type,
        status=payload.status,
        start_date=payload.start_date,
        end_date=payload.end_date,
        description=payload.description,
        metadata_=payload.metadata,
    )
    db.add(plan)
    db.flush()
    # A block built "upcoming" whose day has come starts now (app/plan_start.py).
    start_due_plans(db, user.id, today_for(user))
    db.commit()
    db.refresh(plan)
    return _plan_read(plan, _progress_by_plan(db, user, [plan]).get(plan.id, PlanProgress()),
                      today_for(user))


@router.get("", response_model=list[PlanRead])
def list_plans(
    db: DbSession,
    user: CurrentUser,
    plan_status: str | None = Query(default=None, alias="status"),
    activity_type: str | None = None,
):
    q = select(Plan).where(Plan.user_id == user.id).order_by(Plan.created_at.desc())

    if plan_status:
        q = q.where(Plan.status == plan_status)
    if activity_type:
        q = q.where(Plan.activity_type == activity_type)

    plans = db.scalars(q).all()
    progress = _progress_by_plan(db, user, plans)
    today = today_for(user)
    return [_plan_read(p, progress.get(p.id, PlanProgress()), today) for p in plans]


@router.get("/{plan_id}", response_model=PlanRead)
def get_plan(plan_id: uuid.UUID, db: DbSession, user: CurrentUser):
    plan = get_owned(db, Plan, plan_id, user)
    progress = _progress_by_plan(db, user, [plan])
    return _plan_read(plan, progress.get(plan.id, PlanProgress()), today_for(user))


@router.patch("/{plan_id}", response_model=PlanRead)
def update_plan(plan_id: uuid.UUID, payload: PlanUpdate, db: DbSession, user: CurrentUser):
    plan = get_owned(db, Plan, plan_id, user)

    # Only one of the two dates may be sent, so the check is on the result.
    # A plan stored the wrong way round, from before it was refused, can
    # still be changed in every other way.
    start = payload.start_date or plan.start_date
    end = payload.end_date or plan.end_date
    if (start, end) != (plan.start_date, plan.end_date) and end is not None and end < start:
        raise HTTPException(
            status_code=422,
            detail=(
                f"The plan would end on {end.isoformat()}, before it starts on {start.isoformat()}. "
                "To move both, send the start date and the end date together."
            ),
        )

    if payload.name is not None:
        plan.name = payload.name
    if payload.activity_type is not None:
        plan.activity_type = payload.activity_type
    if payload.status is not None:
        plan.status = payload.status
    if payload.start_date is not None:
        plan.start_date = payload.start_date
    if payload.end_date is not None:
        plan.end_date = payload.end_date
    if payload.description is not None:
        plan.description = payload.description
    if payload.metadata is not None:
        plan.metadata_ = payload.metadata

    db.flush()
    # Wrapping up a block by its status, moving a start date or retiring a
    # plan can each let a due block start (app/plan_start.py).
    start_due_plans(db, user.id, today_for(user))
    db.commit()
    db.refresh(plan)
    return _plan_read(plan, _progress_by_plan(db, user, [plan]).get(plan.id, PlanProgress()),
                      today_for(user))


@router.post("/{plan_id}/complete", response_model=PlanCompleteResponse)
def complete_plan(plan_id: uuid.UUID, payload: PlanCompleteRequest, db: DbSession, user: CurrentUser):
    """Wrap up an active plan: set status to completed, stamp
    metadata.completion, and store the athlete's feedback as a
    kind="feedback" plan note so the coach LLM sees it in get_plan_context.
    The response includes ``next_plan`` — another active or upcoming plan of
    the same activity, started by now if its day has come
    (app/plan_start.py) — so the UI knows whether to suggest planning the
    next block.
    """
    # Held, so a second tap finds the plan completed instead of adding the
    # athlete's feedback again.
    plan = _plan_to_change(db, user, plan_id)
    if plan.status != "active":
        raise HTTPException(status_code=400, detail="Only an active plan can be completed")

    today = today_for(user)
    completion: dict = {"completed_on": today.isoformat()}
    if payload.rating is not None:
        completion["rating"] = payload.rating
    if payload.feedback:
        completion["feedback"] = payload.feedback
    metadata = dict(plan.metadata_ or {})
    metadata["completion"] = completion
    plan.metadata_ = metadata
    plan.status = "completed"
    db.flush()
    # The next block may have been waiting for this one: if its day has come
    # it starts now, so `next_plan` below already answers with it running.
    start_due_plans(db, user.id, today)

    if payload.feedback or payload.rating is not None:
        summary = f"Plan wrap-up: {plan.name}"
        if payload.rating is not None:
            summary += f" — rated {payload.rating}/5"
        db.add(
            PlanNote(
                user_id=user.id,
                plan_id=plan.id,
                kind="feedback",
                summary=summary[:280],
                body=payload.feedback,
                importance=2,
            )
        )

    next_plan = db.scalars(
        select(Plan)
        .where(
            Plan.user_id == user.id,
            Plan.id != plan.id,
            # An already-built next block is usually "upcoming", not "active" —
            # filtering to active returned null and nudged the athlete to go
            # plan something that already existed.
            Plan.status.in_(SCHEDULED_STATUSES),
            Plan.activity_type == plan.activity_type,
            or_(Plan.end_date.is_(None), Plan.end_date >= today),
        )
        .order_by(Plan.start_date)
    ).first()

    db.commit()
    db.refresh(plan)

    progress = _progress_by_plan(db, user, [plan] + ([next_plan] if next_plan else []))
    return PlanCompleteResponse(
        plan=_plan_read(plan, progress.get(plan.id, PlanProgress()), today),
        next_plan=_plan_read(next_plan, progress.get(next_plan.id, PlanProgress()), today) if next_plan else None,
    )


@router.delete("/{plan_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_plan(plan_id: uuid.UUID, db: DbSession, user: CurrentUser):
    plan = get_owned(db, Plan, plan_id, user)
    # What is left of deleted setbacks says that this plan moved (routes/setbacks.py).
    db.execute(delete(Setback).where(
        Setback.user_id == user.id,
        Setback.kind == REMOVED,
        Setback.plan_return["planId"].astext == str(plan.id),
    ))
    db.delete(plan)
    db.commit()


@router.get("/{plan_id}/workouts", response_model=list[QueueItemRead])
def get_plan_workouts(plan_id: uuid.UUID, db: DbSession, user: CurrentUser):
    get_owned(db, Plan, plan_id, user)  # 404s if the plan isn't the caller's

    q = (
        select(WorkoutQueue)
        .where(WorkoutQueue.user_id == user.id, WorkoutQueue.plan_id == plan_id)
        .order_by(WorkoutQueue.created_at)
    )
    return db.scalars(q).all()


@router.post("/{plan_id}/validate", response_model=PlanValidateResponse)
def validate_plan(plan_id: uuid.UUID, db: DbSession, user: CurrentUser):
    """Deterministic soundness check of the athlete's upcoming schedule with
    this plan's context (guardrails, race date). Warnings never block — they
    exist so the coach (LLM or human) sees the numbers before committing."""
    plan = get_owned(db, Plan, plan_id, user)
    warnings, weeks = run_validation(db, user, plan)
    return PlanValidateResponse(plan_id=plan.id, warnings=warnings, weeks=weeks)


def _summary(db: DbSession, user: User, plan: Plan, body: bool, recovery: bool) -> dict:
    """The plan's summary as a dict in the shape of `PlanSummaryRead`. The
    arithmetic and its reasons are in app/plan_summary.py; this reads the
    rows. `body` and `recovery` say whether VO2 max, and resting heart rate
    and setbacks, may be in it: a key that may not is left out, not null.

    None of the statements reads a workout's `data`: the plan's session
    counts, its sessions' ids, the workouts of its days by column, the daily
    metrics of its days, the setbacks and the review."""
    today = today_for(user)
    tz = athlete_zone(user)
    stamp = plan_summary.completion(plan.metadata_)
    stopped = plan_summary.stopped_on(
        plan.status,
        stamp["completed_on"] if stamp else None,
        day_in(plan.updated_at, tz) if plan.updated_at else None,
    )
    span = plan_summary.window(plan.start_date, plan.end_date, stopped, today)
    weeks = plan_summary.weeks_of(span)

    runs: list[plan_summary.Run] = []
    if weeks:
        sessions = set(
            db.scalars(
                select(WorkoutQueue.id).where(WorkoutQueue.user_id == user.id, WorkoutQueue.plan_id == plan.id)
            )
        )
        # A strength plan's workouts arrive under HealthKit's name for them.
        activity = STRENGTH_ACTIVITY if plan.activity_type == "strength" else plan.activity_type
        lo, hi = instants_around(span.first, span.last)
        for row in db.execute(
            select(
                Workout.id,
                Workout.start_date,
                Workout.end_date,
                Workout.time_zone,
                Workout.total_distance,
                Workout.duration,
                Workout.plan_workout_id,
            ).where(
                Workout.user_id == user.id,
                Workout.activity_type == activity,
                Workout.start_date >= lo,
                Workout.start_date < hi,
            )
        ):
            day = workout_day(row.start_date, row.time_zone, tz)
            if not span.first <= day <= span.last:
                continue
            duration = row.duration
            if duration is None and row.end_date is not None:
                duration = max(0.0, (row.end_date - row.start_date).total_seconds())
            runs.append(
                plan_summary.Run(
                    id=row.id,
                    day=day,
                    distance=row.total_distance,
                    duration=duration,
                    planned=row.plan_workout_id in sessions,
                )
            )
    plan_summary.tally(weeks, runs)
    counted = [run for week in weeks for run in week.runs]
    planned = sum(1 for run in counted if run.planned)
    longest = plan_summary.longest(counted)

    review = db.get(PlanReview, plan.id)
    outcomes = {
        o["position"]: {"outcome": o["outcome"], "note": o.get("note")}
        for o in ((review.goal_outcomes or []) if review else [])
    }

    out: dict = {
        "plan_id": plan.id,
        "name": plan.name,
        "activity_type": plan.activity_type,
        "status": plan.status,
        "start_date": span.first,
        "end_date": span.last,
        "days": span.days,
        "in_progress": span.in_progress,
        "timezone": getattr(tz, "key", "UTC"),
        "sessions": _progress_by_plan(db, user, [plan]).get(plan.id, PlanProgress()),
        "totals": {
            "workouts": len(counted),
            "distance": sum(run.distance or 0.0 for run in counted),
            "duration": sum(run.duration or 0.0 for run in counted),
            "planned_workouts": planned,
            "extra_workouts": len(counted) - planned,
            "longest": (
                {"workout_id": longest.id, "date": longest.day, "distance": longest.distance} if longest else None
            ),
        },
        "weeks": [
            {
                "week": w.week,
                "start_date": w.start_date,
                "end_date": w.end_date,
                "days": w.days,
                "complete": w.complete,
                "workouts": w.workouts,
                "distance": w.distance,
                "duration": w.duration,
                "longest_distance": w.longest_distance,
            }
            for w in weeks
        ],
        "weekly_distance": plan_summary.change(weeks, lambda w: w.distance),
        "longest_run": plan_summary.change(weeks, lambda w: w.longest_distance or 0.0),
        "goals": plan_summary.goals(plan.metadata_, weeks, outcomes),
        "completion": stamp,
        "review": review,
    }

    metrics = []
    if weeks and (body or recovery):
        metrics = db.execute(
            select(DailyHealthMetrics.date, DailyHealthMetrics.vo2_max, DailyHealthMetrics.resting_heart_rate).where(
                DailyHealthMetrics.user_id == user.id,
                DailyHealthMetrics.date >= span.first,
                DailyHealthMetrics.date <= span.last,
            )
        ).all()
    if body:
        out["vo2_max"] = plan_summary.readings([(m.date, m.vo2_max) for m in metrics])
    if recovery:
        out["resting_heart_rate"] = plan_summary.ends_compared(
            [(m.date, m.resting_heart_rate) for m in metrics], span
        )
        out["setbacks"] = []
        if weeks:
            setbacks = db.scalars(
                select(Setback)
                .where(
                    Setback.user_id == user.id,
                    Setback.kind != REMOVED,
                    Setback.start_date <= span.last,
                    or_(Setback.end_date.is_(None), Setback.end_date >= span.first),
                )
                .order_by(Setback.start_date)
            ).all()
            out["setbacks"] = [
                {
                    "kind": s.kind,
                    "severity": s.severity,
                    "start_date": s.start_date,
                    "end_date": s.end_date,
                    "body_part": s.body_part,
                    "days": plan_summary.days_inside(s.start_date, s.end_date, span, today),
                }
                for s in setbacks
            ]
    return out


@router.get("/{plan_id}/summary", response_model=PlanSummaryRead)
def get_plan_summary(plan_id: uuid.UUID, db: DbSession, user: CurrentUser, consent: CurrentConsent):
    """How a plan went: what was done in each of its weeks, the first week
    against the best and the last, VO2 max and resting heart rate over its
    days, each goal with what the workouts say about it, and the coach's
    review when one was saved. Worked out on request; see app/plan_summary.py.

    Any plan has one, also one that is still running (`in_progress`) or has
    not started (no weeks). The phone app shows it on a finished plan and
    the coach reads it before writing the review.

    VO2 max is a `body` figure, resting heart rate and setbacks are
    `recovery`. For a coach the athlete does not share them with, those keys
    are absent, not null: null means "no reading" here.
    """
    plan = get_owned(db, Plan, plan_id, user)
    body, recovery = consent.allows(BODY), consent.allows(RECOVERY)
    read = PlanSummaryRead.model_validate(_summary(db, user, plan, body, recovery))
    if body and recovery:
        return read
    withheld = set() if body else {"vo2_max"}
    if not recovery:
        withheld |= {"resting_heart_rate", "setbacks"}
    # A Response bypasses response_model validation, which is the point: the
    # model would put the dropped keys back as null.
    return JSONResponse(read.model_dump(mode="json", exclude=withheld))


@router.put("/{plan_id}/review", response_model=PlanReviewRead)
def set_plan_review(plan_id: uuid.UUID, body: PlanReviewUpdate, db: DbSession, user: CurrentUser):
    """Save what the coach concluded about a plan, for the athlete to read
    on the finished plan and for a later conversation to pick up.

    One per plan, so this is an upsert and a second save replaces the first,
    goal outcomes included: `created_at` stays, `updated_at` moves. Saving
    the very same review again changes nothing, `updated_at` included, so a
    request that was sent twice does not read as a rewrite.

    A goal outcome names its goal by position in the plan's
    `metadata.goals`; a position the plan does not have is refused with the
    number of goals it does have, since an outcome on the wrong goal would
    be shown to the athlete as a verdict.

    The coach calls this (it is in COACH_ROUTES), and the athlete's own
    token may too. Taking a review away again is the athlete's alone, below.
    """
    plan = get_owned(db, Plan, plan_id, user)
    outcomes = [o.model_dump() for o in body.goal_outcomes] if body.goal_outcomes else None
    if outcomes:
        positions = {position for position, _ in plan_summary.goal_list(plan.metadata_)}
        unknown = [o["position"] for o in outcomes if o["position"] not in positions]
        if unknown:
            raise HTTPException(
                status_code=422,
                detail=(
                    f"goal_outcomes names position {unknown[0]}, and this plan's metadata.goals has "
                    f"{len(positions)} goal(s), counted from 1. Read the plan's summary for the goals "
                    "and their positions."
                ),
            )

    now = datetime.now(timezone.utc)
    # One statement, so two saves arriving together (an assistant repeating a
    # tool call) both succeed instead of the second failing on the key.
    stmt = pg_insert(PlanReview).values(
        plan_id=plan.id,
        user_id=user.id,
        headline=body.headline,
        summary=body.summary,
        goal_outcomes=outcomes,
        created_at=now,
        updated_at=now,
    )
    unchanged = and_(
        PlanReview.summary == stmt.excluded.summary,
        PlanReview.headline.is_not_distinct_from(stmt.excluded.headline),
        PlanReview.goal_outcomes.is_not_distinct_from(stmt.excluded.goal_outcomes),
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=[PlanReview.plan_id],
        set_={
            "headline": stmt.excluded.headline,
            "summary": stmt.excluded.summary,
            "goal_outcomes": stmt.excluded.goal_outcomes,
            "updated_at": case((unchanged, PlanReview.updated_at), else_=stmt.excluded.updated_at),
        },
    ).returning(
        PlanReview.headline,
        PlanReview.summary,
        PlanReview.goal_outcomes,
        PlanReview.created_at,
        PlanReview.updated_at,
    )
    saved = PlanReviewRead.model_validate(db.execute(stmt).one())
    db.commit()
    return saved


@router.delete("/{plan_id}/review", status_code=status.HTTP_204_NO_CONTENT)
def clear_plan_review(plan_id: uuid.UUID, db: DbSession, user: CurrentUser):
    """Remove the coach's review from a plan. The athlete's to do, from the
    app: the coach replaces a review, it does not remove one, so this is not
    in COACH_ROUTES. Nothing to remove is not an error."""
    plan = get_owned(db, Plan, plan_id, user)
    db.execute(delete(PlanReview).where(PlanReview.plan_id == plan.id))
    db.commit()


@router.get("/{plan_id}/schedule", response_model=PlanScheduleResponse)
def get_plan_schedule(plan_id: uuid.UUID, db: DbSession, user: CurrentUser):
    """Return the plan's recurring schedule expanded into concrete dated
    sessions, each flagged where it collides with a queued run."""
    plan = get_owned(db, Plan, plan_id, user)
    return _build_schedule_response(db, user, plan)


def _strength_plan(db: DbSession, user: User, plan_id: uuid.UUID) -> Plan:
    """The plan, for a schedule write. Rejects a non-strength plan: a schedule
    marks gym days, and hanging one on a running plan silently mis-types
    everything downstream — the plan's session counts absorb the strength
    days, and the iOS app renders it as a gym cycle purely because a schedule
    is present. Guarded on write only; readers stay permissive so an existing
    plan can't 404 retroactively."""
    plan = _plan_to_change(db, user, plan_id)
    if plan.activity_type != "strength":
        raise HTTPException(
            status_code=400,
            detail=(
                f"Schedules are for strength plans; this plan's activity_type is "
                f"'{plan.activity_type}'. Create a separate activity_type='strength' "
                f"plan for the gym cycle."
            ),
        )
    return plan


def _store_schedule(db: DbSession, user: User, plan: Plan, schedule: dict) -> PlanScheduleResponse:
    """Write a schedule back to the plan; one with nothing left in it is removed."""
    metadata = dict(plan.metadata_ or {})
    normalized = normalize_schedule(schedule)
    if normalized is None:
        metadata.pop("schedule", None)
    else:
        metadata["schedule"] = normalized
    plan.metadata_ = metadata
    db.commit()
    db.refresh(plan)
    return _build_schedule_response(db, user, plan)


def _sessions_on(schedule: dict, day: date) -> list[dict]:
    found = [s for s in resolve_sessions(schedule) if s["date"] == day]
    if not found:
        raise HTTPException(status_code=404, detail=f"No strength session scheduled on {day.isoformat()}")
    return found


def _without_day(schedule: dict, day: date, found: list[dict]) -> dict:
    """The schedule with every session on `day` taken out: individual ones are
    dropped, and a weekly occurrence is skipped for that date only."""
    out = dict(schedule)
    out["sessions"] = [s for s in out.get("sessions") or [] if str(s.get("date"))[:10] != day.isoformat()]
    if any(s["recurring"] for s in found):
        out["skipDates"] = [*(out.get("skipDates") or []), day.isoformat()]
    return out


@router.put("/{plan_id}/schedule", response_model=PlanScheduleResponse)
def set_plan_schedule(plan_id: uuid.UUID, payload: PlanSchedule, db: DbSession, user: CurrentUser):
    """Set (replace) the plan's schedule: a weekly recurrence, individual
    dated sessions, or both. Stored on plan.metadata.schedule; the response
    includes the resolved dates and any run conflicts as warnings (conflicts
    are surfaced, not blocked). Strength plans only.
    """
    plan = _strength_plan(db, user, plan_id)
    return _store_schedule(db, user, plan, payload.model_dump(by_alias=True, mode="json", exclude_none=True))


@router.post("/{plan_id}/schedule/sessions", response_model=PlanScheduleResponse)
def add_schedule_session(plan_id: uuid.UUID, payload: ScheduleSession, db: DbSession, user: CurrentUser):
    """Add one strength session on its own date, leaving the rest of the
    schedule alone. Starts a schedule when the plan has none, so a plan can be
    made of individual sessions only. Adding the same title on the same date
    again replaces it."""
    plan = _strength_plan(db, user, plan_id)
    schedule = readable_schedule((plan.metadata_ or {}).get("schedule"))
    schedule["sessions"] = [
        *(schedule.get("sessions") or []),
        payload.model_dump(by_alias=True, mode="json", exclude_none=True),
    ]
    return _store_schedule(db, user, plan, schedule)


@router.delete("/{plan_id}/schedule/sessions/{day}", response_model=PlanScheduleResponse)
def remove_schedule_session(plan_id: uuid.UUID, day: date, db: DbSession, user: CurrentUser):
    """Take the session(s) on one date off the schedule. An individual session
    is removed; a weekly occurrence is skipped for that date and keeps
    recurring. 404 when nothing is scheduled that day."""
    plan = _strength_plan(db, user, plan_id)
    schedule = readable_schedule((plan.metadata_ or {}).get("schedule"))
    return _store_schedule(db, user, plan, _without_day(schedule, day, _sessions_on(schedule, day)))


@router.post("/{plan_id}/schedule/sessions/{day}/move", response_model=PlanScheduleResponse)
def move_schedule_session(
    plan_id: uuid.UUID, day: date, payload: ScheduleSessionMove, db: DbSession, user: CurrentUser
):
    """Move the session(s) on one date to another date, keeping title and
    routine. A weekly occurrence moves for that week only. 404 when nothing is
    scheduled on the date moved from."""
    plan = _strength_plan(db, user, plan_id)
    schedule = readable_schedule((plan.metadata_ or {}).get("schedule"))
    found = _sessions_on(schedule, day)
    if payload.to == day:
        return _build_schedule_response(db, user, plan)
    moved = _without_day(schedule, day, found)
    moved["sessions"] = [
        *moved["sessions"],
        *(
            {"date": payload.to.isoformat(), "title": s["title"], "routineId": s["routineId"]}
            for s in found
        ),
    ]
    return _store_schedule(db, user, plan, moved)


@router.delete("/{plan_id}/schedule", response_model=PlanScheduleResponse)
def clear_plan_schedule(plan_id: uuid.UUID, db: DbSession, user: CurrentUser):
    """Remove the plan's whole schedule, weekly pattern and dated sessions alike."""
    plan = _plan_to_change(db, user, plan_id)
    metadata = dict(plan.metadata_ or {})
    metadata.pop("schedule", None)
    plan.metadata_ = metadata
    db.commit()
    db.refresh(plan)
    return _build_schedule_response(db, user, plan)
