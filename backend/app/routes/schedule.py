"""Unified training calendar: merges scheduled runs (Apple Watch queue) with
recurring strength sessions (from plan schedules), flagging same-day conflicts.

This is the shared timeline the LLM reads to place strength sessions around
existing runs, and that the dashboard renders as a weekly grid.

Its days are the athlete's (app/local_day.py): a run is on the day its
scheduled instant falls on where the athlete lives, and a strength session is
done when a strength workout was recorded on its date, by the workout's own
day. The dates of a strength schedule are calendar days as they are.
"""

import uuid
from datetime import date, timedelta, tzinfo

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select

from app.auth import CurrentUser
from app.database import DbSession
from app.local_day import UTC, athlete_zone, day_in, instants_around, today_for, workout_day
from app.models.plan import SCHEDULED_STATUSES, Plan
from app.models.queue import WorkoutQueue
from app.models.workout import Workout
from app.schedule_utils import resolve_sessions

router = APIRouter()

# HealthKit source/activity for completed strength sessions (e.g. Hevy).
STRENGTH_ACTIVITY = "traditionalStrength"

# Two years, a leap day included. The dashboard asks for up to six weeks and
# the phone app for ten.
MAX_DAYS_APART = 731


def build_calendar(
    db: DbSession, user_id: uuid.UUID | None, date_from: date, date_to: date, tz: tzinfo = UTC
) -> dict:
    """Merge scheduled runs + strength sessions in a window.

    ``user_id`` scopes every sub-query to one user; pass ``None`` for an
    unscoped, all-users view (the dashboard's temporary Phase-2 behaviour until
    it gets per-user auth in Phase 3). ``tz`` is the athlete's zone, the one
    their days are counted in.
    """
    # Every instant that could be on a day of the window in some zone; each
    # row's own day decides below whether it is.
    lo, hi = instants_around(date_from, date_to)

    def in_window(day: date) -> bool:
        return date_from <= day <= date_to

    # --- Scheduled runs (queued Apple Watch compositions) ---
    run_q = select(WorkoutQueue).where(
        WorkoutQueue.scheduled_date.is_not(None),
        WorkoutQueue.scheduled_date >= lo,
        WorkoutQueue.scheduled_date < hi,
    )
    # Only what done-matching needs: a workout's row carries its samples.
    done_q = select(Workout.id, Workout.start_date, Workout.time_zone).where(
        Workout.activity_type == STRENGTH_ACTIVITY,
        Workout.start_date >= lo,
        Workout.start_date < hi,
    )
    active_plans_q = select(Plan).where(Plan.status.in_(SCHEDULED_STATUSES))
    if user_id is not None:
        run_q = run_q.where(WorkoutQueue.user_id == user_id)
        done_q = done_q.where(Workout.user_id == user_id)
        active_plans_q = active_plans_q.where(Plan.user_id == user_id)

    run_rows: list[WorkoutQueue] = []
    run_day: dict[uuid.UUID, date] = {}
    for r in db.scalars(run_q):
        day = day_in(r.scheduled_date, tz)
        if in_window(day):
            run_rows.append(r)
            run_day[r.id] = day

    # --- Completed strength sessions in the window (for done-matching) ---
    # Earliest first, ties broken by id, so a day with several strength
    # workouts always links to the same one.
    done_by_date: dict[date, uuid.UUID] = {}
    for workout_id, start, recorded_in in db.execute(done_q.order_by(Workout.start_date, Workout.id)):
        done_by_date.setdefault(workout_day(start, recorded_in, tz), workout_id)

    # --- The workout recorded for each queued run, if any ---
    # Newest first, ties broken by id, so an item with several linked workouts
    # always shows the same one. Only the two ids are fetched: a run's row
    # carries its samples and route, and the app asks for this calendar on
    # every launch.
    workout_for_run: dict[uuid.UUID, uuid.UUID] = {}
    if run_rows:
        linked_q = select(Workout.id, Workout.plan_workout_id).where(
            Workout.plan_workout_id.in_([r.id for r in run_rows])
        )
        if user_id is not None:
            linked_q = linked_q.where(Workout.user_id == user_id)
        for workout_id, item_id in db.execute(linked_q.order_by(Workout.start_date.desc(), Workout.id)):
            workout_for_run.setdefault(item_id, workout_id)

    # --- Recurring strength sessions from live + upcoming plan schedules ---
    active_plans = db.scalars(active_plans_q).all()

    # Queued runs may reference plans that are no longer active, so the
    # active-plan set alone can't resolve every run's plan name.
    plan_names = {p.id: p.name for p in active_plans}
    missing_plan_ids = {r.plan_id for r in run_rows if r.plan_id and r.plan_id not in plan_names}
    if missing_plan_ids:
        # Scoped like every other query here. The queue routes refuse a run
        # on someone else's plan, and this keeps such a row, should one exist
        # from before they did, from giving that plan's name away.
        names_q = select(Plan).where(Plan.id.in_(missing_plan_ids))
        if user_id is not None:
            names_q = names_q.where(Plan.user_id == user_id)
        for p in db.scalars(names_q):
            plan_names[p.id] = p.name

    entries: list[dict] = []

    for r in run_rows:
        d = run_day[r.id]
        entries.append({
            "date": d.isoformat(),
            "kind": "run",
            "title": r.title,
            "activityType": r.activity_type,
            "status": r.status,
            "planId": str(r.plan_id) if r.plan_id else None,
            "planName": plan_names.get(r.plan_id),
            "routineId": None,
            "queueId": str(r.id),
            # The pair of shoes picked for the run ahead of time, if any.
            "plannedShoeId": str(r.planned_shoe_id) if r.planned_shoe_id else None,
            "workoutId": str(workout_for_run[r.id]) if r.id in workout_for_run else None,
            "completed": r.status == "completed",
            # The athlete may leave it out: past its day and not done, it is
            # not a missed run (models/queue.py).
            "optional": r.optional,
            "conflict": False,
        })

    for plan in active_plans:
        schedule = (plan.metadata_ or {}).get("schedule")
        for s in resolve_sessions(schedule):
            d = s["date"]
            if d < date_from or d > date_to:
                continue
            entries.append({
                "date": d.isoformat(),
                "kind": "strength",
                "title": s["title"],
                # The session's own type, not the plan's. These two disagree
                # whenever a schedule sits on a non-strength plan, and the
                # constant is also what `completed` is matched against above —
                # so taking it from the plan let one entry claim two
                # vocabularies at once.
                "activityType": STRENGTH_ACTIVITY,
                "status": None,
                "planId": str(plan.id),
                "planName": plan.name,
                "routineId": s["routineId"],
                "queueId": None,
                "plannedShoeId": None,
                "workoutId": str(done_by_date[d]) if d in done_by_date else None,
                "completed": d in done_by_date,
                "optional": False,
                "conflict": False,
            })

    # --- Flag same-day run/strength collisions (skipped runs don't collide) ---
    kinds_by_date: dict[str, set] = {}
    for e in entries:
        if e["status"] != "skipped":
            kinds_by_date.setdefault(e["date"], set()).add(e["kind"])
    for e in entries:
        if e["status"] != "skipped" and {"run", "strength"} <= kinds_by_date.get(e["date"], set()):
            e["conflict"] = True

    entries.sort(key=lambda e: (e["date"], e["kind"]))
    return {"from": date_from.isoformat(), "to": date_to.isoformat(), "entries": entries}


@router.get("/calendar")
def get_calendar(
    db: DbSession,
    user: CurrentUser,
    date_from: date | None = Query(default=None, alias="from"),
    date_to: date | None = Query(default=None, alias="to"),
):
    """Unified run + strength calendar between ``from`` and ``to`` (defaults to
    today .. +28 days, today being the athlete's). Each entry carries a
    ``conflict`` flag when a run and a strength session share a date. At most
    two years at a time."""
    today = today_for(user)
    date_from = date_from or today
    date_to = date_to or (today + timedelta(days=28))
    if (date_to - date_from).days > MAX_DAYS_APART:
        raise HTTPException(status_code=422, detail="Ask for at most two years at a time")
    # The window is read a day or two wider (instants_around), and there is
    # no day before the first or after the last one a date can hold.
    date_from = max(date_from, date.min + timedelta(days=1))
    date_to = min(date_to, date.max - timedelta(days=2))
    return build_calendar(db, user.id, date_from, date_to, athlete_zone(user))
