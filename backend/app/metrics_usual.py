"""The last week of the daily metrics next to the athlete's own usual.

The coaching playbook compares a 7-day average of HRV and resting heart rate
with the athlete's recent norm. That is arithmetic, so it is done here and
not by whoever reads the rows.

Two windows that do not overlap:

- **recent** is the last 7 complete days. Today is left out: the phone sends
  a day while it is still going, and a step count at noon is not a low day.
- **usual** is the 28 days before those. The recent days are kept out of it,
  since a usual that contained them would move along with them.

Per metric, recent is the mean and usual is the median with the standard
deviation as its spread, the same usual an open setback is compared with
(app/setback_recovery.py). `low` and `high` are the median minus and plus
that spread, for drawing. They are where most of the athlete's own days lay
and not limits of anything: about a day in three falls outside such a range
in a perfectly ordinary month.

**Too few readings give no figure.** Each window has its own minimum and its
own count, and a window under its minimum is null with the count still there.
Under 3 of 7 days a mean is about those days and not about the week; 7 of 28
is the minimum the setback comparison already uses. Both are choices.

**This describes, it does not judge.** There is no combined figure, no
status beyond "enough readings or not", and no word for a value outside the
range. Keep it that way: which direction is good depends on the metric, the
athlete and what they did that week, and none of that is in these numbers.

Weight and VO2 max are not here. Weight has its own fitted trend in the
nutrition summary, which deals with weighing conditions, and VO2 max is only
measured on some runs. Resting energy is an estimate from body size and
hardly moves.

Pure: the route loads the rows and passes them in.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from statistics import fmean
from typing import Iterable, Protocol

from app.setback_recovery import BASELINE_DAYS, MIN_BASELINE_READINGS, usual_and_spread

RECENT_DAYS = 7
MIN_RECENT_READINGS = 3


@dataclass(frozen=True)
class UsualMetric:
    field: str
    unit: str
    decimals: int


# Columns of `daily_health_metrics`, in the units they are stored in.
METRICS: tuple[UsualMetric, ...] = (
    UsualMetric("resting_heart_rate", "bpm", 1),
    UsualMetric("hrv_sdnn", "ms", 1),
    UsualMetric("sleep_duration", "s", 0),
    UsualMetric("respiratory_rate", "breaths/min", 1),
    UsualMetric("spo2", "%", 1),
    UsualMetric("wrist_temperature", "°C", 2),
    UsualMetric("steps", "steps", 0),
    UsualMetric("active_energy_burned", "kcal", 0),
)


class _Row(Protocol):
    date: date


def windows(today: date) -> tuple[tuple[date, date], tuple[date, date]]:
    """First and last day of the recent and of the usual window."""
    recent = (today - timedelta(days=RECENT_DAYS), today - timedelta(days=1))
    usual = (recent[0] - timedelta(days=BASELINE_DAYS), recent[0] - timedelta(days=1))
    return recent, usual


def _values(rows: list[_Row], field: str, window: tuple[date, date]) -> list[float]:
    first, last = window
    return [v for r in rows if first <= r.date <= last and (v := getattr(r, field)) is not None]


def compare(metric: UsualMetric, rows: list[_Row], today: date) -> dict:
    """One metric's recent mean and usual, each null when too few days have it."""
    recent_window, usual_window = windows(today)
    recent = _values(rows, metric.field, recent_window)
    before = _values(rows, metric.field, usual_window)

    mean = round(fmean(recent), metric.decimals) if len(recent) >= MIN_RECENT_READINGS else None
    median = spread = low = high = None
    if (baseline := usual_and_spread(before)) is not None:
        median, spread = (round(v, metric.decimals) for v in baseline)
        # From the rounded figures, so what is shown adds up.
        low, high = round(median - spread, metric.decimals), round(median + spread, metric.decimals)

    enough = mean is not None and median is not None
    return {
        "unit": metric.unit,
        "status": "ok" if enough else "not_enough_readings",
        "recent": {"mean": mean, "readings": len(recent)},
        "usual": {"median": median, "spread": spread, "low": low, "high": high, "readings": len(before)},
        "difference": round(mean - median, metric.decimals) if enough else None,
    }


def summarize(rows: Iterable[_Row], today: date, fields: Iterable[str] | None = None) -> dict:
    """The whole answer. `fields` limits it to the metrics a caller may see;
    the others are left out, not null."""
    rows = list(rows)
    allowed = None if fields is None else frozenset(fields)
    (recent_start, recent_end), (usual_start, usual_end) = windows(today)
    return {
        "recent": {
            "start_date": recent_start,
            "end_date": recent_end,
            "days": RECENT_DAYS,
            "min_readings": MIN_RECENT_READINGS,
        },
        "usual": {
            "start_date": usual_start,
            "end_date": usual_end,
            "days": BASELINE_DAYS,
            "min_readings": MIN_BASELINE_READINGS,
        },
        "metrics": {
            m.field: compare(m, rows, today) for m in METRICS if allowed is None or m.field in allowed
        },
    }
