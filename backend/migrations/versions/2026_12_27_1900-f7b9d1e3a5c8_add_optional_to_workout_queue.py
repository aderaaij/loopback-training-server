"""add optional to workout_queue

A session the athlete may leave out: one that does not count as missed when
its day has passed without it. Every session there is was planned to be done,
hence false.

Revision ID: f7b9d1e3a5c8
Revises: e6a8c0d2f4b7
Create Date: 2026-12-27 19:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f7b9d1e3a5c8'
down_revision: Union[str, None] = 'e6a8c0d2f4b7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "workout_queue",
        sa.Column("optional", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )


def downgrade() -> None:
    op.drop_column("workout_queue", "optional")
