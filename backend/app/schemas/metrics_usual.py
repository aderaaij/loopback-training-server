"""The answer of `GET /api/health/metrics/usual`. snake_case, like the daily
metrics. How each figure is worked out is in `app/metrics_usual.py`.
"""

from datetime import date
from typing import Literal

from pydantic import BaseModel


class UsualWindow(BaseModel):
    start_date: date
    end_date: date
    days: int
    # Days with a reading a metric needs here before it gets a figure.
    min_readings: int


class RecentFigure(BaseModel):
    # Null with fewer readings than the window's `min_readings`.
    mean: float | None
    readings: int


class UsualFigure(BaseModel):
    # All four null with fewer readings than the window's `min_readings`.
    median: float | None
    # Standard deviation of the days in the window.
    spread: float | None
    # Median minus and plus the spread.
    low: float | None
    high: float | None
    readings: int


class MetricUsual(BaseModel):
    unit: str
    status: Literal["ok", "not_enough_readings"]
    recent: RecentFigure
    usual: UsualFigure
    # Recent mean minus usual median; null unless both are there.
    difference: float | None


class MetricsUsualRead(BaseModel):
    timezone: str
    recent: UsualWindow
    usual: UsualWindow
    # By column name of the daily metrics. A metric the athlete does not share
    # with the coach is absent for the coach.
    metrics: dict[str, MetricUsual]
