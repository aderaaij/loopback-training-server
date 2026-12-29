"""app/step_results.py and GET /api/workouts/{id}/steps: a session's steps held
against the watch's records of them. The numbering and the finished lines are
the phone app's (PlanComparison.swift, WorkoutCompositionBuilder.swift)."""

import copy
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import event

from app.models.queue import WorkoutQueue
from app.step_results import (
    CHANGED,
    DIFFER,
    HISTORY_KEY,
    NO_PLAN,
    NO_RECORDS,
    join,
    planned_steps,
    recorded_steps,
    with_delivery_noted,
    with_edit_noted,
    without_history,
)

START = datetime(2026, 9, 2, 6, 30, tzinfo=timezone.utc)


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


def records(*steps, seen_through=False) -> list[dict]:
    """The watch's records, from (key, meters, seconds[, bpm]). `seen_through`
    puts the watch's mark on each, that it ran to its goal."""
    mark = {"WOIntervalStepSuccessful": "1"} if seen_through else {}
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
                "metadata": {"WOIntervalStepKeyPath": key, **mark},
            }
        )
        at = end
    return out


def intervals(reps=6, meters=803.0, seconds=243.0, warmup=True, cooldown=True, seen_through=False) -> list[dict]:
    part = 1 if warmup else 0
    out = [("0.0.0", 2300.0, 900.0)] if warmup else []
    for rep in range(reps):
        out += [(f"{part}.{rep}.0", meters, seconds, 168.4), (f"{part}.{rep}.1", 190.0, 90.0)]
    if cooldown:
        out.append((f"{part + 1}.0.0", 1500.0, 600.0))
    return records(*out, seen_through=seen_through)


def joined(composition, activities, **how):
    return join(composition, activities, **{"started_at": START, **how})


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
    assert (rows[1]["target"]["pace_fast"], rows[1]["target"]["pace_slow"]) == (295.0, 309.6)


def test_heart_rate_is_judged_and_a_zone_is_not():
    def first(alert):
        return joined(session(reps=1, alert=alert), intervals(reps=1, seconds=300.0))[1][1]

    # The ends the wrong way round, as the queue may hold them.
    assert first({"type": "heartRate", "min": 175, "max": 160})["in_target"] is True
    assert first({"type": "heartRate", "min": 170, "max": 180})["off_target"] == "lower"
    assert first({"type": "heartRate", "min": 140, "max": 150})["off_target"] == "higher"
    zone = first({"type": "heartRateZone", "zone": 4})
    assert zone["target"] == {"type": "heartRateZone", "zone": 4}
    assert (zone["in_target"], zone["off_target"]) == (None, None)
    assert first({"type": "power", "min": 200, "max": 240})["in_target"] is None


@pytest.mark.parametrize(
    ("per_mile", "in_target", "off_target"),
    [(479, False, "faster"), (480, True, None), (500, True, None), (501, False, "slower")],
)
def test_a_target_in_miles_is_judged_in_seconds_per_mile(per_mile, in_target, off_target):
    alert = {"type": "speed", "min": 1609.344 / 500, "max": 1609.344 / 480}  # 8:00 to 8:20
    run = intervals(reps=1, meters=804.672, seconds=per_mile / 2)
    row = joined(session(reps=1, alert=alert), run, miles=True)[1][1]
    assert (row["in_target"], row["off_target"]) == (in_target, off_target)
    shown = [round(row["target"][end] * 1.609344) for end in ("pace_fast", "pace_slow")]
    assert shown == [480, 500]


def test_heart_rate_is_not_judged_on_a_short_step():
    """It trails the effort: the average over four minutes is low, over a
    short rest high, whatever the athlete did."""
    plan = session(reps=1, alert={"type": "heartRate", "min": 170, "max": 180})
    plan["blocks"][0]["steps"][1]["alert"] = {"type": "heartRate", "min": 100, "max": 120}
    rows = joined(plan, intervals(reps=1, seconds=299.0))[1]
    assert [(r["average_heart_rate"], r["in_target"], r["off_target"]) for r in rows[1:3]] == [
        (168, None, None),
        (150, None, None),
    ]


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


@pytest.mark.parametrize("seconds", [(60.0, 61.0, 90.0), (60.0, 61.0, 60.5)])
def test_rests_cut_at_the_same_moment_do_not_unmatch_the_session(seconds):
    run = intervals(reps=3)
    for index, value in zip((2, 4, 6), seconds):
        run[index]["duration"] = value
    reason, rows = joined(session(reps=3), run)
    assert reason is None
    assert [rows[i]["state"] for i in (2, 4)] == ["short", "short"]


def test_two_reps_of_three_cut_at_the_same_point_are_two_reps_cut():
    run = intervals(reps=3)
    run[1]["totalDistance"], run[3]["totalDistance"] = 600.0, 603.0
    reason, rows = joined(session(reps=3), run)
    assert reason is None
    assert [rows[i]["state"] for i in (1, 3, 5)] == ["short", "short", "done"]


def strides(reps=2) -> dict:
    """So many strides of 20 seconds with a minute easy."""
    block = {"iterations": reps, "steps": [step("time", 20, "seconds"), step("time", 60, "seconds", "recovery")]}
    return {"displayName": "Strides", "blocks": [block]}


def test_a_step_the_watch_saw_through_is_finished_a_moment_under_its_goal():
    """The watch can have a step that ran its time down as a moment less. It
    marks a step it saw through, and leaves one ended by hand unmarked."""
    run = records(("0.0.0", 70.0, 19.4), ("0.0.1", 95.0, 60.0), ("0.1.0", 71.0, 19.4), ("0.1.1", 96.0, 60.0))
    run[0]["metadata"]["WOIntervalStepSuccessful"] = "1"
    reason, rows = joined(strides(), run)
    assert reason is None
    assert [row["state"] for row in rows] == ["done", "done", "short", "done"]


def test_a_step_well_under_its_goal_is_short_whatever_the_watch_marked():
    """The mark is about the goal the watch had, which the stored session need
    not be."""
    run = records(
        ("0.0.0", 55.0, 15.0), ("0.0.1", 95.0, 60.0), ("0.1.0", 71.0, 20.0), ("0.1.1", 96.0, 60.0), seen_through=True
    )
    reason, rows = joined(strides(), run)
    assert reason is None
    assert [row["state"] for row in rows] == ["short", "done", "done", "done"]


def test_reps_the_watch_saw_through_at_another_goal_are_not_the_sessions():
    def run(seconds):
        each = ((0, 55.0, seconds), (1, 95.0, 60.0))
        return records(*[(f"0.{rep}.{place}", *ran) for rep in range(3) for place, *ran in each], seen_through=True)

    assert joined(strides(3), run(15.0))[0] == DIFFER
    assert joined(session(reps=6, meters=1000), intervals(seen_through=True))[0] == DIFFER
    # A moment under their goal they are the session's.
    reason, rows = joined(strides(3), run(19.4))
    assert reason is None
    assert [row["state"] for row in rows] == ["done"] * 6


def test_of_two_records_of_one_step_the_last_says_how_it_ended():
    run = records(("0.0.0", 28.0, 8.0), ("0.0.0", 42.0, 11.4), ("0.0.1", 95.0, 60.0), ("0.1.0", 71.0, 20.0))
    run[1]["metadata"]["WOIntervalStepSuccessful"] = "1"
    assert joined(strides(), run)[1][0]["state"] == "done"
    del run[1]["metadata"]["WOIntervalStepSuccessful"]
    run[0]["metadata"]["WOIntervalStepSuccessful"] = "1"
    assert joined(strides(), run)[1][0]["state"] == "short"


@pytest.mark.parametrize(("mark", "met"), [("1", True), (1, True), ("0", False), (0, False), (None, False), ("yes", False)])
def test_the_watchs_mark_is_the_value_one(mark, met):
    """The phone sends what Health holds as text."""
    record = records(("0.0.0", 70.0, 20.0))[0]
    record["metadata"]["WOIntervalStepSuccessful"] = mark
    assert recorded_steps([record])[0].met_goal is met
    assert recorded_steps(records(("0.0.0", 70.0, 20.0)))[0].met_goal is False
    assert recorded_steps([{**record, "metadata": None}])[0].met_goal is False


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


# ── a session that was edited ──

FASTER = session(alert=pace_alert("4:40", "4:50"))
HOUR = timedelta(hours=1)


def run_at(composition, at) -> str | None:
    return joined(composition, intervals(), started_at=at)[0]


def test_an_edit_that_leaves_the_steps_alone_is_not_noted():
    old = session()
    moved = {**copy.deepcopy(old), "displayName": "Moved", "scheduledDate": "2026-09-03T06:30:00Z"}
    assert with_edit_noted(old, moved, since=START, until=None) == moved


def test_an_edit_through_the_phone_counts_once_the_phone_had_it():
    queued, taken = START, START + 2 * HOUR
    stored = with_edit_noted(session(), FASTER, since=queued, until=taken)
    assert run_at(stored, queued - HOUR) == CHANGED  # the version before
    assert run_at(stored, queued + HOUR) == CHANGED  # one or the other
    assert run_at(stored, taken + HOUR) is None


def test_an_edit_the_phone_was_not_told_of_stays_open():
    stored = with_edit_noted(session(), FASTER, since=START, until=None)
    assert run_at(stored, START - HOUR) == CHANGED
    assert run_at(stored, START + 100 * HOUR) == CHANGED
    # Until the phone confirms the item, or acknowledges an edit of it, the
    # same steps included.
    for later in (
        with_delivery_noted(stored, until=START + 3 * HOUR),
        with_edit_noted(stored, FASTER, since=START + HOUR, until=START + 3 * HOUR),
    ):
        assert run_at(later, START + 2 * HOUR) == CHANGED
        assert run_at(later, START + 4 * HOUR) is None


def test_an_edit_that_is_taken_back_leaves_nothing_behind():
    never_sent = with_edit_noted(session(), FASTER, since=START, until=None)
    assert with_edit_noted(never_sent, session(), since=START + HOUR, until=None) == session()

    sent = with_edit_noted(session(), FASTER, since=START, until=START + HOUR)
    back = with_edit_noted(sent, session(), since=START + 5 * HOUR, until=START + 6 * HOUR)
    assert run_at(back, START - HOUR) is None  # ran these very steps
    assert run_at(back, START + 3 * HOUR) == CHANGED  # ran the faster ones
    assert run_at(back, START + 7 * HOUR) is None


def test_what_the_caller_says_about_earlier_versions_does_not_count():
    noted = with_edit_noted(session(), FASTER, since=START, until=None)
    assert with_edit_noted(FASTER, noted, since=START, until=None) == FASTER
    assert without_history(noted) == FASTER
    assert without_history(None) is None


def test_the_history_is_bounded_and_forgets_on_the_safe_side():
    stored = session()
    for n in range(60):
        at = START + n * HOUR
        stored = with_edit_noted(stored, session(meters=400 + n), since=at, until=at)
    stored = with_edit_noted(stored, session(), since=START + 60 * HOUR, until=START + 60 * HOUR)
    assert len(stored[HISTORY_KEY]) == 20
    assert run_at(stored, START - HOUR) == CHANGED
    assert run_at(stored, START + 61 * HOUR) is None


# ── the route ──


def queue(client, composition, title="6 x 800 m") -> str:
    r = client.post("/api/queue", json={"activityType": "running", "title": title, "workoutData": composition})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def upload(client, session_id=None, activities=None, start=START) -> str:
    body = {
        "id": str(uuid.uuid4()),
        "activityType": "running",
        "startDate": start.isoformat(),
        "endDate": (start + timedelta(minutes=50)).isoformat(),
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
    assert answer["steps"][1]["target"]["pace_slow"] == 309.6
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
    # Deleted, the run still has its own copy (app/session_as_run.py), unless
    # it was never certain which version was run.
    assert client_a.delete(f"/api/queue/{session_id}").status_code == 204
    assert steps_of(client_a, run)["reason"] == "no_steps_recorded"
    session_id = queue(client_a, session())
    assert client_a.patch(f"/api/workouts/queue/{session_id}").status_code == 204
    patched(client_a, session_id, FASTER)
    run = upload(client_a, session_id, intervals(), datetime.now(timezone.utc) + HOUR)
    assert client_a.delete(f"/api/queue/{session_id}").status_code == 204
    assert steps_of(client_a, run)["reason"] == "session_gone"


def acknowledged_edit(client, session_id, composition) -> None:
    body = {"workoutId": session_id, "action": "edit", "composition": composition}
    r = client.post("/api/workouts/actions", json=body)
    assert r.status_code == 201, r.text
    assert client.delete(f"/api/workouts/actions/{r.json()['id']}").status_code == 200


def patched(client, session_id, composition) -> None:
    r = client.patch(f"/api/queue/{session_id}", json={"workoutData": composition})
    assert r.status_code == 200, r.text


@pytest.mark.parametrize("change", [patched, acknowledged_edit])
@pytest.mark.parametrize("uploaded_first", [True, False])
def test_a_target_changed_after_the_run(client_a, change, uploaded_first):
    """The steps are the same, so nothing in the records gives this away. A
    run the server had by then keeps the session as it was run. On a cold
    start the app acknowledges edits before it uploads the run, and then it
    is not known."""
    session_id = queue(client_a, session())
    assert client_a.patch(f"/api/workouts/queue/{session_id}").status_code == 204
    started = datetime.now(timezone.utc) - 3 * HOUR
    run = upload(client_a, session_id, intervals(), started) if uploaded_first else None
    planned_target = steps_of(client_a, run)["steps"][1]["target"] if run else None
    change(client_a, session_id, FASTER)
    run = run or upload(client_a, session_id, intervals(), started)
    answer = steps_of(client_a, run)
    if uploaded_first:
        assert answer["steps"][1]["target"] == planned_target
        assert (answer["matched"], answer["reason"]) == (True, None)
    else:
        assert (answer["matched"], answer["reason"]) == (False, "session_changed")

    change(client_a, session_id, session())
    assert steps_of(client_a, run)["matched"] is True


def test_an_edit_counts_for_the_runs_after_it_once_the_watch_can_have_it(client_a):
    later = datetime.now(timezone.utc) + HOUR
    # Fetched after the edit.
    fetched = queue(client_a, session(reps=4))
    patched(client_a, fetched, session())
    assert client_a.patch(f"/api/workouts/queue/{fetched}").status_code == 204
    assert steps_of(client_a, upload(client_a, fetched, intervals(), later))["matched"] is True
    # Edited on the server while the watch had it, which the watch never hears.
    on_watch = queue(client_a, session())
    assert client_a.delete(f"/api/workouts/queue/{on_watch}").status_code == 204
    patched(client_a, on_watch, FASTER)
    run = upload(client_a, on_watch, intervals(seconds=228.0), later)
    assert steps_of(client_a, run)["reason"] == "session_changed"
    # And then sent to it.
    acknowledged_edit(client_a, on_watch, FASTER)
    assert steps_of(client_a, run)["matched"] is True


def test_the_history_stays_on_the_server(client_a, session_factory):
    def stored(session_id):
        with session_factory() as db:
            return db.get(WorkoutQueue, uuid.UUID(session_id)).workout_data

    copied = with_edit_noted(session(), FASTER, since=START, until=None)
    session_id = queue(client_a, copied)
    assert stored(session_id) == FASTER
    r = client_a.patch(f"/api/queue/{session_id}", json={"workoutData": session()})
    assert HISTORY_KEY in stored(session_id)
    run = upload(client_a, session_id)
    for answer in (
        r,
        client_a.get("/api/queue"),
        client_a.get("/api/workouts/queue"),
        client_a.get(f"/api/workouts/{run}/context"),
    ):
        assert answer.status_code == 200
        assert "6 x 800 m" in answer.text and HISTORY_KEY not in answer.text


def test_a_run_is_judged_in_the_athletes_units(client_a):
    alert = {"type": "speed", "min": 1609.344 / 500, "max": 1609.344 / 480}
    session_id = queue(client_a, session(reps=1, alert=alert))
    run = upload(client_a, session_id, intervals(reps=1, meters=804.672, seconds=239.5))  # 7:59 per mile
    assert steps_of(client_a, run)["steps"][1]["in_target"] is True
    assert client_a.put("/api/me/units", json={"units": "imperial"}).status_code == 200
    assert steps_of(client_a, run)["steps"][1]["off_target"] == "faster"
