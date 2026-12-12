"""A plan looked back on: what was done in its weeks, how the first week
compares with the best and the last one, what VO2 max and resting heart rate
did meanwhile, and which of its goals the figures can speak to.

Worked out on request from the workouts and daily metrics that are already
stored. Nothing is kept, so a workout that arrives late or is linked to a
session afterwards is in the next answer, and every plan there ever was has
a summary. This module is the arithmetic; `routes/plans.py` reads the rows.

How a plan is read, and why:

- **The days counted run from the plan's start date to its end date.** A plan
  wrapped up before its end date stops on the day it was wrapped up
  (`metadata.completion.completed_on`); one wrapped up later still stops on
  its end date, because the days after it belong to whatever came next. A
  plan without an end date, or one that is still running, is counted up to
  today and says so (`in_progress`).

- **A plan closed without a wrap-up stops on the day it was last changed.**
  The coach can set a plan to completed or archived itself, which leaves no
  stamp, and a plan cut short that way often keeps an end date weeks ahead.
  Counted to that date it would take in the runs of the block that
  followed. The day of its last change is not the day it stopped, but the
  plan was over by then at the latest, and that is the nearest thing known.
  A later edit moves the day forward, never past the end date.

- **A week is seven days from the start date**, the first one being week 1,
  whatever weekday the plan started on. That is the numbering the plan's own
  phases and goals use (see "Plan week numbers" in CLAUDE.md), so a figure
  given for week 3 here is about the week the plan calls week 3. It is not
  the Monday-to-Sunday week of training load and the weekly summary, and for
  a plan that does not start on a Monday the two give different totals. The
  last week is cut at the plan's last day and marked incomplete when it has
  fewer than seven.

- **Every workout of the plan's activity in those days counts**, planned or
  not. What the athlete gained came from all of it, and plans say so
  themselves ("unplanned runs count toward weekly volume"). How many of them
  were sessions of this plan is given beside the total. Sessions done and
  skipped are the plan's own progress counts and are not worked out here.

- **First, best, last.** `first` is the first week that has a workout: a
  plan that opens with a few idle days should not read as starting from
  nothing. `best` is the highest week, incomplete ones included, since what
  was done in four days was done. `last` is the last complete week, or the
  last week when none is complete, with whatever it holds: a plan that
  petered out ends low, and that is what happened.

- **VO2 max is the first and the last reading inside the plan**, and the
  highest. The watch writes one only after a run or walk it can estimate
  from, so a plan can hold two readings or thirty; the count is given so a
  change resting on two readings can be read as that.

- **Resting heart rate is an average of the first seven days against one of
  the last seven**, because a single morning says little. It needs a plan of
  at least fourteen days and three readings at each end.

- **A goal is measured only when it is a number the workouts can answer**:
  the distance of a week (`weekly_volume`), the longest single workout
  (`long_run`), the number of workouts in a week (`frequency`). Every other
  goal is returned as written, for the coach's review to speak to. The plan
  is not held to a goal's `by_week`: reaching 30 km in week 5 instead of
  week 4 is reaching it, and the week it happened in is given.

- **A figure meets its target when it does as shown.** Distances are
  compared at one decimal in the goal's own unit, which is how every screen
  shows them: a 12.96 km run against a 13 km goal shows as 13.0 and counts,
  29.94 km against 30 shows as 29.9 and does not. A screen never has to say
  "13.0 of 13, not met".
"""

import uuid
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Callable

WEEK_DAYS = 7

# Metres in a goal's unit of distance, by the spellings plans carry.
_DISTANCE_UNITS: dict[str, float] = {
    "km": 1000.0,
    "kilometer": 1000.0,
    "kilometers": 1000.0,
    "kilometre": 1000.0,
    "kilometres": 1000.0,
    "mi": 1609.344,
    "mile": 1609.344,
    "miles": 1609.344,
}

# The statuses that say a plan is over, whatever its dates.
CLOSED = frozenset({"completed", "archived", "abandoned"})

# Resting heart rate: days averaged at each end, and how many of them need a
# reading for the average to be given.
_RESTING_DAYS = 7
_RESTING_MIN_READINGS = 3


@dataclass(frozen=True, slots=True)
class Window:
    """The days a plan is counted over. `last` before `first` means none
    yet: a plan that has not started."""

    first: date
    last: date
    in_progress: bool

    @property
    def days(self) -> int:
        return max(0, (self.last - self.first).days + 1)


@dataclass(frozen=True, slots=True)
class Run:
    """One workout of the plan's activity, on its own day. Distance in
    metres, duration in seconds; either can be missing."""

    id: uuid.UUID
    day: date
    distance: float | None
    duration: float | None
    # It counts for one of this plan's sessions.
    planned: bool = False


@dataclass(slots=True)
class Week:
    week: int
    start_date: date
    end_date: date
    days: int
    complete: bool
    workouts: int = 0
    distance: float = 0.0
    duration: float = 0.0
    longest_distance: float | None = None
    runs: list[Run] = field(default_factory=list)


def stopped_on(status: str | None, completed_on: date | None, last_changed: date | None) -> date | None:
    """The day a plan stopped, as far as it is known: the day it was wrapped
    up, or for a plan closed without a wrap-up the day it was last changed,
    by which it was over. None for a plan that is not closed."""
    if completed_on is not None:
        return completed_on
    if (status or "").lower() in CLOSED:
        return last_changed
    return None


def window(start: date, end: date | None, stopped: date | None, today: date) -> Window:
    """The days to count for a plan with these dates, as of `today`.
    `stopped` is `stopped_on` for the plan."""
    last = end
    if stopped is not None and (last is None or stopped < last):
        last = stopped
    if last is None or last > today:
        return Window(first=start, last=today, in_progress=True)
    return Window(first=start, last=last, in_progress=False)


def weeks_of(span: Window) -> list[Week]:
    """The plan's weeks, each seven days from the start date, the last one
    cut at the plan's last day."""
    weeks: list[Week] = []
    start = span.first
    while start <= span.last:
        end = min(start + timedelta(days=WEEK_DAYS - 1), span.last)
        days = (end - start).days + 1
        weeks.append(
            Week(week=len(weeks) + 1, start_date=start, end_date=end, days=days, complete=days == WEEK_DAYS)
        )
        start += timedelta(days=WEEK_DAYS)
    return weeks


def tally(weeks: list[Week], runs: list[Run]) -> None:
    """Put each run in its week and add the week up. Runs outside the weeks
    are left out."""
    if not weeks:
        return
    first = weeks[0].start_date
    for run in sorted(runs, key=lambda r: r.day):
        index = (run.day - first).days // WEEK_DAYS
        if run.day < first or index >= len(weeks) or run.day > weeks[index].end_date:
            continue
        week = weeks[index]
        week.runs.append(run)
        week.workouts += 1
        week.duration += run.duration or 0.0
        if run.distance is not None:
            week.distance += run.distance
            if week.longest_distance is None or run.distance > week.longest_distance:
                week.longest_distance = run.distance


def change(weeks: list[Week], value: Callable[[Week], float]) -> dict | None:
    """One figure in the first week with a workout, the best week and the
    last complete week. None when no week has a workout."""
    active = [w for w in weeks if w.workouts]
    if not active:
        return None
    complete = [w for w in weeks if w.complete]
    last = complete[-1] if complete else weeks[-1]
    # The earliest of equal weeks: a figure reached twice was first reached then.
    best = max(weeks, key=lambda w: (value(w), -w.week))

    def at(week: Week) -> dict:
        return {"week": week.week, "value": value(week)}

    return {"first": at(active[0]), "best": at(best), "last": at(last)}


def longest(runs: list[Run]) -> Run | None:
    """The longest single workout, the earliest of equals."""
    measured = [r for r in runs if r.distance]
    if not measured:
        return None
    return max(sorted(measured, key=lambda r: r.day), key=lambda r: r.distance)


def readings(points: list[tuple[date, float | None]]) -> dict | None:
    """First, last and highest of a figure that has a reading on some days.
    `points` in any order; days without a reading are skipped."""
    series = sorted((day, value) for day, value in points if value is not None)
    if not series:
        return None
    highest = max(series, key=lambda p: (p[1], -p[0].toordinal()))

    def at(point: tuple[date, float]) -> dict:
        return {"date": point[0], "value": point[1]}

    return {
        "first": at(series[0]),
        "last": at(series[-1]),
        "highest": at(highest),
        "readings": len(series),
        "series": [at(p) for p in series],
    }


def ends_compared(points: list[tuple[date, float | None]], span: Window) -> dict | None:
    """The average over the plan's first seven days against the average
    over its last seven. None when the plan is shorter than the two
    together, or either end has too few readings to average."""
    if span.days < 2 * _RESTING_DAYS:
        return None
    head_until = span.first + timedelta(days=_RESTING_DAYS - 1)
    tail_from = span.last - timedelta(days=_RESTING_DAYS - 1)
    head = [v for day, v in points if v is not None and span.first <= day <= head_until]
    tail = [v for day, v in points if v is not None and tail_from <= day <= span.last]
    if len(head) < _RESTING_MIN_READINGS or len(tail) < _RESTING_MIN_READINGS:
        return None
    return {
        "first": {"value": sum(head) / len(head), "days": len(head)},
        "last": {"value": sum(tail) / len(tail), "days": len(tail)},
    }


def _shown(value: float) -> float:
    """A figure at one decimal, halves up, as a screen shows it."""
    return float(Decimal(str(value)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if value == value and value not in (float("inf"), float("-inf")) else None


def _text(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    return value.strip() or None


def goal_list(metadata: dict | None) -> list[tuple[int, dict]]:
    """The plan's goals with their position, counted from 1 as written.
    Metadata is free-form: `goals` that is not a list holds no goals, and an
    entry that is not an object keeps its number and is left out."""
    goals = (metadata or {}).get("goals")
    if not isinstance(goals, list):
        return []
    return [(position, goal) for position, goal in enumerate(goals, start=1) if isinstance(goal, dict)]


def _measure(goal: dict, weeks: list[Week]) -> dict | None:
    """What the workouts say about a goal, or None when they cannot."""
    kind = (_text(goal.get("type")) or "").lower()
    target = _number(goal.get("target"))
    if target is None or target <= 0 or not weeks:
        return None

    if kind in ("weekly_volume", "long_run"):
        metres = _DISTANCE_UNITS.get((_text(goal.get("unit")) or "").lower())
        if metres is None:
            return None
        if kind == "weekly_volume":
            def value(week: Week) -> float:
                return _shown(week.distance / metres)
        else:
            def value(week: Week) -> float:
                return _shown((week.longest_distance or 0.0) / metres)
    elif kind == "frequency":
        def value(week: Week) -> float:
            return float(week.workouts)
    else:
        return None

    reached = next((w for w in weeks if value(w) >= target), None)
    best = max(weeks, key=lambda w: (value(w), -w.week))
    at = reached or best
    return {"actual": value(best), "met": reached is not None, "week": at.week}


def goals(metadata: dict | None, weeks: list[Week], outcomes: dict[int, dict] | None = None) -> list[dict]:
    """The plan's goals as written, each with what was measured for it (or
    None) and what the coach's review said about it (or None)."""
    out: list[dict] = []
    for position, goal in goal_list(metadata):
        target = goal.get("target")
        by_week = goal.get("by_week")
        out.append(
            {
                "position": position,
                "type": _text(goal.get("type")) or "",
                "target": _number(target) if _number(target) is not None else _text(target),
                "unit": _text(goal.get("unit")),
                "by_week": by_week if isinstance(by_week, int) and not isinstance(by_week, bool) else None,
                # Plans word a goal under any of these.
                "description": _text(goal.get("description")) or _text(goal.get("detail")) or _text(goal.get("name")),
                "measured": _measure(goal, weeks),
                "outcome": (outcomes or {}).get(position),
            }
        )
    return out


def completion(metadata: dict | None) -> dict | None:
    """What the wrap-up stamped on the plan (`metadata.completion`), read
    with care: the metadata can be rewritten by anyone who edits the plan."""
    stamp = (metadata or {}).get("completion")
    if not isinstance(stamp, dict):
        return None
    completed_on = None
    if isinstance(stamp.get("completed_on"), str):
        try:
            completed_on = date.fromisoformat(stamp["completed_on"][:10])
        except ValueError:
            completed_on = None
    rating = stamp.get("rating")
    if isinstance(rating, bool) or not isinstance(rating, int) or not 1 <= rating <= 5:
        rating = None
    feedback = _text(stamp.get("feedback"))
    if completed_on is None and rating is None and feedback is None:
        return None
    return {"completed_on": completed_on, "rating": rating, "feedback": feedback}


def days_inside(start: date, end: date | None, span: Window, today: date) -> int:
    """How many days of a setback fall inside the plan. One still going on
    runs to today."""
    first = max(start, span.first)
    last = min(end if end is not None else today, span.last)
    return max(0, (last - first).days + 1)
