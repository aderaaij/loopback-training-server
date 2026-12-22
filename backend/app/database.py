import asyncio
from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings

settings = get_settings()


def use_utc(engine: Engine) -> Engine:
    """Every connection of this engine works in UTC, whatever zone the
    database is set to.

    Postgres hands an instant over in the session's zone, and reads one that
    names no zone in it. The compose database runs in UTC, but one installed
    from a package takes the machine's zone: there the API answered
    01:30+01:00 for 00:30Z (the same instant, with another date in front) and
    stored a time without a zone an hour off.

    A statement on connect, and not `options` in the connection's parameters:
    that would replace an `options` in DATABASE_URL, and PgBouncer refuses the
    parameter by default. The time zone set this way is one of the settings
    PgBouncer keeps per client, also when it shares its connections out per
    transaction.
    """

    @event.listens_for(engine, "connect")
    def _set_utc(dbapi_connection, _record) -> None:
        # Outside a transaction: a rollback would take the setting back.
        before = dbapi_connection.autocommit
        dbapi_connection.autocommit = True
        dbapi_connection.execute("SET TIME ZONE 'UTC'")
        dbapi_connection.autocommit = before

    return engine


# A request holds its connection from the token check to its end, and needs a
# worker thread (40 of them) for each step in between. With more requests than
# connections, the threads filled up with requests waiting for a connection,
# the requests that had one found no thread to go on in, and the whole server
# stood still until the waiting ones gave up after 30 seconds with a 500. So a
# request waits for its turn before it takes a thread or a connection
# (_turn), and there are more connections than turns: the rest is for work
# with a session of its own, such as the last-used stamp in app/auth.py, which
# is written while the request already holds a connection.
REQUESTS_AT_ONCE = 15
_SPARE_CONNECTIONS = 5
_POOL_SIZE = 5
_TURN_TIMEOUT_S = 30

# pool_pre_ping: after a restart of the database the pool still holds the old
# connections, and without it each one costs a request a 500.
engine = use_utc(
    create_engine(
        settings.db_uri,
        pool_size=_POOL_SIZE,
        max_overflow=REQUESTS_AT_ONCE + _SPARE_CONNECTIONS - _POOL_SIZE,
        pool_recycle=3600,
        pool_pre_ping=True,
    )
)
SessionLocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    pass


def _get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


_turns = asyncio.Semaphore(REQUESTS_AT_ONCE)


async def _turn():
    try:
        async with asyncio.timeout(_TURN_TIMEOUT_S):
            await _turns.acquire()
    except TimeoutError:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, detail="The server is busy. Try again in a moment."
        ) from None
    try:
        yield
    finally:
        _turns.release()


# The turn comes first, so it is also given back last, after the session has
# returned its connection.
def _get_db_in_turn(_: Annotated[None, Depends(_turn)], db: Annotated[Session, Depends(_get_db)]) -> Session:
    return db


DbSession = Annotated[Session, Depends(_get_db_in_turn)]

# Without a turn, for a request that waits for something else than the
# database while it has the session (app/routes/oauth.py): a few of those
# would keep everyone else out.
UnqueuedDbSession = Annotated[Session, Depends(_get_db)]
