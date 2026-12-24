"""A planned session as a FIT workout file, for a Garmin watch.

The session is the composition the coach queued (`workout_queue.workout_data`:
warmup, blocks of steps that repeat, cooldown). The file is what Garmin's
watches read a structured workout from. Pure: app/routes/watch.py reads the
rows. The layout is described at https://developer.garmin.com/fit/, and the
tests read every file back with fitdecode, whose tables are Garmin's profile.

Read as the phone reads it
    Goals, units and targets go through the readers in app/step_results.py,
    which follow the phone app: a goal without a usable value is "until the
    lap button", a range the wrong way round is turned. So a session is the
    same session on both watches.

What a file holds
    One message naming the file, one for the workout, and one per step. A
    block that repeats is its steps once, followed by a repeat step that says
    from which step to start again and how many times in all. The repeat steps
    count in `num_valid_steps`, as in Garmin's current documentation; the
    older samples of its SDK leave them out.

Targets
    A zone is given by its number, and the watch looks up what it is for its
    owner. A range is given as two limits with the zone left at 0. Garmin
    keeps the low numbers of a range for percentages, so a heart rate is
    written as bpm + 100 and a power as watts + 1000: without that, 150 bpm
    would be read as 50 bpm. Speed is in millimetres per second.

    Cadence on foot is planned in steps per minute, both feet, and written
    halved: the unit of the field is revolutions per minute, which is how
    Garmin's activity files count running, one foot at a time. NOT CHECKED ON
    A WATCH: Garmin's page on workout files also speaks of "steps per minute"
    for this field. If a watch shows half the cadence that was planned,
    `_ON_FOOT` is what to empty.

Which file it is
    A watch tells files apart by the type, manufacturer, product and serial
    number together. So the serial number is made from what the file is about:
    the session, its date, its name and its steps. The same version of a
    session is the same file, byte for byte, and another version is another
    file, also when the difference is only in the date.

Sports
    Garmin's documentation lists the sports a watch takes a workout for:
    running and cycling, without a sub-sport, pool swimming, a few kinds of
    gym work, and "custom", which is the generic sport. So a treadmill run is
    written as a run, and a walk, a hike and a swim in open water as custom.
    A pool workout needs the length of the pool, which a session does not
    say, and one with a made-up length would count the wrong distance: that
    one is refused, in words.

Encoder
    The encoder in tests/fit_writer.py stays its own: it writes activities to
    test the reader, and a mistake shared by the two would test nothing.
"""

import hashlib
import json
import math
import struct
import uuid
from datetime import datetime, timezone

from app.step_results import _blocks, _goal, _target, without_history

MEDIA_TYPE = "application/fit"

_EPOCH = datetime(1989, 12, 31, tzinfo=timezone.utc)

# Message numbers, and per message its fields: (number, base type).
_ENUM, _UINT16, _UINT32, _UINT32Z, _STRING = 0x00, 0x84, 0x86, 0x8C, 0x07
_PACKED = {_ENUM: "B", _UINT16: "H", _UINT32: "I", _UINT32Z: "I"}
# What a field holds when there is nothing to say.
_NOTHING = {_ENUM: 0xFF, _UINT16: 0xFFFF, _UINT32: 0xFFFFFFFF, _UINT32Z: 0}

_FILE_ID = (
    0,
    {
        "type": (0, _ENUM),
        "manufacturer": (1, _UINT16),
        "product": (2, _UINT16),
        "serial_number": (3, _UINT32Z),
        "time_created": (4, _UINT32),
    },
)
_WORKOUT = (26, {"sport": (4, _ENUM), "num_valid_steps": (6, _UINT16), "wkt_name": (8, _STRING)})
_WORKOUT_STEP = (
    27,
    {
        "message_index": (254, _UINT16),
        "duration_type": (1, _ENUM),
        "duration_value": (2, _UINT32),
        "target_type": (3, _ENUM),
        "target_value": (4, _UINT32),
        "custom_target_value_low": (5, _UINT32),
        "custom_target_value_high": (6, _UINT32),
        "intensity": (7, _ENUM),
    },
)

_FILE_IS_WORKOUT = 5
# "development": for software without a manufacturer number of its own.
_MANUFACTURER = 255

_TIME, _DISTANCE, _CALORIES, _UNTIL_LAP, _REPEAT = 0, 1, 4, 5, 6
_SPEED, _HEART_RATE, _NO_TARGET, _CADENCE, _POWER = 0, 1, 2, 3, 4
_ACTIVE, _REST, _WARMUP, _COOLDOWN = 0, 1, 2, 3

_GENERIC, _RUNNING, _CYCLING = 0, 1, 2
_SPORTS = {"running": _RUNNING, "cycling": _CYCLING, "walking": _GENERIC, "hiking": _GENERIC, "swimming": _GENERIC}
# Whose cadence is steps per minute in a session and one foot's in the file.
_ON_FOOT = {"running", "walking", "hiking"}

_BPM_FROM = 100
_WATTS_FROM = 1000
_ZONES = {"heartRateZone": (_HEART_RATE, 5, "Heart rate"), "powerZone": (_POWER, 7, "Power")}

# Bytes of the name, not counting the zero that ends it. A field holds 255 at
# most; a watch face shows far fewer.
_NAME_BYTES = 60


class NotAGarminWorkout(ValueError):
    """This session cannot be written as one. The text says why, for the
    athlete to read."""


def clipped(text: str, most: int) -> str:
    """The text without control characters, cut to so many bytes of UTF-8 and
    never in the middle of a character."""
    plain = "".join(c if c.isprintable() else " " for c in text)
    return " ".join(plain.split()).encode("utf-8", "ignore")[:most].decode("utf-8", "ignore").strip()


def _serial(composition: dict, name: str, session_id: uuid.UUID, when: datetime | None) -> int:
    """A number for this version of the session, never 0, which is the
    field's own "nothing"."""
    said = json.dumps(
        [str(session_id), when.astimezone(timezone.utc).isoformat() if when else None, name, without_history(composition)],
        sort_keys=True,
        default=str,
    )
    return int.from_bytes(hashlib.sha256(said.encode()).digest()[:4], "big") or 1


def workout_file(
    composition, *, name: str, session_id: uuid.UUID, when: datetime | None, created: datetime
) -> bytes:
    """The session planned for `when` as the bytes of a .fit file. Raises
    NotAGarminWorkout."""
    composition = composition if isinstance(composition, dict) else {}
    activity = composition.get("activityType")
    if not isinstance(activity, str) or activity not in _SPORTS:
        raise NotAGarminWorkout("This kind of activity cannot be sent to a Garmin watch as a workout.")
    if activity == "swimming" and composition.get("location") == "indoor":
        raise NotAGarminWorkout(
            "A pool workout needs the length of the pool, which this session does not say, "
            "so it cannot be sent to a Garmin watch."
        )
    steps = _steps(composition, activity)
    seconds = int((created - _EPOCH).total_seconds())
    return _file(
        _message(
            _FILE_ID,
            {
                "type": _FILE_IS_WORKOUT,
                "manufacturer": _MANUFACTURER,
                "product": 0,
                "serial_number": _serial(composition, name, session_id, when),
                "time_created": seconds if 0 <= seconds < 0xFFFFFFFF else None,
            },
        ),
        _message(
            _WORKOUT,
            {
                "sport": _SPORTS[activity],
                "num_valid_steps": len(steps),
                "wkt_name": clipped(name, _NAME_BYTES) or "Workout",
            },
        ),
        # One definition for all steps: they have the same fields, in use or not.
        _definition(_WORKOUT_STEP),
        *(_data(_WORKOUT_STEP, {"message_index": index, **step}) for index, step in enumerate(steps)),
    )


# ── the steps ──


def _steps(composition: dict, activity: str) -> list[dict]:
    blocks = _blocks(composition)
    if blocks is None:
        raise NotAGarminWorkout("The steps of this session cannot be read.")
    steps = []
    if isinstance(composition.get("warmup"), dict):
        steps.append(_step(composition["warmup"], _WARMUP, activity))
    for repeats, block in blocks:
        first = len(steps)
        for step in block:
            # Rest and not the newer "recovery", as Garmin's own examples have it.
            resting = step.get("purpose") in ("recovery", "rest")
            steps.append(_step(step, _REST if resting else _ACTIVE, activity))
        if repeats > 1 and block:
            steps.append(
                {
                    "duration_type": _REPEAT,
                    "duration_value": first,
                    "target_type": _NO_TARGET,
                    "target_value": repeats,
                }
            )
    if isinstance(composition.get("cooldown"), dict):
        steps.append(_step(composition["cooldown"], _COOLDOWN, activity))
    if not steps:
        raise NotAGarminWorkout("This session has no steps, so there is nothing to put on a watch.")
    return steps


def _step(step: dict, intensity: int, activity: str) -> dict:
    return {**_duration(step), **_effort(step, activity), "intensity": intensity}


def _whole(value: float, what: str) -> int:
    """The number as the file holds it: never 0, which would end the step at
    once, and never one the field has no room for."""
    whole = max(1, round(value))
    if whole >= 0xFFFFFFFF:
        raise NotAGarminWorkout(f"A step of this session has {what} no watch can count to.")
    return whole


def _duration(step: dict) -> dict:
    kind, value = _goal(step)
    if kind == "distance":
        return {"duration_type": _DISTANCE, "duration_value": _whole(value * 100, "a distance")}
    if kind == "time":
        return {"duration_type": _TIME, "duration_value": _whole(value * 1000, "a time")}
    if kind == "energy":
        return {"duration_type": _CALORIES, "duration_value": _whole(value, "an energy")}
    return {"duration_type": _UNTIL_LAP}


def _effort(step: dict, activity: str) -> dict:
    target = _target(step)
    if target is None:
        return {"target_type": _NO_TARGET, "target_value": 0}
    kind = target["type"]
    if kind in _ZONES:
        target_type, zones, called = _ZONES[kind]
        if not 1 <= target["zone"] <= zones:
            raise NotAGarminWorkout(
                f"{called} zone {target['zone']} does not exist on a Garmin watch, which has zones 1 to {zones}."
            )
        return {
            "target_type": target_type,
            "target_value": target["zone"],
            "custom_target_value_low": 0,
            "custom_target_value_high": 0,
        }
    low, high = target["min"], target["max"]
    if kind == "speed":
        return _range(_SPEED, round(low * 1000), round(high * 1000))
    if kind == "heartRate":
        return _range(_HEART_RATE, max(1, round(low)) + _BPM_FROM, max(1, round(high)) + _BPM_FROM)
    if kind == "power":
        return _range(_POWER, max(1, round(low)) + _WATTS_FROM, max(1, round(high)) + _WATTS_FROM)
    if activity in _ON_FOOT:
        # Outwards, so that a cadence that was right stays right.
        return _range(_CADENCE, math.floor(low / 2), math.ceil(high / 2))
    return _range(_CADENCE, round(low), round(high))


def _range(target_type: int, low: int, high: int) -> dict:
    if low < 0 or high < 1 or high >= 0xFFFFFFFF:
        raise NotAGarminWorkout("A step of this session has a target no watch can hold.")
    return {
        "target_type": target_type,
        "target_value": 0,
        "custom_target_value_low": low,
        "custom_target_value_high": high,
    }


# ── the bytes ──


def _definition(kind: tuple, values: dict | None = None) -> bytes:
    """What follows of this kind, field by field; little-endian. A text's
    length is part of it, so those need their values."""
    number, fields = kind
    out = struct.pack("<BBBHB", 0x40, 0, 0, number, len(fields))
    for name, (field, base_type) in fields.items():
        size = len(values[name]) if base_type == _STRING else struct.calcsize(_PACKED[base_type])
        out += struct.pack("<BBB", field, size, base_type)
    return out


def _data(kind: tuple, values: dict) -> bytes:
    out = bytes(1)
    for name, (_, base_type) in kind[1].items():
        value = values.get(name)
        if base_type == _STRING:
            out += value
        else:
            out += struct.pack("<" + _PACKED[base_type], _NOTHING[base_type] if value is None else value)
    return out


def _message(kind: tuple, values: dict) -> bytes:
    # A text ends in a zero.
    values = {k: v.encode("utf-8") + bytes(1) if isinstance(v, str) else v for k, v in values.items()}
    return _definition(kind, values) + _data(kind, values)


def _file(*parts: bytes) -> bytes:
    body = b"".join(parts)
    # Header size, protocol 1.0, profile version, size of the body.
    header = struct.pack("<BBHI4s", 14, 0x10, 2100, len(body), b".FIT")
    content = header + struct.pack("<H", _crc(header)) + body
    return content + struct.pack("<H", _crc(content))


def _crc(data: bytes) -> int:
    """CRC-16/ARC, the checksum of a FIT file."""
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc
