"""Self-service endpoints operating on the token's own user.

Data consent, the display preferences (units, week start), the athlete's time zone, the app they
log strength training in, and what data has been arriving. camelCase on the wire like the other identity-shaped routes (auth, admin),
not the snake_case of the data routes.
"""

from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic.alias_generators import to_camel
from sqlalchemy import func

from app.auth import CurrentUser
from app.auth_events import client_ip, record_auth_event
from app.data_consent import consent_state, normalize
from app.data_coverage import WINDOW_DAYS, coverage
from app.database import DbSession
from app.local_day import athlete_zone, today_for, zone
from app.strength_apps import STRENGTH_APPS

router = APIRouter()


class _CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)


class DataConsentUpdate(_CamelModel):
    # The complete set the athlete shares — a replacement, never a delta.
    domains: list[str] = Field(default_factory=list)


class DataConsentOut(_CamelModel):
    domains: list[str]
    # When the set last CHANGED (null = never reported).
    updated_at: datetime | None
    # When it was last REPORTED, changed or not (null = never reported). The
    # app pushes on every launch, so this is the "is the app still telling us"
    # signal; see app/data_consent.consent_state for why one stamp can't be both.
    reported_at: datetime | None


Units = Literal["metric", "imperial"]


class UnitsUpdate(_CamelModel):
    units: Units


class UnitsOut(_CamelModel):
    # null = never chosen. Deliberately not defaulted to metric here: the phone
    # falls back to the device's region and must be able to tell "nobody has
    # picked" from "picked metric", or it could never offer its own default.
    units: Units | None
    updated_at: datetime | None


WeekStart = Literal["monday", "sunday"]


class WeekStartUpdate(_CamelModel):
    week_start: WeekStart


class WeekStartOut(_CamelModel):
    # null = never chosen; clients read it as Monday, the pre-setting behavior.
    week_start: WeekStart | None
    updated_at: datetime | None


class TimezoneUpdate(_CamelModel):
    # An IANA zone name ("America/New_York"), or null to go back to unset.
    # Required either way: a body without it is a mistake, not a reset.
    timezone: str | None

    @field_validator("timezone")
    @classmethod
    def known_zone(cls, value: str | None) -> str | None:
        if value is not None and zone(value) is None:
            raise ValueError("not an IANA time zone name, such as Europe/Lisbon or America/New_York")
        return value


class TimezoneOut(_CamelModel):
    # null = never set: days are counted in UTC, as before the setting.
    timezone: str | None
    updated_at: datetime | None
    # The calendar day it is for this athlete now, in that zone (or UTC).
    today: date


class StrengthAppUpdate(_CamelModel):
    # A key of app/strength_apps.py ("hevy"), or null for none of them.
    # Required either way: null is a choice (the athlete logs strength in no
    # app the server lists), and a body without the key is a mistake.
    strength_app: str | None

    @field_validator("strength_app")
    @classmethod
    def known_app(cls, value: str | None) -> str | None:
        if value is not None and value not in STRENGTH_APPS:
            raise ValueError(f"not a strength app this server lists ({', '.join(sorted(STRENGTH_APPS))}), or null")
        return value


class StrengthAppOut(_CamelModel):
    # null = none of the listed apps, or never chosen. updatedAt tells the
    # two apart: null means never chosen.
    strength_app: str | None
    updated_at: datetime | None


def _out(user) -> DataConsentOut:
    domains, updated_at, reported_at = consent_state(user)
    return DataConsentOut(domains=domains, updated_at=updated_at, reported_at=reported_at)


# Both spellings are registered on purpose. FastAPI's automatic
# trailing-slash redirect never fires in this app: the SPA catch-all in
# main.py matches `/{full_path:path}` first, so `/api/me/data-consent/` finds a
# GET-only route and a PUT to it comes back **405** — indistinguishable from
# "this endpoint doesn't exist", which is precisely the symptom the iOS app was
# reporting before this endpoint existed at all. A client that appends a slash
# would keep seeing the same 405 forever and have no way to tell why.
_PATHS = ("/data-consent", "/data-consent/")
_UNITS_PATHS = ("/units", "/units/")
_WEEK_START_PATHS = ("/week-start", "/week-start/")
_TIMEZONE_PATHS = ("/timezone", "/timezone/")
_STRENGTH_APP_PATHS = ("/strength-app", "/strength-app/")
_DATA_COVERAGE_PATHS = ("/data-coverage", "/data-coverage/")


@router.get(_PATHS[0], response_model=DataConsentOut)
@router.get(_PATHS[1], response_model=DataConsentOut, include_in_schema=False)
def get_data_consent(user: CurrentUser) -> DataConsentOut:
    """What this user currently shares with the coach.

    The MCP reads this to decide which tools to advertise; nothing else needs it.
    """
    return _out(user)


@router.put(_PATHS[0], response_model=DataConsentOut)
@router.put(_PATHS[1], response_model=DataConsentOut, include_in_schema=False)
def put_data_consent(
    body: DataConsentUpdate, request: Request, db: DbSession, user: CurrentUser
) -> DataConsentOut:
    """Replace the shared set.

    Idempotent, and hit far more often than it changes — the app reports on
    every launch. Unknown domain strings are stored rather than rejected: a
    newer app may report a domain this server hasn't learned, and a 400 there
    would break consent pushes for every user on an older server. `training` is
    always included; see app/data_consent.normalize.

    An audit row is written only when the set actually changes, so the trail
    stays readable — but `data_consent_reported_at` is stamped every time, so a
    user whose app has never reported is still distinguishable from one whose
    choice matches the default.
    """
    incoming = normalize(body.domains)
    changed = incoming != list(user.data_consent or [])

    now = func.now()
    user.data_consent = incoming
    user.data_consent_reported_at = now
    if changed or user.data_consent_updated_at is None:
        user.data_consent_updated_at = now
    if changed:
        record_auth_event(
            db,
            "data_consent_changed",
            username=user.username,
            user_id=user.id,
            ip=client_ip(request),
            detail={"domains": incoming},
        )

    db.commit()
    db.refresh(user)
    return _out(user)


@router.get(_UNITS_PATHS[0], response_model=UnitsOut)
@router.get(_UNITS_PATHS[1], response_model=UnitsOut, include_in_schema=False)
def get_units(user: CurrentUser) -> UnitsOut:
    """The units this user reads distance, pace and weight in.

    One preference for every surface: the dashboard and the iOS app follow it,
    and the coach reads it to write and talk in the athlete's units. Display
    only; the API itself always speaks metric.
    """
    return UnitsOut(units=user.units, updated_at=user.units_updated_at)


@router.put(_UNITS_PATHS[0], response_model=UnitsOut)
@router.put(_UNITS_PATHS[1], response_model=UnitsOut, include_in_schema=False)
def put_units(body: UnitsUpdate, db: DbSession, user: CurrentUser) -> UnitsOut:
    """Set the preference.

    Unlike data consent, the vocabulary is closed: an unknown value is a 422,
    because there is nothing sensible to do with a unit system no client can
    render. `updatedAt` moves only when the value changes, so a client that
    re-sends its current choice doesn't look like a fresh decision.
    """
    if user.units != body.units or user.units_updated_at is None:
        user.units = body.units
        user.units_updated_at = func.now()
        db.commit()
        db.refresh(user)
    return UnitsOut(units=user.units, updated_at=user.units_updated_at)


@router.get(_WEEK_START_PATHS[0], response_model=WeekStartOut)
@router.get(_WEEK_START_PATHS[1], response_model=WeekStartOut, include_in_schema=False)
def get_week_start(user: CurrentUser) -> WeekStartOut:
    """The day this user's calendar weeks start on.

    Display only: the dashboard calendar follows it. null means never chosen,
    which clients read as Monday.
    """
    return WeekStartOut(week_start=user.week_start, updated_at=user.week_start_updated_at)


@router.put(_WEEK_START_PATHS[0], response_model=WeekStartOut)
@router.put(_WEEK_START_PATHS[1], response_model=WeekStartOut, include_in_schema=False)
def put_week_start(body: WeekStartUpdate, db: DbSession, user: CurrentUser) -> WeekStartOut:
    """Set the preference.

    Same contract as units: a closed vocabulary (anything else is a 422), and
    `updatedAt` moves only when the value changes.
    """
    if user.week_start != body.week_start or user.week_start_updated_at is None:
        user.week_start = body.week_start
        user.week_start_updated_at = func.now()
        db.commit()
        db.refresh(user)
    return WeekStartOut(week_start=user.week_start, updated_at=user.week_start_updated_at)


def _timezone_out(user) -> TimezoneOut:
    return TimezoneOut(timezone=user.timezone, updated_at=user.timezone_updated_at, today=today_for(user))


@router.get(_TIMEZONE_PATHS[0], response_model=TimezoneOut)
@router.get(_TIMEZONE_PATHS[1], response_model=TimezoneOut, include_in_schema=False)
def get_timezone(user: CurrentUser) -> TimezoneOut:
    """Where this athlete lives, as an IANA zone name, and what day it is there.

    Not a display preference: it decides which calendar day a planned session,
    a workout that names no zone of its own, and "today" belong to
    (app/local_day.py). null means never set, which counts days in UTC. The
    coach reads `today` here, since its own clock is the server's.
    """
    return _timezone_out(user)


@router.put(_TIMEZONE_PATHS[0], response_model=TimezoneOut)
@router.put(_TIMEZONE_PATHS[1], response_model=TimezoneOut, include_in_schema=False)
def put_timezone(body: TimezoneUpdate, db: DbSession, user: CurrentUser) -> TimezoneOut:
    """Set the athlete's zone, or clear it with `timezone: null`.

    A name the server's zone database does not have is a 422, like an unknown
    unit system. `updatedAt` moves only when the value changes. Nothing
    stored is rewritten: days are worked out when they are read, so the
    calendar, plan progress and the summaries follow at once, in both
    directions.
    """
    if user.timezone != body.timezone or user.timezone_updated_at is None:
        user.timezone = body.timezone
        user.timezone_updated_at = func.now()
        db.commit()
        db.refresh(user)
    return _timezone_out(user)


def _strength_app_out(user) -> StrengthAppOut:
    return StrengthAppOut(strength_app=user.strength_app, updated_at=user.strength_app_updated_at)


@router.get(_STRENGTH_APP_PATHS[0], response_model=StrengthAppOut)
@router.get(_STRENGTH_APP_PATHS[1], response_model=StrengthAppOut, include_in_schema=False)
def get_strength_app(user: CurrentUser) -> StrengthAppOut:
    """The app this athlete logs strength training in (app/strength_apps.py).

    For the phone and the dashboard. The coach is told through the plan
    context (`strength_app`, `strength_hint`), the call it makes first, so
    this pair is not open to a coach token.
    """
    return _strength_app_out(user)


@router.put(_STRENGTH_APP_PATHS[0], response_model=StrengthAppOut)
@router.put(_STRENGTH_APP_PATHS[1], response_model=StrengthAppOut, include_in_schema=False)
def put_strength_app(body: StrengthAppUpdate, db: DbSession, user: CurrentUser) -> StrengthAppOut:
    """Set the app, or say none of them with `strengthApp: null`.

    Same contract as units: an app the server does not list is a 422, and
    `updatedAt` moves only when the value changes. The first choice stamps
    it, null included, which is how "chose none" differs from "never chose".
    """
    if user.strength_app != body.strength_app or user.strength_app_updated_at is None:
        user.strength_app = body.strength_app
        user.strength_app_updated_at = func.now()
        db.commit()
        db.refresh(user)
    return _strength_app_out(user)


class KindCoverage(_CamelModel):
    kind: str
    # Both null when nothing of this kind has ever arrived.
    first_day: date | None
    last_day: date | None
    recent_days: int


class DataCoverageOut(_CamelModel):
    # The athlete's own today, and how many days back from it (itself
    # included) `recentDays` counts over.
    today: date
    window_days: int
    kinds: list[KindCoverage]


@router.get(_DATA_COVERAGE_PATHS[0], response_model=DataCoverageOut)
@router.get(_DATA_COVERAGE_PATHS[1], response_model=DataCoverageOut, include_in_schema=False)
def get_data_coverage(db: DbSession, user: CurrentUser) -> DataCoverageOut:
    """Per kind of data: the first day, the last day, and on how many of the
    last 30 days any arrived (app/data_coverage.py).

    It states days and judges nothing: a gap can be a permission, a watch that
    stayed at home or something the athlete never tracks, and the server
    cannot tell which. Not for the coach, who is told about each figure where
    it reads it.
    """
    today = today_for(user)
    return DataCoverageOut(
        today=today,
        window_days=WINDOW_DAYS,
        kinds=[KindCoverage.model_validate(c) for c in coverage(db, user.id, athlete_zone(user), today)],
    )
