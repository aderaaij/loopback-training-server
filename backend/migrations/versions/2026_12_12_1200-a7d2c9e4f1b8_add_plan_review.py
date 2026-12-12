"""add plan_review

The coach looks back on a block before building the next one, and the
conclusion used to go into the next plan's description. `plan_review` keeps
it with the plan it is about: one row per plan (the plan's id is the key),
written by the coach, read by the phone app on the finished plan and by the
coach's next conversation.

A table of its own rather than keys in the plan's metadata, which the coach
rewrites as a whole when it edits a plan. It goes when its plan goes and when
the account goes.

Revision ID: a7d2c9e4f1b8
Revises: e06ffa4b174d
Create Date: 2026-12-12 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'a7d2c9e4f1b8'
down_revision: Union[str, None] = 'e06ffa4b174d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "plan_review",
        sa.Column(
            "plan_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("plans.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("headline", sa.String(length=140), nullable=True),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("goal_outcomes", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_plan_review_user_id", "plan_review", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_plan_review_user_id", table_name="plan_review")
    op.drop_table("plan_review")
