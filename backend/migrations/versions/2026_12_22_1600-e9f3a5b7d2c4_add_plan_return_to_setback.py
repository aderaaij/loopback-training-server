"""add plan_return to setback

How the athlete chose to pick their plan up again after an illness or injury,
and what that did to the plan.

Revision ID: e9f3a5b7d2c4
Revises: d8e2f4a6c1b3
Create Date: 2026-12-22 16:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'e9f3a5b7d2c4'
down_revision: Union[str, None] = 'd8e2f4a6c1b3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("setback", sa.Column("plan_return", postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("setback", "plan_return")
