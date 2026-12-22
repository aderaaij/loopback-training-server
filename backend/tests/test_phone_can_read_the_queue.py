"""Every list the phone decodes has dates it can decode, and an edit or delete
for a workout nobody knows says so.

The app reads dates with Swift's `.iso8601`. A single composition with
"2027-01-05T07:00:00" in it, no offset, failed the whole queue.
"""

import re
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.models.action import WorkoutAction
from app.models.queue import WorkoutQueue

# What every version of Swift's `.iso8601` takes.
SWIFT = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(Z|[+-]\d\d:\d\d)")
# Written without an offset, with a fraction, without seconds, without a time.
UNREADABLE = ["2027-01-05T07:00:00", "2027-01-05T07:00:00.250Z", "2027-01-05T07:00Z", "2027-01-05"]
SCHEDULED = "/api/workouts/queue/scheduled?from=2020-01-01T00:00:00Z"


def composition(when, **over):
    return {"displayName": "Easy run", "scheduledDate": when, **over}


def session(client, when="2027-01-05T07:00:00Z", **over):
    body = {"activityType": "running", "title": "Easy run", "workoutData": composition(when), **over}
    r = client.post("/api/queue", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def act(client, workout_id, action="delete", when=None):
    body = {"workoutId": workout_id, "action": action}
    if when is not None:
        body["composition"] = composition(when)
    return client.post("/api/workouts/actions", json=body)


def live_in(client, zone):
    assert client.put("/api/me/timezone", json={"timezone": zone}).status_code == 200


# --- new sessions ------------------------------------------------------------


@pytest.mark.parametrize("zone, instant", [("America/New_York", "2027-01-05T12:00:00Z"), (None, "2027-01-05T07:00:00Z")])
def test_a_time_without_an_offset_is_the_athletes_own(client_a, zone, instant):
    if zone:
        live_in(client_a, zone)
    naive = "2027-01-05T07:00:00"
    made = session(client_a, naive)
    assert made["scheduled_date"] == made["workout_data"]["scheduledDate"] == instant

    [batched] = client_a.post(
        "/api/queue/batch", json=[{"activityType": "running", "title": "B", "workoutData": composition(naive)}]
    ).json()["items"]
    assert batched["scheduled_date"] == batched["workout_data"]["scheduledDate"] == instant

    later = client_a.patch(f"/api/queue/{made['id']}", json={"workoutData": composition("2027-01-06T07:00:00")}).json()
    assert later["workout_data"]["scheduledDate"] == instant.replace("-05T", "-06T")

    # Given next to the composition instead of in it.
    beside = client_a.post("/api/queue", json={"activityType": "running", "title": "C", "scheduledDate": naive}).json()
    assert beside["scheduled_date"] == instant


@pytest.mark.parametrize("when", ["2027-01-05T07:00:00Z", "2027-01-05T07:00:00+01:00"])
def test_a_date_the_phone_reads_is_stored_as_written(client_a, when):
    assert session(client_a, when)["workout_data"]["scheduledDate"] == when


@pytest.mark.parametrize("when", ["next Tuesday", "", 5])
def test_text_that_is_no_date_is_refused(client_a, when):
    body = {"activityType": "running", "title": "Easy run", "workoutData": composition(when)}
    assert client_a.post("/api/queue", json=body).status_code == 422
    assert client_a.post("/api/queue/batch", json=[body]).status_code == 422
    sid = session(client_a)["id"]
    assert client_a.patch(f"/api/queue/{sid}", json={"workoutData": composition(when)}).status_code == 422
    assert act(client_a, sid, "edit", when).status_code == 422
    assert len(client_a.get("/api/queue").json()) == 1


# --- what was stored before ---------------------------------------------------


@pytest.mark.parametrize("stored", UNREADABLE)
def test_a_row_stored_before_no_longer_holds_the_queue_up(client_a, session_factory, stored):
    """The column is what every list showed, so the phone gets that instant."""
    plan = client_a.post(
        "/api/plans", json={"name": "Base", "activityType": "running", "startDate": "2027-01-04"}
    ).json()["id"]
    sid = session(client_a, planId=plan)["id"]
    with session_factory() as db:
        row = db.get(WorkoutQueue, uuid.UUID(sid))
        row.workout_data = composition(stored)
        row.scheduled_date = datetime(2027, 1, 5, 7, 0, 0, 250_000, tzinfo=timezone.utc)
        db.commit()

    instant = "2027-01-05T07:00:00Z"
    assert client_a.get("/api/workouts/queue").json()[0]["scheduledDate"] == instant
    client_a.patch(f"/api/workouts/queue/{sid}")
    assert client_a.get(SCHEDULED).json()[0]["scheduledDate"] == instant
    for path in ("/api/queue", f"/api/plans/{plan}/workouts"):
        [item] = client_a.get(path).json()
        assert item["scheduled_date"] == item["workout_data"]["scheduledDate"] == instant


def test_an_edit_stored_before_is_handed_out_and_applied_with_an_offset(client_a, user_a, session_factory):
    live_in(client_a, "America/New_York")
    sid = session(client_a)["id"]
    dates = {"naive": "2027-01-06T07:00:00", "none": None}
    with session_factory() as db:
        for name, when in dates.items():
            db.add(WorkoutAction(
                user_id=user_a[0], workout_id=uuid.UUID(sid), action="edit",
                composition={"id": sid, "displayName": name, **({"scheduledDate": when} if when else {})},
            ))
        db.commit()

    pending = {a["composition"]["displayName"]: a for a in client_a.get("/api/workouts/actions").json()}
    assert all(SWIFT.fullmatch(a["composition"]["scheduledDate"]) for a in pending.values())
    assert pending["naive"]["composition"]["scheduledDate"] == "2027-01-06T12:00:00Z"
    assert pending["none"]["composition"]["scheduledDate"] == "2027-01-05T07:00:00Z"

    assert client_a.delete(f"/api/workouts/actions/{pending['naive']['id']}").status_code == 200
    [item] = client_a.get("/api/queue").json()
    assert item["scheduled_date"] == item["workout_data"]["scheduledDate"] == "2027-01-06T12:00:00Z"


@pytest.mark.parametrize("when", UNREADABLE)
def test_a_new_edit_has_a_date_the_phone_reads(client_a, when):
    sid = session(client_a)["id"]
    assert SWIFT.fullmatch(act(client_a, sid, "edit", when).json()["composition"]["scheduledDate"])


# --- edits and deletes for a workout nobody knows ------------------------------


def on_watch(client, workout_id):
    item = {"id": workout_id, "displayName": "Run", "date": {"year": 2027, "month": 1, "day": 5, "hour": 7, "minute": 0}}
    assert client.put("/api/workouts/inventory", json=[item]).status_code == 200


def test_an_action_for_an_unknown_workout_says_so(client_a):
    unknown = str(uuid.uuid4())
    for kind, when in (("delete", None), ("edit", "2027-01-05T07:00:00Z")):
        r = act(client_a, unknown, kind, when)
        assert r.status_code == 201
        assert "No queued workout has this id" in r.json()["warning"]
    # Stored all the same, and the phone's list is what it was.
    pending = client_a.get("/api/workouts/actions").json()
    assert [a["workoutId"] for a in pending] == [unknown, unknown]
    assert all("warning" not in a for a in pending)


def test_a_workout_the_queue_or_the_watch_knows_gets_no_warning(client_a):
    inner, watch_only = str(uuid.uuid4()), str(uuid.uuid4())
    known = session(client_a, workoutData=composition("2027-01-05T07:00:00Z", id=inner))["id"]
    on_watch(client_a, watch_only)
    ids = [known, inner, watch_only]
    assert [act(client_a, i).json()["warning"] for i in ids] == [None] * 3

    batch = client_a.post(
        "/api/workouts/actions/batch",
        json=[{"workoutId": i, "action": "delete"} for i in [*ids, str(uuid.uuid4())]],
    ).json()
    assert [bool(a["warning"]) for a in batch] == [False, False, False, True]


def test_another_athletes_workout_is_unknown(client_a, client_b):
    theirs, on_theirs = session(client_b)["id"], str(uuid.uuid4())
    on_watch(client_b, on_theirs)
    nobodys = act(client_a, str(uuid.uuid4())).json()["warning"]
    assert act(client_a, theirs).json()["warning"] == act(client_a, on_theirs).json()["warning"] == nobodys


# --- an edit acknowledged after the run --------------------------------------


EDITED = {"displayName": "Edited", "scheduledDate": "2027-01-06T07:00:00Z"}


def edit_of(client, sid):
    r = client.post("/api/workouts/actions", json={"workoutId": sid, "action": "edit", "composition": EDITED})
    assert r.status_code == 201, r.text
    return r.json()


def run(client, sid, start):
    body = {
        "id": str(uuid.uuid4()),
        "activityType": "running",
        "startDate": start.isoformat(),
        "endDate": (start + timedelta(minutes=30)).isoformat(),
        "planWorkoutId": sid,
    }
    assert client.post("/api/workouts", json=body).status_code == 201


def complete(client, sid):
    assert client.patch(f"/api/queue/{sid}/status", json={"status": "completed"}).status_code == 200


def after_the_acknowledgement(client, sid, action):
    assert client.delete(f"/api/workouts/actions/{action['id']}").status_code == 200
    assert client.get("/api/workouts/actions").json() == []
    [item] = [i for i in client.get("/api/queue").json() if i["id"] == sid]
    return item


@pytest.mark.parametrize("uploaded_first", [True, False])
@pytest.mark.parametrize("completed", [True, False])
def test_a_run_from_before_an_edit_keeps_the_session_it_was(client_a, uploaded_first, completed):
    before = session(client_a)
    sid = before["id"]
    started = datetime.now(timezone.utc) - timedelta(hours=1)
    if uploaded_first:
        run(client_a, sid, started)
    action = edit_of(client_a, sid)
    if not uploaded_first:
        run(client_a, sid, started)
    if completed:
        complete(client_a, sid)
    after = after_the_acknowledgement(client_a, sid, action)
    for key in ("title", "workout_data", "scheduled_date"):
        assert after[key] == before[key]


def test_a_run_of_the_edited_session_gets_the_edit(client_a):
    """It was on the watch by then; only the acknowledgement came late."""
    sid = session(client_a)["id"]
    action = edit_of(client_a, sid)
    run(client_a, sid, datetime.now(timezone.utc) + timedelta(minutes=5))
    complete(client_a, sid)
    after = after_the_acknowledgement(client_a, sid, action)
    assert (after["title"], after["workout_data"]["displayName"]) == ("Edited", "Edited")


@pytest.mark.parametrize("runs", [[], [-60, 5]], ids=["no run linked", "one before and one after"])
def test_an_edit_is_taken_when_the_version_run_is_unknown(client_a, runs):
    sid = session(client_a)["id"]
    action = edit_of(client_a, sid)
    for minutes in runs:
        run(client_a, sid, datetime.now(timezone.utc) + timedelta(minutes=minutes))
    complete(client_a, sid)
    assert after_the_acknowledgement(client_a, sid, action)["title"] == "Edited"


def test_another_athletes_run_does_not_decide(client_a, client_b):
    sid = session(client_a)["id"]
    run(client_b, sid, datetime.now(timezone.utc) - timedelta(hours=1))
    action = edit_of(client_a, sid)
    assert after_the_acknowledgement(client_a, sid, action)["title"] == "Edited"
