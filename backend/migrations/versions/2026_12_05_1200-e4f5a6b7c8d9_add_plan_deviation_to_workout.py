"""add plan_deviation to workout

A run does not always match the session it counts for: cut short, carried on
after the last step, or run without the planned intervals. The phone compares
the two after the run and asks the athlete why. Both the comparison and the
answer are kept here, on the workout, so the coach reads them with the run.

One nullable JSON object per workout; its keys are those of
`PlanDeviationRead` (app/schemas/workout.py). Existing rows have none.

Revision ID: e4f5a6b7c8d9
Revises: f5a6b7c8d9e0
Create Date: 2026-12-05 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'e4f5a6b7c8d9'
down_revision: Union[str, None] = 'f5a6b7c8d9e0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("workout", sa.Column("plan_deviation", postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("workout", "plan_deviation")
