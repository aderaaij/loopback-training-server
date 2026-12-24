import uuid
from datetime import date, datetime, time, timedelta, timezone

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import and_, case, delete, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import undefer

from app.auth import CurrentUser
from app.best_efforts import DISTANCES, RunEfforts, RunEffortsMemo, run_efforts
from app.data_consent import BODY, ConsentScope, CurrentConsent
from app.database import DbSession
from app.elevation import with_split_climbs
from app import local_day, session_as_run
from app.local_day import athlete_zone, period_start, workout_day
from app.models.feedback import WorkoutFeedback
from app.models.plan import Plan
from app.models.queue import WorkoutQueue
from app.models.shoe import Shoe
from app.models.workout import Workout, WorkoutAnalysis
from app.routes.queue import _scheduled_date_from_data, queue_item_for_session_id
from app.routes.schedule import STRENGTH_ACTIVITY, build_calendar
from app.schemas.sleep import parse_timezone
from app.schemas.training_load import TrainingLoadRead
from app.schemas.workout import (
    FIGURES,
    BestEffort,
    BestEffortDistance,
    BestEffortsRead,
    BestEffortsWindow,
    BestEffortWorkout,
    PlanDeviationRead,
    PlanDeviationUpdate,
    StrengthAppWorkout,
    WorkoutAnalysisRead,
    WorkoutAnalysisUpdate,
    WorkoutContextQueueItem,
    WorkoutContextRead,
    WorkoutCreate,
    WorkoutList,
    WorkoutPlanLinkUpdate,
    WorkoutRead,
    WorkoutShoeUpdate,
    WorkoutStrengthSession,
    WorkoutSummary,
)
from app.step_results import same_steps
from app.strength_apps import strength_app
from app.tenancy import get_owned, one_at_a_time
from app.training_load import (
    DEFAULT_WEEKS,
    MAX_WEEKS,
    LoadWorkout,
    default_start,
    earliest_day_needed,
    minutes_of,
    pick_effort,
    summarize,
    week_start,
)
from app.was_skipped import set_status, was_skipped
from app.workout_import import find_twin, samples_to_store, take_over, was_imported
from app.workout_summary import downsample_timed, round_floats, strip_samples

router = APIRouter()

RUNNING_ACTIVITY = "running"

# `Workout.data` is deferred (app/models/workout.py): a workout is fetched
# without its samples. The routes that return them ask for the column with
# the row, so they stay one query.
_WITH_SAMPLES = (undefer(Workout.data),)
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
    return shoe.id if _started_in_the_time_of(shoe, payload.start_date) else None


def _started_in_the_time_of(shoe: Shoe, started: datetime) -> bool:
    """Whether a workout began after the pair was added. Only such a workout
    is ever put on a pair without someone choosing it by hand."""
    if started.tzinfo is None:
        started = started.replace(tzinfo=timezone.utc)
    return started >= shoe.created_at


def _planned_shoe_id(db: DbSession, user, session_id: uuid.UUID | None, started: datetime) -> uuid.UUID | None:
    """The pair a workout takes from the session it counts for: the one the
    athlete planned on that session ahead of the run
    (`PUT /api/workouts/queue/{id}/shoe`), while it is still in rotation.

    Any activity, unlike the default pair: someone picked this pair for this
    session. The rule about time is the default pair's, though. A workout
    from before the pair was added does not take it, because that distance is
    already in the pair's starting mileage. It takes a session linked by hand
    to an older workout, or a pair added and planned between a run and its
    first upload, to get there; such a workout is left to the default rule or
    as it is, and the athlete can still put the pair on it themselves.
    """
    if session_id is None:
        return None
    shoe = db.scalars(
        select(Shoe)
        .join(WorkoutQueue, WorkoutQueue.planned_shoe_id == Shoe.id)
        .where(
            WorkoutQueue.id == session_id,
            WorkoutQueue.user_id == user.id,
            Shoe.user_id == user.id,
            Shoe.retired_at.is_(None),
        )
    ).first()
    if shoe is None:
        return None
    return shoe.id if _started_in_the_time_of(shoe, started) else None


def _take_planned_shoe(db: DbSession, user, workout: Workout) -> None:
    """Put the planned pair on a workout that has just come to count for a
    session, and mark it checked: a pair chosen ahead needs no "which pair was
    it?" afterwards. Never over a pair someone set, changed or took off by
    hand (`shoe_confirmed`), which is also what keeps a second change of
    session from moving a pair that came from the first."""
    if workout.shoe_confirmed:
        return
    planned = _planned_shoe_id(db, user, workout.plan_workout_id, workout.start_date)
    if planned is not None:
        workout.shoe_id = planned
        workout.shoe_confirmed = True


def _session_id(db, user, sent: uuid.UUID | None) -> uuid.UUID | None:
    """The session an upload says a workout counts for, as the queue knows
    it. An id that names nothing here is kept as sent, as it always was."""
    if sent is None:
        return None
    item = queue_item_for_session_id(db, user.id, sent)
    return item.id if item is not None else sent


def _keep_session(db, user, workout: Workout) -> None:
    """Keep the session the workout counts for as it was run, where that is
    certain (app/session_as_run.py)."""
    if workout.plan_workout_id is not None:
        item = db.get(WorkoutQueue, workout.plan_workout_id, with_for_update=True)
        if item is not None and item.user_id == user.id:
            session_as_run.keep(db, item)


def _left_its_session(db, workout: Workout, sent: uuid.UUID | None, session_id: uuid.UUID | None) -> bool:
    """Whether an upload says that the workout counts for another session than
    before. A session that was deleted is one the phone cannot name any more,
    or only by the id inside it: that is no change, and the workout still has
    its copy of it."""
    if workout.plan_workout_id == session_id:
        return False
    copy = workout.session_as_run if workout.plan_workout_id is not None else None
    if copy and (sent is None or str(copy["composition"].get("id")).lower() == str(sent)):
        return db.get(WorkoutQueue, workout.plan_workout_id) is not None
    return True


def _dated(workout: Workout, user) -> Workout:
    """The workout with `local_date` on it: the calendar day it was done on,
    in the zone it was recorded in or else the athlete's. Not stored, since
    it follows the athlete's zone for a workout that names none."""
    workout.local_date = workout_day(workout.start_date, workout.time_zone, athlete_zone(user))
    return workout


def _for_coach(workout: Workout, consent: ConsentScope, schema):
    """The workout as this caller may see it. Workouts are always shared, but
    VO2 max is a `body` figure: a coach-scoped read by an athlete who withholds
    `body` gets the workout with it blanked, the same choice that hides the
    daily figure."""
    if consent.allows(BODY):
        return workout
    return _without_body(schema.model_validate(workout))


def _without_body(read):
    """Blanks the `body` figures of a workout read. The column is not the only
    place VO2 max can be: an upload to a server from before the column put
    what it did not know in `data`, and such a workout still has it there."""
    read.vo2_max = None
    data = getattr(read, "data", None)
    if data:
        read.data = {k: v for k, v in data.items() if k not in ("vo2Max", "vo2_max")}
    return read


@router.post("", response_model=WorkoutRead, status_code=status.HTTP_201_CREATED)
def create_workout(payload: WorkoutCreate, db: DbSession, user: CurrentUser):
    try:
        return _store_workout(payload, db, user)
    except IntegrityError:
        # The phone sends a run two or three times, and two first uploads can
        # arrive together: neither finds a row, and the second fails on the
        # id once the first is in. By then it is an ordinary re-upload.
        db.rollback()
        return _store_workout(payload, db, user)


def _store_workout(payload: WorkoutCreate, db: DbSession, user) -> Workout:
    # See app/session_as_run.py.
    one_at_a_time(db, user)
    # Locked, because what an upload may write depends on what is there: a
    # link or a pair the athlete sets by hand meanwhile must not be missed.
    existing = db.get(Workout, payload.id, with_for_update=True)
    if existing and existing.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Workout id belongs to another user")
    session_id = _session_id(db, user, payload.plan_workout_id)
    recorded_in = payload.recorded_in
    if existing:
        existing.activity_type = payload.activity_type
        existing.start_date = payload.start_date
        existing.end_date = payload.end_date
        # A re-upload that names no zone says nothing about where the
        # workout was recorded, so it leaves a zone already known alone.
        if recorded_in is not None:
            existing.time_zone = recorded_in
        for name in FIGURES:
            setattr(existing, name, payload.measured(name, getattr(existing, name)))
        existing.source = payload.source
        # A link the athlete made or removed by hand outlives a re-upload,
        # which only carries the app's automatic match.
        if not existing.plan_link_manual:
            came_to_count_for_another = _left_its_session(db, existing, payload.plan_workout_id, session_id)
            if came_to_count_for_another:
                # Whatever was noted about the old session says nothing
                # about the new one.
                existing.plan_deviation = None
                existing.session_as_run = None
                existing.plan_workout_id = session_id
                # The phone uploads a run two or three times and the session
                # can arrive with a later one, after the first upload put
                # the run on the default pair.
                _take_planned_shoe(db, user, existing)
        # `data` is deferred, so there is no old value here to hold the new
        # one against, and assigning the attribute would write the samples on
        # every upload, changed or not. The phone sends a run twice and a
        # reinstall sends them all, so the database compares instead and
        # writes only samples that differ. `updated_at` moves with them.
        new_data = samples_to_store(payload.data)
        db.execute(
            update(Workout)
            .where(Workout.id == existing.id, Workout.data.is_distinct_from(new_data))
            .values(data=new_data)
            .execution_options(synchronize_session=False)
        )
        # shoe_id and shoe_confirmed are otherwise left alone: the app
        # re-uploads workouts, and that must not undo a pair the athlete
        # picked or took off, nor forget that they did. The one thing that
        # sets them here is above, a session with a planned pair arriving
        # for a workout whose pair nobody has checked. plan_deviation
        # likewise comes in through its own endpoint. The coach's analysis is
        # a row of its own (WorkoutAnalysis) that nothing here writes.
        _keep_session(db, user, existing)
        db.commit()
        db.refresh(existing)
        return _dated(existing, user)

    # The pair picked for the session ahead of the run, else the default one.
    planned_shoe_id = _planned_shoe_id(db, user, session_id, payload.start_date)
    workout = Workout(
        id=payload.id,
        user_id=user.id,
        activity_type=payload.activity_type,
        start_date=payload.start_date,
        end_date=payload.end_date,
        time_zone=recorded_in,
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
        shoe_id=planned_shoe_id or _default_shoe_id(db, user, payload),
        shoe_confirmed=planned_shoe_id is not None,
    )
    # The same outing may be here from a file already (app/workout_import.py).
    imported = None
    if not was_imported(payload.source):
        imported = find_twin(db, user, payload.start_date, payload.end_date, imported_only=True)
    db.add(workout)
    if imported is not None:
        take_over(db, imported, workout)
    _keep_session(db, user, workout)
    db.commit()
    db.refresh(workout)
    return _dated(workout, user)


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
    limit: int = Query(default=50, ge=0, le=200),
    offset: int = Query(default=0, ge=0, le=1_000_000),
):
    # Ties are broken by id: two workouts that started in the same instant
    # (one run recorded by two apps) must not swap places between pages.
    q = select(Workout).where(Workout.user_id == user.id).order_by(Workout.start_date.desc(), Workout.id)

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
    return [_for_coach(_dated(w, user), consent, WorkoutList) for w in db.scalars(q).all()]


def _total(values: list[float | None]) -> float | None:
    """Sum of the values that are there; None when none is, as SQL's SUM."""
    present = [v for v in values if v is not None]
    return sum(present) if present else None


def _mean(values: list[float | None]) -> float | None:
    present = [v for v in values if v is not None]
    return sum(present) / len(present) if present else None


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
    """Totals per week, month or year and activity type, newest first.

    A workout counts in the period its own day falls in: the day in the zone
    it was recorded in, or else in the athlete's (app/local_day.py). So the
    periods are the athlete's weeks, Monday to Sunday, and not UTC's: a run
    on Sunday evening in New York belongs to the week that is ending.
    `period` is the first day of the period, written as the midnight
    timestamp it has always been.

    Grouped here and not with `date_trunc`, which can only cut every row in
    one zone, and that zone would be the database session's.
    """
    q = select(
        Workout.start_date,
        Workout.time_zone,
        Workout.activity_type,
        Workout.total_distance,
        Workout.duration,
        Workout.total_energy_burned,
    ).where(Workout.user_id == user.id)

    if activity_type:
        q = q.where(Workout.activity_type == activity_type)
    if start_after:
        q = q.where(Workout.start_date >= start_after)
    if start_before:
        q = q.where(Workout.start_date <= start_before)

    tz = athlete_zone(user)
    groups: dict[tuple, list] = {}
    for row in db.execute(q):
        start = period_start(workout_day(row.start_date, row.time_zone, tz), period)
        groups.setdefault((start, row.activity_type), []).append(row)

    # Newest period first; a limit keeps the most recent
    # (period × activity_type) rows and history stays reachable via
    # start_before. Without it the response grows forever.
    newest_first = sorted(groups.items(), key=lambda item: item[0][1])
    newest_first.sort(key=lambda item: item[0][0], reverse=True)
    if limit:
        newest_first = newest_first[:limit]

    out = []
    for (start, activity), rows in newest_first:
        total_distance = _total([r.total_distance for r in rows])
        total_duration = _total([r.duration for r in rows])
        avg_distance = _mean([r.total_distance for r in rows])
        avg_duration = _mean([r.duration for r in rows])
        total_energy = _total([r.total_energy_burned for r in rows])
        out.append(
            WorkoutSummary(
                period=f"{start.isoformat()} 00:00:00+00:00",
                activity_type=activity,
                count=len(rows),
                total_distance=round(total_distance, 1) if total_distance is not None else None,
                total_duration=round(total_duration, 1) if total_duration is not None else None,
                avg_distance=round(avg_distance, 1) if avg_distance else None,
                avg_duration=round(avg_duration, 1) if avg_duration else None,
                total_energy_burned=round(total_energy, 1) if total_energy is not None else None,
            )
        )
    return out


@router.get("/load", response_model=TrainingLoadRead)
def training_load(
    db: DbSession,
    user: CurrentUser,
    start_date: date | None = None,
    end_date: date | None = None,
    weeks: int = Query(
        default=DEFAULT_WEEKS,
        ge=1,
        le=MAX_WEEKS,
        description="Calendar weeks to return, ending with the week of end_date. Ignored when start_date is given.",
    ),
    timezone_name: str | None = Query(
        default=None,
        alias="timezone",
        description="IANA zone that decides what today is and which day a workout belongs to when it "
        "does not carry its own (default: the athlete's zone, or UTC when none is set).",
    ),
    daily: bool = Query(default=True, description="false leaves the day-by-day series out."),
):
    """Training load day by day and week by week, and the last seven days
    against the athlete's usual week.

    Load is effort (1 to 10) times minutes per workout, over every activity;
    a workout without an effort score is counted and left out of the load.
    The figures and their reasons are in app/training_load.py.

    The window runs to `end_date` (today when omitted, and never later) and
    starts on a Monday: `start_date` is moved back to the Monday of its week,
    so every week in the answer but the last is a whole one. Computed on each
    call from seven columns of the workouts in the window; nothing is stored
    and no workout's `data` is read.

    Everything here is training data, which a coach always sees, so the
    answer is the same for the athlete and for a coach token.

    Days are counted as everywhere else (app/local_day.py): a workout in the
    zone it was recorded in, a workout that names none and today in the
    athlete's zone. `timezone` stands in for the athlete's zone when given.
    """
    try:
        tz = parse_timezone(timezone_name) if timezone_name else athlete_zone(user)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    today = local_day.now().astimezone(tz).date()
    end = min(end_date or today, today)
    if start_date is not None and start_date > end:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="start_date must not be after end_date or today"
        )
    try:
        start = week_start(start_date) if start_date is not None else default_start(end, weeks)
        if (end - start).days >= MAX_WEEKS * 7:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=f"The window may span at most {MAX_WEEKS} weeks"
            )

        # A day wider on each side than the local days asked for: a workout's
        # local day can be the neighbour of its UTC day. summarize() drops what
        # still falls outside.
        first_needed = earliest_day_needed(start, end, today)
        win_start = datetime.combine(first_needed - timedelta(days=1), time.min, tzinfo=timezone.utc)
        win_end = datetime.combine(end + timedelta(days=2), time.min, tzinfo=timezone.utc)
    except OverflowError as exc:
        # The window and its baseline reach back from the dates asked for,
        # and a date in the first weeks of year 1 leaves no room for that.
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="start_date or end_date is too far back"
        ) from exc
    rows = db.execute(
        select(
            Workout.start_date,
            Workout.time_zone,
            Workout.end_date,
            Workout.activity_type,
            Workout.duration,
            Workout.effort_score,
            Workout.estimated_effort_score,
        ).where(
            Workout.user_id == user.id,
            Workout.start_date >= win_start,
            Workout.start_date < win_end,
        )
    ).all()
    workouts = []
    for row in rows:
        effort, rated = pick_effort(row.effort_score, row.estimated_effort_score)
        workouts.append(
            LoadWorkout(
                day=workout_day(row.start_date, row.time_zone, tz),
                activity_type=row.activity_type,
                minutes=minutes_of(row.duration, row.start_date, row.end_date),
                effort=effort,
                rated=rated,
            )
        )

    # How long the athlete has been recording at all, which decides whether
    # there is a baseline to compare the last week with.
    first = db.execute(
        select(Workout.start_date, Workout.time_zone)
        .where(Workout.user_id == user.id)
        .order_by(Workout.start_date)
        .limit(1)
    ).first()
    first_day = workout_day(first.start_date, first.time_zone, tz) if first is not None else None

    return {
        "timezone": timezone_name or user.timezone or "UTC",
        **summarize(workouts, start, end, today, first_day, daily=daily),
    }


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
    try:
        since = (
            _utc(start_after)
            if start_after is not None
            else (until or datetime.now(timezone.utc)) - timedelta(days=days)
        )
    except OverflowError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="start_before is too far back for a window of that many days"
        ) from exc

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
    # A run deleted since the rows were read has no splits to read any more.
    rows = [row for row in rows if row.id in held]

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
    arrays in `data` (route GPS points, cadence, heart rate and the running
    series: power, speed, stride length, vertical oscillation, ground contact
    time — ~600 kB and up for a GPS run) are replaced by a compact
    `data.samplesSummary`, and float noise is rounded away — root columns
    included, not just the blob."""
    workout = _dated(get_owned(db, Workout, workout_id, user, options=_WITH_SAMPLES), user)
    if include_samples:
        return _for_coach(workout, consent, WorkoutRead)
    read = WorkoutRead.model_validate(workout)
    if not consent.allows(BODY):
        _without_body(read)
    read.data = strip_samples(read.data)
    # The ORM float columns carry the same double-precision noise as the blob.
    for name, value in list(read):
        if isinstance(value, float):
            setattr(read, name, round(value, 2))
    return read


@router.get("/{workout_id}/splits")
def get_workout_splits(workout_id: uuid.UUID, db: DbSession, user: CurrentUser):
    """The workout's splits, or its events when it has none. The climb in each
    split is worked out from the route, not the sum the phone sent
    (app/elevation.py); `data.splits` of the full workout has that one."""
    data = get_owned(db, Workout, workout_id, user, options=_WITH_SAMPLES).data
    if "splits" in data:
        return round_floats(with_split_climbs(data["splits"], data.get("route")))
    return round_floats(data.get("events", []))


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
    workout = get_owned(db, Workout, workout_id, user, options=_WITH_SAMPLES)
    samples = workout.data.get("heartRate", workout.data.get("heartRateSamples", []))
    if max_samples and isinstance(samples, list):
        samples = downsample_timed(samples, max_samples)
    return samples


def _strength_app_workout(db: DbSession, user, workout: Workout) -> StrengthAppWorkout | None:
    """The workout as the athlete's strength app knows it: set only when the
    athlete chose an app and the workout came from it."""
    app = strength_app(user.strength_app)
    if app is None or not app.wrote(workout.source):
        return None
    # Two keys of the metadata, not the column: `data` also holds the heart
    # rate samples, and the context returns none.
    workout_id, title = db.execute(
        select(
            Workout.data[("metadata", app.workout_id_key)].astext,
            Workout.data[("metadata", app.title_key)].astext,
        ).where(Workout.id == workout.id)
    ).one()
    return StrengthAppWorkout(app=app.key, workout_id=workout_id or None, title=title or None)


def _strength_sessions(db: DbSession, user, workout: Workout) -> list[WorkoutStrengthSession]:
    """The planned strength sessions this workout counts for, as the
    calendar has them on the workout's own day. Only a strength workout can
    count for one, so the calendar is not asked about anything else."""
    if workout.activity_type != STRENGTH_ACTIVITY:
        return []
    tz = athlete_zone(user)
    day = workout_day(workout.start_date, workout.time_zone, tz)
    return [
        WorkoutStrengthSession(
            plan_id=entry["planId"],
            plan_name=entry["planName"],
            date=entry["date"],
            title=entry["title"],
            routine_id=entry["routineId"],
        )
        for entry in build_calendar(db, user.id, day, day, tz)["entries"]
        if entry["kind"] == "strength" and entry["workoutId"] == str(workout.id)
    ]


def _context(db: DbSession, user, workout: Workout) -> WorkoutContextRead:
    queue_item = plan = feedback = as_run = None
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
        # Only said when the session no longer says it itself.
        as_run = workout.session_as_run
        if as_run and queue_row is not None and same_steps(as_run["composition"], queue_row.workout_data):
            as_run = None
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
        session_as_run=as_run,
        plan=plan,
        feedback=feedback,
        plan_deviation=workout.plan_deviation,
        analysis=db.get(WorkoutAnalysis, workout.id),
        strength_app_workout=_strength_app_workout(db, user, workout),
        strength_sessions=_strength_sessions(db, user, workout),
    )


@router.get("/{workout_id}/context", response_model=WorkoutContextRead)
def get_workout_context(workout_id: uuid.UUID, db: DbSession, user: CurrentUser):
    """Server-held linkage for a recorded workout: the queue item it fulfilled
    (via plan_workout_id), the plan behind that item, and any feedback filed
    against it. Every key is null for a workout that never matched a queued
    session, so clients can call this unconditionally.

    Also the one place the coach's analysis of the workout is read
    (`analysis`, null until one is saved). What the athlete shares does not
    hold it back: it is the coach's own text about a workout, and workouts
    are always shared.

    For a strength workout: the planned strength sessions it counts for
    (`strength_sessions`), and, when it came from the app the athlete logs
    strength in, that app's id and title for it (`strength_app_workout`)."""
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
    # The check-in is under the id the watch had the session under, which for
    # one edited before 0.1.37 is the one inside its composition.
    ids = {item.id}
    try:
        inner = uuid.UUID(str((item.workout_data or {}).get("id")))
    except ValueError:
        inner = None
    if inner is not None and queue_item_for_session_id(db, user.id, inner) is item:
        ids.add(inner)
    skipped = was_skipped(item) or db.scalars(
        select(WorkoutFeedback.id).where(
            WorkoutFeedback.user_id == user.id,
            WorkoutFeedback.workout_id.in_(ids),
            WorkoutFeedback.action == "skip",
            WorkoutFeedback.dismissed.is_(False),
        )
    ).first()
    set_status(item, "skipped" if skipped else "synced")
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

    A workout whose pair of shoes nobody has checked takes the pair planned
    on the session it is linked to, as an upload does.
    """
    # One link at a time: it can change two workouts and two sessions, and two
    # requests that trade sessions would each hold what the other one needs.
    one_at_a_time(db, user)
    # The session first: of two workouts linked to it at once, the second then
    # finds the first and takes its place, instead of both counting for it.
    item = (
        get_owned(db, WorkoutQueue, body.plan_workout_id, user, lock=True)
        if body.plan_workout_id is not None
        else None
    )
    workout = get_owned(db, Workout, workout_id, user, lock=True)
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
            other.session_as_run = None
        set_status(item, "completed")
        item.completed_at = workout.end_date

    workout.plan_workout_id = item.id if item is not None else None
    workout.plan_link_manual = True
    if workout.plan_workout_id != previous_id:
        # It compared the workout with the session it has just left. The
        # phone compares again for the new one.
        workout.plan_deviation = None
        workout.session_as_run = None
        # And the pair planned on the new one is the workout's, unless
        # someone already said which pair it was.
        _take_planned_shoe(db, user, workout)
    session_as_run.keep(db, item)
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
    # Locked: the phone sends the comparison after every upload and again with
    # the athlete's answer, and the one without must not lose the other's.
    workout = get_owned(db, Workout, workout_id, user, lock=True)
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
    workout = get_owned(db, Workout, workout_id, user, lock=True)
    workout.plan_deviation = None
    db.commit()


@router.put("/{workout_id}/analysis", response_model=WorkoutAnalysisRead)
def set_workout_analysis(workout_id: uuid.UUID, body: WorkoutAnalysisUpdate, db: DbSession, user: CurrentUser):
    """Save what the coach concluded about a workout, for the athlete to
    read on the run and for a later conversation to pick up.

    One per workout, so this is an upsert and a second save replaces the
    first: `created_at` stays, `updated_at` moves. Saving the very same text
    again changes nothing, `updated_at` included, so a request that was sent
    twice does not read as a rewrite.

    The coach calls this (it is in COACH_ROUTES), and the athlete's own token
    may too. Taking an analysis away again is the athlete's alone, below.
    """
    workout = get_owned(db, Workout, workout_id, user)
    now = datetime.now(timezone.utc)
    # One statement, so two saves arriving together (an assistant repeating a
    # tool call) both succeed instead of the second failing on the key.
    stmt = pg_insert(WorkoutAnalysis).values(
        workout_id=workout.id,
        user_id=user.id,
        headline=body.headline,
        summary=body.summary,
        created_at=now,
        updated_at=now,
    )
    unchanged = and_(
        WorkoutAnalysis.summary == stmt.excluded.summary,
        WorkoutAnalysis.headline.is_not_distinct_from(stmt.excluded.headline),
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=[WorkoutAnalysis.workout_id],
        set_={
            "headline": stmt.excluded.headline,
            "summary": stmt.excluded.summary,
            "updated_at": case((unchanged, WorkoutAnalysis.updated_at), else_=stmt.excluded.updated_at),
        },
    ).returning(
        WorkoutAnalysis.headline, WorkoutAnalysis.summary, WorkoutAnalysis.created_at, WorkoutAnalysis.updated_at
    )
    saved = WorkoutAnalysisRead.model_validate(db.execute(stmt).one())
    db.commit()
    return saved


@router.delete("/{workout_id}/analysis", status_code=status.HTTP_204_NO_CONTENT)
def clear_workout_analysis(workout_id: uuid.UUID, db: DbSession, user: CurrentUser):
    """Remove the coach's analysis from a workout. The athlete's to do, from
    the dashboard or the app: the coach replaces an analysis, it does not
    remove one, so this is not in COACH_ROUTES. Nothing to remove is not an
    error."""
    workout = get_owned(db, Workout, workout_id, user)
    db.execute(delete(WorkoutAnalysis).where(WorkoutAnalysis.workout_id == workout.id))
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
    workout = get_owned(db, Workout, workout_id, user, lock=True)
    if body.shoe_id is not None:
        get_owned(db, Shoe, body.shoe_id, user)  # 404s if the pair isn't the caller's
    workout.shoe_id = body.shoe_id
    workout.shoe_confirmed = True
    db.commit()
    db.refresh(workout)
    return _for_coach(_dated(workout, user), consent, WorkoutList)


@router.delete("/{workout_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_workout(workout_id: uuid.UUID, db: DbSession, user: CurrentUser):
    """Remove a workout. The session it counted for is not done any more, so
    it reopens as it does when the link is taken off."""
    one_at_a_time(db, user)
    workout = get_owned(db, Workout, workout_id, user)
    session_id = workout.plan_workout_id
    db.delete(workout)
    db.flush()
    if session_id is not None:
        _reopen_if_unfulfilled(db, user, session_id)
    db.commit()
