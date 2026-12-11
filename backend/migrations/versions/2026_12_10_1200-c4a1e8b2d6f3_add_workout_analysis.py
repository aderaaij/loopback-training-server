"""add workout_analysis

When the athlete talks a run through with their assistant, the conclusion
used to live in that conversation only. `workout_analysis` keeps it with the
run: one row per workout (the workout's id is the key), written by the coach,
read by the dashboard, the phone app and the coach's next conversation.

A table of its own rather than columns on `workout`, so that the upload of a
workout, which the phone repeats, cannot touch it, and lists of workouts do
not carry the text. It goes when its workout goes and when the account goes.

Revision ID: c4a1e8b2d6f3
Revises: e4f5a6b7c8d9
Create Date: 2026-12-10 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'c4a1e8b2d6f3'
down_revision: Union[str, None] = 'e4f5a6b7c8d9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "workout_analysis",
        sa.Column(
            "workout_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workout.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("headline", sa.String(length=140), nullable=True),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_workout_analysis_user_id", "workout_analysis", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_workout_analysis_user_id", table_name="workout_analysis")
    op.drop_table("workout_analysis")
