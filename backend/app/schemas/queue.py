import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from app.schemas.bounds import Composition, Instant, in_range
from app.schemas.validation import ValidationWarning
from app.session_dates import repaired
from app.step_results import without_history

# A stored composition as it is sent out.
StoredComposition = Annotated[dict | None, AfterValidator(without_history)]


class QueueItemCreate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    activity_type: str = Field(alias="activityType")
    title: str
    description: str | None = None
    workout_data: Composition | None = Field(default=None, alias="workoutData")
    plan_id: uuid.UUID | None = Field(default=None, alias="planId")
    # Optional explicit override; when omitted the route derives it from
    # workout_data.scheduledDate so existing callers keep working unchanged.
    scheduled_date: Instant | None = Field(default=None, alias="scheduledDate")
    # The athlete may leave it out (models/queue.py).
    optional: bool = False


class QueueItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    activity_type: str
    title: str
    description: str | None
    workout_data: StoredComposition
    plan_id: uuid.UUID | None
    status: str
    scheduled_date: datetime | None
    # The pair of shoes picked for this session ahead of the run, null when
    # none is (PUT /api/workouts/queue/{id}/shoe sets it).
    planned_shoe_id: uuid.UUID | None = None
    # The athlete may leave it out: undone after its day it is not a missed
    # session (models/queue.py).
    optional: bool = False
    created_at: datetime
    fetched_at: datetime | None
    completed_at: datetime | None

    @model_validator(mode="after")
    def _fallback_scheduled_date(self) -> "QueueItemRead":
        # The column is authoritative, but fall back to the JSONB composition
        # for any row written before the column existed / was populated.
        if self.scheduled_date is None:
            raw = (self.workout_data or {}).get("scheduledDate")
            if isinstance(raw, str):
                try:
                    when = datetime.fromisoformat(raw.replace("Z", "+00:00"))
                    # One off the calendar was stored before it was refused.
                    self.scheduled_date = when if in_range(when) else None
                except ValueError:
                    pass
        # The app decodes this one too, in a plan's sessions.
        if self.scheduled_date is not None:
            self.scheduled_date = self.scheduled_date.replace(microsecond=0)
        # What the coach reads here it writes back when it changes a session,
        # so it gets the same date the phone does.
        if self.workout_data and self.workout_data.get("scheduledDate") is not None:
            self.workout_data = repaired(self.workout_data, self.scheduled_date)
        return self


class QueueItemCreatedRead(QueueItemRead):
    """Create response: the item plus schedule-soundness warnings (additive
    key — consumers of the plain item shape are unaffected)."""

    validation: list[ValidationWarning] = []


class QueueBatchCreatedResponse(BaseModel):
    """Batch create response envelope. Warnings cover the athlete's whole
    upcoming schedule, not just the items created in this call."""

    items: list[QueueItemRead]
    validation: list[ValidationWarning] = []


class QueueItemUpdate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    activity_type: str | None = Field(default=None, alias="activityType")
    title: str | None = None
    description: str | None = None
    workout_data: Composition | None = Field(default=None, alias="workoutData")
    plan_id: uuid.UUID | None = Field(default=None, alias="planId")
    scheduled_date: Instant | None = Field(default=None, alias="scheduledDate")
    # Left out, it stays as it is; false makes the session an ordinary one.
    optional: bool | None = None


class QueueStatusUpdate(BaseModel):
    # Every reader of the queue goes by these words: a session under any other
    # would be on no list, neither due nor done.
    status: Literal["pending", "fetched", "synced", "completed", "skipped"]


class SessionShoeUpdate(BaseModel):
    """Body of PUT /api/workouts/queue/{id}/shoe. `shoeId: null` takes the
    planned pair off. The same field as on a recorded workout's shoe route."""

    model_config = ConfigDict(populate_by_name=True)

    shoe_id: uuid.UUID | None = Field(alias="shoeId")


class SessionShoeRead(BaseModel):
    """The pair planned on a session. camelCase, like the compositions the
    app-facing queue routes return."""

    session_id: uuid.UUID = Field(serialization_alias="sessionId")
    planned_shoe_id: uuid.UUID | None = Field(serialization_alias="plannedShoeId")
