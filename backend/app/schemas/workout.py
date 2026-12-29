import math
import uuid
from datetime import date, datetime, timezone
from typing import Annotated, Any, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    PrivateAttr,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.local_day import zone
from app.schemas.bounds import Instant
from app.schemas.queue import StoredComposition


# The measurements an upload carries, all optional.
FIGURES = (
    "duration", "total_distance", "total_energy_burned", "effort_score", "estimated_effort_score",
    "end_heart_rate", "heart_rate_after_1min", "heart_rate_after_2min", "vo2_max",
)

# How hard a workout was, on Apple's scale, both ends counted. The table holds
# the two efforts to it as well (`effort_score_range` in models/workout.py).
EFFORT_SCALE = (1, 10)

_KNOWN_FIELDS = {
    "id", "activityType", "startDate", "endDate",
    "duration", "totalDistance", "totalEnergyBurned", "source", "data",
    "planWorkoutId", "effortScore", "estimatedEffortScore",
    "endHeartRate", "heartRateAfter1Min", "heartRateAfter2Min", "vo2Max",
    "timeZone",
}


def _is_no_number(value: Any) -> bool:
    """Whether a figure was sent as NaN or infinity."""
    try:
        return value is not None and not math.isfinite(float(value))
    except (TypeError, ValueError, OverflowError):
        return False  # not a number at all, which the field itself says


class WorkoutCreate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: uuid.UUID
    activity_type: str = Field(alias="activityType")
    start_date: Instant = Field(alias="startDate")
    end_date: Instant = Field(alias="endDate")
    duration: float | None = None
    total_distance: float | None = Field(default=None, alias="totalDistance")
    total_energy_burned: float | None = Field(default=None, alias="totalEnergyBurned")
    source: str | None = None
    plan_workout_id: uuid.UUID | None = Field(default=None, alias="planWorkoutId")
    # On `EFFORT_SCALE`, or the workout has none (`on_the_scale_or_nothing`).
    effort_score: float | None = Field(default=None, alias="effortScore")
    estimated_effort_score: float | None = Field(default=None, alias="estimatedEffortScore")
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

    # The figures that were dropped for being no number. An upload that leaves
    # one out or sends null says there is none; this says nothing about it, so
    # a figure already stored stays (`create_workout`).
    _no_number: frozenset[str] = PrivateAttr(default=frozenset())

    @model_validator(mode="wrap")
    @classmethod
    def note_dropped_figures(cls, values: Any, handler: Any) -> "WorkoutCreate":
        sent = dict(values) if isinstance(values, dict) else {}
        workout = handler(values)
        dropped = set()
        for name in FIGURES:
            value = sent.get(cls.model_fields[name].alias or name, sent.get(name))
            if _is_no_number(value) and getattr(workout, name) is None:
                dropped.add(name)
        workout._no_number = frozenset(dropped)
        return workout

    def measured(self, name: str, stored: float | None) -> float | None:
        """A figure for a workout that has `stored` for it already."""
        return stored if name in self._no_number else getattr(self, name)

    @field_validator(*FIGURES, mode="before")
    @classmethod
    def number_or_nothing(cls, value: Any) -> Any:
        """NaN and infinity are not figures, and one stored took every total
        it was part of with it. Dropped rather than refused, for the same
        reason as a zone: the rest of the workout is good, and the phone would
        send it again for ever."""
        return None if _is_no_number(value) else value

    @field_validator("effort_score", "estimated_effort_score")
    @classmethod
    def on_the_scale_or_nothing(cls, value: float | None) -> float | None:
        """An effort off the scale is none: Apple Health holds a 0 for some
        workouts, and a client that sends what Health holds had the whole
        workout refused. Dropped rather than refused, for the same reason as
        a figure that is no number. Unlike that one it does say something:
        that there is no effort, as an upload that leaves it out does. So it
        is not in `_no_number`, and an effort already stored goes."""
        low, high = EFFORT_SCALE
        return value if value is not None and low <= value <= high else None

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
    def collect_extra_into_data(cls, values: Any) -> Any:
        """Collect any extra top-level keys (splits, heartRate, etc.) into data."""
        if not isinstance(values, dict):
            return values  # not a workout, which the model itself says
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


ANALYSIS_SUMMARY_MAX = 6000
ANALYSIS_HEADLINE_MAX = 140


def _storable(value: Any) -> Any:
    """Text without the two things the database cannot hold: a NUL, and half
    a surrogate pair. Either would fail as a 500 when the row is written."""
    if not isinstance(value, str):
        return value
    return "".join(ch for ch in value if ch != "\x00" and not 0xD800 <= ord(ch) <= 0xDFFF)


def _in_utc(value: datetime) -> datetime:
    return value.astimezone(timezone.utc) if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


class WorkoutAnalysisUpdate(BaseModel):
    """Body of PUT /api/workouts/{id}/analysis, sent by the coach.

    Both are plain text or light Markdown: paragraphs, **bold**, *italic*
    and "- " bullet lines. Nothing here checks that; the text is stored as
    given, with the white space around it removed, and the dashboard and the
    phone app show whatever else it holds as written. The limits count what
    is left after trimming.
    """

    summary: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=ANALYSIS_SUMMARY_MAX)
    ]
    headline: Annotated[str, StringConstraints(strip_whitespace=True, max_length=ANALYSIS_HEADLINE_MAX)] | None = None

    @field_validator("summary", "headline", mode="before")
    @classmethod
    def drop_what_cannot_be_stored(cls, value: Any) -> Any:
        return _storable(value)

    @field_validator("headline")
    @classmethod
    def blank_headline_is_none(cls, value: str | None) -> str | None:
        return value or None


class WorkoutAnalysisRead(BaseModel):
    """The coach's analysis of one workout. `created_at` is when the first one
    was saved for this workout, `updated_at` when its text last changed; the
    two are equal until it is replaced."""

    model_config = ConfigDict(from_attributes=True)

    headline: str | None
    summary: str
    created_at: Annotated[datetime, AfterValidator(_in_utc)]
    updated_at: Annotated[datetime, AfterValidator(_in_utc)]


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
    # The coach's analysis of this workout has been saved; the text itself is
    # in GET /api/workouts/{id}/context.
    has_analysis: bool = False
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
    has_analysis: bool = False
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
    # The pair that was picked for the session ahead of the run, if any. The
    # pair the workout was done in is the workout's own shoe_id.
    planned_shoe_id: uuid.UUID | None = None
    workout_data: StoredComposition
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


class StrengthAppWorkout(BaseModel):
    """A workout the athlete's strength app wrote to Health, as that app
    knows it (app/strength_apps.py). The coach finds the session in the app
    by these, through the app's own connector; its start and end are the
    workout's own."""

    # The app's key ("hevy").
    app: str
    # The app's own id for the workout, the id its API and connector return.
    # Null when the upload did not carry it.
    workout_id: str | None
    # The session's title in the app. Null when the upload did not carry it.
    title: str | None


class WorkoutStrengthSession(BaseModel):
    """A planned strength session (a plan's schedule) a workout counts for."""

    plan_id: uuid.UUID
    plan_name: str
    date: date
    title: str
    routine_id: str | None


class WorkoutContextRead(BaseModel):
    workout_id: uuid.UUID
    plan_workout_id: uuid.UUID | None
    # The athlete linked (or unlinked) this workout by hand, so the session it
    # points at may not be the one it was recorded against, or the same kind.
    plan_link_manual: bool = False
    queue_item: WorkoutContextQueueItem | None
    # The session as it stood when this was run: `title` and `composition`.
    # Null when queue_item still asks for the same steps, or when it is not
    # certain what was run (app/session_as_run.py).
    session_as_run: dict | None = None
    plan: WorkoutContextPlan | None
    feedback: WorkoutContextFeedback | None
    # How the workout differed from this session, and the athlete's reason.
    # Null when it matched, or was never compared.
    plan_deviation: PlanDeviationRead | None = None
    # What the coach concluded about this workout. Null until one is saved.
    # It belongs to the workout, not to the session, so it is here for an
    # unplanned run too.
    analysis: WorkoutAnalysisRead | None = None
    # Set when the athlete logs strength in an app (users.strength_app) and
    # this workout came from that app: the app's own id and title for it.
    # Null otherwise.
    strength_app_workout: StrengthAppWorkout | None = None
    # The planned strength sessions this workout counts for, by the rule the
    # calendar applies (app/routes/schedule.py). A strength session is not a
    # queued session, so a workout counts for it without plan_workout_id.
    # Empty for any other workout, whatever app the athlete chose.
    strength_sessions: list[WorkoutStrengthSession] = []


class WorkoutSummary(BaseModel):
    period: str
    activity_type: str | None
    count: int
    total_distance: float | None
    total_duration: float | None
    avg_distance: float | None
    avg_duration: float | None
    total_energy_burned: float | None


class BestEffortWorkout(BaseModel):
    """The run a best effort came from."""

    id: uuid.UUID
    start_date: datetime
    # The planned session the run counts for, when it counts for one.
    title: str | None
    total_distance: float | None


class BestEffort(BaseModel):
    """The fastest stretch of one distance among a set of runs."""

    # Seconds on the clock from the start of the stretch to its end, pauses
    # included.
    time: float
    pace: float  # seconds per km
    # Where in the run the stretch starts: metres from the start, and the
    # instant (null for splits that carry no dates).
    start_distance: float
    started_at: datetime | None
    # How many runs of the set hold a stretch this long. One is an anecdote.
    runs: int
    workout: BestEffortWorkout


class BestEffortDistance(BaseModel):
    distance: str  # 1k | 5k | 10k | half_marathon | marathon
    distance_m: float
    all_time: BestEffort | None
    recent: BestEffort | None
    # The recent best is faster than every effort from before the window.
    # False when there was nothing before it to beat.
    new_best: bool
    improved_by: float | None  # seconds, when new_best


class BestEffortsWindow(BaseModel):
    start_after: datetime
    start_before: datetime | None


class BestEffortsRead(BaseModel):
    """GET /api/workouts/best-efforts (see app/best_efforts.py)."""

    activity_type: str
    # What `recent` covers. `all_time` covers every run.
    window: BestEffortsWindow
    # Runs of this activity, and how many of them carry the splits the
    # efforts are read from (a run without a route has none).
    runs: int
    runs_with_splits: int
    recent_runs: int
    recent_runs_with_splits: int
    efforts: list[BestEffortDistance]
