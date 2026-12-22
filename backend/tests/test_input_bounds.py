"""Input the server cannot store or read back is refused with a 422.

Each of these used to be a 500. A date near either end of the calendar was
worse: it was stored, and every list that held it failed from then on.
"""

import json
import uuid

import pytest
from fastapi.testclient import TestClient

from app.best_efforts import run_efforts
from app.main import app

NAN, INF = float("nan"), float("inf")
# Valid ISO 8601. The first and last cannot be written in UTC, the other two
# not in a zone west or east of it.
OFF_THE_CALENDAR = [
    "0001-01-01T00:00:00+14:00",
    "0001-01-01T00:00:00Z",
    "9999-12-31T23:00:00Z",
    "9999-12-31T23:00:00-12:00",
]
LISTS = [
    "/api/workouts",
    "/api/workouts/summary",
    "/api/workouts/load",
    "/api/workouts/best-efforts",
    "/api/workouts/queue",
    "/api/workouts/queue/scheduled?from=2020-01-01T00:00:00Z",
    "/api/workouts/actions",
    "/api/workouts/feedback",
    "/api/workouts/inventory",
    "/api/queue",
    "/api/queue/pending",
    "/api/shoes",
    "/api/fuel/history",
    "/api/schedule/calendar",
]


@pytest.fixture()
def client(client_a):
    own = TestClient(app, raise_server_exceptions=False)
    own.headers["Authorization"] = client_a.headers["Authorization"]
    return own


def send(client, method, url, body):
    """As text, because the test client itself refuses to write NaN."""
    return client.request(method, url, content=json.dumps(body), headers={"Content-Type": "application/json"})


def refused(client, method, url, body):
    r = send(client, method, url, body)
    assert r.status_code == 422, (r.status_code, r.text[:300])
    for path in LISTS:
        assert client.get(path).status_code == 200, path


def workout(**over):
    return {
        "id": str(uuid.uuid4()),
        "activityType": "running",
        "startDate": "2026-06-01T07:00:00Z",
        "endDate": "2026-06-01T08:00:00Z",
        "duration": 3600,
        "totalDistance": 10000,
        **over,
    }


def session(**over):
    return {"activityType": "running", "title": "Easy run", **over}


def check_in(**over):
    return {
        "id": str(uuid.uuid4()),
        "workoutId": str(uuid.uuid4()),
        "workoutName": "Easy run",
        "scheduledDate": "2026-06-01T07:00:00Z",
        "detectedAt": "2026-06-01T07:00:00Z",
        "reason": "busy",
        "action": "skip",
        "dismissed": False,
        **over,
    }


@pytest.mark.parametrize(
    "over",
    [
        {"activityType": "x" * 101},
        {"source": "x" * 256},
        {"duration": NAN},
        {"totalDistance": INF},
        {"data": {"note": NAN}},
        {"heartRate": [{"timestamp": "2026-06-01T07:00:00Z", "value": NAN}]},
        *({"startDate": when} for when in OFF_THE_CALENDAR),
        *({"endDate": when} for when in OFF_THE_CALENDAR),
    ],
    ids=str,
)
def test_workout(client, over):
    refused(client, "POST", "/api/workouts", workout(**over))


@pytest.mark.parametrize("body", [[], [1], "run", 5])
def test_a_body_that_is_not_a_workout(client, body):
    refused(client, "POST", "/api/workouts", body)


def test_what_fits_is_still_taken(client):
    body = workout(activityType="x" * 100, source="y" * 255, splits=[{"distance": 1000.5}], data=None)
    r = send(client, "POST", "/api/workouts", body)
    assert r.status_code == 201, r.text
    assert r.json()["data"] == {"splits": [{"distance": 1000.5}]}


@pytest.mark.parametrize(
    "over",
    [
        {"title": "x" * 256},
        {"activityType": "x" * 101},
        {"workoutData": {"value": INF}},
        *({"scheduledDate": when} for when in OFF_THE_CALENDAR),
    ],
    ids=str,
)
def test_session(client, over):
    refused(client, "POST", "/api/queue", session(**over))
    refused(client, "POST", "/api/queue/batch", [session(), session(**over)])
    made = send(client, "POST", "/api/queue", session()).json()["id"]
    refused(client, "PATCH", f"/api/queue/{made}", over)


@pytest.mark.parametrize("when", OFF_THE_CALENDAR)
def test_a_composition_dated_off_the_calendar_is_an_undated_one(client, when):
    """As one with a date that cannot be read at all always was."""
    made = send(client, "POST", "/api/queue", session(workoutData={"scheduledDate": when}))
    assert made.status_code == 201, made.text
    action = send(
        client, "POST", "/api/workouts/actions",
        {"workoutId": made.json()["id"], "action": "edit", "composition": {"scheduledDate": when}},
    ).json()
    assert client.delete(f"/api/workouts/actions/{action['id']}").status_code == 200
    for path in LISTS:
        assert client.get(path).status_code == 200, path


def test_action(client):
    refused(
        client, "POST", "/api/workouts/actions",
        {"workoutId": str(uuid.uuid4()), "action": "edit", "composition": {"value": NAN}},
    )


@pytest.mark.parametrize("field", ["scheduledDate", "detectedAt", "acknowledgedAt", "newDate"])
@pytest.mark.parametrize("when", OFF_THE_CALENDAR)
def test_check_in(client, field, when):
    refused(client, "POST", "/api/workouts/feedback", check_in(action="move", **{field: when}))


def test_a_check_in_under_the_id_of_another(client, client_b):
    first = check_in()
    assert send(client, "POST", "/api/workouts/feedback", first).status_code == 201
    assert send(client, "POST", "/api/workouts/feedback", first).status_code == 201  # sent again
    assert send(client, "POST", "/api/workouts/feedback", check_in(id=first["id"])).status_code == 409
    assert client_b.post("/api/workouts/feedback", json=first).status_code == 409


def test_inventory(client):
    item = {"id": str(uuid.uuid4()), "displayName": "Run"}
    date = {"year": 2026, "month": 7, "day": 1, "hour": 8, "minute": 0}
    # What Swift's DateComponents holds for a part that was never set.
    refused(client, "PUT", "/api/workouts/inventory", [{**item, "date": {**date, "year": 2**63 - 1}}])


@pytest.mark.parametrize("over", [{"startDistance": INF}, {"targetDistance": INF}, {"startDistance": NAN}], ids=str)
def test_shoe(client, over):
    refused(client, "POST", "/api/shoes", {"name": "Trainer", **over})


@pytest.mark.parametrize("over", [{"planned": INF}, {"actual": INF}, {"actual": NAN}], ids=str)
def test_plan_deviation(client, over):
    made = send(client, "POST", "/api/queue", session()).json()["id"]
    run = workout(planWorkoutId=made)
    send(client, "POST", "/api/workouts", run)
    body = {"kind": "shorter", "measure": "distance", "planned": 12000, "actual": 10000, **over}
    refused(client, "PUT", f"/api/workouts/{run['id']}/plan-deviation", body)


@pytest.mark.parametrize("query", ["limit=-1", "offset=-1", "offset=99999999999999999999"])
def test_page(client, query):
    assert client.get(f"/api/workouts?{query}").status_code == 422


def test_workouts_that_started_together_are_each_on_one_page(client):
    runs = [workout() for _ in range(30)]
    for run in runs:
        send(client, "POST", "/api/workouts", run)
    pages = []
    for offset in range(0, 30, 5):
        pages += [w["id"] for w in client.get("/api/workouts", params={"limit": 5, "offset": offset}).json()]
    assert sorted(pages) == sorted(r["id"] for r in runs)


def test_splits_whose_sum_overflows_hold_no_effort():
    """They made the best efforts fail for every run of the account."""
    assert run_efforts([{"distance": 1e308, "duration": 100}] * 2, 10_000) == {}
