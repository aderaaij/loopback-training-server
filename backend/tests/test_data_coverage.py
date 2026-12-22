"""GET /api/me/data-coverage: what arrives for an athlete, and until when.

What is pinned here:
  - every kind is always in the answer, with nulls and a zero when nothing of
    it ever arrived;
  - days are the athlete's own, for workouts and for where the 30 days end;
  - a workout's samples are never read;
  - a new column of the daily health row cannot be left out by accident.
"""

import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event

from app import local_day
from app.data_coverage import HEALTH_KINDS
from app.main import app
from app.models import DailyHealthMetrics, DailyNutrition, Workout

PATH = "/api/me/data-coverage"
TODAY = date(2026, 12, 10)


@pytest.fixture(autouse=True)
def noon(monkeypatch):
    monkeypatch.setattr(local_day, "now", lambda: datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc))


def ago(days: int) -> date:
    return TODAY - timedelta(days=days)


def add(session_factory, *rows) -> None:
    with session_factory() as db:
        db.add_all(rows)
        db.commit()


def run(user_id, start: datetime, zone: str | None = None) -> Workout:
    return Workout(
        id=uuid.uuid4(), user_id=user_id, activity_type="running", start_date=start, end_date=start,
        time_zone=zone, data={"heartRate": [{"value": 150}]},
    )


def kinds(client) -> dict[str, dict]:
    r = client.get(PATH)
    assert r.status_code == 200, r.text
    return {k.pop("kind"): k for k in r.json()["kinds"]}


def test_every_column_of_the_daily_health_row_is_a_kind_or_not_one_on_purpose():
    not_a_kind = {"id", "user_id", "date", "created_at", "updated_at", "sleep_stages"}  # stages come with sleep
    columns = {c.name for c in DailyHealthMetrics.__table__.columns}
    assert columns - not_a_kind == set(HEALTH_KINDS.values()), "add it to HEALTH_KINDS (app/data_coverage.py)"


def test_an_account_without_data_has_every_kind_and_no_days(client_a):
    answer = client_a.get(PATH).json()
    assert answer["today"] == "2026-12-10"
    assert answer["windowDays"] == 30
    assert [k["kind"] for k in answer["kinds"]] == ["workouts", *HEALTH_KINDS, "nutrition"]
    assert all(k["firstDay"] is None and k["lastDay"] is None and k["recentDays"] == 0 for k in answer["kinds"])


def test_each_kind_has_its_own_days(client_a, client_b, user_a, user_b, session_factory):
    add(
        session_factory,
        # Sleep stopped 40 days ago, steps did not.
        DailyHealthMetrics(user_id=user_a[0], date=ago(100), sleep_duration=25000, steps=4000),
        DailyHealthMetrics(user_id=user_a[0], date=ago(40), sleep_duration=25000, steps=4000),
        DailyHealthMetrics(user_id=user_a[0], date=ago(2), steps=4000),
        DailyHealthMetrics(user_id=user_a[0], date=ago(0), steps=0),
        # A day on which water was all there was, and one with nothing left in it.
        DailyNutrition(user_id=user_a[0], date=ago(3), water_ml=500),
        DailyNutrition(user_id=user_a[0], date=ago(1)),
        DailyHealthMetrics(user_id=user_b[0], date=ago(1), weight=70),
    )
    got = kinds(client_a)
    assert got["sleep"] == {"firstDay": str(ago(100)), "lastDay": str(ago(40)), "recentDays": 0}
    assert got["steps"] == {"firstDay": str(ago(100)), "lastDay": str(ago(0)), "recentDays": 2}
    assert got["nutrition"] == {"firstDay": str(ago(3)), "lastDay": str(ago(3)), "recentDays": 1}
    assert got["weight"]["lastDay"] is None
    assert kinds(client_b)["weight"]["recentDays"] == 1


def test_the_window_is_thirty_days_with_today_in_it(client_a, user_a, session_factory):
    add(session_factory, *(DailyHealthMetrics(user_id=user_a[0], date=ago(n), weight=70) for n in range(35)))
    assert kinds(client_a)["weight"]["recentDays"] == 30


def test_a_workout_counts_on_the_day_it_was_where_it_was_recorded(client_a, user_a, session_factory):
    late = datetime(2026, 12, 8, 23, 30, tzinfo=timezone.utc)
    add(
        session_factory,
        run(user_a[0], late, "Asia/Tokyo"),  # the 9th there
        run(user_a[0], late - timedelta(days=60)),  # no zone: the athlete's
        # Two on one day are one day.
        run(user_a[0], datetime(2026, 12, 9, 1, 0, tzinfo=timezone.utc), "Asia/Tokyo"),
    )
    assert kinds(client_a)["workouts"] == {"firstDay": "2026-10-09", "lastDay": "2026-12-09", "recentDays": 1}
    client_a.put("/api/me/timezone", json={"timezone": "Asia/Tokyo"})
    assert kinds(client_a)["workouts"]["firstDay"] == "2026-10-10"


def test_today_is_the_athletes(client_a, user_a, session_factory, monkeypatch):
    monkeypatch.setattr(local_day, "now", lambda: datetime(2026, 12, 10, 20, 0, tzinfo=timezone.utc))
    client_a.put("/api/me/timezone", json={"timezone": "Australia/Sydney"})
    add(session_factory, DailyHealthMetrics(user_id=user_a[0], date=date(2026, 12, 11), steps=900))
    assert client_a.get(PATH).json()["today"] == "2026-12-11"
    assert kinds(client_a)["steps"]["recentDays"] == 1


def test_it_does_not_read_the_samples(engine, client_a, user_a, session_factory):
    add(session_factory, run(user_a[0], datetime(2026, 12, 9, 7, 0, tzinfo=timezone.utc)))
    seen = []

    def note(conn, cursor, statement, parameters, context, executemany):
        seen.append(statement)

    event.listen(engine, "before_cursor_execute", note)
    try:
        assert kinds(client_a)["workouts"]["recentDays"] == 1
    finally:
        event.remove(engine, "before_cursor_execute", note)
    assert [s for s in seen if "FROM workout" in s]
    assert [s for s in seen if "workout.data" in s] == []


def test_a_trailing_slash_works_and_a_coach_token_does_not(client_a):
    assert client_a.get(f"{PATH}/").status_code == 200
    made = client_a.post("/api/auth/tokens", json={"name": "Coach", "scope": "coach"}).json()
    coach = TestClient(app)
    coach.headers["Authorization"] = f"Bearer {made['token']}"
    assert coach.get(PATH).status_code == 403
