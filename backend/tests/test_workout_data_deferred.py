"""A workout's samples stay in the database unless a request returns them.

`workout.data` holds what the phone sent beyond the summary columns: for a
GPS run the route and every sample series, about 600 kB. The column is
deferred on the model, so a query for workout rows leaves it behind. These
tests watch the SQL each request sends: the lists, the calendar, the plan
checks and the single-workout routes that return no samples must not select
the column, and the routes that do return samples must fetch the row once.
"""

import re
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import event

NOW = datetime.now(timezone.utc).replace(microsecond=0)
_FROM_WORKOUT = re.compile(r"\bFROM workout\b(?!_)")


def iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


@pytest.fixture()
def statements(engine):
    """Every SQL statement sent while the test runs, in order."""
    seen: list[str] = []

    def note(conn, cursor, statement, parameters, context, executemany):
        seen.append(statement)

    event.listen(engine, "before_cursor_execute", note)
    yield seen
    event.remove(engine, "before_cursor_execute", note)


def reading_samples(statements: list[str]) -> list[str]:
    return [s for s in statements if "workout.data" in s]


def workout_selects(statements: list[str]) -> list[str]:
    return [s for s in statements if s.lstrip().upper().startswith("SELECT") and _FROM_WORKOUT.search(s)]


def samples(bpm: float) -> dict:
    return {
        "heartRate": [{"timestamp": iso(NOW), "value": bpm}, {"timestamp": iso(NOW), "value": bpm + 1}],
        "route": [{"latitude": 38.7, "longitude": -9.1, "altitude": 12.0, "timestamp": iso(NOW)}],
        "splits": [{"index": 0, "distance": 1000.0, "duration": 330.0}],
    }


def upload(client, started: datetime, activity="running", workout_id=None, bpm=150.0, session=None):
    body = {
        "id": workout_id or str(uuid.uuid4()),
        "activityType": activity,
        "startDate": iso(started),
        "endDate": iso(started + timedelta(minutes=40)),
        "duration": 2400,
        "totalDistance": 7000,
        **samples(bpm),
    }
    if session:
        body["planWorkoutId"] = session
    r = client.post("/api/workouts", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def test_requests_that_return_no_samples_do_not_read_them(client_a, statements):
    today = NOW.date()
    plan = client_a.post(
        "/api/plans", json={"name": "10K", "activityType": "running", "startDate": today.isoformat()}
    ).json()
    session = client_a.post(
        "/api/queue",
        json={"activityType": "running", "title": "Easy 7K", "planId": plan["id"], "scheduledDate": iso(NOW)},
    ).json()
    other_session = client_a.post(
        "/api/queue", json={"activityType": "running", "title": "Easy 5K", "scheduledDate": iso(NOW)}
    ).json()
    gym = client_a.post(
        "/api/plans", json={"name": "Gym", "activityType": "strength", "startDate": today.isoformat()}
    ).json()
    weekday = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")[today.weekday()]
    r = client_a.put(
        f"/api/plans/{gym['id']}/schedule",
        json={"startDate": today.isoformat(), "weeks": 1, "days": {weekday: {"title": "Upper"}}},
    )
    assert r.status_code == 200, r.text
    shoe = client_a.post("/api/shoes", json={"name": "Daily trainer"}).json()

    run = upload(client_a, NOW - timedelta(hours=2), session=session["id"])["id"]
    earlier = upload(client_a, NOW - timedelta(days=3))["id"]
    upload(client_a, NOW - timedelta(hours=1), activity="traditionalStrength")
    r = client_a.post(f"/api/workouts/{run}/fuel", json={"name": "Banana", "kind": "other", "carbsG": 25})
    assert r.status_code == 201, r.text

    deviation = {"kind": "shorter", "measure": "distance", "planned": 8000, "actual": 7000}
    requests = [
        # The phone on every launch, the dashboard's list, the coach.
        ("GET", "/api/workouts?limit=200", None, 200),
        ("GET", f"/api/workouts?activity_type=running&start_after={iso(NOW - timedelta(days=14))}&limit=100", None, 200),
        ("GET", f"/api/workouts?plan_workout_id={session['id']}", None, 200),
        ("GET", "/api/workouts/summary?period=week", None, 200),
        ("GET", f"/api/schedule/calendar?from={today - timedelta(days=14)}&to={today + timedelta(days=56)}", None, 200),
        ("GET", "/api/plans", None, 200),
        ("GET", f"/api/plans/{gym['id']}", None, 200),
        ("POST", f"/api/plans/{plan['id']}/validate", None, 200),
        ("GET", f"/api/plans/{plan['id']}/summary", None, 200),
        ("PUT", f"/api/plans/{plan['id']}/review", {"summary": "A steady block."}, 200),
        ("DELETE", f"/api/plans/{plan['id']}/review", None, 204),
        ("POST", "/api/queue", {"activityType": "running", "title": "Long", "scheduledDate": iso(NOW + timedelta(days=2))}, 201),
        ("GET", "/api/workouts/inventory", None, 200),
        ("GET", "/api/shoes", None, 200),
        ("GET", "/api/fuel/history", None, 200),
        # One workout, by id.
        ("GET", f"/api/workouts/{run}/context", None, 200),
        ("GET", f"/api/workouts/{run}/fuel", None, 200),
        ("PUT", f"/api/workouts/{run}/fuel", {"entries": []}, 200),
        ("PUT", f"/api/workouts/{run}/plan-deviation", deviation, 200),
        ("DELETE", f"/api/workouts/{run}/plan-deviation", None, 204),
        ("PUT", f"/api/workouts/{run}/shoe", {"shoeId": shoe["id"]}, 200),
        ("PUT", f"/api/workouts/{run}/analysis", {"summary": "Even pace, strong finish."}, 200),
        ("DELETE", f"/api/workouts/{run}/analysis", None, 204),
        # Takes the session from `run`, whose row is found and changed too.
        ("PUT", f"/api/workouts/{earlier}/plan-link", {"planWorkoutId": session["id"]}, 200),
        ("PUT", f"/api/workouts/{run}/plan-link", {"planWorkoutId": other_session["id"]}, 200),
        ("DELETE", f"/api/workouts/{earlier}", None, 204),
    ]
    for method, path, body, expected in requests:
        statements.clear()
        r = client_a.request(method, path, json=body)
        assert r.status_code == expected, f"{method} {path}: {r.status_code} {r.text}"
        assert not reading_samples(statements), f"{method} {path} read the samples:\n{reading_samples(statements)[0]}"

    # The workouts are still whole.
    assert client_a.get(f"/api/workouts/{run}").json()["data"] == samples(150.0)


def test_the_list_still_carries_every_column_it_did(client_a):
    session = client_a.post(
        "/api/queue", json={"activityType": "running", "title": "Easy 7K", "scheduledDate": iso(NOW)}
    ).json()
    run = upload(client_a, NOW - timedelta(hours=2), session=session["id"])

    (listed,) = client_a.get("/api/workouts").json()
    assert "data" not in listed
    assert listed == {k: v for k, v in run.items() if k not in ("data", "updated_at")}


@pytest.mark.parametrize("suffix", ["", "?include_samples=false", "/splits", "/heartrate", "/heartrate?max_samples=16"])
def test_requests_that_return_samples_fetch_the_workout_once(client_a, statements, suffix):
    run = upload(client_a, NOW - timedelta(hours=2))["id"]

    statements.clear()
    r = client_a.get(f"/api/workouts/{run}{suffix}")
    assert r.status_code == 200, r.text

    # One query for the row, samples included: not the row first and its
    # samples in a second one.
    (query,) = workout_selects(statements)
    assert "workout.data" in query

    if suffix == "":
        assert r.json()["data"] == samples(150.0)
    elif suffix == "?include_samples=false":
        assert r.json()["data"]["samplesSummary"]["heartRate"]["count"] == 2
        assert "route" not in r.json()["data"]
    elif suffix == "/splits":
        assert r.json() == samples(150.0)["splits"]
    else:
        assert [s["value"] for s in r.json()] == [150.0, 151.0]


def test_a_second_upload_replaces_the_samples_without_reading_the_old_ones(client_a, statements):
    """The phone sends a run again a while after it ended. The stored samples
    are about to be replaced, so fetching them first is 600 kB for nothing."""
    first = upload(client_a, NOW - timedelta(hours=2), bpm=150.0)

    statements.clear()
    second = upload(client_a, NOW - timedelta(hours=2), workout_id=first["id"], bpm=120.0)

    assert second["data"] == samples(120.0)
    # Read once, after the write, for the answer (which carries the workout
    # whole, as it always has).
    fetched = [s for s in reading_samples(statements) if s.lstrip().upper().startswith("SELECT")]
    assert len(fetched) == 1
    assert statements.index(fetched[0]) > max(
        i for i, s in enumerate(statements) if s.lstrip().startswith("UPDATE workout ")
    )
    assert client_a.get(f"/api/workouts/{first['id']}").json()["data"] == samples(120.0)
    assert second["updated_at"] > first["updated_at"]


def test_an_unchanged_second_upload_writes_nothing(client_a):
    """The phone sends every run a second time, and a reinstall sends them
    all again. With the old samples not loaded there is nothing here to
    compare the new ones with, so the database does it: the same samples are
    not written again and the workout keeps its `updated_at`."""
    first = upload(client_a, NOW - timedelta(hours=3), bpm=150.0)
    again = upload(client_a, NOW - timedelta(hours=3), workout_id=first["id"], bpm=150.0)

    assert again["updated_at"] == first["updated_at"]
    assert again["data"] == samples(150.0)


def test_a_second_upload_that_changes_a_column_keeps_the_samples_unwritten(client_a, statements):
    """The usual second upload adds the recovery heart rate and leaves the
    samples as they were: the column changes, the samples stay."""
    started = NOW - timedelta(hours=4)
    first = upload(client_a, started, bpm=150.0)
    body = {
        "id": first["id"],
        "activityType": "running",
        "startDate": iso(started),
        "endDate": iso(started + timedelta(minutes=40)),
        "duration": 2400,
        "totalDistance": 7000,
        "heartRateAfter1Min": 131.0,
        **samples(150.0),
    }
    statements.clear()
    r = client_a.post("/api/workouts", json=body)
    assert r.status_code == 201, r.text
    assert r.json()["heart_rate_after_1min"] == 131.0
    assert r.json()["data"] == samples(150.0)
    # The column's own UPDATE does not carry the samples.
    column_updates = [s for s in statements if s.lstrip().startswith("UPDATE workout ") and "heart_rate_after_1min" in s]
    assert len(column_updates) == 1 and "data=" not in column_updates[0]


def test_the_context_of_a_strength_app_workout_reads_two_keys_of_it(client_a, statements):
    """A workout from the app the athlete logs strength in has that app's id
    and title for it in its metadata. The context reads those two keys in the
    database and never the column, whose heart rate samples it does not
    return."""
    assert client_a.put("/api/me/strength-app", json={"strengthApp": "hevy"}).status_code == 200
    started = NOW - timedelta(hours=1)
    body = {
        "id": str(uuid.uuid4()),
        "activityType": "traditionalStrength",
        "startDate": iso(started),
        "endDate": iso(started + timedelta(minutes=50)),
        "source": "com.hevyapp.hevy",
        "metadata": {
            "HEVY_CLIENT_ID_WORKOUT_METADATA_KEY": "0A1B2C3D-0000-4000-8000-000000000002",
            "HKWorkoutBrandName": "Upper body",
        },
        **samples(110.0),
    }
    assert client_a.post("/api/workouts", json=body).status_code == 201

    statements.clear()
    r = client_a.get(f"/api/workouts/{body['id']}/context")
    assert r.status_code == 200, r.text
    assert r.json()["strength_app_workout"]["title"] == "Upper body"

    (query,) = reading_samples(statements)
    assert query.count("workout.data #>>") == 2
    assert "workout.data AS" not in query


def test_another_athletes_workout_is_still_not_found(client_a, client_b):
    run = upload(client_a, NOW - timedelta(hours=2))["id"]
    for suffix in ("", "/splits", "/heartrate", "/context"):
        assert client_b.get(f"/api/workouts/{run}{suffix}").status_code == 404
