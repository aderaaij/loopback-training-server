"""Setbacks: an illness or injury, from its first day to the day it is over.

camelCase on the wire. Dates are the athlete's local calendar days.

Shared with the coach under the `recovery` consent domain: a consent-scoped
caller (the MCP) gets a 403 when the athlete does not share it, and the plan
context leaves setbacks out. The app and dashboard are never filtered.
"""

import uuid
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from app.auth import CurrentUser
from app.data_consent import RECOVERY, CurrentConsent
from app.database import DbSession
from app.local_day import today_for
from app.models.health_metrics import DailyHealthMetrics
from app.models.setback import REMOVED, Setback, SetbackCheckin
from app.plan_return_service import apply_choice, has_moved, options_for
from app.schemas.setback import (
    CheckinUpsert,
    PlanReturnChoice,
    PlanReturnOptions,
    SetbackCreate,
    SetbackOut,
    SetbackUpdate,
)
from app.setback_recovery import BASELINE_DAYS, assess_recovery, baseline_window, usual_until
from app.tenancy import get_owned, one_at_a_time


def _require_shared(consent: CurrentConsent) -> None:
    consent.require(RECOVERY)


router = APIRouter(dependencies=[Depends(_require_shared)])

# How long a finished setback stays in the plan context.
RECENT_DAYS = 21


def _own(db: Session, setback_id: uuid.UUID, user) -> Setback:
    """The athlete's setback, or a 404, also for one they deleted."""
    setback = get_owned(db, Setback, setback_id, user)
    if setback.kind == REMOVED:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Setback not found")
    return setback


def _out(db: Session, user, setback: Setback, today: date | None = None) -> SetbackOut:
    """The setback as sent, with a recovery read while it is still open.
    Its days are calendar days from the phone, so "today" is the athlete's."""
    today = today or today_for(user)
    recovery = None
    if setback.end_date is None:
        usual_before = usual_until(setback.start_date, _earlier(db, setback))
        first, _ = baseline_window(usual_before)
        rows = db.scalars(
            select(DailyHealthMetrics).where(
                DailyHealthMetrics.user_id == user.id,
                DailyHealthMetrics.date >= first,
            )
        ).all() if setback.kind == "illness" else []
        recovery = assess_recovery(setback.kind, setback.start_date, setback.checkins, rows, today, usual_before)
    return SetbackOut.of(setback, today, recovery)


def _earlier(db: Session, setback: Setback) -> list[tuple[date, date]]:
    """First and last day of what this is a relapse of, and of what that was
    a relapse of, newest first."""
    out, seen = [], {setback.id}
    while setback.relapse_of is not None and setback.relapse_of not in seen:
        seen.add(setback.relapse_of)
        setback = db.get(Setback, setback.relapse_of)
        if setback is None or setback.end_date is None:
            break
        out.append((setback.start_date, setback.end_date))
    return out


def _check_relapse(db: Session, user, setback: Setback) -> None:
    """Whether `relapse_of` can be what this is a return of: another one of
    the athlete's, of the same kind, that was over by the time this began."""
    earlier = _own(db, setback.relapse_of, user)
    if (
        earlier.id == setback.id
        or earlier.kind != setback.kind
        or earlier.end_date is None
        or earlier.start_date >= setback.start_date
        or earlier.end_date > setback.start_date
    ):
        raise HTTPException(
            status_code=422,
            detail="relapseOf must be an earlier setback of the same kind that had ended when this one started",
        )


def _same_open_setback(db: Session, user, kind: str, body_part: str | None, skip: uuid.UUID | None = None):
    """An open setback this one would duplicate: the same kind, and for an
    injury the same body part. Two injuries can be open at once; two colds
    cannot."""
    q = select(Setback).where(Setback.user_id == user.id, Setback.kind == kind, Setback.end_date.is_(None))
    if skip is not None:
        q = q.where(Setback.id != skip)
    for other in db.scalars(q):
        if kind == "illness" or (other.body_part or "").lower() == (body_part or "").lower():
            return other
    return None


def _conflict(other: Setback) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail=(
            f"There is already an open {other.kind} since {other.start_date.isoformat()} "
            f"(id {other.id}). Update that one, or close it first."
        ),
    )


def _refuse_future_start(user, start: date) -> None:
    """A setback is logged once it is there. One day ahead is let through:
    the day comes from the phone, which can be in a zone ahead of the one on
    the account."""
    today = today_for(user)
    if start > today + timedelta(days=1):
        raise HTTPException(
            status_code=422,
            detail=f"startDate is in the future: {start.isoformat()}, and today is {today.isoformat()}",
        )


@router.get("", response_model=list[SetbackOut])
def list_setbacks(
    db: DbSession,
    user: CurrentUser,
    active: bool | None = Query(default=None, description="true: only open ones; false: only finished ones"),
    since: date | None = Query(default=None, description="Only setbacks still going on or after this day"),
    limit: int = Query(default=50, ge=1, le=200),
):
    """Setbacks, open ones first, then the most recently started."""
    q = select(Setback).where(Setback.user_id == user.id, Setback.kind != REMOVED)
    if active is True:
        q = q.where(Setback.end_date.is_(None))
    elif active is False:
        q = q.where(Setback.end_date.is_not(None))
    if since is not None:
        q = q.where(or_(Setback.end_date.is_(None), Setback.end_date >= since))
    q = q.order_by(Setback.end_date.is_not(None), Setback.start_date.desc()).limit(limit)
    return [_out(db, user, s) for s in db.scalars(q)]


@router.post("", response_model=SetbackOut, status_code=status.HTTP_201_CREATED)
def create_setback(payload: SetbackCreate, response: Response, db: DbSession, user: CurrentUser):
    """Log a setback. With an `id` the call is idempotent: sending the same
    id again updates that row and answers 200."""
    existing = db.get(Setback, payload.id) if payload.id is not None else None
    if existing is not None and existing.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="That id is already in use")

    if existing is None or existing.start_date != payload.start_date:
        _refuse_future_start(user, payload.start_date)

    if payload.end_date is None:
        other = _same_open_setback(db, user, payload.kind, payload.body_part, skip=payload.id)
        if other is not None:
            raise _conflict(other)

    values = payload.model_dump(exclude={"id"})
    to_check = payload.relapse_of is not None
    if existing is not None:
        # An app that knows nothing of relapses sends its copy again.
        if "relapse_of" not in payload.model_fields_set:
            del values["relapse_of"]
        elif payload.relapse_of == existing.relapse_of:
            to_check = False
        elif payload.relapse_of is not None and db.get(Setback, payload.relapse_of) is None:
            # Sent again after the earlier one was deleted.
            values["relapse_of"], to_check = None, False
        for key, value in values.items():
            setattr(existing, key, value)
        setback = existing
        response.status_code = status.HTTP_200_OK
    else:
        setback = Setback(user_id=user.id, **values)
        if payload.id is not None:
            setback.id = payload.id
        db.add(setback)
    if to_check:
        with db.no_autoflush:
            _check_relapse(db, user, setback)
    db.commit()
    db.refresh(setback)
    return _out(db, user, setback)


@router.get("/{setback_id}", response_model=SetbackOut)
def get_setback(setback_id: uuid.UUID, db: DbSession, user: CurrentUser):
    return _out(db, user, _own(db, setback_id, user))


@router.patch("/{setback_id}", response_model=SetbackOut)
def update_setback(setback_id: uuid.UUID, payload: SetbackUpdate, db: DbSession, user: CurrentUser):
    setback = _own(db, setback_id, user)
    fields = payload.model_fields_set

    for required in ("kind", "severity", "start_date"):
        if required in fields and getattr(payload, required) is None:
            raise HTTPException(status_code=422, detail=f"{required} cannot be null")
    if "start_date" in fields and payload.start_date != setback.start_date:
        _refuse_future_start(user, payload.start_date)
    to_check = payload.relapse_of is not None and payload.relapse_of != setback.relapse_of
    for name in ("kind", "severity", "start_date", "end_date", "body_part", "note", "relapse_of"):
        if name in fields:
            setattr(setback, name, getattr(payload, name))

    if setback.end_date is not None and setback.end_date < setback.start_date:
        raise HTTPException(status_code=422, detail="endDate must not be before startDate")
    if to_check:
        with db.no_autoflush:
            _check_relapse(db, user, setback)
    if setback.end_date is None and fields & {"end_date", "kind", "body_part"}:
        other = _same_open_setback(db, user, setback.kind, setback.body_part, skip=setback.id)
        if other is not None:
            raise _conflict(other)

    db.commit()
    db.refresh(setback)
    return _out(db, user, setback)


@router.delete("/{setback_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_setback(setback_id: uuid.UUID, db: DbSession, user: CurrentUser):
    """Delete a setback. When a plan was moved for it, a bare record of that
    stays behind (REMOVED in models/setback.py): deleting does not move the
    plan back, so the same days must not move it again when they are logged
    anew."""
    setback = _own(db, setback_id, user)
    # A choice being carried out right now would otherwise go unseen.
    db.refresh(setback, with_for_update=True)
    if has_moved(setback):
        setback.kind = REMOVED
        setback.severity = "moderate"
        setback.start_date = setback.end_date = date.fromisoformat(setback.plan_return["decidedOn"])
        setback.body_part = setback.note = setback.relapse_of = None
        # What it was is gone, so nothing is a return of it any more.
        db.execute(update(Setback).where(Setback.relapse_of == setback.id).values(relapse_of=None))
        setback.checkins.clear()
    else:
        db.delete(setback)
    db.commit()


@router.put("/{setback_id}/checkins/{day}", response_model=SetbackOut)
def put_checkin(setback_id: uuid.UUID, day: date, payload: CheckinUpsert, db: DbSession, user: CurrentUser):
    """Record how the athlete felt on one day. One entry per day; sending the
    day again replaces it."""
    setback = _own(db, setback_id, user)
    if day < setback.start_date:
        raise HTTPException(status_code=422, detail="That day is before the setback started")

    checkin = next((c for c in setback.checkins if c.date == day), None)
    if checkin is None:
        setback.checkins.append(SetbackCheckin(date=day, status=payload.status, note=payload.note))
    else:
        checkin.status = payload.status
        # A status tapped in the app carries no note; keep the one the coach
        # wrote for that day unless this call names one.
        if "note" in payload.model_fields_set:
            checkin.note = payload.note
    db.commit()
    db.refresh(setback)
    return _out(db, user, setback)


@router.delete("/{setback_id}/checkins/{day}", response_model=SetbackOut)
def delete_checkin(setback_id: uuid.UUID, day: date, db: DbSession, user: CurrentUser):
    setback = _own(db, setback_id, user)
    setback.checkins[:] = [c for c in setback.checkins if c.date != day]
    db.commit()
    db.refresh(setback)
    return _out(db, user, setback)


# ── plan context ────────────────────────────────────────────────────────────


@router.get("/{setback_id}/plan-return", response_model=PlanReturnOptions)
def get_plan_return(setback_id: uuid.UUID, db: DbSession, user: CurrentUser):
    """How the athlete can pick up the plan this setback interrupted, and
    what each choice would do to it. Changes nothing."""
    return options_for(db, user, _own(db, setback_id, user), today_for(user))


@router.post("/{setback_id}/plan-return", response_model=SetbackOut)
def choose_plan_return(setback_id: uuid.UUID, payload: PlanReturnChoice, db: DbSession, user: CurrentUser):
    """Pick the plan up again the way the athlete chose (app/plan_return.py).

    A plan is moved once per setback: a second tap, or the coach after the
    app, gets a 409. A choice that moved nothing can still be changed.
    """
    # See app/session_as_run.py: moving the plan can change sessions.
    one_at_a_time(db, user)
    setback = _own(db, setback_id, user)
    # Two requests at once would both see a plan that has not moved.
    db.refresh(setback, with_for_update=True)
    if setback.end_date is None:
        raise HTTPException(status_code=409, detail="The setback is still open. Close it first")
    if has_moved(setback):
        raise HTTPException(status_code=409, detail="The plan was already moved for this setback")
    if apply_choice(db, user, setback, payload.choice, today_for(user)) is None:
        raise HTTPException(status_code=409, detail="No running plan to change this way for this setback")
    db.commit()
    db.refresh(setback)
    return _out(db, user, setback)


def context_setbacks(db: Session, user, today: date | None = None) -> list[SetbackOut]:
    """What the coach should know at the start of a conversation: every open
    setback, plus the ones that ended in the last few weeks."""
    today = today or today_for(user)
    rows = db.scalars(
        select(Setback)
        .where(
            Setback.user_id == user.id,
            Setback.kind != REMOVED,
            or_(Setback.end_date.is_(None), Setback.end_date >= today - timedelta(days=RECENT_DAYS)),
        )
        .order_by(Setback.end_date.is_not(None), Setback.start_date.desc())
    ).all()
    return [_out(db, user, s, today) for s in rows]


def _describe(s: SetbackOut) -> str:
    what = s.kind if not s.body_part else f"{s.kind} ({s.body_part})"
    return f"{s.severity} {what}"


def _relapse_line(s: SetbackOut, setbacks: list[SetbackOut]) -> str:
    """That an open setback is a relapse, or that it may be one."""
    if s.relapse_of is not None:
        return "It is a relapse of an earlier one: build back more slowly than the last time, and say why."
    before = next(
        (
            e for e in setbacks
            if not e.active
            and e.kind == s.kind
            and (e.body_part or "").lower() == (s.body_part or "").lower()
            and e.end_date <= s.start_date
            and (s.start_date - e.end_date).days <= BASELINE_DAYS
        ),
        None,
    )
    if before is None:
        return ""
    return (
        f"A {_describe(before)} ended on {before.end_date.isoformat()} (id {before.id}). Ask whether this is "
        "the same one coming back, and if so record it with update_setback (relapse_of)."
    )


def _undecided_returns(db: Session, user, setbacks: list[SetbackOut]) -> set[uuid.UUID]:
    """Which of these setbacks interrupted a plan nobody has said yet how to
    go on with. None of them when no plan was running, or when it was
    already moved for the same days."""
    today = today_for(user)
    ids = [s.id for s in setbacks if not s.active and s.plan_return is None]
    rows = db.scalars(select(Setback).where(Setback.id.in_(ids))).all() if ids else []
    return {s.id for s in rows if options_for(db, user, s, today).options}


def _return_hint(s: SetbackOut, undecided: set[uuid.UUID]) -> str:
    """How the plan was picked up again, or that nobody has chosen yet."""
    r = s.plan_return
    if r is None:
        # Too short to matter, or nothing to choose.
        if s.days < 4 or s.id not in undecided:
            return ""
        return (
            "Nobody has decided how the plan goes on. Its weeks kept counting while the athlete was "
            "out, so do not simply resume at the calendar week: get_plan_return_options says what "
            "the choices are, ask the athlete, and carry it out with return_to_plan."
        )
    if r.choice == "keep":
        return f"The athlete chose to keep the dates of '{r.plan_name}' as they are. Ease them back in within it."
    wish = f"The athlete chose to pick '{r.plan_name}' up again from its week {r.from_week}"
    if r.race is not None and not r.weeks_moved:
        return (
            f"{wish}, but the race on {r.race.date.isoformat()} can't move, so the plan was NOT changed. "
            "Rework the weeks to the race with the athlete: an easy return, the work that matters "
            "most, the taper. Say so if the race goal is no longer realistic."
        )
    text = (
        f"{wish}. That is done: the plan moved {r.weeks_moved} week(s) on, its phases, end date and "
        f"sessions with it, and that week starts again on {r.resumes_on.isoformat()}. Do not move it again. "
    )
    text += (
        "The days before it have no sessions: plan easy runs there unless that is done, and check "
        "that the first week back is not more than the athlete can take (validate_plan)."
    )
    if r.overlaps_plan:
        text += f" The plan now runs into the next one, '{r.overlaps_plan}': move that one's start with the athlete."
    return text


def setback_hint(db: Session, user, setbacks: list[SetbackOut]) -> str:
    """One paragraph telling the coach what to do about the setbacks above."""
    open_ones = [s for s in setbacks if s.active]
    recent = [s for s in setbacks if not s.active]
    parts: list[str] = []

    for s in open_ones:
        line = f"The athlete has an open {_describe(s)} since {s.start_date.isoformat()} (day {s.days})."
        if s.checkins:
            last = s.checkins[-1]
            line += f" Last status: '{last.status}' on {last.date.isoformat()}."
        else:
            line += " No daily status logged yet."
        parts.append(line)
        if relapse := _relapse_line(s, setbacks):
            parts.append(relapse)
        if s.recovery is not None and s.recovery.status == "looks_recovered":
            parts.append(
                f"Going by the recent data it looks over ({s.recovery.summary}) Tell the athlete what you "
                "see and ask whether they feel recovered; close it only if they say so."
            )
        elif s.recovery is not None and s.recovery.status == "not_yet":
            parts.append(f"Recovery check: {s.recovery.summary}")
    if open_ones:
        parts.append(
            "Acknowledge it before anything else and ask how they feel today; record the answer "
            "with log_setback_status. Do not schedule or encourage quality sessions or long runs "
            "while a setback is open. Read the return-to-running part of the coaching playbook "
            "before changing the plan, and propose changes rather than making them unasked. "
            "When the athlete says they are recovered, close it with update_setback (end_date)."
        )

    undecided = _undecided_returns(db, user, recent) if not open_ones else set()
    for s in recent:
        parts.append(
            f"Recovered from a {_describe(s)}: {s.start_date.isoformat()} to "
            f"{s.end_date.isoformat()} ({s.days} days)."
        )
        if not open_ones and (hint := _return_hint(s, undecided)):
            parts.append(hint)
    if recent and not open_ones:
        parts.append(
            "Check that the plan since then builds back gradually (playbook: return to running) "
            "and compare the first runs back with the ones before it."
        )
    return " ".join(parts)
