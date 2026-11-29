"""Inviting someone with a link instead of making their account (app/invites.py).

The properties that matter here:
  - only an admin makes an invitation, and what comes of one is an ordinary
    account of the athlete kind, never an admin;
  - the person who opens the link picks the username and the password, and
    is signed in by the same answer;
  - an invitation makes exactly one account, and only while it is fresh;
  - when the account cannot be made (the name is taken, the password is too
    short) the invitation is still good afterwards;
  - nothing a stranger can send to the two open routes ends in a 500, a 401,
    or their own text quoted back;
  - an invitation does not outlive the things that are meant to shut an
    intruder out of the admin's account.
"""

import json
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update

from app import invites
from app.main import app
from app.models.api_token import ApiToken
from app.models.auth_event import AuthEvent
from app.models.invite import Invite
from app.models.user import User
from app.security import hash_token

INVITES = "/api/admin/invites"
CHECK = "/api/auth/invite/check"
ACCEPT = "/api/auth/invite/accept"
GONE = "This invitation is no longer valid: it was used, withdrawn, or has expired."


def _bearer(token: str) -> TestClient:
    c = TestClient(app)
    c.headers["Authorization"] = f"Bearer {token}"
    return c


def _invite(client_admin, **body) -> dict:
    r = client_admin.post(INVITES, json=body)
    assert r.status_code == 201, r.text
    return r.json()


def _check(code: str):
    # No token: whoever opens the link has no account yet.
    return TestClient(app).post(CHECK, json={"code": code})


def _accept(code: str, username: str = "sam", password: str = "a-good-password", **body):
    return TestClient(app).post(ACCEPT, json={"code": code, "username": username, "password": password, **body})


def _post_raw(path: str, body: dict):
    # Sent as written, so text that is not valid Unicode arrives as such.
    return TestClient(app).post(path, content=json.dumps(body), headers={"Content-Type": "application/json"})


def _events(session_factory, event: str) -> list[AuthEvent]:
    with session_factory() as db:
        return list(db.scalars(select(AuthEvent).where(AuthEvent.event == event)).all())


def _usernames(session_factory) -> set[str]:
    with session_factory() as db:
        return set(db.scalars(select(User.username)).all())


def _expire(session_factory, invite_id: str) -> None:
    with session_factory() as db:
        db.execute(
            update(Invite)
            .where(Invite.id == uuid.UUID(invite_id))
            .values(expires_at=datetime.now(timezone.utc) - timedelta(seconds=1))
        )
        db.commit()


# ── making one ──


def test_an_admin_makes_an_invitation(client_admin, admin_user, session_factory):
    before = datetime.now(timezone.utc)
    body = _invite(client_admin, displayName="  Sam Rivera ")
    assert set(body) == {"id", "code", "displayName", "createdBy", "createdAt", "expiresAt"}
    assert body["displayName"] == "Sam Rivera"
    assert body["createdBy"] == "root"
    assert len(body["code"]) >= 40  # 32 random bytes, nothing to guess
    expires = datetime.fromisoformat(body["expiresAt"])
    assert timedelta(days=6, hours=23) < expires - before <= invites.INVITE_TTL + timedelta(seconds=5)

    with session_factory() as db:
        row = db.get(Invite, uuid.UUID(body["id"]))
        assert row.created_by == admin_user[0]
        # Only the hash is kept.
        assert row.code_hash == hash_token(body["code"])
        assert body["code"] not in (row.code_hash, row.display_name)

    events = _events(session_factory, "invite_created")
    assert len(events) == 1
    assert events[0].actor_user_id == admin_user[0]
    assert events[0].detail == {"for": "Sam Rivera"}
    # Nothing exists for the person yet.
    assert _usernames(session_factory) == {"root"}


def test_an_invitation_needs_no_name(client_admin, session_factory):
    body = _invite(client_admin)
    assert body["displayName"] is None
    assert _events(session_factory, "invite_created")[0].detail is None


def test_only_an_admin_makes_lists_and_withdraws_them(client_a, client_admin):
    made = _invite(client_admin)
    assert client_a.post(INVITES, json={}).status_code == 403
    assert client_a.get(INVITES).status_code == 403
    assert client_a.delete(f"{INVITES}/{made['id']}").status_code == 403
    anon = TestClient(app)
    assert anon.post(INVITES, json={}).status_code in (401, 403)
    assert anon.get(INVITES).status_code in (401, 403)
    # And the one made is still there.
    assert [i["id"] for i in client_admin.get(INVITES).json()] == [made["id"]]


def test_the_list_shows_what_is_waiting_and_never_a_code(client_admin):
    first = _invite(client_admin, displayName="Sam")
    second = _invite(client_admin)
    listed = client_admin.get(INVITES)
    assert listed.status_code == 200
    rows = listed.json()
    # Newest first.
    assert [r["id"] for r in rows] == [second["id"], first["id"]]
    assert all(set(r) == {"id", "displayName", "createdBy", "createdAt", "expiresAt"} for r in rows)
    assert first["code"] not in listed.text and second["code"] not in listed.text


def test_one_that_ran_out_is_not_listed_and_goes_with_the_next_one_made(client_admin, session_factory):
    stale = _invite(client_admin)
    _expire(session_factory, stale["id"])
    assert client_admin.get(INVITES).json() == []
    # Listing only reads: the row is still there.
    with session_factory() as db:
        assert db.get(Invite, uuid.UUID(stale["id"])) is not None
    _invite(client_admin)
    with session_factory() as db:
        assert db.get(Invite, uuid.UUID(stale["id"])) is None


def test_a_name_the_database_would_refuse_is_cleaned(client_admin):
    r = client_admin.post(
        INVITES, content=json.dumps({"displayName": "Sa\x00m\ud800\n" + "x" * 300}),
        headers={"Content-Type": "application/json"},
    )
    assert r.status_code == 201, r.text
    assert r.json()["displayName"] == "Sam" + "x" * 97


def test_withdrawing_one_makes_its_link_worthless(client_admin, admin_user, session_factory):
    made = _invite(client_admin, displayName="Sam")
    assert client_admin.delete(f"{INVITES}/{made['id']}").status_code == 204
    assert client_admin.get(INVITES).json() == []
    assert _check(made["code"]).status_code == 404
    assert _accept(made["code"]).status_code == 404
    assert _usernames(session_factory) == {"root"}
    events = _events(session_factory, "invite_withdrawn")
    assert len(events) == 1
    assert events[0].actor_user_id == admin_user[0]
    assert events[0].detail == {"for": "Sam"}
    # Gone is gone.
    assert client_admin.delete(f"{INVITES}/{made['id']}").status_code == 404
    assert client_admin.delete(f"{INVITES}/{uuid.uuid4()}").status_code == 404


# ── what the page behind the link is told ──


def test_checking_says_who_it_is_from_and_uses_nothing_up(client_admin):
    made = _invite(client_admin, displayName="Sam")
    for _ in range(2):
        r = _check(made["code"])
        assert r.status_code == 200, r.text
        assert r.json() == {"displayName": "Sam", "invitedBy": "root", "expiresAt": made["expiresAt"]}
    assert _accept(made["code"]).status_code == 200


def test_a_made_up_code_is_refused_and_recorded(session_factory):
    r = _check("not-a-code")
    assert r.status_code == 404
    assert r.json()["detail"] == GONE
    r = _accept("not-a-code")
    assert r.status_code == 404
    assert r.json()["detail"] == GONE
    events = _events(session_factory, "invite_failed")
    # One line for the address, however often it tries.
    assert len(events) == 1
    assert events[0].username is None
    assert _usernames(session_factory) == set()


def test_refused_invitations_and_refused_phone_codes_are_counted_apart(session_factory):
    assert TestClient(app).post("/api/auth/pairing/redeem", json={"code": "guess"}).status_code == 401
    assert _check("guess").status_code == 404
    assert len(_events(session_factory, "pairing_failed")) == 1
    assert len(_events(session_factory, "invite_failed")) == 1


@pytest.mark.parametrize("path", [CHECK, ACCEPT])
def test_a_request_without_a_code_is_a_422(path):
    assert _post_raw(path, {}).status_code == 422


@pytest.mark.parametrize("path", [CHECK, ACCEPT])
@pytest.mark.parametrize(
    "code",
    [
        "",
        "x" * 201,
        # Not the alphabet codes are made from.
        "has a space",
        "nul\x00inside",
        # Cannot be encoded at all.
        "half-a-pair-\ud800",
    ],
)
def test_what_is_not_shaped_like_a_code_is_refused_like_a_wrong_one(path, code):
    r = _post_raw(path, {"code": code, "username": "sam", "password": "a-good-password"})
    assert r.status_code == 404
    assert r.json()["detail"] == GONE


# ── accepting ──


def test_accepting_makes_the_account_and_signs_in(client_admin, admin_user, session_factory):
    made = _invite(client_admin, displayName="Sam Rivera")
    r = _accept(made["code"], username="  Sam  ", displayName="Sam R.")
    assert r.status_code == 200, r.text
    body = r.json()
    # The shape of a login's answer, so the dashboard stores it the same way.
    assert set(body) == {"token", "tokenId", "user"}
    assert body["user"]["username"] == "sam"
    assert body["user"]["displayName"] == "Sam R."
    assert body["user"]["role"] == "user"
    assert body["user"]["readOnly"] is False

    # The session works, as sam, for what only a full token may do.
    me = _bearer(body["token"]).get("/api/auth/me")
    assert me.status_code == 200
    assert [(t["name"], t["scope"], t["expiresAt"]) for t in me.json()["tokens"]] == [
        (invites.SESSION_NAME, "full", None)
    ]
    # An athlete like any other: the phone can be connected from here.
    assert _bearer(body["token"]).post("/api/auth/pairing").status_code == 201

    # And the password they chose is theirs to sign in with.
    login = TestClient(app).post("/api/auth/login", json={"username": "sam", "password": "a-good-password"})
    assert login.status_code == 200, login.text

    events = _events(session_factory, "user_created")
    assert len(events) == 1
    assert events[0].username == "sam"
    assert events[0].actor_user_id == admin_user[0]
    assert events[0].detail == {"role": "user", "method": "invite"}

    # Used up: nothing waiting, no row left.
    assert client_admin.get(INVITES).json() == []
    with session_factory() as db:
        assert db.scalars(select(Invite)).all() == []
        sam = db.scalar(select(User).where(User.username == "sam"))
        assert sam.is_active and sam.role == "user" and not sam.read_only


def test_the_admin_sees_the_new_account(client_admin):
    made = _invite(client_admin)
    assert _accept(made["code"]).status_code == 200
    names = {u["username"]: u for u in client_admin.get("/api/admin/users").json()}
    assert names["sam"]["role"] == "user" and names["sam"]["isActive"] and names["sam"]["tokenCount"] == 1


def test_an_invitation_works_once(client_admin, session_factory):
    made = _invite(client_admin)
    assert _accept(made["code"], username="sam").status_code == 200
    again = _accept(made["code"], username="alex")
    assert again.status_code == 404
    assert again.json()["detail"] == GONE
    assert _check(made["code"]).status_code == 404
    assert _usernames(session_factory) == {"root", "sam"}


@pytest.mark.parametrize(
    ("typed", "invited_as", "shown"),
    [
        (None, "Sam Rivera", "Sam Rivera"),  # what the admin called them
        ("   ", "Sam Rivera", "Sam Rivera"),
        (None, None, "sam"),  # nothing to go by but the username
        ("Sammy", "Sam Rivera", "Sammy"),
    ],
)
def test_the_display_name_falls_back_to_the_admins_then_the_username(client_admin, typed, invited_as, shown):
    made = _invite(client_admin, **({"displayName": invited_as} if invited_as else {}))
    r = _accept(made["code"], **({"displayName": typed} if typed is not None else {}))
    assert r.status_code == 200, r.text
    assert r.json()["user"]["displayName"] == shown


def test_a_taken_username_is_a_409_and_the_invitation_stays_good(client_admin, user_a, session_factory):
    made = _invite(client_admin)
    r = _accept(made["code"], username="Alice")
    assert r.status_code == 409
    assert "taken" in r.json()["detail"]
    with session_factory() as db:
        # Nothing was made for the attempt: alice's own token, the admin's.
        assert len(db.scalars(select(ApiToken)).all()) == 2
    assert _check(made["code"]).status_code == 200
    assert _accept(made["code"], username="alice2").status_code == 200
    assert _usernames(session_factory) == {"root", "alice", "alice2"}


@pytest.mark.parametrize(
    "username",
    [
        "",
        "   ",
        "two words",
        "x" * 33,
        # Typed again on a phone to sign in, where this can arrive in two encodings.
        "zoë",
        "sam@home",
        "nul\x00inside",
        "half-a-pair-\ud800",
    ],
)
def test_a_username_that_cannot_be_used_is_a_400_and_the_invitation_stays_good(client_admin, username):
    made = _invite(client_admin)
    r = _post_raw(ACCEPT, {"code": made["code"], "username": username, "password": "a-good-password"})
    assert r.status_code == 400, r.text
    detail = r.json()["detail"]
    assert detail.startswith("A username is")
    # Said in words, with nothing of theirs quoted back.
    assert "inside" not in detail and "zo" not in detail
    assert _accept(made["code"]).status_code == 200


@pytest.mark.parametrize("username", ["sam", "sam.rivera", "sam_r-2", "x" * 32, "S4M"])
def test_plain_usernames_are_taken_as_typed_in_lower_case(client_admin, username):
    made = _invite(client_admin)
    r = _accept(made["code"], username=username)
    assert r.status_code == 200, r.text
    assert r.json()["user"]["username"] == username.lower()


@pytest.mark.parametrize(
    ("password", "says"),
    [
        ("", "at least 8"),
        ("seven77", "at least 8"),
        ("p" * 1025, "too long"),
        # Would fail inside the hashing, as a 500.
        ("half-a-pair-\ud800", "cannot be stored"),
    ],
)
def test_a_password_that_cannot_be_used_is_a_400_and_the_invitation_stays_good(
    client_admin, session_factory, password, says
):
    made = _invite(client_admin)
    r = _post_raw(ACCEPT, {"code": made["code"], "username": "sam", "password": password})
    assert r.status_code == 400, r.text
    assert says in r.json()["detail"]
    assert _usernames(session_factory) == {"root"}
    assert _accept(made["code"]).status_code == 200


def test_a_long_password_with_any_letters_is_fine(client_admin):
    made = _invite(client_admin)
    password = "pässwörd 密码 " + "x" * 200
    assert _accept(made["code"], password=password).status_code == 200
    login = TestClient(app).post("/api/auth/login", json={"username": "sam", "password": password})
    assert login.status_code == 200


def test_a_display_name_the_database_would_refuse_is_cleaned_not_a_500(client_admin):
    made = _invite(client_admin)
    r = _post_raw(
        ACCEPT,
        {"code": made["code"], "username": "sam", "password": "a-good-password", "displayName": "Sa\x00m\ud800\n"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["user"]["displayName"] == "Sam"


def test_an_invitation_runs_out(client_admin, session_factory):
    made = _invite(client_admin)
    _expire(session_factory, made["id"])
    assert _check(made["code"]).status_code == 404
    r = _accept(made["code"])
    assert r.status_code == 404
    assert r.json()["detail"] == GONE
    assert _usernames(session_factory) == {"root"}


def test_the_refusals_are_never_a_401(client_admin, user_a):
    """The dashboard reads a 401 as "signed out", and whoever opens a link may
    be signed in as someone else in that browser."""
    made = _invite(client_admin)
    statuses = {
        _check("nope").status_code,
        _accept("nope").status_code,
        _accept(made["code"], username="alice").status_code,
        _accept(made["code"], password="short").status_code,
    }
    assert statuses == {404, 409, 400}


def test_someone_signed_in_as_another_account_can_still_accept(client_admin, admin_user):
    """An admin making their own athlete account opens the link in the
    browser they are signed in with, which sends its token along."""
    made = _invite(client_admin)
    r = client_admin.post(ACCEPT, json={"code": made["code"], "username": "sam", "password": "a-good-password"})
    assert r.status_code == 200, r.text
    assert r.json()["user"]["username"] == "sam"
    # The admin's own session is as it was.
    assert client_admin.get("/api/auth/me").json()["user"]["username"] == "root"


@pytest.mark.parametrize("path", [CHECK, ACCEPT])
def test_both_open_routes_are_rate_limited(session_factory, path):
    body = {"code": "guess", "username": "sam", "password": "a-good-password"}
    codes = [TestClient(app).post(path, json=body).status_code for _ in range(11)]
    assert codes[:10] == [404] * 10
    assert codes[10] == 429
    # The feed says which limit it was.
    tripped = _events(session_factory, "login_rate_limited")
    assert [e.detail for e in tripped] == [{"path": path}]


# ── what makes a waiting invitation worthless ──


@pytest.fixture()
def second_admin(session_factory):
    from conftest import _make_user

    return _make_user(session_factory, "boss", role="admin")


def test_changing_the_admins_password_drops_their_invitations(client_admin, second_admin):
    mine = _invite(client_admin)
    theirs = _invite(_bearer(second_admin[1]))
    r = client_admin.post("/api/auth/password", json={"currentPassword": "pw", "newPassword": "a-new-password"})
    assert r.status_code == 200, r.text
    assert _check(mine["code"]).status_code == 404
    assert _accept(mine["code"]).status_code == 404
    # The other admin's are theirs, and stay.
    assert _check(theirs["code"]).status_code == 200
    assert [i["id"] for i in client_admin.get(INVITES).json()] == [theirs["id"]]


def test_resetting_the_admins_password_drops_their_invitations(client_admin, admin_user, second_admin):
    made = _invite(client_admin)
    r = _bearer(second_admin[1]).post(f"/api/admin/users/{admin_user[0]}/password", json={"password": "a-new-password"})
    assert r.status_code == 204, r.text
    assert _accept(made["code"]).status_code == 404


def test_deactivating_the_admin_drops_their_invitations(client_admin, admin_user, second_admin, session_factory):
    made = _invite(client_admin)
    boss = _bearer(second_admin[1])
    assert boss.patch(f"/api/admin/users/{admin_user[0]}", json={"isActive": False}).status_code == 200
    assert _accept(made["code"]).status_code == 404
    # And they do not come back with the account.
    assert boss.patch(f"/api/admin/users/{admin_user[0]}", json={"isActive": True}).status_code == 200
    assert _accept(made["code"]).status_code == 404
    assert "sam" not in _usernames(session_factory)


def test_any_admin_can_withdraw_any_invitation(client_admin, second_admin):
    made = _invite(client_admin)
    assert _bearer(second_admin[1]).delete(f"{INVITES}/{made['id']}").status_code == 204
    assert _check(made["code"]).status_code == 404


@pytest.mark.parametrize("change", [{"is_active": False}, {"role": "user"}])
def test_an_invitation_of_someone_no_longer_an_admin_is_refused_and_stays_unused(
    client_admin, admin_user, second_admin, session_factory, change
):
    """The admin stopping to be one some other way than the admin screen."""
    made = _invite(client_admin)
    with session_factory() as db:
        db.execute(update(User).where(User.id == admin_user[0]).values(**change))
        db.commit()
    assert _check(made["code"]).status_code == 404
    assert _accept(made["code"]).status_code == 404
    # Not on the list of what can still be used.
    assert _bearer(second_admin[1]).get(INVITES).json() == []
    with session_factory() as db:
        # Refused without a trace: the row as it was, no account, no token.
        assert db.get(Invite, uuid.UUID(made["id"])) is not None
        assert "sam" not in set(db.scalars(select(User.username)).all())
        assert len(db.scalars(select(ApiToken)).all()) == 2


def test_the_command_lines_password_reset_drops_them_too(client_admin, monkeypatch, session_factory):
    import argparse

    from app import cli

    made = _invite(client_admin)
    monkeypatch.setattr(cli, "SessionLocal", session_factory)
    monkeypatch.setattr(cli, "_prompt_password", lambda: "a-new-password")
    cli.cmd_set_password(argparse.Namespace(username="root"))
    assert _accept(made["code"]).status_code == 404
