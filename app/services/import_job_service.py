import logging
from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from app import events
from app.models.import_job import ImportJob
from app.repositories import import_job_repository
from app.utils.time import duration_seconds

logger = logging.getLogger(__name__)


def create_job(db: Session, file_type: str, filename: str, object_key: str, file_hash: str, job_id: UUID | None = None) -> ImportJob:
    job = ImportJob(
        id=job_id or uuid4(),
        file_type=file_type,
        original_filename=filename,
        object_key=object_key,
        file_hash=file_hash,
        status="UPLOADED",
    )
    created = import_job_repository.add_job(db, job)
    logger.info(
        events.IMPORT_JOB_CREATED,
        extra={
            "event": events.IMPORT_JOB_CREATED,
            "job_id": str(created.id),
            "file_type": file_type,
            "status": created.status,
            "upload_filename": filename,
            "object_key": object_key,
            "file_hash": file_hash,
        },
    )
    return created


def mark_queued(db: Session, job_id: UUID) -> ImportJob:
    job = import_job_repository.update_status(db, job_id, "QUEUED")
    logger.info(events.IMPORT_JOB_QUEUED, extra={"event": events.IMPORT_JOB_QUEUED, "job_id": str(job_id), "file_type": job.file_type, "status": job.status})
    return job


def mark_processing(db: Session, job_id: UUID) -> ImportJob:
    job = import_job_repository.update_status(db, job_id, "PROCESSING", started_at=datetime.utcnow())
    logger.info(
        events.IMPORT_JOB_PROCESSING_STARTED,
        extra={"event": events.IMPORT_JOB_PROCESSING_STARTED, "job_id": str(job_id), "file_type": job.file_type, "status": job.status},
    )
    return job


def mark_completed(db: Session, job_id: UUID, total: int, success: int, failed: int) -> ImportJob:
    completed_at = datetime.utcnow()
    job = import_job_repository.get_job(db, job_id)
    duration = duration_seconds(job.started_at or completed_at, completed_at)
    job.status = "COMPLETED" if failed == 0 else "PARTIALLY_COMPLETED"
    job.total_rows = total
    job.success_rows = success
    job.failed_rows = failed
    job.completed_at = completed_at
    job.duration_seconds = duration
    job.modified_at = completed_at
    db.commit()
    db.refresh(job)
    logger.info(
        events.IMPORT_JOB_COMPLETED,
        extra={
            "event": events.IMPORT_JOB_COMPLETED,
            "job_id": str(job_id),
            "file_type": job.file_type,
            "status": job.status,
            "total_rows": total,
            "success_rows": success,
            "failed_rows": failed,
            "duration_seconds": duration,
        },
    )
    return job


def mark_failed(db: Session, job_id: UUID, error_message: str) -> ImportJob:
    job = import_job_repository.update_status(db, job_id, "FAILED", completed_at=datetime.utcnow(), error_message=error_message)
    logger.error(
        events.IMPORT_JOB_FAILED,
        extra={"event": events.IMPORT_JOB_FAILED, "job_id": str(job_id), "file_type": job.file_type, "status": job.status, "error_message": error_message},
    )
    return job


def mark_rejected(db: Session, job_id: UUID, error_message: str) -> ImportJob:
    job = import_job_repository.update_status(db, job_id, "REJECTED", completed_at=datetime.utcnow(), error_message=error_message)
    logger.warning(
        events.IMPORT_JOB_REJECTED,
        extra={"event": events.IMPORT_JOB_REJECTED, "job_id": str(job_id), "file_type": job.file_type, "status": job.status, "error_message": error_message},
    )
    return job
