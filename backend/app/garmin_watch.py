"""An athlete who trains with a Garmin watch, and what that changes.

The coach's tools were written for an Apple Watch: the phone app fetches the
sessions, applies the coach's edits and deletes to the watch, confirms them,
and reports what the watch holds. The app on a Garmin watch reads the coming
sessions from this server and reports nothing back (app/watch_sessions.py). For
an athlete with only that watch, three things would go wrong:

- An edit or a delete would wait for a phone that never comes. The calendar,
  the schedule check and the coach would go on reading the session as it was.
  So it is applied to the queue at once (`settle` in app/routes/actions.py).
- What is on the watch, and with it the missed sessions, is read from the
  phone's report, and would be empty for good. So the report is worked out
  from the queue (`device_report`).
- The texts of the tools speak of an Apple Watch and an iPhone. The coach is
  told in the plan context how to read them (`watch_hint`), for this athlete
  only, like the units and the strength app.

Who that is
    Somebody with a watch token and no sign, now or ever, of the phone app:
    it has reported what is shared, which it does at every start, or has
    fetched a session, or has reported a watch, or a token was used by it. One
    sign is enough to leave everything as it is, because for an Apple Watch
    "applied" has to mean that the phone did it.
"""

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import Session

from app.local_day import athlete_zone, day_in, instants_around, today_for
from app.models.api_token import ApiToken
from app.models.inventory import WorkoutInventory
from app.models.queue import WorkoutQueue
from app.models.user import User
from app.models.workout import Workout
from app.schemas.inventory import InventoryItemRead
from app.session_match import WITHIN, Done, Planned, session_of
from app.token_scope import WATCH
from app.watch_sessions import DAYS_AHEAD

# What the phone app calls itself (WorkoutAPIClient.swift in the app).
_PHONE_APP = "Loopback-iOS"
# How far back a session that was not done is still worth the coach's notice.
_REPORT_DAYS_BACK = 28


def has_watch(db: Session, user: User) -> bool:
    """Whether the athlete connected the app on a Garmin watch."""
    return bool(
        db.scalar(
            select(
                exists().where(
                    ApiToken.user_id == user.id,
                    ApiToken.scope == WATCH,
                    or_(ApiToken.expires_at.is_(None), ApiToken.expires_at >= datetime.now(timezone.utc)),
                )
            )
        )
    )


def only_garmin(db: Session, user: User) -> bool:
    """Whether that is the only watch there is: no sign of the phone app."""
    if user.data_consent_reported_at is not None or not has_watch(db, user):
        return False
    return not db.scalar(
        select(
            or_(
                exists().where(WorkoutInventory.user_id == user.id),
                exists().where(
                    WorkoutQueue.user_id == user.id,
                    or_(WorkoutQueue.fetched_at.is_not(None), WorkoutQueue.status.in_(("fetched", "synced"))),
                ),
                exists().where(ApiToken.user_id == user.id, ApiToken.last_user_agent.startswith(_PHONE_APP)),
            )
        )
    )


def device_report(db: Session, user: User) -> list[InventoryItemRead]:
    """What the phone would have reported for an athlete without one: the
    sessions of the last four weeks and those the watch app shows, and which
    of them were done. Done is a session marked so, one a workout was linked
    to, and one a workout can only have been (app/session_match.py)."""
    today, tz = today_for(user), athlete_zone(user)
    first, last = today - timedelta(days=_REPORT_DAYS_BACK), today + timedelta(days=DAYS_AHEAD)
    lo, hi = instants_around(first, last)
    items = db.scalars(
        select(WorkoutQueue)
        .where(
            WorkoutQueue.user_id == user.id,
            WorkoutQueue.status != "skipped",
            WorkoutQueue.scheduled_date.between(lo, hi),
        )
        .order_by(WorkoutQueue.scheduled_date, WorkoutQueue.id)
    ).all()
    planned = [Planned(i.id, i.activity_type, i.scheduled_date) for i in items]
    done: set[uuid.UUID | None] = {i.id for i in items if i.status == "completed"}
    for linked, by_hand, activity, start in db.execute(
        select(Workout.plan_workout_id, Workout.plan_link_manual, Workout.activity_type, Workout.start_date).where(
            Workout.user_id == user.id, Workout.start_date.between(lo - WITHIN, hi + WITHIN)
        )
    ):
        # A link the athlete made or took off by hand is the last word.
        done.add(linked if linked or by_hand else session_of(Done(activity, start), planned))
    # When the watch last asked, which is as new as this can be.
    seen = db.scalar(
        select(func.max(func.coalesce(ApiToken.last_used_at, ApiToken.created_at))).where(
            ApiToken.user_id == user.id, ApiToken.scope == WATCH
        )
    )
    out = []
    for item in items:
        if not first <= day_in(item.scheduled_date, tz) <= last:
            continue
        at = item.scheduled_date.astimezone(tz)
        named = (item.workout_data or {}).get("displayName")
        out.append(
            InventoryItemRead(
                id=item.id,
                display_name=named if isinstance(named, str) and named.strip() else item.title,
                year=at.year,
                month=at.month,
                day=at.day,
                hour=at.hour,
                minute=at.minute,
                complete=item.id in done,
                synced_at=seen or datetime.now(timezone.utc),
            )
        )
    return out


_SHOWS = (
    "The Loopback app on that watch (beta) lists the sessions from yesterday to a week ahead, "
    "ten at most, and the athlete opens one there to download it. A session they already "
    "downloaded stays on the watch as it was until they download it again, so say so when you change or "
    "remove one for today or tomorrow. A pool swim cannot be sent to it."
)

_ONLY_GARMIN = (
    "This athlete trains with a Garmin watch and has no Loopback app on an iPhone. Where a tool "
    "speaks of the Apple Watch or the iPhone app, this watch is meant, and nothing waits for a "
    f"phone. {_SHOWS} A session stays 'pending' in the queue until it is done or "
    "skipped, which is not a fault. Edits and deletes are made at once (`applied` in the "
    "answer). get_device_workouts and get_missed_workouts are worked out from the queue and the "
    "workouts Loopback has: a workout that has not been brought in from Garmin yet looks "
    "missed, so ask before you treat it as one. There is no comparison of a run with its "
    "session and there are no check-ins on missed runs, because the iPhone app makes those."
)

_ALSO_GARMIN = (
    "This athlete has the Loopback app on a Garmin watch as well as the one on an iPhone. "
    f"{_SHOWS} It shows your edits and deletes right away; the iPhone app applies them to an "
    "Apple Watch at its next sync."
)


def watch_hint(db: Session, user: User) -> tuple[str | None, str]:
    """("garmin", what the coach should know), or nothing for an athlete who
    did not connect a Garmin watch, whom every text already describes."""
    if not has_watch(db, user):
        return None, ""
    return "garmin", _ONLY_GARMIN if only_garmin(db, user) else _ALSO_GARMIN
