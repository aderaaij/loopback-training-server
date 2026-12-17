"""add the strength app an athlete logs in to users

The coach's tool text told every athlete's coach that strength training means
Hevy and that routine ids come from Hevy's connector, whether the athlete used
Hevy or not. An athlete now says which app they log strength in, if any, and
the coach is told about that app only (app/strength_apps.py).

NULL means none, or never chosen; `strength_app_updated_at` is NULL for never
chosen. An account that already has a workout Hevy wrote to Health (a source
starting with com.hevyapp) is set to "hevy" here, stamped now, so its coach
keeps being told what it was told before. Every other account stays NULL, and
its coach stops hearing about Hevy.

The way down drops both columns.

Revision ID: d8e2f4a6c1b3
Revises: 6eba151246fe
Create Date: 2026-12-17 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd8e2f4a6c1b3'
down_revision: Union[str, None] = '6eba151246fe'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("strength_app", sa.String(length=32), nullable=True))
    op.add_column("users", sa.Column("strength_app_updated_at", sa.DateTime(timezone=True), nullable=True))
    # Written out rather than read from app/strength_apps.py: a migration
    # does what it did when it was written, whatever the registry says later.
    op.execute(
        """
        UPDATE users
        SET strength_app = 'hevy', strength_app_updated_at = now()
        WHERE EXISTS (
            SELECT 1 FROM workout
            WHERE workout.user_id = users.id AND starts_with(workout.source, 'com.hevyapp')
        )
        """
    )


def downgrade() -> None:
    op.drop_column("users", "strength_app_updated_at")
    op.drop_column("users", "strength_app")
