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

What a race aims for comes with it when the coach wrote it, all optional:
- `distance`: "5k", "10k", "half_marathon", "marathon" (also "half" and
  "half marathon"), or a number of kilometres ("15k", "15 km", 15) or miles
  ("10 mi", "10 miles"); a bare number of 1000 or more is metres. Read as
  metres. `distance_km`, a number, is read too.
- `target_time`: the finish time aimed for, "H:MM:SS" ("1:55:00"); "M:SS"
  is minutes and seconds ("24:30"). A leading "sub" or "<" is dropped
  ("sub-3:50:00"). Read as seconds.
- `target_pace`: the pace aimed for, "M:SS" per km, or per mile when it
  says "/mi" ("5:27/km", "8:45/mi"). Read as seconds per km. Without one,
  the pace is worked out from `target_time` and `distance` when both are
  there, so a client has one figure to show.
Something that can't be read is left out, not guessed. Two races on one day
keep the first of each that was written.

Pure: no database and no clock. Which races are still ahead is the caller's
business, by the athlete's own today; a plan read lists every race of the
plan, past ones included.
"""

import re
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
    distance: float | None = None  # metres
    target_time: int | None = None  # seconds
    target_pace: float | None = None  # seconds per km


@dataclass(frozen=True)
class _Aims:
    distance: float | None = None
    target_time: int | None = None
    target_pace: float | None = None

    def merged(self, other: "_Aims") -> "_Aims":
        return _Aims(
            distance=self.distance if self.distance is not None else other.distance,
            target_time=self.target_time if self.target_time is not None else other.target_time,
            target_pace=self.target_pace if self.target_pace is not None else other.target_pace,
        )


def races(metadata: Any) -> list[Race]:
    """Every race the plan's metadata names, soonest first, each day once."""
    meta = metadata if isinstance(metadata, dict) else {}
    goals = meta.get("goals")
    # (day, name, marked, aims): marked is "A", "B" or None as written.
    found: list[tuple[date, str | None, str | None, _Aims]] = []

    day = _day(meta, _DATE_KEYS)
    if day:
        found.append((day, None, "A", _Aims()))

    if isinstance(goals, dict):
        day = _day(goals, _DATE_KEYS)
        if day:
            found.append((day, _text(goals, ("race", "name")), "A", _aims(goals)))
        tune_ups = goals.get("tune_up_races")
        for item in tune_ups if isinstance(tune_ups, list) else []:
            if isinstance(item, dict):
                day = _day(item, ("date", *_DATE_KEYS))
                if day:
                    found.append((day, _text(item, ("name", "race")), "B", _aims(item)))

    for goal in goals if isinstance(goals, list) else []:
        if not isinstance(goal, dict):
            continue
        is_race = isinstance(goal.get("type"), str) and goal["type"].strip().lower() == "race"
        day = _day(goal, (*_DATE_KEYS, "date") if is_race else _DATE_KEYS)
        if day:
            found.append((day, _text(goal, ("name", "race")), _marked(goal.get("priority")), _aims(goal)))

    by_day: dict[date, tuple[str | None, str | None, _Aims]] = {}
    for day, name, marked, aims in found:
        known_name, known_mark, known_aims = by_day.get(day, (None, None, _Aims()))
        by_day[day] = (
            known_name or name,
            "A" if "A" in (known_mark, marked) else known_mark or marked,
            known_aims.merged(aims),
        )

    days = sorted(by_day)
    marked_a = {day for day in days if by_day[day][1] == "A"}
    main = marked_a or ({days[-1]} if days else set())
    out = []
    for day in days:
        name, _, aims = by_day[day]
        pace = aims.target_pace
        if pace is None and aims.target_time and aims.distance:
            pace = round(aims.target_time / (aims.distance / 1000), 1)
        out.append(Race(
            day=day, name=name, priority="A" if day in main else "B",
            distance=aims.distance, target_time=aims.target_time, target_pace=pace,
        ))
    return out


def main_race(found: list[Race]) -> Race | None:
    """The race the plan builds to: its A race, the soonest of them if the
    coach marked more than one."""
    return next((race for race in found if race.priority == "A"), None)


# Race distances by name, in metres.
_NAMED_DISTANCES = {
    "5k": 5_000.0,
    "10k": 10_000.0,
    "half": 21_097.5,
    "half marathon": 21_097.5,
    "half-marathon": 21_097.5,
    "half_marathon": 21_097.5,
    "halfmarathon": 21_097.5,
    "marathon": 42_195.0,
}
_METRES_PER_MILE = 1609.344
_NUMBER_AND_UNIT = re.compile(r"^(\d+(?:[.,]\d+)?)\s*(k|km|kms|kilometres?|kilometers?|mi|miles?|m|metres?|meters?)?$")
_CLOCK = re.compile(r"^(\d{1,2}):(\d{2})(?::(\d{2}))?$")
_PACE = re.compile(r"^(\d{1,2}):(\d{2})\s*(?:(?:/|per\s*)(km|kilometres?|kilometers?|mi|miles?))?$")


def _aims(source: dict) -> _Aims:
    distance = _distance(source.get("distance"))
    if distance is None:
        distance = _distance(source.get("distance_km"), bare_unit="km")
    return _Aims(distance=distance, target_time=_finish_time(source.get("target_time")), target_pace=_pace(source.get("target_pace")))


def _distance(raw: Any, bare_unit: str = "auto") -> float | None:
    """Metres, from a race's name ("half_marathon") or a number with a unit."""
    if isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        value = float(raw)
        metres = value * 1000 if bare_unit == "km" or value < 1000 else value
        return metres if 0 < metres <= 400_000 else None
    if not isinstance(raw, str):
        return None
    text = raw.strip().lower()
    if text in _NAMED_DISTANCES:
        return _NAMED_DISTANCES[text]
    match = _NUMBER_AND_UNIT.match(text)
    if not match:
        return None
    value = float(match.group(1).replace(",", "."))
    unit = match.group(2) or ""
    if unit.startswith("mi"):
        metres = value * _METRES_PER_MILE
    elif unit in ("m", "metre", "metres", "meter", "meters"):
        metres = value
    elif unit:
        metres = value * 1000
    else:
        metres = value * 1000 if value < 1000 else value
    return metres if 0 < metres <= 400_000 else None


def _finish_time(raw: Any) -> int | None:
    """Seconds, from "H:MM:SS" or "M:SS", with a leading "sub" or "<" dropped."""
    if not isinstance(raw, str):
        return None
    text = raw.strip().lower()
    for prefix in ("sub", "<"):
        if text.startswith(prefix):
            text = text[len(prefix):].lstrip(" -")
    match = _CLOCK.match(text)
    if not match:
        return None
    first, second, third = match.groups()
    if third is None:
        seconds = int(first) * 60 + int(second)
        ok = int(second) < 60
    else:
        seconds = int(first) * 3600 + int(second) * 60 + int(third)
        ok = int(second) < 60 and int(third) < 60
    return seconds if ok and seconds > 0 else None


def _pace(raw: Any) -> float | None:
    """Seconds per km, from "M:SS" per km, or per mile when it says so."""
    if not isinstance(raw, str):
        return None
    match = _PACE.match(raw.strip().lower())
    if not match:
        return None
    minutes, seconds, unit = match.groups()
    if int(seconds) >= 60:
        return None
    per_unit = int(minutes) * 60 + int(seconds)
    if per_unit <= 0:
        return None
    if unit and unit.startswith("mi"):
        return round(per_unit / (_METRES_PER_MILE / 1000), 1)
    return float(per_unit)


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
