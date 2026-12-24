"""add health to garmin_link

Whether Garmin Connect is also where an athlete's daily figures, sleep and food
come from, and how far the reading has come. Off for everyone who is connected.

Revision ID: b9d1f3a5c7e0
Revises: f7b9d1e3a5c8
Create Date: 2026-12-24 18:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b9d1f3a5c7e0'
down_revision: Union[str, None] = 'f7b9d1e3a5c8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("garmin_link", sa.Column("health", sa.Boolean(), server_default=sa.text("false"), nullable=False))
    op.add_column("garmin_link", sa.Column("health_from", sa.Date(), nullable=True))
    op.add_column("garmin_link", sa.Column("health_reached", sa.Date(), nullable=True))
    op.add_column("garmin_link", sa.Column("health_synced_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    for column in ("health_synced_at", "health_reached", "health_from", "health"):
        op.drop_column("garmin_link", column)
