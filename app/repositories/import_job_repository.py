from datetime import datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.import_job import ImportJob


def get_job(db: Session, job_id: UUID) -> ImportJob:
    job = db.get(ImportJob, job_id)
    if job is None:
        raise ValueError(f"Import job {job_id} not found")
    return job


def add_job(db: Session, job: ImportJob) -> ImportJob:
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def update_status(
    db: Session,
    job_id: UUID,
    status: str,
    *,
    started_at: datetime | None = None,
    completed_at: datetime | None = None,
    error_message: str | None = None,
) -> ImportJob:
    job = get_job(db, job_id)
    job.status = status
    job.modified_at = datetime.utcnow()
    if started_at is not None:
        job.started_at = started_at
    if completed_at is not None:
        job.completed_at = completed_at
    if error_message is not None:
        job.error_message = error_message
    db.commit()
    db.refresh(job)
    return job


def update_counters(db: Session, job_id: UUID, total: int, success: int, failed: int, duration: float | None = None) -> ImportJob:
    job = get_job(db, job_id)
    job.total_rows = total
    job.success_rows = success
    job.failed_rows = failed
    if duration is not None:
        job.duration_seconds = duration
    job.modified_at = datetime.utcnow()
    db.commit()
    db.refresh(job)
    return job

