from datetime import date, datetime, time, timedelta, timezone as dt_timezone

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app import local_day, sleep_timing
from app.auth import CurrentUser
from app.daily_writes import one_at_a_time
from app.data_consent import RECOVERY, CurrentConsent
from app.database import DbSession
from app.local_day import has_room
from app.models.sleep_sample import SleepSample
from app.schemas.sleep import (
    SleepRederiveRequest,
    SleepRederiveResponse,
    SleepSampleIn,
    SleepSampleRead,
    SleepSamplesBulkCreate,
    SleepSamplesBulkResponse,
    parse_timezone,
)
from app.schemas.sleep_timing import SleepNightsRead
from app.sleep_merge import Sample, night_window, nights_touched
from app.sleep_service import rederive_sleep, remove_samples

router = APIRouter()

DEFAULT_NIGHTS = 28
# Sleep that ended this shortly before it was sent was slept where the phone
# is now. Older sleep may not have been: a new phone sends years of it, from
# wherever it is set up.
SLEPT_HERE = timedelta(days=2)
# What a journey takes on top of an hour for each hour of time difference.
TRAVEL = timedelta(hours=2)
MAX_NIGHTS = 371  # a year, and the week it started in


@router.post("/samples", response_model=SleepSamplesBulkResponse)
def upload_samples(payload: SleepSamplesBulkCreate, db: DbSession, user: CurrentUser):
    """Store raw samples, remove the ones deleted in Apple Health, and work out
    the nights either of them touches.

    A sample missing from `samples` means nothing. Only one named in
    `deleted` is removed, and one that is in both lists stays."""
    tz = parse_timezone(payload.timezone)
    one_at_a_time(db, user.id)

    since = _slept_here_since(db, user, payload.timezone, tz)
    rows = [
        {
            "user_id": user.id,
            "start_at": s.start,
            "end_at": s.end,
            "stage": s.stage,
            "source": s.source,
            "time_zone": payload.timezone if s.end >= since else None,
        }
        for s in payload.samples
    ]
    # Chunked so a large backfill stays under Postgres's 65535-parameter cap.
    stored = 0
    for i in range(0, len(rows), 5000):
        stored += len(
            db.execute(
                insert(SleepSample)
                .values(rows[i : i + 5000])
                .on_conflict_do_nothing(constraint="uq_sleep_samples_identity")
                .returning(SleepSample.id)
            ).all()
        )

    sent = _as_samples(payload.samples)
    deleted = _as_samples(payload.deleted or [])
    removed = remove_samples(db, user.id, list(set(deleted) - set(sent)))

    days = nights_touched(sent + deleted, tz)
    days_updated = rederive_sleep(db, user.id, days, tz, removed)
    db.commit()

    return SleepSamplesBulkResponse(
        received=len(payload.samples), stored=stored, deleted=len(removed), days_updated=days_updated
    )


def _slept_here_since(db, user, name: str, tz) -> datetime:
    """Sleep that ended after this moment was slept in the zone the phone is
    in now. When that is another zone than the last one known, the phone has
    travelled, and only sleep too recent for the journey counts: a night at
    home uploaded after landing is not one of the place landed in."""
    now = local_day.now()
    last = db.scalar(
        select(SleepSample.time_zone)
        .where(SleepSample.user_id == user.id, SleepSample.time_zone.is_not(None))
        .order_by(SleepSample.end_at.desc())
        .limit(1)
    )
    before = local_day.zone(last or user.timezone)
    if before is None or before == tz:
        return now - SLEPT_HERE
    apart = abs(now.astimezone(tz).utcoffset() - now.astimezone(before).utcoffset())
    return now - (min(apart + TRAVEL, SLEPT_HERE) if apart else SLEPT_HERE)


def _as_samples(samples: list[SleepSampleIn]) -> list[Sample]:
    return [Sample(start=s.start, end=s.end, stage=s.stage, source=s.source) for s in samples]


@router.get("/samples", response_model=list[SleepSampleRead])
def list_samples(
    db: DbSession,
    user: CurrentUser,
    consent: CurrentConsent,
    start_date: date = Query(...),
    end_date: date | None = None,
):
    """Raw samples whose span overlaps [start_date, end_date] (UTC days).

    Diagnostic view — this is how overlapping/duplicate sources get attributed.
    """
    # No MCP tool exposes this today; the gate is here so that adding one can't
    # route around consent by accident.
    consent.require(RECOVERY)
    win_start = datetime.combine(start_date, time.min, tzinfo=dt_timezone.utc)
    q = select(SleepSample).where(SleepSample.user_id == user.id, SleepSample.end_at > win_start)
    if end_date:
        if not has_room(end_date):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="end_date is out of range")
        win_end = datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=dt_timezone.utc)
        q = q.where(SleepSample.start_at < win_end)
    return db.scalars(q.order_by(SleepSample.start_at, SleepSample.source)).all()


@router.get("/nights", response_model=SleepNightsRead)
def list_nights(
    db: DbSession,
    user: CurrentUser,
    consent: CurrentConsent,
    start_date: date | None = Query(default=None, description="First night, by the day it ended (default: 28 nights)."),
    end_date: date | None = Query(default=None, description="Last night (default: today, and never later)."),
    timezone_name: str | None = Query(
        default=None,
        alias="timezone",
        description="IANA zone for nights of which it is not known where they were slept "
        "(default: the athlete's zone, or UTC when none is set).",
    ),
):
    """When the athlete slept: each night's start and end, time awake and
    awakenings, and the usual clock times over those nights.

    Worked out from the raw samples on each call, with the rule for
    overlapping sources the daily totals use; app/sleep_timing.py has the
    rest. A night without samples is absent, which includes every night of an
    app build that only sent daily totals.
    """
    consent.require(RECOVERY)
    tz = local_day.zone(timezone_name) if timezone_name else local_day.athlete_zone(user)
    if tz is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=f"unknown IANA timezone: {timezone_name!r}"
        )
    now = local_day.now()
    today = now.astimezone(tz).date()
    end = min(end_date or today, today)
    try:
        start = start_date or end - timedelta(days=DEFAULT_NIGHTS - 1)
        # Two nights more on each side, so a sleep across the edge is read
        # whole and lands on the day it ended, wherever that was.
        win_start = night_window(start - timedelta(days=2), tz)[0].astimezone(dt_timezone.utc)
        win_end = night_window(end + timedelta(days=2), tz)[1].astimezone(dt_timezone.utc)
    except OverflowError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="start_date or end_date is too far back"
        ) from exc
    if start > end:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="start_date must not be after end_date or today"
        )
    if (end - start).days >= MAX_NIGHTS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=f"The window may span at most {MAX_NIGHTS} nights"
        )

    rows = db.execute(
        select(
            SleepSample.start_at, SleepSample.end_at, SleepSample.stage, SleepSample.source, SleepSample.time_zone
        ).where(
            SleepSample.user_id == user.id, SleepSample.end_at > win_start, SleepSample.start_at < win_end
        )
    )
    nights = sleep_timing.nights([Sample(*r) for r in rows], start, end, tz, now)
    return {
        "timezone": timezone_name or user.timezone or "UTC",
        "timezone_is_athletes": bool(user.timezone) and timezone_name in (None, "", user.timezone),
        "start_date": start,
        # East of home the athlete can have woken up on what is still tomorrow there.
        "end_date": max(end, nights[0]["date"]) if nights else end,
        "typical": sleep_timing.typical(nights),
        "nights": nights,
    }


@router.post("/rederive", response_model=SleepRederiveResponse)
def rederive(payload: SleepRederiveRequest, db: DbSession, user: CurrentUser):
    """Recompute daily rollups from stored samples — lets merge-logic changes
    be applied to history without any client involvement."""
    tz = parse_timezone(payload.timezone)
    one_at_a_time(db, user.id)
    days = {
        payload.start_date + timedelta(days=i)
        for i in range((payload.end_date - payload.start_date).days + 1)
    }
    days_updated = rederive_sleep(db, user.id, days, tz)
    db.commit()
    return SleepRederiveResponse(days_updated=days_updated)
