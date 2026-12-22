import uuid
from datetime import datetime

from pydantic import BaseModel


class StepGoal(BaseModel):
    type: str  # distance | time | energy | open
    value: float | None  # meters, seconds or kcal; null for an open step


class StepTarget(BaseModel):
    type: str  # speed | heartRate | heartRateZone | cadence | power | powerZone
    # m/s, bpm, steps per minute or watts. Null for a zone.
    min: float | None = None
    max: float | None = None
    zone: int | None = None
    # A speed target as a pace, seconds per km.
    pace_fast: float | None = None
    pace_slow: float | None = None


class StepRead(BaseModel):
    """One step of a run. The first seven describe the plan and are null when
    the run could not be joined to its session."""

    role: str | None  # warmup | work | recovery | cooldown
    block: int | None  # the session's block, from 1; null for warmup and cooldown
    repeat: int | None  # from 1
    repeats: int | None
    goal: StepGoal | None
    target: StepTarget | None
    # done | short (stopped before its goal) | not_run. Null when the record
    # does not say how much of the goal was run.
    state: str | None
    activity_type: str | None
    started_at: datetime | None
    distance: float | None  # meters
    duration: float | None  # seconds, pauses left out
    pace: float | None  # seconds per km
    average_heart_rate: int | None
    # Of the part that was run. Null when there is no target, or nothing to
    # hold against it.
    in_target: bool | None
    off_target: str | None  # faster | slower | lower | higher


class WorkoutStepsRead(BaseModel):
    workout_id: uuid.UUID
    # True when the steps below are the planned session's.
    matched: bool
    # Why not: no_session, session_gone, no_steps_recorded, no_planned_steps,
    # session_changed or steps_differ.
    reason: str | None
    session_id: uuid.UUID | None
    session_name: str | None
    steps: list[StepRead]
