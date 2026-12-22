"""Allow live recommendations while a hostel mess menu is unpublished.

Revision ID: 0005_menu_less_live_browse
Revises: 0004_enable_rls
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0005_menu_less_live_browse"
down_revision: str | None = "0004_enable_rls"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("nudges") as batch_op:
        batch_op.alter_column("menu_id", existing_type=sa.String(length=36), nullable=True)


def downgrade() -> None:
    op.execute(
        "DELETE FROM recommendations WHERE nudge_id IN "
        "(SELECT id FROM nudges WHERE menu_id IS NULL)"
    )
    op.execute("DELETE FROM nudges WHERE menu_id IS NULL")
    with op.batch_alter_table("nudges") as batch_op:
        batch_op.alter_column("menu_id", existing_type=sa.String(length=36), nullable=False)
