"""Server-managed database backups: pg_dump into settings.backup_dir.

Three triggers share run_backup():
- nightly at settings.backup_time — run_scheduler(), started from the app's
  lifespan (main.py), with a catch-up pass when the newest dump is stale
  (a home server that was off at backup time still gets its nightly)
- before pending migrations on startup — `python -m app.backup pre-migrate`
  in scripts/start.sh, so a failed upgrade migration is always recoverable
- on demand — POST /api/admin/backup (the System screen's "Back up now")

Dumps are `training-api-<stamp>[-<tag>].sql.gz`, the same shape a host-side
cron produces, so the System screen's freshness report and the retention
sweep treat both alike. Retention keeps the newest settings.backup_keep
files matching that pattern — anything else in the directory is untouched.

BACKUP_ENABLED=false turns off the scheduler and the pre-migrate dump for
installs that manage backups themselves; the manual endpoint still works
(an explicit human action), as does `python -m app.backup now`.
"""

import asyncio
import fcntl
import gzip
import logging
import os
import re
import select
import subprocess
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.config import get_settings

logger = logging.getLogger("uvicorn.error")

_DUMP_GLOB = "training-api-*.sql.gz"
# An empty-but-valid dump of this schema is a few KB of DDL; anything smaller
# means pg_dump died before writing the schema.
_MIN_PLAUSIBLE_BYTES = 1024
# How long pg_dump may go without writing anything before it counts as stuck: a
# connection that died without a word, or a table somebody holds a lock on. Not
# a limit on the whole dump, which on a slow disk takes as long as it takes.
_PG_DUMP_SILENCE_S = 600


class BackupError(Exception):
    """A backup could not be made; the message is safe to show an admin."""


def _pg_uri(url: str) -> str:
    """SQLAlchemy URL → libpq URI (postgresql+psycopg:// → postgresql://).

    Query parameters (?sslmode=require from a hosted database) pass through
    untouched: libpq reads them as connection parameters, as psycopg does.
    """
    return re.sub(r"^postgresql\+[^:]+", "postgresql", url)


def _dumps(backup_dir: Path) -> list[Path]:
    return sorted(backup_dir.glob(_DUMP_GLOB))  # stamped names sort chronologically


def _copy_output(proc: subprocess.Popen, partial: Path) -> int:
    """pg_dump's output into a gzip file; returns how much it wrote."""
    assert proc.stdout is not None
    total = 0
    with gzip.open(partial, "wb") as gz:
        while True:
            ready, _, _ = select.select([proc.stdout], [], [], _PG_DUMP_SILENCE_S)
            if not ready:
                raise BackupError(f"pg_dump wrote nothing for {_PG_DUMP_SILENCE_S} seconds and was stopped")
            chunk = proc.stdout.read(1024 * 1024)
            if not chunk:
                return total
            gz.write(chunk)
            total += len(chunk)


def run_backup(reason: str, *, tag: str = "", replaces: Path | None = None) -> Path:
    """Write one dump, then prune. `replaces` is an earlier dump that goes once
    the new one is complete."""
    settings = get_settings()
    backup_dir = Path(settings.backup_dir)
    if not backup_dir.is_dir():
        raise BackupError(f"backup directory {backup_dir} does not exist (is the volume mounted?)")
    if not os.access(backup_dir, os.W_OK):
        raise BackupError(f"backup directory {backup_dir} is not writable (mounted read-only?)")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    final = backup_dir / f"training-api-{stamp}{'-' + tag if tag else ''}.sql.gz"
    partial = final.with_name(final.name + ".partial")

    with open(backup_dir / ".backup.lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise BackupError("a backup is already in progress") from None

        # What a backup left behind that was killed halfway. Nobody is writing
        # one now: that takes the lock.
        for leftover in backup_dir.glob(_DUMP_GLOB + ".partial"):
            leftover.unlink(missing_ok=True)
            logger.info("backup: removed %s, left by a backup that was interrupted", leftover.name)

        logger.info("backup (%s): dumping to %s", reason, final.name)
        # stderr goes to a temp file, not a pipe: a failing pg_dump can write
        # more than a pipe buffer holds, which would deadlock the stdout read.
        with tempfile.TemporaryFile() as err:
            proc = subprocess.Popen(
                ["pg_dump", "--dbname", _pg_uri(settings.db_uri)],
                stdout=subprocess.PIPE,
                stderr=err,
                bufsize=0,  # select() below sees the pipe, not Python's buffer
            )
            try:
                total = _copy_output(proc, partial)
                rc = proc.wait(timeout=_PG_DUMP_SILENCE_S)
                if rc != 0:
                    err.seek(0)
                    stderr = err.read().decode(errors="replace").strip()
                    raise BackupError(f"pg_dump failed: {stderr.splitlines()[-1] if stderr else f'exit code {rc}'}")
                if total < _MIN_PLAUSIBLE_BYTES:
                    raise BackupError(f"dump implausibly small ({total} bytes uncompressed) — not keeping it")
                partial.rename(final)
            except BaseException as e:
                proc.kill()
                proc.wait()
                partial.unlink(missing_ok=True)
                if isinstance(e, OSError):
                    # A full disk, most of all. The older dumps stay.
                    raise BackupError(f"could not write to {backup_dir}: {e.strerror or e}") from e
                raise

        if replaces is not None:
            replaces.unlink(missing_ok=True)

        # Retention: newest backup_keep dumps stay, older ones go.
        for old in _dumps(backup_dir)[: -settings.backup_keep]:
            old.unlink(missing_ok=True)
            logger.info("backup retention: pruned %s", old.name)

    return final


def _seconds_until(hhmm: str, now: datetime | None = None) -> float:
    hour, minute = (int(p) for p in hhmm.split(":"))
    now = now or datetime.now()
    nxt = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if nxt <= now:
        nxt += timedelta(days=1)
    # Through timestamps, which know the local clock changes: subtracting the
    # two clock readings is an hour off in the night it does.
    return nxt.timestamp() - now.timestamp()


async def run_scheduler() -> None:
    """Nightly-backup loop; started as a lifespan task, exits if not applicable."""
    settings = get_settings()
    if not settings.backup_enabled:
        logger.info("server-managed backups disabled (BACKUP_ENABLED=false)")
        return
    backup_dir = Path(settings.backup_dir)
    if not backup_dir.is_dir() or not os.access(backup_dir, os.W_OK):
        logger.warning(
            "backup directory %s is missing or read-only — scheduled backups disabled "
            "(mount it read-write, or set BACKUP_ENABLED=false to silence this)",
            backup_dir,
        )
        return

    first = True
    while True:
        # Catch-up pass: if the newest dump is stale (server was off at backup
        # time), don't wait for tonight. Once only — a persistently failing
        # backup must not retry every minute.
        dumps = _dumps(backup_dir)
        stale = not dumps or (datetime.now(timezone.utc).timestamp() - dumps[-1].stat().st_mtime) > 26 * 3600
        delay = 60 if (first and stale) else _seconds_until(settings.backup_time)
        first = False
        await asyncio.sleep(delay)
        try:
            path = await asyncio.to_thread(run_backup, "scheduled")
            logger.info("backup (scheduled): wrote %s (%d bytes)", path.name, path.stat().st_size)
        except BackupError as e:
            logger.warning("backup (scheduled) failed: %s", e)
        except Exception:
            logger.exception("backup (scheduled) failed unexpectedly")


def _has_revision(script, revision: str) -> bool:
    """Whether this version's migrations include `revision`. False for the
    revision of a database that a newer version has migrated."""
    from alembic.util.exc import CommandError

    try:
        return script.get_revision(revision) is not None
    except CommandError:
        return False


def _repeated(backup_dir: Path, tag: str) -> Path | None:
    """The dump the next one with this tag may replace, if any.

    A migration that fails stops the start, the container restarts, and every
    restart dumps the same database again: thirty of those would push every
    nightly dump out. So once the newest two dumps are both of this kind, the
    next replaces the newest. The first of them always stays: if the database
    changed under them after all (a restore that went wrong halfway), it is
    the one worth having.
    """
    newest = _dumps(backup_dir)[-2:]
    if len(newest) == 2 and all(d.name.endswith(f"-{tag}.sql.gz") for d in newest):
        return newest[-1]
    return None


def pre_migrate() -> None:
    """Dump before pending migrations run. Warn-don't-block: never raises."""
    settings = get_settings()
    if not settings.backup_enabled:
        print("pre-migration backup: skipped (BACKUP_ENABLED=false)")
        return
    backup_dir = Path(settings.backup_dir)
    if not backup_dir.is_dir() or not os.access(backup_dir, os.W_OK):
        print(f"pre-migration backup: skipped ({backup_dir} missing or read-only)")
        return
    try:
        from alembic.config import Config
        from alembic.script import ScriptDirectory
        from sqlalchemy import create_engine, inspect, text

        engine = create_engine(get_settings().db_uri)
        try:
            with engine.connect() as conn:
                if not inspect(conn).has_table("alembic_version"):
                    print("pre-migration backup: skipped (fresh database, nothing to protect)")
                    return
                current = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
        finally:
            engine.dispose()

        cfg = Config(str(Path(__file__).resolve().parent.parent / "alembic.ini"))
        script = ScriptDirectory.from_config(cfg)
        head = script.get_current_head()
        if current == head:
            print("pre-migration backup: skipped (schema already at head)")
            return
        if current is not None and not _has_revision(script, current):
            # The database is ahead of this version, not behind it: nothing is
            # about to migrate, the migration step after this one refuses the
            # database and the container restarts. A dump here would be taken
            # at every one of those restarts, each a copy of the newer
            # database under a "premigrate" name, and each pruning the oldest
            # dump, until the one from before the upgrade is gone.
            print(
                f"pre-migration backup: skipped (the database is at revision {current}, which this version "
                "does not have: a newer version of the server changed it, and this one cannot start on it. "
                "Set IMAGE_TAG to that newer version again, or restore the backup from before the upgrade: "
                'README "Releases & upgrading")'
            )
            return
        # The revision is in the name so that two upgrades on one day are told
        # apart from one upgrade that keeps failing.
        tag = f"{current}-premigrate" if current else "premigrate"
        path = run_backup(f"pre-migrate {current} -> {head}", tag=tag, replaces=_repeated(backup_dir, tag))
        print(f"pre-migration backup: {path.name} ({current} -> {head})")
    except BackupError as e:
        print(f"WARNING: pre-migration backup failed: {e} — continuing with migration")
    except Exception as e:  # noqa: BLE001 — never block startup on the safety net
        print(f"WARNING: pre-migration backup failed unexpectedly: {e} — continuing with migration")


if __name__ == "__main__":
    import sys

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    cmd = sys.argv[1] if len(sys.argv) > 1 else "now"
    if cmd == "pre-migrate":
        pre_migrate()
    elif cmd == "now":
        try:
            out = run_backup("manual CLI")
            print(f"wrote {out} ({out.stat().st_size} bytes)")
        except BackupError as e:
            sys.exit(f"backup failed: {e}")
    else:
        sys.exit("usage: python -m app.backup [now|pre-migrate]")
