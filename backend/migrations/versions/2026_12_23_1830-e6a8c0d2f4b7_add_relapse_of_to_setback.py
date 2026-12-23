"""add relapse_of to setback

The earlier illness or injury this one is a return of.

Revision ID: e6a8c0d2f4b7
Revises: d5f7b9c1e3a6
Create Date: 2026-12-23 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'e6a8c0d2f4b7'
down_revision: Union[str, None] = 'd5f7b9c1e3a6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("setback", sa.Column("relapse_of", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key(
        "setback_relapse_of_fkey", "setback", "setback", ["relapse_of"], ["id"], ondelete="SET NULL"
    )


def downgrade() -> None:
    op.drop_constraint("setback_relapse_of_fkey", "setback", type_="foreignkey")
    op.drop_column("setback", "relapse_of")
