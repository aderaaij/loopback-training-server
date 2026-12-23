"""workout_inventory: one row per athlete and session

The id is the one the phone gives a session, and it was unique over every
account: when a second athlete reported one that was already there, their
whole snapshot was refused.

Revision ID: b3d5f7a9c1e4
Revises: e9f3a5b7d2c4
Create Date: 2026-12-23 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'b3d5f7a9c1e4'
down_revision: Union[str, None] = 'e9f3a5b7d2c4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint("workout_inventory_pkey", "workout_inventory", type_="primary")
    op.create_primary_key("workout_inventory_pkey", "workout_inventory", ["user_id", "id"])


def downgrade() -> None:
    # Of a session two athletes reported, the one seen last stays. The phone
    # sends the whole snapshot again at its next sync.
    op.execute(
        """
        DELETE FROM workout_inventory a USING workout_inventory b
        WHERE a.id = b.id AND (a.synced_at, a.user_id) < (b.synced_at, b.user_id)
        """
    )
    op.drop_constraint("workout_inventory_pkey", "workout_inventory", type_="primary")
    op.create_primary_key("workout_inventory_pkey", "workout_inventory", ["id"])
