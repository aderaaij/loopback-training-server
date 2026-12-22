"""Two answers to a request that is at fault: one that fails validation, and
one that passes it and holds something the database cannot take.

**A request that fails validation**, answered so that it can always be
written.

FastAPI answers such a request with a 422 that quotes the offending input
back (`detail[].input`), as JSON in UTF-8. The body was read with
`json.loads`, which lets through what that answer cannot carry:

- half a surrogate pair (`"\\ud800"` in the body becomes a `str` that UTF-8
  refuses to encode);
- the numbers `NaN` and `Infinity`, and anything that overflows to them
  (`1e999`), which the response refuses to write (`allow_nan=False`).

A body that is not JSON at all (sent as text, or with no content type) is
quoted as bytes, which are decoded as UTF-8 on the way out and need not be.

With any of those next to a missing or mistyped field, the answer failed
while it was being written and the caller got a 500 for what is a 422. That
held for every route that takes a body, with a token or without; the login
was the plainest case (`{"username": "\\ud800"}`).

FastAPI's own handler still runs first, so an answer it can write is the one
it always wrote. Only when it cannot is the quoted input cleaned: what cannot
be encoded becomes U+FFFD, the usual mark for "something was here that could
not be shown", and a number JSON cannot write becomes its name.

**A request that passes validation and cannot be stored or looked up**
(`unstorable`, `unencodable`). Postgres keeps no NUL in text and none in JSONB,
half a surrogate pair cannot be sent to it at all, and JSONB takes neither
that nor `NaN`. A `str` or a `dict` field lets all of them through, from a
body, a query string or a form, and the route found out when the statement
failed: a 500, on the login as on nearly every route that stores text. The same
went for text longer than its column and a number larger than its type.

The answer hangs on the failure and not on a look through each request
beforehand, for three reasons. It costs an ordinary request nothing, where
looking would mean going through a workout upload of a megabyte a second time.
It refuses only what really cannot be stored, so a route that drops such
characters on purpose (app/pairing.py, app/invites.py, `_storable` in
schemas/workout.py) goes on doing so. And a route added later is covered. The
statement failed, so its transaction is rolled back when the session closes.

Each one is logged with its route and the database's code for it, never with
the value: if the server itself ever made such a value, that line is where it
shows, now that there is no traceback.
"""

import logging
import math
import re

from fastapi import Request
from fastapi.encoders import jsonable_encoder
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError

logger = logging.getLogger("uvicorn.error")

# A real pair is one character in a `str`, so any of these is half of one.
_LONE_SURROGATE = re.compile("[\ud800-\udfff]")


def writable(value):
    """`value` with whatever JSON in UTF-8 cannot carry replaced."""
    if isinstance(value, str):
        return _LONE_SURROGATE.sub("�", value)
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)  # "nan", "inf", "-inf"
    if isinstance(value, dict):
        return {writable(k): writable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [writable(v) for v in value]
    return value


async def request_invalid(request: Request, exc: RequestValidationError) -> JSONResponse:
    try:
        return await request_validation_exception_handler(request, exc)
    except ValueError:
        # What the three cases raise (UnicodeEncodeError, UnicodeDecodeError
        # and json's refusal of NaN) are all ValueErrors.
        return JSONResponse(status_code=422, content={"detail": jsonable_encoder(writable(exc.errors()))})


_BAD_TEXT = (
    "This request holds something that cannot be stored: a NUL character, half of a character, "
    "or a number that is not one."
)

# What the caller is told, by Postgres' code for the failure. psycopg refuses
# a NUL in text itself, before anything is sent, and gives no code.
#
# Any other data error (a division by zero, a zone name it does not know) is
# the server's own mistake and stays a 500.
_UNSTORABLE: dict[str | None, str] = {
    None: _BAD_TEXT,
    "22021": _BAD_TEXT,  # character_not_in_repertoire
    "22P05": _BAD_TEXT,  # untranslatable_character: a NUL in JSONB
    "22P02": _BAD_TEXT,  # invalid_text_representation: half a pair, or NaN, in JSONB
    "22001": "This request holds a text that is too long for its field.",
    "22003": "This request holds a number that is too large for its field.",
}


def _refused(request: Request, code: str, detail: str) -> JSONResponse:
    route = getattr(request.scope.get("route"), "path", None)
    logger.warning("%s %s: refused a value that cannot be stored (%s)", request.method, route, code)
    return JSONResponse(status_code=422, content={"detail": detail})


async def unstorable(request: Request, exc: DataError) -> JSONResponse:
    code = getattr(exc.orig, "sqlstate", None)
    if code not in _UNSTORABLE:
        raise exc
    return _refused(request, code or "NUL", _UNSTORABLE[code])


async def unencodable(request: Request, exc: UnicodeEncodeError) -> JSONResponse:
    # psycopg writing a parameter, or argon2 a password. The database cannot
    # hold half a pair, so one can only have come in with the request.
    if not _LONE_SURROGATE.search(exc.object[exc.start : exc.end]):
        raise exc
    return _refused(request, "half a surrogate pair", _BAD_TEXT)
