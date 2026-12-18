"""Add institution selection and external auth identity links.

Revision ID: 0002_colleges_auth
Revises: 0001_initial
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "0002_colleges_auth"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CMR_COLLEGE_ID = "aicte:1-46215647134"


def upgrade() -> None:
    op.add_column("hostels", sa.Column("college_id", sa.String(length=80), nullable=True))
    op.create_index("ix_hostels_college_id", "hostels", ["college_id"], unique=False)
    op.add_column("users", sa.Column("college_id", sa.String(length=80), nullable=True))
    op.create_index("ix_users_college_id", "users", ["college_id"], unique=False)

    op.create_table(
        "auth_identities",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("provider", sa.String(length=16), nullable=False),
        sa.Column("subject", sa.String(length=255), nullable=False),
        sa.Column("user_id", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("provider", "subject", name="uq_auth_identities_provider_subject"),
    )
    op.create_index("ix_auth_identities_user_id", "auth_identities", ["user_id"], unique=False)

    bind = op.get_bind()
    bind.execute(
        sa.text(
            "UPDATE hostels SET college_id = :college_id "
            "WHERE college_id IS NULL AND (campus LIKE '%CMR%' OR campus LIKE '%CMRCET%')"
        ),
        {"college_id": CMR_COLLEGE_ID},
    )
    bind.execute(
        sa.text(
            "UPDATE users SET college_id = ("
            "SELECT hostels.college_id FROM hostels WHERE hostels.id = users.hostel_id"
            ") WHERE college_id IS NULL AND hostel_id IS NOT NULL"
        )
    )


def downgrade() -> None:
    op.drop_index("ix_auth_identities_user_id", table_name="auth_identities")
    op.drop_table("auth_identities")
    op.drop_index("ix_users_college_id", table_name="users")
    op.drop_column("users", "college_id")
    op.drop_index("ix_hostels_college_id", table_name="hostels")
    op.drop_column("hostels", "college_id")
