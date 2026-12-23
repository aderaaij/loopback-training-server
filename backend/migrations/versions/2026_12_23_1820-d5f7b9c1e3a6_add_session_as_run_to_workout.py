"""add session_as_run to workout

The session a workout counts for as it stood when it was run. Filled as
workouts arrive and sessions change; nothing is filled in here.

Revision ID: d5f7b9c1e3a6
Revises: c4e6a8b0d2f5
Create Date: 2026-12-23 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'd5f7b9c1e3a6'
down_revision: Union[str, None] = 'c4e6a8b0d2f5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("workout", sa.Column("session_as_run", postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("workout", "session_as_run")
