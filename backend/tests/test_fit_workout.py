"""A queued session written as a FIT workout file (app/fit_workout.py).

Every file is read back with fitdecode, which checks both checksums and knows
Garmin's names for the numbers. So what these tests compare is what a reader
of the format sees, not the bytes this server meant to write.
"""

import io
import uuid
from datetime import datetime, timedelta, timezone

import fitdecode
import pytest
from fitdecode import profile

from app.fit_workout import _FILE_ID, _WORKOUT, _WORKOUT_STEP, NotAGarminWorkout, _crc, clipped, workout_file

ID = uuid.UUID("11111111-2222-3333-4444-555555555555")
CREATED = datetime(2026, 12, 24, 9, 30, tzinfo=timezone.utc)


def goal(kind, value=None, unit=None):
    return {"type": kind, **({"value": value} if value is not None else {}), **({"unit": unit} if unit else {})}


def step(goal_, alert=None, purpose="work"):
    return {"purpose": purpose, "goal": goal_, **({"alert": alert} if alert else {})}


def session(*blocks, activity="running", location="outdoor", **ends):
    return {"activityType": activity, "location": location, "displayName": "Session", "blocks": list(blocks), **ends}


def once(*steps):
    return {"iterations": 1, "steps": list(steps)}


WHEN = datetime(2026, 12, 26, 7, tzinfo=timezone.utc)


def write(composition, name="Session", session_id=ID, when=WHEN):
    return workout_file(composition, name=name, session_id=session_id, when=when, created=CREATED)


def read(data):
    """The messages of a file: (name, {field: value}), a field that says
    nothing left out."""
    with fitdecode.FitReader(io.BytesIO(data), check_crc=fitdecode.CrcCheck.RAISE) as fit:
        return [
            (f.name, {x.name: x.value for x in f.fields if x.value is not None})
            for f in fit
            if isinstance(f, fitdecode.FitDataMessage)
        ]


def only(data, kind):
    (fields,) = [fields for name, fields in read(data) if name == kind]
    return fields


def steps_of(composition):
    return [fields for name, fields in read(write(composition)) if name == "workout_step"]


OPEN = goal("open")
KM8 = goal("distance", 8, "kilometers")


def test_the_file_as_a_reader_sees_it():
    data = write(session(once(step(KM8))), name="Easy 8 km")
    assert [name for name, _ in read(data)] == ["file_id", "workout", "workout_step"]
    file_id = only(data, "file_id")
    assert file_id["type"] == "workout"
    assert file_id["manufacturer"] == "development"
    assert 0 < file_id["serial_number"] <= 0xFFFFFFFF
    assert file_id["time_created"] == CREATED
    assert only(data, "workout") == {"sport": "running", "num_valid_steps": 1, "wkt_name": "Easy 8 km"}


def test_the_checksums():
    # The check value published for CRC-16/ARC.
    assert _crc(b"123456789") == 0xBB3D
    data = write(session(once(step(KM8))))
    # Over a whole file, its own checksum included, it comes out at zero.
    assert _crc(data) == 0
    assert _crc(data[:14]) == 0


def test_the_numbers_are_the_profiles():
    for number, fields in (_FILE_ID, _WORKOUT, _WORKOUT_STEP):
        known = profile.MESSAGE_TYPES[number].fields
        for name, (field, base_type) in fields.items():
            assert known[field].name == name
            assert known[field].base_type.identifier == base_type, name


@pytest.mark.parametrize(
    "planned, written",
    [
        (goal("distance", 400, "meters"), {"duration_type": "distance", "duration_distance": 400.0}),
        (KM8, {"duration_type": "distance", "duration_distance": 8000.0}),
        (goal("distance", 1, "miles"), {"duration_type": "distance", "duration_distance": 1609.34}),
        (goal("time", 90, "seconds"), {"duration_type": "time", "duration_time": 90.0}),
        (goal("time", 45, "minutes"), {"duration_type": "time", "duration_time": 2700.0}),
        (goal("energy", 300, "kilocalories"), {"duration_type": "calories", "duration_calories": 300}),
        (OPEN, {"duration_type": "open"}),
        # As on the phone: a goal without a usable value runs until the lap button.
        (goal("distance", 0, "meters"), {"duration_type": "open"}),
        (goal("steps", 100), {"duration_type": "open"}),
        (None, {"duration_type": "open"}),
    ],
)
def test_goals(planned, written):
    (fields,) = steps_of(session(once(step(planned))))
    assert {k: v for k, v in fields.items() if k.startswith("duration")} == written


def custom(kind, low, high):
    return {"target_type": kind, f"custom_target_{kind}_low": low, f"custom_target_{kind}_high": high}


@pytest.mark.parametrize(
    "alert, written",
    [
        ({"type": "speed", "min": 3.0, "max": 3.333, "unit": "metersPerSecond"}, custom("speed", 3.0, 3.333)),
        ({"type": "speed", "min": 10.8, "max": 12, "unit": "kilometersPerHour"}, custom("speed", 3.0, 3.333)),
        # Given the wrong way round.
        ({"type": "speed", "min": 4, "max": 3, "unit": "metersPerSecond"}, custom("speed", 3.0, 4.0)),
        # Steps a minute become one foot of them, rounded outwards.
        ({"type": "cadence", "min": 170, "max": 181}, custom("cadence", 85, 91)),
        (None, {"target_type": "open"}),
        ({"type": "mood", "min": 1, "max": 2}, {"target_type": "open"}),
    ],
)
def test_targets(alert, written):
    (fields,) = steps_of(session(once(step(KM8, alert))))
    named = {k: v for k, v in fields.items() if k == "target_type" or k.startswith("custom")}
    assert named == written


def raw_target(composition):
    """The one step's type, value, low and high as the numbers in the file."""
    with fitdecode.FitReader(io.BytesIO(write(composition))) as fit:
        (message,) = [f for f in fit if isinstance(f, fitdecode.FitDataMessage) and f.name == "workout_step"]
    values = {x.def_num: x.raw_value for x in message.fields}
    return values[3], values[4], values[5], values[6]


@pytest.mark.parametrize(
    "alert, activity, written",
    [
        # Below 101 and 1001 a watch reads a percentage.
        ({"type": "heartRate", "min": 140, "max": 155}, "running", (1, 0, 240, 255)),
        ({"type": "power", "min": 200, "max": 230}, "cycling", (4, 0, 1200, 1230)),
        ({"type": "speed", "min": 3, "max": 3.333, "unit": "metersPerSecond"}, "running", (0, 0, 3000, 3333)),
        ({"type": "heartRateZone", "zone": 2}, "running", (1, 2, 0, 0)),
        ({"type": "powerZone", "zone": 7}, "cycling", (4, 7, 0, 0)),
        # On a bike it is revolutions already.
        ({"type": "cadence", "min": 85, "max": 95}, "cycling", (3, 0, 85, 95)),
        ({"type": "cadence", "min": 170, "max": 180}, "running", (3, 0, 85, 90)),
    ],
)
def test_targets_as_they_are_in_the_file(alert, activity, written):
    assert raw_target(session(once(step(KM8, alert)), activity=activity)) == written


def test_a_whole_session_with_repeats():
    fast = {"type": "speed", "min": 4, "max": 4.2, "unit": "metersPerSecond"}
    composition = session(
        {
            "iterations": 6,
            "steps": [
                step(goal("distance", 400, "meters"), fast),
                step(goal("time", 90, "seconds"), purpose="recovery"),
            ],
        },
        once(step(goal("time", 10, "minutes"))),
        {"iterations": 4, "steps": [step(goal("time", 20, "seconds"))]},
        warmup={"goal": goal("time", 15, "minutes")},
        cooldown={"goal": OPEN},
    )
    steps = steps_of(composition)
    assert [s["message_index"] for s in steps] == list(range(8))
    assert [s.get("intensity") for s in steps] == [
        "warmup", "active", "rest", None, "active", "active", None, "cooldown",
    ]
    # Back to the first step of its own block, so many times in all.
    first, second = steps[3], steps[6]
    assert (first["duration_type"], first["duration_step"], first["repeat_steps"]) == ("repeat_until_steps_cmplt", 1, 6)
    assert (second["duration_type"], second["duration_step"], second["repeat_steps"]) == ("repeat_until_steps_cmplt", 5, 4)
    assert first["target_type"] == second["target_type"] == "open"
    assert only(write(composition), "workout")["num_valid_steps"] == 8


@pytest.mark.parametrize(
    "activity, location, sport",
    [
        ("running", "outdoor", "running"),
        ("running", "indoor", "running"),
        ("cycling", "indoor", "cycling"),
        ("walking", "outdoor", "generic"),
        ("hiking", "outdoor", "generic"),
        ("swimming", "outdoor", "generic"),
    ],
)
def test_sports(activity, location, sport):
    workout = only(write(session(once(step(KM8)), activity=activity, location=location)), "workout")
    assert workout["sport"] == sport
    assert "sub_sport" not in workout


@pytest.mark.parametrize(
    "composition, said",
    [
        (session(once(step(KM8)), activity="swimming", location="indoor"), "length of the pool"),
        (session(once(step(KM8)), activity="rowing"), "kind of activity"),
        (session(once(step(KM8)), activity=["running"]), "kind of activity"),
        (session(), "no steps"),
        (session({"iterations": 0, "steps": [step(KM8)]}), "cannot be read"),
        (session({"iterations": 10**8, "steps": [step(KM8)]}), "cannot be read"),
        ({**session(), "blocks": "none"}, "cannot be read"),
        (session(once(step(KM8, {"type": "powerZone", "zone": 9}))), "zones 1 to 7"),
        (session(once(step(KM8, {"type": "heartRateZone", "zone": 0}))), "zones 1 to 5"),
        (session(once(step(goal("distance", 9e8, "kilometers")))), "no watch can count to"),
        (session(once(step(KM8, {"type": "speed", "min": -3, "max": 3}))), "no watch can hold"),
        (None, "kind of activity"),
    ],
)
def test_what_cannot_be_written_says_why(composition, said):
    with pytest.raises(NotAGarminWorkout, match=said):
        write(composition)


def test_names():
    def name_of(name):
        return only(write(session(once(step(KM8))), name=name), "workout")["wkt_name"]

    assert name_of("Tempo “5 × 1 km”") == "Tempo “5 × 1 km”"
    assert name_of("a\tb\nc" + chr(0)) == "a b c"
    assert name_of("") == "Workout"
    assert name_of("é" * 100) == "é" * 30
    # Half a surrogate pair cannot be written at all.
    assert clipped("run " + chr(0xD800), 60) == "run"


def test_the_same_version_is_the_same_file_and_another_one_has_another_number():
    """A watch tells files apart by type, manufacturer, product and serial
    number, so two versions of a session must not share the last."""
    composition = session(once(step(KM8)))
    # The keys in another order, and what the server notes for itself, are no
    # other version.
    same = {**dict(reversed(list(composition.items()))), "stepsHistory": [{"steps": "x"}]}
    assert write(composition) == write(composition) == write(same)

    versions = [
        write(composition),
        write(session(once(step(goal("distance", 6, "kilometers"))))),
        write(session(once(step(KM8, {"type": "heartRateZone", "zone": 2})))),
        write(composition, name="Another name"),
        write(composition, when=WHEN + timedelta(days=1)),
        write(composition, session_id=uuid.uuid4()),
    ]
    assert len({only(v, "file_id")["serial_number"] for v in versions}) == len(versions)
