"""Picking a plan up again after an illness or injury.

A plan's weeks count from its start date, so they pass while the athlete is
ill: two weeks in bed, and the plan has moved two weeks on. Until this, the
way back was a conversation with the coach, whose tools could only change the
start date, which renumbers the weeks already run.

The athlete chooses, once the setback is over (or the coach does it with
them):

- "continue": the week they fell ill in comes again, from its first day.
- "step_back": the week before that one comes again first.
- "keep": the plan keeps its dates.

The first two put whole weeks into the plan. Everything before the pivot, the
week that comes again, stays where it is: the start date, the numbers of the
weeks already run and what was done in them. The pivot and all that follows
move on by the same number of weeks: phases, a goal's `by_week`, the end date
and the sessions. The weeks put in belong to the phase the pivot is in.

How many weeks: up to the first whole plan week after the setback, and one
easy week for every full week out, two at most (the playbook's return to
running). The easy weeks are left empty. What goes in them is the coach's to
write, from how the athlete is doing.

A plan with a race still ahead is not moved, because the race is not. The
choice is recorded and the coach fits the plan to it.

This module is the arithmetic: no database, no clock. The route
(routes/setbacks.py) finds the plan and moves the sessions.
"""

import re
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Literal

Choice = Literal["continue", "step_back", "keep"]

WEEK = 7
# Shorter than this, the dates are worth keeping: little is lost.
SUGGEST_FROM_DAYS = 7
MAX_EASY_WEEKS = 2
# Later than this after a setback there is nothing left to choose: the
# athlete has been training again for weeks.
OFFERED_FOR_DAYS = 21


@dataclass(frozen=True)
class Shift:
    choice: Choice
    # The week that comes again, counted from 0, and the weeks put in before it.
    pivot: int
    weeks: int
    easy_weeks: int


def suggested(days_out: int) -> Choice:
    return "continue" if days_out >= SUGGEST_FROM_DAYS else "keep"


def easy_weeks(days_out: int) -> int:
    return min(days_out // WEEK, MAX_EASY_WEEKS)


def resume_day(setback_end: date, today: date) -> date:
    """The first day the plan can go on: never the past."""
    return max(setback_end + timedelta(days=1), today)


def shifts(plan_start: date, setback_start: date, setback_end: date, today: date) -> list[Shift]:
    """What each choice does to a plan when it is made today. Days already
    spent back on their feet come off the easy weeks."""
    days_out = (setback_end - setback_start).days + 1
    resume = resume_day(setback_end, today)
    back_for = (resume - setback_end).days - 1
    fell_ill = max((setback_start - plan_start).days, 0) // WEEK
    easy = max(easy_weeks(days_out) - back_for // WEEK, 0)
    # The first plan week that begins on or after the day they are back.
    whole = -(-max((resume - plan_start).days, 0) // WEEK)
    weeks = max(whole + easy - fell_ill, 0)

    out = [Shift("continue", fell_ill, weeks, easy)]
    if fell_ill > 0:
        out.append(Shift("step_back", fell_ill - 1, weeks + 1, easy))
    out.append(Shift("keep", fell_ill, 0, 0))
    return out


def _week_list(raw: Any) -> list[int] | None:
    """A phase's weeks in the shapes plans are written in: a list, one
    number, or a range as text ("1-3"). None for anything else."""
    if isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return [raw]
    if isinstance(raw, list) and all(isinstance(w, int) and not isinstance(w, bool) for w in raw):
        return list(raw)
    if isinstance(raw, str):
        found = re.fullmatch(r"\s*(\d+)\s*(?:[-–]\s*(\d+)\s*)?", raw)
        if found:
            first, last = int(found[1]), int(found[2] or found[1])
            if first <= last <= first + 520:
                return list(range(first, last + 1))
    return None


def shifted_metadata(metadata: dict | None, pivot: int, weeks: int) -> dict:
    """The plan's metadata with `weeks` weeks put in before week `pivot`
    (from 0). Free-form: what can't be read is left as it was."""
    out = dict(metadata or {})
    if weeks <= 0:
        return out

    phases = out.get("phases")
    read = [
        _week_list(p.get("weeks")) if isinstance(p, dict) else None
        for p in (phases if isinstance(phases, list) else [])
    ]
    # Weeks are written from 1, and from 0 in some older plans, which then
    # have a week 0 in their phases.
    written = [w for listed in read if listed for w in listed]
    at = pivot + (0 if written and min(written) < 1 else 1)

    if isinstance(phases, list):
        moved = []
        for phase, listed in zip(phases, read):
            if not listed or max(listed) < at:
                moved.append(phase)
                continue
            new = {w if w < at else w + weeks for w in listed}
            if at in listed:
                new |= set(range(at, at + weeks))
            moved.append({**phase, "weeks": sorted(new)})
        out["phases"] = moved

    goals = out.get("goals")
    if isinstance(goals, list):
        out["goals"] = [
            {**g, "by_week": g["by_week"] + weeks}
            if isinstance(g, dict)
            and isinstance(g.get("by_week"), int)
            and not isinstance(g["by_week"], bool)
            and g["by_week"] >= at
            else g
            for g in goals
        ]
    return out


def week_start(plan_start: date, week: int) -> date:
    return plan_start + timedelta(days=week * WEEK)
