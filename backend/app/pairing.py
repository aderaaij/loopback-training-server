"""Connecting the phone app with a QR code instead of typing.

Signing the app in by hand means entering the server's address, a username
and a password on a phone keyboard. With this the dashboard, where the athlete
is already signed in, shows a QR code and the app scans it.

The flow, and who makes each request:

1. The dashboard asks for a code as the signed-in athlete (`create`) and draws
   a QR code holding the server's address and that code.
2. The app reads it and trades the code, without a token, for a token of its
   own (`redeem`). The answer has the shape of a login's, and the token is an
   ordinary full `api_tokens` row named after the phone, listed and revoked
   under Settings like any other.
3. Meanwhile the dashboard asks what became of the code (`status`), so it can
   say which phone connected.

Things worth not re-deriving:

- **The QR code holds a code, not a token.** It is on a screen, where it can
  be photographed or left open. So it works once and for a few minutes, and
  what it is traded for never appears on that screen.
- **Only the hash is stored**, as with tokens: the code is long and random,
  so there is nothing to guess and a plain hash is enough.
- **One statement redeems it**, so two phones (or one phone and whoever
  photographed the screen) cannot both get a token out of the same code. The
  one that lost is told the code is no longer valid, and the athlete sees the
  winner's device name in the dashboard and under Devices & tokens.
- **A new code replaces the athlete's earlier ones.** The panel asks for one
  each time it opens, and the code on a panel that was closed should not stay
  good for the rest of its five minutes.
- **Changing or resetting the password, and deactivating the account, drop
  the waiting codes** (`forget`). All three are what someone does when they
  think another person had access, and a code that person made beforehand
  would otherwise still let a phone in afterwards.
- **The address is not the server's business.** The dashboard puts the
  address it is open at into the QR code, and the athlete can change it
  there; the server only ever sees the code.
"""

import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal

from sqlalchemy import delete, or_, select, update
from sqlalchemy.orm import Session

from app.account_lock import hold_account
from app.models.api_token import ApiToken
from app.models.pairing import PairingCode
from app.models.user import User
from app.security import generate_token, hash_token

# Long enough to open the app and point it at the screen, short enough that a
# code left on a screen is soon worth nothing.
CODE_TTL = timedelta(minutes=5)

# What `secrets.token_urlsafe` makes codes from, with room to spare on the
# length. Anything else was never a code, and is not hashed or looked up.
_CODE_SHAPE = re.compile(r"[A-Za-z0-9_-]{1,200}")

# What the token is called when the phone gives no name for itself.
DEFAULT_DEVICE_NAME = "Phone"

Status = Literal["waiting", "connected", "expired"]


def _now() -> datetime:
    return datetime.now(timezone.utc)


def create(db: Session, user: User) -> tuple[PairingCode, str]:
    """A fresh code for `user`. Returns the row and the code itself, once.

    Staged, not committed: once it is, a password change may take the row away
    again before the caller has read it.
    """
    now = _now()
    # The athlete's earlier codes, used or not, and everyone's that have run
    # out: nothing reads those any more, and this is the only tidying the
    # table gets.
    db.execute(delete(PairingCode).where(or_(PairingCode.user_id == user.id, PairingCode.expires_at <= now)))
    code = secrets.token_urlsafe(32)
    row = PairingCode(user_id=user.id, code_hash=hash_token(code), expires_at=now + CODE_TTL)
    db.add(row)
    db.flush()
    return row, code


def status_of(row: PairingCode) -> Status:
    if row.redeemed_at is not None:
        return "connected"
    return "waiting" if row.expires_at > _now() else "expired"


def find(db: Session, pairing_id: uuid.UUID, user: User) -> PairingCode | None:
    """The athlete's own code by its id, whatever state it is in."""
    row = db.get(PairingCode, pairing_id)
    return row if row is not None and row.user_id == user.id else None


def redeem(db: Session, code: str, device_name: str | None) -> tuple[User, ApiToken, str] | None:
    """Trade a waiting code for a token. None when the code is not good.

    Stages the token without committing, so the caller's audit event lands
    with it.
    """
    if not _CODE_SHAPE.fullmatch(code):
        return None
    name = (device_name or "").strip()[:100] or DEFAULT_DEVICE_NAME
    owner = db.scalar(select(PairingCode.user_id).where(PairingCode.code_hash == hash_token(code)))
    if owner is None:
        return None
    # Held before the code is spent, so that a password change either comes
    # first and takes the code along, or after and finds the token.
    user = hold_account(db, owner)
    now = _now()
    row = db.execute(
        update(PairingCode)
        .where(
            PairingCode.code_hash == hash_token(code),
            PairingCode.redeemed_at.is_(None),
            PairingCode.expires_at > now,
        )
        .values(redeemed_at=now, device_name=name)
        .returning(PairingCode.user_id)
    ).first()
    if row is None:
        return None
    if user is None or not user.is_active:
        # Deactivated since the code was made. Put the code back as it was,
        # so the refusal leaves nothing behind.
        db.rollback()
        return None
    raw = generate_token()
    token = ApiToken(user_id=user.id, token_hash=hash_token(raw), name=name)
    db.add(token)
    return user, token, raw


def forget(db: Session, user_id: uuid.UUID) -> None:
    """Drop the codes of `user_id` that are still waiting. Staged, not committed."""
    db.execute(delete(PairingCode).where(PairingCode.user_id == user_id, PairingCode.redeemed_at.is_(None)))

