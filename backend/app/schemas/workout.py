import uuid
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.local_day import zone


_KNOWN_FIELDS = {
    "id", "activityType", "startDate", "endDate",
    "duration", "totalDistance", "totalEnergyBurned", "source", "data",
    "planWorkoutId", "effortScore", "estimatedEffortScore",
    "endHeartRate", "heartRateAfter1Min", "heartRateAfter2Min", "vo2Max",
    "timeZone",
}


class WorkoutCreate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: uuid.UUID
    activity_type: str = Field(alias="activityType")
    start_date: datetime = Field(alias="startDate")
    end_date: datetime = Field(alias="endDate")
    duration: float | None = None
    total_distance: float | None = Field(default=None, alias="totalDistance")
    total_energy_burned: float | None = Field(default=None, alias="totalEnergyBurned")
    source: str | None = None
    plan_workout_id: uuid.UUID | None = Field(default=None, alias="planWorkoutId")
    effort_score: float | None = Field(default=None, alias="effortScore", ge=1, le=10)
    estimated_effort_score: float | None = Field(default=None, alias="estimatedEffortScore", ge=1, le=10)
    end_heart_rate: float | None = Field(default=None, alias="endHeartRate", gt=0, le=300)
    heart_rate_after_1min: float | None = Field(default=None, alias="heartRateAfter1Min", gt=0, le=300)
    heart_rate_after_2min: float | None = Field(default=None, alias="heartRateAfter2Min", gt=0, le=300)
    vo2_max: float | None = Field(default=None, alias="vo2Max", gt=0, le=120)
    # The IANA zone the workout was recorded in ("America/New_York").
    # Optional: without it the server looks for HealthKit's own record of the
    # zone, `HKTimeZone` in the metadata the app sends along.
    time_zone: str | None = Field(default=None, alias="timeZone")
    data: dict = Field(default_factory=dict)

    @field_validator("time_zone", mode="before")
    @classmethod
    def zone_or_nothing(cls, value: Any) -> str | None:
        """Anything that is not a zone name is dropped, never refused: a
        workout must not fail to upload over where it was recorded."""
        return value if zone(value) is not None else None

    @property
    def recorded_in(self) -> str | None:
        """The zone this upload says the workout was recorded in, if any."""
        if self.time_zone is not None:
            return self.time_zone
        metadata = self.data.get("metadata")
        name = metadata.get("HKTimeZone") if isinstance(metadata, dict) else None
        return name if zone(name) is not None else None

    @model_validator(mode="before")
    @classmethod
    def collect_extra_into_data(cls, values: dict[str, Any]) -> dict[str, Any]:
        """Collect any extra top-level keys (splits, heartRate, etc.) into data."""
        data = values.get("data", {})
        extra_keys = set(values.keys()) - _KNOWN_FIELDS
        if extra_keys:
            if not isinstance(data, dict):
                data = {}
            for key in extra_keys:
                data[key] = values.pop(key)
            values["data"] = data
        return values


class PlanDeviationRead(BaseModel):
    """How a workout differed from the session it counts for, and what the
    athlete said about it. Stored as is in `workout.plan_deviation`.

    `planned` and `actual` are metres when `measure` is "distance" and seconds
    when it is "time". `planned` is what the session's steps add up to.
    `actual` is how much of that was done for a run that came up short, and
    the whole run for the other kinds.
    """

    kind: str  # shorter | longer | different
    # For "different" only: "structure" (the run has none of the session's
    # steps) or "pace" (the steps were run, the hard ones well under target).
    difference: str | None = None
    measure: str  # distance | time
    planned: float
    actual: float
    # The session mixes distance and time steps, so its distance steps were
    # turned into time at this run's average pace.
    estimated: bool = False
    # Steps of the session, repeats counted out, and how many were finished.
    # Null when the workout carries no record of steps.
    steps_planned: int | None = None
    steps_completed: int | None = None
    session_name: str | None = None
    # The athlete's answer. Null until they have given one.
    reason: str | None = None
    note: str | None = None
    detected_at: datetime
    answered_at: datetime | None = None


class PlanDeviationUpdate(BaseModel):
    """Body of PUT /api/workouts/{id}/plan-deviation, sent by the phone.

    The comparison is always sent whole. `reason` and `note` are the
    athlete's answer and are sent once there is one; left out, an answer
    already stored stays.
    """

    model_config = ConfigDict(populate_by_name=True)

    kind: Literal["shorter", "longer", "different"]
    difference: Literal["structure", "pace"] | None = None
    measure: Literal["distance", "time"]
    planned: float = Field(gt=0)
    actual: float = Field(ge=0)
    estimated: bool = False
    steps_planned: int | None = Field(default=None, alias="stepsPlanned", ge=0)
    steps_completed: int | None = Field(default=None, alias="stepsCompleted", ge=0)
    session_name: str | None = Field(default=None, alias="sessionName", max_length=200)
    # A short word the app chooses ("pain", "felt_good"). Not a closed list
    # here, so the app can add one without a server release.
    reason: str | None = Field(default=None, pattern=r"^[a-z][a-z_]{0,39}$")
    note: str | None = Field(default=None, max_length=1000)

    @field_validator("note")
    @classmethod
    def blank_note_is_none(cls, value: str | None) -> str | None:
        value = value.strip() if value else None
        return value or None

    @model_validator(mode="after")
    def check_shape(self):
        if (self.kind == "different") != (self.difference is not None):
            raise ValueError("difference goes with kind \"different\", and only with it")
        if self.note is not None and self.reason is None:
            raise ValueError("a note needs a reason")
        return self


class WorkoutRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    activity_type: str
    start_date: datetime
    end_date: datetime
    duration: float | None
    total_distance: float | None
    total_energy_burned: float | None
    source: str | None
    # The zone the workout was recorded in, when known, and the calendar day
    # it was done on as the athlete counts days (app/local_day.py).
    # start_date and end_date are instants, in UTC.
    time_zone: str | None = None
    local_date: date | None = None
    plan_workout_id: uuid.UUID | None
    plan_link_manual: bool = False
    shoe_id: uuid.UUID | None = None
    shoe_confirmed: bool = False
    effort_score: float | None
    estimated_effort_score: float | None
    end_heart_rate: float | None = None
    heart_rate_after_1min: float | None = None
    heart_rate_after_2min: float | None = None
    vo2_max: float | None = None
    plan_deviation: PlanDeviationRead | None = None
    data: dict
    created_at: datetime
    updated_at: datetime


class WorkoutList(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    activity_type: str
    start_date: datetime
    end_date: datetime
    duration: float | None
    total_distance: float | None
    total_energy_burned: float | None
    source: str | None
    # The zone the workout was recorded in, when known, and the calendar day
    # it was done on as the athlete counts days (app/local_day.py).
    # start_date and end_date are instants, in UTC.
    time_zone: str | None = None
    local_date: date | None = None
    plan_workout_id: uuid.UUID | None
    plan_link_manual: bool = False
    shoe_id: uuid.UUID | None = None
    shoe_confirmed: bool = False
    effort_score: float | None
    estimated_effort_score: float | None
    end_heart_rate: float | None = None
    heart_rate_after_1min: float | None = None
    heart_rate_after_2min: float | None = None
    vo2_max: float | None = None
    plan_deviation: PlanDeviationRead | None = None
    created_at: datetime


class WorkoutShoeUpdate(BaseModel):
    """Body of PUT /api/workouts/{id}/shoe. `shoeId: null` takes the pair off."""

    model_config = ConfigDict(populate_by_name=True)

    shoe_id: uuid.UUID | None = Field(alias="shoeId")


class WorkoutPlanLinkUpdate(BaseModel):
    """Body of PUT /api/workouts/{id}/plan-link. `planWorkoutId: null` unlinks."""

    model_config = ConfigDict(populate_by_name=True)

    plan_workout_id: uuid.UUID | None = Field(alias="planWorkoutId")


class WorkoutContextQueueItem(BaseModel):
    """Queue-item embed for the context endpoint. Includes the workout_data
    composition so consumers can render planned-vs-actual without a second
    queue lookup."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    description: str | None
    activity_type: str
    status: str
    scheduled_date: datetime | None
    plan_id: uuid.UUID | None
    workout_data: dict | None
    completed_at: datetime | None


class WorkoutContextPlan(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    activity_type: str
    status: str
    start_date: date
    end_date: date | None


class WorkoutContextFeedback(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    reason: str
    reason_note: str | None
    action: str
    new_date: datetime | None
    scheduled_date: datetime
    dismissed: bool
    created_at: datetime


class WorkoutContextRead(BaseModel):
    workout_id: uuid.UUID
    plan_workout_id: uuid.UUID | None
    # The athlete linked (or unlinked) this workout by hand, so the session it
    # points at may not be the one it was recorded against, or the same kind.
    plan_link_manual: bool = False
    queue_item: WorkoutContextQueueItem | None
    plan: WorkoutContextPlan | None
    feedback: WorkoutContextFeedback | None
    # How the workout differed from this session, and the athlete's reason.
    # Null when it matched, or was never compared.
    plan_deviation: PlanDeviationRead | None = None


class WorkoutSummary(BaseModel):
    period: str
    activity_type: str | None
    count: int
    total_distance: float | None
    total_duration: float | None
    avg_distance: float | None
    avg_duration: float | None
    total_energy_burned: float | None
