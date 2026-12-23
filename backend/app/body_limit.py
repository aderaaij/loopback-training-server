"""A ceiling on what is read of a request's body.

FastAPI reads and parses a body before it looks at the token, and the login
has none to look at. So anyone who could reach the server could make it hold a
body of any size: 200 MB sent to the login took almost a gigabyte of memory,
on a server that may have half of that.

Up to `LIMIT` every request passes untouched. Past it the token is looked at
first, and only a caller who can have a reason to send that much goes on: a
full token on an account that may write, which is the phone uploading a
workout. The others get the answer that fits:

- no token: a 413;
- a token that is not good (revoked, expired): the 401 any request with it gets,
  with the same line in the audit trail. The phone signs out on it, and would
  keep trying on anything else;
- an account that is only for looking: the 403 it gets for any change. The
  public demo's password is on a website, so its token is anybody's;
- a coach token: a 413. Nothing the coach writes comes near the limit.

`CEILING` holds for everyone. The app thins a workout's route to 2,000 points
and each of its seven series to 1,800, whatever its length, which with every
one of them full comes to about 1.5 MB, and sends everything else in batches
that are smaller.

`FORM_LIMIT` is for the two paths of an assistant's sign-in that read a form.
Nobody has a token there yet, the form is parsed while every other request
waits, and what belongs in it is a few short values.
"""

import logging
from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any

from fastapi import HTTPException, status
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse

from app import auth
from app.oauth import AUTHORIZE_PATH, TOKEN_PATH
from app.read_only import REFUSED as READ_ONLY_REFUSED
from app.read_only import read_only_may
from app.token_scope import FULL

logger = logging.getLogger("uvicorn.error")

LIMIT = 1024 * 1024
CEILING = 16 * LIMIT
FORM_LIMIT = 64 * 1024
_FORMS = {AUTHORIZE_PATH, TOKEN_PATH}

Scope = MutableMapping[str, Any]
Message = MutableMapping[str, Any]

_TOO_LARGE = HTTPException(status_code=status.HTTP_413_CONTENT_TOO_LARGE, detail="That request is too large.")


def _header(scope: Scope, name: bytes) -> str:
    return dict(scope.get("headers") or []).get(name, b"").strip().decode("latin-1")


def _refusal(scope: Scope) -> HTTPException | None:
    """Why this caller may not send more than `LIMIT`, if they may not."""
    authorization = _header(scope, b"authorization")
    if not authorization.lower().startswith("bearer "):
        return _TOO_LARGE
    with auth.SessionLocal() as db:
        try:
            token = auth.live_token(db, Request(scope), authorization[7:].strip())
        except HTTPException as refused:
            return refused
        if token.user.read_only and not read_only_may(scope["method"]):
            return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=READ_ONLY_REFUSED)
        return None if token.scope == FULL else _TOO_LARGE


class BodyLimit:
    def __init__(self, app: Callable[..., Awaitable[None]]) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Callable[[], Awaitable[Message]], send: Any) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        form = scope["path"] in _FORMS
        declared = _header(scope, b"content-length")
        size = int(declared) if declared.isdecimal() else 0
        read = 0
        allowed = False
        started = False
        refused: HTTPException | None = None

        async def limited() -> Message:
            nonlocal read, allowed, refused
            if refused is not None:
                raise refused
            message = await receive()
            read += len(message.get("body", b""))
            if form and max(size, read) > FORM_LIMIT:
                refused = _TOO_LARGE
            elif max(size, read) > LIMIT and not allowed:
                refused = await run_in_threadpool(_refusal, scope)
                allowed = refused is None
            if refused is None and max(size, read) > CEILING:
                refused = _TOO_LARGE
                # Whoever gets this far may write, so it may be a workout that
                # the phone will keep trying to upload.
                logger.warning(
                    "refused %s %r: %d bytes or more, over the ceiling of %d",
                    scope["method"], scope["path"], max(size, read), CEILING,
                )
            if refused is not None:
                # Ends whatever was reading the body.
                raise refused
            return message

        async def answer(message: Message) -> None:
            nonlocal started
            # Once refused, the answer is ours: the coach's app, for one, would
            # call the broken-off body a server error.
            if refused is None or started:
                started = True
                await send(message)

        try:
            await self.app(scope, limited, answer)
        except Exception:
            if refused is None:
                raise
        if refused is not None and not started:
            response = JSONResponse({"detail": refused.detail}, status_code=refused.status_code)
            await response(scope, receive, send)
