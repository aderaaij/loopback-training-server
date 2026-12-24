"""let api_tokens hold tokens for the Garmin watch app

A third kind, `watch`, good for the two reads the watch app makes and nothing
else (app/token_scope.py). Only the check constraint knows the kinds, so only
that changes.

Revision ID: a8c0e2f4b6d9
Revises: b9d1f3a5c7e0
Create Date: 2026-12-24 19:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'a8c0e2f4b6d9'
down_revision: Union[str, None] = 'b9d1f3a5c7e0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint("ck_api_tokens_scope", "api_tokens", type_="check")
    op.create_check_constraint("ck_api_tokens_scope", "api_tokens", "scope IN ('full', 'coach', 'watch')")


def downgrade() -> None:
    # The version before this knows no such token and must not take one for
    # anything else, so they are revoked; the watch app is connected again.
    op.execute("DELETE FROM api_tokens WHERE scope = 'watch'")
    op.drop_constraint("ck_api_tokens_scope", "api_tokens", type_="check")
    op.create_check_constraint("ck_api_tokens_scope", "api_tokens", "scope IN ('full', 'coach')")
