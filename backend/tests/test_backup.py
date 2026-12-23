"""Server-managed backups (app/backup.py) + POST /api/admin/backup.

run_backup shells out to a real pg_dump against the test database, so these
also prove the runtime image / CI runner carries a pg_dump that can talk to
the Postgres version in use.
"""

import errno
import gzip
import os
import stat
import subprocess
import time
from datetime import datetime
from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text

import app.backup as backup_module
from app.backup import BackupError, _has_revision, _pg_uri, _seconds_until, pre_migrate, run_backup
from app.config import Settings, get_settings

TEST_DB_NAME = "training_api_test"


def _swap_db(uri: str, name: str) -> str:
    return uri.rsplit("/", 1)[0] + "/" + name


@pytest.fixture()
def backup_settings(engine, tmp_path, monkeypatch):
    """Settings pointing run_backup at the test DB and a tmp backup dir."""

    def make(**over):
        s = get_settings().model_copy(
            update={
                "database_url": _swap_db(get_settings().db_uri, TEST_DB_NAME),
                "db_host": None,
                "backup_dir": str(tmp_path),
                # Whatever the machine running the tests has in its
                # environment: a BACKUP_ENABLED=false there would make
                # pre_migrate skip before it looks at the database.
                "backup_enabled": True,
                **over,
            }
        )
        monkeypatch.setattr(backup_module, "get_settings", lambda: s)
        return s

    return make


def test_pg_uri_strips_driver():
    assert _pg_uri("postgresql+psycopg://u:p@h:5432/db") == "postgresql://u:p@h:5432/db"
    assert _pg_uri("postgresql://u:p@h:5432/db") == "postgresql://u:p@h:5432/db"


def test_run_backup_writes_valid_dump(backup_settings, tmp_path):
    backup_settings()
    path = run_backup("test")
    assert path.parent == tmp_path
    assert path.name.startswith("training-api-") and path.name.endswith(".sql.gz")
    with gzip.open(path, "rb") as f:
        content = f.read()
    assert b"PostgreSQL database dump" in content
    assert not list(tmp_path.glob("*.partial"))


def test_run_backup_from_a_platform_style_address(backup_settings, tmp_path):
    # Railway and Render hand out postgresql://…, often with a query string.
    # Settings rewrites it for SQLAlchemy and _pg_uri has to turn it back into
    # something pg_dump reads, the parameter included.
    plain = _swap_db(get_settings().db_uri, TEST_DB_NAME).replace("postgresql+psycopg://", "postgresql://", 1)
    rewritten = Settings(_env_file=None, database_url=plain + "?sslmode=disable").database_url
    assert rewritten.startswith("postgresql+psycopg://") and rewritten.endswith("?sslmode=disable")
    backup_settings(database_url=rewritten)
    path = run_backup("test")
    with gzip.open(path, "rb") as f:
        assert b"PostgreSQL database dump" in f.read()


def test_run_backup_prunes_to_keep(backup_settings, tmp_path):
    backup_settings(backup_keep=2)
    fakes = [tmp_path / f"training-api-2020010{i}-000000.sql.gz" for i in (1, 2, 3)]
    for f in fakes:
        f.write_bytes(b"old dump")
    (tmp_path / "unrelated.txt").write_text("never pruned")

    path = run_backup("test")
    remaining = sorted(tmp_path.glob("training-api-*.sql.gz"))
    assert remaining == [fakes[2], path]
    assert (tmp_path / "unrelated.txt").exists()


def test_run_backup_missing_dir_raises(backup_settings, tmp_path):
    backup_settings(backup_dir=str(tmp_path / "nope"))
    with pytest.raises(BackupError, match="does not exist"):
        run_backup("test")


def test_backup_endpoint(backup_settings, client_admin):
    backup_settings()
    resp = client_admin.post("/api/admin/backup")
    assert resp.status_code == 200
    body = resp.json()
    assert set(body) == {"file", "sizeBytes", "completedAt"}
    assert body["file"].startswith("training-api-")
    assert body["sizeBytes"] > 0


def test_backup_endpoint_unavailable_dir_is_503(backup_settings, tmp_path, client_admin):
    backup_settings(backup_dir=str(tmp_path / "nope"))
    resp = client_admin.post("/api/admin/backup")
    assert resp.status_code == 503
    assert "does not exist" in resp.json()["detail"]


def test_backup_endpoint_rejects_non_admin(client_a):
    assert client_a.post("/api/admin/backup").status_code == 403


# --- the dump before migrations (start.sh runs it ahead of `alembic upgrade`) ---


@pytest.fixture()
def migrations():
    return ScriptDirectory.from_config(Config(str(backup_module.Path(backup_module.__file__).resolve().parent.parent / "alembic.ini")))


@pytest.fixture()
def database_revision(engine):
    """Gives the test database the table a migrated one has, holding one
    revision. The test schema is built from the models, so it has none."""

    def put(revision: str) -> None:
        with engine.begin() as c:
            c.execute(text("CREATE TABLE IF NOT EXISTS alembic_version (version_num VARCHAR(32) NOT NULL PRIMARY KEY)"))
            c.execute(text("DELETE FROM alembic_version"))
            c.execute(text("INSERT INTO alembic_version VALUES (:r)"), {"r": revision})

    yield put
    with engine.begin() as c:
        c.execute(text("DROP TABLE IF EXISTS alembic_version"))


def test_has_revision_knows_its_own_and_no_others(migrations):
    assert _has_revision(migrations, migrations.get_current_head())
    assert not _has_revision(migrations, "ffffffffffff")


def test_pre_migrate_dumps_when_migrations_are_pending(backup_settings, database_revision, migrations, tmp_path, capsys):
    backup_settings()
    database_revision(migrations.get_revision(migrations.get_current_head()).down_revision)
    pre_migrate()
    dumps = list(tmp_path.glob("training-api-*-premigrate.sql.gz"))
    assert len(dumps) == 1, capsys.readouterr().out


def test_pre_migrate_leaves_a_database_at_head_alone(backup_settings, database_revision, migrations, tmp_path, capsys):
    backup_settings()
    database_revision(migrations.get_current_head())
    pre_migrate()
    assert list(tmp_path.glob("*.sql.gz")) == []
    assert "already at head" in capsys.readouterr().out


def test_pre_migrate_takes_no_dump_of_a_database_from_a_newer_version(
    backup_settings, database_revision, tmp_path, capsys
):
    """An older version started on a newer database restarts in a loop. It
    must not dump at every start: each dump would be a copy of the newer
    database, and would prune the one from before the upgrade in the end."""
    backup_settings()
    database_revision("ffffffffffff")
    pre_migrate()
    assert list(tmp_path.glob("*.sql.gz")) == []
    out = capsys.readouterr().out
    assert "ffffffffffff" in out and "newer version" in out


def test_a_migration_that_keeps_failing_does_not_push_the_nightly_dumps_out(
    backup_settings, database_revision, migrations, tmp_path, monkeypatch
):
    """The container restarts after every failed migration, and each start
    takes a dump first."""
    backup_settings(backup_keep=5)
    nightly = [tmp_path / f"training-api-2020010{i}-033000.sql.gz" for i in (1, 2, 3)]
    for f in nightly:
        f.write_bytes(b"old dump")
    before = migrations.get_revision(migrations.get_current_head()).down_revision
    database_revision(before)

    starts = iter(range(10, 20))

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 1, 1, 12, 0, next(starts), tzinfo=tz)

    monkeypatch.setattr(backup_module, "datetime", Clock)
    for _ in range(6):
        pre_migrate()

    # The first and the last of the six, next to every nightly one.
    assert sorted(tmp_path.glob("*.sql.gz")) == [
        *nightly,
        tmp_path / f"training-api-20260101-120010-{before}-premigrate.sql.gz",
        tmp_path / f"training-api-20260101-120015-{before}-premigrate.sql.gz",
    ]


# --- a backup that goes wrong halfway ---


@pytest.fixture()
def fake_pg_dump(tmp_path_factory, monkeypatch):
    """Puts a script in front of the real pg_dump."""

    def make(script: str) -> None:
        folder = tmp_path_factory.mktemp("bin")
        program = folder / "pg_dump"
        program.write_text("#!/bin/sh\n" + script)
        program.chmod(program.stat().st_mode | stat.S_IXUSR)
        monkeypatch.setenv("PATH", f"{folder}{os.pathsep}{os.environ['PATH']}")

    return make


def test_what_an_interrupted_backup_left_is_cleared_away(backup_settings, tmp_path):
    backup_settings()
    leftover = tmp_path / "training-api-20200101-033000.sql.gz.partial"
    leftover.write_bytes(b"half a dump")
    path = run_backup("test")
    assert [f for f in tmp_path.iterdir() if f.name != ".backup.lock"] == [path]


def test_a_dump_that_stops_writing_is_stopped(backup_settings, fake_pg_dump, tmp_path, monkeypatch):
    # Without the limit the backup waited for ever, holding the lock, and
    # every later one said "already in progress".
    backup_settings()
    fake_pg_dump("echo start\nexec sleep 30\n")
    monkeypatch.setattr(backup_module, "_PG_DUMP_SILENCE_S", 0.5)
    started = time.monotonic()
    with pytest.raises(BackupError, match="wrote nothing"):
        run_backup("test")
    assert time.monotonic() - started < 10
    assert not list(tmp_path.glob("training-api-*"))


def test_a_slow_dump_that_keeps_writing_is_left_alone(backup_settings, fake_pg_dump, monkeypatch):
    backup_settings()
    fake_pg_dump("for i in 1 2 3 4 5 6 7 8; do head -c 500 /dev/zero; sleep 0.2; done\n")
    monkeypatch.setattr(backup_module, "_PG_DUMP_SILENCE_S", 1)
    path = run_backup("test")
    with gzip.open(path, "rb") as f:
        assert len(f.read()) == 4000


def test_a_full_disk_is_said_to_the_admin(backup_settings, tmp_path, monkeypatch, client_admin):
    backup_settings()
    older = tmp_path / "training-api-20200101-033000.sql.gz"
    older.write_bytes(b"old dump")

    def full(self, data):
        raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))

    monkeypatch.setattr(gzip.GzipFile, "write", full)
    resp = client_admin.post("/api/admin/backup")
    assert resp.status_code == 503
    assert "No space left on device" in resp.json()["detail"]
    assert list(tmp_path.glob("training-api-*")) == [older]


# --- the time of the nightly one ---


@pytest.fixture()
def lisbon(monkeypatch):
    monkeypatch.setenv("TZ", "Europe/Lisbon")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


@pytest.mark.parametrize(
    ("evening", "hours"),
    [
        (datetime(2026, 6, 10, 22, 0), 5.5),
        (datetime(2026, 3, 28, 22, 0), 4.5),  # the clock goes forward that night
        (datetime(2026, 10, 24, 22, 0), 6.5),  # and back: an hour early, there would be two dumps
    ],
)
def test_the_nightly_backup_keeps_its_time_when_the_clocks_change(lisbon, evening, hours):
    assert _seconds_until("03:30", evening) == hours * 3600


# --- how the container is stopped (scripts/start.sh) ---


def test_the_server_is_the_process_a_stop_reaches(tmp_path):
    """`docker stop` signals the container's first process, start.sh. As a
    shell waiting for the server it passes no signal on, so the server has to
    take its place. The programs it calls are stand-ins here."""
    for name, script in {
        "python": "exit 0",
        "alembic": "exit 0",
        "fastapi": 'echo "server $$"',
    }.items():
        program = tmp_path / name
        program.write_text(f"#!/bin/sh\n{script}\n")
        program.chmod(0o755)
    env = {"PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}", "ENVIRONMENT": "PRODUCTION"}
    start = Path(__file__).resolve().parent.parent / "scripts" / "start.sh"
    proc = subprocess.Popen(["bash", str(start)], env=env, stdout=subprocess.PIPE, text=True)
    out, _ = proc.communicate(timeout=20)
    assert f"server {proc.pid}" in out
