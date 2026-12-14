"""add planned_shoe_id to workout_queue

A pair of shoes can be picked on a planned session ahead of the run, the way
a fuelling plan can. The workout that counts for the session takes that pair
when it is uploaded, instead of the athlete's default one.

Existing sessions keep NULL: nothing was planned on them. Deleting a pair
clears it from the sessions it was planned on, as it does from the workouts
it was worn on.

Revision ID: 6eba151246fe
Revises: a7d2c9e4f1b8
Create Date: 2026-12-14 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '6eba151246fe'
down_revision: Union[str, None] = 'a7d2c9e4f1b8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("workout_queue", sa.Column("planned_shoe_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key(
        "fk_workout_queue_planned_shoe_id", "workout_queue", "shoe", ["planned_shoe_id"], ["id"], ondelete="SET NULL"
    )
    op.create_index("ix_workout_queue_planned_shoe_id", "workout_queue", ["planned_shoe_id"])


def downgrade() -> None:
    op.drop_index("ix_workout_queue_planned_shoe_id", table_name="workout_queue")
    op.drop_constraint("fk_workout_queue_planned_shoe_id", "workout_queue", type_="foreignkey")
    op.drop_column("workout_queue", "planned_shoe_id")
