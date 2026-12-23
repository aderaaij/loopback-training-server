"""Admin endpoints (the dashboard Users + System screens).

User management mirrors the `app.cli` verbs (list-users / create-user /
set-password) plus deactivate/reactivate and delete, invitation links
(app/invites.py), per-user token inspection/revoke, the auth-events activity
feed, and system status (backups, DB size). camelCase
on the wire like the auth router. Every route is guarded by the router-level
admin dependency.
"""

import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic.alias_generators import to_camel
from sqlalchemy import delete, func, inspect, or_, select, text
from sqlalchemy.exc import IntegrityError

from app import invites, oauth, pairing
from app.account_lock import hold_account, hold_session
from app.auth import CurrentAdmin, get_current_admin
from app.auth_events import record_auth_event
from app.backup import BackupError, run_backup
from app.config import get_settings
from app.data_consent import DEFAULT_DOMAINS
from app.database import DbSession
from app.hashing import hash_for_member
from app.models.api_token import ApiToken
from app.models.auth_event import AuthEvent
from app.models.health_metrics import DailyHealthMetrics
from app.models.invite import Invite
from app.models.user import User
from app.models.workout import Workout
from app.version import __version__

router = APIRouter(dependencies=[Depends(get_current_admin)])

_ROLES = ("user", "admin")


class _CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)


class AdminUserOut(_CamelModel):
    id: uuid.UUID
    username: str
    display_name: str
    role: str
    is_active: bool
    # Can be looked at and not changed (app/read_only.py).
    read_only: bool = False
    token_count: int
    # Max last_used_at across the user's tokens; null = never used a token.
    last_seen_at: datetime | None
    # Sync freshness — metadata only (timestamps, never content): when the last
    # workout ROW arrived (created_at, i.e. "is the iPhone still syncing"), and
    # the most recent day with health metrics.
    last_workout_sync_at: datetime | None = None
    last_health_date: date | None = None
    # How many workouts the account holds: what the dashboard names before it
    # deletes an account. A number, never content. Like the two above, only
    # the list fills it in.
    workout_count: int = 0
    # Which data categories this user shares with the coach. Both stamps null =
    # the app has never reported, so the permissive default is in force —
    # the state worth seeing, since a failed push is otherwise silent.
    data_consent: list[str] = Field(default_factory=list)
    data_consent_updated_at: datetime | None = None
    data_consent_reported_at: datetime | None = None


class AdminTokenOut(_CamelModel):
    id: uuid.UUID
    name: str
    created_at: datetime
    last_used_at: datetime | None
    last_user_agent: str | None
    expires_at: datetime | None
    scope: str


class AuthEventOut(_CamelModel):
    id: uuid.UUID
    event: str
    username: str | None
    actor_username: str | None
    ip: str | None
    detail: dict[str, Any] | None
    created_at: datetime


class BackupStatus(_CamelModel):
    file: str
    size_bytes: int
    completed_at: datetime


class SystemStatus(_CamelModel):
    app_version: str
    backup: BackupStatus | None
    backup_count: int
    db_size_bytes: int
    migration_head: str | None
    counts: dict[str, int]


class CreateUserRequest(_CamelModel):
    username: str
    password: str = Field(min_length=8)
    display_name: str | None = None
    role: str = "user"
    # Usually set afterwards with a PATCH: an account that is read-only from
    # the start can never be given any data.
    read_only: bool = False

    @field_validator("username")
    @classmethod
    def _normalize_username(cls, v: str) -> str:
        v = v.strip().lower()
        if not (1 <= len(v) <= 32) or any(c.isspace() for c in v):
            raise ValueError("username must be 1-32 characters with no whitespace")
        return v

    @field_validator("role")
    @classmethod
    def _check_role(cls, v: str) -> str:
        if v not in _ROLES:
            raise ValueError(f"role must be one of {_ROLES}")
        return v


class ResetPasswordRequest(_CamelModel):
    password: str = Field(min_length=8)


class UpdateUserRequest(_CamelModel):
    is_active: bool | None = None
    read_only: bool | None = None


def _refuse_read_only_admin(role: str) -> None:
    # Every admin route changes something or guards something that does, so
    # a read-only admin could do nothing, including undo this.
    if role == "admin":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="An admin account cannot be read-only")


def _token_stats(db: DbSession, user_id: uuid.UUID) -> tuple[int, datetime | None]:
    return db.execute(
        select(func.count(ApiToken.id), func.max(ApiToken.last_used_at)).where(ApiToken.user_id == user_id)
    ).one()


def _to_out(user: User, token_count: int, last_seen_at: datetime | None) -> AdminUserOut:
    return AdminUserOut(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        role=user.role,
        is_active=user.is_active,
        read_only=user.read_only,
        token_count=token_count,
        last_seen_at=last_seen_at,
        data_consent=list(user.data_consent or DEFAULT_DOMAINS),
        data_consent_updated_at=user.data_consent_updated_at,
        data_consent_reported_at=user.data_consent_reported_at,
    )


def _get_user_or_404(db: DbSession, user_id: uuid.UUID) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


def _lock_admins_and(db: DbSession, user_id: uuid.UUID) -> None:
    """Hold every admin's row, and `user_id`'s, until this request commits.

    Nobody can deactivate themselves, which is what keeps one admin in place.
    Two admins deactivating each other at the same moment got round that: each
    request saw the other still active, and the server was left without an
    admin and, with a password still set, without first-run setup. With the
    rows held the second request waits and then sees what the first one did:
    the session's copies are read again. In one order, so that two requests
    never wait for each other.
    """
    db.execute(
        select(User)
        .where(or_(User.id == user_id, User.role == "admin"))
        .order_by(User.id)
        .with_for_update(key_share=True)
        .execution_options(populate_existing=True)
    ).all()


@router.get("/users", response_model=list[AdminUserOut])
def list_users(db: DbSession) -> list[AdminUserOut]:
    rows = db.execute(
        select(User, func.count(ApiToken.id), func.max(ApiToken.last_used_at))
        .outerjoin(ApiToken, ApiToken.user_id == User.id)
        .group_by(User.id)
        .order_by(User.created_at)
    ).all()
    # Separate aggregates (not joins) — joining three one-to-many tables at
    # once would fan out the token stats.
    workouts = {
        user_id: (latest, count)
        for user_id, latest, count in db.execute(
            select(Workout.user_id, func.max(Workout.created_at), func.count(Workout.id)).group_by(Workout.user_id)
        ).all()
    }
    health_date = dict(
        db.execute(
            select(DailyHealthMetrics.user_id, func.max(DailyHealthMetrics.date)).group_by(
                DailyHealthMetrics.user_id
            )
        ).all()
    )
    out = []
    for user, count, seen in rows:
        row = _to_out(user, count, seen)
        row.last_workout_sync_at, row.workout_count = workouts.get(user.id, (None, 0))
        row.last_health_date = health_date.get(user.id)
        out.append(row)
    return out


@router.post("/users", response_model=AdminUserOut, status_code=status.HTTP_201_CREATED)
def create_user(body: CreateUserRequest, request: Request, admin: CurrentAdmin, db: DbSession) -> AdminUserOut:
    if db.scalar(select(User).where(User.username == body.username)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username already exists")
    if body.read_only:
        _refuse_read_only_admin(body.role)
    password_hash = hash_for_member(db, body.password)
    # An account made by a session that a password change is closing would
    # outlive it, and might be an admin's.
    hold_session(db, request, admin)
    user = User(
        username=body.username,
        display_name=(body.display_name or "").strip() or body.username,
        role=body.role,
        password_hash=password_hash,
        read_only=body.read_only,
    )
    db.add(user)
    try:
        db.flush()  # assign user.id so the event row can reference it
    except IntegrityError:
        # Someone took the name between the look above and here.
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username already exists") from None
    record_auth_event(
        db, "user_created", username=user.username, user_id=user.id, actor_user_id=admin.id,
        detail={"role": user.role, **({"read_only": True} if user.read_only else {})},
    )
    db.refresh(user)
    out = _to_out(user, 0, None)
    db.commit()
    return out


@router.post("/users/{user_id}/password", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(
    user_id: uuid.UUID, body: ResetPasswordRequest, request: Request, admin: CurrentAdmin, db: DbSession
) -> None:
    _get_user_or_404(db, user_id)
    password_hash = hash_for_member(db, body.password)
    hold_session(db, request, admin, and_account=user_id)
    user = _get_user_or_404(db, user_id)
    user.password_hash = password_hash
    # A reset leaves tokens alone, but a code made before it would still sign
    # a new phone in after it, an invitation made before it would still make
    # an account, and an assistant approved before it would still get in.
    pairing.forget(db, user.id)
    invites.forget(db, user.id)
    oauth.forget(db, user.id)
    record_auth_event(db, "password_reset", username=user.username, user_id=user.id, actor_user_id=admin.id)
    db.commit()


@router.patch("/users/{user_id}", response_model=AdminUserOut)
def update_user(user_id: uuid.UUID, body: UpdateUserRequest, admin: CurrentAdmin, db: DbSession) -> AdminUserOut:
    user = _get_user_or_404(db, user_id)
    if body.is_active is False:
        _lock_admins_and(db, user.id)
        if not admin.is_active:
            # Another admin deactivated this one while the request waited.
            # The answer their next request gets anyway.
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User is inactive")
    if body.is_active is not None and body.is_active != user.is_active:
        if not body.is_active:
            if user.id == admin.id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST, detail="You cannot deactivate your own account"
                )
            hold_account(db, user.id)
            # The UI promises "devices stop authenticating immediately" — auth
            # already rejects inactive users, deleting the rows keeps /me tidy.
            db.execute(delete(ApiToken).where(ApiToken.user_id == user.id))
            pairing.forget(db, user.id)
            invites.forget(db, user.id)
            oauth.forget(db, user.id)
        record_auth_event(
            db,
            "user_deactivated" if not body.is_active else "user_reactivated",
            username=user.username,
            user_id=user.id,
            actor_user_id=admin.id,
        )
        user.is_active = body.is_active
    if body.read_only is not None and body.read_only != user.read_only:
        if body.read_only:
            _refuse_read_only_admin(user.role)
        record_auth_event(
            db,
            "user_read_only_on" if body.read_only else "user_read_only_off",
            username=user.username,
            user_id=user.id,
            actor_user_id=admin.id,
        )
        user.read_only = body.read_only
    db.commit()
    count, seen = _token_stats(db, user.id)
    return _to_out(user, count, seen)


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: uuid.UUID, admin: CurrentAdmin, db: DbSession) -> None:
    """Remove an account for good, with everything stored for it.

    Only an account that was deactivated first. Deactivating is the step that
    can be taken back, and it has already signed every device out, so no phone
    is uploading into the rows while they go. It also means an admin cannot
    delete the account they are signed in with, though that gets its own
    answer below.

    The database does the removing. Every table that holds an athlete's data
    points at `users` with ON DELETE CASCADE, and the audit trail keeps its
    rows with the name as text (SET NULL): `test_user_delete.py` fails when a
    new table has a link that would refuse the delete instead. Deleting an
    admin takes the invitations they made with them (`invites.created_by`).

    Backups made earlier still hold the account until they are rotated out.
    """
    user = _get_user_or_404(db, user_id)
    if user.id == admin.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="You cannot delete your own account")
    if user.is_active:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Deactivate the account first")
    workout_count = db.scalar(select(func.count(Workout.id)).where(Workout.user_id == user.id)) or 0
    # No user_id on the event: the row it would point at is gone a line later.
    record_auth_event(
        db, "user_deleted", username=user.username, actor_user_id=admin.id,
        detail={"role": user.role, "workouts": workout_count},
    )
    # A statement, not db.delete(user): the session would first load the
    # account's tokens to delete them one by one, which the cascade does anyway.
    db.execute(delete(User).where(User.id == user.id))
    db.commit()


# ── per-user tokens ──


@router.get("/users/{user_id}/tokens", response_model=list[AdminTokenOut])
def list_user_tokens(user_id: uuid.UUID, db: DbSession) -> list[AdminTokenOut]:
    _get_user_or_404(db, user_id)
    tokens = db.scalars(
        select(ApiToken).where(ApiToken.user_id == user_id).order_by(ApiToken.created_at)
    ).all()
    return [AdminTokenOut.model_validate(t) for t in tokens]


@router.delete("/users/{user_id}/tokens/{token_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_user_token(user_id: uuid.UUID, token_id: uuid.UUID, admin: CurrentAdmin, db: DbSession) -> None:
    user = _get_user_or_404(db, user_id)
    token = db.get(ApiToken, token_id)
    if token is None or token.user_id != user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Token not found")
    record_auth_event(
        db, "token_revoked", username=user.username, user_id=user.id, actor_user_id=admin.id,
        detail={"name": token.name},
    )
    db.delete(token)
    db.commit()


# ── invitations (app/invites.py) ──


class InviteOut(_CamelModel):
    id: uuid.UUID
    # Who it is for, as the admin who made it wrote down. Null when they did not.
    display_name: str | None
    # Username of the admin who made it.
    created_by: str
    created_at: datetime
    expires_at: datetime


class CreatedInviteOut(InviteOut):
    # Shown exactly once, inside the link the dashboard builds from it.
    code: str


class CreateInviteRequest(_CamelModel):
    display_name: str | None = None


def _invite_detail(row: Invite) -> dict[str, Any] | None:
    return {"for": row.display_name} if row.display_name else None


@router.get("/invites", response_model=list[InviteOut])
def list_invites(db: DbSession) -> list[InviteOut]:
    """The invitations that can still be used. Reads only: the ones that ran
    out are cleared away when the next one is made."""
    return [
        InviteOut(
            id=row.id,
            display_name=row.display_name,
            created_by=maker.username,
            created_at=row.created_at,
            expires_at=row.expires_at,
        )
        for row, maker in invites.waiting(db)
    ]


@router.post("/invites", response_model=CreatedInviteOut, status_code=status.HTTP_201_CREATED)
def create_invite(body: CreateInviteRequest, request: Request, admin: CurrentAdmin, db: DbSession) -> CreatedInviteOut:
    hold_session(db, request, admin)
    row, code = invites.create(db, admin, body.display_name)
    record_auth_event(db, "invite_created", actor_user_id=admin.id, detail=_invite_detail(row))
    db.flush()
    db.refresh(row)
    response = CreatedInviteOut(
        id=row.id,
        display_name=row.display_name,
        created_by=admin.username,
        created_at=row.created_at,
        expires_at=row.expires_at,
        code=code,
    )
    db.commit()
    return response


@router.delete("/invites/{invite_id}", status_code=status.HTTP_204_NO_CONTENT)
def withdraw_invite(invite_id: uuid.UUID, admin: CurrentAdmin, db: DbSession) -> None:
    row = invites.withdraw(db, invite_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invitation not found")
    record_auth_event(db, "invite_withdrawn", actor_user_id=admin.id, detail=_invite_detail(row))
    db.commit()


# ── activity feed ──

_EVENT_RETENTION = timedelta(days=365)


@router.get("/events", response_model=list[AuthEventOut])
def list_events(db: DbSession, limit: int = 50) -> list[AuthEventOut]:
    limit = max(1, min(limit, 200))
    # Opportunistic retention: pruning here (not on the login hot path) keeps
    # the table bounded without a timer.
    db.execute(delete(AuthEvent).where(AuthEvent.created_at < datetime.now(timezone.utc) - _EVENT_RETENTION))
    db.commit()
    actor = select(User.username).where(User.id == AuthEvent.actor_user_id).scalar_subquery()
    rows = db.execute(
        select(AuthEvent, actor.label("actor_username")).order_by(AuthEvent.created_at.desc()).limit(limit)
    ).all()
    return [
        AuthEventOut(
            id=e.id,
            event=e.event,
            username=e.username,
            actor_username=actor_name,
            ip=e.ip,
            detail=e.detail,
            created_at=e.created_at,
        )
        for e, actor_name in rows
    ]


# ── system status ──


@router.get("/system", response_model=SystemStatus)
def system_status(db: DbSession) -> SystemStatus:
    backup: BackupStatus | None = None
    backup_count = 0
    backup_dir = Path(get_settings().backup_dir)
    if backup_dir.is_dir():
        dumps = sorted(backup_dir.glob("training-api-*.sql.gz"))
        backup_count = len(dumps)
        if dumps:
            latest = dumps[-1]  # timestamped names sort chronologically
            stat = latest.stat()
            backup = BackupStatus(
                file=latest.name,
                size_bytes=stat.st_size,
                completed_at=datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc),
            )
    db_size = db.scalar(text("SELECT pg_database_size(current_database())")) or 0
    # alembic_version is absent when the schema was built by create_all (tests);
    # check first so the raw query can't poison the session's transaction.
    migration_head = None
    if inspect(db.get_bind()).has_table("alembic_version"):
        migration_head = db.scalar(text("SELECT version_num FROM alembic_version"))
    counts = {
        "users": db.scalar(select(func.count(User.id))) or 0,
        "workouts": db.scalar(select(func.count(Workout.id))) or 0,
        "healthDays": db.scalar(select(func.count(DailyHealthMetrics.id))) or 0,
        "authEvents": db.scalar(select(func.count(AuthEvent.id))) or 0,
    }
    return SystemStatus(
        app_version=__version__,
        backup=backup,
        backup_count=backup_count,
        db_size_bytes=db_size,
        migration_head=migration_head,
        counts=counts,
    )


@router.post("/backup", response_model=BackupStatus)
def backup_now(admin: CurrentAdmin) -> BackupStatus:
    """The System screen's "Back up now". Sync route = runs in the threadpool,
    so a slow pg_dump doesn't block the event loop. Works even with the
    scheduler disabled — an explicit admin action."""
    try:
        path = run_backup(f"manual by {admin.username}")
    except BackupError as e:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))
    stat = path.stat()
    return BackupStatus(
        file=path.name,
        size_bytes=stat.st_size,
        completed_at=datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc),
    )
