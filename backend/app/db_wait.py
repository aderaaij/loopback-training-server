"""Wait for the database before start-up uses it (scripts/start.sh).

Compose starts the app once Postgres answers (`depends_on: service_healthy`).
Railway and Render have no such ordering, and on a first deploy the database
can still be starting when the app is: `alembic upgrade head` then fails and
the container stops. So start.sh first tries to connect for a while, through
the app's own settings, so that the address is the one everything after it
uses (app/config.py rewrites a plain postgresql:// one). It never fails:
when the time is up start-up carries on, and the next step shows the error.
"""

import sys
import time

from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool

from app.config import get_settings


def wait_for_database(timeout: float = 90, interval: float = 2) -> bool:
    """True once a connection works, False when `timeout` seconds ran out."""
    engine = create_engine(get_settings().db_uri, poolclass=NullPool, connect_args={"connect_timeout": 5})
    started = time.monotonic()
    waited = False
    try:
        while True:
            try:
                with engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
            except Exception as e:  # noqa: BLE001 - any failure is "not yet"
                elapsed = time.monotonic() - started
                if elapsed >= timeout:
                    print(f"database: still not answering after {timeout:.0f}s, carrying on")
                    return False
                if not waited:
                    reason = str(getattr(e, "orig", None) or e).strip().splitlines()[0][:200]
                    print(f"database: not answering yet ({reason}); waiting up to {timeout:.0f}s")
                    waited = True
                time.sleep(min(interval, timeout - elapsed))
            else:
                if waited:
                    print(f"database: answering after {time.monotonic() - started:.0f}s")
                return True
    finally:
        engine.dispose()


if __name__ == "__main__":
    wait_for_database(float(sys.argv[1]) if len(sys.argv) > 1 else 90)
