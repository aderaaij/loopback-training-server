"""Dates a request may carry.

A moment near either end of Python's calendar passed validation and could be
stored, and not read back: every list it was on failed from then on, until
the row was removed by hand.
"""

from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, AwareDatetime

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


Instant = Annotated[datetime, AfterValidator(_in_range)]
# The same, for a moment that has to say its offset.
AwareInstant = Annotated[AwareDatetime, AfterValidator(_in_range)]


def session_date(composition: dict | None) -> datetime | None:
    """The `scheduledDate` inside a session's composition, None for text that
    is no date."""
    raw = (composition or {}).get("scheduledDate")
    if not isinstance(raw, str):
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None


def _dated_in_range(composition: dict) -> dict:
    when = session_date(composition)
    if when is not None and not in_range(when):
        raise ValueError(f"scheduledDate: the year must be between {_FIRST_YEAR} and {_LAST_YEAR}")
    return composition


# A session as the coach sends it. The phone schedules it by the date inside.
Composition = Annotated[dict, AfterValidator(_dated_in_range)]
