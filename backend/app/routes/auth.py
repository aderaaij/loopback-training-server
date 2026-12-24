"""Authentication endpoints.

Mounted at /api/auth WITHOUT a router-level auth dependency: `login`, first-run
setup, trading in a pairing code and joining with an invitation are public,
while everything else enforces auth via the CurrentUser parameter.
"""

import time
import uuid
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic.alias_generators import to_camel
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app import invites, oauth, pairing
from app.account_lock import hold_account, hold_session
from app.auth import CurrentUser, security
from app.auth_events import client_ip, record_auth_event
from app.database import DbSession, _get_db
from app.garmin_watch import only_garmin
from app.hashing import check_encodable, hash_for_member, login_lane, verify_for_member
from app.models.api_token import ApiToken
from app.models.user import User
from app.rate_limit import account_key, client_key, limiter, site_key
from app.routes.actions import settle
from app.schemas.bounds import AwareInstant
from app.security import generate_token, hash_token, verify_password
from app.token_scope import FULL, WATCH

router = APIRouter()


class _CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)


class LoginRequest(_CamelModel):
    username: str
    password: str
    device_name: str | None = Field(default=None)


class UserOut(_CamelModel):
    id: uuid.UUID
    username: str
    display_name: str
    role: str
    # The account can be looked at and not changed (app/read_only.py); the
    # dashboard says so on every screen.
    read_only: bool = False


class LoginResponse(_CamelModel):
    token: str
    token_id: uuid.UUID  # this session's token id — for revoke-on-logout
    user: UserOut


class TokenOut(_CamelModel):
    id: uuid.UUID
    name: str
    created_at: datetime
    last_used_at: datetime | None
    last_user_agent: str | None
    expires_at: datetime | None
    # "full", "coach" or "watch" (app/token_scope.py).
    scope: str


class MeResponse(_CamelModel):
    user: UserOut
    tokens: list[TokenOut]


class ChangePasswordRequest(_CamelModel):
    current_password: str
    new_password: str = Field(min_length=8)


class ChangePasswordResponse(_CamelModel):
    # Other sessions signed out by the change (this one stays valid).
    revoked_tokens: int


class MintTokenRequest(_CamelModel):
    name: str
    expires_at: AwareInstant | None = None
    # "coach" for a token that is going into an assistant: it can do what the
    # coach's tools do and nothing else (app/token_scope.py). The default is
    # what this endpoint has always made.
    # "watch" is for the Loopback app on a Garmin watch: its two reads only.
    scope: Literal["full", "coach", "watch"] = FULL

    @field_validator("name")
    @classmethod
    def _name_not_blank(cls, v: str) -> str:
        v = v.strip()
        if not (1 <= len(v) <= 100):
            raise ValueError("name must be 1-100 characters")
        return v


class MintTokenResponse(_CamelModel):
    token: str  # shown exactly once, same rule as login
    token_id: uuid.UUID


@router.post("/login", response_model=LoginResponse)
# The one nearest the function is counted first, and a request it refuses is not
# counted by the other: one noisy network cannot use up its neighbours' share.
@limiter.limit("20/minute", key_func=site_key)
@limiter.limit("5/minute")
async def login(request: Request, body: LoginRequest, db: Annotated[Session, Depends(_get_db)]) -> LoginResponse:
    # On the login's own threads, so that neither this request nor the ones
    # waiting behind it keep a thread or a connection from anyone else
    # (app/hashing.py). The session has no connection until it is used there.
    check_encodable(body.password)
    return await login_lane(client_key(request)).run_async(_login, request, body, db)


def _login(request: Request, body: LoginRequest, db: Session) -> LoginResponse:
    username = body.username.strip().lower()
    user = db.scalar(select(User).where(User.username == username))
    # One indistinguishable failure for unknown user / wrong password / disabled
    # login / inactive account — never reveal which, by the time it takes
    # either: the password is checked first, whatever there is to check.
    user_id, checked = (user.id, user.password_hash) if user is not None else (None, None)
    db.rollback()  # hands the connection back while the hash is worked out
    right = verify_password(checked, body.password)
    if right:
        # The account may have been given another password, or been shut, since
        # it was read (app/account_lock.py).
        user = hold_account(db, user_id)
    if not right or user is None or not user.is_active or user.password_hash != checked:
        record_auth_event(db, "login_failed", username=username, ip=client_ip(request), commit=True)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password")

    raw = generate_token()
    token = ApiToken(user_id=user.id, token_hash=hash_token(raw), name=(body.device_name or "").strip()[:100])
    db.add(token)
    record_auth_event(
        db, "login_success", username=username, user_id=user.id, ip=client_ip(request),
        detail={"device": token.name} if token.name else None,
    )
    return _signed_in(db, user, token, raw)


def _signed_in(db: Session, user: User, token: ApiToken, raw: str) -> LoginResponse:
    """Commit a new session and give its answer, which is written first: once
    committed, a password change may delete the token before it is read back."""
    db.flush()
    response = LoginResponse(token=raw, token_id=token.id, user=UserOut.model_validate(user))
    db.commit()
    return response


# ── first-run setup ──
#
# A fresh install has no admin password, so the login form is dead on arrival.
# These two unauthenticated endpoints let the SPA detect that state and create
# the admin account in the browser; they hard-close the moment a passworded
# admin exists. Deliberately never 401 (the SPA wipes its token on any 401).


class SetupStatusResponse(_CamelModel):
    required: bool


class SetupRequest(_CamelModel):
    username: str = "admin"
    password: str = Field(min_length=8)
    display_name: str | None = None

    @field_validator("username")
    @classmethod
    def _normalize_username(cls, v: str) -> str:
        v = v.strip().lower()
        if not (1 <= len(v) <= 32) or any(c.isspace() for c in v):
            raise ValueError("username must be 1-32 characters with no whitespace")
        return v


_SETUP_LOCK_KEY = 0x4C6F6F70  # "Loop" — pg advisory lock serializing setup


def _setup_required(db: Session) -> bool:
    # True iff no admin has a password — active or not. A deactivated-but-
    # passworded admin must NOT reopen setup (that install has data; lockout
    # recovery is the CLI, not an open network endpoint).
    return db.scalar(select(User.id).where(User.role == "admin", User.password_hash.is_not(None)).limit(1)) is None


@router.get("/setup", response_model=SetupStatusResponse)
def setup_status(db: DbSession) -> SetupStatusResponse:
    return SetupStatusResponse(required=_setup_required(db))


@router.post("/setup", response_model=LoginResponse)
@limiter.limit("5/minute")
def setup(request: Request, body: SetupRequest, db: DbSession) -> LoginResponse:
    done = HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Setup has already been completed")
    if not _setup_required(db):
        raise done
    # Before the lock, which is not to be held for as long as this takes.
    password_hash = hash_for_member(db, body.password)
    # The advisory xact lock (released on commit/rollback) serializes
    # concurrent attempts, so the check + create below can't double-run.
    db.execute(select(func.pg_advisory_xact_lock(_SETUP_LOCK_KEY)))
    if not _setup_required(db):
        raise done

    display = (body.display_name or "").strip()
    user = db.scalar(select(User).where(User.username == body.username))
    if user is None:
        user = User(
            username=body.username,
            display_name=display or body.username,
            role="admin",
            password_hash=password_hash,
        )
        db.add(user)
        db.flush()  # assign user.id for the token + event rows
    elif user.password_hash is None:
        # Claim the seeded/bootstrap admin: set password, promote, reactivate.
        user.password_hash = password_hash
        user.role = "admin"
        user.is_active = True
        if display:
            user.display_name = display
    else:
        # A passworded (non-admin) account with that name exists — setup must
        # not hijack it.
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username already exists")

    raw = generate_token()
    token = ApiToken(user_id=user.id, token_hash=hash_token(raw), name="Web dashboard")
    db.add(token)
    record_auth_event(db, "setup_completed", username=user.username, user_id=user.id, ip=client_ip(request))
    return _signed_in(db, user, token, raw)


@router.get("/me", response_model=MeResponse)
def me(request: Request, user: CurrentUser, db: DbSession) -> MeResponse:
    query = select(ApiToken).where(ApiToken.user_id == user.id)
    if user.read_only:
        # Everyone who signs in shares this account. Each sees their own
        # session and not the devices of the others.
        query = query.where(ApiToken.id == request.state.token_id)
    tokens = db.scalars(query.order_by(ApiToken.created_at)).all()
    return MeResponse(user=UserOut.model_validate(user), tokens=[TokenOut.model_validate(t) for t in tokens])


@router.post("/password", response_model=ChangePasswordResponse)
# A stolen session must not be able to try them all, from however many addresses
# or with however many tokens it makes itself.
@limiter.limit("10/minute", key_func=account_key)
def change_password(
    request: Request,
    body: ChangePasswordRequest,
    user: CurrentUser,
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],
) -> ChangePasswordResponse:
    # 400 (not 401) on a wrong current password — the SPA treats any 401 as
    # "token dead" and would log the whole session out.
    checked = user.password_hash
    if not verify_for_member(db, checked, body.current_password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")
    password_hash = hash_for_member(db, body.new_password)
    # From here nothing else makes a token for this account (app/account_lock.py).
    hold_session(db, request, user)
    if user.password_hash != checked:  # changed from another session meanwhile
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")
    user.password_hash = password_hash
    result = db.execute(
        delete(ApiToken).where(
            ApiToken.user_id == user.id, ApiToken.token_hash != hash_token(credentials.credentials)
        )
    )
    # A code someone made before the change would sign a phone in after it,
    # an invitation they made would give them an account, and an assistant
    # they approved would get its token.
    pairing.forget(db, user.id)
    invites.forget(db, user.id)
    oauth.forget(db, user.id)
    record_auth_event(
        db, "password_changed", username=user.username, user_id=user.id, actor_user_id=user.id,
        detail={"revoked_tokens": result.rowcount},
    )
    db.commit()
    return ChangePasswordResponse(revoked_tokens=result.rowcount)


@router.post("/tokens", response_model=MintTokenResponse, status_code=status.HTTP_201_CREATED)
def mint_token(request: Request, body: MintTokenRequest, user: CurrentUser, db: DbSession) -> MintTokenResponse:
    hold_session(db, request, user)
    raw = generate_token()
    token = ApiToken(
        user_id=user.id, token_hash=hash_token(raw), name=body.name, expires_at=body.expires_at, scope=body.scope
    )
    db.add(token)
    record_auth_event(
        db, "token_created", username=user.username, user_id=user.id, actor_user_id=user.id,
        detail={"name": body.name, **({"scope": body.scope} if body.scope != FULL else {})},
    )
    db.flush()
    if body.scope == WATCH and only_garmin(db, user):
        # Edits and deletes from before the watch was connected waited for a
        # phone that is not there.
        settle(db, user)
    response = MintTokenResponse(token=raw, token_id=token.id)
    db.commit()
    return response


@router.delete("/tokens/{token_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_token(token_id: uuid.UUID, user: CurrentUser, db: DbSession) -> None:
    token = db.get(ApiToken, token_id)
    if token is None or token.user_id != user.id:
        # 404 (not 403) so one user can't probe another's token ids.
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Token not found")
    record_auth_event(
        db, "token_revoked", username=user.username, user_id=user.id, actor_user_id=user.id,
        detail={"name": token.name},
    )
    db.delete(token)
    db.commit()


# ── connecting the phone app with a QR code (app/pairing.py) ──


class PairingCodeResponse(_CamelModel):
    id: uuid.UUID  # for asking what became of the code
    code: str  # shown exactly once, inside the QR code
    expires_at: datetime
    # Seconds left, for a countdown that does not depend on the browser's
    # clock agreeing with the server's.
    expires_in: int


class PairingStatusResponse(_CamelModel):
    status: Literal["waiting", "connected", "expired"]
    # The name the phone gave for itself, once one has connected.
    device_name: str | None
    expires_at: datetime


class RedeemPairingRequest(_CamelModel):
    # No limits declared here on purpose: what is not shaped like a code is
    # refused in pairing.redeem with the same 401 as a wrong one. A 422 would
    # quote the value back, and until app/request_errors.py it failed as a
    # 500 on text that cannot be encoded (half a surrogate pair).
    code: str
    device_name: str | None = Field(default=None)

    @field_validator("device_name")
    @classmethod
    def _storable(cls, v: str | None) -> str | None:
        # The name is text from a stranger that ends up in two columns.
        # Control characters and halves of a surrogate pair are dropped: the
        # database refuses some of them, which would turn a request with a
        # made-up code into a 500.
        return None if v is None else "".join(ch for ch in v if ch.isprintable())


# A code that is no longer good is usually someone scanning one that ran out,
# once. It can also be someone sending made-up codes for as long as the rate
# limit lets them, and ten lines a minute would push everything else off the
# admin's feed. So one event per address per window, kept in this process:
# the same trade as the token_rejected throttle in app/auth.py. Pairing codes
# and invitations each keep their own count, so one does not hide the other.
_REFUSED_CODE_WINDOW_S = 600.0
_pairing_failed_last: dict[str, float] = {}
_invite_failed_last: dict[str, float] = {}


def _record_refused_code(db: Session, request: Request, event: str, last_seen: dict[str, float]) -> None:
    ip = client_ip(request)
    key = client_key(request)
    now = time.monotonic()
    last = last_seen.get(key)
    if last is not None and now - last < _REFUSED_CODE_WINDOW_S:
        return
    if len(last_seen) > 1024:  # bound the map under a many-address flood
        last_seen.clear()
    last_seen[key] = now
    record_auth_event(db, event, ip=ip, commit=True)


def _record_pairing_failed(db: Session, request: Request) -> None:
    _record_refused_code(db, request, "pairing_failed", _pairing_failed_last)


@router.post("/pairing", response_model=PairingCodeResponse, status_code=status.HTTP_201_CREATED)
def create_pairing_code(request: Request, user: CurrentUser, db: DbSession) -> PairingCodeResponse:
    if user.role == "admin":
        # The same answer the coach's sign-in gives: the phone would upload
        # an athlete's data to an account that has no athlete screens.
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="An admin account has no training data. Sign in as the athlete to connect the phone app.",
        )
    hold_session(db, request, user)
    row, code = pairing.create(db, user)
    response = PairingCodeResponse(
        id=row.id, code=code, expires_at=row.expires_at, expires_in=int(pairing.CODE_TTL.total_seconds())
    )
    db.commit()
    return response


@router.get("/pairing/{pairing_id}", response_model=PairingStatusResponse)
def pairing_status(pairing_id: uuid.UUID, user: CurrentUser, db: DbSession) -> PairingStatusResponse:
    row = pairing.find(db, pairing_id, user)
    if row is None:
        # 404 for someone else's code as well, so ids cannot be probed.
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pairing code not found")
    return PairingStatusResponse(status=pairing.status_of(row), device_name=row.device_name, expires_at=row.expires_at)


@router.post("/pairing/redeem", response_model=LoginResponse)
@limiter.limit("10/minute")
def redeem_pairing_code(request: Request, body: RedeemPairingRequest, db: DbSession) -> LoginResponse:
    result = pairing.redeem(db, body.code, body.device_name)
    if result is None:
        # One answer for a code that never existed, was used, ran out, or
        # belongs to an account that has since been deactivated.
        _record_pairing_failed(db, request)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="This code has expired or was already used")
    user, token, raw = result
    record_auth_event(
        db, "login_success", username=user.username, user_id=user.id, ip=client_ip(request),
        detail={"device": token.name, "method": "pairing"},
    )
    return _signed_in(db, user, token, raw)


# ── joining with an invitation link (app/invites.py) ──


class InviteCodeRequest(_CamelModel):
    # No limits declared, for the reason given at RedeemPairingRequest: what
    # is not shaped like a code is refused in app/invites.py like a wrong one.
    code: str


class InviteResponse(_CamelModel):
    # Who the admin said it is for; the page fills it in for them.
    display_name: str | None
    # The admin it came from, so the page can say whose server this is.
    invited_by: str
    expires_at: datetime


class AcceptInviteRequest(_CamelModel):
    # No limits here either. app/invites.py checks what was typed and says
    # what is wrong with it in words, without quoting it back.
    code: str
    username: str
    password: str
    display_name: str | None = None


# One answer for a code that never existed, was used, was withdrawn, ran out,
# or came from someone who is no longer an admin. A 404 and never a 401: the
# dashboard reads a 401 as "signed out", and the person opening a link may be
# signed in as someone else in that browser.
_INVITE_GONE = "This invitation is no longer valid: it was used, withdrawn, or has expired."


def _invite_gone(db: Session, request: Request) -> HTTPException:
    _record_refused_code(db, request, "invite_failed", _invite_failed_last)
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_INVITE_GONE)


@router.post("/invite/check", response_model=InviteResponse)
@limiter.limit("10/minute")
def check_invite(request: Request, body: InviteCodeRequest, db: DbSession) -> InviteResponse:
    """What the page behind the link asks before it shows its form.

    A POST although it only reads: the code goes in the body, so it is in no
    access log.
    """
    found = invites.find(db, body.code)
    if found is None:
        raise _invite_gone(db, request)
    invite, admin = found
    return InviteResponse(
        display_name=invite.display_name,
        invited_by=admin.display_name or admin.username,
        expires_at=invite.expires_at,
    )


@router.post("/invite/accept", response_model=LoginResponse)
@limiter.limit("10/minute")
def accept_invite(request: Request, body: AcceptInviteRequest, db: DbSession) -> LoginResponse:
    try:
        result = invites.accept(
            db, body.code, username=body.username, password=body.password, display_name=body.display_name
        )
    except invites.UsernameTaken as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except invites.Refused as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    if result is None:
        raise _invite_gone(db, request)
    user, admin, token, raw = result
    # The admin is the actor, as for an account made by hand: it exists
    # because they invited, and the feed should say who let this person in.
    record_auth_event(
        db, "user_created", username=user.username, user_id=user.id, actor_user_id=admin.id,
        ip=client_ip(request), detail={"role": user.role, "method": "invite"},
    )
    return _signed_in(db, user, token, raw)
