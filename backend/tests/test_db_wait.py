"""The wait for the database at start-up (app/db_wait.py, run by scripts/start.sh).

Railway and Render start the app without waiting for Postgres, and a first
migration against a database that is still starting stops the container.
The wait must let a database that answers through at once, and give up on
one that never does without failing itself, so that the next step shows why.
"""

import socket
import time

from app import db_wait
from app.config import Settings, get_settings

TEST_DB_NAME = "training_api_test"


def _settings(url: str) -> Settings:
    return Settings(_env_file=None, database_url=url)


def test_a_database_that_answers_is_not_waited_for(engine, monkeypatch, capsys):
    # A plain postgresql:// address, as the platforms give it: the wait goes
    # through the same settings, and the same rewrite, as the rest of start-up.
    base = get_settings().db_uri.rsplit("/", 1)[0].replace("postgresql+psycopg://", "postgresql://", 1)
    monkeypatch.setattr(db_wait, "get_settings", lambda: _settings(f"{base}/{TEST_DB_NAME}"))
    started = time.monotonic()
    assert db_wait.wait_for_database(timeout=5) is True
    assert time.monotonic() - started < 5
    assert capsys.readouterr().out == ""


def test_a_database_that_never_answers_is_given_up_on(monkeypatch, capsys):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]  # free again once closed: nothing listens there
    monkeypatch.setattr(db_wait, "get_settings", lambda: _settings(f"postgresql://u:p@127.0.0.1:{port}/nothing"))
    started = time.monotonic()
    assert db_wait.wait_for_database(timeout=1, interval=0.2) is False
    assert 1 <= time.monotonic() - started < 10
    out = capsys.readouterr().out
    assert "not answering yet" in out and "carrying on" in out
