"""Which session a workout was, when nothing says so.

The phone app settles this for what an Apple Watch recorded and uploads the
answer (`planWorkoutId`). A Garmin user has no phone app to do it, so this is
the phone's own rule, kept here for them: the same activity, started within
six hours of the planned time, and exactly one session it can have been. Two
is a guess, and a guess is no answer. Pure.
"""

import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta

WITHIN = timedelta(hours=6)


@dataclass(frozen=True)
class Planned:
    id: uuid.UUID
    activity: str
    when: datetime


@dataclass(frozen=True)
class Done:
    activity: str
    start: datetime


def session_of(done: Done, planned: Iterable[Planned]) -> uuid.UUID | None:
    """The one session this workout can have been."""
    near = [p.id for p in planned if p.activity == done.activity and abs(p.when - done.start) <= WITHIN]
    return near[0] if len(near) == 1 else None
