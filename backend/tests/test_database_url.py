"""DATABASE_URL as Railway and Render hand it out.

Both platforms give the app a plain postgresql:// address (Heroku-style
postgres:// still turns up elsewhere). Only psycopg 3 is installed, and
SQLAlchemy reads a plain address as psycopg2 and does not know postgres:// at
all, so before Settings rewrote them the server did not start on either
platform. These pin the rewrite and what it must leave alone; the dump made
from such an address is in test_backup.py.
"""

import pytest
from sqlalchemy import create_engine

from app.backup import _pg_uri
from app.config import Settings


def _settings(url: str, **kw) -> Settings:
    return Settings(_env_file=None, database_url=url, **kw)


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("postgresql://u:p@db.example.com:5432/loopback", "postgresql+psycopg://u:p@db.example.com:5432/loopback"),
        ("postgres://u:p@db.example.com:5432/loopback", "postgresql+psycopg://u:p@db.example.com:5432/loopback"),
        # Render's internal address names no port.
        ("postgresql://u:p@dpg-example-a/loopback", "postgresql+psycopg://u:p@dpg-example-a/loopback"),
        ("POSTGRESQL://u:p@db.example.com/loopback", "postgresql+psycopg://u:p@db.example.com/loopback"),
    ],
)
def test_a_plain_address_gets_the_installed_driver(given, expected):
    assert _settings(given).database_url == expected


def test_query_parameters_are_kept():
    url = _settings("postgresql://u:p@db.example.com:5432/loopback?sslmode=require&connect_timeout=10").database_url
    assert url == "postgresql+psycopg://u:p@db.example.com:5432/loopback?sslmode=require&connect_timeout=10"


@pytest.mark.parametrize(
    "named",
    [
        "postgresql+psycopg://u:p@db:5432/training-api",
        # Someone who names another driver gets what they asked for.
        "postgresql+psycopg2://u:p@db:5432/training-api",
    ],
)
def test_an_address_that_names_a_driver_is_left_alone(named):
    assert _settings(named).database_url == named


def test_the_environment_variable_is_rewritten_too(monkeypatch):
    # How the platforms hand it over: an environment variable, not an argument.
    monkeypatch.setenv("DATABASE_URL", "postgres://u:p@db.example.com:5432/loopback?sslmode=require")
    assert Settings(_env_file=None).database_url == "postgresql+psycopg://u:p@db.example.com:5432/loopback?sslmode=require"


def test_the_engine_loads_psycopg_from_a_plain_address():
    # create_engine imports the driver without connecting: with the plain
    # address it used to look for psycopg2, which is not installed.
    engine = create_engine(_settings("postgresql://u:p@db.example.com:5432/loopback").db_uri)
    try:
        assert engine.dialect.driver == "psycopg"
    finally:
        engine.dispose()


def test_db_host_still_swaps_the_host():
    s = _settings("postgresql://u:p@localhost:5432/loopback", db_host="db")
    assert s.db_uri == "postgresql+psycopg://u:p@db:5432/loopback"


def test_pg_dump_gets_a_libpq_address_with_the_parameters():
    s = _settings("postgres://u:p@db.example.com:5432/loopback?sslmode=require")
    assert _pg_uri(s.db_uri) == "postgresql://u:p@db.example.com:5432/loopback?sslmode=require"
