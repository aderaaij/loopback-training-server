"""Connecting the phone app with a QR code (app/pairing.py).

The properties that matter here:
  - a code is traded for a token exactly once, and only while it is fresh;
  - what it is traded for is an ordinary full token of the athlete who made
    the code, named after the phone;
  - the dashboard can tell what became of its own code and nobody else's;
  - a code does not outlive the things that are meant to shut an intruder
    out: a new code, a password change or reset, a deactivated account.
"""

import json
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update

from app import pairing
from app.main import app
from app.models.api_token import ApiToken
from app.models.auth_event import AuthEvent
from app.models.pairing import PairingCode
from app.security import hash_token

REDEEM = "/api/auth/pairing/redeem"
GONE = "This code has expired or was already used"


def _bearer(token: str) -> TestClient:
    c = TestClient(app)
    c.headers["Authorization"] = f"Bearer {token}"
    return c


def _new_code(client) -> dict:
    r = client.post("/api/auth/pairing")
    assert r.status_code == 201, r.text
    return r.json()


def _redeem(code: str, **body):
    # No token: the phone has none yet.
    return TestClient(app).post(REDEEM, json={"code": code, **body})


def _events(session_factory, event: str) -> list[AuthEvent]:
    with session_factory() as db:
        return list(db.scalars(select(AuthEvent).where(AuthEvent.event == event)).all())


# ── making a code ──


def test_a_code_is_made_for_the_signed_in_athlete(client_a, user_a, session_factory):
    before = datetime.now(timezone.utc)
    body = _new_code(client_a)
    assert set(body) == {"id", "code", "expiresAt", "expiresIn"}
    assert body["expiresIn"] == 300
    assert len(body["code"]) >= 40  # 32 random bytes, nothing to guess
    expires = datetime.fromisoformat(body["expiresAt"])
    assert timedelta(minutes=4) < expires - before <= pairing.CODE_TTL + timedelta(seconds=5)

    with session_factory() as db:
        row = db.get(PairingCode, uuid.UUID(body["id"]))
        assert row.user_id == user_a[0]
        # Only the hash is kept.
        assert row.code_hash == hash_token(body["code"])
        assert body["code"] not in (row.code_hash, row.device_name)


def test_making_a_code_needs_a_token():
    r = TestClient(app).post("/api/auth/pairing")
    assert r.status_code in (401, 403)


def test_an_admin_cannot_make_one(client_admin):
    r = client_admin.post("/api/auth/pairing")
    assert r.status_code == 403
    assert "admin account has no training data" in r.json()["detail"]


def test_a_coach_token_cannot_make_one(client_a):
    minted = client_a.post("/api/auth/tokens", json={"name": "Coach · Claude", "scope": "coach"}).json()
    r = _bearer(minted["token"]).post("/api/auth/pairing")
    # An assistant that could make a code could trade it for a full token.
    assert r.status_code == 403
    assert "coach only" in r.json()["detail"]


# ── trading it in ──


def test_redeeming_signs_the_phone_in(client_a, user_a, session_factory):
    code = _new_code(client_a)["code"]
    r = _redeem(code, deviceName="  Arden's iPhone  ")
    assert r.status_code == 200, r.text
    body = r.json()
    # The shape of a login's answer, so the app handles both the same way.
    assert set(body) == {"token", "tokenId", "user"}
    assert body["user"]["username"] == "alice"
    assert body["user"]["id"] == str(user_a[0])

    # The token works, as alice, for what only a full token may do.
    me = _bearer(body["token"]).get("/api/auth/me")
    assert me.status_code == 200
    mine = next(t for t in me.json()["tokens"] if t["id"] == body["tokenId"])
    assert mine["name"] == "Arden's iPhone"
    assert mine["scope"] == "full"
    assert mine["expiresAt"] is None

    events = _events(session_factory, "login_success")
    assert len(events) == 1
    assert events[0].username == "alice"
    assert events[0].detail == {"device": "Arden's iPhone", "method": "pairing"}


def test_a_code_works_once(client_a, session_factory):
    code = _new_code(client_a)["code"]
    assert _redeem(code).status_code == 200
    again = _redeem(code)
    assert again.status_code == 401
    assert again.json()["detail"] == GONE
    with session_factory() as db:
        # One phone, one token (next to the fixture's own).
        assert len(db.scalars(select(ApiToken)).all()) == 2
    assert len(_events(session_factory, "pairing_failed")) == 1


def test_a_code_runs_out(client_a, session_factory):
    made = _new_code(client_a)
    with session_factory() as db:
        db.execute(
            update(PairingCode)
            .where(PairingCode.id == uuid.UUID(made["id"]))
            .values(expires_at=datetime.now(timezone.utc) - timedelta(seconds=1))
        )
        db.commit()
    r = _redeem(made["code"])
    assert r.status_code == 401
    assert r.json()["detail"] == GONE
    assert client_a.get(f"/api/auth/pairing/{made['id']}").json()["status"] == "expired"


def test_a_made_up_code_is_refused_and_recorded(session_factory):
    r = _redeem("not-a-code")
    assert r.status_code == 401
    assert r.json()["detail"] == GONE
    events = _events(session_factory, "pairing_failed")
    assert len(events) == 1
    assert events[0].username is None


def _post_raw(body: dict):
    # Sent as written, so text that is not valid Unicode arrives as such.
    return TestClient(app).post(REDEEM, content=json.dumps(body), headers={"Content-Type": "application/json"})


def test_a_request_without_a_code_is_a_422():
    assert _post_raw({}).status_code == 422


@pytest.mark.parametrize(
    "code",
    [
        "",
        "x" * 201,
        # Not the alphabet codes are made from.
        "has a space",
        "nul\x00inside",
        # Cannot be encoded at all, which used to end in a 500.
        "half-a-pair-\ud800",
    ],
)
def test_what_is_not_shaped_like_a_code_is_refused_like_a_wrong_one(code):
    r = _post_raw({"code": code})
    assert r.status_code == 401
    assert r.json()["detail"] == GONE


@pytest.mark.parametrize("name", ["nul\x00inside", "half-a-pair-\ud800", "two\nlines"])
def test_a_name_the_database_would_refuse_is_cleaned_not_a_500(client_a, name):
    code = _new_code(client_a)["code"]
    r = _post_raw({"code": code, "deviceName": name})
    assert r.status_code == 200, r.text
    tokens = _bearer(r.json()["token"]).get("/api/auth/me").json()["tokens"]
    stored = next(t for t in tokens if t["id"] == r.json()["tokenId"])["name"]
    assert stored in ("nulinside", "half-a-pair-", "twolines")


def test_such_a_name_with_a_made_up_code_is_a_401_not_a_500():
    assert _post_raw({"code": "made-up", "deviceName": "nul\x00"}).status_code == 401


def test_repeated_failures_from_one_address_are_one_line_in_the_feed(session_factory):
    for i in range(5):
        assert _redeem(f"guess-{i}").status_code == 401
    assert len(_events(session_factory, "pairing_failed")) == 1


def test_a_phone_without_a_name_gets_one(client_a):
    code = _new_code(client_a)["code"]
    body = _redeem(code).json()
    tokens = _bearer(body["token"]).get("/api/auth/me").json()["tokens"]
    assert next(t for t in tokens if t["id"] == body["tokenId"])["name"] == pairing.DEFAULT_DEVICE_NAME


def test_a_long_name_is_cut(client_a):
    code = _new_code(client_a)["code"]
    body = _redeem(code, deviceName="n" * 300).json()
    tokens = _bearer(body["token"]).get("/api/auth/me").json()["tokens"]
    assert len(next(t for t in tokens if t["id"] == body["tokenId"])["name"]) == 100


def test_redeeming_is_rate_limited(session_factory):
    codes = [_redeem(f"guess-{i}").status_code for i in range(11)]
    assert codes[:10] == [401] * 10
    assert codes[10] == 429
    # The feed says which limit it was.
    tripped = _events(session_factory, "login_rate_limited")
    assert [e.detail for e in tripped] == [{"path": REDEEM}]


# ── what the dashboard is told ──


def test_the_dashboard_sees_the_phone_connect(client_a):
    made = _new_code(client_a)
    waiting = client_a.get(f"/api/auth/pairing/{made['id']}")
    assert waiting.status_code == 200
    assert waiting.json() == {"status": "waiting", "deviceName": None, "expiresAt": made["expiresAt"]}

    _redeem(made["code"], deviceName="iPhone")
    done = client_a.get(f"/api/auth/pairing/{made['id']}").json()
    assert done["status"] == "connected"
    assert done["deviceName"] == "iPhone"


def test_nobody_else_can_ask_about_a_code(client_a, client_b):
    made = _new_code(client_a)
    assert client_b.get(f"/api/auth/pairing/{made['id']}").status_code == 404
    assert client_a.get(f"/api/auth/pairing/{uuid.uuid4()}").status_code == 404


def test_one_athletes_code_signs_nobody_else_in(client_a, client_b):
    code_b = _new_code(client_b)["code"]
    _new_code(client_a)
    body = _redeem(code_b).json()
    assert body["user"]["username"] == "bob"


# ── what makes a waiting code worthless ──


def test_a_new_code_replaces_the_one_before(client_a, session_factory):
    first = _new_code(client_a)
    second = _new_code(client_a)
    assert _redeem(first["code"]).status_code == 401
    assert _redeem(second["code"]).status_code == 200
    # The panel that was showing the first one is told it is gone.
    assert client_a.get(f"/api/auth/pairing/{first['id']}").status_code == 404
    with session_factory() as db:
        assert len(db.scalars(select(PairingCode)).all()) == 1


def test_making_a_code_clears_out_everyones_expired_ones(client_a, client_b, session_factory):
    stale = _new_code(client_b)
    with session_factory() as db:
        db.execute(
            update(PairingCode)
            .where(PairingCode.id == uuid.UUID(stale["id"]))
            .values(expires_at=datetime.now(timezone.utc) - timedelta(minutes=1))
        )
        db.commit()
    _new_code(client_a)
    with session_factory() as db:
        assert db.get(PairingCode, uuid.UUID(stale["id"])) is None


def test_a_password_change_drops_the_waiting_code(client_a):
    code = _new_code(client_a)["code"]
    r = client_a.post("/api/auth/password", json={"currentPassword": "pw", "newPassword": "a-new-password"})
    assert r.status_code == 200, r.text
    assert _redeem(code).status_code == 401


def test_a_password_reset_drops_the_waiting_code(client_a, client_admin, user_a):
    code = _new_code(client_a)["code"]
    r = client_admin.post(f"/api/admin/users/{user_a[0]}/password", json={"password": "a-new-password"})
    assert r.status_code == 204, r.text
    assert _redeem(code).status_code == 401


def test_deactivating_the_account_drops_the_waiting_code(client_a, client_admin, user_a):
    code = _new_code(client_a)["code"]
    assert client_admin.patch(f"/api/admin/users/{user_a[0]}", json={"isActive": False}).status_code == 200
    assert _redeem(code).status_code == 401
    # And it does not come back with the account.
    assert client_admin.patch(f"/api/admin/users/{user_a[0]}", json={"isActive": True}).status_code == 200
    assert _redeem(code).status_code == 401


def test_a_code_of_an_inactive_account_is_refused_and_stays_unused(client_a, user_a, session_factory):
    """The account going inactive some other way than the admin screen."""
    from app.models.user import User

    made = _new_code(client_a)
    with session_factory() as db:
        db.execute(update(User).where(User.id == user_a[0]).values(is_active=False))
        db.commit()
    assert _redeem(made["code"], deviceName="iPhone").status_code == 401
    with session_factory() as db:
        row = db.get(PairingCode, uuid.UUID(made["id"]))
        # Refused without a trace: not marked used, no name, no token.
        assert row.redeemed_at is None and row.device_name is None
        assert len(db.scalars(select(ApiToken)).all()) == 1
