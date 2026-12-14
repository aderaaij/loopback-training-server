"""The answer of `GET /api/plans/{id}/summary`, and the coach's review that
rides in it (`PUT`/`DELETE /api/plans/{id}/review`). snake_case, like the
rest of the plans family; distances in metres and durations in seconds, like
the workouts they are added up from. How each figure is worked out is in
`app/plan_summary.py`.
"""

import uuid
from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.schemas.plan import PlanProgress

# One implementation of "text the database can hold" and of timestamps in
# UTC, shared with the workout analysis this mirrors.
from app.schemas.workout import _in_utc, _storable

REVIEW_SUMMARY_MAX = 6000
REVIEW_HEADLINE_MAX = 140
GOAL_NOTE_MAX = 280
# More verdicts than any plan has goals; a bound, so the column is not free storage.
GOAL_OUTCOMES_MAX = 30

Outcome = Literal["met", "partly", "missed"]


class GoalOutcome(BaseModel):
    """The coach's verdict on one of the plan's goals. `position` is the
    goal's place in `metadata.goals`, counted from 1."""

    position: int = Field(ge=1)
    outcome: Outcome
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=GOAL_NOTE_MAX)] | None = None

    @field_validator("note", mode="before")
    @classmethod
    def drop_what_cannot_be_stored(cls, value: Any) -> Any:
        return _storable(value)

    @field_validator("note")
    @classmethod
    def blank_note_is_none(cls, value: str | None) -> str | None:
        return value or None


class PlanReviewUpdate(BaseModel):
    """Body of PUT /api/plans/{id}/review, sent by the coach.

    `summary` and `headline` are plain text or light Markdown (paragraphs,
    **bold**, *italic*, "- " bullet lines), stored as given with the white
    space around them removed; the limits count what is left. `goal_outcomes`
    replaces the earlier list as a whole; leaving it out saves none.
    """

    summary: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=REVIEW_SUMMARY_MAX)
    ]
    headline: Annotated[str, StringConstraints(strip_whitespace=True, max_length=REVIEW_HEADLINE_MAX)] | None = None
    goal_outcomes: Annotated[list[GoalOutcome], Field(max_length=GOAL_OUTCOMES_MAX)] | None = None

    @field_validator("summary", "headline", mode="before")
    @classmethod
    def drop_what_cannot_be_stored(cls, value: Any) -> Any:
        return _storable(value)

    @field_validator("headline")
    @classmethod
    def blank_headline_is_none(cls, value: str | None) -> str | None:
        return value or None

    @field_validator("goal_outcomes")
    @classmethod
    def one_verdict_per_goal(cls, value: list[GoalOutcome] | None) -> list[GoalOutcome] | None:
        if not value:
            return None
        positions = [o.position for o in value]
        if len(set(positions)) != len(positions):
            raise ValueError("each goal can have one outcome; a position is given twice")
        return sorted(value, key=lambda o: o.position)


class PlanReviewRead(BaseModel):
    """The coach's review of one plan. `created_at` is when the plan first
    got one, `updated_at` when it last changed; the two are equal until it
    is replaced."""

    model_config = ConfigDict(from_attributes=True)

    headline: str | None
    summary: str
    goal_outcomes: list[GoalOutcome] = []
    created_at: Annotated[datetime, AfterValidator(_in_utc)]
    updated_at: Annotated[datetime, AfterValidator(_in_utc)]

    @field_validator("goal_outcomes", mode="before")
    @classmethod
    def none_is_empty(cls, value: Any) -> Any:
        return value or []


class WeekRead(BaseModel):
    # 1 for the seven days that begin on the plan's start date, and so on.
    week: int
    start_date: date
    end_date: date
    days: int
    # False for a last week cut short by the plan's end, or by today.
    complete: bool
    workouts: int
    distance: float
    duration: float
    # The longest single workout of the week; null when none had a distance.
    longest_distance: float | None


class WeekValue(BaseModel):
    week: int
    value: float


class Change(BaseModel):
    """One figure in the first week that has a workout, the best week, and
    the last complete week."""

    first: WeekValue
    best: WeekValue
    last: WeekValue


class LongestWorkout(BaseModel):
    workout_id: uuid.UUID
    date: date
    distance: float


class Totals(BaseModel):
    # Every workout of the plan's activity in the plan's days.
    workouts: int
    distance: float
    duration: float
    # Of those: how many count for one of this plan's sessions, and how many
    # were done besides.
    planned_workouts: int
    extra_workouts: int
    longest: LongestWorkout | None


class Reading(BaseModel):
    date: date
    value: float


class ReadingsRead(BaseModel):
    """A figure that has a reading on some days: VO2 max (mL/kg/min)."""

    first: Reading
    last: Reading
    highest: Reading
    readings: int
    series: list[Reading]


class Average(BaseModel):
    value: float
    # Days of the seven that had a reading.
    days: int


class EndsCompared(BaseModel):
    """Resting heart rate (bpm): the plan's first seven days against its
    last seven."""

    first: Average
    last: Average


class GoalMeasured(BaseModel):
    # The best the plan reached, in the goal's own unit and at the precision
    # it is shown at.
    actual: float
    met: bool
    # The week the target was first reached in, or the best week when it
    # never was.
    week: int


class GoalVerdict(BaseModel):
    outcome: Outcome
    note: str | None = None


class GoalRead(BaseModel):
    # The goal's place in metadata.goals, counted from 1.
    position: int
    type: str
    target: float | str | None
    unit: str | None
    by_week: int | None
    description: str | None
    # What the workouts say, for the goals they can answer; null otherwise.
    measured: GoalMeasured | None
    # What the coach's review said about this goal; null when it said nothing.
    outcome: GoalVerdict | None


class SetbackInPlan(BaseModel):
    kind: str
    severity: str
    start_date: date
    # Null while it is still going on.
    end_date: date | None
    body_part: str | None
    # How many of its days fall inside the plan.
    days: int


class Completion(BaseModel):
    completed_on: date | None
    rating: int | None
    feedback: str | None


class PlanSummaryRead(BaseModel):
    plan_id: uuid.UUID
    name: str
    activity_type: str
    status: str
    # The days counted, first and last, and how many they are. `in_progress`
    # says the count stops at today because the plan has not ended.
    start_date: date
    end_date: date
    days: int
    in_progress: bool
    # The zone the athlete's days are counted in.
    timezone: str
    # The plan's own session counts, as on a plan read.
    sessions: PlanProgress
    totals: Totals
    weeks: list[WeekRead]
    # Null when the plan's days hold no workout.
    weekly_distance: Change | None
    longest_run: Change | None
    # Null when there is no reading. Both are left out altogether for a coach
    # the athlete does not share them with (`body` and `recovery`), and so
    # are `setbacks` (`recovery`).
    vo2_max: ReadingsRead | None = None
    resting_heart_rate: EndsCompared | None = None
    setbacks: list[SetbackInPlan] = []
    goals: list[GoalRead]
    completion: Completion | None
    review: PlanReviewRead | None
