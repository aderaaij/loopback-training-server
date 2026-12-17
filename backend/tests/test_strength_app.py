"""The app an athlete logs strength training in: one per user, set by the
phone or the dashboard, told to the coach in the plan context, and the way a
strength workout from that app is found in it.

Values in the shape Hevy writes them, made up.
"""

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, text
from test_migrations import alembic_config

STRENGTH_APP = "/api/me/strength-app"
CONTEXT = "/api/plan-notes/context"

HEVY_SOURCE = "com.hevyapp.hevy"
HEVY_ID = "0A1B2C3D-0000-4000-8000-000000000001"
HEVY_TITLE = "Lower body"
HEVY_METADATA = {"HEVY_CLIENT_ID_WORKOUT_METADATA_KEY": HEVY_ID, "HKWorkoutBrandName": HEVY_TITLE}

# A Tuesday, at a time that is the same day in UTC and in Lisbon.
DAY = datetime(2026, 7, 21, 17, 30, tzinfo=timezone.utc)


def upload(client, start=DAY, *, activity="traditionalStrength", source=HEVY_SOURCE, metadata=None, minutes=55):
    body = {
        "id": str(uuid.uuid4()),
        "activityType": activity,
        "startDate": start.isoformat(),
        "endDate": (start + timedelta(minutes=minutes)).isoformat(),
        "duration": minutes * 60,
        "totalEnergyBurned": 310,
        "source": source,
        "heartRate": [{"timestamp": start.isoformat(), "value": 112.0}],
    }
    if metadata is not None:
        body["metadata"] = metadata
    r = client.post("/api/workouts", json=body)
    assert r.status_code == 201, r.text
    return body["id"]


def context_of(client, workout_id) -> dict:
    r = client.get(f"/api/workouts/{workout_id}/context")
    assert r.status_code == 200, r.text
    return r.json()


def strength_plan(client, name="Gym block") -> str:
    r = client.post("/api/plans", json={"name": name, "activityType": "strength", "startDate": "2026-07-01"})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def add_session(client, plan_id, day="2026-07-21", title="Lower", routine="routine-a"):
    body = {"date": day, "title": title}
    if routine is not None:
        body["routineId"] = routine
    r = client.post(f"/api/plans/{plan_id}/schedule/sessions", json=body)
    assert r.status_code in (200, 201), r.text


# ── the setting ──


def test_unset_until_chosen(client_a):
    assert client_a.get(STRENGTH_APP).json() == {"strengthApp": None, "updatedAt": None}


def test_put_then_get(client_a):
    r = client_a.put(STRENGTH_APP, json={"strengthApp": "hevy"})
    assert r.status_code == 200
    assert r.json()["strengthApp"] == "hevy"
    assert r.json()["updatedAt"] is not None
    assert client_a.get(STRENGTH_APP).json() == r.json()


def test_none_is_a_choice_of_its_own(client_a):
    """null with a stamp is "none of these apps"; null without one is "never chosen"."""
    r = client_a.put(STRENGTH_APP, json={"strengthApp": None})
    assert r.status_code == 200
    assert r.json()["strengthApp"] is None
    assert r.json()["updatedAt"] is not None

    assert client_a.put(STRENGTH_APP, json={"strengthApp": "hevy"}).json()["strengthApp"] == "hevy"
    assert client_a.put(STRENGTH_APP, json={"strengthApp": None}).json()["strengthApp"] is None


def test_resending_the_same_choice_does_not_move_updated_at(client_a):
    first = client_a.put(STRENGTH_APP, json={"strengthApp": "hevy"}).json()
    again = client_a.put(STRENGTH_APP, json={"strengthApp": "hevy"}).json()
    assert again["updatedAt"] == first["updatedAt"]

    changed = client_a.put(STRENGTH_APP, json={"strengthApp": None}).json()
    assert changed["updatedAt"] > first["updatedAt"]


def test_an_app_the_server_does_not_list_is_rejected(client_a):
    for body in ({"strengthApp": "strong"}, {"strengthApp": "Hevy"}, {"strengthApp": ""}, {}):
        assert client_a.put(STRENGTH_APP, json=body).status_code == 422, body
    assert client_a.get(STRENGTH_APP).json() == {"strengthApp": None, "updatedAt": None}


def test_a_trailing_slash_still_works(client_a):
    """Same reason as data consent: the SPA catch-all turns a slashed PUT
    into a 405 that reads like "not implemented"."""
    assert client_a.put(f"{STRENGTH_APP}/", json={"strengthApp": "hevy"}).status_code == 200
    assert client_a.get(f"{STRENGTH_APP}/").json()["strengthApp"] == "hevy"


def test_it_is_per_user(client_a, client_b):
    client_a.put(STRENGTH_APP, json={"strengthApp": "hevy"})
    assert client_b.get(STRENGTH_APP).json()["strengthApp"] is None


def test_needs_a_token():
    from fastapi.testclient import TestClient

    from app.main import app

    assert TestClient(app).get(STRENGTH_APP).status_code in (401, 403)


def test_the_coach_reads_it_in_the_plan_context_and_cannot_set_it(client_a):
    from test_token_scope import _bearer, _mint

    coach = _bearer(_mint(client_a, scope="coach")["token"])
    assert coach.get(STRENGTH_APP).status_code == 403
    assert coach.put(STRENGTH_APP, json={"strengthApp": "hevy"}).status_code == 403

    client_a.put(STRENGTH_APP, json={"strengthApp": "hevy"})
    assert coach.get(CONTEXT).json()["strength_app"] == "hevy"


# ── what the coach is told ──


def test_plan_context_tells_the_coach(client_a):
    ctx = client_a.get(CONTEXT).json()
    assert ctx["strength_app"] is None
    assert ctx["strength_hint"] == ""

    client_a.put(STRENGTH_APP, json={"strengthApp": "hevy"})
    ctx = client_a.get(CONTEXT).json()
    assert ctx["strength_app"] == "hevy"
    hint = ctx["strength_hint"]
    for needed in (
        "logs strength in Hevy",
        "not hold the exercises, sets, reps or weights",
        "Hevy connector",
        "strength_app_workout",
        "start and end are the same in Hevy",
        "tell the athlete once",
        "never make up sets or weights",
        "Routine ids",
    ):
        assert needed in hint, needed

    client_a.put(STRENGTH_APP, json={"strengthApp": None})
    ctx = client_a.get(CONTEXT).json()
    assert (ctx["strength_app"], ctx["strength_hint"]) == (None, "")


def test_every_listed_app_has_what_the_coach_needs():
    from app.strength_apps import STRENGTH_APPS

    assert "hevy" in STRENGTH_APPS
    for key, app in STRENGTH_APPS.items():
        assert app.key == key
        assert app.name and app.source_prefix and app.workout_id_key and app.title_key
        assert app.name in app.hint
        assert "strength_app_workout" in app.hint


# ── a workout from the app ──


def test_a_workout_from_the_chosen_app_says_how_the_app_knows_it(client_a):
    client_a.put(STRENGTH_APP, json={"strengthApp": "hevy"})
    workout = upload(client_a, metadata={**HEVY_METADATA, "HKTimeZone": "Europe/Lisbon"})

    assert context_of(client_a, workout)["strength_app_workout"] == {
        "app": "hevy",
        "workout_id": HEVY_ID,
        "title": HEVY_TITLE,
    }


def test_only_when_the_athlete_chose_that_app(client_a):
    workout = upload(client_a, metadata=HEVY_METADATA)
    assert context_of(client_a, workout)["strength_app_workout"] is None

    client_a.put(STRENGTH_APP, json={"strengthApp": None})
    assert context_of(client_a, workout)["strength_app_workout"] is None

    client_a.put(STRENGTH_APP, json={"strengthApp": "hevy"})
    assert context_of(client_a, workout)["strength_app_workout"]["workout_id"] == HEVY_ID


def test_not_for_a_workout_another_app_wrote(client_a):
    client_a.put(STRENGTH_APP, json={"strengthApp": "hevy"})
    run = upload(client_a, activity="running", source=f"com.apple.health.{uuid.uuid4()}", metadata=HEVY_METADATA)
    lifting = upload(client_a, source="com.example.lifting", metadata=HEVY_METADATA)
    lookalike = upload(client_a, source="com.example.hevyapp", metadata=HEVY_METADATA)
    nameless = upload(client_a, source=None, metadata=HEVY_METADATA)

    for workout in (run, lifting, lookalike, nameless):
        assert context_of(client_a, workout)["strength_app_workout"] is None


def test_what_the_upload_did_not_carry_is_null(client_a):
    client_a.put(STRENGTH_APP, json={"strengthApp": "hevy"})
    bare = upload(client_a)
    titled = upload(client_a, metadata={"HKWorkoutBrandName": HEVY_TITLE})
    empty = upload(client_a, metadata={"HEVY_CLIENT_ID_WORKOUT_METADATA_KEY": ""})

    assert context_of(client_a, bare)["strength_app_workout"] == {"app": "hevy", "workout_id": None, "title": None}
    assert context_of(client_a, titled)["strength_app_workout"] == {
        "app": "hevy",
        "workout_id": None,
        "title": HEVY_TITLE,
    }
    assert context_of(client_a, empty)["strength_app_workout"]["workout_id"] is None


def test_another_athletes_choice_says_nothing_about_this_one(client_a, client_b):
    client_b.put(STRENGTH_APP, json={"strengthApp": "hevy"})
    workout = upload(client_a, metadata=HEVY_METADATA)
    assert context_of(client_a, workout)["strength_app_workout"] is None


# ── the planned sessions it counts for ──


def test_a_strength_workout_counts_for_the_session_on_its_day(client_a):
    """With no app chosen: what a workout counts for does not depend on it."""
    plan = strength_plan(client_a)
    add_session(client_a, plan)
    workout = upload(client_a, metadata=HEVY_METADATA)

    ctx = context_of(client_a, workout)
    assert ctx["strength_sessions"] == [
        {"plan_id": plan, "plan_name": "Gym block", "date": "2026-07-21", "title": "Lower", "routine_id": "routine-a"}
    ]
    # Nothing about it comes through the queue.
    assert (ctx["plan_workout_id"], ctx["queue_item"], ctx["plan"]) == (None, None, None)

    # The calendar says the same.
    calendar = client_a.get("/api/schedule/calendar", params={"from": "2026-07-21", "to": "2026-07-21"}).json()
    (entry,) = [e for e in calendar["entries"] if e["kind"] == "strength"]
    assert entry["workoutId"] == workout


def test_a_weekly_session_counts_too(client_a):
    plan = strength_plan(client_a)
    r = client_a.put(
        f"/api/plans/{plan}/schedule",
        json={"startDate": "2026-07-20", "weeks": 2, "days": {"tue": {"title": "Upper"}}},
    )
    assert r.status_code == 200, r.text
    workout = upload(client_a, DAY + timedelta(days=7))

    assert context_of(client_a, workout)["strength_sessions"] == [
        {"plan_id": plan, "plan_name": "Gym block", "date": "2026-07-28", "title": "Upper", "routine_id": None}
    ]


def test_the_first_strength_workout_of_the_day_is_the_one_that_counts(client_a):
    plan = strength_plan(client_a)
    add_session(client_a, plan)
    first = upload(client_a, DAY - timedelta(hours=8))
    second = upload(client_a, DAY)

    assert [s["title"] for s in context_of(client_a, first)["strength_sessions"]] == ["Lower"]
    assert context_of(client_a, second)["strength_sessions"] == []


def test_a_run_or_another_day_counts_for_none(client_a):
    plan = strength_plan(client_a)
    add_session(client_a, plan)
    run = upload(client_a, DAY - timedelta(hours=9), activity="running", source=f"com.apple.health.{uuid.uuid4()}")
    next_day = upload(client_a, DAY + timedelta(days=1))

    assert context_of(client_a, run)["strength_sessions"] == []
    assert context_of(client_a, next_day)["strength_sessions"] == []


def test_the_day_is_the_athletes(client_a):
    """A workout that names no zone of its own is on the athlete's day, as
    on the calendar: 22:00 in New York is the next day in UTC."""
    assert client_a.put("/api/me/timezone", json={"timezone": "America/New_York"}).status_code == 200
    plan = strength_plan(client_a)
    add_session(client_a, plan)
    workout = upload(client_a, datetime(2026, 7, 22, 2, 0, tzinfo=timezone.utc))

    assert [s["date"] for s in context_of(client_a, workout)["strength_sessions"]] == ["2026-07-21"]


def test_sessions_on_two_plans_both_count(client_a):
    gym = strength_plan(client_a)
    add_session(client_a, gym)
    other = strength_plan(client_a, name="Mobility")
    add_session(client_a, other, title="Hips", routine=None)
    workout = upload(client_a)

    sessions = context_of(client_a, workout)["strength_sessions"]
    assert sorted((s["plan_name"], s["title"]) for s in sessions) == [("Gym block", "Lower"), ("Mobility", "Hips")]


def test_another_athletes_sessions_do_not_count(client_a, client_b):
    plan = strength_plan(client_b)
    add_session(client_b, plan)
    workout = upload(client_a)
    assert context_of(client_a, workout)["strength_sessions"] == []


# ── the migration ──

_DB_NAME = "training_api_strength_app_migration_test"
_BEFORE = "6eba151246fe"
_ADDED = "d8e2f4a6c1b3"


@pytest.fixture()
def database_before_the_setting():
    """A database of its own, migrated up to the revision before this one."""
    from alembic import command

    from app.config import get_settings

    settings = get_settings()
    base = settings.db_uri.rsplit("/", 1)[0]
    maintenance = create_engine(base + "/postgres", isolation_level="AUTOCOMMIT")
    with maintenance.connect() as c:
        c.execute(text(f"DROP DATABASE IF EXISTS {_DB_NAME} WITH (FORCE)"))
        c.execute(text(f"CREATE DATABASE {_DB_NAME}"))
    uri = f"{base}/{_DB_NAME}"

    def migrate(direction: str, revision: str) -> None:
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(settings, "database_url", uri)
            getattr(command, direction)(alembic_config(), revision)

    migrate("upgrade", _BEFORE)
    engine = create_engine(uri)
    yield engine, migrate
    engine.dispose()
    with maintenance.connect() as c:
        c.execute(text(f"DROP DATABASE IF EXISTS {_DB_NAME} WITH (FORCE)"))
    maintenance.dispose()


def test_the_migration_sets_hevy_for_an_account_that_has_a_hevy_workout(database_before_the_setting):
    """What the coach was told before (Hevy, for everyone) keeps being told
    to the athletes it was true for, and to no one else."""
    engine, migrate = database_before_the_setting
    accounts = {name: uuid.uuid4() for name in ("lifter", "runner", "lookalike", "empty")}
    workouts = [
        ("lifter", "traditionalStrength", HEVY_SOURCE),
        ("lifter", "running", "com.apple.health.11111111-0000-4000-8000-000000000000"),
        ("runner", "running", "com.apple.health.22222222-0000-4000-8000-000000000000"),
        ("runner", "traditionalStrength", None),
        ("lookalike", "traditionalStrength", "com.example.hevyapp"),
    ]
    with engine.begin() as c:
        for name, user_id in accounts.items():
            c.execute(text("INSERT INTO users (id, username) VALUES (:id, :name)"), {"id": user_id, "name": name})
        for name, activity, source in workouts:
            c.execute(
                text(
                    "INSERT INTO workout (id, user_id, activity_type, start_date, end_date, source, data) "
                    "VALUES (:id, :user_id, :activity, :start, :end, :source, '{}')"
                ),
                {
                    "id": uuid.uuid4(),
                    "user_id": accounts[name],
                    "activity": activity,
                    "start": DAY,
                    "end": DAY + timedelta(minutes=50),
                    "source": source,
                },
            )

    migrate("upgrade", _ADDED)
    with engine.connect() as c:
        rows = {
            name: (app, stamped)
            for name, app, stamped in c.execute(
                text("SELECT username, strength_app, strength_app_updated_at IS NOT NULL FROM users")
            )
        }
    assert rows == {
        "lifter": ("hevy", True),
        "runner": (None, False),
        "lookalike": (None, False),
        "empty": (None, False),
        # The admin the migrations seed.
        "admin": (None, False),
    }

    migrate("downgrade", _BEFORE)
    with engine.connect() as c:
        columns = c.execute(
            text("SELECT column_name FROM information_schema.columns WHERE table_name = 'users'")
        ).scalars().all()
    assert "strength_app" not in columns and "strength_app_updated_at" not in columns
