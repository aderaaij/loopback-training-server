"""Garmin Connect: the athlete's setting, under /api/me/garmin. What it does is
in app/garmin_sync.py.

For the dashboard. None of it is open to a coach token (app/token_scope.py),
and a read-only account can only look. No answer holds the key.
"""

from datetime import date, datetime, timedelta

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel
from sqlalchemy import func, select

from app.auth import CurrentUser
from app.database import DbSession, done_with
from app.garmin_client import KEY_REFUSED, Garmin, GarminError
from app.garmin_sync import BETWEEN_HEALTH, OVERLAP
from app.local_day import now, today_for
from app.models.garmin import GarminActivity, GarminLink
from app.rate_limit import account_key, limiter
from app.tenancy import one_at_a_time

router = APIRouter()

NOT_A_KEY = "That is not a Garmin key. Copy it as Garmin Connect shows it."
REFUSED = "Garmin does not accept this key. It may have expired, or not be copied whole."
NO_ANSWER = "Garmin could not be reached to check the key. Try again in a few minutes."
NO_LINK = "Garmin Connect is not connected."

# Without a choice, and with the longest one.
_USUAL_DAYS = 30
_FARTHEST = date(2000, 1, 1)
# How far back health data goes: what the coach and the charts look at. Each
# month costs Garmin a handful of requests, and each day with food one more.
_HEALTH_DAYS = 365


class _CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class GarminConnect(_CamelModel):
    # Its shape is checked by hand: a 422 would quote it back.
    api_key: str
    # How far back to fetch. The first time only; null fetches everything.
    days: int | None = _USUAL_DAYS


class GarminUpdate(_CamelModel):
    health: bool


class GarminOut(_CamelModel):
    connected: bool
    # Whether health data comes from Garmin too, and not only workouts.
    health: bool = False
    # Whether it is reading the past still.
    syncing: bool = False
    # key_refused stops the sync; busy, unreachable and unexpected pass.
    problem: str | None = None
    last_synced_at: datetime | None = None
    # How many workouts came from Garmin so far.
    workouts_added: int = 0


def _state(db, user) -> GarminOut:
    link = db.get(GarminLink, user.id)
    if link is None:
        return GarminOut(connected=False)
    added = db.scalar(
        select(func.count()).where(GarminActivity.user_id == user.id, GarminActivity.outcome == "added")
    )
    return GarminOut(
        connected=True,
        health=link.health,
        syncing=link.problem is None
        and (
            link.last_synced_at is None
            or link.next_sync_at <= now()
            or link.read_from < today_for(user) - OVERLAP - timedelta(days=2)
            or (link.health and (link.health_reached is None or link.health_reached > link.health_from))
        ),
        problem=link.problem,
        last_synced_at=link.last_synced_at,
        workouts_added=added or 0,
    )


@router.get("/garmin", response_model=GarminOut)
def get_garmin(db: DbSession, user: CurrentUser):
    return _state(db, user)


@router.put("/garmin", response_model=GarminOut)
@limiter.limit("10/minute", key_func=account_key)
def connect_garmin(request: Request, body: GarminConnect, db: DbSession, user: CurrentUser):
    """Connect Garmin Connect, or go on with a new key after the old one ran
    out. The key is tried before it is kept."""
    key = body.api_key.strip()
    if not 10 <= len(key) <= 4000 or not key.isascii() or not key.isprintable() or " " in key:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=NOT_A_KEY)
    # Garmin may take its time, and nothing is held while it does.
    user_id, today = user.id, today_for(user)
    db.commit()
    done_with(db)
    try:
        with Garmin(key) as garmin:
            garmin.sign_in()
            token, expires_at = garmin.token, garmin.expires_at
    except GarminError as error:
        refused = error.reason == KEY_REFUSED
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST if refused else status.HTTP_502_BAD_GATEWAY,
            detail=REFUSED if refused else NO_ANSWER,
        ) from None

    # The session was closed and takes a new connection here.
    user = db.get(type(user), user_id)
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="This account was closed.")
    one_at_a_time(db, user)
    link = db.get(GarminLink, user_id, with_for_update=True)
    if link is None:
        back = _FARTHEST if body.days is None else today - timedelta(days=min(max(body.days, 0), 36500))
        link = GarminLink(user_id=user_id, read_from=max(back, _FARTHEST))
        db.add(link)
    link.api_key, link.access_token, link.access_expires_at = key, token, expires_at
    link.next_sync_at, link.problem, link.failures = now(), None, 0
    link.updated_at = now()
    db.commit()
    return _state(db, user)


@router.patch("/garmin", response_model=GarminOut)
def change_garmin(body: GarminUpdate, db: DbSession, user: CurrentUser):
    """Take health data from Garmin too, or stop doing so. What is in stays."""
    link = db.get(GarminLink, user.id, with_for_update=True)
    if link is None:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=NO_LINK)
    if body.health != link.health:
        link.health = body.health
        # Switched on again, it starts anew: days were missed meanwhile.
        link.health_from = today_for(user) - timedelta(days=_HEALTH_DAYS) if body.health else None
        link.health_reached = link.health_synced_at = None
        if body.health and link.problem is None:
            link.next_sync_at = now()
        link.updated_at = now()
        db.commit()
    return _state(db, user)


@router.post("/garmin/sync", response_model=GarminOut, status_code=status.HTTP_202_ACCEPTED)
@limiter.limit("6/minute", key_func=account_key)
def sync_garmin(request: Request, db: DbSession, user: CurrentUser):
    """Look for new workouts now rather than at the next turn."""
    link = db.get(GarminLink, user.id, with_for_update=True)
    if link is None:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=NO_LINK)
    # Not after a refused key, and not while Garmin asked for a pause.
    if link.problem is None:
        link.next_sync_at = min(link.next_sync_at or now(), now())
        # Health data has a slower turn of its own. A minute is kept, so that
        # pressing the button again does not read a week again.
        if link.health_synced_at is not None and now() - link.health_synced_at > timedelta(minutes=1):
            link.health_synced_at = now() - BETWEEN_HEALTH
        db.commit()
    return _state(db, user)


@router.delete("/garmin", status_code=status.HTTP_204_NO_CONTENT)
def disconnect_garmin(db: DbSession, user: CurrentUser):
    """Forget the key. The workouts that came from Garmin stay."""
    link = db.get(GarminLink, user.id, with_for_update=True)
    if link is not None:
        db.delete(link)
        db.commit()
