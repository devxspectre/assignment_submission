from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON, Uuid

from app.db import Base


json_type = JSONB().with_variant(JSON(), "sqlite")


class StagingStore(Base):
    __tablename__ = "staging_stores"
    __table_args__ = (
        Index("idx_staging_stores_job_id", "import_job_id"),
        Index("idx_staging_stores_status", "import_job_id", "validation_status"),
        Index("idx_staging_stores_store_id", "import_job_id", "store_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    import_job_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("import_jobs.id", ondelete="CASCADE"))
    row_number: Mapped[int] = mapped_column(nullable=False)
    store_id: Mapped[str | None] = mapped_column(Text)
    store_external_id: Mapped[str | None] = mapped_column(Text)
    name: Mapped[str | None] = mapped_column(Text)
    title: Mapped[str | None] = mapped_column(Text)
    store_brand: Mapped[str | None] = mapped_column(Text)
    store_type: Mapped[str | None] = mapped_column(Text)
    city: Mapped[str | None] = mapped_column(Text)
    state: Mapped[str | None] = mapped_column(Text)
    country: Mapped[str | None] = mapped_column(Text)
    region: Mapped[str | None] = mapped_column(Text)
    latitude: Mapped[str | None] = mapped_column(Text)
    longitude: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[str | None] = mapped_column(Text)
    normalized_store_brand: Mapped[str | None] = mapped_column(Text)
    normalized_store_type: Mapped[str | None] = mapped_column(Text)
    normalized_city: Mapped[str | None] = mapped_column(Text)
    normalized_state: Mapped[str | None] = mapped_column(Text)
    normalized_country: Mapped[str | None] = mapped_column(Text)
    normalized_region: Mapped[str | None] = mapped_column(Text)
    validation_status: Mapped[str] = mapped_column(String(20), default="PENDING", nullable=False)
    errors: Mapped[list] = mapped_column(json_type, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class StagingUser(Base):
    __tablename__ = "staging_users"
    __table_args__ = (
        Index("idx_staging_users_job_id", "import_job_id"),
        Index("idx_staging_users_status", "import_job_id", "validation_status"),
        Index("idx_staging_users_username", "import_job_id", "username"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    import_job_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("import_jobs.id", ondelete="CASCADE"))
    row_number: Mapped[int] = mapped_column(nullable=False)
    username: Mapped[str | None] = mapped_column(Text)
    first_name: Mapped[str | None] = mapped_column(Text)
    last_name: Mapped[str | None] = mapped_column(Text)
    email: Mapped[str | None] = mapped_column(Text)
    user_type: Mapped[str | None] = mapped_column(Text)
    phone_number: Mapped[str | None] = mapped_column(Text)
    supervisor_username: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[str | None] = mapped_column(Text)
    validation_status: Mapped[str] = mapped_column(String(20), default="PENDING", nullable=False)
    errors: Mapped[list] = mapped_column(json_type, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class StagingPJP(Base):
    __tablename__ = "staging_pjp"
    __table_args__ = (
        Index("idx_staging_pjp_job_id", "import_job_id"),
        Index("idx_staging_pjp_status", "import_job_id", "validation_status"),
        Index("idx_staging_pjp_username", "import_job_id", "username"),
        Index("idx_staging_pjp_store_id", "import_job_id", "store_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    import_job_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("import_jobs.id", ondelete="CASCADE"))
    row_number: Mapped[int] = mapped_column(nullable=False)
    username: Mapped[str | None] = mapped_column(Text)
    store_id: Mapped[str | None] = mapped_column(Text)
    date: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[str | None] = mapped_column(Text)
    resolved_user_id: Mapped[int | None] = mapped_column()
    resolved_store_db_id: Mapped[int | None] = mapped_column()
    validation_status: Mapped[str] = mapped_column(String(20), default="PENDING", nullable=False)
    errors: Mapped[list] = mapped_column(json_type, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

