"""The date inside a session's composition, in a spelling the phone can read.

The app decodes `scheduledDate` with Swift's `.iso8601`: whole seconds, and a
Z or an offset. On a time without an offset ("2026-07-22T07:00:00"), without
seconds, or on a day without a time decoding fails, and with it the whole list
the session is in: one such session kept every other one off the watch. Not
every version reads a fraction of a second either.

- **Coming in**, a time without an offset is the athlete's clock where they
  live (`users.timezone`, UTC when none is set), which is how every planned
  session is read (app/local_day.py). It is not refused: whoever sends one got
  a 201 until now, means the athlete's own time by it, and sees the instant
  it became in the answer. Text that is no date at all is refused.
- **Going out**, a composition stored before this gets its date from the
  session's column, which every list already showed. So a bad row stops
  holding the queue up without being changed.
"""

import re
from datetime import datetime, timezone, tzinfo

_READABLE = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(Z|[+-]\d\d:\d\d)")


def readable(raw: object) -> bool:
    """Whether the app can decode this date."""
    return isinstance(raw, str) and _READABLE.fullmatch(raw) is not None


def with_offset(when: datetime, tz: tzinfo) -> datetime:
    """The instant a date and time stands for, one without an offset read in
    `tz`."""
    if when.tzinfo is not None:
        return when
    try:
        return when.replace(tzinfo=tz).astimezone(timezone.utc)
    except OverflowError:  # the first or last day of Python's calendar
        return when.replace(tzinfo=timezone.utc)


def read(raw: object, tz: tzinfo) -> datetime | None:
    """The instant a composition's date stands for, or None for no date."""
    if not isinstance(raw, str):
        return None
    try:
        return with_offset(datetime.fromisoformat(raw.replace("Z", "+00:00")), tz)
    except ValueError:
        return None


def written(when: datetime) -> str:
    """An instant the way the app reads it."""
    return with_offset(when, timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def repaired(composition: dict, when: datetime | None) -> dict:
    """The composition with a date the app can read. One it can already read
    is left as it is; otherwise `when`, the session's own date, or failing
    that whatever its text says, read as UTC like the column would."""
    raw = composition.get("scheduledDate")
    if readable(raw):
        return composition
    when = when or read(raw, timezone.utc)
    return composition if when is None else {**composition, "scheduledDate": written(when)}
