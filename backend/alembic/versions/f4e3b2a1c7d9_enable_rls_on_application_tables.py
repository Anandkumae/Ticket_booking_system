"""Enable row-level security on application tables.

Revision ID: f4e3b2a1c7d9
Revises: a42dfd4416f7
Create Date: 2026-12-16 16:12:54.342000

"""

from collections.abc import Sequence

from alembic import op

revision: str = "f4e3b2a1c7d9"
down_revision: str | None = "a42dfd4416f7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


_APPLICATION_TABLES = ("users", "events", "bookings", "tickets")


def upgrade() -> None:
    for table_name in _APPLICATION_TABLES:
        op.execute(f"ALTER TABLE public.{table_name} ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    for table_name in reversed(_APPLICATION_TABLES):
        op.execute(f"ALTER TABLE public.{table_name} DISABLE ROW LEVEL SECURITY")
