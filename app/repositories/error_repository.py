from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.import_job import ImportError


def bulk_insert_errors(db: Session, errors: list[dict]) -> None:
    if errors:
        db.bulk_insert_mappings(ImportError, errors)


def get_errors(db: Session, job_id: UUID, page: int, page_size: int) -> tuple[int, list[ImportError]]:
    total = db.scalar(select(func.count()).select_from(ImportError).where(ImportError.import_job_id == job_id)) or 0
    rows = db.scalars(
        select(ImportError)
        .where(ImportError.import_job_id == job_id)
        .order_by(ImportError.row_number, ImportError.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return total, list(rows)


def iter_errors(db: Session, job_id: UUID) -> list[ImportError]:
    return list(
        db.scalars(
            select(ImportError)
            .where(ImportError.import_job_id == job_id)
            .order_by(ImportError.row_number, ImportError.id)
        ).all()
    )

