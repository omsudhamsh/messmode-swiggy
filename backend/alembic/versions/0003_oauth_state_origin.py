"""Remember the originating web origin through the Swiggy OAuth redirect.

Revision ID: 0003_oauth_origin
Revises: 0002_colleges_auth
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_oauth_origin"
down_revision: str | None = "0002_colleges_auth"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _has_column(table: str, column: str) -> bool:
    return column in {item["name"] for item in sa.inspect(op.get_bind()).get_columns(table)}


def upgrade() -> None:
    if not _has_column("oauth_states", "return_origin"):
        with op.batch_alter_table("oauth_states") as batch:
            batch.add_column(sa.Column("return_origin", sa.String(length=255), nullable=True))


def downgrade() -> None:
    if _has_column("oauth_states", "return_origin"):
        with op.batch_alter_table("oauth_states") as batch:
            batch.drop_column("return_origin")
