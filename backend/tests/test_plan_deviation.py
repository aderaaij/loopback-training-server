"""PUT and DELETE /api/workouts/{id}/plan-deviation: the phone records how a
run differed from the session it counts for, the athlete says why, and the
coach reads both on the workout."""

import uuid

SCHEDULED = "2026-07-20T08:00:00+00:00"
STARTED = "2026-07-20T08:05:00+00:00"
ENDED = "2026-07-20T08:40:00+00:00"

SHORTER = {
    "kind": "shorter",
    "measure": "distance",
    "planned": 8000,
    "actual": 5210.44,
    "stepsPlanned": 3,
    "stepsCompleted": 1,
    "sessionName": "Easy 8K",
}


def make_session(client, title="Easy 8K"):
    r = client.post(
        "/api/queue",
        json={
            "activityType": "running",
            "title": title,
            "scheduledDate": SCHEDULED,
            "workoutData": {"displayName": title, "scheduledDate": SCHEDULED},
        },
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def workout_payload(workout_id, plan_workout_id=None):
    payload = {
        "id": workout_id,
        "activityType": "running",
        "startDate": STARTED,
        "endDate": ENDED,
        "duration": 2100,
        "totalDistance": 5210.44,
    }
    if plan_workout_id:
        payload["planWorkoutId"] = plan_workout_id
    return payload


def make_workout(client, plan_workout_id=None):
    workout_id = str(uuid.uuid4())
    r = client.post("/api/workouts", json=workout_payload(workout_id, plan_workout_id))
    assert r.status_code == 201, r.text
    return workout_id


def planned_run(client):
    """A session and the run that counts for it."""
    session_id = make_session(client)
    return session_id, make_workout(client, plan_workout_id=session_id)


def put(client, workout_id, **changes):
    return client.put(f"/api/workouts/{workout_id}/plan-deviation", json={**SHORTER, **changes})


def stored(client, workout_id):
    r = client.get(f"/api/workouts/{workout_id}", params={"include_samples": "false"})
    assert r.status_code == 200, r.text
    return r.json()["plan_deviation"]


def test_a_run_has_no_deviation_until_one_is_recorded(client_a):
    _, wid = planned_run(client_a)
    assert stored(client_a, wid) is None
    assert client_a.get("/api/workouts").json()[0]["plan_deviation"] is None
    assert client_a.get(f"/api/workouts/{wid}/context").json()["plan_deviation"] is None


def test_the_comparison_is_stored_and_read_with_the_run(client_a):
    _, wid = planned_run(client_a)

    r = put(client_a, wid)
    assert r.status_code == 200, r.text
    record = r.json()
    assert record["kind"] == "shorter"
    assert record["difference"] is None
    assert record["measure"] == "distance"
    assert record["planned"] == 8000
    assert record["actual"] == 5210.4  # rounded: nobody reads the noise
    assert record["steps_planned"] == 3
    assert record["steps_completed"] == 1
    assert record["session_name"] == "Easy 8K"
    assert record["reason"] is None
    assert record["note"] is None
    assert record["answered_at"] is None
    assert record["detected_at"]

    # The three places the coach reads a run from.
    assert stored(client_a, wid) == record
    assert client_a.get("/api/workouts").json()[0]["plan_deviation"] == record
    assert client_a.get(f"/api/workouts/{wid}/context").json()["plan_deviation"] == record
    assert client_a.get(f"/api/workouts/{wid}").json()["plan_deviation"] == record


def test_the_answer_is_stored_with_the_comparison(client_a):
    _, wid = planned_run(client_a)
    put(client_a, wid)

    r = put(client_a, wid, reason="pain", note="  Left calf tightened at 5 km.  ")
    assert r.status_code == 200, r.text
    record = r.json()
    assert record["reason"] == "pain"
    assert record["note"] == "Left calf tightened at 5 km."
    assert record["answered_at"]
    assert stored(client_a, wid) == record


def test_sending_the_comparison_again_keeps_the_answer(client_a):
    """The phone uploads a run two or three times, and compares after each."""
    _, wid = planned_run(client_a)
    first = put(client_a, wid, reason="time", note="School run").json()

    again = put(client_a, wid, actual=5300).json()
    assert again["actual"] == 5300
    assert again["reason"] == "time"
    assert again["note"] == "School run"
    assert again["answered_at"] == first["answered_at"]
    assert again["detected_at"] == first["detected_at"]


def test_the_same_answer_again_is_not_a_new_answer(client_a):
    _, wid = planned_run(client_a)
    first = put(client_a, wid, reason="time").json()
    assert put(client_a, wid, reason="time").json()["answered_at"] == first["answered_at"]


def test_an_answer_can_be_changed(client_a):
    _, wid = planned_run(client_a)
    put(client_a, wid, reason="time", note="School run")

    record = put(client_a, wid, reason="tired").json()
    assert record["reason"] == "tired"
    assert record["note"] is None


def test_another_kind_of_difference_drops_the_old_answer(client_a):
    """"Ran out of time" does not explain a run that came out longer."""
    _, wid = planned_run(client_a)
    put(client_a, wid, reason="time")

    record = put(client_a, wid, kind="longer", actual=9200).json()
    assert record["kind"] == "longer"
    assert record["reason"] is None
    assert record["answered_at"] is None


def test_a_different_run_says_how(client_a):
    _, wid = planned_run(client_a)

    r = put(client_a, wid, kind="different", difference="pace", reason="eased_off")
    assert r.status_code == 200, r.text
    assert r.json()["difference"] == "pace"

    assert put(client_a, wid, kind="different").status_code == 422
    assert put(client_a, wid, kind="shorter", difference="pace").status_code == 422


def test_what_is_refused(client_a):
    _, wid = planned_run(client_a)
    assert put(client_a, wid, kind="faster").status_code == 422
    assert put(client_a, wid, measure="steps").status_code == 422
    assert put(client_a, wid, planned=0).status_code == 422
    assert put(client_a, wid, reason="Not A Slug").status_code == 422
    assert put(client_a, wid, note="Just a note").status_code == 422
    assert stored(client_a, wid) is None


def test_a_run_that_counts_for_no_session_has_nothing_to_differ_from(client_a):
    wid = make_workout(client_a)
    r = put(client_a, wid)
    assert r.status_code == 409, r.text
    assert stored(client_a, wid) is None


def test_clearing(client_a):
    _, wid = planned_run(client_a)
    put(client_a, wid, reason="pain")

    assert client_a.delete(f"/api/workouts/{wid}/plan-deviation").status_code == 204
    assert stored(client_a, wid) is None
    # Nothing left to clear is fine too.
    assert client_a.delete(f"/api/workouts/{wid}/plan-deviation").status_code == 204


def test_uploading_the_run_again_keeps_it(client_a):
    session_id, wid = planned_run(client_a)
    record = put(client_a, wid, reason="pain").json()

    r = client_a.post("/api/workouts", json=workout_payload(wid, session_id))
    assert r.status_code == 201, r.text
    assert r.json()["plan_deviation"] == record


def test_an_upload_that_moves_the_run_to_another_session_drops_it(client_a):
    _, wid = planned_run(client_a)
    put(client_a, wid, reason="pain")
    other = make_session(client_a, title="Tempo")

    r = client_a.post("/api/workouts", json=workout_payload(wid, other))
    assert r.status_code == 201, r.text
    assert r.json()["plan_deviation"] is None


def test_linking_by_hand_drops_it_for_both_runs(client_a):
    session_id, wid = planned_run(client_a)
    put(client_a, wid, reason="pain")
    other_session, other_run = planned_run(client_a)
    put(client_a, other_run, reason="time")

    # The first run now counts for the second session, whose own run loses it.
    r = client_a.put(f"/api/workouts/{wid}/plan-link", json={"planWorkoutId": other_session})
    assert r.status_code == 200, r.text
    assert r.json()["plan_deviation"] is None
    assert stored(client_a, wid) is None
    assert stored(client_a, other_run) is None


def test_linking_to_the_same_session_again_keeps_it(client_a):
    session_id, wid = planned_run(client_a)
    record = put(client_a, wid, reason="pain").json()

    r = client_a.put(f"/api/workouts/{wid}/plan-link", json={"planWorkoutId": session_id})
    assert r.status_code == 200, r.text
    assert r.json()["plan_deviation"] == record


def test_unlinking_drops_it(client_a):
    _, wid = planned_run(client_a)
    put(client_a, wid, reason="pain")

    r = client_a.put(f"/api/workouts/{wid}/plan-link", json={"planWorkoutId": None})
    assert r.status_code == 200, r.text
    assert stored(client_a, wid) is None


def test_another_users_run_is_not_found(client_a, client_b):
    _, wid = planned_run(client_a)
    put(client_a, wid, reason="pain")

    assert put(client_b, wid).status_code == 404
    assert client_b.delete(f"/api/workouts/{wid}/plan-deviation").status_code == 404
    assert stored(client_a, wid)["reason"] == "pain"
