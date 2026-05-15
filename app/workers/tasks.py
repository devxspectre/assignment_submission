import logging
from uuid import UUID

from app import events
from app.db import SessionLocal
from app.services.pjp_ingestion_service import process_pjp_import
from app.services.store_ingestion_service import process_store_import
from app.services.user_ingestion_service import process_user_import
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(bind=True, max_retries=3)
def process_import_job(self, job_id: str) -> None:
    db = SessionLocal()
    parsed_id = UUID(job_id)
    try:
        from app.repositories.import_job_repository import get_job

        job = get_job(db, parsed_id)
        logger.info(
            events.WORKER_JOB_ACCEPTED,
            extra={
                "event": events.WORKER_JOB_ACCEPTED,
                "job_id": str(parsed_id),
                "file_type": job.file_type,
                "task_id": self.request.id,
                "retry_count": self.request.retries,
                "object_key": job.object_key,
            },
        )
        if job.file_type == "stores":
            process_store_import(db, parsed_id)
        elif job.file_type == "users":
            process_user_import(db, parsed_id)
        elif job.file_type == "pjp":
            process_pjp_import(db, parsed_id)
        else:
            raise ValueError(f"Unsupported file type: {job.file_type}")
        logger.info(
            events.WORKER_JOB_FINISHED,
            extra={
                "event": events.WORKER_JOB_FINISHED,
                "job_id": str(parsed_id),
                "file_type": job.file_type,
                "task_id": self.request.id,
                "retry_count": self.request.retries,
            },
        )
    except Exception as exc:
        logger.exception(
            events.WORKER_JOB_ERROR,
            extra={
                "event": events.WORKER_JOB_ERROR,
                "job_id": str(parsed_id),
                "task_id": self.request.id,
                "retry_count": self.request.retries,
                "error_type": type(exc).__name__,
                "error_message": str(exc),
            },
        )
        raise self.retry(exc=exc)
    finally:
        db.close()
