"""A read-only account: everything can be read, nothing can be changed.

The properties that matter here:
  - every route that takes a token refuses such an account for every method
    that is not GET, checked by walking every route the app has, so a route
    added later is covered without anyone thinking of it;
  - reading works as for any other account, and so does signing in;
  - the refusal is a 403, never a 401, which the dashboard and the app both
    read as "signed out";
  - the people sharing the account do not see each other's sessions;
  - an admin switches it on and off, and cannot lock an admin.
"""

import re
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from test_token_scope import _routes_taking_a_token

from app.main import app
from app.models.auth_event import AuthEvent
from app.models.user import User
from app.read_only import REFUSED


def _bearer(token: str) -> TestClient:
    c = TestClient(app)
    c.headers["Authorization"] = f"Bearer {token}"
    return c


def _set_read_only(client_admin, user_id, value: bool = True):
    return client_admin.patch(f"/api/admin/users/{user_id}", json={"readOnly": value})


@pytest.fixture()
def locked_a(client_admin, client_a, user_a) -> TestClient:
    """alice's client, after an admin made her account read-only."""
    r = _set_read_only(client_admin, user_a[0])
    assert r.status_code == 200, r.text
    assert r.json()["readOnly"] is True
    return client_a


# ── what is refused ──


def test_every_route_refuses_a_change_from_a_read_only_account(locked_a):
    routes = _routes_taking_a_token()
    writes = [(m, t) for m, t in routes if m != "GET"]
    # The walk found the API, not a handful of routes.
    assert len(writes) > 50

    let_through = []
    for method, template in writes:
        r = locked_a.request(method, re.sub(r"\{[^}]+\}", str(uuid.uuid4()), template))
        if r.status_code != 403 or r.json().get("detail") != REFUSED:
            let_through.append((method, template, r.status_code))
    assert let_through == []


def test_a_refused_change_changed_nothing(locked_a, session_factory, user_a):
    assert locked_a.post("/api/shoes", json={"name": "Trail pair"}).status_code == 403
    assert locked_a.get("/api/shoes").json() == []
    # Its password is the one thing that must not move: everyone has it.
    r = locked_a.post("/api/auth/password", json={"currentPassword": "pw", "newPassword": "something-else"})
    assert r.status_code == 403
    assert TestClient(app).post("/api/auth/login", json={"username": "alice", "password": "pw"}).status_code == 200


def test_the_refusal_is_not_a_401(locked_a):
    """A 401 signs the dashboard and the app out; this account is signed in."""
    r = locked_a.delete(f"/api/auth/tokens/{uuid.uuid4()}")
    assert r.status_code == 403
    assert r.json() == {"detail": REFUSED}


def test_a_coach_token_of_the_account_is_refused_the_same_way(client_a, client_admin, user_a):
    # Made while the account could still make tokens.
    coach = _bearer(client_a.post("/api/auth/tokens", json={"name": "Coach", "scope": "coach"}).json()["token"])
    assert _set_read_only(client_admin, user_a[0]).status_code == 200
    # A route the coach may call: the account's lock still holds.
    r = coach.post("/api/shoes", json={"name": "Trail pair"})
    assert r.status_code == 403 and r.json()["detail"] == REFUSED
    assert coach.get("/api/shoes").status_code == 200


# ── what still works ──


def test_reading_works(locked_a):
    for path in ("/api/workouts", "/api/plans", "/api/shoes", "/api/health/metrics", "/api/schedule/calendar"):
        assert locked_a.get(path).status_code in (200, 422), path
    assert locked_a.get("/api/workouts").status_code == 200


def test_signing_in_works_and_says_the_account_is_read_only(locked_a):
    r = TestClient(app).post("/api/auth/login", json={"username": "alice", "password": "pw", "deviceName": "Visitor"})
    assert r.status_code == 200, r.text
    assert r.json()["user"]["readOnly"] is True
    assert _bearer(r.json()["token"]).get("/api/workouts").status_code == 200


def test_an_ordinary_account_is_not_read_only(client_a):
    assert client_a.get("/api/auth/me").json()["user"]["readOnly"] is False
    assert client_a.post("/api/shoes", json={"name": "Trail pair"}).status_code == 201


def test_visitors_see_their_own_session_only(locked_a):
    def sign_in(device: str) -> dict:
        return TestClient(app).post(
            "/api/auth/login", json={"username": "alice", "password": "pw", "deviceName": device}
        ).json()

    first, second = sign_in("First visitor"), sign_in("Second visitor")
    tokens = _bearer(first["token"]).get("/api/auth/me").json()["tokens"]
    assert [t["id"] for t in tokens] == [first["tokenId"]]
    tokens = _bearer(second["token"]).get("/api/auth/me").json()["tokens"]
    assert [t["name"] for t in tokens] == ["Second visitor"]


def test_an_ordinary_account_still_sees_all_its_tokens(client_a):
    TestClient(app).post("/api/auth/login", json={"username": "alice", "password": "pw", "deviceName": "Phone"})
    assert len(client_a.get("/api/auth/me").json()["tokens"]) == 2


# ── the admin's switch ──


def test_switching_it_off_lets_changes_through_again(locked_a, client_admin, user_a):
    assert locked_a.post("/api/shoes", json={"name": "Trail pair"}).status_code == 403
    r = _set_read_only(client_admin, user_a[0], False)
    assert r.status_code == 200 and r.json()["readOnly"] is False
    assert locked_a.post("/api/shoes", json={"name": "Trail pair"}).status_code == 201


def test_the_switch_is_in_the_user_list_and_the_audit_trail(locked_a, client_admin, user_a, session_factory):
    rows = {u["username"]: u for u in client_admin.get("/api/admin/users").json()}
    assert rows["alice"]["readOnly"] is True
    assert rows["root"]["readOnly"] is False
    _set_read_only(client_admin, user_a[0], False)
    # Asking for the state it is already in is not an event.
    _set_read_only(client_admin, user_a[0], False)
    with session_factory() as db:
        events = db.scalars(
            select(AuthEvent.event).where(AuthEvent.user_id == user_a[0]).order_by(AuthEvent.created_at)
        ).all()
    assert events == ["user_read_only_on", "user_read_only_off"]


def test_an_account_can_be_created_read_only(client_admin):
    r = client_admin.post(
        "/api/admin/users", json={"username": "viewer", "password": "hunter2secret", "readOnly": True}
    )
    assert r.status_code == 201, r.text
    assert r.json()["readOnly"] is True


def test_an_admin_cannot_be_read_only(client_admin, admin_user, session_factory):
    r = _set_read_only(client_admin, admin_user[0])
    assert r.status_code == 400
    assert "admin" in r.json()["detail"].lower()
    r = client_admin.post(
        "/api/admin/users",
        json={"username": "boss", "password": "hunter2secret", "role": "admin", "readOnly": True},
    )
    assert r.status_code == 400
    with session_factory() as db:
        assert db.scalars(select(User.username).where(User.read_only)).all() == []


def test_only_an_admin_can_switch_it(client_a, user_a, user_b):
    assert client_a.patch(f"/api/admin/users/{user_b[0]}", json={"readOnly": True}).status_code == 403
    assert client_a.patch(f"/api/admin/users/{user_a[0]}", json={"readOnly": False}).status_code == 403
