import time
from datetime import datetime, timedelta, timezone
from typing import Annotated, Any

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.auth_events import client_ip, record_auth_event
from app.database import DbSession, SessionLocal
from app.hashing import vouch
from app.models.api_token import ApiToken
from app.models.user import User
from app.rate_limit import client_key
from app.read_only import REFUSED as READ_ONLY_REFUSED
from app.read_only import read_only_may
from app.route_paths import route_path
from app.security import hash_token
from app.token_scope import COACH, FULL, may_call, refusal

security = HTTPBearer()

# Don't write last_used_at on every request — only if it's this stale.
_TOUCH_INTERVAL = timedelta(minutes=5)

# A stranded device (revoked/expired token, deactivated account) retries in
# the background, so one dead token can 401 every few minutes for days. Audit
# at most one token_rejected event per key per window — the key is the token
# for expired/inactive (one stranded device = one clean signal) and the IP for
# unknown tokens (a scanner rotating garbage tokens can't mint a row per
# attempt). In-process state, same trade-off as the login rate-limit throttle
# in main.py.
_REJECT_EVENT_WINDOW_S = 6 * 3600.0
_reject_event_last: dict[str, float] = {}


def _record_rejection(
    db: Session,
    request: Request,
    *,
    reason: str,
    key: str,
    username: str | None = None,
    user_id: Any = None,
    detail: dict[str, Any] | None = None,
) -> None:
    now = time.monotonic()
    last = _reject_event_last.get(key)
    if last is not None and now - last < _REJECT_EVENT_WINDOW_S:
        return
    if len(_reject_event_last) > 1024:  # bound the map under a many-key flood
        _reject_event_last.clear()
    _reject_event_last[key] = now
    # commit=True: the 401 path writes nothing else (same as login_failed).
    record_auth_event(
        db, "token_rejected", username=username, user_id=user_id, ip=client_ip(request),
        detail={"reason": reason, **(detail or {})}, commit=True,
    )


def _touch_last_used(
    token_id,
    last_used_at: datetime | None,
    now: datetime,
    user_agent: str | None,
    prev_user_agent: str | None,
) -> None:
    # A changed User-Agent (app updated, different client) always writes —
    # that transition is the version-handshake signal and it's rare.
    if (
        last_used_at is not None
        and now - last_used_at < _TOUCH_INTERVAL
        and user_agent == prev_user_agent
    ):
        return
    # Separate session so this bookkeeping write never entangles with the
    # request's own transaction (which may commit or roll back independently).
    with SessionLocal() as s:
        s.execute(
            update(ApiToken)
            .where(ApiToken.id == token_id)
            .values(last_used_at=now, last_user_agent=user_agent)
        )
        s.commit()


def live_token(db: Session, request: Request, raw_token: str) -> ApiToken:
    """The token's row, of an account that is active; a 401, and a line in the
    audit trail, when there is none."""
    token_hash = hash_token(raw_token)
    token = db.scalar(select(ApiToken).where(ApiToken.token_hash == token_hash))
    if token is None:
        # Revoked or never existed — no row to attribute. The hash suffix lets
        # the feed tell one dead token repeating from many different ones.
        _record_rejection(
            db, request, reason="unknown", key=f"ip:{client_key(request)}",
            detail={"token_hint": token_hash[-6:]},
        )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or revoked token")

    now = datetime.now(timezone.utc)
    if token.expires_at is not None and token.expires_at < now:
        _record_rejection(
            db, request, reason="expired", key=f"token:{token.id}",
            username=token.user.username, user_id=token.user_id,
            detail={"name": token.name},
        )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired")

    user = token.user
    if not user.is_active:
        _record_rejection(
            db, request, reason="inactive", key=f"token:{token.id}",
            username=user.username, user_id=user.id,
            detail={"name": token.name},
        )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User is inactive")
    return token


def get_current_user(
    request: Request,
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],
) -> User:
    token = live_token(db, request, credentials.credentials)
    user = token.user

    # An account that is only for looking (app/read_only.py). No audit event:
    # every visitor's dashboard and phone would write one per refused request.
    if user.read_only and not read_only_may(request.method):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=READ_ONLY_REFUSED)

    # Anything that is not a full token is held to the list of its kind, and a
    # kind without a list may do nothing: one added later is closed everywhere
    # until someone decides what it may do.
    if token.scope != FULL:
        # The matched route's path as it was registered (`/api/plans/{plan_id}`);
        # the caller has no say in it.
        route = route_path(request)
        if not may_call(token.scope, request.method, route):
            # A coach token asking for something no coach tool asks for (or a
            # watch token for anything but its sessions) is either a client of the athlete's own pointed at the wrong token
            # or someone trying out a token that leaked. Worth one line in the
            # feed either way; the status is 403, since the token itself is
            # fine and a 401 would send an assistant off to sign in again.
            _record_rejection(
                db, request, reason="scope", key=f"scope:{token.id}",
                username=user.username, user_id=user.id,
                detail={
                    "name": token.name, "method": request.method, "path": route or request.url.path[:200],
                    # Left out for a coach token, the usual kind.
                    **({"scope": token.scope} if token.scope != COACH else {}),
                },
            )
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=refusal(token.scope))
    # For app/data_consent.py: anything but a full token is consent-scoped
    # whatever headers the request carries.
    request.state.token_scope = token.scope
    # For routes that treat the token asking differently from the account's
    # others (`GET /api/auth/me` on a read-only account).
    request.state.token_id = token.id
    # For limits that count by account (app/rate_limit.py).
    request.state.user_id = user.id
    if token.scope == FULL and not user.read_only:
        vouch(client_key(request))

    now = datetime.now(timezone.utc)
    ua = (request.headers.get("user-agent") or "").strip()[:300] or None
    _touch_last_used(token.id, token.last_used_at, now, ua, token.last_user_agent)
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def live_scope(raw_token: str) -> str | None:
    """The kind of this token when `get_current_user` would accept it right
    now, and None when it would not.

    For the coach endpoint's door (app/mcp_mount.py), which needs the answer
    before any route runs. It only looks: no last-used stamp and no audit
    event, because the API calls the coach makes with the token do both.
    """
    with SessionLocal() as db:
        row = db.execute(
            select(ApiToken.expires_at, ApiToken.scope, User.is_active)
            .join(User, ApiToken.user_id == User.id)
            .where(ApiToken.token_hash == hash_token(raw_token))
        ).first()
    if row is None or not row.is_active:
        return None
    if row.expires_at is not None and row.expires_at < datetime.now(timezone.utc):
        return None
    return row.scope


def token_is_live(raw_token: str) -> bool:
    """Whether `get_current_user` would accept this token right now."""
    return live_scope(raw_token) is not None


def get_current_admin(user: CurrentUser) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
    return user


CurrentAdmin = Annotated[User, Depends(get_current_admin)]
