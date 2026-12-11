"""Training load over time, worked out from the workouts the server holds.

What it answers: how hard has the athlete actually been training lately,
across everything they do, and how does the last week compare with the weeks
before it. Plan validation checks a *planned* running week against a baseline
of distance; nothing described what was done, and distance says nothing about
a ride, a gym session or how hard a run was.

Pure: plain values in, plain values out, no database. The route
(`GET /api/workouts/load`) reads seven columns of the workouts in the window
and hands them over. Nothing is stored, so there is nothing to migrate and
nothing to go stale when a workout is uploaded again or deleted.

**The measure** is session RPE (Foster et al., 2001): a workout's load is its
effort on the 1 to 10 scale times its length in minutes, and a day's load is
the sum of its workouts. A 50 minute run at effort 6 is 300. It has no unit
and means nothing across athletes; it is only ever compared with the same
athlete's other weeks.

**Which effort.** The athlete's own rating (`effort_score`) when there is
one, otherwise the watch's estimate (`estimated_effort_score`). Session RPE
is a perceived-effort method, so the rating is the real thing and the
estimate stands in for it. How many of each were used is in `totals`.

**A workout with neither is left out of the load, and counted.** In practice
the Apple Watch scores what it records itself (runs, walks, rides), and
workouts written to Health by another app (Hevy strength, Bend, Strava)
arrive with no score at all. Guessing one would be inventing the very thing
the figure is made of: there is no average heart rate among the columns, and
heart rate says little about a strength session anyway. So every tally says
how many workouts and how many minutes it could not score, per activity, and
minutes are always counted, scored or not. A week of gym work therefore
shows as time without load rather than as a quiet week.

**A workout belongs to the local day it started on**, counted as everywhere
else (app/local_day.py): in the zone it was recorded in, or else in the
athlete's, which a caller may name. Weeks start on Monday, as they do in
plan validation and on the Health screen.

**The comparison keeps its two windows apart.** `recent` is the last seven
complete days, `baseline` the 28 days before those, and the ratio is the
recent load over the baseline's average week. The usual acute:chronic ratio
puts the recent week inside its own baseline, which pulls every ratio towards
1 without saying so. Today is not in `recent`: until the day's workout is
done it would make every morning read as a lighter week than usual.

**With little history there is no comparison.** The baseline is cut off at
the athlete's first workout, and under 21 days of it (28 days of history in
all) the status is `not_enough_history`. A baseline without any scored load
is `no_baseline`: after a month off, or with a month of unscored workouts,
there is no usual week to hold the last one against.

**What the ratio is not.** The acute:chronic workload ratio has been sold as
an injury predictor with a "safe zone" of 0.8 to 1.3. That does not hold up
(Impellizzeri et al., 2020, and the exchange around it), and effort scores
are a subjective input on top. So this module returns the two numbers and
their ratio and no verdict: no zone, no threshold, no colour. It is context
for a conversation ("about 40% more than your usual week"), which is how the
dashboard and the coach's tool word it.

**Left out on purpose:** Foster's monotony and strain. Without the thresholds
they were published with they have no plain reading, with them they are the
kind of score this avoids, and for anyone who takes rest days monotony mostly
restates how many. The days without a workout are given instead, and the
daily series is there for whoever wants to work them out.
"""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta

RECENT_DAYS = 7
BASELINE_DAYS = 28
# Three of the four weeks: the least that is still called a usual week.
MIN_BASELINE_DAYS = 21
MIN_HISTORY_DAYS = RECENT_DAYS + MIN_BASELINE_DAYS

DEFAULT_WEEKS = 12
MAX_WEEKS = 53


@dataclass(frozen=True)
class LoadWorkout:
    """What the load needs of one workout."""

    day: date  # the athlete's local day it started on
    activity_type: str
    minutes: float
    effort: float | None = None  # the score used; None when it has none
    rated: bool = False  # True when `effort` is the athlete's own rating


def pick_effort(effort_score, estimated_effort_score) -> tuple[float | None, bool]:
    """The effort to use for a workout, and whether the athlete gave it."""
    if effort_score is not None:
        return float(effort_score), True
    if estimated_effort_score is not None:
        return float(estimated_effort_score), False
    return None, False


def minutes_of(duration_s: float | None, start: datetime, end: datetime) -> float:
    """A workout's length in minutes: its recorded duration, which leaves
    pauses out, or the time from start to end when none was recorded."""
    seconds = duration_s if duration_s is not None else (end - start).total_seconds()
    return max(0.0, seconds) / 60


def week_start(day: date) -> date:
    """Monday of the week containing `day`."""
    return day - timedelta(days=day.weekday())


def default_start(end: date, weeks: int = DEFAULT_WEEKS) -> date:
    """First day of a window of `weeks` calendar weeks ending with `end`'s."""
    return week_start(end) - timedelta(weeks=weeks - 1)


def comparison_end(end: date, today: date) -> date:
    """Last day of the `recent` window: the newest complete day asked for."""
    return min(end, today - timedelta(days=1))


def earliest_day_needed(start: date, end: date, today: date) -> date:
    """How far back workouts are needed for a window: the baseline of the
    comparison can start before the series does."""
    recent_start = comparison_end(end, today) - timedelta(days=RECENT_DAYS - 1)
    return min(start, recent_start - timedelta(days=BASELINE_DAYS))


def _tally(workouts: Iterable[LoadWorkout]) -> dict:
    load = minutes = unscored_minutes = 0.0
    count = unscored = 0
    for w in workouts:
        count += 1
        minutes += w.minutes
        if w.effort is None:
            unscored += 1
            unscored_minutes += w.minutes
        else:
            load += w.effort * w.minutes
    return {
        "load": round(load, 1),
        "minutes": round(minutes, 1),
        "workouts": count,
        "unscored_workouts": unscored,
        "unscored_minutes": round(unscored_minutes, 1),
    }


def _group(workouts: Iterable[LoadWorkout]) -> dict[str, list[LoadWorkout]]:
    groups: dict[str, list[LoadWorkout]] = defaultdict(list)
    for w in workouts:
        groups[w.activity_type].append(w)
    return groups


def _by_activity(workouts: Iterable[LoadWorkout]) -> list[dict]:
    """One tally per activity type, the largest load first."""
    rows = [{"activity_type": name, **_tally(ws)} for name, ws in _group(workouts).items()]
    return sorted(rows, key=lambda r: (-r["load"], -r["minutes"], r["activity_type"]))


def _days(first: date, last: date) -> list[date]:
    return [first + timedelta(days=n) for n in range((last - first).days + 1)]


def _between(by_day: dict[date, list[LoadWorkout]], first: date, last: date) -> list[LoadWorkout]:
    return [w for day in _days(first, last) for w in by_day.get(day, ())]


def _without_workout(by_day: dict[date, list[LoadWorkout]], first: date, last: date) -> int:
    return sum(1 for day in _days(first, last) if not by_day.get(day))


def _daily(by_day: dict[date, list[LoadWorkout]], start: date, end: date) -> list[dict]:
    rows = []
    for day in _days(start, end):
        workouts = by_day.get(day, [])
        tally = _tally(workouts)
        del tally["unscored_minutes"]
        # An activity that was done and not scored is in the map with null,
        # so the day says what it could not count.
        per_activity = {
            name: (None if all(w.effort is None for w in ws) else _tally(ws)["load"])
            for name, ws in sorted(_group(workouts).items())
        }
        rows.append({"date": day, **tally, "load_by_activity": per_activity})
    return rows


def _weekly(by_day: dict[date, list[LoadWorkout]], start: date, end: date, today: date) -> list[dict]:
    rows = []
    monday = week_start(start)
    while monday <= end:
        sunday = monday + timedelta(days=6)
        first, last = max(monday, start), min(sunday, end)
        workouts = _between(by_day, first, last)
        rows.append(
            {
                "week_start": first,
                "week_end": last,
                "days": (last - first).days + 1,
                # A whole week that is over. The week today falls in is still
                # being trained, and one cut short by the window is not a week.
                "complete": first == monday and last == sunday and sunday < today,
                **_tally(workouts),
                "days_without_workout": _without_workout(by_day, first, last),
                "by_activity": _by_activity(workouts),
            }
        )
        monday += timedelta(weeks=1)
    return rows


def _window(by_day: dict[date, list[LoadWorkout]], first: date, last: date) -> dict:
    return {
        "start_date": first,
        "end_date": last,
        "days": (last - first).days + 1,
        **_tally(_between(by_day, first, last)),
        "days_without_workout": _without_workout(by_day, first, last),
    }


def compare(by_day: dict[date, list[LoadWorkout]], recent_end: date, first_day: date | None) -> dict:
    """The last seven days up to `recent_end` against the average week of the
    28 days before them. `first_day` is the athlete's first workout ever."""
    recent_start = recent_end - timedelta(days=RECENT_DAYS - 1)
    recent = _window(by_day, recent_start, recent_end)
    history_days = 0 if first_day is None or first_day > recent_end else (recent_end - first_day).days + 1
    out = {
        "status": "not_enough_history",
        "history_days": history_days,
        "recent": recent,
        "baseline": None,
        "ratio": None,
        "change_percent": None,
        "by_activity": [],
    }
    if history_days < MIN_HISTORY_DAYS:
        return out

    baseline_days = min(BASELINE_DAYS, history_days - RECENT_DAYS)
    baseline_start = recent_start - timedelta(days=baseline_days)
    baseline_end = recent_start - timedelta(days=1)
    baseline = _window(by_day, baseline_start, baseline_end)

    def per_week(total: float) -> float:
        return round(total / baseline_days * 7, 1)

    baseline["load_per_week"] = per_week(baseline["load"])
    baseline["minutes_per_week"] = per_week(baseline["minutes"])
    out["baseline"] = baseline

    recent_by_activity = {r["activity_type"]: r for r in _by_activity(_between(by_day, recent_start, recent_end))}
    baseline_by_activity = {
        r["activity_type"]: r for r in _by_activity(_between(by_day, baseline_start, baseline_end))
    }
    rows = []
    for name in recent_by_activity.keys() | baseline_by_activity.keys():
        now = recent_by_activity.get(name, {"load": 0.0, "minutes": 0.0})
        usual = baseline_by_activity.get(name, {"load": 0.0, "minutes": 0.0})
        usual_load = per_week(usual["load"])
        rows.append(
            {
                "activity_type": name,
                "recent_load": now["load"],
                "baseline_load_per_week": usual_load,
                "ratio": round(now["load"] / usual_load, 2) if usual_load > 0 else None,
                "recent_minutes": now["minutes"],
                "baseline_minutes_per_week": per_week(usual["minutes"]),
            }
        )
    out["by_activity"] = sorted(
        rows, key=lambda r: (-max(r["recent_load"], r["baseline_load_per_week"]), r["activity_type"])
    )

    if baseline["load_per_week"] <= 0:
        out["status"] = "no_baseline"
        return out

    ratio = recent["load"] / baseline["load_per_week"]
    out["status"] = "ok"
    out["ratio"] = round(ratio, 2)
    out["change_percent"] = round((ratio - 1) * 100)
    return out


def summarize(
    workouts: Iterable[LoadWorkout],
    start: date,
    end: date,
    today: date,
    first_day: date | None,
    daily: bool = True,
) -> dict:
    """The answer of `GET /api/workouts/load` for the days `start` to `end`.

    `workouts` has to reach back to `earliest_day_needed`, which can be
    before `start`; anything outside the windows is ignored. `today` is the
    athlete's local date and `first_day` the local day of their first workout
    ever (None for an athlete without any).
    """
    by_day: dict[date, list[LoadWorkout]] = defaultdict(list)
    for w in workouts:
        by_day[w.day].append(w)

    in_window = _between(by_day, start, end)
    scored = [w for w in in_window if w.effort is not None]
    rated = sum(1 for w in scored if w.rated)
    return {
        "start_date": start,
        "end_date": end,
        "totals": {
            **_tally(in_window),
            "scored_workouts": len(scored),
            "rated_workouts": rated,
            "estimated_workouts": len(scored) - rated,
            "by_activity": _by_activity(in_window),
        },
        "comparison": compare(by_day, comparison_end(end, today), first_day),
        # Newest first, like the other series this API returns.
        "weekly": _weekly(by_day, start, end, today)[::-1],
        "daily": _daily(by_day, start, end)[::-1] if daily else None,
    }
