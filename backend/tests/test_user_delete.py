"""Deleting an account (DELETE /api/admin/users/{id}).

What is pinned here:
  - only an admin, never their own account, and only an account that was
    deactivated first;
  - the account's rows go with it and nobody else's do;
  - the audit trail keeps what happened, by name;
  - the username is free again, for a new account or an invitation;
  - no link between tables can refuse the delete (the route leans on the
    database's cascades, so a new table without one would break it);
  - a restart does not bring a deleted admin back.
"""

import argparse
import uuid
from datetime import date, datetime, timezone

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app import cli
from app.config import get_settings
from app.database import Base
from app.main import app
from app.models.api_token import ApiToken
from app.models.auth_event import AuthEvent
from app.models.plan import Plan
from app.models.plan_note import PlanNote
from app.models.queue import WorkoutQueue
from app.models.shoe import Shoe
from app.models.user import User
from app.models.workout import Workout

_DATA = (Workout, Plan, PlanNote, WorkoutQueue, Shoe, ApiToken)


def _deactivate(client_admin: TestClient, user_id) -> None:
    assert client_admin.patch(f"/api/admin/users/{user_id}", json={"isActive": False}).status_code == 200


def _delete(client: TestClient, user_id):
    return client.delete(f"/api/admin/users/{user_id}")


def _login(username: str, password: str):
    return TestClient(app).post("/api/auth/login", json={"username": username, "password": password})


def _give_data(session_factory, user_id: uuid.UUID) -> None:
    """A row in several tables, linked to each other the ways the real ones are."""
    start = datetime(2026, 11, 1, 7, 0, tzinfo=timezone.utc)
    with session_factory() as db:
        shoe = Shoe(user_id=user_id, name="Daily pair")
        plan = Plan(user_id=user_id, name="Base", activity_type="running", start_date=date(2026, 11, 1))
        db.add_all([shoe, plan])
        db.flush()
        db.add_all(
            [
                Workout(
                    id=uuid.uuid4(), user_id=user_id, activity_type="running",
                    start_date=start, end_date=start, shoe_id=shoe.id, data={},
                ),
                WorkoutQueue(user_id=user_id, activity_type="running", title="Easy run", plan_id=plan.id),
                PlanNote(user_id=user_id, plan_id=plan.id, kind="decision", summary="Keep Mondays easy"),
            ]
        )
        db.commit()


def _rows(session_factory, user_id: uuid.UUID) -> dict[str, int]:
    with session_factory() as db:
        return {
            model.__tablename__: db.scalar(select(func.count()).select_from(model).where(model.user_id == user_id))
            for model in _DATA
        }


# ── who may, and when ──


def test_only_an_admin_can_delete(client_a, user_b):
    assert _delete(client_a, user_b[0]).status_code == 403
    assert _delete(TestClient(app), user_b[0]).status_code in (401, 403)


def test_an_active_account_is_refused(client_admin, user_a, session_factory):
    res = _delete(client_admin, user_a[0])
    assert res.status_code == 409
    assert "deactivate" in res.json()["detail"].lower()
    with session_factory() as db:
        assert db.get(User, user_a[0]) is not None


def test_an_admin_cannot_delete_their_own_account(client_admin, admin_user, session_factory):
    res = _delete(client_admin, admin_user[0])
    assert res.status_code == 400
    assert "own account" in res.json()["detail"]
    with session_factory() as db:
        assert db.get(User, admin_user[0]) is not None


def test_an_unknown_account_is_404(client_admin):
    assert _delete(client_admin, uuid.uuid4()).status_code == 404


# ── what goes and what stays ──


def test_the_account_goes_with_its_data_and_nobody_elses(client_admin, user_a, user_b, session_factory):
    _give_data(session_factory, user_a[0])
    _give_data(session_factory, user_b[0])
    assert all(n == 1 for n in _rows(session_factory, user_a[0]).values())

    _deactivate(client_admin, user_a[0])
    assert _delete(client_admin, user_a[0]).status_code == 204

    assert _rows(session_factory, user_a[0]) == {model.__tablename__: 0 for model in _DATA}
    assert all(n == 1 for n in _rows(session_factory, user_b[0]).values())
    usernames = {u["username"] for u in client_admin.get("/api/admin/users").json()}
    assert usernames == {"root", "bob"}
    assert _login("alice", "pw").status_code == 401
    # Gone means gone: a second delete finds nothing.
    assert _delete(client_admin, user_a[0]).status_code == 404


def test_the_audit_trail_keeps_the_name(client_admin, user_a, session_factory):
    _give_data(session_factory, user_a[0])
    _deactivate(client_admin, user_a[0])
    assert _delete(client_admin, user_a[0]).status_code == 204

    events = client_admin.get("/api/admin/events").json()
    deleted = next(e for e in events if e["event"] == "user_deleted")
    assert deleted["username"] == "alice"
    assert deleted["actorUsername"] == "root"
    assert deleted["detail"] == {"role": "user", "workouts": 1}
    # What was written about the account before is still there, by name.
    deactivated = next(e for e in events if e["event"] == "user_deactivated")
    assert deactivated["username"] == "alice"
    with session_factory() as db:
        assert db.scalar(select(func.count()).select_from(AuthEvent).where(AuthEvent.user_id == user_a[0])) == 0


def test_the_list_says_how_many_workouts_an_account_holds(client_admin, user_a, user_b, session_factory):
    _give_data(session_factory, user_a[0])
    rows = {u["username"]: u for u in client_admin.get("/api/admin/users").json()}
    assert rows["alice"]["workoutCount"] == 1
    assert rows["bob"]["workoutCount"] == 0
    assert rows["alice"]["lastWorkoutSyncAt"] is not None
    assert rows["bob"]["lastWorkoutSyncAt"] is None


# ── the name is free again ──


def test_the_username_can_be_used_again(client_admin, user_a):
    _deactivate(client_admin, user_a[0])
    taken = client_admin.post("/api/admin/users", json={"username": "alice", "password": "hunter2secret"})
    assert taken.status_code == 409  # deactivated is not gone

    assert _delete(client_admin, user_a[0]).status_code == 204
    made = client_admin.post("/api/admin/users", json={"username": "alice", "password": "hunter2secret"})
    assert made.status_code == 201
    assert made.json()["id"] != str(user_a[0])
    assert _login("alice", "hunter2secret").status_code == 200
    assert _login("alice", "pw").status_code == 401  # the old account's password


def test_an_invitation_can_take_the_freed_username(client_admin, user_a):
    _deactivate(client_admin, user_a[0])
    assert _delete(client_admin, user_a[0]).status_code == 204
    code = client_admin.post("/api/admin/invites", json={}).json()["code"]
    res = TestClient(app).post(
        "/api/auth/invite/accept", json={"code": code, "username": "alice", "password": "hunter2secret"}
    )
    assert res.status_code == 200
    assert res.json()["user"]["username"] == "alice"


# ── other admins ──


def test_a_deleted_admin_takes_their_invitations_along(client_admin, session_factory):
    made = client_admin.post(
        "/api/admin/users", json={"username": "second", "password": "hunter2secret", "role": "admin"}
    ).json()
    second = TestClient(app)
    second.headers["Authorization"] = f"Bearer {_login('second', 'hunter2secret').json()['token']}"
    code = second.post("/api/admin/invites", json={}).json()["code"]

    _deactivate(client_admin, made["id"])
    assert _delete(client_admin, made["id"]).status_code == 204
    assert client_admin.get("/api/admin/invites").json() == []
    assert TestClient(app).post("/api/auth/invite/check", json={"code": code}).status_code == 404
    # First-run setup stays shut: the admin who did the deleting is still there.
    assert TestClient(app).get("/api/auth/setup").json() == {"required": False}


def test_a_restart_does_not_bring_a_deleted_admin_back(client_admin, session_factory, monkeypatch, capsys):
    """BOOTSTRAP_ADMIN_PASSWORD usually stays in .env for good, and bootstrap
    runs on every start."""
    monkeypatch.setattr(cli, "SessionLocal", session_factory)
    monkeypatch.setattr(get_settings(), "bootstrap_admin_username", "firstadmin")
    monkeypatch.setattr(get_settings(), "bootstrap_admin_password", "from-the-env-file")

    cli.cmd_bootstrap(argparse.Namespace())
    assert "nothing to do" in capsys.readouterr().out
    with session_factory() as db:
        assert db.scalar(select(User).where(User.username == "firstadmin")) is None

    # Without the password in .env, it does not ask for a setup that is done.
    monkeypatch.setattr(get_settings(), "bootstrap_admin_password", None)
    cli.cmd_bootstrap(argparse.Namespace())
    assert "no password yet" not in capsys.readouterr().out


def test_bootstrap_still_makes_the_first_admin(session_factory, monkeypatch, capsys):
    monkeypatch.setattr(cli, "SessionLocal", session_factory)
    monkeypatch.setattr(get_settings(), "bootstrap_admin_username", "firstadmin")
    monkeypatch.setattr(get_settings(), "bootstrap_admin_password", "from-the-env-file")
    cli.cmd_bootstrap(argparse.Namespace())
    assert "created admin" in capsys.readouterr().out
    assert _login("firstadmin", "from-the-env-file").status_code == 200

    # And with nobody set up and no password given, it still says what to do.
    with session_factory() as db:
        db.query(User).delete()
        db.commit()
    monkeypatch.setattr(get_settings(), "bootstrap_admin_password", None)
    cli.cmd_bootstrap(argparse.Namespace())
    assert "no password yet" in capsys.readouterr().out


# ── the schema ──


def test_no_link_between_tables_can_refuse_a_delete():
    """The route deletes one row from `users` and leaves the rest to the
    database. That holds only while every foreign key says what happens to
    its row when the one it points at goes."""
    undecided = [
        f"{table.name}.{fk.parent.name} -> {fk.column.table.name}"
        for table in Base.metadata.sorted_tables
        for fk in table.foreign_keys
        if (fk.ondelete or "").upper() not in ("CASCADE", "SET NULL")
    ]
    assert undecided == []


def test_every_table_with_a_user_id_points_at_users():
    """A `user_id` column without a foreign key would be left behind by a
    delete, as rows that belong to nobody and can never be reached."""
    loose = [
        table.name
        for table in Base.metadata.sorted_tables
        if "user_id" in table.c and not any(fk.column.table.name == "users" for fk in table.c.user_id.foreign_keys)
    ]
    assert loose == []
