"""Finding the plan a setback interrupted, and moving it (app/plan_return.py
has the rules and the arithmetic)."""

import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app import plan_races, session_as_run
from app.local_day import athlete_zone, day_in
from app.models.action import WorkoutAction
from app.models.feedback import WorkoutFeedback
from app.models.fuel import FuelEntry
from app.models.plan import SCHEDULED_STATUSES, Plan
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


_YEARS = range(1900, 2200)


@dataclass(frozen=True)
class _Session:
    """A session of the plan as it will be once the phone has caught up."""

    item: WorkoutQueue
    on_watch: uuid.UUID
    composition: dict | None
    when: datetime
    day: date


def _sessions(db: Session, user, plan: Plan) -> list[_Session]:
    """The plan's dated sessions, soonest first, with what the phone has not
    picked up yet applied: an edit can bring a session to another day, and
    one waiting to be deleted is no longer part of the plan."""
    tz = athlete_zone(user)
    waiting = {
        a.workout_id: a
        for a in db.scalars(
            select(WorkoutAction).where(WorkoutAction.user_id == user.id).order_by(WorkoutAction.created_at)
        )
    }
    out = []
    for item in db.scalars(
        select(WorkoutQueue).where(
            WorkoutQueue.user_id == user.id,
            WorkoutQueue.plan_id == plan.id,
            WorkoutQueue.scheduled_date.is_not(None),
        )
    ).all():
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
        # "Never", as a date: weeks on from there, or the same instant in
        # another zone, do not exist, and there is nothing to move.
        if when.year not in _YEARS:
            continue
        out.append(_Session(item, on_watch, composition, when, day_in(when, tz)))
    return sorted(out, key=lambda s: (s.day, s.item.created_at, str(s.item.id)))


def _taken_out(db: Session, user, sessions: list[_Session]) -> set[uuid.UUID]:
    """The skipped sessions that are no longer part of the plan. One the
    athlete skipped still is, and has their check-in. Without one the coach
    took it out, by deleting it or by its status."""
    skipped_by_athlete = set(
        db.scalars(
            select(WorkoutFeedback.workout_id).where(
                WorkoutFeedback.user_id == user.id,
                WorkoutFeedback.action == "skip",
                WorkoutFeedback.dismissed.is_(False),
            )
        )
    )
    return {
        s.item.id for s in sessions
        if s.item.status == "skipped" and not {s.item.id, s.on_watch} & skipped_by_athlete
    }


def _again_id(item_id: uuid.UUID) -> uuid.UUID:
    """The id of the session that takes a lost one's place. Made from the
    lost one's, so that a session already planned again can be told from one
    that was not, however the plan has been changed since."""
    return uuid.uuid5(item_id, "planned again")


def _goes_on(db: Session, user, plan: Plan, moves: list[dict]) -> date | None:
    """The day the plan goes on after the last time it was moved. That is
    where the move put it, unless the sessions were pulled forward since:
    then it is the first of them, or losing them again would lose them for
    good. Runs planned after the move do not count, being the easy ones that
    fill the weeks it left empty."""
    if not moves:
        return None
    last = max(moves, key=lambda r: r["resumesOn"])
    put = date.fromisoformat(last["resumesOn"])
    # Not on record for a plan moved by 0.1.54.
    if not last.get("movedAt"):
        return put
    moved_at = datetime.fromisoformat(last["movedAt"])
    decided = date.fromisoformat(last["decidedOn"])
    found = _sessions(db, user, plan)
    known = {s.item.id for s in found}
    taken_out = _taken_out(db, user, found)
    ahead = [
        s.day for s in found
        if decided <= s.day < put
        and s.item.created_at <= moved_at
        and s.item.id not in taken_out
        and _again_id(s.item.id) not in known
    ]
    return min(ahead, default=put)


def _lost_from(db: Session, user, setback: Setback, plan: Plan) -> tuple[date, date | None]:
    """The first day of the setback the plan has not been moved for yet, and
    the day the plan goes on after the last time it was. An injury that ran
    alongside an illness, or a relapse, shares its days with a setback the
    plan was already moved for, and those count once."""
    made = db.scalars(
        select(Setback.plan_return).where(
            Setback.user_id == user.id, Setback.id != setback.id, Setback.plan_return.is_not(None)
        )
    ).all()
    moves = [r for r in made if r.get("weeksMoved") and r.get("planId") == str(plan.id)]
    return (
        max([setback.start_date, *(date.fromisoformat(r["decidedOn"]) for r in moves)]),
        _goes_on(db, user, plan, moves),
    )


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
    lost_from, goes_on = _lost_from(db, user, setback, plan)
    if lost_from > setback.end_date:
        return []
    return shifts(plan.start_date, lost_from, setback.end_date, today, goes_on)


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
        suggested=suggested((setback.end_date - _lost_from(db, user, setback, plan)[0]).days + 1),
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


def _title(item: WorkoutQueue, composition: dict | None) -> str:
    """The item's title with an edit the phone has not picked up applied: it
    follows the name in the composition as long as it did before, as when
    the phone reports the edit done (routes/actions.py)."""
    named = (composition or {}).get("displayName")
    return named if isinstance(named, str) and named and item.title == (item.workout_data or {}).get("displayName") else item.title


def _copy_fuel_plan(db: Session, source: uuid.UUID, target: uuid.UUID) -> None:
    """The fuelling plan of a lost session, on the one that takes its place."""
    for entry in db.scalars(select(FuelEntry).where(FuelEntry.queue_item_id == source)).all():
        db.add(FuelEntry(
            user_id=entry.user_id,
            queue_item_id=target,
            product_id=entry.product_id,
            name=entry.name,
            kind=entry.kind,
            volume_ml=entry.volume_ml,
            carbs_g=entry.carbs_g,
            caffeine_mg=entry.caffeine_mg,
            at_distance=entry.at_distance,
            position=entry.position,
        ))


def _move_sessions(db: Session, user, plan: Plan, shift: Shift, resume: date) -> tuple[int, int]:
    """Move what is still ahead, and plan the weeks that were lost again.

    A lost session keeps its row, as skipped, and a new one takes its place
    later: the plan's history says what happened in the weeks it happened in.
    Sessions done in the week that comes again are planned again with it.
    """
    tz = athlete_zone(user)
    first = week_start(plan.start_date, shift.pivot)
    found = _sessions(db, user, plan)
    known = {s.item.id for s in found}
    taken_out = _taken_out(db, user, found)

    moved = repeated = 0
    for session in found:
        item, on_watch, composition, day = session.item, session.on_watch, session.composition, session.day
        if day < first:
            continue
        later = _later(session.when, shift.weeks, tz)
        title = _title(item, composition)

        # A run done today is behind them, like the ones before it.
        if day > resume or (day == resume and item.status != "completed"):
            if item.status in ("completed", "skipped"):
                continue
            session_as_run.keep(db, item)
            item.title = title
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

        new_id = _again_id(item.id)
        if new_id in known or item.id in taken_out:
            continue
        again = without_history(_dated(composition, later))
        db.add(WorkoutQueue(
            id=new_id,
            user_id=user.id,
            plan_id=plan.id,
            activity_type=item.activity_type,
            title=title,
            description=item.description,
            workout_data=None if again is None else {**again, "id": str(new_id)},
            scheduled_date=later,
            planned_shoe_id=item.planned_shoe_id,
            optional=item.optional,
        ))
        db.flush()
        _copy_fuel_plan(db, item.id, new_id)
        if item.status != "completed":
            item.status = "skipped"
        repeated += 1
    return moved, repeated


def _overlapped(db: Session, user, plan: Plan, today: date) -> str | None:
    """The next block this plan now runs into. It may have begun already: a
    plan that ended during the setback does not hold its successor back
    (app/plan_start.py)."""
    if plan.end_date is None:
        return None
    return db.scalars(
        select(Plan.name)
        .where(
            Plan.user_id == user.id,
            Plan.id != plan.id,
            Plan.status.in_(SCHEDULED_STATUSES),
            Plan.activity_type == plan.activity_type,
            Plan.start_date >= plan.start_date,
            Plan.start_date <= plan.end_date,
            or_(Plan.end_date.is_(None), Plan.end_date >= today),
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
        overlaps_plan=_overlapped(db, user, plan, today) if option.weeks_moved else None,
        decided_on=today,
    )
    # `movedAt` is for _goes_on and not on the wire. The database's clock, the
    # one the sessions' created_at is on.
    setback.plan_return = {
        **out.model_dump(mode="json", by_alias=True),
        "movedAt": db.scalar(select(func.now())).isoformat(),
    }
    return out
