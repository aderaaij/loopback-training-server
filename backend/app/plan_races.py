"""The races a plan builds to, read from the plan's metadata.

Plan metadata is free-form JSON that the coach writes. The coach is told to
write a race as one of the plan's goals, an entry of the `goals` list like
any other:

    {"type": "race", "name": "Harbour Half", "race_date": "2027-02-07",
     "distance": "half_marathon", "target_time": "1:55:00", "priority": "A"}

`priority` "A" marks the race the plan builds to, "B" a race on the way to
it (a tune-up). The coach's tools and playbook say so, and
`mcp/tests/test_plan_races.py` holds them to it.

Why a goal of the list. `goals` is a list in the plans coaches write and in
the example `create_plan` gives, and the phone app's plan screen, the
dashboard and the plan summary read it only as a list. Until December 2026
the playbook asked for `goals.race_date`, which only works with `goals` an
object, and a coach that followed it hid every goal of the plan from all
three. As a goal, a race shows where the plan's goals show, and the coach's
plan review can give it a verdict like any other goal. No column: the race
is part of what the plan aims for, which is what the goals already say.

The shapes written before are still read, so an older plan keeps its race:
- `goals` as an object with `race_date` (or `raceDate`), its name in
  `race` or `name`: the plan's A race;
- `race_date` (or `raceDate`) next to the goals: the plan's A race;
- `goals.tune_up_races`, a list of `{date or race_date, name}`: B races.
A goal of the list counts as a race when its type is "race" or when it
carries `race_date` (or `raceDate`); a goal of type "race" may give its day
as `date` as well.

Which race is the A race: the ones marked "A". When none is, the plan's last
race, since a plan builds to its last race and the ones before it are on the
way. Every other race is a B race, marked or not.

A race's day is the first ten characters of what was written, read as
`date.fromisoformat` reads them (the validator has always read it so, which
keeps a timestamp's day). It is a day on the calendar, not a moment: the
coach writes the day of the race where the race is. Two races on one day are
taken as one race (a plan that names its race in an old place and as a goal
too), keeping a name and an A where either has one.

Pure: no database and no clock. Which races are still ahead is the caller's
business, by the athlete's own today; a plan read lists every race of the
plan, past ones included.
"""

from dataclasses import dataclass
from datetime import date
from typing import Any, Literal

Priority = Literal["A", "B"]

_DATE_KEYS = ("race_date", "raceDate")


@dataclass(frozen=True)
class Race:
    day: date
    name: str | None
    priority: Priority


def races(metadata: Any) -> list[Race]:
    """Every race the plan's metadata names, soonest first, each day once."""
    meta = metadata if isinstance(metadata, dict) else {}
    goals = meta.get("goals")
    # (day, name, marked): marked is "A", "B" or None as written.
    found: list[tuple[date, str | None, str | None]] = []

    day = _day(meta, _DATE_KEYS)
    if day:
        found.append((day, None, "A"))

    if isinstance(goals, dict):
        day = _day(goals, _DATE_KEYS)
        if day:
            found.append((day, _text(goals, ("race", "name")), "A"))
        tune_ups = goals.get("tune_up_races")
        for item in tune_ups if isinstance(tune_ups, list) else []:
            if isinstance(item, dict):
                day = _day(item, ("date", *_DATE_KEYS))
                if day:
                    found.append((day, _text(item, ("name", "race")), "B"))

    for goal in goals if isinstance(goals, list) else []:
        if not isinstance(goal, dict):
            continue
        is_race = isinstance(goal.get("type"), str) and goal["type"].strip().lower() == "race"
        day = _day(goal, (*_DATE_KEYS, "date") if is_race else _DATE_KEYS)
        if day:
            found.append((day, _text(goal, ("name", "race")), _marked(goal.get("priority"))))

    by_day: dict[date, tuple[str | None, str | None]] = {}
    for day, name, marked in found:
        known_name, known_mark = by_day.get(day, (None, None))
        by_day[day] = (known_name or name, "A" if "A" in (known_mark, marked) else known_mark or marked)

    days = sorted(by_day)
    marked_a = {day for day in days if by_day[day][1] == "A"}
    main = marked_a or ({days[-1]} if days else set())
    return [Race(day=day, name=by_day[day][0], priority="A" if day in main else "B") for day in days]


def main_race(found: list[Race]) -> Race | None:
    """The race the plan builds to: its A race, the soonest of them if the
    coach marked more than one."""
    return next((race for race in found if race.priority == "A"), None)


def _day(source: dict, keys: tuple[str, ...]) -> date | None:
    for key in keys:
        raw = source.get(key)
        if isinstance(raw, str):
            try:
                return date.fromisoformat(raw.strip()[:10])
            except ValueError:
                continue
    return None


def _text(source: dict, keys: tuple[str, ...]) -> str | None:
    for key in keys:
        value = source.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _marked(value: Any) -> str | None:
    if isinstance(value, str) and value.strip().upper() in ("A", "B"):
        return value.strip().upper()
    return None
