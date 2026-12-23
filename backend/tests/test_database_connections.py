"""The server's connections to Postgres (app/database.py): the zone they work
in, what happens after the database restarted, and more requests at once than
there are connections.
"""

import asyncio
from collections import Counter
from datetime import datetime, timezone

import httpx
import pytest
from alembic import command
from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import sessionmaker

import app.auth as auth_module
import app.database as database
from app.config import get_settings
from app.database import _get_db, use_utc
from app.main import app
from tests.test_migrations import alembic_config

TEST_DB_NAME = "training_api_test"


@pytest.fixture()
def database_in_new_york(engine):
    """The suite's database as one that was installed in New York."""
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as c:
        c.execute(text(f"ALTER DATABASE {TEST_DB_NAME} SET timezone = 'America/New_York'"))
    engine.dispose()  # the setting counts for new connections
    yield engine
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as c:
        c.execute(text(f"ALTER DATABASE {TEST_DB_NAME} RESET timezone"))
    engine.dispose()


def test_the_servers_own_engine_works_in_utc():
    with database.engine.connect() as c:
        assert c.execute(text("SHOW timezone")).scalar() == "UTC"
        c.rollback()
        assert c.execute(text("SHOW timezone")).scalar() == "UTC"


def test_instants_are_answered_in_utc_whatever_the_database_is_set_to(database_in_new_york, client_a):
    # The second names no zone: it is read as UTC, not as New York's.
    for title, when in (("Easy", "2026-06-15T00:30:00Z"), ("Plain", "2026-06-16T07:00:00")):
        r = client_a.post("/api/queue", json={"activity_type": "running", "title": title, "scheduled_date": when})
        assert r.status_code == 201, r.text
    days = {i["title"]: i["scheduled_date"] for i in client_a.get("/api/queue").json()}
    assert days == {"Easy": "2026-06-15T00:30:00Z", "Plain": "2026-06-16T07:00:00Z"}


def test_a_stamp_without_a_zone_is_stored_in_utc(database_in_new_york, client_a):
    client_a.post("/api/health/metrics", json={"metrics": [{"date": "2026-06-15", "steps": 1000}]})
    with database_in_new_york.connect() as c:
        stored = c.execute(text("SELECT updated_at FROM daily_health_metrics")).scalar_one()
    assert abs((datetime.now(timezone.utc).replace(tzinfo=None) - stored).total_seconds()) < 60


def test_migrations_run_in_utc(database_in_new_york, monkeypatch):
    uri = get_settings().db_uri.rsplit("/", 1)[0] + "/" + TEST_DB_NAME
    monkeypatch.setattr(get_settings(), "database_url", uri)
    seen = []

    def note(conn, cursor, statement, parameters, context, executemany):
        seen.append(cursor.connection.info.parameter_status("TimeZone"))

    event.listen(Engine, "before_cursor_execute", note)
    try:
        command.current(alembic_config())  # runs env.py
    finally:
        event.remove(Engine, "before_cursor_execute", note)
    assert seen and set(seen) == {"UTC"}


def test_options_in_the_address_are_kept(engine):
    uri = get_settings().db_uri.rsplit("/", 1)[0] + f"/{TEST_DB_NAME}?options=-c%20statement_timeout%3D12345"
    eng = use_utc(create_engine(uri))
    try:
        with eng.connect() as c:
            assert c.execute(text("SHOW statement_timeout")).scalar() == "12345ms"
            assert c.execute(text("SHOW timezone")).scalar() == "UTC"
    finally:
        eng.dispose()


def test_a_connection_the_database_closed_is_replaced():
    with database.engine.connect() as c:
        pid = c.execute(text("SELECT pg_backend_pid()")).scalar()
    # What a restart of the database does to the connections in the pool.
    with database.engine.connect() as c, database.engine.connect() as other:
        mine = {conn: conn.execute(text("SELECT pg_backend_pid()")).scalar() for conn in (c, other)}
        assert pid in mine.values()
        killer = c if mine[c] != pid else other
        victim = other if killer is c else c
        victim.close()
        killer.execute(text("SELECT pg_terminate_backend(:pid)"), {"pid": pid})
    for _ in range(3):
        with database.engine.connect() as c:
            assert c.execute(text("SELECT pg_backend_pid()")).scalar() != pid


def test_more_requests_at_once_than_connections(engine, user_a, monkeypatch):
    """Eighty requests, on the server's own pool settings: every one is
    answered. Without the turns they fill the forty worker threads, wait for
    each other and fail together when the pool's timeout is over."""
    pool = database.engine.pool
    eng = use_utc(
        create_engine(
            get_settings().db_uri.rsplit("/", 1)[0] + "/" + TEST_DB_NAME,
            pool_size=pool.size(),
            max_overflow=pool._max_overflow,
            pool_timeout=3,
        )
    )
    sessions = sessionmaker(bind=eng)

    def get_db():
        db = sessions()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[_get_db] = get_db
    monkeypatch.setattr(auth_module, "SessionLocal", sessions)

    async def ask_all() -> Counter:
        # Not TestClient, which gives every request an event loop of its own:
        # here they share one, as in the running server.
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        headers = {"Authorization": f"Bearer {user_a[1]}"}
        async with httpx.AsyncClient(transport=transport, base_url="http://test", headers=headers, timeout=60) as client:
            answers = await asyncio.gather(*(client.get("/api/workouts") for _ in range(80)))
        return Counter(a.status_code for a in answers)

    try:
        answers = asyncio.run(ask_all())
    finally:
        eng.dispose()
    assert answers == {200: 80}
