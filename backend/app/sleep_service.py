"""DB assembly around app/sleep_merge.py: load a user's raw sleep samples and
(re)derive the daily rollups in daily_health_metrics.

The rollup write is change-detected: re-deriving over unchanged samples is a
true no-op (no UPDATE, no updated_at bump) so the derivation can be re-run
freely after merge-logic changes.
"""

import uuid
from collections.abc import Iterable
from datetime import date, tzinfo

from sqlalchemy import DateTime, String, column, delete, func, null, select, update, values
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models.health_metrics import DailyHealthMetrics
from app.models.sleep_sample import SleepSample
from app.sleep_merge import SLEEP, Sample, derive_night, night_window, nights_touched


def user_has_sleep_samples(db: Session, user_id: uuid.UUID) -> bool:
    """Whether the athlete's nights are worked out here. When the last sample
    is deleted the answer is no again, and daily totals from an old app build
    count as they did before the first one: there is nothing left that they
    could spoil."""
    return db.scalar(select(SleepSample.id).where(SleepSample.user_id == user_id).limit(1)) is not None


def _load_samples(db: Session, user_id: uuid.UUID, first: date, last: date, tz: tzinfo) -> list[Sample]:
    start, end = night_window(first, tz)[0], night_window(last, tz)[1]
    rows = db.scalars(
        select(SleepSample).where(
            SleepSample.user_id == user_id,
            SleepSample.end_at > start,
            SleepSample.start_at < end,
        )
    ).all()
    return [Sample(start=r.start_at, end=r.end_at, stage=r.stage, source=r.source) for r in rows]


def store_samples(
    db: Session, user_id: uuid.UUID, samples: list[Sample], deleted: list[Sample], tz: tzinfo
) -> tuple[int, int, list[date]]:
    """Store samples, remove deleted ones, and work out the nights either of
    them touches, with noon in `tz`. A sample that is in both lists stays.
    Returns how many were new, how many went, and the dates written.

    Both ways in use this: the phone's upload and the Garmin sync. The caller
    holds `one_at_a_time` and commits."""
    rows = [
        {
            "user_id": user_id,
            "start_at": s.start,
            "end_at": s.end,
            "stage": s.stage,
            "source": s.source,
            "time_zone": s.zone,
        }
        for s in samples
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
    removed = remove_samples(db, user_id, list(set(deleted) - set(samples)))
    days_updated = rederive_sleep(db, user_id, nights_touched(samples + deleted, tz), tz, removed)
    return stored, len(removed), days_updated


def remove_samples(db: Session, user_id: uuid.UUID, samples: list[Sample]) -> list[Sample]:
    """Delete the stored samples that are exactly these: same start, end, stage
    and source. Returns the ones that were there. Does not commit."""
    removed: list[Sample] = []
    # Chunked for Postgres's 65535-parameter cap.
    for i in range(0, len(samples), 5000):
        gone = values(
            column("start_at", DateTime(timezone=True)),
            column("end_at", DateTime(timezone=True)),
            column("stage", String),
            column("source", String),
            name="gone",
        ).data([(s.start, s.end, s.stage, s.source) for s in samples[i : i + 5000]])
        rows = db.execute(
            delete(SleepSample)
            .where(
                SleepSample.user_id == user_id,
                SleepSample.start_at == gone.c.start_at,
                SleepSample.end_at == gone.c.end_at,
                SleepSample.stage == gone.c.stage,
                SleepSample.source == gone.c.source,
            )
            .returning(SleepSample.start_at, SleepSample.end_at, SleepSample.stage, SleepSample.source)
            .execution_options(synchronize_session=False)
        )
        removed += [Sample(*r) for r in rows]
    return removed


def _close_enough(a: float | None, b: float | None) -> bool:
    return a is not None and b is not None and abs(a - b) < 1e-6


def _stages_match(existing: dict | None, derived: dict[str, float]) -> bool:
    if existing is None:
        return False
    keys = set(existing) | set(derived)
    return all(_close_enough(existing.get(k), derived.get(k)) for k in keys)


def rederive_sleep(
    db: Session, user_id: uuid.UUID, days: set[date], tz: tzinfo, removed: Iterable[Sample] = ()
) -> list[date]:
    """Recompute the sleep rollup for the given attribution dates from stored
    samples. Returns the dates actually written. Does not commit.

    A night without sleep keeps the figures it has, because missing samples
    prove nothing. The exception is a night that lost sleep to `removed`, the
    samples the caller just deleted: its figures came from those, and go."""
    # In bed and awake are left out: they never gave a night its figures, so
    # their going says nothing about a total an old app build once sent.
    lost_sleep = nights_touched([s for s in removed if s.stage in SLEEP], tz)
    if not days:
        return []

    first, last = min(days), max(days)
    # Each night's own samples, so that a night is not looked for among the
    # samples of every other one: over a few years of history that was most
    # of the time a re-derivation took.
    by_night: dict[date, list[Sample]] = {}
    for sample in _load_samples(db, user_id, first, last, tz):
        for day in nights_touched([sample], tz):
            by_night.setdefault(day, []).append(sample)
    existing = {
        m.date: m
        for m in db.scalars(
            select(DailyHealthMetrics).where(
                DailyHealthMetrics.user_id == user_id, DailyHealthMetrics.date.between(first, last)
            )
        )
    }

    written: list[date] = []
    for day in sorted(days & (by_night.keys() | lost_sleep)):
        row = existing.get(day)
        derived = derive_night(by_night.get(day, []), day, tz)
        if derived is None:
            # No sleep found for this night — leave any existing row alone
            # rather than zeroing it (missing samples shouldn't erase data).
            if day in lost_sleep and row is not None and (row.sleep_duration, row.sleep_stages) != (None, None):
                db.execute(
                    update(DailyHealthMetrics)
                    .where(DailyHealthMetrics.id == row.id)
                    # null(), because None would be stored as JSON's own null.
                    .values(sleep_duration=None, sleep_stages=null(), updated_at=func.now())
                    .execution_options(synchronize_session=False)
                )
                written.append(day)
            continue
        duration, stages = derived

        if row is not None and _close_enough(row.sleep_duration, duration) and _stages_match(row.sleep_stages, stages):
            continue

        stmt = insert(DailyHealthMetrics).values(
            user_id=user_id, date=day, sleep_duration=duration, sleep_stages=stages
        )
        stmt = stmt.on_conflict_do_update(
            constraint="uq_daily_health_metrics_user_date",
            set_={"sleep_duration": duration, "sleep_stages": stages, "updated_at": func.now()},
        )
        db.execute(stmt)
        written.append(day)

    return written
