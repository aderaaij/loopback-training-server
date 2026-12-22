"""app/step_results.py and GET /api/workouts/{id}/steps: a session's steps held
against the watch's records of them. The numbering and the finished lines are
the phone app's (PlanComparison.swift, WorkoutCompositionBuilder.swift)."""

import copy
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import event

from app.step_results import (
    CHANGED,
    DIFFER,
    LATE_EDIT_KEY,
    NO_PLAN,
    NO_RECORDS,
    join,
    planned_steps,
    with_late_edit_noted,
)

START = datetime(2026, 9, 2, 6, 30, tzinfo=timezone.utc)
RUN = "aaaaaaaa-0000-4000-8000-000000000001"


def pace_alert(fast: str, slow: str) -> dict:
    def mps(pace):
        minutes, seconds = pace.split(":")
        return round(1000 / (int(minutes) * 60 + int(seconds)), 2)

    return {"type": "speed", "unit": "metersPerSecond", "min": mps(slow), "max": mps(fast)}


def step(kind, value, unit=None, purpose="work", alert=None) -> dict:
    out = {"purpose": purpose, "goal": {"type": kind, "value": value, "unit": unit}}
    return {**out, "alert": alert} if alert else out


def session(reps=6, meters=800, warmup=True, cooldown=True, alert=None) -> dict:
    out = {
        "displayName": f"{reps} x {meters} m",
        "blocks": [
            {
                "iterations": reps,
                "steps": [
                    step("distance", meters, "meters", alert=alert or pace_alert("4:55", "5:10")),
                    step("time", 90, "seconds", "recovery"),
                ],
            }
        ],
    }
    if warmup:
        out["warmup"] = step("time", 15, "minutes", "warmup")
    if cooldown:
        out["cooldown"] = step("time", 600, "seconds", "cooldown")
    return out


def records(*steps) -> list[dict]:
    """The watch's records, from (key, meters, seconds[, bpm])."""
    out, at = [], START
    for key, meters, seconds, *bpm in steps:
        end = at + timedelta(seconds=seconds)
        out.append(
            {
                "activityType": "running",
                "startDate": at.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "endDate": end.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "duration": seconds,
                "totalDistance": meters,
                "averageHeartRate": bpm[0] if bpm else 150.0,
                "metadata": {"WOIntervalStepKeyPath": key, "WOIntervalStepSuccessful": "1"},
            }
        )
        at = end
    return out


def intervals(reps=6, meters=803.0, seconds=243.0, warmup=True, cooldown=True) -> list[dict]:
    part = 1 if warmup else 0
    out = [("0.0.0", 2300.0, 900.0)] if warmup else []
    for rep in range(reps):
        out += [(f"{part}.{rep}.0", meters, seconds, 168.4), (f"{part}.{rep}.1", 190.0, 90.0)]
    if cooldown:
        out.append((f"{part + 1}.0.0", 1500.0, 600.0))
    return records(*out)


def joined(composition, activities):
    return join(composition, activities, workout_id=RUN)


# ── which record is which step ──


def test_the_warmup_is_part_zero():
    reason, rows = joined(session(), intervals())
    assert reason is None
    assert [r["role"] for r in rows] == ["warmup"] + ["work", "recovery"] * 6 + ["cooldown"]
    third = rows[5]
    assert (third["block"], third["repeat"], third["repeats"]) == (1, 3, 6)
    assert third["goal"] == {"type": "distance", "value": 800.0}
    assert (third["distance"], third["duration"], third["pace"]) == (803.0, 243.0, 302.6)
    assert third["average_heart_rate"] == 168
    assert (third["state"], third["in_target"], third["off_target"]) == ("done", True, None)
    assert rows[0]["goal"] == {"type": "time", "value": 900.0}
    assert (rows[0]["block"], rows[0]["in_target"]) == (None, None)


def test_without_a_warmup_the_first_block_is_part_zero():
    reason, rows = joined(session(warmup=False), intervals(warmup=False))
    assert reason is None
    assert (rows[0]["role"], rows[0]["block"]) == ("work", 1)
    # The same records are another session's when it has a warmup.
    assert joined(session(), intervals(warmup=False))[0] == DIFFER


def test_units_and_purposes_are_read_as_the_app_reads_them():
    steps = planned_steps(
        {
            "blocks": [
                {"iterations": 1, "steps": [step("distance", 2, "miles"), step("time", 2, "minutes", "rest")]},
                {"iterations": 1, "steps": [step("distance", 1.5, "kilometers"), step("open", None)]},
            ]
        }
    )
    assert [(s.role, s.goal_type, s.goal_value) for s in steps] == [
        ("work", "distance", pytest.approx(3218.688)),
        ("recovery", "time", 120.0),
        ("work", "distance", 1500.0),
        ("work", "open", None),
    ]


def test_the_records_may_arrive_in_any_order_and_one_step_in_two():
    run = intervals(reps=2)
    split = records(("1.1.0", 400.0, 120.0, 160.0), ("1.1.0", 402.0, 124.0, 170.0))
    at = datetime.fromisoformat(run[3]["startDate"])
    for half, start in zip(split, (at, at + timedelta(seconds=120))):
        half["startDate"] = start.isoformat()
    reason, rows = joined(session(reps=2), [*reversed(run[:3]), *split, *run[4:]])
    assert reason is None
    assert (rows[3]["distance"], rows[3]["duration"], rows[3]["average_heart_rate"]) == (802.0, 244.0, 165)


# ── each step against its target ──


@pytest.mark.parametrize(
    ("seconds", "in_target", "off_target"),
    [
        (800 * 0.295, True, None),  # 4:55, the fast end itself
        (800 * 0.310, True, None),  # 5:10, the slow end itself
        (800 * 0.293, False, "faster"),
        (800 * 0.312, False, "slower"),
    ],
)
def test_a_pace_target_is_judged_in_the_seconds_it_is_shown_in(seconds, in_target, off_target):
    reason, rows = joined(session(reps=2), intervals(reps=2, meters=800.0, seconds=seconds))
    assert reason is None
    assert (rows[1]["in_target"], rows[1]["off_target"]) == (in_target, off_target)
    assert (rows[1]["target"]["pace_fast"], rows[1]["target"]["pace_slow"]) == (295, 310)


def test_heart_rate_is_judged_and_a_zone_is_not():
    def first(alert):
        return joined(session(reps=1, alert=alert), intervals(reps=1))[1][1]

    # The ends the wrong way round, as the queue may hold them.
    assert first({"type": "heartRate", "min": 175, "max": 160})["in_target"] is True
    assert first({"type": "heartRate", "min": 170, "max": 180})["off_target"] == "lower"
    assert first({"type": "heartRate", "min": 140, "max": 150})["off_target"] == "higher"
    zone = first({"type": "heartRateZone", "zone": 4})
    assert zone["target"] == {"type": "heartRateZone", "zone": 4}
    assert (zone["in_target"], zone["off_target"]) == (None, None)
    assert first({"type": "power", "min": 200, "max": 240})["in_target"] is None


def test_a_run_that_stopped_early_lists_what_was_not_run():
    run = intervals()[:7]  # warmup and three repeats
    run += records(("1.3.0", 300.0, 91.0))
    for index, record in enumerate(run):
        record["startDate"] = (START + timedelta(minutes=5 * index)).isoformat()
    reason, rows = joined(session(), run)
    assert reason is None
    assert len(rows) == 14
    assert (rows[7]["state"], rows[7]["distance"]) == ("short", 300.0)
    # Under half of it: too little to hold against a target.
    assert rows[7]["in_target"] is None
    assert {r["state"] for r in rows[8:]} == {"not_run"}
    assert rows[8]["distance"] is None and rows[8]["goal"]["value"] == 90.0


def test_a_step_moved_on_from_by_hand_is_short():
    run = intervals()
    for index, seconds in ((2, 60.0), (4, 41.0), (6, 74.0), (8, 55.0), (10, 48.0)):
        run[index]["duration"] = seconds
    reason, rows = joined(session(), run)
    assert reason is None
    assert [rows[i]["state"] for i in (2, 4, 6, 8, 10, 12)] == ["short"] * 5 + ["done"]


def test_a_ride_without_distances_is_not_judged_on_pace():
    run = intervals()
    for record in run:
        record["totalDistance"] = None
    reason, rows = joined(session(), run)
    assert reason is None
    assert (rows[1]["pace"], rows[1]["state"], rows[1]["in_target"]) == (None, None, None)


# ── distance alerts ──


def test_pieces_cut_for_distance_alerts_are_added_up_again():
    plan = session(reps=2, meters=2000, cooldown=False)
    run = records(
        ("0.0.0", 2300.0, 900.0),
        ("1.0.0", 1003.0, 300.0, 160.0), ("1.0.1", 1002.0, 306.0, 170.0), ("1.0.2", 190.0, 90.0),
        ("1.1.0", 1001.0, 320.0), ("1.1.1", 1004.0, 322.0), ("1.1.2", 190.0, 90.0),
    )
    reason, rows = joined(plan, run)
    assert reason is None
    assert [r["role"] for r in rows] == ["warmup", "work", "recovery", "work", "recovery"]
    assert (rows[1]["distance"], rows[1]["duration"], rows[1]["average_heart_rate"]) == (2005.0, 606.0, 165)
    assert (rows[1]["in_target"], rows[3]["off_target"]) == (True, "slower")


def test_a_plain_run_cut_by_the_kilometre_moves_the_parts_after_it():
    plan = {
        "warmup": step("time", 600, "seconds"),
        "blocks": [{"iterations": 1, "steps": [step("distance", 3.4, "kilometers")]}],
        "cooldown": step("time", 300, "seconds"),
    }
    run = records(
        ("0.0.0", 1500.0, 600.0),
        ("1.0.0", 1001.0, 330.0), ("1.1.0", 1002.0, 331.0), ("1.2.0", 1001.0, 329.0),
        ("2.0.0", 402.0, 133.0),
        ("3.0.0", 700.0, 300.0),
    )
    reason, rows = joined(plan, run)
    assert reason is None
    assert [(r["role"], r["state"]) for r in rows] == [("warmup", "done"), ("work", "done"), ("cooldown", "done")]
    assert rows[1]["distance"] == 3406.0
    # Per mile it is cut elsewhere, and still one step.
    miles = records(
        ("0.0.0", 1500.0, 600.0),
        ("1.0.0", 1612.0, 530.0), ("2.0.0", 1793.0, 590.0),
        ("3.0.0", 700.0, 300.0),
    )
    assert joined(plan, miles)[1][1]["distance"] == 3405.0


# ── unmatched rather than guessed ──


@pytest.mark.parametrize(
    "stored",
    [
        session(reps=8),  # two repeats more than were run, before the cooldown
        session(reps=5),
        session(meters=600),  # every rep ran past it
        session(meters=1000),  # every rep stopped at the same 803 m
        session(cooldown=False),
        {"blocks": [{"iterations": 1, "steps": [step("distance", 8000, "meters")]}]},
    ],
)
def test_records_of_another_session_are_not_joined(stored):
    reason, rows = joined(stored, intervals())
    assert reason == DIFFER
    # What the watch recorded is still there, with nothing said about it.
    assert len(rows) == 14
    assert rows[1]["distance"] == 803.0
    assert all(r[k] is None for r in rows for k in ("role", "goal", "target", "state", "in_target", "off_target"))


def test_a_missing_record_is_not_skipped_over():
    run = intervals()
    del run[4]
    assert joined(session(), run)[0] == DIFFER


def test_no_records_or_no_steps():
    assert joined(session(), None) == (NO_RECORDS, [])
    assert joined(session(), "junk") == (NO_RECORDS, [])
    leg = {"activityType": "cycling", "startDate": START.isoformat(), "duration": 60, "totalDistance": 1.0}
    reason, rows = joined(session(), [leg, "junk", {}])
    assert reason == NO_RECORDS and rows[0]["activity_type"] == "cycling"
    assert joined({"displayName": "Easy"}, intervals())[0] == NO_PLAN
    assert joined(None, intervals())[0] == NO_PLAN


@pytest.mark.parametrize(
    "blocks",
    [
        [{"iterations": 10**12, "steps": [step("distance", 800)]}],
        [{"iterations": 0, "steps": [step("distance", 800)]}],
        [{"iterations": "6", "steps": [step("distance", 800)]}],
        [{"iterations": 1, "steps": ["run"]}],
        [{"steps": None}],
        ["junk"],
        {"steps": []},
    ],
)
def test_a_composition_that_cannot_be_read_has_no_steps(blocks):
    assert planned_steps({"blocks": blocks}) == []


def test_absurd_numbers_do_not_break_it():
    alert = {"type": "speed", "min": 1e-300, "max": 1e300}
    plan = {"blocks": [{"iterations": 1, "steps": [step("distance", 1e300, "miles", alert=alert)]}]}
    assert planned_steps(plan)[0].goal_type == "open"
    assert joined(plan, records(("0.0.0", 1000.0, 300.0)))[0] is None
    long = {"blocks": [{"iterations": 1, "steps": [step("distance", 9e8, "miles", alert={**alert, "max": 4})]}]}
    assert joined(long, records(("0.0.0", 1000.0, 300.0)))[1][0]["state"] == "short"


# ── a session edited after its run ──


def test_an_edit_after_the_run_is_noted_once_steps_change():
    old = session()
    moved = {**copy.deepcopy(old), "displayName": "Moved", "scheduledDate": "2026-09-03T06:30:00Z"}
    assert LATE_EDIT_KEY not in with_late_edit_noted(old, moved, [RUN])
    faster = session(alert=pace_alert("4:40", "4:50"))
    assert LATE_EDIT_KEY not in with_late_edit_noted(old, faster, [])

    noted = with_late_edit_noted(old, faster, [RUN])
    assert noted[LATE_EDIT_KEY] == [RUN]
    assert joined(noted, intervals())[0] == CHANGED
    # It is about that run only: a later one ran the session as it is now.
    assert join(noted, intervals(), workout_id=str(uuid.uuid4()))[0] is None
    # The note outlives another edit, and one that was sent does not count.
    assert with_late_edit_noted(noted, session(reps=4), [])[LATE_EDIT_KEY] == [RUN]
    assert LATE_EDIT_KEY not in with_late_edit_noted(old, noted, [])


# ── the route ──


def queue(client, composition, title="6 x 800 m") -> str:
    r = client.post("/api/queue", json={"activityType": "running", "title": title, "workoutData": composition})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def upload(client, session_id=None, activities=None) -> str:
    body = {
        "id": str(uuid.uuid4()),
        "activityType": "running",
        "startDate": START.isoformat(),
        "endDate": (START + timedelta(minutes=50)).isoformat(),
        "duration": 3000,
        "totalDistance": 9700,
        "route": [{"latitude": 1.0, "longitude": 1.0}],
    }
    if activities is not None:
        body["activities"] = activities
    if session_id:
        body["planWorkoutId"] = session_id
    r = client.post("/api/workouts", json=body)
    assert r.status_code == 201, r.text
    return body["id"]


def steps_of(client, workout_id) -> dict:
    r = client.get(f"/api/workouts/{workout_id}/steps")
    assert r.status_code == 200, r.text
    return r.json()


def test_the_route_joins_a_run_to_its_session(client_a, client_b, engine):
    session_id = queue(client_a, session())
    run = upload(client_a, session_id, intervals())
    seen: list[str] = []

    def note(conn, cursor, statement, *_):
        seen.append(statement)

    event.listen(engine, "before_cursor_execute", note)
    try:
        answer = steps_of(client_a, run)
    finally:
        event.remove(engine, "before_cursor_execute", note)
    assert (answer["matched"], answer["reason"]) == (True, None)
    assert (answer["session_id"], answer["session_name"]) == (session_id, "6 x 800 m")
    assert len(answer["steps"]) == 14
    assert answer["steps"][1]["target"]["pace_slow"] == 310
    assert answer["steps"][1]["started_at"].startswith("2026-09-02T06:45:00")
    # One key of the samples column, never the column.
    (read,) = [s for s in seen if "workout.data" in s]
    assert "workout.data[" in read and "workout.data AS" not in read

    assert client_b.get(f"/api/workouts/{run}/steps").status_code == 404


def test_the_route_says_why_a_run_is_not_joined(client_a):
    alone = steps_of(client_a, upload(client_a, None, intervals()))
    assert (alone["matched"], alone["reason"], alone["session_id"]) == (False, "no_session", None)
    assert len(alone["steps"]) == 14 and alone["steps"][0]["role"] is None

    session_id = queue(client_a, session())
    run = upload(client_a, session_id)
    assert steps_of(client_a, run)["reason"] == "no_steps_recorded"
    assert client_a.delete(f"/api/queue/{session_id}").status_code == 204
    assert steps_of(client_a, run)["reason"] == "session_gone"


@pytest.mark.parametrize("through", ["queue", "action"])
def test_a_target_changed_after_the_run_unmatches_it(client_a, through):
    """The steps are the same, so nothing in the records gives this away."""
    session_id = queue(client_a, session())
    run = upload(client_a, session_id, intervals())
    faster = session(alert=pace_alert("4:40", "4:50"))
    if through == "queue":
        r = client_a.patch(f"/api/queue/{session_id}", json={"workoutData": faster})
        assert r.status_code == 200, r.text
    else:
        body = {"workoutId": session_id, "action": "edit", "composition": faster}
        r = client_a.post("/api/workouts/actions", json=body)
        assert r.status_code == 201, r.text
        assert client_a.delete(f"/api/workouts/actions/{r.json()['id']}").status_code == 200
    answer = steps_of(client_a, run)
    assert (answer["matched"], answer["reason"]) == (False, "session_changed")


def test_an_edit_before_the_run_leaves_no_note(client_a):
    session_id = queue(client_a, session(reps=4))
    r = client_a.patch(f"/api/queue/{session_id}", json={"workoutData": session()})
    assert r.json()["workout_data"] == session()
    assert steps_of(client_a, upload(client_a, session_id, intervals()))["matched"] is True
