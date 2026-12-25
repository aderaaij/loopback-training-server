import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class ImportedWorkout(BaseModel):
    """What became of one workout in a file.

    - `added`: it is a new workout, `workout_id`.
    - `already_there`: `workout_id` is this same outing. Nothing was changed.
    - `filled_in`: the same, and it had no route or splits. It has the file's now.
    - `needs_activity`: the file does not say what kind of workout it was, and
      nothing was stored. Send the file again with `activity_type`.
    """

    outcome: Literal["added", "already_there", "filled_in", "needs_activity"]
    workout_id: uuid.UUID | None = None
    activity_type: str | None = None
    start_date: datetime
    duration: float | None = None
    total_distance: float | None = None


class WorkoutImportRead(BaseModel):
    # More than one for a triathlon, or a zip with several files.
    workouts: list[ImportedWorkout]
