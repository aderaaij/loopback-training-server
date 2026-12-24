"""Workouts from Garmin Connect (app/garmin_client.py, app/garmin_sync.py,
app/routes/garmin.py), against a stand-in for Garmin's side."""

import base64
import json
import logging
import uuid
from datetime import date, datetime, timedelta, timezone

import httpx
import pytest
from sqlalchemy import select, update
from test_workout_import import from_phone, run_fit, workouts, zipped

from app import garmin_client, garmin_sync
from app.garmin_client import TOKEN_PATH, Garmin
from app.garmin_sync import AT_ONCE, kind_of, sync_due
from app.models.garmin import GarminActivity, GarminLink
from app.models.user import User
from app.models.workout import Workout

KEY = "gk-secret-0123456789"
NOW = datetime.now(timezone.utc).replace(microsecond=0)
YESTERDAY = (NOW - timedelta(days=1)).replace(hour=12, minute=0, second=0)


def jwt(ends: datetime, n: int = 0) -> str:
    body = base64.urlsafe_b64encode(json.dumps({"exp": ends.timestamp(), "n": n}).encode()).decode().rstrip("=")
    return f"head.{body}.sig"


class FakeGarmin:
    def __init__(self) -> None:
        self.activities: list[dict] = []
        self.files: dict[int, bytes | int] = {}
        self.asked: list[str] = []
        self.days_asked: list[tuple[str, str]] = []
        self.refuse_key = False
        self.fail: httpx.Response | None = None
        self.tokens = 0
        self.token_life = timedelta(hours=24)
        self.good: str | None = None

    def add(self, activity_id: int, start: datetime, file: bytes | int | None = None, **more) -> None:
        self.activities.append(
            {
                "activityId": activity_id,
                "startTimeGMT": start.strftime("%Y-%m-%d %H:%M:%S"),
                "startTimeLocal": start.strftime("%Y-%m-%d %H:%M:%S"),
                "activityType": {"typeKey": "running"},
                "duration": 1500.0,
                "distance": 4500.0,
                **more,
            }
        )
        if file is not None:
            self.files[activity_id] = file

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        self.asked.append(path)
        assert request.url.host == "personal.connectapi.garmin.com"
        if path == TOKEN_PATH:
            assert request.method == "POST" and request.headers["authorization"].startswith("ApiKey ")
            if self.refuse_key:
                return httpx.Response(401)
            self.tokens += 1
            self.good = jwt(datetime.now(timezone.utc) + self.token_life, self.tokens)
            return httpx.Response(200, text=self.good)
        assert request.method == "GET"
        if request.headers["authorization"] != f"Bearer {self.good}":
            return httpx.Response(401)
        if self.fail is not None:
            return self.fail
        if path.endswith("/search/activities"):
            q = request.url.params
            listed = sorted(
                (a for a in self.activities if a["startTimeLocal"][:10] >= q["startDate"]),
                key=lambda a: a["startTimeLocal"],
            )
            start = int(q["start"])
            return httpx.Response(200, json=listed[start : start + int(q["limit"])])
        if path == "/usersummary-service/v2/dailysummaries":
            q = request.url.params
            self.days_asked.append((q["startDate"], q["endDate"]))
            row = {
                "calendarDate": q["endDate"],
                "includesWellnessData": True,
                "movement": {"steps": {"value": 9000}},
                "heartRate": {"restingValue": 48, "minValue": 44},
            }
            return httpx.Response(200, json={"data": [row]})
        if "/files/activity/" not in path:
            return httpx.Response(200)
        found = self.files.get(int(path.rsplit("/", 1)[1]), 404)
        return httpx.Response(found) if isinstance(found, int) else httpx.Response(200, content=found)

    def connect(self, *args) -> Garmin:
        return Garmin(*args, transport=httpx.MockTransport(self))

    def downloads(self) -> int:
        return sum("/files/activity/" in p for p in self.asked)


METRICS = "/api/health/metrics?start_date=2000-01-01"


@pytest.fixture()
def garmin(monkeypatch):
    fake = FakeGarmin()
    monkeypatch.setattr("app.routes.garmin.Garmin", fake.connect)
    monkeypatch.setattr(garmin_sync, "_BETWEEN_FILES_S", 0)
    return fake


@pytest.fixture()
def sync(garmin, session_factory):
    def run(again: bool = False) -> int:
        if again:
            with session_factory() as db:
                db.execute(update(GarminLink).values(next_sync_at=datetime.now(timezone.utc)))
                db.commit()
        return sync_due(session_factory, garmin.connect)

    return run


def connect(client, **more):
    return client.put("/api/me/garmin", json={"apiKey": KEY, **more})


def link(session_factory) -> GarminLink:
    with session_factory() as db:
        return db.scalars(select(GarminLink)).one()


def test_a_run_on_the_watch_becomes_a_workout(client_a, garmin, sync):
    garmin.add(11, YESTERDAY, zipped(**{"11_ACTIVITY.fit": run_fit(start=YESTERDAY)}))
    assert connect(client_a).json() == {
        "connected": True, "health": False, "syncing": True, "problem": None, "lastSyncedAt": None, "workoutsAdded": 0,
    }
    assert sync() == 1
    (run,) = workouts(client_a)
    assert (run["activity_type"], run["source"], run["total_distance"]) == ("running", "loopback.import.garmin", 4500)
    assert len(client_a.get(f"/api/workouts/{run['id']}").json()["data"]["splits"]) == 5
    state = client_a.get("/api/me/garmin").json()
    assert (state["syncing"], state["workoutsAdded"], state["problem"]) == (False, 1, None)
    assert state["lastSyncedAt"]


def test_an_activity_is_fetched_once_and_stays_deleted(client_a, garmin, sync):
    garmin.add(11, YESTERDAY, run_fit(start=YESTERDAY))
    connect(client_a)
    sync()
    client_a.delete(f"/api/workouts/{workouts(client_a)[0]['id']}")
    assert sync() == 0, "not its turn yet"
    assert sync(again=True) == 1
    assert workouts(client_a) == [] and garmin.downloads() == 1


def test_the_same_run_from_the_phone_is_one_workout(client_a, garmin, sync):
    from_phone(client_a, start=YESTERDAY)
    garmin.add(11, YESTERDAY, run_fit(start=YESTERDAY))
    connect(client_a)
    sync()
    (run,) = workouts(client_a)
    assert not run["source"].startswith("loopback.import.")


def test_the_same_file_by_hand_and_by_sync_is_one_workout(client_a, garmin, sync):
    file = run_fit(start=YESTERDAY)
    garmin.add(11, YESTERDAY, zipped(**{"a.fit": file}))
    connect(client_a)
    sync()
    answer = client_a.post("/api/workouts/import", content=file, headers={"content-type": "application/octet-stream"})
    assert answer.json()["workouts"][0]["outcome"] == "already_there"


@pytest.mark.parametrize("file", [404, b"not a recording", None])
def test_an_activity_without_a_recording_comes_from_the_summary(client_a, garmin, sync, file):
    garmin.add(
        11, YESTERDAY, file, activityType={"typeKey": "strength_training"},
        duration=2400.0, elapsedDuration=3000.0, distance=0.0, calories=210.0,
    )
    connect(client_a)
    sync()
    (gym,) = workouts(client_a)
    assert (gym["activity_type"], gym["duration"], gym["total_distance"]) == ("traditionalStrength", 2400, None)
    assert gym["total_energy_burned"] == 210
    assert datetime.fromisoformat(gym["end_date"]) - datetime.fromisoformat(gym["start_date"]) == timedelta(seconds=3000)


def test_an_activity_that_makes_no_sense_does_not_stop_the_others(client_a, garmin, sync, session_factory):
    garmin.add(1, YESTERDAY - timedelta(hours=5), duration=None)
    garmin.activities.append({"activityId": "x", "startTimeLocal": "9999"})
    garmin.add(2, YESTERDAY, run_fit(start=YESTERDAY))
    connect(client_a)
    sync()
    assert len(workouts(client_a)) == 1
    with session_factory() as db:
        assert dict(db.execute(select(GarminActivity.activity_id, GarminActivity.outcome)).all()) == {1: "failed", 2: "added"}


def test_a_long_history_comes_in_parts_oldest_first(client_a, garmin, sync, session_factory):
    many = AT_ONCE + 40
    for n in range(many):
        garmin.add(n + 1, YESTERDAY - timedelta(days=many - n))
    connect(client_a, days=None)
    sync()
    assert len(workouts(client_a)) == AT_ONCE
    assert client_a.get("/api/me/garmin").json()["syncing"] is True
    for _ in range(4):
        sync(again=True)
    assert client_a.get("/api/me/garmin").json()["workoutsAdded"] == many
    assert client_a.get("/api/me/garmin").json()["syncing"] is False
    assert garmin.downloads() == many
    assert link(session_factory).read_from == (datetime.now(timezone.utc).date() - garmin_sync.OVERLAP)


def test_only_as_far_back_as_asked(client_a, garmin, sync):
    garmin.add(1, YESTERDAY - timedelta(days=60))
    garmin.add(2, YESTERDAY)
    connect(client_a, days=30)
    sync()
    assert len(workouts(client_a)) == 1


# ── the planned session ──


def planned(client, day: datetime, activity="running") -> str:
    body = {
        "activityType": activity, "title": "Easy", "scheduledDate": day.isoformat(),
        "workoutData": {"displayName": "Easy", "activityType": activity, "blocks": []},
    }
    answer = client.post("/api/queue", json=body)
    assert answer.status_code == 201, answer.text
    return answer.json()["id"]


def queue(client) -> dict[str, str]:
    return {item["id"]: item["status"] for item in client.get("/api/queue").json()}


def test_the_run_completes_the_session_of_that_day(client_a, garmin, sync):
    session = planned(client_a, YESTERDAY.replace(hour=1))
    other = planned(client_a, YESTERDAY + timedelta(days=3))
    ride = planned(client_a, YESTERDAY, "cycling")
    garmin.add(11, YESTERDAY, run_fit(start=YESTERDAY))
    connect(client_a)
    sync()
    (run,) = workouts(client_a)
    assert run["plan_workout_id"] == session
    assert queue(client_a) == {session: "completed", other: "pending", ride: "pending"}


def test_two_sessions_that_day_are_a_guess_nobody_makes(client_a, garmin, sync):
    planned(client_a, YESTERDAY.replace(hour=1))
    planned(client_a, YESTERDAY.replace(hour=20))
    garmin.add(11, YESTERDAY, run_fit(start=YESTERDAY))
    connect(client_a)
    sync()
    assert workouts(client_a)[0]["plan_workout_id"] is None
    assert set(queue(client_a).values()) == {"pending"}


def test_the_phones_version_keeps_the_session(client_a, garmin, sync):
    session = planned(client_a, YESTERDAY)
    garmin.add(11, YESTERDAY, run_fit(start=YESTERDAY))
    connect(client_a)
    sync()
    sent = from_phone(client_a, start=YESTERDAY)
    from_phone(client_a, start=YESTERDAY, workout_id=sent)
    (run,) = workouts(client_a)
    assert (run["id"], run["plan_workout_id"]) == (sent, session)


# ── when it goes wrong ──


def test_a_refused_key_is_not_kept(client_a, garmin):
    garmin.refuse_key = True
    answer = connect(client_a)
    assert answer.status_code == 400 and "does not accept" in answer.json()["detail"]
    assert client_a.get("/api/me/garmin").json()["connected"] is False


@pytest.mark.parametrize("key", ["", "short", "with a space in it", "é" * 20, "x" * 5000, "line\nbreak-0123456"])
def test_what_cannot_be_a_key_never_leaves_the_server(client_a, garmin, key):
    answer = client_a.put("/api/me/garmin", json={"apiKey": key})
    assert answer.status_code == 400 and garmin.asked == []
    assert not key or key not in answer.text


def test_a_key_that_runs_out_stops_the_sync_until_there_is_another(client_a, garmin, sync, session_factory):
    connect(client_a)
    garmin.refuse_key, garmin.good = True, "none"
    sync()
    assert client_a.get("/api/me/garmin").json()["problem"] == "key_refused"
    asked = len(garmin.asked)
    client_a.post("/api/me/garmin/sync")
    assert sync() == 0 and len(garmin.asked) == asked
    garmin.refuse_key = False
    garmin.add(11, YESTERDAY, run_fit(start=YESTERDAY))
    assert connect(client_a).json()["problem"] is None
    sync()
    assert len(workouts(client_a)) == 1


def test_a_busy_garmin_is_left_alone_for_as_long_as_it_asks(client_a, garmin, sync, session_factory):
    connect(client_a)
    garmin.fail = httpx.Response(429, headers={"Retry-After": "7200"})
    sync()
    row = link(session_factory)
    assert (row.problem, row.failures) == ("busy", 1)
    assert row.next_sync_at > datetime.now(timezone.utc) + timedelta(minutes=110)
    garmin.fail = None
    sync(again=True)
    row = link(session_factory)
    assert (row.problem, row.failures) == (None, 0)


def test_pauses_grow(client_a, garmin, sync, session_factory):
    connect(client_a)
    garmin.fail = httpx.Response(503)
    waits = []
    for _ in range(7):
        sync(again=True)
        waits.append(round((link(session_factory).next_sync_at - datetime.now(timezone.utc)).total_seconds() / 60))
    assert waits == [5, 15, 60, 180, 360, 360, 360]


def test_a_token_is_used_until_it_ends(client_a, garmin, sync):
    connect(client_a)
    sync()
    sync(again=True)
    assert garmin.tokens == 1
    garmin.good = "revoked"
    sync(again=True)
    assert garmin.tokens == 2
    assert client_a.get("/api/me/garmin").json()["problem"] is None


def test_a_token_about_to_end_is_renewed_first(client_a, garmin, sync):
    garmin.token_life = timedelta(minutes=30)
    connect(client_a)
    sync()
    assert garmin.tokens >= 2


def test_an_answer_without_end_is_cut_off(monkeypatch):
    monkeypatch.setattr(garmin_client, "MAX_ANSWER", 1000)
    fake = FakeGarmin()
    fake.files[5] = b"x" * 5000
    with fake.connect(KEY) as garmin, pytest.raises(garmin_client.GarminError):
        garmin.file(5)


def test_a_redirect_is_not_followed():
    def elsewhere(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "personal.connectapi.garmin.com"
        return httpx.Response(302, headers={"Location": "http://169.254.169.254/"})

    with Garmin(KEY, transport=httpx.MockTransport(elsewhere)) as garmin, pytest.raises(garmin_client.GarminError):
        garmin.sign_in()


# ── health data ──


def test_health_data_comes_only_when_asked_for(client_a, garmin, sync):
    connect(client_a)
    sync()
    assert garmin.days_asked == [] and client_a.get(METRICS).json() == []


def test_health_data_comes_newest_first_and_then_the_past(client_a, garmin, sync, session_factory):
    connect(client_a)
    assert client_a.patch("/api/me/garmin", json={"health": True}).json()["health"] is True
    sync()
    today = datetime.now(timezone.utc).date()
    assert garmin.days_asked[0] == (str(today - timedelta(days=7)), str(today))
    assert client_a.get("/api/me/garmin").json()["syncing"] is True
    for _ in range(8):
        sync(again=True)
    assert client_a.get("/api/me/garmin").json()["syncing"] is False
    assert min(first for first, _ in garmin.days_asked) == str(today - timedelta(days=365))
    newest = client_a.get(METRICS).json()[0]
    assert (newest["date"], newest["steps"], newest["resting_heart_rate"]) == (str(today), 9000, 48)
    # Every day once, and none left out.
    asked = [
        date.fromisoformat(first) + timedelta(days=n)
        for first, last in garmin.days_asked
        for n in range((date.fromisoformat(last) - date.fromisoformat(first)).days + 1)
    ]
    assert len(asked) == len(set(asked)) == 366


def test_health_data_has_a_slower_turn(client_a, garmin, sync, session_factory):
    connect(client_a)
    client_a.patch("/api/me/garmin", json={"health": True})
    for _ in range(9):
        sync(again=True)
    asked = len(garmin.days_asked)
    sync(again=True)
    assert len(garmin.days_asked) == asked
    with session_factory() as db:
        db.execute(update(GarminLink).values(health_synced_at=datetime.now(timezone.utc) - timedelta(days=20)))
        db.commit()
    sync(again=True)
    today = datetime.now(timezone.utc).date()
    # The days the server was off are read as well.
    assert garmin.days_asked[asked:] == [(str(today - timedelta(days=27)), str(today))]


def test_check_now_reads_health_data_too(client_a, garmin, sync, session_factory):
    connect(client_a)
    client_a.patch("/api/me/garmin", json={"health": True})
    for _ in range(9):
        sync(again=True)
    asked = len(garmin.days_asked)
    client_a.post("/api/me/garmin/sync")
    sync()
    assert len(garmin.days_asked) == asked, "read a moment ago"
    with session_factory() as db:
        db.execute(update(GarminLink).values(health_synced_at=datetime.now(timezone.utc) - timedelta(minutes=5)))
        db.commit()
    client_a.post("/api/me/garmin/sync")
    sync()
    assert len(garmin.days_asked) == asked + 1


def test_switching_health_off_keeps_what_is_in(client_a, garmin, sync):
    connect(client_a)
    client_a.patch("/api/me/garmin", json={"health": True})
    sync()
    asked = len(garmin.days_asked)
    client_a.patch("/api/me/garmin", json={"health": False})
    sync(again=True)
    assert len(garmin.days_asked) == asked and client_a.get(METRICS).json()


def test_health_needs_a_connection(client_a):
    assert client_a.patch("/api/me/garmin", json={"health": True}).status_code == 409


# ── whose it is ──


def test_the_key_is_shown_nowhere(client_a, garmin, sync, session_factory, caplog):
    caplog.set_level(logging.DEBUG)
    garmin.add(11, YESTERDAY, run_fit(start=YESTERDAY))
    texts = [connect(client_a).text]
    token = garmin.good
    sync()
    garmin.refuse_key, garmin.good = True, "none"
    sync(again=True)
    texts += [client_a.get("/api/me/garmin").text, client_a.get("/api/auth/me").text, caplog.text]
    texts.append(client_a.get("/api/me/export").content.decode("latin-1"))
    assert not [t for t in texts if KEY in t or token in t]
    assert KEY not in repr(link(session_factory))


def test_athletes_are_kept_apart(client_a, client_b, garmin, sync):
    garmin.add(11, YESTERDAY, run_fit(start=YESTERDAY))
    connect(client_a)
    sync()
    assert workouts(client_b) == [] and client_b.get("/api/me/garmin").json()["connected"] is False
    assert client_b.post("/api/me/garmin/sync").status_code == 409


def test_disconnecting_forgets_the_key_and_keeps_the_workouts(client_a, garmin, sync, session_factory):
    garmin.add(11, YESTERDAY, run_fit(start=YESTERDAY))
    connect(client_a)
    sync()
    assert client_a.delete("/api/me/garmin").status_code == 204
    assert client_a.delete("/api/me/garmin").status_code == 204
    with session_factory() as db:
        assert db.scalars(select(GarminLink)).all() == []
    assert len(workouts(client_a)) == 1
    connect(client_a)
    sync()
    assert len(workouts(client_a)) == 1 and garmin.downloads() == 1


def test_a_closed_account_is_not_synced(client_a, user_a, garmin, sync, session_factory):
    connect(client_a)
    with session_factory() as db:
        db.execute(update(User).where(User.id == user_a[0]).values(is_active=False))
        db.commit()
    assert sync(again=True) == 0


def test_a_key_taken_away_halfway_stops_the_storing(client_a, garmin, session_factory):
    garmin.add(1, YESTERDAY - timedelta(hours=4))
    garmin.add(2, YESTERDAY)
    connect(client_a)

    def answer(request: httpx.Request) -> httpx.Response:
        if "/files/activity/" in request.url.path:
            client_a.delete("/api/me/garmin")
        return garmin(request)

    sync_due(session_factory, lambda *args: Garmin(*args, transport=httpx.MockTransport(answer)))
    assert workouts(client_a) == []


@pytest.mark.parametrize(
    ("key", "kind"),
    [
        ("trail_running", "running"), ("treadmill_running", "running"), ("virtual_run", "running"),
        ("road_biking", "cycling"), ("indoor_cycling", "cycling"), ("virtual_ride", "cycling"),
        ("lap_swimming", "swimming"), ("open_water_swimming", "swimming"), ("indoor_rowing", "rowing"),
        ("table_tennis", "tableTennis"), ("hiking", "hiking"), ("casual_walking", "walking"),
        ("something_new", "other"), (None, "other"),
    ],
)
def test_garmins_kinds(key, kind):
    assert kind_of({"activityType": {"typeKey": key}}) == kind
    assert kind_of({"activityType": None}) == "other"


def test_the_stored_workout_is_the_athletes(client_a, user_a, garmin, sync, session_factory):
    garmin.add(11, YESTERDAY)
    connect(client_a)
    sync()
    with session_factory() as db:
        assert db.scalars(select(Workout.user_id)).all() == [uuid.UUID(str(user_a[0]))]
