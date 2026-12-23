"""Setbacks (illness and injury) on the wire. camelCase, dates as YYYY-MM-DD."""

import uuid
from datetime import date, datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic.alias_generators import to_camel

SetbackKind = Literal["illness", "injury"]
SetbackSeverity = Literal["mild", "moderate", "severe"]
CheckinStatus = Literal["worse", "same", "better", "fine"]


class _CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)


def _blank_to_none(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


class SetbackCreate(_CamelModel):
    # The client may name the row, so a retried create cannot make a second one.
    id: uuid.UUID | None = None
    kind: SetbackKind
    severity: SetbackSeverity = "moderate"
    start_date: date
    end_date: date | None = None
    body_part: str | None = Field(default=None, max_length=80)
    note: str | None = Field(default=None, max_length=2000)
    # The id of the earlier setback this is a return of.
    relapse_of: uuid.UUID | None = None

    _clean = field_validator("body_part", "note")(_blank_to_none)

    @model_validator(mode="after")
    def _ordered(self):
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("endDate must not be before startDate")
        return self


class SetbackUpdate(_CamelModel):
    """Only the fields present are changed. `endDate: null` reopens a setback;
    `bodyPart: null`, `note: null` and `relapseOf: null` clear them."""

    kind: SetbackKind | None = None
    severity: SetbackSeverity | None = None
    start_date: date | None = None
    end_date: date | None = None
    body_part: str | None = Field(default=None, max_length=80)
    note: str | None = Field(default=None, max_length=2000)
    relapse_of: uuid.UUID | None = None

    _clean = field_validator("body_part", "note")(_blank_to_none)


class CheckinUpsert(_CamelModel):
    status: CheckinStatus
    note: str | None = Field(default=None, max_length=2000)

    _clean = field_validator("note")(_blank_to_none)


class CheckinOut(_CamelModel):
    date: date
    status: str
    note: str | None


class RecoveryMetricOut(_CamelModel):
    # Column name on the daily metrics, e.g. "resting_heart_rate".
    metric: str
    label: str
    unit: str
    # Median over the four weeks before the setback.
    usual: float
    # How far from usual still counts as normal.
    tolerance: float
    latest: float | None
    latest_date: date | None
    # latest minus usual; null without a recent reading.
    difference: float | None
    # "normal", "off" or "no_recent_data".
    state: str


class RecoveryOut(_CamelModel):
    """Whether an open setback looks over. A suggestion: the athlete decides.
    See app/setback_recovery.py for the rules."""

    # "looks_recovered", "not_yet" or "insufficient_data".
    status: str
    # What the status rests on: "metrics", "status" (the athlete's daily
    # check-ins) or null.
    basis: str | None
    # One or two sentences, readable by the athlete and the coach alike.
    summary: str
    metrics: list[RecoveryMetricOut]


class PlanReturnChoice(_CamelModel):
    choice: Literal["continue", "step_back", "keep"]


class PlanReturnRace(_CamelModel):
    name: str | None
    date: date


class PlanReturnOption(_CamelModel):
    """What one choice does to the plan (app/plan_return.py). Week numbers
    count from 1, as the plan's own do."""

    choice: str
    # The week that comes again; null for "keep".
    from_week: int | None
    # The day that week starts again, and the easy weeks before it.
    resumes_on: date | None
    easy_weeks: int
    # Whole weeks the plan moves on. 0 when it stays as it is.
    weeks_moved: int
    end_date: date | None


class PlanReturnOptions(_CamelModel):
    """How the athlete can pick their plan up again. No options when there is
    nothing to choose: the setback is still open, no plan was running, or the
    choice was made and the plan has moved."""

    plan_id: uuid.UUID | None = None
    plan_name: str | None = None
    suggested: str | None = None
    # A race still ahead. The plan is then not moved, whatever is chosen: the
    # choice is recorded and the coach fits the plan to the race.
    race: PlanReturnRace | None = None
    options: list[PlanReturnOption] = []


class PlanReturnOut(PlanReturnOption):
    """The choice that was made, and what it did."""

    plan_id: uuid.UUID
    plan_name: str
    race: PlanReturnRace | None = None
    previous_end_date: date | None = None
    # Sessions still ahead that moved on, and sessions of the lost weeks that
    # were planned again.
    sessions_moved: int = 0
    sessions_repeated: int = 0
    # The next block of the same activity, when this plan now runs into it.
    overlaps_plan: str | None = None
    decided_on: date


class SetbackOut(_CamelModel):
    id: uuid.UUID
    kind: str
    severity: str
    start_date: date
    end_date: date | None
    body_part: str | None
    note: str | None
    # The earlier setback this is a return of.
    relapse_of: uuid.UUID | None
    # No end date yet.
    active: bool
    # Days from the start through the end, or through today (UTC) while it is
    # still going on. Both ends count: one sick day is 1.
    days: int
    checkins: list[CheckinOut]
    # Open setbacks only; null once it has an end date.
    recovery: RecoveryOut | None = None
    # How the plan was picked up again; null until the athlete chose.
    plan_return: PlanReturnOut | None = None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def of(cls, setback, today: date | None = None, recovery: RecoveryOut | None = None) -> "SetbackOut":
        today = today or datetime.now(timezone.utc).date()
        last = setback.end_date or max(today, setback.start_date)
        return cls(
            id=setback.id,
            kind=setback.kind,
            severity=setback.severity,
            start_date=setback.start_date,
            end_date=setback.end_date,
            body_part=setback.body_part,
            note=setback.note,
            relapse_of=setback.relapse_of,
            active=setback.end_date is None,
            days=(last - setback.start_date).days + 1,
            checkins=[CheckinOut.model_validate(c) for c in setback.checkins],
            recovery=recovery,
            plan_return=PlanReturnOut.model_validate(setback.plan_return) if setback.plan_return else None,
            created_at=setback.created_at,
            updated_at=setback.updated_at,
        )
