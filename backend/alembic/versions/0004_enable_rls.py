"""Enable row-level security on application tables in PostgreSQL.

Supabase exposes the public schema through PostgREST. The FastAPI backend connects
as the table owner/service role and keeps working; browser-facing anon/authenticated
roles get no policies and therefore no table access.

Revision ID: 0004_enable_rls
Revises: 0003_oauth_origin
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_enable_rls"
down_revision: str | None = "0003_oauth_origin"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _quote_identifier(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def _table_names() -> list[str]:
    inspector = sa.inspect(op.get_bind())
    return sorted(table for table in inspector.get_table_names() if table != "alembic_version")


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    for table in _table_names():
        op.execute(f"ALTER TABLE {_quote_identifier(table)} ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    for table in _table_names():
        op.execute(f"ALTER TABLE {_quote_identifier(table)} DISABLE ROW LEVEL SECURITY")
