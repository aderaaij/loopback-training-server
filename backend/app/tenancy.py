"""Helpers for per-user data scoping.

`get_owned` replaces the ~20 bare ``db.get(Model, id)`` primary-key lookups: it
returns the row only if it belongs to the caller, and 404s (never 403 — don't
reveal that another user's row exists) otherwise.
"""

import uuid
from collections.abc import Sequence
from typing import TypeVar

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.interfaces import ORMOption

from app.models.user import User

T = TypeVar("T")


def get_owned(
    db: Session,
    model: type[T],
    obj_id: uuid.UUID,
    user: User,
    options: Sequence[ORMOption] | None = None,
    lock: bool = False,
) -> T:
    """`options` are loader options for the lookup, for a caller that wants
    a deferred column fetched with the row (`undefer(Workout.data)`).

    `lock` holds the row until the caller commits, for a caller that decides
    what to write by what it read: another request for the same row waits,
    and then reads what this one wrote."""
    obj = db.get(model, obj_id, options=options, with_for_update=True if lock else None)
    if obj is None or obj.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{model.__name__} not found")
    return obj


def one_at_a_time(db: Session, user: User) -> None:
    """Make the athlete's other requests that call this wait until the caller
    commits, for a write that spans several of their rows and has no single
    one to lock. Rows that only refer to the user can still be written
    meanwhile (`FOR NO KEY UPDATE`)."""
    db.execute(select(User.id).where(User.id == user.id).with_for_update(key_share=True))
