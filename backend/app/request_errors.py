"""The answer to a request that fails validation, written so that it can
always be written.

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

This is about the 422 only. A body that passes validation and carries such
text goes on to the route, and text Postgres cannot store is the route's to
refuse (app/pairing.py and app/invites.py do).
"""

import math
import re

from fastapi import Request
from fastapi.encoders import jsonable_encoder
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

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
