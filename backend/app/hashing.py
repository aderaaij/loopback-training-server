"""Password hashing on threads of its own, for a few requests at a time.

A hash takes 64 MB and a good part of a second on a small server, and the
login does one for anyone who asks, also for a name that does not exist (or the
time it takes would say which names do). Done on the threads that all requests
share, a burst of logins from many addresses asked for gigabytes. Merely
letting them wait for each other there was no better: every waiting login kept
a thread and a database connection, and with hashing slowed to 0.6 s sixty
parallel logins for a made-up name held up a signed-in athlete's request for 24
seconds (measured on 2026-12-22).

So hashing has two lanes, each with its own threads and a short queue:

- `STRANGERS`, for the login. The whole of a login runs there, look-up and
  bookkeeping included, so waiting costs no shared thread and no connection,
  and at most two logins use the database at once.
- `MEMBERS`, for passwords being set by someone who has shown they may: a
  session, an invitation, first-run setup. Apart, so that a flood at the login
  does not keep the owner from changing their password.

A full queue is a 503 at once, with Retry-After. Everyone already signed in
notices nothing of a flood. A new login would hardly get through one, so an
address that a signed-in athlete or admin has used lately goes by the second
lane (`vouch`): the owner at home, where their phone syncs from, can still sign
in. Elsewhere they have to wait for the flood to end.
"""

import asyncio
import threading
import time
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.security import hash_password, verify_password


class Lane:
    def __init__(self, name: str, *, at_once: int, waiting: int) -> None:
        self._threads = ThreadPoolExecutor(at_once, thread_name_prefix=name)
        self._room = threading.BoundedSemaphore(at_once + waiting)

    def _submit(self, work: Callable[..., Any], *args: Any) -> Future:
        if not self._room.acquire(blocking=False):
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="The server is busy checking passwords. Try again in a moment.",
                headers={"Retry-After": "5"},
            )
        try:
            future = self._threads.submit(work, *args)
        except BaseException:
            self._room.release()
            raise
        future.add_done_callback(lambda _: self._room.release())
        return future

    def run(self, work: Callable[..., Any], *args: Any) -> Any:
        return self._submit(work, *args).result()

    async def run_async(self, work: Callable[..., Any], *args: Any) -> Any:
        """The same, without a thread to wait on."""
        return await asyncio.wrap_future(self._submit(work, *args))


STRANGERS = Lane("login", at_once=2, waiting=8)
MEMBERS = Lane("hashing", at_once=1, waiting=4)


# Addresses a full token was used from, and when (time.monotonic). Kept in this
# process: after a restart the next request of a phone or dashboard fills it.
_VOUCHED_S = 7 * 24 * 3600.0
_MOST_VOUCHED = 1024
_vouched: dict[str, float] = {}
_vouching = threading.Lock()  # every signed-in request writes here, on any thread


def vouch(address: str) -> None:
    """Someone signed in, who is not a visitor or an assistant, is at this address."""
    with _vouching:
        _vouched.pop(address, None)  # so that the oldest stay in front
        _vouched[address] = time.monotonic()
        if len(_vouched) > _MOST_VOUCHED:
            _vouched.pop(next(iter(_vouched)))


def login_lane(address: str) -> Lane:
    seen = _vouched.get(address)
    return MEMBERS if seen is not None and time.monotonic() - seen < _VOUCHED_S else STRANGERS


def check_encodable(password: str) -> None:
    """Refuse half a surrogate pair, which cannot be hashed, in words."""
    try:
        password.encode()
    except UnicodeEncodeError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="That password holds a character that cannot be stored.",
        ) from None


def hash_for_member(db: Session, password: str) -> str:
    """The hash of a new password. Ends the transaction first, which hands the
    connection back for as long as this takes: call it before anything is
    staged, and look again afterwards at whatever was checked before."""
    check_encodable(password)
    db.rollback()
    return MEMBERS.run(hash_password, password)


def verify_for_member(db: Session, password_hash: str | None, password: str) -> bool:
    """Whether a signed-in caller knows the password; see `hash_for_member`."""
    check_encodable(password)
    db.rollback()
    return MEMBERS.run(verify_password, password_hash, password)
