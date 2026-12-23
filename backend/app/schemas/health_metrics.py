from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


# What the `integer` column holds. More than that is not a step count, and
# Postgres refusing it was a 500.
MAX_INTEGER = 2**31 - 1


class SleepStagesSchema(BaseModel):
    # JSON has no NaN or infinity, but the parser takes them (and 1e999), and
    # the `jsonb` column does not.
    model_config = ConfigDict(allow_inf_nan=False)

    awake: float | None = None
    rem: float | None = None
    core: float | None = None
    deep: float | None = None


# Not to be named in `clear`: the day itself, and sleep, which is worked out
# from the samples and goes when they do (POST /api/health/sleep/samples).
_NOT_CLEARABLE = {"date", "sleep_duration", "sleep_stages", "clear"}


class HealthMetricsCreate(BaseModel):
    """One day of metrics. A field left out never overwrites what is stored;
    to take a value back, name its column in `clear`. Leaving out means "no
    opinion", `clear` means "known absent", as for nutrition."""

    # A NaN stored for one day would take the averages it is part of with it.
    model_config = ConfigDict(populate_by_name=True, allow_inf_nan=False)

    date: date
    sleep_duration: float | None = Field(default=None, alias="sleepDuration")
    sleep_stages: SleepStagesSchema | None = Field(default=None, alias="sleepStages")
    resting_heart_rate: float | None = Field(default=None, alias="restingHeartRate")
    hrv_sdnn: float | None = Field(default=None, alias="hrvSdnn")
    weight: float | None = None
    vo2_max: float | None = Field(default=None, alias="vo2Max")
    steps: int | None = Field(default=None, le=MAX_INTEGER, ge=-MAX_INTEGER)
    active_energy_burned: float | None = Field(default=None, alias="activeEnergyBurned")
    basal_energy_burned: float | None = Field(default=None, alias="basalEnergyBurned")
    body_fat_percentage: float | None = Field(default=None, alias="bodyFatPercentage")
    lean_body_mass: float | None = Field(default=None, alias="leanBodyMass")
    respiratory_rate: float | None = Field(default=None, alias="respiratoryRate")
    spo2: float | None = None
    wrist_temperature: float | None = Field(default=None, alias="wristTemperature")
    clear: list[str] | None = None

    @model_validator(mode="after")
    def _validate_clear(self) -> "HealthMetricsCreate":
        if not self.clear:
            return self
        unknown = sorted(set(self.clear) - (type(self).model_fields.keys() - _NOT_CLEARABLE))
        if unknown:
            raise ValueError(f"clear names unknown or non-clearable field(s): {', '.join(unknown)}")
        # A client bug, and guessing which one wins would silently drop data.
        conflicting = sorted(f for f in set(self.clear) if getattr(self, f) is not None)
        if conflicting:
            raise ValueError(f"field(s) both provided and cleared: {', '.join(conflicting)}")
        return self


class HealthMetricsBulkCreate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    metrics: list[HealthMetricsCreate]


class HealthMetricsRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    date: date
    sleep_duration: float | None
    sleep_stages: dict | None
    resting_heart_rate: float | None
    hrv_sdnn: float | None
    weight: float | None
    vo2_max: float | None
    steps: int | None
    active_energy_burned: float | None
    basal_energy_burned: float | None
    body_fat_percentage: float | None
    lean_body_mass: float | None
    respiratory_rate: float | None
    spo2: float | None
    wrist_temperature: float | None = None
    created_at: datetime
    updated_at: datetime


class HealthMetricsBulkResponse(BaseModel):
    upserted: int
    # Values that were there and are gone. Always there: it is how the app
    # sees that this server knows `clear`.
    cleared: int
