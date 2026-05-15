"""initial schema

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-05-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def lookup_table(name: str) -> None:
    op.create_table(
        name,
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("normalized_name", sa.String(length=255), nullable=False, unique=True),
        sa.Column("created_on", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("modified_on", sa.DateTime(), server_default=sa.func.now()),
    )


def upgrade() -> None:
    for name in ("store_brands", "store_types", "cities", "states", "countries", "regions"):
        lookup_table(name)

    op.create_table(
        "stores",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("store_id", sa.String(length=255), nullable=False, unique=True),
        sa.Column("store_external_id", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("store_brand_id", sa.Integer(), sa.ForeignKey("store_brands.id", ondelete="SET NULL")),
        sa.Column("store_type_id", sa.Integer(), sa.ForeignKey("store_types.id", ondelete="SET NULL")),
        sa.Column("city_id", sa.Integer(), sa.ForeignKey("cities.id", ondelete="SET NULL")),
        sa.Column("state_id", sa.Integer(), sa.ForeignKey("states.id", ondelete="SET NULL")),
        sa.Column("country_id", sa.Integer(), sa.ForeignKey("countries.id", ondelete="SET NULL")),
        sa.Column("region_id", sa.Integer(), sa.ForeignKey("regions.id", ondelete="SET NULL")),
        sa.Column("latitude", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("longitude", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_on", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("modified_on", sa.DateTime(), server_default=sa.func.now()),
    )

    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("username", sa.String(length=150), nullable=False, unique=True),
        sa.Column("first_name", sa.String(length=150), nullable=False, server_default=""),
        sa.Column("last_name", sa.String(length=150), nullable=False, server_default=""),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("user_type", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("phone_number", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("supervisor_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_on", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("modified_on", sa.DateTime(), server_default=sa.func.now()),
        sa.CheckConstraint("user_type IN (1, 2, 3, 7)", name="ck_users_user_type"),
    )

    op.create_table(
        "permanent_journey_plans",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("store_id", sa.Integer(), sa.ForeignKey("stores.id", ondelete="CASCADE"), nullable=False),
        sa.Column("date", sa.Date()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_on", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("modified_on", sa.DateTime(), server_default=sa.func.now()),
        sa.UniqueConstraint("user_id", "store_id", "date", name="uq_pjp_user_store_date"),
    )

    op.create_table(
        "import_jobs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("file_type", sa.String(length=50), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("stored_file_path", sa.Text(), nullable=False),
        sa.Column("file_hash", sa.String(length=128)),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("total_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("success_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("started_at", sa.DateTime()),
        sa.Column("completed_at", sa.DateTime()),
        sa.Column("duration_seconds", sa.Float()),
        sa.Column("error_message", sa.Text()),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("modified_at", sa.DateTime(), server_default=sa.func.now()),
    )

    op.create_table(
        "import_errors",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("import_job_id", sa.Uuid(), sa.ForeignKey("import_jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("row_number", sa.Integer(), nullable=False),
        sa.Column("column_name", sa.String(length=255)),
        sa.Column("error_code", sa.String(length=100)),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("raw_value", sa.Text()),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index("idx_import_errors_job_id", "import_errors", ["import_job_id"])
    op.create_index("idx_import_errors_job_row", "import_errors", ["import_job_id", "row_number"])

    errors_type = postgresql.JSONB(astext_type=sa.Text())
    op.create_table(
        "staging_stores",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("import_job_id", sa.Uuid(), sa.ForeignKey("import_jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("row_number", sa.Integer(), nullable=False),
        sa.Column("store_id", sa.Text()),
        sa.Column("store_external_id", sa.Text()),
        sa.Column("name", sa.Text()),
        sa.Column("title", sa.Text()),
        sa.Column("store_brand", sa.Text()),
        sa.Column("store_type", sa.Text()),
        sa.Column("city", sa.Text()),
        sa.Column("state", sa.Text()),
        sa.Column("country", sa.Text()),
        sa.Column("region", sa.Text()),
        sa.Column("latitude", sa.Text()),
        sa.Column("longitude", sa.Text()),
        sa.Column("is_active", sa.Text()),
        sa.Column("normalized_store_brand", sa.Text()),
        sa.Column("normalized_store_type", sa.Text()),
        sa.Column("normalized_city", sa.Text()),
        sa.Column("normalized_state", sa.Text()),
        sa.Column("normalized_country", sa.Text()),
        sa.Column("normalized_region", sa.Text()),
        sa.Column("validation_status", sa.String(length=20), nullable=False, server_default="PENDING"),
        sa.Column("errors", errors_type, nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index("idx_staging_stores_job_id", "staging_stores", ["import_job_id"])
    op.create_index("idx_staging_stores_status", "staging_stores", ["import_job_id", "validation_status"])
    op.create_index("idx_staging_stores_store_id", "staging_stores", ["import_job_id", "store_id"])

    op.create_table(
        "staging_users",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("import_job_id", sa.Uuid(), sa.ForeignKey("import_jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("row_number", sa.Integer(), nullable=False),
        sa.Column("username", sa.Text()),
        sa.Column("first_name", sa.Text()),
        sa.Column("last_name", sa.Text()),
        sa.Column("email", sa.Text()),
        sa.Column("user_type", sa.Text()),
        sa.Column("phone_number", sa.Text()),
        sa.Column("supervisor_username", sa.Text()),
        sa.Column("is_active", sa.Text()),
        sa.Column("validation_status", sa.String(length=20), nullable=False, server_default="PENDING"),
        sa.Column("errors", errors_type, nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index("idx_staging_users_job_id", "staging_users", ["import_job_id"])
    op.create_index("idx_staging_users_status", "staging_users", ["import_job_id", "validation_status"])
    op.create_index("idx_staging_users_username", "staging_users", ["import_job_id", "username"])

    op.create_table(
        "staging_pjp",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("import_job_id", sa.Uuid(), sa.ForeignKey("import_jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("row_number", sa.Integer(), nullable=False),
        sa.Column("username", sa.Text()),
        sa.Column("store_id", sa.Text()),
        sa.Column("date", sa.Text()),
        sa.Column("is_active", sa.Text()),
        sa.Column("resolved_user_id", sa.Integer()),
        sa.Column("resolved_store_db_id", sa.Integer()),
        sa.Column("validation_status", sa.String(length=20), nullable=False, server_default="PENDING"),
        sa.Column("errors", errors_type, nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index("idx_staging_pjp_job_id", "staging_pjp", ["import_job_id"])
    op.create_index("idx_staging_pjp_status", "staging_pjp", ["import_job_id", "validation_status"])
    op.create_index("idx_staging_pjp_username", "staging_pjp", ["import_job_id", "username"])
    op.create_index("idx_staging_pjp_store_id", "staging_pjp", ["import_job_id", "store_id"])


def downgrade() -> None:
    for table in ("staging_pjp", "staging_users", "staging_stores", "import_errors"):
        op.drop_table(table)
    op.drop_table("import_jobs")
    op.drop_table("permanent_journey_plans")
    op.drop_table("users")
    op.drop_table("stores")
    for name in ("regions", "countries", "states", "cities", "store_types", "store_brands"):
        op.drop_table(name)

