"""add time zones to users and workouts

Every calendar day the server worked out was the UTC date of an instant, so
an evening run in New York fell on tomorrow and a morning run in Sydney on
yesterday. Days are now counted where the athlete is (app/local_day.py), and
that needs two things kept:

- `users.timezone`, where the athlete lives, as an IANA zone name. NULL means
  never set and reads as UTC, so existing rows stay NULL and existing
  installs count days as before.
- `workout.time_zone`, the zone a workout was recorded in. An Apple Watch
  workout has carried it all along, as `HKTimeZone` in the metadata the app
  uploads, so the column is filled here for the workouts already stored.
  Only names this Python knows as zones are copied, the same test the server
  applies to an upload; anything else stays NULL and falls back to the
  athlete's zone. `data` is not touched.

The way down drops both columns. Nothing is lost by that: the zone of a
workout is still in its metadata.

Revision ID: e06ffa4b174d
Revises: c4a1e8b2d6f3
Create Date: 2026-12-10 12:00:00.000000

"""
from typing import Sequence, Union
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e06ffa4b174d'
down_revision: Union[str, None] = 'c4a1e8b2d6f3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_RECORDED_IN = "data->'metadata'->>'HKTimeZone'"


def _is_zone(name: str) -> bool:
    if not name or len(name) > 64:
        return False
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        return False
    return True


def upgrade() -> None:
    op.add_column("users", sa.Column("timezone", sa.String(length=64), nullable=True))
    op.add_column("users", sa.Column("timezone_updated_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("workout", sa.Column("time_zone", sa.String(length=64), nullable=True))

    bind = op.get_bind()
    names = bind.execute(
        sa.text(f"SELECT DISTINCT {_RECORDED_IN} FROM workout WHERE {_RECORDED_IN} IS NOT NULL")
    ).scalars()
    zones = [name for name in names if _is_zone(name)]
    if zones:
        bind.execute(
            sa.text(f"UPDATE workout SET time_zone = {_RECORDED_IN} WHERE {_RECORDED_IN} = ANY(:zones)"),
            {"zones": zones},
        )


def downgrade() -> None:
    op.drop_column("workout", "time_zone")
    op.drop_column("users", "timezone_updated_at")
    op.drop_column("users", "timezone")
