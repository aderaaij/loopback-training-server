"""Two requests about the same thing, at the same time.

The phone uploads a run two or three times, sends its watch snapshot from
several places and repeats a request that got no answer, so requests overlap.
Each of these used to end in a 500, a list with everything in it twice, or
an upload writing over what the athlete had just set by hand.
"""

import threading
import time
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import app
from app.models.workout import Workout

ROUNDS = 6
AT_ONCE = 6


def _own_client(client) -> TestClient:
    own = TestClient(app, raise_server_exceptions=False)
    own.headers["Authorization"] = client.headers["Authorization"]
    return own


def at_once(client, send) -> list:
    """`send(client, i)` from several threads that start together."""
    barrier = threading.Barrier(AT_ONCE)
    answers = [None] * AT_ONCE

    def run(i):
        own = _own_client(client)
        barrier.wait()
        answers[i] = send(own, i)

    threads = [threading.Thread(target=run, args=(i,)) for i in range(AT_ONCE)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return answers


def while_held(engine, session_factory, client, change, send):
    """What `send` answers when it arrives after `change(db)` has written and
    before that is committed: the other request is caught half way."""
    answer = []
    with session_factory() as db:
        change(db)
        db.flush()
        thread = threading.Thread(target=lambda: answer.append(send(_own_client(client))))
        thread.start()
        deadline = time.monotonic() + 10
        with engine.connect() as watch:
            while not watch.scalar(
                text("SELECT count(*) FROM pg_stat_activity WHERE datname = current_database() AND wait_event_type = 'Lock'")
            ):
                assert time.monotonic() < deadline, "the request never came to wait"
                watch.rollback()
                time.sleep(0.02)
        db.commit()
    thread.join()
    return answer[0]


def workout(**over):
    body = {
        "id": str(uuid.uuid4()),
        "activityType": "running",
        "startDate": "2026-06-01T07:00:00Z",
        "endDate": "2026-06-01T08:00:00Z",
        "duration": 3600,
        "totalDistance": 10000,
    }
    body.update(over)
    return body


def make_session(client, title="Easy run"):
    r = client.post("/api/queue", json={"activityType": "running", "title": title})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def make_shoe(client, name="Trainer", **extra):
    r = client.post("/api/shoes", json={"name": name, **extra})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_first_uploads_of_one_run(client_a):
    for _ in range(ROUNDS):
        run = workout()
        answers = at_once(client_a, lambda c, i: c.post("/api/workouts", json=run))
        assert [r.status_code for r in answers] == [201] * AT_ONCE
        assert {r.json()["id"] for r in answers} == {run["id"]}
    assert len(client_a.get("/api/workouts").json()) == ROUNDS


def test_first_uploads_of_one_id_by_two_athletes(engine, session_factory, client_a, user_b, client_b):
    """The other athlete's upload lands first: the refusal it always was."""
    run = workout()

    def by_b(db):
        db.add(Workout(
            id=uuid.UUID(run["id"]), user_id=user_b[0], activity_type="running",
            start_date=run["startDate"], end_date=run["endDate"], data={},
        ))

    answer = while_held(engine, session_factory, client_a, by_b, lambda c: c.post("/api/workouts", json=run))
    assert answer.status_code == 409
    assert client_b.get(f"/api/workouts/{run['id']}").status_code == 200


def test_an_upload_does_not_undo_a_link_made_meanwhile(engine, session_factory, client_a):
    matched, chosen = make_session(client_a, "Matched"), make_session(client_a, "Chosen")
    run = workout()
    client_a.post("/api/workouts", json=run)

    def link(db):
        row = db.get(Workout, uuid.UUID(run["id"]))
        row.plan_workout_id, row.plan_link_manual = uuid.UUID(chosen), True

    answer = while_held(
        engine, session_factory, client_a, link,
        lambda c: c.post("/api/workouts", json={**run, "planWorkoutId": matched}),
    )
    assert answer.status_code == 201
    assert answer.json()["plan_workout_id"] == chosen


def test_an_upload_does_not_undo_a_pair_chosen_meanwhile(engine, session_factory, client_a):
    planned, worn = make_shoe(client_a, "Planned"), make_shoe(client_a, "Worn")
    session = make_session(client_a)
    client_a.put(f"/api/workouts/queue/{session}/shoe", json={"shoeId": planned})
    run = workout(startDate="2099-06-01T07:00:00Z", endDate="2099-06-01T08:00:00Z")
    client_a.post("/api/workouts", json=run)

    def choose(db):
        row = db.get(Workout, uuid.UUID(run["id"]))
        row.shoe_id, row.shoe_confirmed = uuid.UUID(worn), True

    answer = while_held(
        engine, session_factory, client_a, choose,
        lambda c: c.post("/api/workouts", json={**run, "planWorkoutId": session}),
    )
    assert answer.json()["plan_workout_id"] == session
    assert answer.json()["shoe_id"] == worn


def test_the_reason_for_a_difference_survives_a_comparison_sent_meanwhile(engine, session_factory, client_a):
    session = make_session(client_a)
    run = workout(planWorkoutId=session)
    client_a.post("/api/workouts", json=run)
    url = f"/api/workouts/{run['id']}/plan-deviation"
    compared = {"kind": "shorter", "measure": "distance", "planned": 12000, "actual": 10000}
    stored = client_a.put(url, json=compared).json()

    def answered(db):
        db.get(Workout, uuid.UUID(run["id"])).plan_deviation = {**stored, "reason": "pain", "note": "Left calf"}

    answer = while_held(
        engine, session_factory, client_a, answered, lambda c: c.put(url, json={**compared, "actual": 10001})
    )
    assert (answer.json()["reason"], answer.json()["note"]) == ("pain", "Left calf")


def test_a_session_counts_one_of_the_workouts_linked_to_it(client_a):
    for _ in range(ROUNDS):
        session = make_session(client_a)
        runs = [workout() for _ in range(AT_ONCE)]
        for run in runs:
            client_a.post("/api/workouts", json=run)
        answers = at_once(
            client_a,
            lambda c, i: c.put(f"/api/workouts/{runs[i]['id']}/plan-link", json={"planWorkoutId": session}),
        )
        assert [r.status_code for r in answers] == [200] * AT_ONCE
        assert len(client_a.get("/api/workouts", params={"plan_workout_id": session}).json()) == 1


def test_workouts_that_trade_sessions(client_a):
    """Each link takes a session from another workout and gives one back. Held
    one by one, those rows were taken in the opposite order by the next."""
    sessions = [make_session(client_a) for _ in range(3)]
    runs = [workout() for _ in range(3)]
    for run in runs:
        client_a.post("/api/workouts", json=run)
    for turn in range(ROUNDS * 3):
        answers = at_once(
            client_a,
            lambda c, i: c.put(
                f"/api/workouts/{runs[i % 3]['id']}/plan-link",
                json={"planWorkoutId": sessions[(i * 2 + turn) % 3]},
            ),
        )
        assert [r.status_code for r in answers] == [200] * AT_ONCE


def test_watch_snapshots(client_a):
    for _ in range(ROUNDS):
        snapshot = [
            {
                "id": str(uuid.uuid4()),
                "displayName": "Run",
                "date": {"year": 2026, "month": 7, "day": day, "hour": 8, "minute": 0},
            }
            for day in range(1, 6)
        ]
        answers = at_once(client_a, lambda c, i: c.put("/api/workouts/inventory", json=snapshot))
        assert [r.status_code for r in answers] == [200] * AT_ONCE
        assert len(client_a.get("/api/workouts/inventory").json()) == len(snapshot)


def test_making_a_pair_the_default(client_a):
    for _ in range(ROUNDS):
        answers = at_once(client_a, lambda c, i: c.post("/api/shoes", json={"name": f"Pair {i}", "isDefault": True}))
        assert [r.status_code for r in answers] == [201] * AT_ONCE
        ids = [r.json()["id"] for r in answers]
        answers = at_once(client_a, lambda c, i: c.patch(f"/api/shoes/{ids[i]}", json={"isDefault": True}))
        assert [r.status_code for r in answers] == [200] * AT_ONCE
        assert sum(s["isDefault"] for s in client_a.get("/api/shoes").json()) == 1


@pytest.mark.parametrize("owner", ["workout", "session"])
def test_replacing_a_fuelling_list(client_a, owner):
    if owner == "workout":
        run = workout()
        client_a.post("/api/workouts", json=run)
        url = f"/api/workouts/{run['id']}/fuel"
    else:
        url = f"/api/workouts/queue/{make_session(client_a)}/fuel"
    entries = {"entries": [{"name": "Gel", "kind": "gel", "carbsG": 25}]}
    for _ in range(ROUNDS):
        answers = at_once(client_a, lambda c, i: c.put(url, json=entries))
        assert [r.status_code for r in answers] == [200] * AT_ONCE
        assert len(client_a.get(url).json()["entries"]) == 1
