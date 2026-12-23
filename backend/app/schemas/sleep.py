from datetime import date, datetime
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator, model_validator
from pydantic_core import PydanticKnownError

from app.local_day import has_room

Stage = Literal["rem", "core", "deep", "awake", "unspecified", "in_bed"]


def parse_timezone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, OSError) as exc:
        # OSError: a name too long to be a file name.
        raise ValueError(f"unknown IANA timezone: {name!r}") from exc


class SleepSampleIn(BaseModel):
    start: datetime
    end: datetime
    stage: Stage
    source: str = Field(min_length=1, max_length=255)

    @field_validator("start", "end")
    @classmethod
    def _aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("timestamps must carry a UTC offset")
        if not has_room(v):
            raise ValueError("year out of range")
        return v

    @model_validator(mode="after")
    def _positive_span(self) -> "SleepSampleIn":
        if self.end <= self.start:
            raise ValueError("end must be after start")
        return self


class SleepSamplesBulkCreate(BaseModel):
    # The client's IANA timezone — needed to place noon-to-noon night windows.
    timezone: str
    # Samples that are no longer in Apple Health, each as it was sent. Ahead of
    # `samples`, whose check reads it.
    deleted: list[SleepSampleIn] | None = Field(default=None, max_length=20000)
    samples: list[SleepSampleIn] = Field(max_length=20000)

    @field_validator("timezone")
    @classmethod
    def _valid_tz(cls, v: str) -> str:
        parse_timezone(v)
        return v

    @field_validator("samples")
    @classmethod
    def _something_to_do(cls, v: list[SleepSampleIn], info: ValidationInfo) -> list[SleepSampleIn]:
        # An empty list alone says nothing: a phone that may not read Health,
        # or is locked, finds no samples either. (`deleted` is not in the data
        # when it was itself refused.)
        if not v and "deleted" in info.data and not info.data["deleted"]:
            raise PydanticKnownError("too_short", {"field_type": "List", "min_length": 1, "actual_length": 0})
        return v


class SleepSamplesBulkResponse(BaseModel):
    received: int
    stored: int
    # Rows removed. Always there: it is how the app sees that this server
    # knows about deletions.
    deleted: int
    days_updated: list[date]


class SleepSampleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    start_at: datetime
    end_at: datetime
    stage: str
    source: str
    # Where it was slept, when known.
    time_zone: str | None


class SleepRederiveRequest(BaseModel):
    start_date: date
    end_date: date
    timezone: str

    @field_validator("timezone")
    @classmethod
    def _valid_tz(cls, v: str) -> str:
        parse_timezone(v)
        return v

    @field_validator("start_date", "end_date")
    @classmethod
    def _in_range(cls, v: date) -> date:
        if not has_room(v):
            raise ValueError("year out of range")
        return v

    @model_validator(mode="after")
    def _ordered(self) -> "SleepRederiveRequest":
        if self.end_date < self.start_date:
            raise ValueError("end_date must not precede start_date")
        return self


class SleepRederiveResponse(BaseModel):
    days_updated: list[date]
