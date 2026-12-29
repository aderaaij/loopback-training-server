"""What each step of a planned session came to in the run that did it.

"Did I hit the reps?" needs two things the server holds apart: the session as
it was planned (the queue item's composition) and the record the watch leaves
of every step it ran (`activities` in the workout's data). This module joins
the two. Pure: the route in app/routes/steps.py reads the rows.

How a record names its step
    The watch writes `WOIntervalStepKeyPath` on each record:
    `part.repeat.step`, all counted from 0. A part is the warmup, a block or
    the cooldown, in that order, and a warmup or cooldown the session does not
    have takes no number. So in a session with a warmup "1.2.0" is the third
    repeat of the first block's first step, and in one without it is the
    second block's. This is the numbering of the phone's own comparison
    (PlanComparison+Health.swift in the app), and goals and units are read the
    way the app reads them when it builds the workout for the watch
    (WorkoutCompositionBuilder.swift): it is what the watch ran that counts.

Distance alerts
    With the phone's distance alerts on, the app cuts a long distance step
    into pieces so the watch taps at each one, and the pieces take places of
    their own. The setting is not sent to the server, but there are few
    choices for it, so each is laid out and held against the records. The
    pieces are added up again: the answer is always in the session's steps.

Unmatched instead of guessed
    The stored session is not always the one the watch ran: the coach can
    rewrite it afterwards, and a workout can be linked to another session by
    hand. So the records have to agree with it before anything is joined:
      - they are the session's first steps, in order, with none missing;
      - none ran past its goal, because the watch moves on when a goal is
        reached;
      - every repeat of a rep did not stop at one and the same shorter length,
        which is what a goal that was raised later looks like. Rests are left
        out of that: people do cut them all at the minute.
    An edit that changes nothing but a target leaves no trace in the records,
    so each edit is noted in the composition (next).

Which version the watch had
    A stored composition that was edited says so under `stepsHistory`: per
    earlier version a fingerprint of its steps, `since` (the first moment the
    watch could have had the next one) and `until` (the last moment it could
    still have had this one, null while that is unknown). A run is held
    against the stored session only when, at its start, no other version was
    possible. The moments:
      - An edit sent as an action is on the watch somewhere between the action
        being queued and the phone acknowledging it, plus WATCH_LAG for the
        phone to pass it on. The time of the acknowledgement alone would not
        do: it can come after the run, before the run's upload.
      - An edit of the queue item itself reaches the phone only with an item
        it has yet to fetch. So it stays open until the phone confirms that
        item, or acknowledges an edit; for a session already on the watch that
        may be never, and its runs then stay unmatched.
    No answer of the API carries the key (`without_history`). A session
    edited back to what the watch had matches again. What is not
    seen: an acknowledgement that got lost while the edit was applied, until
    the phone sends it again, and an edit in the seconds between the phone
    fetching a session and confirming it. Edits from before this was noted
    left nothing.

When a step is finished
    From 98% of its goal, the phone's own line. The watch records a finished
    distance step a little over its goal and a time step on it, but not
    always: a stride of twenty seconds that ran its time can be down a
    fraction of a second under it, and 98% leaves less than that. The watch
    says itself that it saw a step through, with `WOIntervalStepSuccessful`
    on the record; a step ended by hand has none, and neither has the step
    the workout ended in (seen in the records of two runs, December 2026).
    So a marked step is finished within two seconds or fifteen meters under
    its goal. No further: the mark is about the goal the watch had, and the
    checks above are there because the stored session can be another one.

What is judged
    One step against its own target, never the run: whether the run as a whole
    matched its session is the phone's to say (`plan_deviation`). Paces are
    held against the target in whole seconds per km or per mile, whichever the
    athlete reads, so nothing reads "5:10 for 4:55 to 5:10, too slow". A heart
    rate target is judged only on a step of five minutes or more: heart rate
    trails the effort, and the average over a short rep is low whatever the
    athlete did (and over a short rest high). A zone, cadence or power target
    gets no verdict: the records carry no such average, and the server does
    not know the athlete's zones.
"""

import hashlib
import math
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

STEP_KEY = "WOIntervalStepKeyPath"
# On the record of a step the watch saw through to its goal, with the value 1.
STEP_MET_GOAL = "WOIntervalStepSuccessful"
# In a stored composition: the versions of its steps before this one.
HISTORY_KEY = "stepsHistory"
# How long after the phone took an edit the watch may still have the old one.
WATCH_LAG = timedelta(minutes=5)
_MAX_HISTORY = 20

METERS_PER_MILE = 1609.344
# The phone's own lines (PlanComparison.swift): a step is finished from here,
# and worth holding against its target from here.
DONE_FROM = 0.98
JUDGED_FROM = 0.5
# How far under its goal a step the watch marked as seen through is still
# finished (PlanComparison.isFinished in the app).
_MET_GOAL_WITHIN = {"distance": 15.0, "time": 2.0}
# The shortest step, in seconds, whose average heart rate says something.
HEART_RATE_FROM = 300.0
# How far past its goal a finished step may be recorded: a share, plus so many
# meters or seconds.
_OVER_SHARE = 0.05
_OVER_SLACK = {"distance": 30.0, "time": 5.0}
# Reps that all stopped this close together, so many of them at least,
# stopped at a goal and not by hand.
_SAME_FROM = 3
_SAME_LENGTH = {"distance": 15.0, "time": 2.0}
# Far beyond any real session. A composition is free-form JSON, and a repeat
# count in the millions must not be counted out.
_MAX_STEPS = 1000

# The distance alerts the phone offers, in meters (DistanceAlert.swift).
_ALERTS: tuple[float | None, ...] = (
    None,
    *(n * 1000.0 for n in range(1, 11)),
    *(n * METERS_PER_MILE for n in range(1, 11)),
)

# Why the steps could not be joined to a plan.
NO_SESSION = "no_session"
SESSION_GONE = "session_gone"
NO_RECORDS = "no_steps_recorded"
NO_PLAN = "no_planned_steps"
CHANGED = "session_changed"
DIFFER = "steps_differ"


@dataclass(frozen=True)
class PlannedStep:
    """One step of a session, repeats counted out."""

    role: str  # warmup | work | recovery | cooldown
    block: int | None  # from 1, the session's own blocks; None for warmup and cooldown
    repeat: int  # from 1
    repeats: int
    step: int  # the step's place within its block, from 1
    goal_type: str  # distance | time | energy | open
    goal_value: float | None  # meters, seconds or kcal
    target: dict | None = field(default=None)


@dataclass(frozen=True)
class _Piece:
    """A step as the watch has it: a planned step, or one cut out of it."""

    key: str
    source: int  # index into the planned steps
    goal_type: str
    goal_value: float | None


@dataclass
class RecordedStep:
    key: str | None
    activity_type: str | None
    started_at: datetime | None
    distance: float | None
    duration: float | None
    heart_rate: float | None
    hr_seconds: float = 0.0  # how long `heart_rate` is the average over
    met_goal: bool = False  # the watch's word that the step ran to the goal it had


def _number(value) -> float | None:
    """A usable number out of free-form JSON. The bound keeps an absurd one
    from overflowing further on."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not abs(value) < 1e9:
        return None
    return float(value)


# ── the session ──


def _goal(step: dict) -> tuple[str, float | None]:
    goal = step.get("goal")
    goal = goal if isinstance(goal, dict) else {}
    kind, value, unit = goal.get("type"), _number(goal.get("value")), goal.get("unit")
    if value is None or value <= 0:
        return "open", None
    if kind == "distance":
        return kind, value * {"kilometers": 1000.0, "miles": METERS_PER_MILE}.get(unit, 1.0)
    if kind == "time":
        return kind, value * (60.0 if unit == "minutes" else 1.0)
    if kind == "energy":
        return kind, value
    return "open", None


def _target(step: dict) -> dict | None:
    alert = step.get("alert")
    if not isinstance(alert, dict):
        return None
    kind = alert.get("type")
    if kind in ("heartRateZone", "powerZone"):
        zone = _number(alert.get("zone"))
        return None if zone is None else {"type": kind, "zone": int(zone)}
    if kind not in ("speed", "heartRate", "cadence", "power"):
        return None
    low, high = _number(alert.get("min")), _number(alert.get("max"))
    if low is None or high is None:
        return None
    low, high = min(low, high), max(low, high)
    if kind != "speed":
        return {"type": kind, "min": low, "max": high}
    if alert.get("unit") == "kilometersPerHour":
        low, high = low / 3.6, high / 3.6
    return {
        "type": kind,
        "min": round(low, 3),
        "max": round(high, 3),
        "pace_fast": round(1000 / high, 1) if high > 0.01 else None,
        "pace_slow": round(1000 / low, 1) if low > 0.01 else None,
    }


def _cut(total: float, every: float) -> tuple[int, float | None] | None:
    """How a distance step is cut for an alert every so many meters: so many
    full pieces, then possibly a last one. DistanceAlert.cut in the app."""
    full = math.floor(total / every + 1e-6)
    remainder = total - full * every
    last = None
    if remainder >= every * 0.2:
        last = remainder
    elif remainder > 1:
        full -= 1
        last = every + remainder
    if full < 1 or (full == 1 and last is None):
        return None
    return full, last


def _blocks(composition: dict) -> list[tuple[int, list[dict]]] | None:
    """(repeats, steps) of each block; None when that cannot be read."""
    blocks = composition.get("blocks") or []
    if not isinstance(blocks, list):
        return None
    out = []
    for block in blocks:
        if not isinstance(block, dict) or not isinstance(block.get("steps"), list):
            return None
        repeats = _number(block.get("iterations", 1))
        if repeats is None or repeats < 1 or repeats != int(repeats):
            return None
        if not all(isinstance(step, dict) for step in block["steps"]):
            return None
        out.append((int(repeats), block["steps"]))
    return out if sum(repeats * len(steps) for repeats, steps in out) <= _MAX_STEPS else None


def planned_steps(composition) -> list[PlannedStep]:
    """A session's steps in the order they are run. Empty when the
    composition has none or cannot be read."""
    if not isinstance(composition, dict):
        return []
    blocks = _blocks(composition)
    if blocks is None:
        return []

    def once(role: str) -> list[PlannedStep]:
        step = composition.get(role)
        return [PlannedStep(role, None, 1, 1, 1, *_goal(step), _target(step))] if isinstance(step, dict) else []

    steps = once("warmup")
    for number, (repeats, block) in enumerate(blocks, start=1):
        for repeat in range(1, repeats + 1):
            for place, step in enumerate(block, start=1):
                role = "recovery" if step.get("purpose") in ("recovery", "rest") else "work"
                steps.append(PlannedStep(role, number, repeat, repeats, place, *_goal(step), _target(step)))
    return steps + once("cooldown")


def _lay_out(steps: list[PlannedStep], every: float | None) -> list[_Piece]:
    """The steps as the watch numbers them, with distance alerts every so many
    meters, or without."""

    def cut(step: PlannedStep) -> tuple[list[float], list[float]]:
        """The full pieces of a step and what is left over; both empty when
        it stays whole."""
        if every is None or step.block is None or step.goal_type != "distance":
            return [], []
        pieces = _cut(step.goal_value, every)
        if pieces is None or pieces[0] > _MAX_STEPS:
            return [], []
        full, last = pieces
        return [every] * full, [] if last is None else [float(round(last))]

    # The steps of each part in order: warmup, blocks, cooldown.
    parts: dict[tuple, list[int]] = {}
    for index, step in enumerate(steps):
        parts.setdefault((step.role,) if step.block is None else ("block", step.block), []).append(index)

    out: list[_Piece] = []
    part = 0
    for indices in parts.values():
        first = steps[indices[0]]
        full, last = cut(first) if len(indices) == 1 else ([], [])
        if full:
            # A block that is one step, run once, becomes a repeat of the
            # alert's distance, and what is left over a block of its own.
            out += [_Piece(f"{part}.{n}.0", indices[0], "distance", meters) for n, meters in enumerate(full)]
            part += 1
            if last:
                out.append(_Piece(f"{part}.0.0", indices[0], "distance", last[0]))
                part += 1
            continue
        place, repeat = 0, None
        for index in indices:
            step = steps[index]
            if step.repeat != repeat:
                place, repeat = 0, step.repeat
            full, last = cut(step)
            for goal_type, goal_value in [("distance", m) for m in full + last] or [(step.goal_type, step.goal_value)]:
                out.append(_Piece(f"{part}.{repeat - 1}.{place}", index, goal_type, goal_value))
                place += 1
        part += 1
    return out


# ── the records ──


def _instant(value) -> datetime | None:
    try:
        at = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None
    return at if at.tzinfo is not None else at.replace(tzinfo=timezone.utc)


def recorded_steps(activities) -> list[RecordedStep]:
    """The workout's activity records in the order they were run. One without
    a step's key was not run from a session (a leg of a multisport workout)."""
    out = []
    for activity in activities if isinstance(activities, list) else []:
        if not isinstance(activity, dict):
            continue
        metadata = activity.get("metadata")
        key = metadata.get(STEP_KEY) if isinstance(metadata, dict) else None
        # The phone sends the mark as the text "1".
        met_goal = isinstance(metadata, dict) and metadata.get(STEP_MET_GOAL) in ("1", 1)
        duration, rate = _number(activity.get("duration")), _number(activity.get("averageHeartRate"))
        kind = activity.get("activityType")
        out.append(
            RecordedStep(
                key=str(key) if key is not None else None,
                activity_type=kind if isinstance(kind, str) else None,
                started_at=_instant(activity.get("startDate")),
                distance=_number(activity.get("totalDistance")),
                duration=duration,
                heart_rate=rate,
                hr_seconds=(duration or 0.0) if rate is not None else 0.0,
                met_goal=met_goal,
            )
        )
    if all(step.started_at for step in out):
        out.sort(key=lambda step: step.started_at)
    return out


def _sum(values: Iterable[float | None]) -> float | None:
    """The total, or None when a part of it is unknown."""
    values = list(values)
    return None if not values or any(v is None for v in values) else sum(values)


def _together(records: list[RecordedStep]) -> RecordedStep:
    """Several records of one step as one."""
    rated = [r for r in records if r.heart_rate is not None and r.hr_seconds > 0]
    seconds = sum(r.hr_seconds for r in rated)
    return RecordedStep(
        key=records[0].key,
        activity_type=records[0].activity_type,
        started_at=records[0].started_at,
        distance=_sum(r.distance for r in records),
        duration=_sum(r.duration for r in records),
        heart_rate=sum(r.heart_rate * r.hr_seconds for r in rated) / seconds if seconds else records[0].heart_rate,
        hr_seconds=seconds,
        # The last of them is where the step ended.
        met_goal=records[-1].met_goal,
    )


# ── the two held against each other ──


def _amount(goal_type: str, record: RecordedStep) -> float | None:
    """How much of a goal of this type a record holds; None when that cannot
    be said (an open or energy goal, a distance that was not recorded)."""
    return {"distance": record.distance, "time": record.duration}.get(goal_type)


def _finished(goal_type: str, goal: float, amount: float, record: RecordedStep) -> bool:
    return amount >= goal * DONE_FROM or (record.met_goal and amount >= goal - _MET_GOAL_WITHIN[goal_type])


def _agreement(steps: list[PlannedStep], pieces: list[_Piece], records: list[RecordedStep]) -> int | None:
    """How many of the records finished their step, or None when they are not
    records of these steps."""
    if len(records) > len(pieces) or any(p.key != r.key for p, r in zip(pieces, records)):
        return None
    finished = 0
    # What each rep came to in its repeats, for all but the last record: the
    # run may have ended anywhere in that one.
    ended: dict[tuple, list[tuple[float, bool]]] = defaultdict(list)
    for n, (piece, record) in enumerate(zip(pieces, records)):
        amount = _amount(piece.goal_type, record)
        if amount is None:
            continue
        goal = piece.goal_value
        if amount > goal * (1 + _OVER_SHARE) + _OVER_SLACK[piece.goal_type]:
            return None
        if n == len(records) - 1:
            continue
        done = _finished(piece.goal_type, goal, amount, record)
        finished += done
        step = steps[piece.source]
        if step.role == "work":
            ended[(step.block, piece.key.split(".")[-1], piece.goal_type)].append((amount, done))
    for (_, _, goal_type), repeats in ended.items():
        amounts = [amount for amount, _ in repeats]
        none_done = not any(done for _, done in repeats)
        if none_done and len(amounts) >= _SAME_FROM and max(amounts) - min(amounts) <= _SAME_LENGTH[goal_type]:
            return None
    return finished


def _pace(distance: float | None, duration: float | None) -> float | None:
    return round(duration / distance * 1000, 1) if distance and duration else None


def _shown(pace: float, miles: bool) -> int:
    """A pace in the whole seconds it is shown in."""
    return math.floor(pace * (METERS_PER_MILE / 1000 if miles else 1) + 0.5)


def _verdict(step: PlannedStep, record: RecordedStep, miles: bool) -> tuple[bool | None, str | None]:
    """(in_target, off_target) of one step, of as much of it as was run."""
    target = step.target
    if target is None:
        return None, None
    amount = _amount(step.goal_type, record)
    if step.goal_type in ("distance", "time") and (amount is None or amount < step.goal_value * JUDGED_FROM):
        return None, None
    if target["type"] == "speed":
        pace = _pace(record.distance, record.duration)
        if pace is None:
            return None, None
        if target["pace_fast"] is not None and _shown(pace, miles) < _shown(target["pace_fast"], miles):
            return False, "faster"
        if target["pace_slow"] is not None and _shown(pace, miles) > _shown(target["pace_slow"], miles):
            return False, "slower"
        return True, None
    if target["type"] == "heartRate" and record.heart_rate is not None and (record.duration or 0) >= HEART_RATE_FROM:
        if round(record.heart_rate) < round(target["min"]):
            return False, "lower"
        if round(record.heart_rate) > round(target["max"]):
            return False, "higher"
        return True, None
    return None, None


def _actual(record: RecordedStep | None) -> dict:
    if record is None:
        return dict.fromkeys(("activity_type", "started_at", "distance", "duration", "pace", "average_heart_rate"))
    pace = _pace(record.distance, record.duration)
    return {
        "activity_type": record.activity_type,
        "started_at": record.started_at,
        "distance": None if record.distance is None else round(record.distance, 1),
        "duration": None if record.duration is None else round(record.duration, 1),
        "pace": pace,
        "average_heart_rate": None if record.heart_rate is None else round(record.heart_rate),
    }


def _joined(
    steps: list[PlannedStep], pieces: list[_Piece], records: list[RecordedStep], miles: bool
) -> list[dict]:
    of_step: dict[int, list[RecordedStep]] = defaultdict(list)
    for piece, record in zip(pieces, records):
        of_step[piece.source].append(record)
    rows = []
    for index, step in enumerate(steps):
        record = _together(of_step[index]) if index in of_step else None
        state, in_target, off_target = "not_run", None, None
        if record is not None:
            amount = _amount(step.goal_type, record)
            if step.goal_type in ("open", "energy"):
                state = "done"
            elif amount is None:
                state = None
            else:
                state = "done" if _finished(step.goal_type, step.goal_value, amount, record) else "short"
            in_target, off_target = _verdict(step, record, miles)
        rows.append(
            {
                "role": step.role,
                "block": step.block,
                "repeat": step.repeat,
                "repeats": step.repeats,
                "goal": {"type": step.goal_type, "value": step.goal_value},
                "target": step.target,
                "state": state,
                **_actual(record),
                "in_target": in_target,
                "off_target": off_target,
            }
        )
    return rows


def _as_recorded(records: list[RecordedStep]) -> list[dict]:
    """The records on their own, with nothing said about what they were."""
    planned = dict.fromkeys(
        ("role", "block", "repeat", "repeats", "goal", "target", "state", "in_target", "off_target")
    )
    return [{**planned, **_actual(record)} for record in records]


def join(composition, activities, *, started_at: datetime, miles: bool = False) -> tuple[str | None, list[dict]]:
    """(why not, rows) for the run that started then, its paces judged per
    mile for an athlete who reads them so. Without a reason the rows are the session's steps,
    those that were not run included; with one they are the watch's records
    alone."""
    records = recorded_steps(activities)
    alone = _as_recorded(records)
    # Two records of one step, one after the other, are one step.
    keyed: list[RecordedStep] = []
    for record in records:
        if record.key is None:
            continue
        if keyed and keyed[-1].key == record.key:
            keyed[-1] = _together([keyed[-1], record])
        else:
            keyed.append(record)
    if not keyed:
        return NO_RECORDS, alone
    steps = planned_steps(composition)
    if not steps:
        return NO_PLAN, alone
    if not surely_ran(composition, started_at):
        return CHANGED, alone

    best: int = -1
    found: list[list[dict]] = []
    for every in _ALERTS:
        pieces = _lay_out(steps, every)
        finished = _agreement(steps, pieces, keyed)
        if finished is None or finished < best:
            continue
        if finished > best:
            best, found = finished, []
        rows = _joined(steps, pieces, keyed, miles)
        if rows not in found:
            found.append(rows)
    # Two layouts that fit equally well and say different things: no telling.
    return (None, found[0]) if len(found) == 1 else (DIFFER, alone)


# ── a session that was edited ──


def _fingerprint(composition) -> str:
    return hashlib.sha256(repr(planned_steps(composition)).encode()).hexdigest()[:16]


def _history(composition) -> list[dict]:
    noted = composition.get(HISTORY_KEY) if isinstance(composition, dict) else None
    return [dict(e) for e in noted if isinstance(e, dict)] if isinstance(noted, list) else []


def surely_ran(composition, at: datetime) -> bool:
    """Whether a run that started then can only have been of the steps as they
    are stored."""
    now = _fingerprint(composition)
    arrived: datetime | None = None  # the first moment a version was possible
    possible = set()
    for earlier in _history(composition):
        until = _instant(earlier.get("until"))
        if (arrived is None or at >= arrived) and (until is None or at <= until):
            possible.add(earlier.get("steps"))
        arrived = _instant(earlier.get("since"))
    if arrived is None or at >= arrived:
        possible.add(now)
    return possible == {now}


def with_edit_noted(old, new: dict, *, since: datetime, until: datetime | None) -> dict:
    """The composition to store in place of `old`. When the steps change it
    says what they were, and between which moments the watch went from those to
    these: `until` is None while nothing says that it did. What the caller
    sent under the key does not count: an assistant copies a composition whole
    when it edits one."""
    history = _history(old)
    if history and history[-1].get("until") is None:
        # The watch never had what `old` says, or not for certain: what it had
        # is still the version noted last.
        last = history[-1]
        noted = _instant(last.get("since"))
        last["since"] = (min(noted, since) if noted else since).isoformat()
        last["until"] = until.isoformat() if until else None
    elif _fingerprint(old) != _fingerprint(new):
        history.append(
            {
                "steps": _fingerprint(old),
                "since": since.isoformat(),
                "until": until.isoformat() if until else None,
            }
        )
    return _with_history(new, history)


def with_dropped_edit_noted(stored, edit, *, since: datetime, until: datetime):
    """The stored composition, for an edit that reached the watch and is not
    stored, because the session had been run before it. A run between those
    moments can have been of either, and a later one was not of this."""
    if not isinstance(stored, dict) or not isinstance(edit, dict) or same_steps(stored, edit):
        return stored
    history = _history(stored)
    history.append({"steps": _fingerprint(stored), "since": since.isoformat(), "until": until.isoformat()})
    history.append({"steps": _fingerprint(edit), "since": since.isoformat(), "until": None})
    return _with_history(stored, history)


def with_delivery_noted(composition, *, until: datetime):
    """The composition once the phone has confirmed that it fetched it."""
    history = _history(composition)
    if not history or history[-1].get("until") is not None:
        return composition
    history[-1]["until"] = until.isoformat()
    return _with_history(composition, history)


def same_steps(one, other) -> bool:
    """Whether two compositions ask for the same steps, whatever else differs."""
    return _fingerprint(one) == _fingerprint(other)


def without_history(composition):
    """The composition without the server's own bookkeeping: for every answer,
    and for a session that starts as a copy of another."""
    if not isinstance(composition, dict) or HISTORY_KEY not in composition:
        return composition
    return {key: value for key, value in composition.items() if key != HISTORY_KEY}


def _with_history(composition: dict, history: list[dict]) -> dict:
    now = _fingerprint(composition)
    # Edited back to the version before: as if that edit had not been made.
    while history and history[-1].get("steps") == now:
        history.pop()
    if len(history) > _MAX_HISTORY:
        # What came before the oldest one kept is no longer known.
        history = [{**history[-_MAX_HISTORY], "steps": None}, *history[1 - _MAX_HISTORY :]]
    stored = without_history(composition)
    return {**stored, HISTORY_KEY: history} if history else stored
