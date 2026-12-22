"""What a value has to be for the database to hold it and for every later read
to survive it.

Without these a request passed validation and failed as a 500 further on. The
dates were worse: one that could be stored and not read back made every list
it was on fail from then on, until the row was removed by hand.
"""

import json
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, Field

_FIRST_YEAR, _LAST_YEAR = 1900, 2199


def in_range(value: datetime) -> bool:
    """Whether an instant leaves room for the arithmetic done on it: another
    zone, a week or a baseline on either side. Python's calendar runs from
    year 1 to 9999, and a moment near either end falls off it in some zone."""
    return _FIRST_YEAR <= value.year <= _LAST_YEAR


def _in_range(value: datetime) -> datetime:
    if not in_range(value):
        raise ValueError(f"the year must be between {_FIRST_YEAR} and {_LAST_YEAR}")
    return value


def _is_json(value: dict) -> dict:
    # NaN and Infinity get through Python's JSON parser and are not JSON, so
    # Postgres refuses the whole document. Written out in C: a run's samples
    # take a few milliseconds.
    json.dumps(value, allow_nan=False)
    return value


Instant = Annotated[datetime, AfterValidator(_in_range)]
Json = Annotated[dict, AfterValidator(_is_json)]
# What a Postgres integer holds.
Int32 = Annotated[int, Field(ge=-(2**31), le=2**31 - 1)]
