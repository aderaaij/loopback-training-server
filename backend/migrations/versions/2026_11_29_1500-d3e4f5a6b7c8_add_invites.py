"""add invites (invitation links for new accounts)

An admin hands out a link instead of choosing a username and a password for
someone else. One row is one link nobody has used yet: whoever opens it picks
their own username and password, and the row is deleted as the account is
made. Nothing else changes; accounts made by hand work as before.

Revision ID: d3e4f5a6b7c8
Revises: c2d3e4f5a6b7
Create Date: 2026-11-29 15:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'd3e4f5a6b7c8'
down_revision: Union[str, None] = 'c2d3e4f5a6b7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "invites",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("code_hash", sa.String(length=64), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("display_name", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_invites_code_hash", "invites", ["code_hash"], unique=True)
    op.create_index("ix_invites_created_by", "invites", ["created_by"])
    op.create_index("ix_invites_expires_at", "invites", ["expires_at"])


def downgrade() -> None:
    op.drop_index("ix_invites_expires_at", table_name="invites")
    op.drop_index("ix_invites_created_by", table_name="invites")
    op.drop_index("ix_invites_code_hash", table_name="invites")
    op.drop_table("invites")
