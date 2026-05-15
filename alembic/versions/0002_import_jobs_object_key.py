"""store raw file object keys on import jobs

Revision ID: 0002_import_jobs_object_key
Revises: 0001_initial_schema
Create Date: 2026-05-14
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002_import_jobs_object_key"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column("import_jobs", "stored_file_path", new_column_name="object_key")


def downgrade() -> None:
    op.alter_column("import_jobs", "object_key", new_column_name="stored_file_path")
