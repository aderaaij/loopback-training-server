"""An athlete with a Garmin watch and no phone app (app/garmin_watch.py).

Nobody picks up the coach's changes or reports what the watch holds for them,
so the server does both. For everyone with the phone app nothing may change:
there "applied" means the phone did it.
"""

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select
from test_token_scope import _bearer, _mint
from test_watch import LIST, NOW, act, at, composition, queue, step, the_clock  # noqa: F401 (the_clock: a fixture)

from app.models.queue import WorkoutQueue
from app.session_match import Done, Planned, session_of

ACTIONS = "/api/workouts/actions"
INVENTORY = "/api/workouts/inventory"
CONTEXT = "/api/plan-notes/context"


@pytest.fixture()
def watch_a(client_a):
    return _bearer(_mint(client_a, name="Garmin watch", scope="watch")["token"])


def item(client, session):
    return next(i for i in client.get("/api/queue").json() if i["id"] == session)


def run(client, start, **more):
    begin = datetime.fromisoformat(start.replace("Z", "+00:00"))
    body = {
        "id": str(uuid.uuid4()), "activityType": "running", "startDate": start,
        "endDate": (begin + timedelta(minutes=40)).isoformat(), "duration": 2400, "totalDistance": 8000, **more,
    }
    r = client.post("/api/workouts", json=body)
    assert r.status_code == 201, r.text
    return body["id"]


# ── who this is about ──


def consent(client):
    client.put("/api/me/data-consent", json={"domains": ["training"]})


def inventory(client):
    client.put(INVENTORY, json=[{"id": str(uuid.uuid4()), "displayName": "x", "date": {"year": 2026, "month": 12, "day": 24, "hour": 7, "minute": 0}}])


def fetched(client):
    client.patch(f"/api/queue/{queue(client, 'fetched')}/status", json={"status": "fetched"})


def phone(client):
    _bearer(_mint(client, name="iPhone")["token"]).get("/api/workouts", headers={"User-Agent": "Loopback-iOS/1.2 (30)"})


@pytest.mark.parametrize("sign", [consent, inventory, fetched, phone])
def test_with_any_sign_of_the_phone_app_a_change_waits_for_it(client_a, watch_a, sign):
    sign(client_a)
    session = queue(client_a)
    made = act(client_a, session, data=composition("edited"))
    assert made["applied"] is False
    assert len(client_a.get(ACTIONS).json()) == 1
    assert item(client_a, session)["title"] == "Easy 8 km"
    ctx = client_a.get(CONTEXT).json()
    assert ctx["watch"] == "garmin"
    assert "as well as the one on an iPhone" in ctx["watch_hint"]


def test_without_a_garmin_watch_nothing_changes(client_a):
    session = queue(client_a)
    assert act(client_a, session, "delete")["applied"] is False
    assert len(client_a.get(ACTIONS).json()) == 1
    assert client_a.get(INVENTORY).json() == []
    ctx = client_a.get(CONTEXT).json()
    assert (ctx["watch"], ctx["watch_hint"]) == (None, "")


def test_another_athletes_watch_is_not_mine(client_b, watch_a):
    session = queue(client_b)
    assert act(client_b, session, "delete")["applied"] is False
    assert client_b.get(CONTEXT).json()["watch"] is None


# ── changes ──


def test_an_edit_is_made_at_once(client_a, watch_a):
    session = queue(client_a)
    made = act(client_a, session, data=composition("Short 5 km", at(2), [step("distance", 5, "kilometers")]))
    assert (made["applied"], made["warning"]) == (True, None)
    assert client_a.get(ACTIONS).json() == []
    now = item(client_a, session)
    assert (now["title"], now["scheduled_date"][:10], now["status"]) == ("Short 5 km", "2026-12-26", "pending")
    assert [w["name"] for w in watch_a.get(LIST).json()["workouts"]] == ["Short 5 km"]


def test_a_batch_is_made_in_its_order(client_a, watch_a):
    one, two = queue(client_a, "one"), queue(client_a, "two")
    r = client_a.post(f"{ACTIONS}/batch", json=[
        {"workoutId": one, "action": "edit", "composition": composition("first")},
        {"workoutId": one, "action": "edit", "composition": composition("second")},
        {"workoutId": two, "action": "delete"},
    ])
    assert [a["applied"] for a in r.json()] == [True, True, True]
    assert item(client_a, one)["title"] == "second"
    assert item(client_a, two)["status"] == "skipped"
    assert client_a.get(ACTIONS).json() == []


def test_what_waited_is_made_when_the_watch_is_connected(client_a):
    session = queue(client_a)
    act(client_a, session, data=composition("edited"))
    assert item(client_a, session)["title"] == "Easy 8 km"
    _mint(client_a, name="My script")
    assert len(client_a.get(ACTIONS).json()) == 1
    _mint(client_a, name="Garmin watch", scope="watch")
    assert client_a.get(ACTIONS).json() == []
    assert item(client_a, session)["title"] == "edited"


def test_the_answer_says_when_nothing_came_of_it(client_a, watch_a):
    made = act(client_a, str(uuid.uuid4()), "delete")
    assert made["applied"] is False
    assert "nothing was changed" in made["warning"]
    assert client_a.get(ACTIONS).json() == []

    skipped = queue(client_a)
    client_a.patch(f"/api/queue/{skipped}/status", json={"status": "skipped"})
    made = act(client_a, skipped, data=composition("again"))
    assert "already skipped" in made["warning"]


# ── what is on the watch, and what was missed ──


def test_the_report_comes_from_the_queue(client_a, watch_a):
    client_a.put("/api/me/timezone", json={"timezone": "Europe/Lisbon"})
    ids = {name: queue(client_a, name, at(days)) for name, days in
           [("long ago", -40), ("missed", -3), ("done", -2), ("linked", -5), ("skipped", -4), ("ahead", 3), ("far", 12)]}
    client_a.patch(f"/api/queue/{ids['skipped']}/status", json={"status": "skipped"})
    run(client_a, at(-2, hour=9))
    # At another time of day, so only the link says it.
    run(client_a, at(-5, hour=20), planWorkoutId=ids["linked"])

    rows = client_a.get(INVENTORY).json()
    assert [(r["display_name"], r["complete"]) for r in rows] == [
        ("linked", True), ("missed", False), ("done", True), ("ahead", False),
    ]
    assert rows[1]["id"] == ids["missed"]
    assert (rows[1]["year"], rows[1]["month"], rows[1]["day"], rows[1]["hour"]) == (2026, 12, 21, 7)


def test_a_workout_that_was_unlinked_by_hand_does_not_count(client_a, watch_a):
    queue(client_a, "x", at(-1))
    workout = run(client_a, at(-1))
    assert client_a.get(INVENTORY).json()[0]["complete"] is True
    assert client_a.put(f"/api/workouts/{workout}/plan-link", json={"planWorkoutId": None}).status_code == 200
    assert client_a.get(INVENTORY).json()[0]["complete"] is False


def test_reading_it_changes_no_session(client_a, watch_a, session_factory):
    queue(client_a, "x", at(-1))
    run(client_a, at(-1))
    client_a.get(INVENTORY)
    with session_factory() as db:
        assert db.scalars(select(WorkoutQueue.status)).all() == ["pending"]


def test_which_session_a_workout_was():
    a, b = (Planned(uuid.uuid4(), "running", NOW + timedelta(hours=h)) for h in (0, 8))
    ride = Planned(uuid.uuid4(), "cycling", NOW)
    done = lambda hours: Done("running", NOW + timedelta(hours=hours))  # noqa: E731
    assert session_of(done(-1), [a, b, ride]) == a.id
    assert session_of(done(6), [a]) == a.id
    assert session_of(done(6.1), [a]) is None
    # Between the two it can have been either.
    assert session_of(done(4), [a, b]) is None
    assert session_of(done(0), []) is None


# ── what the coach is told ──


def test_the_coach_is_told(client_a, watch_a):
    coach = _bearer(_mint(client_a, scope="coach")["token"])
    ctx = coach.get(CONTEXT).json()
    assert ctx["watch"] == "garmin"
    for needed in ("no Loopback app on an iPhone", "yesterday to a week ahead", "ten at most", "pool swim",
                   "'pending'", "`applied`", "ask before you treat it as one"):
        assert needed in ctx["watch_hint"], needed


def test_an_expired_token_is_no_watch(client_a):
    soon = (datetime.now(timezone.utc) + timedelta(seconds=1)).isoformat()
    _mint(client_a, name="Garmin watch", scope="watch", expiresAt=soon)
    import time

    time.sleep(1.1)
    assert client_a.get(CONTEXT).json()["watch"] is None
