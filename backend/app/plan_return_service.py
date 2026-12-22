"""Finding the plan a setback interrupted, and moving it (app/plan_return.py
has the rules and the arithmetic)."""

import uuid
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import plan_races
from app.local_day import athlete_zone, day_in, instants_around
from app.models.action import WorkoutAction
from app.models.plan import Plan
from app.models.queue import WorkoutQueue
from app.models.setback import Setback
from app.plan_return import (
    OFFERED_FOR_DAYS,
    WEEK,
    Shift,
    resume_day,
    shifted_metadata,
    shifts,
    suggested,
    week_start,
)
from app.routes.actions import _id_on_watch
from app.schemas.setback import PlanReturnOption, PlanReturnOptions, PlanReturnOut, PlanReturnRace
from app.step_results import with_edit_noted, without_history


def _interrupted_plan(db: Session, user, setback: Setback, today: date, lock: bool = False) -> Plan | None:
    """The active plan the setback fell in: a running plan before any other
    activity's. Never a strength plan, whose sessions are dated in its own
    schedule and are moved there. None once the setback is weeks behind."""
    if setback.end_date < today - timedelta(days=OFFERED_FOR_DAYS):
        return None
    q = select(Plan).where(
        Plan.user_id == user.id,
        Plan.status == "active",
        Plan.activity_type != "strength",
        Plan.start_date <= setback.end_date,
    )
    plans = [
        p for p in db.scalars(q.with_for_update() if lock else q).all()
        if p.end_date is None or p.end_date >= setback.start_date
    ]
    return min(plans, key=lambda p: (p.activity_type != "running", p.start_date), default=None)


def _race_ahead(plan: Plan, today: date) -> PlanReturnRace | None:
    race = next((r for r in plan_races.races(plan.metadata_) if r.day >= today), None)
    return PlanReturnRace(name=race.name, date=race.day) if race else None


def has_moved(setback: Setback) -> bool:
    return bool((setback.plan_return or {}).get("weeksMoved"))


def _lost_from(db: Session, user, setback: Setback, plan: Plan) -> date:
    """The first day of the setback the plan has not been moved for yet. An
    injury that ran alongside an illness, or a relapse, shares its days with
    a setback the plan was already moved for, and those count once."""
    made = db.scalars(
        select(Setback.plan_return).where(
            Setback.user_id == user.id, Setback.id != setback.id, Setback.plan_return.is_not(None)
        )
    ).all()
    days = [
        date.fromisoformat(r["decidedOn"]) for r in made if r.get("weeksMoved") and r.get("planId") == str(plan.id)
    ]
    return max([setback.start_date, *days])


def _option(plan: Plan, shift: Shift, fixed: bool) -> PlanReturnOption:
    keep = shift.choice == "keep"
    weeks = 0 if fixed else shift.weeks
    return PlanReturnOption(
        choice=shift.choice,
        from_week=None if keep else shift.pivot + 1,
        resumes_on=None if keep or fixed else week_start(plan.start_date, shift.pivot + weeks),
        easy_weeks=0 if fixed else shift.easy_weeks,
        weeks_moved=weeks,
        end_date=plan.end_date + timedelta(days=weeks * WEEK) if plan.end_date else None,
    )


def _shifts_for(db: Session, user, plan: Plan, setback: Setback, today: date) -> list[Shift]:
    lost_from = _lost_from(db, user, setback, plan)
    if lost_from > setback.end_date:
        return []
    return shifts(plan.start_date, lost_from, setback.end_date, today)


def options_for(db: Session, user, setback: Setback, today: date) -> PlanReturnOptions:
    if setback.end_date is None or has_moved(setback):
        return PlanReturnOptions()
    plan = _interrupted_plan(db, user, setback, today)
    if plan is None:
        return PlanReturnOptions()
    ways = _shifts_for(db, user, plan, setback, today)
    if not ways:
        return PlanReturnOptions()
    race = _race_ahead(plan, today)
    return PlanReturnOptions(
        plan_id=plan.id,
        plan_name=plan.name,
        suggested=suggested((setback.end_date - _lost_from(db, user, setback, plan)).days + 1),
        race=race,
        options=[_option(plan, s, race is not None) for s in ways],
    )


def _later(instant: datetime, weeks: int, tz) -> datetime:
    """The same time of day, whole weeks on, where the athlete is: a run at
    eight stays at eight when the clocks change in between."""
    if instant.tzinfo is None:
        instant = instant.replace(tzinfo=timezone.utc)
    local = instant.astimezone(tz)
    return (local + timedelta(days=weeks * WEEK)).astimezone(timezone.utc)


def _dated(composition: dict | None, when: datetime) -> dict | None:
    if composition is None:
        return None
    return {**composition, "scheduledDate": when.strftime("%Y-%m-%dT%H:%M:%SZ")}


def _move_sessions(db: Session, user, plan: Plan, shift: Shift, resume: date) -> tuple[int, int]:
    """Move what is still ahead, and plan the weeks that were lost again.

    A lost session keeps its row, as skipped, and a new one takes its place
    later: the plan's history says what happened in the weeks it happened in.
    Sessions done in the week that comes again are planned again with it.
    """
    tz = athlete_zone(user)
    first = week_start(plan.start_date, shift.pivot)
    lo, _ = instants_around(first, first)
    items = db.scalars(
        select(WorkoutQueue)
        .where(
            WorkoutQueue.user_id == user.id,
            WorkoutQueue.plan_id == plan.id,
            WorkoutQueue.scheduled_date >= lo,
        )
        .order_by(WorkoutQueue.scheduled_date)
    ).all()
    # An edit or a delete the phone has not picked up yet is newer than the row.
    waiting = {
        a.workout_id: a
        for a in db.scalars(
            select(WorkoutAction).where(WorkoutAction.user_id == user.id).order_by(WorkoutAction.created_at)
        )
    }

    moved = repeated = 0
    for item in items:
        on_watch = _id_on_watch(db, user, item.id)
        action = waiting.get(on_watch)
        if action is not None and action.action == "delete":
            continue
        composition = item.workout_data
        when = item.scheduled_date
        if action is not None and action.composition is not None:
            composition = action.composition
            raw = composition.get("scheduledDate")
            try:
                when = datetime.fromisoformat(raw.replace("Z", "+00:00")) if isinstance(raw, str) else when
            except ValueError:
                pass
        day = day_in(when, tz)
        if day < first:
            continue
        later = _later(when, shift.weeks, tz)

        if day >= resume:
            if item.status in ("completed", "skipped"):
                continue
            again = _dated(composition, later)
            if again is not None:
                # Other steps only when an edit was waiting, and on the watch
                # once the phone has taken the action below.
                again = with_edit_noted(item.workout_data, again, since=datetime.now(timezone.utc), until=None)
            item.workout_data = again
            item.scheduled_date = later
            if item.status != "pending" and item.workout_data is not None:
                # Already on the watch: the phone moves it there.
                db.add(WorkoutAction(
                    user_id=user.id, workout_id=on_watch, action="edit",
                    composition={**without_history(item.workout_data), "id": str(on_watch)},
                ))
            moved += 1
            continue

        new_id = uuid.uuid4()
        again = without_history(_dated(composition, later))
        db.add(WorkoutQueue(
            id=new_id,
            user_id=user.id,
            plan_id=plan.id,
            activity_type=item.activity_type,
            title=item.title,
            description=item.description,
            workout_data=None if again is None else {**again, "id": str(new_id)},
            scheduled_date=later,
            planned_shoe_id=item.planned_shoe_id,
        ))
        if item.status != "completed":
            item.status = "skipped"
        repeated += 1
    return moved, repeated


def _overlapped(db: Session, user, plan: Plan) -> str | None:
    if plan.end_date is None:
        return None
    return db.scalars(
        select(Plan.name)
        .where(
            Plan.user_id == user.id,
            Plan.id != plan.id,
            Plan.status == "upcoming",
            Plan.activity_type == plan.activity_type,
            Plan.start_date <= plan.end_date,
        )
        .order_by(Plan.start_date)
    ).first()


def apply_choice(db: Session, user, setback: Setback, choice: str, today: date) -> PlanReturnOut | None:
    """Carry the choice out and record it on the setback. None when there is
    no plan, or not that choice. Committing is the caller's."""
    plan = _interrupted_plan(db, user, setback, today, lock=True)
    if plan is None:
        return None
    shift = next((s for s in _shifts_for(db, user, plan, setback, today) if s.choice == choice), None)
    if shift is None:
        return None

    race = _race_ahead(plan, today)
    option = _option(plan, shift, race is not None)
    before = plan.end_date
    moved = repeated = 0
    if option.weeks_moved:
        plan.metadata_ = shifted_metadata(plan.metadata_, shift.pivot, shift.weeks)
        plan.end_date = option.end_date
        moved, repeated = _move_sessions(db, user, plan, shift, resume_day(setback.end_date, today))

    out = PlanReturnOut(
        **option.model_dump(),
        plan_id=plan.id,
        plan_name=plan.name,
        race=race,
        previous_end_date=before,
        sessions_moved=moved,
        sessions_repeated=repeated,
        overlaps_plan=_overlapped(db, user, plan) if option.weeks_moved else None,
        decided_on=today,
    )
    setback.plan_return = out.model_dump(mode="json", by_alias=True)
    return out
