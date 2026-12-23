"""What someone without an account, or about to lose their session, can do.

The rate limit by network, the ceiling on a stranger's request, how long the
login takes to say no, and sessions made while a password is being changed.
"""

import sys
import threading
import time

import pytest
from fastapi.testclient import TestClient
from python_multipart.multipart import QuerystringParser
from sqlalchemy import select

import app.hashing as hashing
import app.routes.auth as auth_routes
import app.security as security
from app.body_limit import CEILING, FORM_LIMIT
from app.main import app
from app.models.api_token import ApiToken
from app.models.auth_event import AuthEvent
from app.models.user import User
from test_oauth import approve, documents, start, trade  # noqa: F401 - documents is a fixture

LOGIN = "/api/auth/login"
WRONG = {"username": "alice", "password": "wrong"}


def _from(address: str) -> TestClient:
    return TestClient(app, client=(address, 50000))


def _events(session_factory, event):
    with session_factory() as db:
        return db.scalars(select(AuthEvent).where(AuthEvent.event == event)).all()


# ── who a request is counted under ──


def test_addresses_of_one_ipv6_network_share_a_limit(user_a, session_factory):
    codes = [_from(f"2001:db8:1:2::{i:x}").post(LOGIN, json=WRONG).status_code for i in range(1, 8)]
    assert codes == [401] * 5 + [429] * 2
    # And one line in the feed, with the address that hit it.
    assert [e.ip for e in _events(session_factory, "login_rate_limited")] == ["2001:db8:1:2::6"]
    # The network next door is somebody else.
    assert _from("2001:db8:1:3::1").post(LOGIN, json=WRONG).status_code == 401


def test_networks_of_one_ipv6_customer_share_a_looser_limit(user_a):
    codes = [_from(f"2001:db8:1:{i:x}::1").post(LOGIN, json=WRONG).status_code for i in range(24)]
    assert codes == [401] * 20 + [429] * 4
    # The owner, anywhere else, signs in all the same.
    assert _from("2001:db8:2::1").post(LOGIN, json={"username": "alice", "password": "pw"}).status_code == 200


def test_one_network_does_not_use_up_its_neighbours_logins(user_a):
    noisy = _from("2001:db8:1:1::1")
    codes = [noisy.post(LOGIN, json=WRONG).status_code for _ in range(30)]
    assert codes == [401] * 5 + [429] * 25
    right = {"username": "alice", "password": "pw"}
    assert _from("2001:db8:1:2::1").post(LOGIN, json=right).status_code == 200


def test_ipv4_addresses_are_counted_one_by_one(user_a):
    codes = [_from(f"192.0.2.{i}").post(LOGIN, json=WRONG).status_code for i in range(1, 8)]
    assert codes == [401] * 7
    # The same caller, as a server listening on IPv6 sees them.
    codes = [_from(a).post(LOGIN, json=WRONG).status_code for a in ["::ffff:192.0.2.1"] * 5]
    assert codes == [401] * 4 + [429]


# ── the login ──


@pytest.mark.parametrize("username", ["alice", "nobody", "closed", "unset"])
def test_a_refused_login_always_checks_a_password(user_a, session_factory, monkeypatch, username):
    with session_factory() as db:
        db.add(User(username="closed", password_hash=security.hash_password("pw"), is_active=False))
        db.add(User(username="unset", password_hash=None))
        db.commit()
    checked = []
    real = security._ph

    class Watched:
        def verify(self, password_hash, password):
            checked.append(password_hash)
            return real.verify(password_hash, password)

    monkeypatch.setattr(security, "_ph", Watched())
    r = TestClient(app).post(LOGIN, json={"username": username, "password": "wrong"})
    assert r.status_code == 401
    assert r.json()["detail"] == "Invalid username or password"
    assert len(checked) == 1


def test_no_password_is_right_for_an_account_without_one(session_factory):
    assert security.verify_password(None, "") is False
    assert security.verify_password(None, "anything") is False


def test_a_long_username_is_cut_in_the_audit_trail(session_factory):
    r = TestClient(app).post(LOGIN, json={"username": "u" * 100_000, "password": "x"})
    assert r.status_code == 401
    assert [e.username for e in _events(session_factory, "login_failed")] == ["u" * 64]


def test_guessing_the_current_password_is_limited_by_account(client_a, client_b):
    body = {"currentPassword": "wrong", "newPassword": "long enough"}
    # Another address and another token each time: neither is worth anything.
    codes = []
    for i in range(12):
        token = client_a.post("/api/auth/tokens", json={"name": f"t{i}"}).json()["token"]
        c = _from(f"192.0.2.{i}")
        codes.append(c.post("/api/auth/password", json=body, headers={"Authorization": f"Bearer {token}"}).status_code)
    assert codes == [400] * 10 + [429] * 2
    # Somebody else at the first one's address is not in their way.
    assert client_b.post("/api/auth/password", json=body).status_code == 400


# Half a surrogate pair, as the escape a body carries it in.
@pytest.mark.parametrize("username", ["alice", "nobody"])
def test_a_password_that_cannot_be_encoded_is_refused_in_words(user_a, username):
    half = chr(92) + "ud800"
    r = TestClient(app, raise_server_exceptions=False).post(
        LOGIN, content=f'{{"username": "{username}", "password": "{half}"}}', headers=JSON
    )
    assert r.status_code == 422
    assert "cannot be stored" in r.json()["detail"]


def test_setting_a_password_that_cannot_be_encoded(client_a, client_admin, user_a):
    long_half = "long enough" + chr(92) + "ud800"
    for client, path, body in (
        (client_a, "/api/auth/password", f'{{"currentPassword": "pw", "newPassword": "{long_half}"}}'),
        (client_admin, f"/api/admin/users/{user_a[0]}/password", f'{{"password": "{long_half}"}}'),
        (client_admin, "/api/admin/users", f'{{"username": "new", "password": "{long_half}"}}'),
    ):
        assert client.post(path, content=body, headers=JSON).status_code == 422, path


# ── a flood at the login ──


@pytest.fixture()
def flood(monkeypatch):
    """Logins from sixty addresses that all want a password checked, while no
    check gets done. Gives their answers once `release` is set."""
    release = threading.Event()
    real = security._ph

    class Stuck:
        def verify(self, password_hash, password):
            if password == "flood":
                release.wait(20)
            return real.verify(password_hash, password)

        def hash(self, password):
            return real.hash(password)

    monkeypatch.setattr(security, "_ph", Stuck())
    answers = []

    def one(i):
        body = {"username": "nobody", "password": "flood"}
        answers.append(_from(f"198.51.100.{i}").post(LOGIN, json=body))

    threads = [threading.Thread(target=one, args=(i,)) for i in range(60)]
    for t in threads:
        t.start()
    deadline = time.monotonic() + 15
    while len(answers) < 50 and time.monotonic() < deadline:
        time.sleep(0.02)
    yield answers
    release.set()
    for t in threads:
        t.join(20)
    assert sorted({r.status_code for r in answers}) == [401, 503]
    assert len(answers) == 60


def test_a_full_queue_at_the_login_is_a_503_at_once(flood):
    # Two being checked and eight waiting; the others know straight away.
    assert [r.status_code for r in flood] == [503] * 50
    assert flood[0].headers["retry-after"] == "5"


def test_a_flood_at_the_login_is_in_nobody_elses_way(flood, engine, client_a):
    assert engine.pool.checkedout() == 0
    began = time.monotonic()
    assert client_a.get("/api/auth/me").status_code == 200
    # Changing the password is what an owner under attack may want to do.
    assert client_a.post("/api/auth/password", json=CHANGE).status_code == 200
    assert time.monotonic() - began < 5


def test_the_owner_can_still_sign_in_at_home(flood, user_a, user_b, client_admin):
    login = {"username": "alice", "password": "pw"}
    home, demo = _from("192.0.2.1"), _from("192.0.2.2")
    assert home.post(LOGIN, json=login).status_code == 503
    # Their phone syncs from there.
    home.get("/api/auth/me", headers={"Authorization": f"Bearer {user_a[1]}"})
    assert home.post(LOGIN, json=login).status_code == 200
    # A visitor of an account whose password is published vouches for nobody.
    client_admin.patch(f"/api/admin/users/{user_b[0]}", json={"readOnly": True})
    demo.get("/api/auth/me", headers={"Authorization": f"Bearer {user_b[1]}"})
    assert demo.post(LOGIN, json=login).status_code == 503


def test_many_addresses_at_once_can_be_vouched_for():
    failed = []

    def signed_in_from(n):
        try:
            for i in range(20_000):
                hashing.vouch(f"{n}-{i}")
        except RuntimeError as e:
            failed.append(e)

    interval = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)
    try:
        threads = [threading.Thread(target=signed_in_from, args=(n,)) for n in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
    finally:
        sys.setswitchinterval(interval)
    assert failed == []
    assert len(hashing._vouched) == hashing._MOST_VOUCHED


def test_the_queue_has_room_again_afterwards(user_a, monkeypatch):
    lane = hashing.Lane("test", at_once=1, waiting=1)

    def fails():
        raise ValueError

    for _ in range(5):
        with pytest.raises(ValueError):
            lane.run(fails)
    assert lane.run(lambda: 1) == 1


# ── large requests ──

LARGE = b'{"username": "' + b"a" * 2_000_000 + b'"}'
JSON = {"Content-Type": "application/json"}


@pytest.mark.parametrize("path", [LOGIN, "/api/auth/invite/accept", "/api/workouts", "/api/plans"])
def test_a_large_request_without_a_token_is_not_read(path):
    r = TestClient(app).post(path, content=LARGE, headers=JSON)
    assert r.status_code == 413
    # Without a length the server only finds out while reading.
    r = TestClient(app).post(path, content=iter([LARGE]), headers=JSON)
    assert r.status_code == 413


# The phone signs out on a 401 and on nothing else, so a dead token has to get
# one whatever the size of what it came with.
def test_a_large_request_with_a_dead_token_is_a_401(user_a, session_factory):
    dead = {**JSON, "Authorization": "Bearer tapi_made-up"}
    r = TestClient(app).post("/api/workouts", content=LARGE, headers=dead)
    assert r.status_code == 401
    assert r.json() == {"detail": "Invalid or revoked token"}
    (event,) = _events(session_factory, "token_rejected")
    assert event.detail["reason"] == "unknown"
    # Past the ceiling as well.
    r = TestClient(app).post("/api/workouts", content=b"a" * (CEILING + 1), headers=dead)
    assert r.status_code == 401


def test_a_token_that_may_not_write_does_not_lift_the_limit(client_a, client_admin, user_b, client_b):
    coach = client_a.post("/api/auth/tokens", json={"name": "c", "scope": "coach"}).json()["token"]
    as_coach = TestClient(app, headers={"Authorization": f"Bearer {coach}"})
    assert as_coach.post("/api/plans", content=LARGE, headers=JSON).status_code == 413

    client_admin.patch(f"/api/admin/users/{user_b[0]}", json={"readOnly": True})
    r = client_b.post("/api/workouts", content=LARGE, headers=JSON)
    assert r.status_code == 403
    assert "read-only" in r.json()["detail"]


def test_nobody_sends_more_than_the_ceiling(client_a, caplog):
    r = client_a.post("/api/workouts", content=b"a" * (CEILING + 1), headers=JSON)
    assert r.status_code == 413
    r = client_a.post("/api/workouts", content=iter([b"a" * 1_000_000] * 18), headers=JSON)
    assert r.status_code == 413
    # Said in the log: it may be somebody's workout that will never arrive.
    lines = [r.getMessage() for r in caplog.records if "ceiling" in r.getMessage()]
    assert len(lines) == 2
    assert "/api/workouts" in lines[0]


def test_a_large_form_without_a_token_is_not_read(documents):  # noqa: F811
    form = {"Content-Type": "application/x-www-form-urlencoded"}
    r = TestClient(app).post("/oauth/token", content=b"code=" + b"a" * 2_000_000, headers=form)
    assert r.status_code == 413


@pytest.mark.parametrize("path", ["/oauth/token", "/oauth/authorize"])
def test_the_forms_of_a_sign_in_are_small(documents, client_a, path):  # noqa: F811
    form = {"Content-Type": "application/x-www-form-urlencoded"}
    big = b"code=" + b"a" * FORM_LIMIT
    # A full token changes nothing: no form there is ever this large.
    for caller in (TestClient(app), client_a):
        assert caller.post(path, content=big, headers=form).status_code == 413
        assert caller.post(path, content=iter([big]), headers=form).status_code == 413
    # Up to the limit it is read, and refused for what is in it.
    r = TestClient(app).post(path, content=big[:FORM_LIMIT], headers=form)
    assert r.status_code in (400, 401)


def test_a_form_of_nothing_but_separators_takes_no_time():
    # The library that reads forms, not our limit. An older version's time grew
    # with the square of the length: some twenty seconds for this, where it now
    # takes a few hundredths. Processor time, so a busy machine does not count.
    fields = []
    parser = QuerystringParser({"on_field_start": lambda: fields.append(1)})
    began = time.process_time()
    parser.write(b"a;" * 1_000_000)
    parser.finalize()
    assert time.process_time() - began < 3
    assert fields


def test_a_large_upload_of_an_athlete_goes_through(client_a):
    points = [{"timestamp": "2026-12-01T07:00:00Z", "value": i} for i in range(40_000)]
    body = {
        "id": "00000000-0000-4000-8000-000000000001",
        "activityType": "running",
        "startDate": "2026-12-01T07:00:00Z",
        "endDate": "2026-12-01T07:30:00Z",
        "data": {"heartRateSamples": points},
    }
    r = client_a.post("/api/workouts", json=body)
    assert r.status_code == 201, r.text


# ── sessions made while a password changes ──


def _names(session_factory, user_id):
    with session_factory() as db:
        return set(db.scalars(select(ApiToken.name).where(ApiToken.user_id == user_id)))


def test_an_approved_assistant_does_not_get_in_after_a_password_change(documents, client_a, client_admin, user_a):  # noqa: F811
    anon = TestClient(app, follow_redirects=False)
    code = approve(client_a, start(anon))["code"]
    body = {"currentPassword": "pw", "newPassword": "a new password"}
    assert client_a.post("/api/auth/password", json=body).status_code == 200
    assert trade(anon, code).json()["error"] == "invalid_grant"

    code = approve(client_a, start(anon))["code"]
    r = client_admin.post(f"/api/admin/users/{user_a[0]}/password", json={"password": "another password"})
    assert r.status_code == 204
    assert trade(anon, code).json()["error"] == "invalid_grant"


@pytest.fixture()
def during_the_change(monkeypatch):
    """Runs a request in a thread at the moment a password change has deleted
    the tokens and not committed yet, and gives its answer."""
    answer = {}

    def arrange(request):
        real = auth_routes.pairing.forget

        def forget(db, user_id):
            real(db, user_id)
            thread = threading.Thread(target=lambda: answer.update(r=request()))
            thread.start()
            thread.join(0.7)  # it is either done by now or waiting for the account
            answer["thread"] = thread

        monkeypatch.setattr(auth_routes.pairing, "forget", forget)

    def result():
        answer["thread"].join(10)
        return answer["r"]

    return arrange, result


CHANGE = {"currentPassword": "pw", "newPassword": "a new password"}


def test_a_login_with_the_old_password(during_the_change, client_a, user_a, session_factory):
    arrange, result = during_the_change
    login = {"username": "alice", "password": "pw", "deviceName": "intruder"}
    arrange(lambda: TestClient(app).post(LOGIN, json=login))
    assert client_a.post("/api/auth/password", json=CHANGE).status_code == 200
    assert result().status_code == 401
    assert _names(session_factory, user_a[0]) == {"test-device"}


def test_an_admin_making_an_account_or_resetting_a_password(
    during_the_change, client_admin, admin_user, user_a, session_factory
):
    for i, path in enumerate(("/api/admin/users", f"/api/admin/users/{user_a[0]}/password")):
        token = client_admin.post("/api/auth/tokens", json={"name": "other"}).json()["token"]
        other = TestClient(app, headers={"Authorization": f"Bearer {token}"})
        arrange, result = during_the_change
        body = {"username": "intruder", "password": "intruder-pw", "role": "admin"}
        arrange(lambda other=other, path=path, body=body: other.post(path, json=body))
        change = {"currentPassword": ["pw", "password-0"][i], "newPassword": f"password-{i}"}
        assert client_admin.post("/api/auth/password", json=change).status_code == 200
        assert result().status_code == 401
    with session_factory() as db:
        assert db.scalar(select(User).where(User.username == "intruder")) is None
        assert security.verify_password(db.get(User, user_a[0]).password_hash, "pw")


@pytest.mark.parametrize(
    "path, body", [("/api/auth/tokens", {"name": "intruder"}), ("/api/auth/pairing", None)]
)
def test_another_session_making_a_token_or_a_code(during_the_change, client_a, user_a, session_factory, path, body):
    token = client_a.post("/api/auth/tokens", json={"name": "other"}).json()["token"]
    other = TestClient(app, headers={"Authorization": f"Bearer {token}"})
    arrange, result = during_the_change
    arrange(lambda: other.post(path, json=body))
    assert client_a.post("/api/auth/password", json=CHANGE).status_code == 200
    assert result().status_code == 401
    assert _names(session_factory, user_a[0]) == {"test-device"}


def test_a_phone_redeeming_its_code(during_the_change, client_a, user_a, session_factory):
    code = client_a.post("/api/auth/pairing").json()["code"]
    arrange, result = during_the_change
    redeem = {"code": code, "deviceName": "intruder"}
    arrange(lambda: TestClient(app).post("/api/auth/pairing/redeem", json=redeem))
    assert client_a.post("/api/auth/password", json=CHANGE).status_code == 200
    assert result().status_code == 401
    assert _names(session_factory, user_a[0]) == {"test-device"}


def test_an_answer_does_not_depend_on_what_it_made_still_being_there(client_a, user_a, monkeypatch):
    """A password change the moment after a commit takes the new code or token
    away. Reading it back for the answer was a 500."""
    from sqlalchemy.orm import Session

    from app.models.pairing import PairingCode

    real = Session.commit

    def commit_and_lose(self):
        made = [o for o in self.identity_map.values() if isinstance(o, PairingCode)]
        made += [o for o in self.identity_map.values() if isinstance(o, ApiToken) and o.name == "new"]
        ids = [(type(o), o.id) for o in made]
        real(self)
        for kind, row_id in ids:
            self.query(kind).filter_by(id=row_id).delete(synchronize_session=False)
        if ids:
            real(self)

    monkeypatch.setattr(Session, "commit", commit_and_lose)
    assert client_a.post("/api/auth/pairing").status_code == 201
    assert client_a.post("/api/auth/tokens", json={"name": "new"}).status_code == 201
    login = {"username": "alice", "password": "pw", "deviceName": "new"}
    assert TestClient(app).post(LOGIN, json=login).status_code == 200
