import uuid
from datetime import date

from fastapi import APIRouter, HTTPException, Query, status
from fastapi.responses import JSONResponse
from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app import local_day, metrics_usual
from app.auth import CurrentUser
from app.daily_writes import one_at_a_time
from app.data_consent import ACTIVITY, METRIC_DOMAINS, RECOVERY, CurrentConsent, metric_fields_for
from app.database import DbSession
from app.models.health_metrics import DailyHealthMetrics
from app.schemas.health_metrics import (
    HealthMetricsBulkCreate,
    HealthMetricsBulkResponse,
    HealthMetricsRead,
)
from app.schemas.metrics_usual import MetricsUsualRead
from app.sleep_service import user_has_sleep_samples

router = APIRouter()

# Metric columns that can be upserted (excluding id, date, created_at, updated_at)
_METRIC_COLUMNS = [
    "sleep_duration", "sleep_stages", "resting_heart_rate", "hrv_sdnn",
    "weight", "vo2_max", "steps", "active_energy_burned", "basal_energy_burned",
    "body_fat_percentage", "lean_body_mass", "respiratory_rate", "spo2", "wrist_temperature",
]

# Once a user ships raw sleep samples, their daily sleep is derived server-side
# (app/sleep_service.py) and client-aggregated values are ignored — an older
# app build syncing partial windows must not clobber the derived rollup.
_DERIVED_SLEEP_COLUMNS = {"sleep_duration", "sleep_stages"}


@router.post("", response_model=HealthMetricsBulkResponse)
def bulk_upsert_metrics(payload: HealthMetricsBulkCreate, db: DbSession, user: CurrentUser):
    """Upsert whole days of metrics. A field left out never overwrites what is
    stored; `clear` names the ones whose reading was deleted in Apple Health."""
    one_at_a_time(db, user.id)
    sleep_is_derived = user_has_sleep_samples(db, user.id)
    upserted = cleared = 0
    for metric in payload.metrics:
        if metric.clear:
            cleared += _clear(db, user.id, metric.date, set(metric.clear))
        values = {"user_id": user.id, "date": metric.date}
        # Only include non-null fields so we don't overwrite existing data
        set_on_conflict = {}
        for col in _METRIC_COLUMNS:
            if sleep_is_derived and col in _DERIVED_SLEEP_COLUMNS:
                continue
            val = getattr(metric, col)
            if col == "sleep_stages" and val is not None:
                val = val.model_dump(exclude_none=True)
            if val is not None:
                values[col] = val
                set_on_conflict[col] = val

        stmt = insert(DailyHealthMetrics).values(**values)
        if set_on_conflict:
            stmt = stmt.on_conflict_do_update(
                constraint="uq_daily_health_metrics_user_date",
                # updated_at must be set explicitly: the ORM-level onupdate
                # does not fire for Core ON CONFLICT DO UPDATE, which is how
                # rewrites stayed invisible during the sleep-corruption bug.
                set_={**set_on_conflict, "updated_at": func.now()},
            )
        elif metric.clear:
            # Nothing but `clear`: a day without a row stays without one.
            upserted += 1
            continue
        else:
            stmt = stmt.on_conflict_do_nothing(constraint="uq_daily_health_metrics_user_date")

        db.execute(stmt)
        upserted += 1

    db.commit()
    return HealthMetricsBulkResponse(upserted=upserted, cleared=cleared)


def _clear(db: Session, user_id: uuid.UUID, day: date, columns: set[str]) -> int:
    """Null these columns of a day. Returns how many of them held a value; a
    day where none did is left alone, `updated_at` included."""
    row = db.execute(
        select(DailyHealthMetrics.id, *(getattr(DailyHealthMetrics, c) for c in sorted(columns))).where(
            DailyHealthMetrics.user_id == user_id, DailyHealthMetrics.date == day
        )
    ).one_or_none()
    held = [c for c in sorted(columns) if row is not None and getattr(row, c) is not None]
    if held:
        db.execute(
            update(DailyHealthMetrics)
            .where(DailyHealthMetrics.id == row.id)
            .values({**dict.fromkeys(held), "updated_at": func.now()})
            .execution_options(synchronize_session=False)
        )
    return len(held)


@router.get("", response_model=list[HealthMetricsRead])
def list_metrics(
    db: DbSession,
    user: CurrentUser,
    consent: CurrentConsent,
    start_date: date = Query(...),
    end_date: date | None = None,
):
    """Daily rows for the athlete.

    One row spans three consent domains — `recovery`, `body` and `activity` are
    columns here, not separate tables — so a consent-scoped caller (the coach,
    see app/data_consent.py) gets the row with the unshared columns *absent*
    rather than null: null already means "not tracked" in this payload, and
    conflating the two would have the coach report a gap the athlete doesn't
    have. Unscoped callers (the dashboard, the iOS app) are untouched.
    """
    q = (
        select(DailyHealthMetrics)
        .where(DailyHealthMetrics.user_id == user.id, DailyHealthMetrics.date >= start_date)
        .order_by(DailyHealthMetrics.date.desc())
    )
    if end_date:
        q = q.where(DailyHealthMetrics.date <= end_date)

    rows = db.scalars(q).all()
    if not consent.applied:
        return rows

    consent.require(*METRIC_DOMAINS)
    allowed = metric_fields_for(consent.domains)
    # A Response bypasses response_model validation, which is the point: the
    # model would re-add the dropped keys as null.
    return JSONResponse(
        [
            {k: v for k, v in HealthMetricsRead.model_validate(r).model_dump(mode="json").items() if k in allowed}
            for r in rows
        ]
    )


@router.get("/usual", response_model=MetricsUsualRead)
def metrics_against_usual(
    db: DbSession,
    user: CurrentUser,
    consent: CurrentConsent,
    timezone_name: str | None = Query(
        default=None,
        alias="timezone",
        description="IANA zone that decides what today is (default: the athlete's zone, or UTC when none is set).",
    ),
):
    """Each daily metric's last 7 complete days next to the 28 days before.

    A description and nothing more: a mean, a median with its spread, and the
    readings behind each, with null where there are too few. The figures and
    their reasons are in app/metrics_usual.py.

    It spans two consent domains, so for the coach the metrics that are not
    shared are absent, as in the daily rows.
    """
    tz = local_day.zone(timezone_name) if timezone_name else local_day.athlete_zone(user)
    if tz is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=f"unknown IANA timezone: {timezone_name!r}"
        )
    fields = None
    if consent.applied:
        consent.require(RECOVERY, ACTIVITY)
        fields = metric_fields_for(consent.domains)

    today = local_day.now().astimezone(tz).date()
    (_, last), (first, _) = metrics_usual.windows(today)
    rows = db.execute(
        select(DailyHealthMetrics.date, *(getattr(DailyHealthMetrics, m.field) for m in metrics_usual.METRICS)).where(
            DailyHealthMetrics.user_id == user.id,
            DailyHealthMetrics.date >= first,
            DailyHealthMetrics.date <= last,
        )
    ).all()
    return {"timezone": timezone_name or user.timezone or "UTC", **metrics_usual.summarize(rows, today, fields)}
