"""The coach MCP is served from the API's own port at /mcp.

These cover the wiring only — that a client reaches a live MCP at the bare
path and that the door asks for credentials. Tool behaviour is covered by the
MCP's own suite (mcp/tests), which runs against FastMCP's in-memory transport.
"""

from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, update
from training_mcp import instructions

import app.main as main_module
from app.main import app
from app.models.api_token import ApiToken
from app.models.user import User

INITIALIZE = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-03-26",
        "capabilities": {},
        "clientInfo": {"name": "pytest", "version": "0"},
    },
}
ACCEPT = {"Accept": "application/json, text/event-stream"}
CHALLENGE = 'Bearer resource_metadata="http://testserver/.well-known/oauth-protected-resource/mcp"'


def headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}", **ACCEPT}


@pytest.fixture(scope="module")
def live():
    """A client inside the app's lifespan — the MCP session manager only runs
    there, and can only be started once per process, hence module scope."""
    mp = pytest.MonkeyPatch()

    async def no_backups():
        return None

    # The lifespan also starts the backup scheduler; keep pg_dump out of tests.
    mp.setattr(main_module, "run_scheduler", no_backups)
    with TestClient(app) as c:
        yield c
    mp.undo()


# The bare path is the one every MCP client POSTs to. Without the dispatch it
# falls through to the GET-only SPA catch-all and answers 405.
@pytest.mark.parametrize("path", ["/mcp", "/mcp/"])
def test_initialize_reaches_the_mcp(live, user_a, path):
    r = live.post(path, json=INITIALIZE, headers=headers(user_a[1]))
    assert r.status_code == 200, r.text
    assert "training-mcp" in r.text
    assert r.headers.get("mcp-session-id")


# The server object is made once, at start-up, and the process lives for weeks.
def test_a_session_is_told_the_day_it_opens_on(live, user_a, monkeypatch):
    for day in (date(2026, 12, 22), date(2027, 1, 9)):

        class Today(date):
            @classmethod
            def today(cls):
                return day  # noqa: B023

        monkeypatch.setattr(instructions, "date", Today)
        r = live.post("/mcp", json=INITIALIZE, headers=headers(user_a[1]))
        assert f"Today's date is {day.isoformat()}" in r.text


# The challenge is where an assistant that signs in through OAuth learns
# where to start (app/oauth.py).
@pytest.mark.parametrize("auth", [None, "Basic abc", "Bearer"])
def test_no_bearer_token_is_401(live, auth):
    sent = dict(ACCEPT)
    if auth:
        sent["Authorization"] = auth
    r = live.post("/mcp", json=INITIALIZE, headers=sent)
    assert r.status_code == 401
    assert r.headers["www-authenticate"] == CHALLENGE
    assert "Create token" in r.json()["detail"]


# A token that will not work must not get a session: the 401 is how a client
# that signed in learns it has to do so again.
def test_a_made_up_token_is_401(live):
    r = live.post("/mcp", json=INITIALIZE, headers=headers("tapi_anything"))
    assert r.status_code == 401
    assert r.headers["www-authenticate"] == CHALLENGE + ', error="invalid_token"'
    assert "not valid" in r.json()["detail"]
    assert "mcp-session-id" not in r.headers


def test_a_revoked_token_is_401(live, user_a, session_factory):
    with session_factory() as db:
        db.execute(delete(ApiToken).where(ApiToken.user_id == user_a[0]))
        db.commit()
    assert live.post("/mcp", json=INITIALIZE, headers=headers(user_a[1])).status_code == 401


def test_an_expired_token_is_401(live, user_a, session_factory):
    with session_factory() as db:
        db.execute(update(ApiToken).values(expires_at=datetime.now(timezone.utc) - timedelta(minutes=1)))
        db.commit()
    assert live.post("/mcp", json=INITIALIZE, headers=headers(user_a[1])).status_code == 401


def test_a_deactivated_account_is_401(live, user_a, session_factory):
    with session_factory() as db:
        db.execute(update(User).where(User.id == user_a[0]).values(is_active=False))
        db.commit()
    assert live.post("/mcp", json=INITIALIZE, headers=headers(user_a[1])).status_code == 401


def test_the_challenge_carries_the_address_the_client_used(live):
    sent = {**ACCEPT, "Host": "loopback.example", "X-Forwarded-Proto": "https"}
    r = live.post("/mcp", json=INITIALIZE, headers=sent)
    assert r.headers["www-authenticate"] == (
        'Bearer resource_metadata="https://loopback.example/.well-known/oauth-protected-resource/mcp"'
    )


# Knowing a session's id is not enough to use it, whoever you are signed in as.
def test_a_session_belongs_to_the_token_that_opened_it(live, user_a, user_b):
    session = live.post("/mcp", json=INITIALIZE, headers=headers(user_a[1])).headers["mcp-session-id"]
    ping = {"jsonrpc": "2.0", "id": 2, "method": "ping"}

    def use(token):
        return live.post("/mcp", json=ping, headers={**headers(token), "mcp-session-id": session})

    assert use(user_b[1]).status_code == 404
    assert use(user_a[1]).status_code == 200
    # Another token of the same athlete is another client.
    other = live.post("/api/auth/tokens", json={"name": "c", "scope": "coach"}, headers=headers(user_a[1]))
    assert use(other.json()["token"]).status_code == 404


# Up to SDK 1.29 a session stayed in memory after the client ended it, and an
# abandoned one until the server restarted.
def test_a_session_that_ended_is_forgotten(live, user_a):
    session = live.post("/mcp", json=INITIALIZE, headers=headers(user_a[1])).headers["mcp-session-id"]
    sent = {**headers(user_a[1]), "mcp-session-id": session}
    assert live.delete("/mcp", headers=sent).status_code == 200
    assert live.post("/mcp", json={"jsonrpc": "2.0", "id": 2, "method": "ping"}, headers=sent).status_code == 404


def test_other_paths_are_untouched(live):
    assert live.get("/api/health").status_code == 200
    # A path that merely starts with "mcp" is not the MCP.
    assert live.post("/mcpx", json={}).status_code != 200


# The coach's app reads the body itself and would call one that is broken off
# a server error (app/body_limit.py).
def test_a_large_message_of_a_coach_token_is_413(live, user_a):
    full = live.post("/api/auth/tokens", json={"name": "c", "scope": "coach"}, headers=headers(user_a[1]))
    sent = {**headers(full.json()["token"]), "Content-Type": "application/json"}
    assert live.post("/mcp", content=b"a" * 2_000_000, headers=sent).status_code == 413
    assert live.post("/mcp", content=iter([b"a" * 2_000_000]), headers=sent).status_code == 413
