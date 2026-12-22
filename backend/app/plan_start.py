"""Starting a block on its start date.

A coach builds the next block before the current one ends, as "upcoming": it
must not count as the plan the athlete is on while the current one runs
(app/models/plan.py). Nothing used to turn it into the active plan when its
day came. That took an explicit update, which only the coach could make, and
nothing asked anyone to make it. The block then sat "upcoming" while it was
being run: the phone app had no active plan to match finished runs against,
its closing screen for the previous block called the next one "Already
underway", and the dashboard listed it under Past.

The rule: an upcoming plan whose start date has come, and whose end date has
not passed, becomes active, unless another plan of the same activity is
active and still running (no end date, or one not yet passed). A plan whose
window has passed without being wrapped up does not hold the next block
back: that is the "finishable" plan the app and the dashboard offer a wrap-up
for, and both already expect its successor to be active beside it. Of two
due blocks of one activity only the one that starts first starts. "Today" is
the athlete's (app/local_day.py).

It runs after every write to a plan, so completing a block answers with the
next one already running, and once an hour for every athlete, so a block
starts on its day without anyone touching a plan. Never on a read: a GET that
writes would let a read-only account write (app/read_only.py).

To hold a block back, the coach moves its start date: setting it to
"upcoming" again while its date has come starts it again.
"""

import asyncio
import logging
import uuid
from datetime import date, timedelta

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.local_day import now, today_for
from app.models.plan import Plan
from app.models.user import User

logger = logging.getLogger(__name__)

# How often the pass runs, and how long after the server starts it runs first.
EVERY = 3600
FIRST_AFTER = 60


def _still_running(today: date):
    return or_(Plan.end_date.is_(None), Plan.end_date >= today)


def start_due_plans(db: Session, user_id: uuid.UUID, today: date) -> list[Plan]:
    """Make this athlete's due upcoming blocks active, and return them.

    Committing is the caller's.
    """
    due = db.scalars(
        select(Plan)
        .where(
            Plan.user_id == user_id,
            Plan.status == "upcoming",
            Plan.start_date <= today,
            _still_running(today),
        )
        .order_by(Plan.start_date, Plan.created_at)
        # A plan another request is changing right now is left alone: that
        # request comes here itself after changing a date or a status, and the
        # next pass takes the rest. Without this the hourly pass could make a
        # block active that was being dropped. Skipped and not waited for, so
        # two requests can't end up waiting for each other's plans.
        .with_for_update(skip_locked=True)
    ).all()
    if not due:
        return []

    busy = set(
        db.scalars(
            select(Plan.activity_type).where(
                Plan.user_id == user_id,
                Plan.status == "active",
                _still_running(today),
            )
        ).all()
    )
    started = []
    for plan in due:
        if plan.activity_type in busy:
            continue
        plan.status = "active"
        busy.add(plan.activity_type)
        started.append(plan)
    return started


def start_due_plans_for_everyone(session_factory=SessionLocal) -> int:
    """The hourly pass: every athlete's due blocks, each on their own day.

    Returns how many plans it started.
    """
    # No zone is more than 14 hours ahead of UTC, so a block that starts
    # after tomorrow in UTC is not due anywhere yet.
    horizon = now().date() + timedelta(days=1)
    started = 0
    with session_factory() as db:
        user_ids = db.scalars(
            select(Plan.user_id)
            .where(Plan.status == "upcoming", Plan.start_date <= horizon)
            .distinct()
        ).all()
        for user_id in user_ids:
            user = db.get(User, user_id)
            if user is None:
                continue
            for plan in start_due_plans(db, user_id, today_for(user)):
                logger.info("plan %s started on its start date", plan.id)
                started += 1
            db.commit()
    return started


async def start_plans_hourly() -> None:
    """The hourly pass as a loop; started as a lifespan task."""
    await asyncio.sleep(FIRST_AFTER)
    while True:
        try:
            await asyncio.to_thread(start_due_plans_for_everyone)
        except Exception:
            logger.exception("starting due plans failed")
        await asyncio.sleep(EVERY)
