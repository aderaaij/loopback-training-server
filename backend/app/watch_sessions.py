"""The planned sessions as the app on a Garmin watch is shown them.

An Apple Watch gets its sessions from the phone app, which takes them from the
queue, applies the coach's edits and deletes to them, and tells the server
when it did. A Garmin watch asks the server itself, a few reads and nothing
else. So what the phone would have done is worked out here, on each request:

- A waiting edit or delete (`workout_action`) is applied as the phone applies
  them, in the order they were made: an edit replaces the session and its
  date, a delete takes it off, and the last one counts. Nothing is stored and
  the action stays: the phone, if there is one, still has to pick it up.
- An action for a workout that is not in the queue is left out. There is no
  session to hang it on.
- Sessions of yesterday up to a week ahead, by the athlete's own days: today's
  first, then the coming ones, then yesterday's, for whoever is a day late.
"""

import uuid
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.fit_workout import clipped
from app.local_day import athlete_zone, day_in, instants_around, today_for
from app.models.action import WorkoutAction
from app.models.queue import WorkoutQueue
from app.models.user import User
from app.routes.queue import _scheduled_date_from_data, queue_item_for_session_id
from app.step_results import METERS_PER_MILE, _blocks, _goal, planned_steps

DAYS_BACK = 1
DAYS_AHEAD = 7
# The watch app reads the list into very little memory: with these two it
# stays under 4 kB whatever the sessions are called.
MOST = 10
NAME_BYTES = 80

# What is no longer to be done.
_OVER = ("completed", "skipped")
# To tell which of two parts of a session is the bigger, a distance is given
# the time it takes at an easy pace.
_METERS_PER_SECOND = 3.0


@dataclass(frozen=True)
class WatchSession:
    id: uuid.UUID
    name: str
    composition: dict
    when: datetime | None
    created: datetime


def _from_queue(item: WorkoutQueue) -> WatchSession:
    composition = item.workout_data or {}
    named = composition.get("displayName")
    return WatchSession(
        id=item.id,
        name=named if isinstance(named, str) and named.strip() else item.title,
        composition={"activityType": item.activity_type, **composition},
        when=item.scheduled_date,
        created=item.created_at,
    )


def _edited(session: WatchSession, action: WorkoutAction) -> WatchSession:
    composition = action.composition or {}
    named = composition.get("displayName")
    return replace(
        session,
        name=named if isinstance(named, str) and named.strip() else session.name,
        composition={"activityType": session.composition["activityType"], **composition},
        when=_scheduled_date_from_data(composition) or session.when,
    )


def _changes(db: Session, user: User) -> dict[uuid.UUID, list[WorkoutAction]]:
    """The waiting actions per session, by the queue item's own id, which is
    not always the one an action carries (app/routes/actions.py)."""
    out: dict[uuid.UUID, list[WorkoutAction]] = {}
    for action in db.scalars(
        select(WorkoutAction)
        .where(WorkoutAction.user_id == user.id)
        .order_by(WorkoutAction.created_at, WorkoutAction.id)
    ):
        item = queue_item_for_session_id(db, user.id, action.workout_id)
        if item is not None:
            out.setdefault(item.id, []).append(action)
    return out


def _as_on_the_phone(item: WorkoutQueue, actions: list[WorkoutAction]) -> WatchSession | None:
    """The session after its waiting actions, or None when it is off."""
    session, there = _from_queue(item), True
    for action in actions:
        there = action.action != "delete"
        if there and action.composition is not None:
            session = _edited(session, action)
    return session if there else None


def session_for_watch(db: Session, user: User, session_id: uuid.UUID) -> WatchSession | None:
    """One session that is still to be done, whatever its day."""
    item = db.get(WorkoutQueue, session_id)
    if item is None or item.user_id != user.id or item.status in _OVER:
        return None
    return _as_on_the_phone(item, _changes(db, user).get(item.id, []))


def sessions_for_watch(db: Session, user: User) -> list[tuple[date, WatchSession]]:
    """The sessions to show, with their day, in the order to show them."""
    today, tz = today_for(user), athlete_zone(user)
    first, last = today - timedelta(days=DAYS_BACK), today + timedelta(days=DAYS_AHEAD)
    lo, hi = instants_around(first, last)
    changes = _changes(db, user)
    items = db.scalars(
        select(WorkoutQueue).where(
            WorkoutQueue.user_id == user.id,
            WorkoutQueue.status.not_in(_OVER),
            # An edit can have moved a session into these days.
            or_(
                WorkoutQueue.scheduled_date.between(lo, hi),
                WorkoutQueue.id.in_(changes),
            ),
        )
    )
    found = []
    for item in items:
        session = _as_on_the_phone(item, changes.get(item.id, []))
        if session is None or session.when is None:
            continue
        day = day_in(session.when, tz)
        if first <= day <= last:
            found.append((day, session))
    found.sort(key=lambda f: (0 if f[0] == today else 1 if f[0] > today else 2, f[1].when, f[1].created, f[1].id))
    return found[:MOST]


# ── the line under the name ──


def short_name(session: WatchSession) -> str:
    return clipped(session.name, NAME_BYTES) or "Workout"


def _length(meters: float, miles: bool) -> str:
    """Whole hundreds of meters under a kilometer are how a rep is talked
    about, in miles as well."""
    if meters < 1000:
        return f"{round(meters)} m"
    if miles:
        return f"{round(meters / METERS_PER_MILE, 1):g} mi"
    return f"{round(meters / 1000, 1):g} km"


def _time(seconds: float) -> str:
    seconds = round(seconds)
    if seconds < 120 and seconds % 60:
        return f"{seconds} s"
    return f"{seconds // 60} min" if seconds % 60 == 0 else f"{seconds // 60}:{seconds % 60:02d} min"


def _said(goals: list[tuple[str, float | None]], miles: bool) -> str:
    """What these goals come to together: "8 km", "45 min", "5 km + 20 min"."""
    totals: dict[str, float] = {}
    for kind, value in goals:
        if value is not None:
            totals[kind] = totals.get(kind, 0.0) + value
    parts = []
    if "distance" in totals:
        parts.append(_length(totals["distance"], miles))
    if "time" in totals:
        parts.append(_time(totals["time"]))
    if "energy" in totals:
        parts.append(f"{round(totals['energy'])} kcal")
    return " + ".join(parts)


def _seconds(goals: list[tuple[str, float | None]]) -> float:
    return sum((v or 0) / (_METERS_PER_SECOND if kind == "distance" else 1) for kind, v in goals if kind != "energy")


def _work(steps: list[dict]) -> list[tuple[str, float | None]]:
    return [_goal(s) for s in steps if s.get("purpose") not in ("recovery", "rest")]


def detail(composition: dict, *, miles: bool = False) -> str:
    """One short line on what the session is: its reps when they are the most
    of it ("6 x 400 m"), otherwise all of it together ("8 km"). A few strides
    after an easy run do not make it an interval session."""
    blocks = _blocks(composition) or []
    repeated = [(n, _work(steps)) for n, steps in blocks if n > 1]
    if repeated:
        times, reps = max(repeated, key=lambda b: b[0] * _seconds(b[1]))
        straight = sum(_seconds(_work(steps)) for n, steps in blocks if n == 1)
        said = _said(reps, miles)
        if said and times * _seconds(reps) >= straight:
            return f"{times} x {said}"
    return _said([(s.goal_type, s.goal_value) for s in planned_steps(composition)], miles) or "open"
