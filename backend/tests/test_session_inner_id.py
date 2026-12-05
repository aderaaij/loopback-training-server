"""A session has one id, the queue item's. The composition stored with it
carries another one inside, and the coach's tools show both.

Bug: an edit sent under the inner id. The app found nothing to take off the
watch under that id and scheduled the replacement under it, so the run that
fulfilled the session was uploaded with a `planWorkoutId` no queue item
has. The workout showed no session and the session read as missed.

Now an action is addressed to the id the watch has, whichever of the two
the coach used, and an id from the phone that names no queue item is looked
for inside the compositions, for the sessions that were edited before."""

import uuid

SCHEDULED = "2026-07-20T08:00:00+00:00"
STARTED = "2026-07-20T08:05:00+00:00"
ENDED = "2026-07-20T08:40:00+00:00"


def composition(inner_id=None, name="Steady 3x10"):
    data = {
        "displayName": name,
        "activityType": "running",
        "location": "outdoor",
        "scheduledDate": SCHEDULED,
        "blocks": [{"iterations": 1, "steps": [{"purpose": "work", "goal": {"type": "time", "value": 1800, "unit": "seconds"}}]}],
    }
    if inner_id is not None:
        data["id"] = inner_id
    return data


def make_session(client, inner_id=None, name="Steady 3x10"):
    r = client.post(
        "/api/queue",
        json={"activityType": "running", "title": name, "workoutData": composition(inner_id, name)},
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def upload(client, plan_workout_id, workout_id=None):
    workout_id = workout_id or str(uuid.uuid4())
    r = client.post(
        "/api/workouts",
        json={
            "id": workout_id,
            "activityType": "running",
            "startDate": STARTED,
            "endDate": ENDED,
            "duration": 2100,
            "totalDistance": 6000,
            "planWorkoutId": plan_workout_id,
        },
    )
    assert r.status_code == 201, r.text
    return r.json()


def on_watch(client, *ids):
    """The phone reports what the watch holds."""
    items = [
        {"id": i, "displayName": "Steady 3x10", "date": {"year": 2026, "month": 7, "day": 20, "hour": 8, "minute": 0}}
        for i in ids
    ]
    assert client.put("/api/workouts/inventory", json=items).status_code == 200


def act(client, workout_id, kind="edit", name="Steady 3x12", inner_id=None):
    body = {"workoutId": workout_id, "action": kind}
    if kind == "edit":
        body["composition"] = composition(inner_id, name)
    r = client.post("/api/workouts/actions", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def get_item(client, queue_id):
    return next(i for i in client.get("/api/queue").json() if i["id"] == queue_id)


# --- uploads ---


def test_upload_under_the_inner_id_counts_for_the_session(client_a):
    inner = str(uuid.uuid4())
    session_id = make_session(client_a, inner_id=inner)
    assert session_id != inner

    stored = upload(client_a, inner)
    assert stored["plan_workout_id"] == session_id

    context = client_a.get(f"/api/workouts/{stored['id']}/context").json()
    assert context["queue_item"]["id"] == session_id


def test_inner_id_is_matched_whatever_its_case(client_a):
    inner = str(uuid.uuid4())
    session_id = make_session(client_a, inner_id=inner.upper())
    assert upload(client_a, inner)["plan_workout_id"] == session_id


def test_reupload_under_the_inner_id_keeps_the_session(client_a):
    inner = str(uuid.uuid4())
    session_id = make_session(client_a, inner_id=inner)
    first = upload(client_a, inner)
    again = upload(client_a, inner, workout_id=first["id"])
    assert again["plan_workout_id"] == session_id


def test_upload_under_the_sessions_own_id_is_unchanged(client_a):
    session_id = make_session(client_a, inner_id=str(uuid.uuid4()))
    assert upload(client_a, session_id)["plan_workout_id"] == session_id


def test_inner_id_carried_by_two_sessions_is_not_guessed(client_a):
    inner = str(uuid.uuid4())
    make_session(client_a, inner_id=inner, name="Monday")
    make_session(client_a, inner_id=inner, name="Thursday")
    assert upload(client_a, inner)["plan_workout_id"] == inner


def test_unknown_id_is_kept_as_sent(client_a):
    make_session(client_a, inner_id=str(uuid.uuid4()))
    unknown = str(uuid.uuid4())
    assert upload(client_a, unknown)["plan_workout_id"] == unknown


def test_another_athletes_session_is_never_matched(client_a, client_b):
    inner = str(uuid.uuid4())
    theirs = make_session(client_b, inner_id=inner)
    assert upload(client_a, inner)["plan_workout_id"] == inner
    assert upload(client_a, theirs)["plan_workout_id"] == theirs


# --- edits and deletes: which id the action goes to ---


def test_edit_sent_under_the_inner_id_goes_to_the_session(client_a):
    """The bug itself: the watch has the session under its own id."""
    inner = str(uuid.uuid4())
    session_id = make_session(client_a, inner_id=inner)
    on_watch(client_a, session_id)

    action = act(client_a, inner, inner_id=inner)
    assert action["workoutId"] == session_id
    assert action["composition"]["id"] == session_id
    assert action["composition"]["displayName"] == "Steady 3x12"

    pending = client_a.get("/api/workouts/actions").json()
    assert [(a["workoutId"], a["composition"]["id"]) for a in pending] == [(session_id, session_id)]


def test_edit_sent_under_the_inner_id_goes_to_the_session_before_any_report(client_a):
    inner = str(uuid.uuid4())
    session_id = make_session(client_a, inner_id=inner)
    action = act(client_a, inner)
    assert (action["workoutId"], action["composition"]["id"]) == (session_id, session_id)


def test_delete_sent_under_the_inner_id_goes_to_the_session(client_a):
    inner = str(uuid.uuid4())
    session_id = make_session(client_a, inner_id=inner)
    on_watch(client_a, session_id)

    action = act(client_a, inner, kind="delete")
    assert action["workoutId"] == session_id
    assert client_a.delete(f"/api/workouts/actions/{action['id']}").status_code == 200
    assert get_item(client_a, session_id)["status"] == "skipped"


def test_edit_keeps_the_sessions_id_whatever_the_composition_says(client_a):
    session_id = make_session(client_a, inner_id=str(uuid.uuid4()))
    action = act(client_a, session_id, inner_id=str(uuid.uuid4()))
    assert (action["workoutId"], action["composition"]["id"]) == (session_id, session_id)


def test_batch_actions_are_settled_one_by_one(client_a):
    inner = str(uuid.uuid4())
    first = make_session(client_a, inner_id=inner, name="Monday")
    second = make_session(client_a, name="Thursday")

    r = client_a.post(
        "/api/workouts/actions/batch",
        json=[
            {"workoutId": inner, "action": "edit", "composition": composition(inner, "Monday")},
            {"workoutId": second, "action": "edit", "composition": composition(None, "Thursday")},
            {"workoutId": second, "action": "delete"},
        ],
    )
    assert r.status_code == 201, r.text
    assert [a["workoutId"] for a in r.json()] == [first, second, second]
    assert [a["composition"]["id"] for a in r.json() if a["action"] == "edit"] == [first, second]
    assert [a["composition"] for a in r.json() if a["action"] == "delete"] == [None]


def test_action_for_something_the_queue_does_not_know_is_left_alone(client_a):
    unknown = str(uuid.uuid4())
    action = act(client_a, unknown)
    assert (action["workoutId"], action["composition"]["id"]) == (unknown, unknown)


# --- sessions already on the watch under their inner id ---


def test_edit_reaches_a_session_the_watch_has_under_its_inner_id(client_a):
    """Edited before the fix: the watch has it under the inner id, and that
    is where the next edit has to go, by either name."""
    inner = str(uuid.uuid4())
    session_id = make_session(client_a, inner_id=inner)
    on_watch(client_a, inner)

    by_inner = act(client_a, inner)
    by_own = act(client_a, session_id, name="Steady 3x8")
    assert (by_inner["workoutId"], by_inner["composition"]["id"]) == (inner, inner)
    assert (by_own["workoutId"], by_own["composition"]["id"]) == (inner, inner)

    # The acks still land on the queue item, and the session stays findable
    # by the id the watch keeps it under.
    for action in (by_inner, by_own):
        assert client_a.delete(f"/api/workouts/actions/{action['id']}").status_code == 200
    item = get_item(client_a, session_id)
    assert item["title"] == "Steady 3x8"
    assert item["workout_data"]["displayName"] == "Steady 3x8"
    assert upload(client_a, inner)["plan_workout_id"] == session_id


def test_delete_retires_a_session_the_watch_has_under_its_inner_id(client_a):
    inner = str(uuid.uuid4())
    session_id = make_session(client_a, inner_id=inner)
    on_watch(client_a, inner)

    action = act(client_a, inner, kind="delete")
    assert action["workoutId"] == inner
    assert client_a.delete(f"/api/workouts/actions/{action['id']}").status_code == 200
    assert get_item(client_a, session_id)["status"] == "skipped"


def test_with_both_copies_on_the_watch_the_action_goes_where_it_was_sent(client_a):
    """What the bug left behind: the old session and its edited copy."""
    inner = str(uuid.uuid4())
    session_id = make_session(client_a, inner_id=inner)
    on_watch(client_a, session_id, inner)

    assert act(client_a, session_id, kind="delete")["workoutId"] == session_id
    assert act(client_a, inner, kind="delete")["workoutId"] == inner


def test_another_athletes_watch_does_not_decide(client_a, client_b):
    inner = str(uuid.uuid4())
    session_id = make_session(client_a, inner_id=inner)
    on_watch(client_b, inner)
    assert act(client_a, inner)["workoutId"] == session_id


def test_run_of_the_copy_counts_after_the_original_was_deleted(client_a):
    """What the bug left behind once the coach tidied up: the original taken
    off the watch and its queue item retired, the edited copy still there
    under the inner id, waiting to be run."""
    inner = str(uuid.uuid4())
    session_id = make_session(client_a, inner_id=inner)
    on_watch(client_a, session_id, inner)
    removal = act(client_a, session_id, kind="delete")
    assert client_a.delete(f"/api/workouts/actions/{removal['id']}").status_code == 200
    on_watch(client_a, inner)
    assert get_item(client_a, session_id)["status"] == "skipped"

    assert upload(client_a, inner)["plan_workout_id"] == session_id
    done = client_a.patch(f"/api/queue/{session_id}/status", json={"status": "completed"})
    assert done.status_code == 200, done.text
    assert done.json()["status"] == "completed"
