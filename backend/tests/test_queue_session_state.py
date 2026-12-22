"""A planned session keeps the state, the date and the place in the list it
was given."""

import uuid
import warnings

import pytest

import app.routes.queue as queue_routes

WHEN = "2027-01-05T07:00:00Z"


def composition(**over):
    return {"displayName": "Easy run", "scheduledDate": WHEN, **over}


def session(client, **over):
    body = {"activityType": "running", "title": "Easy run", "workoutData": composition(), **over}
    r = client.post("/api/queue", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def stored(client, session_id):
    return next(i for i in client.get("/api/queue", params={"limit": 200}).json() if i["id"] == session_id)


def set_status(client, session_id, status):
    return client.patch(f"/api/queue/{session_id}/status", json={"status": status})


def check_in(client, session_id, **over):
    body = {
        "id": str(uuid.uuid4()),
        "workoutId": session_id,
        "workoutName": "Easy run",
        "scheduledDate": WHEN,
        "detectedAt": WHEN,
        "reason": "busy",
        "action": "skip",
        "dismissed": False,
        **over,
    }
    return client.post("/api/workouts/feedback", json=body)


def workout(client, **over):
    body = {
        "id": str(uuid.uuid4()),
        "activityType": "running",
        "startDate": "2027-01-05T07:00:00Z",
        "endDate": "2027-01-05T07:40:00Z",
        **over,
    }
    assert client.post("/api/workouts", json=body).status_code == 201
    return body["id"]


# --- the sync confirmation ---------------------------------------------------


@pytest.mark.parametrize("status", ["skipped", "completed"])
def test_an_older_apps_confirmation_does_not_bring_a_session_back(client_a, status):
    """It confirms with DELETE, which set `synced` whatever the session was,
    and `/scheduled` then put a skipped run back on the watch."""
    sid = session(client_a)["id"]
    set_status(client_a, sid, status)
    assert client_a.delete(f"/api/workouts/queue/{sid}").status_code == 204
    assert stored(client_a, sid)["status"] == status
    assert client_a.get("/api/workouts/queue/scheduled", params={"from": "2020-01-01T00:00:00Z"}).json() == []


@pytest.mark.parametrize("method", ["DELETE", "PATCH"])
def test_a_confirmation_keeps_the_first_fetched_stamp(client_a, method):
    sid = session(client_a)["id"]
    fetched = set_status(client_a, sid, "fetched").json()["fetched_at"]
    assert client_a.request(method, f"/api/workouts/queue/{sid}").status_code == 204
    after = stored(client_a, sid)
    assert (after["status"], after["fetched_at"]) == ("synced", fetched)


# --- status ------------------------------------------------------------------


def test_a_status_nothing_reads_is_refused(client_a):
    sid = session(client_a)["id"]
    for word in ("done", "", "x" * 60):
        assert set_status(client_a, sid, word).status_code == 422
    assert stored(client_a, sid)["status"] == "pending"


def test_a_session_that_is_not_done_after_all_loses_its_stamp(client_a):
    sid = session(client_a)["id"]
    assert set_status(client_a, sid, "completed").json()["completed_at"] is not None
    assert set_status(client_a, sid, "synced").json()["completed_at"] is None


def test_deleting_the_workout_reopens_its_session(client_a):
    sid = session(client_a)["id"]
    wid = workout(client_a, planWorkoutId=sid)
    set_status(client_a, sid, "completed")
    assert client_a.delete(f"/api/workouts/{wid}").status_code == 204
    after = stored(client_a, sid)
    assert (after["status"], after["completed_at"]) == ("synced", None)


def test_deleting_one_of_two_workouts_leaves_the_session_done(client_a):
    sid = session(client_a)["id"]
    first, _second = workout(client_a, planWorkoutId=sid), workout(client_a, planWorkoutId=sid)
    set_status(client_a, sid, "completed")
    client_a.delete(f"/api/workouts/{first}")
    assert stored(client_a, sid)["status"] == "completed"


# --- the date ----------------------------------------------------------------


def test_a_date_next_to_the_composition_is_the_watchs_date_too(client_a):
    """The app schedules by the composition's own date, so a session given
    another one beside it was on one day in the lists and another on the watch."""
    made = session(client_a, scheduledDate="2027-03-01T07:00:00Z")
    assert made["workout_data"]["scheduledDate"] == "2027-03-01T07:00:00Z"

    moved = client_a.patch(f"/api/queue/{made['id']}", json={"scheduledDate": "2027-04-01T09:00:00+02:00"}).json()
    assert moved["scheduled_date"] == moved["workout_data"]["scheduledDate"] == "2027-04-01T07:00:00Z"
    assert client_a.get("/api/workouts/queue").json()[0]["scheduledDate"] == "2027-04-01T07:00:00Z"

    batch = client_a.post(
        "/api/queue/batch",
        json=[{"activityType": "running", "title": "B", "workoutData": composition(), "scheduledDate": "2027-05-01T07:00:00Z"}],
    ).json()
    assert batch["items"][0]["workout_data"]["scheduledDate"] == "2027-05-01T07:00:00Z"


def test_a_composition_on_the_same_instant_is_left_as_written(client_a):
    written = "2027-01-05T09:00:00+02:00"
    made = session(client_a, workoutData=composition(scheduledDate=written), scheduledDate=WHEN)
    assert made["workout_data"]["scheduledDate"] == written


# --- the check-in, for a session the watch has under its inner id -------------


def test_a_check_in_finds_a_session_by_its_inner_id(client_a, client_b):
    inner = str(uuid.uuid4())
    sid = session(client_a, workoutData=composition(id=inner))["id"]
    theirs = session(client_b, workoutData=composition(id=inner))["id"]

    assert check_in(client_a, inner, action="move", newDate="2027-01-07T07:00:00Z").status_code == 201
    assert stored(client_a, sid)["workout_data"]["scheduledDate"] == "2027-01-07T07:00:00Z"
    assert check_in(client_a, inner).status_code == 201
    assert stored(client_a, sid)["status"] == "skipped"
    assert stored(client_b, theirs)["status"] == "pending"


def test_a_check_in_under_the_id_of_another_is_a_conflict(client_a, client_b):
    """It was a 500, which the app retries. A 409 it takes as already sent."""
    sid, fid = session(client_a)["id"], str(uuid.uuid4())
    assert check_in(client_a, sid, id=fid).status_code == 201
    assert check_in(client_a, sid, id=fid).status_code == 201  # sent again
    assert check_in(client_a, session(client_a)["id"], id=fid).status_code == 409
    assert check_in(client_b, sid, id=fid).status_code == 409


# --- order -------------------------------------------------------------------


def test_pages_hold_every_session_once_and_in_the_order_sent(client_a):
    titles = [f"Session {n:02}" for n in range(60)]
    sent = [{"activityType": "running", "title": t} for t in titles]
    assert client_a.post("/api/queue/batch", json=sent).status_code == 201

    pages = []
    for offset in range(0, 60, 10):
        pages += [i["title"] for i in client_a.get("/api/queue", params={"limit": 10, "offset": offset}).json()]
    assert pages == titles[::-1]
    # Writing to a row moves it in the table, which used to move it here.
    first = client_a.get("/api/queue/pending").json()[0]["id"]
    client_a.patch(f"/api/queue/{first}", json={"description": "Flat route"})
    assert [i["title"] for i in client_a.get("/api/queue/pending").json()] == titles


def test_a_batch_of_edits_is_handed_out_in_the_order_sent(client_a):
    sid = session(client_a)["id"]
    names = [f"Version {n}" for n in range(10)]
    r = client_a.post(
        "/api/workouts/actions/batch",
        json=[{"workoutId": sid, "action": "edit", "composition": composition(displayName=n)} for n in names],
    )
    stamps = [a["created_at"] for a in r.json()]
    assert len(set(stamps)) == len(names)
    assert [a["composition"]["displayName"] for a in client_a.get("/api/workouts/actions").json()] == names


@pytest.mark.parametrize("query", ["limit=-1", "offset=-1", "offset=99999999999999999999"])
def test_a_page_that_cannot_be_is_refused(client_a, query):
    assert client_a.get(f"/api/queue?{query}").status_code == 422


# --- answers -----------------------------------------------------------------


def test_an_edit_with_a_long_name_can_be_acknowledged(client_a):
    sid = session(client_a)["id"]
    name = "Long run " * 40
    action = client_a.post(
        "/api/workouts/actions",
        json={"workoutId": sid, "action": "edit", "composition": composition(displayName=name)},
    ).json()
    assert client_a.delete(f"/api/workouts/actions/{action['id']}").status_code == 200
    assert stored(client_a, sid)["title"] == name[:255]


def test_sessions_are_queued_when_the_schedule_check_fails(client_a, monkeypatch):
    """They are stored by then. A 500 made the coach queue them again."""

    def broken(*args):
        raise RuntimeError("a composition the check cannot read")

    monkeypatch.setattr(queue_routes, "run_validation", broken)
    assert session(client_a)["validation"] == []
    r = client_a.post("/api/queue/batch", json=[{"activityType": "running", "title": "B"}])
    assert (r.status_code, r.json()["validation"]) == (201, [])
    assert len(client_a.get("/api/queue").json()) == 2


def test_the_schedule_warnings_are_what_the_answer_says_they_are(client_a):
    """Plain dicts under a model's field made pydantic warn on every create."""
    steps = [{"purpose": "work", "goal": {"type": "distance", "value": 30, "unit": "km"}}]
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        made = session(client_a, workoutData=composition(blocks=[{"iterations": 1, "steps": steps}]))
        batch = client_a.post("/api/queue/batch", json=[{"activityType": "running", "title": "B"}]).json()
    assert made["validation"] and made["validation"] == batch["validation"]
    assert {"code", "severity", "message", "week", "data", "estimated"} == set(made["validation"][0])
