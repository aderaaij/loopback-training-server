"""Handing out a session and taking sessions away, one at a time per account.

Changing a password deletes the account's other tokens, and the codes that
would turn into one. That says nothing about a token that is being made at
the same moment: a login that checked the old password a moment ago, a session
minting tokens in a loop, a phone redeeming its QR code. Such a token was
stored after the delete had looked, and outlived the change that was meant to
shut its owner out. Measured on 2026-12-22: of a session that kept minting, one
to five tokens survived each password change.

So both sides hold the account's row until they commit. Whoever comes second
waits and then looks again:

- `hold_account` takes the row and returns the account as it is now. A
  password change, a reset and a deactivation take it before they delete
  anything; what makes a token from something other than a session (a
  password, a QR code, an assistant's code) takes it before it checks.
- `hold_session` does the same for a request made with a token, and refuses
  when that token is gone by the time the row is held.

Always the account first and its tokens or codes after, so that two requests
never wait for each other. The lock leaves inserts that only refer to the
account alone (`FOR NO KEY UPDATE`): an upload does not wait for it.
"""

import uuid

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.api_token import ApiToken
from app.models.user import User


def hold_account(db: Session, user_id: uuid.UUID) -> User | None:
    """The account as it is now, held until this session commits or ends."""
    return db.scalar(
        select(User)
        .where(User.id == user_id)
        .with_for_update(key_share=True)
        .execution_options(populate_existing=True)
    )


def hold_session(db: Session, request: Request, user: User, *, and_account: uuid.UUID | None = None) -> None:
    """Hold the account behind a request, which must still be signed in.

    `and_account`: another account the request is about to change, held along
    with it. Both in one order, for two admins who do this to each other.
    """
    if and_account is not None:
        db.scalars(
            select(User)
            .where(User.id.in_([user.id, and_account]))
            .order_by(User.id)
            .with_for_update(key_share=True)
            .execution_options(populate_existing=True)
        ).all()
    held = hold_account(db, user.id)
    alive = db.scalar(select(ApiToken.id).where(ApiToken.id == request.state.token_id))
    if held is None or not held.is_active or alive is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or revoked token")
