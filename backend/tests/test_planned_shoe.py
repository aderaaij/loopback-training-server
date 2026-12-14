"""A pair of shoes picked on a planned session ahead of the run.

Until this a new run got the athlete's default pair and they corrected it
afterwards when it was another one. Now the pair can be planned on the
session (`PUT /api/workouts/queue/{id}/shoe`), and the workout that comes to
count for that session takes it: on its first upload, on a later upload that
brings the session, or when the athlete links the two by hand. A pair
someone set on the workout by hand always wins.
"""

import uuid
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.main import app

SHOES = "/api/shoes"
COACH = {"X-Consent-Scope": "coach"}


def soon(days=1) -> datetime:
    return (datetime.now(timezone.utc) + timedelta(days=days)).replace(microsecond=0)


def make_shoe(client, name="Daily trainer", **extra):
    r = client.post(SHOES, json={"name": name, **extra})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def make_session(client, title="Long run", activity="running", when=None, inner_id=None, plan_id=None):
    when = (when or soon()).isoformat()
    data = {"displayName": title, "scheduledDate": when}
    if inner_id:
        data["id"] = inner_id
    payload = {"activityType": activity, "title": title, "workoutData": data}
    if plan_id:
        payload["planId"] = plan_id
    r = client.post("/api/queue", json=payload)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def plan_pair(client, session_id, shoe_id, **kwargs):
    return client.put(f"/api/workouts/queue/{session_id}/shoe", json={"shoeId": shoe_id}, **kwargs)


def planned(client, session_id):
    r = client.get(f"/api/workouts/queue/{session_id}/shoe")
    assert r.status_code == 200, r.text
    return r.json()["plannedShoeId"]


def upload(client, session_id=None, workout_id=None, activity="running", start=None):
    """A workout as the phone sends it. It starts a minute from now unless
    told otherwise: after any pair the test has just added."""
    start = start or datetime.now(timezone.utc) + timedelta(minutes=1)
    payload = {
        "id": workout_id or str(uuid.uuid4()),
        "activityType": activity,
        "startDate": start.isoformat(),
        "endDate": (start + timedelta(minutes=50)).isoformat(),
        "duration": 3000,
        "totalDistance": 10_000.0,
    }
    if session_id:
        payload["planWorkoutId"] = session_id
    r = client.post("/api/workouts", json=payload)
    assert r.status_code == 201, r.text
    return r.json()


def set_by_hand(client, workout_id, shoe_id):
    r = client.put(f"/api/workouts/{workout_id}/shoe", json={"shoeId": shoe_id})
    assert r.status_code == 200, r.text
    return r.json()


def link(client, workout_id, session_id):
    r = client.put(f"/api/workouts/{workout_id}/plan-link", json={"planWorkoutId": session_id})
    assert r.status_code == 200, r.text
    return client.get(f"/api/workouts/{workout_id}", params={"include_samples": "false"}).json()


# ── planning a pair, and reading it ─────────────────────────────────────────


def test_a_pair_is_planned_on_a_session_and_taken_off_again(client_a):
    pair = make_shoe(client_a)
    session = make_session(client_a)
    assert planned(client_a, session) is None

    r = plan_pair(client_a, session, pair)
    assert r.status_code == 200, r.text
    assert r.json() == {"sessionId": session, "plannedShoeId": pair}
    assert planned(client_a, session) == pair

    r = plan_pair(client_a, session, None)
    assert r.status_code == 200
    assert r.json() == {"sessionId": session, "plannedShoeId": None}
    assert planned(client_a, session) is None


def test_every_read_of_a_session_carries_the_planned_pair(client_a):
    plan = client_a.post(
        "/api/plans", json={"name": "Spring block", "activityType": "running", "startDate": "2026-03-02"}
    ).json()["id"]
    pair = make_shoe(client_a)
    when = soon(2)
    with_pair = make_session(client_a, "Tempo", when=when, plan_id=plan)
    without = make_session(client_a, "Easy", when=when + timedelta(days=1), plan_id=plan)
    assert plan_pair(client_a, with_pair, pair).status_code == 200
    expected = {with_pair: pair, without: None}

    # The coach's reads and the dashboard's: queue items, snake_case.
    for path in ("/api/queue", "/api/queue/pending", f"/api/plans/{plan}/workouts"):
        assert {i["id"]: i["planned_shoe_id"] for i in client_a.get(path).json()} == expected, path

    # The phone's: compositions, camelCase. Pending first, then delivered.
    assert {c["id"]: c["plannedShoeId"] for c in client_a.get("/api/workouts/queue").json()} == expected
    for session in expected:
        assert client_a.patch(f"/api/workouts/queue/{session}").status_code == 204
    delivered = client_a.get("/api/workouts/queue/scheduled", params={"from": datetime.now(timezone.utc).isoformat()})
    assert {c["id"]: c["plannedShoeId"] for c in delivered.json()} == expected

    # The calendar both of them read.
    days = {"from": when.date().isoformat(), "to": (when + timedelta(days=2)).date().isoformat()}
    runs = client_a.get("/api/schedule/calendar", params=days).json()["entries"]
    assert {e["queueId"]: e["plannedShoeId"] for e in runs} == expected

    # And the session behind a workout.
    run = upload(client_a, with_pair)
    context = client_a.get(f"/api/workouts/{run['id']}/context").json()
    assert context["queue_item"]["planned_shoe_id"] == pair


def test_changing_a_session_answers_with_the_planned_pair_too(client_a):
    pair = make_shoe(client_a)
    session = make_session(client_a)
    plan_pair(client_a, session, pair)

    assert client_a.patch(f"/api/queue/{session}", json={"title": "Longer run"}).json()["planned_shoe_id"] == pair
    status = client_a.patch(f"/api/queue/{session}/status", json={"status": "fetched"})
    assert status.json()["planned_shoe_id"] == pair


def test_a_strength_session_on_the_calendar_has_no_planned_pair(client_a):
    day = soon(3).date()
    plan = client_a.post(
        "/api/plans", json={"name": "Lifting", "activityType": "strength", "startDate": day.isoformat()}
    ).json()["id"]
    r = client_a.post(f"/api/plans/{plan}/schedule/sessions", json={"date": day.isoformat(), "title": "Upper A"})
    assert r.status_code in (200, 201), r.text

    params = {"from": day.isoformat(), "to": day.isoformat()}
    (entry,) = client_a.get("/api/schedule/calendar", params=params).json()["entries"]
    assert entry["kind"] == "strength"
    assert entry["plannedShoeId"] is None


def test_the_body_has_to_name_the_pair_or_say_null(client_a):
    """An empty body is not "take it off"."""
    pair = make_shoe(client_a)
    session = make_session(client_a)
    plan_pair(client_a, session, pair)

    assert client_a.put(f"/api/workouts/queue/{session}/shoe", json={}).status_code == 422
    assert plan_pair(client_a, session, "not-an-id").status_code == 422
    assert planned(client_a, session) == pair


def test_a_session_or_a_pair_that_is_not_the_callers_is_not_found(client_a, client_b):
    pair_a = make_shoe(client_a)
    session_a = make_session(client_a)
    pair_b = make_shoe(client_b)
    session_b = make_session(client_b)

    assert plan_pair(client_b, session_a, pair_b).status_code == 404
    assert plan_pair(client_b, session_b, pair_a).status_code == 404
    assert client_b.get(f"/api/workouts/queue/{session_a}/shoe").status_code == 404
    assert plan_pair(client_a, str(uuid.uuid4()), pair_a).status_code == 404
    assert plan_pair(client_a, session_a, str(uuid.uuid4())).status_code == 404

    assert planned(client_a, session_a) is None
    assert planned(client_b, session_b) is None


def test_a_retired_pair_cannot_be_planned(client_a):
    in_use = make_shoe(client_a, "In use")
    retired = make_shoe(client_a, "Put away")
    client_a.patch(f"{SHOES}/{retired}", json={"retired": True})
    session = make_session(client_a)
    plan_pair(client_a, session, in_use)

    r = plan_pair(client_a, session, retired)
    assert r.status_code == 409
    assert "retired" in r.json()["detail"]
    # What was planned before stays.
    assert planned(client_a, session) == in_use


def test_a_session_of_any_activity_and_status_can_have_a_pair(client_a):
    pair = make_shoe(client_a)
    walk = make_session(client_a, "Recovery walk", activity="walking")
    assert plan_pair(client_a, walk, pair).status_code == 200

    done = make_session(client_a, "Done already")
    client_a.patch(f"/api/queue/{done}/status", json={"status": "completed"})
    assert plan_pair(client_a, done, pair).status_code == 200


def test_planning_a_pair_needs_a_token():
    session = uuid.uuid4()
    anonymous = TestClient(app)
    assert anonymous.get(f"/api/workouts/queue/{session}/shoe").status_code in (401, 403)
    assert anonymous.put(f"/api/workouts/queue/{session}/shoe", json={"shoeId": None}).status_code in (401, 403)


def test_the_coach_plans_a_pair_whatever_the_athlete_shares(client_a):
    """Shoes are part of training, which is always shared: nothing here is
    held back the way the fuelling plan on the same session is."""
    pair = make_shoe(client_a)
    session = make_session(client_a)
    assert client_a.put("/api/me/data-consent", json={"domains": ["training"]}).status_code == 200

    assert plan_pair(client_a, session, pair, headers=COACH).status_code == 200
    listed = client_a.get("/api/queue", headers=COACH).json()
    assert [i["planned_shoe_id"] for i in listed] == [pair]


def test_a_coach_token_may_plan_a_pair(client_a):
    token = client_a.post("/api/auth/tokens", json={"name": "Coach · test", "scope": "coach"}).json()["token"]
    coach = TestClient(app)
    coach.headers["Authorization"] = f"Bearer {token}"
    pair = make_shoe(client_a)
    session = make_session(client_a)

    assert plan_pair(coach, session, pair).status_code == 200
    assert [i["planned_shoe_id"] for i in coach.get("/api/queue").json()] == [pair]
    assert plan_pair(coach, session, None).status_code == 200


# ── a run takes the planned pair ────────────────────────────────────────────


def test_a_new_run_takes_the_planned_pair_instead_of_the_default(client_a):
    default = make_shoe(client_a, "Daily trainer", isDefault=True)
    race = make_shoe(client_a, "Race pair")
    session = make_session(client_a)
    plan_pair(client_a, session, race)

    run = upload(client_a, session)
    assert run["shoe_id"] == race
    # Chosen ahead, so there is nothing left to check.
    assert run["shoe_confirmed"] is True

    # A run for nothing in particular still gets the default, unchecked.
    other = upload(client_a)
    assert other["shoe_id"] == default
    assert other["shoe_confirmed"] is False


def test_a_run_for_a_session_without_a_planned_pair_gets_the_default(client_a):
    default = make_shoe(client_a, isDefault=True)
    race = make_shoe(client_a, "Race pair")
    plan_pair(client_a, make_session(client_a, "Race"), race)

    run = upload(client_a, make_session(client_a, "Easy"))
    assert run["shoe_id"] == default
    assert run["shoe_confirmed"] is False


def test_a_planned_pair_needs_no_default(client_a):
    pair = make_shoe(client_a)
    session = make_session(client_a)
    plan_pair(client_a, session, pair)
    assert upload(client_a, session)["shoe_id"] == pair


def test_a_planned_pair_goes_on_whatever_activity_counts_for_the_session(client_a):
    """The default pair is for runs only. A planned pair is someone's choice
    for this session."""
    make_shoe(client_a, "Daily trainer", isDefault=True)
    boots = make_shoe(client_a, "Trail boots")
    session = make_session(client_a, "Hill walk", activity="hiking")
    plan_pair(client_a, session, boots)

    walk = upload(client_a, session, activity="hiking")
    assert walk["shoe_id"] == boots
    assert walk["shoe_confirmed"] is True


def test_the_session_arriving_with_a_later_upload_brings_its_pair(client_a):
    """The phone uploads a run two or three times, and the first upload does
    not always say which session it was."""
    default = make_shoe(client_a, "Daily trainer", isDefault=True)
    race = make_shoe(client_a, "Race pair")
    session = make_session(client_a)
    plan_pair(client_a, session, race)

    first = upload(client_a)
    assert (first["shoe_id"], first["shoe_confirmed"]) == (default, False)

    second = upload(client_a, session, workout_id=first["id"])
    assert (second["shoe_id"], second["shoe_confirmed"]) == (race, True)

    # And the upload after that changes nothing.
    third = upload(client_a, session, workout_id=first["id"])
    assert (third["shoe_id"], third["shoe_confirmed"]) == (race, True)


def test_a_pair_set_by_hand_wins_over_the_planned_one(client_a):
    make_shoe(client_a, "Daily trainer", isDefault=True)
    race = make_shoe(client_a, "Race pair")
    old = make_shoe(client_a, "Old pair")
    session = make_session(client_a)
    plan_pair(client_a, session, race)

    run = upload(client_a)
    set_by_hand(client_a, run["id"], old)
    again = upload(client_a, session, workout_id=run["id"])
    assert again["shoe_id"] == old

    # Taken off by hand counts the same.
    bare = upload(client_a)
    set_by_hand(client_a, bare["id"], None)
    other = make_session(client_a, "Another")
    plan_pair(client_a, other, race)
    assert upload(client_a, other, workout_id=bare["id"])["shoe_id"] is None


def test_a_pair_set_by_hand_after_the_run_took_the_planned_one_stays(client_a):
    race = make_shoe(client_a, "Race pair")
    old = make_shoe(client_a, "Old pair")
    session = make_session(client_a)
    plan_pair(client_a, session, race)

    run = upload(client_a, session)
    assert run["shoe_id"] == race
    set_by_hand(client_a, run["id"], old)
    assert upload(client_a, session, workout_id=run["id"])["shoe_id"] == old


def test_an_upload_that_brings_no_new_session_leaves_the_pair_alone(client_a):
    """A pair planned on a session after its run arrived is not put on that
    run by the next upload: the run's pair is set on the run."""
    default = make_shoe(client_a, "Daily trainer", isDefault=True)
    race = make_shoe(client_a, "Race pair")
    session = make_session(client_a)

    run = upload(client_a, session)
    assert run["shoe_id"] == default

    plan_pair(client_a, session, race)
    again = upload(client_a, session, workout_id=run["id"])
    assert (again["shoe_id"], again["shoe_confirmed"]) == (default, False)


def test_a_pair_that_came_from_one_session_does_not_move_with_the_next(client_a):
    first_pair = make_shoe(client_a, "First")
    second_pair = make_shoe(client_a, "Second")
    first = make_session(client_a, "First session")
    second = make_session(client_a, "Second session")
    plan_pair(client_a, first, first_pair)
    plan_pair(client_a, second, second_pair)

    run = upload(client_a, first)
    assert run["shoe_id"] == first_pair
    moved = upload(client_a, second, workout_id=run["id"])
    assert moved["plan_workout_id"] == second
    assert moved["shoe_id"] == first_pair


def test_a_session_named_by_its_inner_id_still_gives_its_pair(client_a):
    """Sessions edited under the id inside their composition are on watches
    under that id (test_session_inner_id.py), and their runs name it."""
    pair = make_shoe(client_a)
    inner = str(uuid.uuid4())
    session = make_session(client_a, inner_id=inner)
    plan_pair(client_a, session, pair)

    run = upload(client_a, inner)
    assert run["plan_workout_id"] == session
    assert run["shoe_id"] == pair


def test_a_run_from_before_the_pair_was_added_does_not_take_it(client_a):
    """The same rule as for the default pair: that distance is already in
    the pair's starting mileage."""
    pair = make_shoe(client_a, startDistance=300_000)
    session = make_session(client_a)
    plan_pair(client_a, session, pair)

    old = upload(client_a, session, start=datetime.now(timezone.utc) - timedelta(days=30))
    assert (old["shoe_id"], old["shoe_confirmed"]) == (None, False)
    listed = next(s for s in client_a.get(SHOES).json() if s["id"] == pair)
    assert listed["distance"] == 300_000


def test_an_upload_takes_nothing_from_another_athletes_session(client_a, client_b):
    pair = make_shoe(client_a)
    session = make_session(client_a)
    plan_pair(client_a, session, pair)

    run = upload(client_b, session)
    assert run["shoe_id"] is None
    assert run["shoe_confirmed"] is False


def test_linking_a_workout_by_hand_takes_the_planned_pair(client_a):
    default = make_shoe(client_a, "Daily trainer", isDefault=True)
    race = make_shoe(client_a, "Race pair")
    session = make_session(client_a)
    plan_pair(client_a, session, race)

    run = upload(client_a)
    assert run["shoe_id"] == default
    linked = link(client_a, run["id"], session)
    assert (linked["shoe_id"], linked["shoe_confirmed"]) == (race, True)

    # Unlinking is not a reason to change it back.
    unlinked = link(client_a, run["id"], None)
    assert (unlinked["shoe_id"], unlinked["shoe_confirmed"]) == (race, True)


def test_linking_by_hand_leaves_a_checked_pair_alone(client_a):
    default = make_shoe(client_a, "Daily trainer", isDefault=True)
    race = make_shoe(client_a, "Race pair")
    session = make_session(client_a)
    plan_pair(client_a, session, race)

    run = upload(client_a)
    set_by_hand(client_a, run["id"], default)
    assert link(client_a, run["id"], session)["shoe_id"] == default


def test_linking_by_hand_to_a_session_without_a_pair_changes_nothing(client_a):
    default = make_shoe(client_a, isDefault=True)
    run = upload(client_a)
    linked = link(client_a, run["id"], make_session(client_a))
    assert (linked["shoe_id"], linked["shoe_confirmed"]) == (default, False)


# ── what happens to the pair and to the session afterwards ──────────────────


def test_retiring_a_pair_takes_it_off_the_sessions_it_was_planned_on(client_a):
    going = make_shoe(client_a, "Worn out")
    staying = make_shoe(client_a, "Still good")
    default = make_shoe(client_a, "Daily trainer", isDefault=True)
    first = make_session(client_a, "First")
    second = make_session(client_a, "Second")
    third = make_session(client_a, "Third")
    plan_pair(client_a, first, going)
    plan_pair(client_a, second, going)
    plan_pair(client_a, third, staying)

    assert client_a.patch(f"{SHOES}/{going}", json={"retired": True}).status_code == 200
    assert planned(client_a, first) is None
    assert planned(client_a, second) is None
    assert planned(client_a, third) == staying

    # Its run gets the default again, to be checked like any other.
    run = upload(client_a, first)
    assert (run["shoe_id"], run["shoe_confirmed"]) == (default, False)

    # Bringing the pair back does not plan it again.
    assert client_a.patch(f"{SHOES}/{going}", json={"retired": False}).status_code == 200
    assert planned(client_a, second) is None


def test_a_retirement_that_is_refused_leaves_the_plans_as_they_were(client_a):
    pair = make_shoe(client_a)
    session = make_session(client_a)
    plan_pair(client_a, session, pair)

    # Retired and made the default in one go is refused as a whole.
    assert client_a.patch(f"{SHOES}/{pair}", json={"retired": True, "isDefault": True}).status_code == 422
    assert planned(client_a, session) == pair


def test_deleting_a_pair_takes_it_off_the_sessions_it_was_planned_on(client_a):
    pair = make_shoe(client_a)
    session = make_session(client_a)
    plan_pair(client_a, session, pair)

    assert client_a.delete(f"{SHOES}/{pair}").status_code == 204
    assert planned(client_a, session) is None
    assert client_a.get("/api/queue").json()[0]["planned_shoe_id"] is None
    assert upload(client_a, session)["shoe_id"] is None


def test_one_athletes_retirement_does_not_reach_anothers_sessions(client_a, client_b):
    pair_a = make_shoe(client_a)
    pair_b = make_shoe(client_b)
    session_b = make_session(client_b)
    plan_pair(client_b, session_b, pair_b)

    client_a.patch(f"{SHOES}/{pair_a}", json={"retired": True})
    assert planned(client_b, session_b) == pair_b


def test_the_planned_pair_stays_when_the_session_is_moved(client_a):
    """The missed-run sheet's "move" re-dates the session, as it does for a
    session with a fuelling plan."""
    pair = make_shoe(client_a)
    when = soon()
    session = make_session(client_a, when=when)
    plan_pair(client_a, session, pair)

    r = client_a.post(
        "/api/workouts/feedback",
        json={
            "id": str(uuid.uuid4()),
            "workoutId": session,
            "workoutName": "Long run",
            "scheduledDate": when.isoformat(),
            "detectedAt": (when + timedelta(hours=12)).isoformat(),
            "reason": "busy",
            "action": "move",
            "newDate": (when + timedelta(days=2)).isoformat(),
            "dismissed": False,
        },
    )
    assert r.status_code == 201, r.text
    assert planned(client_a, session) == pair


def test_the_planned_pair_stays_when_the_session_is_edited(client_a):
    """An edit replaces the stored composition as a whole, which is why the
    pair is not kept inside it."""
    pair = make_shoe(client_a)
    session = make_session(client_a, "Tempo 20")
    plan_pair(client_a, session, pair)

    # The coach changing the queue item itself.
    changed = {"displayName": "Tempo 25", "scheduledDate": soon(3).isoformat()}
    r = client_a.patch(f"/api/queue/{session}", json={"title": "Tempo 25", "workoutData": changed})
    assert r.status_code == 200, r.text
    assert planned(client_a, session) == pair

    # The coach editing a session that is on the watch: an action the phone
    # applies and then confirms.
    edit = {"workoutId": session, "action": "edit", "composition": {"displayName": "Tempo 30"}}
    action = client_a.post("/api/workouts/actions", json=edit)
    assert action.status_code == 201, action.text
    assert client_a.delete(f"/api/workouts/actions/{action.json()['id']}").status_code == 200
    item = client_a.get("/api/queue").json()[0]
    assert item["workout_data"]["displayName"] == "Tempo 30"
    assert item["planned_shoe_id"] == pair


def test_the_planned_pair_stays_when_the_session_is_skipped(client_a):
    pair = make_shoe(client_a)
    session = make_session(client_a)
    plan_pair(client_a, session, pair)

    assert client_a.patch(f"/api/queue/{session}/status", json={"status": "skipped"}).status_code == 200
    assert planned(client_a, session) == pair
    # A skipped session can still be linked by hand, and then gives its pair.
    run = upload(client_a)
    assert link(client_a, run["id"], session)["shoe_id"] == pair


def test_a_composition_cannot_claim_a_planned_pair(client_a):
    """The phone reads `plannedShoeId` on a composition. It comes from the
    column: a stored composition that carries the key says nothing."""
    pair = make_shoe(client_a)
    stray = str(uuid.uuid4())
    r = client_a.post(
        "/api/queue",
        json={
            "activityType": "running",
            "title": "Easy",
            "workoutData": {"displayName": "Easy", "scheduledDate": soon().isoformat(), "plannedShoeId": stray},
        },
    )
    session = r.json()["id"]

    (composition,) = client_a.get("/api/workouts/queue").json()
    assert composition["plannedShoeId"] is None
    assert upload(client_a, session)["shoe_id"] is None

    plan_pair(client_a, session, pair)
    (composition,) = client_a.get("/api/workouts/queue").json()
    assert composition["plannedShoeId"] == pair


def test_deleting_a_session_leaves_the_pair(client_a):
    pair = make_shoe(client_a)
    session = make_session(client_a)
    plan_pair(client_a, session, pair)

    assert client_a.delete(f"/api/queue/{session}").status_code == 204
    assert [s["id"] for s in client_a.get(SHOES).json()] == [pair]
