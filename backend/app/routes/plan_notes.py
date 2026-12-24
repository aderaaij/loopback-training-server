import uuid
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import or_, select

from app import local_day, plan_summary
from app.auth import CurrentUser
from app.data_consent import RECOVERY, CurrentConsent
from app.database import DbSession
from app.garmin_watch import watch_hint
from app.local_day import athlete_zone, day_in, today_for
from app.models.plan import Plan
from app.models.plan_note import PlanNote
from app.models.user import User
from app.routes.plans import _plan_read, _progress_by_plan
from app.routes.setbacks import context_setbacks, setback_hint
from app.schemas.plan import PlanProgress, PlanRead
from app.schemas.plan_note import PlanContext, PlanNoteCreate, PlanNoteRead, PlanNoteUpdate
from app.strength_apps import strength_app, strength_hint
from app.tenancy import get_owned

router = APIRouter()


def _resolve_active_plan(db: DbSession, user: User) -> Plan | None:
    q = (
        select(Plan)
        .where(Plan.user_id == user.id, Plan.status == "active")
        .order_by(Plan.created_at.desc())
    )
    return db.scalars(q).first()


def _with_computed(db: DbSession, user: User, plan: Plan | None) -> PlanRead | None:
    """The plan as the plan routes send it. Its progress, races and
    `finishable` are worked out there, and the row alone read as a plan
    without races or sessions."""
    if plan is None:
        return None
    progress = _progress_by_plan(db, user, [plan]).get(plan.id, PlanProgress())
    return _plan_read(plan, progress, today_for(user))


def _not_expired_filter(now: datetime):
    return or_(PlanNote.expires_at.is_(None), PlanNote.expires_at > now)


# How many notes from before the window the context carries because what they
# are about is still ahead.
_OLDER_NOTES = 10


@router.post("", response_model=PlanNoteRead, status_code=status.HTTP_201_CREATED)
def create_note(payload: PlanNoteCreate, db: DbSession, user: CurrentUser):
    if payload.plan_id is not None:
        get_owned(db, Plan, payload.plan_id, user)  # 404s if the plan isn't the caller's
    note = PlanNote(
        user_id=user.id,
        plan_id=payload.plan_id,
        kind=payload.kind,
        summary=payload.summary,
        body=payload.body,
        importance=payload.importance,
        conversation_id=payload.conversation_id,
        expires_at=payload.expires_at,
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    return note


@router.get("", response_model=list[PlanNoteRead])
def list_notes(
    db: DbSession,
    user: CurrentUser,
    plan_id: uuid.UUID | None = None,
    kind: str | None = None,
    conversation_id: str | None = None,
    since_days: int | None = Query(default=None, ge=0, le=36500),
    include_expired: bool = False,
    limit: int = Query(default=50, ge=0, le=200),
):
    q = select(PlanNote).where(PlanNote.user_id == user.id)

    if plan_id is not None:
        q = q.where(PlanNote.plan_id == plan_id)
    if kind:
        q = q.where(PlanNote.kind == kind)
    if conversation_id:
        q = q.where(PlanNote.conversation_id == conversation_id)
    if since_days is not None:
        cutoff = datetime.now(timezone.utc) - timedelta(days=since_days)
        q = q.where(PlanNote.created_at >= cutoff)
    if not include_expired:
        q = q.where(_not_expired_filter(datetime.now(timezone.utc)))

    q = q.order_by(PlanNote.importance.desc(), PlanNote.created_at.desc()).limit(limit)
    return db.scalars(q).all()


@router.get("/context", response_model=PlanContext)
def get_context(
    db: DbSession,
    user: CurrentUser,
    consent: CurrentConsent,
    plan_id: uuid.UUID | None = None,
    since_days: int = Query(default=60, ge=1, le=365),
    limit: int = Query(default=40, ge=1, le=200),
):
    """Aggregated continuity payload for LLM conversations.

    Returns the resolved plan plus recent non-expired notes ranked by
    importance then recency, plus a continuity hint string.

    `since_days` and `limit` are about the recent notes. An older note whose
    expiry is still ahead (a trip mentioned months before it) comes on top of
    them, so that it takes no recent note's place: at most `_OLDER_NOTES`, the
    ones that run out first.
    """
    plan: Plan | None
    if plan_id is None:
        plan = _resolve_active_plan(db, user)
    else:
        plan = get_owned(db, Plan, plan_id, user)

    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=since_days)

    note_q = select(PlanNote).where(PlanNote.user_id == user.id).where(_not_expired_filter(now))
    if plan is not None:
        note_q = note_q.where(or_(PlanNote.plan_id == plan.id, PlanNote.plan_id.is_(None)))
    else:
        note_q = note_q.where(PlanNote.plan_id.is_(None))

    recent_q = note_q.where(PlanNote.created_at >= cutoff)
    recent = db.scalars(recent_q.order_by(PlanNote.importance.desc(), PlanNote.created_at.desc()).limit(limit)).all()
    # Without an expiry the comparison is NULL, so those stay out.
    older_q = note_q.where(PlanNote.created_at < cutoff, PlanNote.expires_at > now)
    older = db.scalars(older_q.order_by(PlanNote.expires_at, PlanNote.created_at.desc()).limit(_OLDER_NOTES)).all()
    notes = sorted([*recent, *older], key=lambda n: (n.importance, n.created_at), reverse=True)

    last_note_age_days: int | None = None
    if recent:
        latest = max(n.created_at for n in recent)
        last_note_age_days = (now - latest).days

    if last_note_age_days is None:
        hint = (
            "No recent notes. If the user shares any preference, decision, "
            "constraint, or life context that affects training during this "
            "conversation, call append_plan_note before the conversation ends."
        )
    elif last_note_age_days >= 7:
        hint = (
            f"Last note was {last_note_age_days} days ago. If anything plan-relevant "
            "comes up in this conversation, save it with append_plan_note — "
            "continuity has been thin."
        )
    else:
        hint = (
            "Continuity is fresh. Continue calling append_plan_note for new "
            "decisions, preferences, or life-context shifts as they emerge."
        )

    setbacks = context_setbacks(db, user) if consent.allows(RECOVERY) else []
    # A key the server no longer lists reads as no app.
    strength = strength_app(user.strength_app)
    watch, about_watch = watch_hint(db, user)

    return PlanContext(
        plan=_with_computed(db, user, plan),
        notes=notes,
        last_note_age_days=last_note_age_days,
        continuity_hint=hint,
        units=user.units,
        units_hint=_units_hint(user.units),
        timezone=user.timezone,
        today=today_for(user),
        timezone_hint=_timezone_hint(user),
        setbacks=setbacks,
        setback_hint=setback_hint(db, user, setbacks),
        review_hint=_review_hint(db, user, today_for(user)),
        strength_app=strength.key if strength is not None else None,
        strength_hint=strength_hint(user.strength_app),
        watch=watch,
        watch_hint=about_watch,
    )


# How long after a plan's last day the coach is still told it has no review,
# and how long before it. The athlete usually plans the next block in the
# last days of the current one, so the look back belongs there too.
_REVIEW_DAYS_AFTER = 28
_REVIEW_DAYS_BEFORE = 3


def _review_hint(db: DbSession, user: User, today: date) -> str:
    """What to tell the coach about a plan that ended, or is about to, and
    has no review: empty when there is none.

    The plan is the one whose last day is latest among the athlete's active
    and completed plans without a review, when that day is between three
    days ahead and four weeks back. Archived and abandoned plans are left
    out (nobody wants to be walked back through a block they dropped), and
    so are strength plans, whose figures live in another app.
    """
    best: tuple[date, Plan] | None = None
    for plan in db.scalars(
        select(Plan).where(
            Plan.user_id == user.id,
            Plan.status.in_(("active", "completed")),
            Plan.activity_type != "strength",
            Plan.start_date <= today,
            ~Plan.has_review,
        )
    ):
        stamp = plan_summary.completion(plan.metadata_)
        stopped = plan_summary.stopped_on(
            plan.status,
            stamp["completed_on"] if stamp else None,
            day_in(plan.updated_at, athlete_zone(user)) if plan.updated_at else None,
        )
        last = plan.end_date
        if stopped is not None and (last is None or stopped < last):
            last = stopped
        if last is None:
            continue
        if not today - timedelta(days=_REVIEW_DAYS_AFTER) <= last <= today + timedelta(days=_REVIEW_DAYS_BEFORE):
            continue
        if best is None or last > best[0]:
            best = (last, plan)
    if best is None:
        return ""
    last, plan = best
    # A plan wrapped up today is over, though today is not.
    over = last < today or plan.status == "completed"
    when = f"ended on {last.isoformat()}" if over else f"ends on {last.isoformat()}"
    return (
        f'The plan "{plan.name}" {when} and has no review yet. Before building what comes next, '
        f'offer the athlete a look back at it: get_plan_summary("{plan.id}") has the figures. '
        "Talk them through, then save your conclusion with save_plan_review; the athlete reads it "
        "on the finished plan in the app. Offer it once, and drop it if they would rather not."
    )


def _units_hint(units: str | None) -> str:
    """What the coach should do with the athlete's units.

    The data stays metric whatever this says; the hint is about how to talk
    and what to write into a workout the athlete will read on their phone.
    """
    if units == "imperial":
        return (
            "This athlete reads miles, min/mi and lb. All data you receive is still "
            "metric (meters, seconds, kg): convert when you talk to them. When you "
            "create or edit a workout, author distance goals in miles (unit \"miles\") "
            "with round mile figures, and write titles and descriptions in miles. "
            "Track reps stay in meters (400 m, 800 m). Speed alerts are still "
            "metersPerSecond; convert from the min/mi pace you agreed on."
        )
    if units == "metric":
        return "This athlete reads kilometers, min/km and kg."
    return (
        "The athlete has not chosen display units. Use kilometers, min/km and kg "
        "unless they talk in miles; if they do, follow them and suggest setting "
        "Units to Miles in the app or dashboard settings."
    )


def _timezone_hint(user: User) -> str:
    """What the coach should do about where the athlete is.

    Every timestamp it reads is UTC and its own clock is the server's, so
    without this it names the wrong day for an evening run in the Americas
    and schedules a session at an hour that is yesterday on the watch.
    """
    if user.timezone is None:
        return (
            "No time zone is set for this athlete, so `today` and the days of planned "
            "sessions are counted in UTC. A workout's `local_date` is still the athlete's "
            "own day when the workout says where it was recorded (Apple Watch workouts do). "
            "If they live far from UTC (the Americas, Asia, Oceania), suggest setting "
            "Time zone under Settings in the dashboard; you cannot set it."
        )
    offset = local_day.now().astimezone(athlete_zone(user)).strftime("%z")
    offset = f"{offset[:3]}:{offset[3:]}"
    return (
        f"The athlete lives in {user.timezone} (UTC{offset} now); `today` is the date there. "
        "Timestamps you read are UTC: convert before you name a day or a time of day, or use "
        "a workout's `local_date`. Write a session's scheduled_date as their local time with "
        f"its offset, for example 07:00 as T07:00:00{offset}, and mind that the offset "
        "changes with daylight saving time."
    )


@router.get("/{note_id}", response_model=PlanNoteRead)
def get_note(note_id: uuid.UUID, db: DbSession, user: CurrentUser):
    return get_owned(db, PlanNote, note_id, user)


@router.patch("/{note_id}", response_model=PlanNoteRead)
def update_note(note_id: uuid.UUID, payload: PlanNoteUpdate, db: DbSession, user: CurrentUser):
    note = get_owned(db, PlanNote, note_id, user)

    if payload.kind is not None:
        note.kind = payload.kind
    if payload.summary is not None:
        note.summary = payload.summary
    if payload.body is not None:
        note.body = payload.body
    if payload.importance is not None:
        note.importance = payload.importance
    if payload.expires_at is not None:
        note.expires_at = payload.expires_at

    db.commit()
    db.refresh(note)
    return note


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(note_id: uuid.UUID, db: DbSession, user: CurrentUser):
    note = get_owned(db, PlanNote, note_id, user)
    db.delete(note)
    db.commit()
