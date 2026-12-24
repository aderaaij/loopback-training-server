"""An athlete's workouts, and if they want it their health data, from Garmin
Connect, without anyone lifting a finger.

A loop in this process looks for links whose time has come (`next_sync_at`).
For each it asks Garmin for the activities since the last look, fetches the
recording of the ones not seen before, and stores them the way an imported
file is stored (app/import_store.py), so a run that also came from the phone is
one workout and not two.

**Which ones are looked at.** Garmin lists activities by the day they were
done, and a watch may hand one in days later. So each look goes back a week
(`OVERLAP`) and `garmin_activity` remembers what was seen. That is also why a
workout the athlete deleted here stays deleted.

**A long history** is fetched `AT_ONCE` at a time, oldest first, and
`read_from` moves along. A restart goes on where it was. How many requests
Garmin allows is not published; it says so with a 429, and then we wait.

**Without a recording.** An activity typed in by hand has no file, and an old
one can be in a format that is not read here. It becomes a workout from
Garmin's summary, without splits or a route.

**Health data** (app/garmin_health.py) is read after the workouts, every
`BETWEEN_HEALTH`: the last week each time, because a day is not complete until
the watch has synced and nothing says when it has. The past follows
`HEALTH_AT_ONCE` days at a time, back to `health_from`.

**When it goes wrong.** No answer or a busy one is tried again, later each time
(`PAUSES`). A refused key stops the sync until the athlete enters another,
because asking again would be refused again. One activity that cannot be
stored is noted and passed over.

**Two loops at once.** The server runs one worker process, but a second must
not do everything twice: a pass takes a link by moving `next_sync_at` past the
time a pass can take, and commits that first. No connection to the database is
held while Garmin is being waited for.
"""

import asyncio
import logging
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.database import SessionLocal
from app.garmin_client import KEY_REFUSED, UNEXPECTED, Garmin, GarminError
from app.garmin_health import sync_health
from app.import_store import store_recording
from app.local_day import now, today_for
from app.models.garmin import GarminActivity, GarminLink
from app.models.user import User
from app.recording import Recording, UnreadableFile, checked, number
from app.workout_files import read_file

logger = logging.getLogger(__name__)

EVERY_S = 30
FIRST_AFTER_S = 45
BETWEEN_SYNCS = timedelta(minutes=20)
PAUSES = tuple(timedelta(minutes=m) for m in (5, 15, 60, 180, 360))
_LEASE = timedelta(minutes=15)
OVERLAP = timedelta(days=7)
BETWEEN_HEALTH = timedelta(hours=2)
HEALTH_AT_ONCE = 60
AT_ONCE = 25
_PAGE = 50
# Long before this a link would be reading the same page over and over.
_MOST_PAGES = 200
_BETWEEN_FILES_S = 0.5
# Garmin's name for it in `Recording.kind`, and with that in the source.
KIND = "garmin"

FAILED = "failed"

# Garmin's kinds of activity (`typeKey`), by the word they end in or are.
_KINDS = {
    "running": "running",
    "run": "running",
    "cycling": "cycling",
    "biking": "cycling",
    "ride": "cycling",
    "walking": "walking",
    "hiking": "hiking",
    "swimming": "swimming",
    "rowing": "rowing",
    "elliptical": "elliptical",
    "yoga": "yoga",
    "pilates": "pilates",
    "hiit": "hiit",
    "strength_training": "traditionalStrength",
    "stair_climbing": "stairClimbing",
    "indoor_cardio": "mixedCardio",
    "cardio": "mixedCardio",
    "climbing": "climbing",
    "bouldering": "climbing",
    "jump_rope": "jumpRope",
    "resort_skiing": "downhillSkiing",
    "resort_skiing_snowboarding_ws": "downhillSkiing",
    "backcountry_skiing": "downhillSkiing",
    "cross_country_skiing_ws": "crossCountrySkiing",
    "skate_skiing_ws": "crossCountrySkiing",
    "snowboarding": "snowboarding",
    "surfing": "surfing",
    "tennis": "tennis",
    "table_tennis": "tableTennis",
    "badminton": "badminton",
    "soccer": "soccer",
    "basketball": "basketball",
    "volleyball": "volleyball",
    "golf": "golf",
    "boxing": "boxing",
    "mixed_martial_arts": "martialArts",
}


def kind_of(activity: dict) -> str:
    said = activity.get("activityType")
    key = said.get("typeKey") if isinstance(said, dict) else said
    if not isinstance(key, str):
        return "other"
    words = key.lower().split("_")
    # The longest ending first: "table_tennis" before "tennis".
    for i in range(len(words)):
        found = _KINDS.get("_".join(words[i:]))
        if found:
            return found
    return "other"


def _start_of(activity: dict) -> datetime | None:
    said = activity.get("startTimeGMT")
    if not isinstance(said, str):
        return None
    try:
        at = datetime.fromisoformat(said)
    except ValueError:
        return None
    return at.astimezone(timezone.utc) if at.tzinfo else at.replace(tzinfo=timezone.utc)


def from_summary(activity: dict) -> Recording:
    """A workout from what Garmin's list says about it."""
    start = _start_of(activity)
    lasted = number(activity.get("duration"), 1, 30 * 86400)
    if start is None or lasted is None:
        raise UnreadableFile("Garmin does not say when this activity was.")
    elapsed = max(lasted, number(activity.get("elapsedDuration"), 1, 30 * 86400) or 0)
    device = activity.get("manufacturer")
    return checked(
        Recording(
            kind=KIND,
            activity=kind_of(activity),
            start=start,
            end=start + timedelta(seconds=elapsed),
            duration=lasted,
            distance=number(activity.get("distance"), 0.1, 5_000_000),
            energy=number(activity.get("calories"), 0.1, 100_000),
            ascent=number(activity.get("elevationGain"), 0, 100_000),
            recorded_by=device if isinstance(device, str) else None,
            key=f"garmin/{activity['activityId']}",
        )
    )


def _recordings(garmin: Garmin, activity: dict) -> list[Recording]:
    try:
        found = read_file(garmin.file(activity["activityId"]))
    except GarminError as error:
        if error.for_everything:
            raise
        found = []
    except UnreadableFile:
        found = []
    for recording in found:
        recording.kind = KIND
    return found or [from_summary(activity)]


@dataclass
class _Work:
    """A link as it was when it was taken. No row of it is held meanwhile."""

    user_id: uuid.UUID
    key: str
    token: str | None
    expires_at: datetime | None
    read_from: date
    health: bool
    health_from: date | None
    health_reached: date | None
    health_synced_at: datetime | None


def _take(session_factory, user_id: uuid.UUID | None = None) -> _Work | None:
    with session_factory() as db:
        query = (
            select(GarminLink)
            .join(User, User.id == GarminLink.user_id)
            .where(GarminLink.next_sync_at <= now(), User.is_active, User.read_only.is_(False))
            .order_by(GarminLink.next_sync_at)
            .limit(1)
            .with_for_update(of=GarminLink, skip_locked=True)
        )
        if user_id is not None:
            query = query.where(GarminLink.user_id == user_id)
        link = db.scalar(query)
        if link is None:
            return None
        link.next_sync_at = now() + _LEASE
        work = _Work(
            link.user_id,
            link.api_key,
            link.access_token,
            link.access_expires_at,
            link.read_from,
            link.health,
            link.health_from,
            link.health_reached,
            link.health_synced_at,
        )
        db.commit()
        return work


def _write_back(session_factory, work: _Work, **values) -> None:
    """Unless the athlete entered another key meanwhile, or took it away."""
    with session_factory() as db:
        db.execute(
            update(GarminLink)
            .where(GarminLink.user_id == work.user_id, GarminLink.api_key == work.key)
            .values(**values)
        )
        db.commit()


def _still_linked(session_factory, work: _Work) -> bool:
    with session_factory() as db:
        return (
            db.scalar(
                select(GarminLink.user_id).where(
                    GarminLink.user_id == work.user_id, GarminLink.api_key == work.key
                )
            )
            is not None
        )


def _store(session_factory, work: _Work, activity: dict, recordings: list[Recording]) -> None:
    activity_id = activity["activityId"]
    outcomes = []
    with session_factory() as db:
        user = db.get(User, work.user_id)
        if user is None:
            return
        for recording in recordings:
            try:
                outcomes.append(store_recording(db, user, recording, kind_of(activity)).outcome)
            except Exception as error:
                # Of the kind only: the text of a database error can hold the workout.
                logger.warning("a Garmin activity could not be stored: %s", type(error).__name__)
                db.rollback()
                outcomes.append(FAILED)
        outcome = next((o for o in ("added", "filled_in", "already_there") if o in outcomes), FAILED)
        db.execute(
            pg_insert(GarminActivity)
            .values(user_id=work.user_id, activity_id=activity_id, outcome=outcome)
            .on_conflict_do_nothing()
        )
        db.commit()


def _new_ones(session_factory, work: _Work, page: list) -> list[dict]:
    listed = [a for a in page if isinstance(a, dict) and type(a.get("activityId")) is int]
    with session_factory() as db:
        seen = set(
            db.scalars(
                select(GarminActivity.activity_id).where(
                    GarminActivity.user_id == work.user_id,
                    GarminActivity.activity_id.in_([a["activityId"] for a in listed]),
                )
            )
        )
    return [a for a in listed if a["activityId"] not in seen]


def read_workouts(session_factory, work: _Work, garmin: Garmin, today: date, stopped: Callable[[], bool]) -> bool:
    """Whether everything there is has been looked at."""
    taken = 0
    for n in range(_MOST_PAGES):
        page = garmin.get(
            "/activitylist-service/activities/search/activities",
            {
                "startDate": work.read_from.isoformat(),
                "sortBy": "startLocal",
                "sortOrder": "asc",
                "start": n * _PAGE,
                "limit": _PAGE,
            },
        )
        if page is None:
            page = []
        if not isinstance(page, list):
            raise GarminError(UNEXPECTED, 200)
        for activity in _new_ones(session_factory, work, page):
            if taken >= AT_ONCE or stopped():
                return False
            taken += 1
            try:
                recordings = _recordings(garmin, activity)
            except UnreadableFile:
                recordings = []
            # The athlete may have taken the key away while Garmin was answering.
            if not _still_linked(session_factory, work):
                return True
            _store(session_factory, work, activity, recordings)
            start = _start_of(activity)
            if start is not None:
                # A day back: the list goes by the athlete's day, this is UTC's.
                reached = min(start.date(), today) - OVERLAP
                if reached > work.read_from:
                    _write_back(session_factory, work, read_from=reached)
            time.sleep(_BETWEEN_FILES_S)
        if len(page) < _PAGE:
            break
    _write_back(session_factory, work, read_from=max(work.read_from, today - OVERLAP))
    return True


def read_health(session_factory, work: _Work, garmin: Garmin, today: date) -> bool:
    """Whether everything that was asked for is in."""
    if not work.health or work.health_from is None:
        return True

    def days(first: date, last: date) -> None:
        with session_factory() as db:
            user = db.get(User, work.user_id)
            if user is not None:
                result = sync_health(db, user, garmin.get, first, last)
                if result.failed:
                    logger.warning("Garmin did not give some health data: %s", ", ".join(result.failed))

    recent = max(work.health_from, today - OVERLAP)
    if work.health_reached is None or work.health_synced_at is None or now() - work.health_synced_at >= BETWEEN_HEALTH:
        # From where it was left, after a server that was off for a while.
        if work.health_synced_at is not None:
            recent = max(work.health_from, min(recent, work.health_synced_at.date() - OVERLAP))
        days(recent, today)
        work.health_reached = min(work.health_reached or recent, recent)
        _write_back(session_factory, work, health_reached=work.health_reached, health_synced_at=now())
    if work.health_reached > work.health_from:
        last = work.health_reached - timedelta(days=1)
        first = max(work.health_from, last - timedelta(days=HEALTH_AT_ONCE - 1))
        days(first, last)
        work.health_reached = first
        _write_back(session_factory, work, health_reached=first)
    return work.health_reached <= work.health_from


def sync_due(
    session_factory=SessionLocal,
    connect: Callable[..., Garmin] = Garmin,
    stop: threading.Event | None = None,
) -> int:
    """One pass over the links whose time has come. Returns how many."""
    stopped = stop.is_set if stop is not None else lambda: False
    done = 0
    while not stopped() and (work := _take(session_factory)) is not None:
        done += 1
        _sync(session_factory, connect, work, stopped)
    return done


def _sync(session_factory, connect, work: _Work, stopped: Callable[[], bool]) -> None:
    with session_factory() as db:
        user = db.get(User, work.user_id)
        if user is None:
            return
        today = today_for(user)
    try:
        with connect(work.key, work.token, work.expires_at) as garmin:
            try:
                finished = read_workouts(session_factory, work, garmin, today, stopped)
                if not stopped():
                    finished = read_health(session_factory, work, garmin, today) and finished
            finally:
                if garmin.token != work.token:
                    _write_back(
                        session_factory, work, access_token=garmin.token, access_expires_at=garmin.expires_at
                    )
    except GarminError as error:
        _failed(session_factory, work, error.reason, error.retry_after)
    except Exception as error:
        # Not the text: it may quote what was being stored.
        logger.error("a Garmin sync failed: %s", type(error).__name__, exc_info=logger.isEnabledFor(logging.DEBUG))
        _failed(session_factory, work, UNEXPECTED, None)
    else:
        _write_back(
            session_factory,
            work,
            next_sync_at=now() + (BETWEEN_SYNCS if finished else timedelta(seconds=EVERY_S)),
            last_synced_at=now(),
            problem=None,
            failures=0,
        )


def _failed(session_factory, work: _Work, reason: str, retry_after: float | None) -> None:
    if reason == KEY_REFUSED:
        logger.warning("Garmin refused the key of account %s: its sync has stopped", work.user_id)
        _write_back(
            session_factory,
            work,
            next_sync_at=None,
            problem=reason,
            access_token=None,
            access_expires_at=None,
        )
        return
    with session_factory() as db:
        failures = db.scalar(select(GarminLink.failures).where(GarminLink.user_id == work.user_id)) or 0
    pause = PAUSES[min(failures, len(PAUSES) - 1)]
    if retry_after:
        pause = max(pause, timedelta(seconds=min(retry_after, 86400)))
    _write_back(session_factory, work, next_sync_at=now() + pause, problem=reason, failures=failures + 1)


async def sync_garmin_continually() -> None:
    """The pass as a loop; started as a lifespan task."""
    # Cancelling this does not stop the thread, and the server's end waits for it.
    stop = threading.Event()
    try:
        await asyncio.sleep(FIRST_AFTER_S)
        while True:
            try:
                await asyncio.to_thread(sync_due, stop=stop)
            except Exception as error:
                logger.error("the Garmin sync failed: %s", type(error).__name__)
            await asyncio.sleep(EVERY_S)
    finally:
        stop.set()
