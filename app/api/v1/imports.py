import logging
from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.config import settings
from app.db import SessionLocal, get_db
from app import events
from app.repositories.import_job_repository import get_job
from app.schemas.import_job import ImportJobStatus
from app.schemas.responses import UploadResponse
from app.services.file_service import save_upload_file
from app.services.import_job_service import create_job, mark_queued
from app.services.pjp_ingestion_service import process_pjp_import
from app.services.report_service import generate_error_csv, get_errors
from app.services.store_ingestion_service import process_store_import
from app.services.user_ingestion_service import process_user_import

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/imports", tags=["imports"])


def _process_in_background(job_id: UUID) -> None:
    db = SessionLocal()
    try:
        job = get_job(db, job_id)
        logger.info(
            events.BACKGROUND_TASK_ACCEPTED,
            extra={"event": events.BACKGROUND_TASK_ACCEPTED, "job_id": str(job_id), "file_type": job.file_type},
        )
        if job.file_type == "stores":
            process_store_import(db, job_id)
        elif job.file_type == "users":
            process_user_import(db, job_id)
        elif job.file_type == "pjp":
            process_pjp_import(db, job_id)
        else:
            raise ValueError(f"Unsupported file type: {job.file_type}")
    finally:
        db.close()


def _enqueue(job_id: UUID, background_tasks: BackgroundTasks) -> None:
    if settings.use_celery:
        from app.workers.tasks import process_import_job

        task = process_import_job.delay(str(job_id))
        logger.info(events.CELERY_JOB_ENQUEUED, extra={"event": events.CELERY_JOB_ENQUEUED, "job_id": str(job_id), "task_id": task.id})
    else:
        background_tasks.add_task(_process_in_background, job_id)
        logger.info(events.BACKGROUND_TASK_ENQUEUED, extra={"event": events.BACKGROUND_TASK_ENQUEUED, "job_id": str(job_id)})


def _upload(file_type: str, file: UploadFile, background_tasks: BackgroundTasks, db: Session) -> UploadResponse:
    job_id = uuid4()
    logger.info(
        events.FILE_UPLOAD_REQUESTED,
        extra={"event": events.FILE_UPLOAD_REQUESTED, "job_id": str(job_id), "file_type": file_type, "upload_filename": getattr(file, "filename", None)},
    )

    # Nothing is persisted or queued until the raw file is fully stored in MinIO.
    saved = save_upload_file(file, job_id, file_type)

    job = create_job(db, file_type, saved.original_filename, saved.object_key, saved.file_hash, job_id=job_id)
    mark_queued(db, job.id)
    _enqueue(job.id, background_tasks)
    logger.info(
        events.FILE_UPLOADED,
        extra={"event": events.FILE_UPLOADED, "job_id": str(job.id), "file_type": file_type, "object_key": saved.object_key},
    )
    return UploadResponse(job_id=job.id, file_type=file_type, status="UPLOADED", message="File accepted. Ingestion started.")


@router.post("/stores", response_model=UploadResponse)
def upload_stores(file: UploadFile, background_tasks: BackgroundTasks, db: Session = Depends(get_db)) -> UploadResponse:
    return _upload("stores", file, background_tasks, db)


@router.post("/users", response_model=UploadResponse)
def upload_users(file: UploadFile, background_tasks: BackgroundTasks, db: Session = Depends(get_db)) -> UploadResponse:
    return _upload("users", file, background_tasks, db)


@router.post("/pjp", response_model=UploadResponse)
def upload_pjp(file: UploadFile, background_tasks: BackgroundTasks, db: Session = Depends(get_db)) -> UploadResponse:
    return _upload("pjp", file, background_tasks, db)


@router.get("/{job_id}", response_model=ImportJobStatus)
def get_import_status(job_id: UUID, db: Session = Depends(get_db)) -> ImportJobStatus:
    job = get_job(db, job_id)
    return ImportJobStatus(
        job_id=job.id,
        file_type=job.file_type,
        status=job.status,
        total_rows=job.total_rows,
        success_rows=job.success_rows,
        failed_rows=job.failed_rows,
        started_at=job.started_at,
        completed_at=job.completed_at,
        duration_seconds=job.duration_seconds,
        error_message=job.error_message,
    )


@router.get("/{job_id}/errors")
def get_import_errors(
    job_id: UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    return get_errors(db, job_id, page, page_size)


@router.get("/{job_id}/errors.csv")
def download_import_errors(job_id: UUID, db: Session = Depends(get_db)) -> Response:
    csv_text = generate_error_csv(db, job_id)
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{job_id}-errors.csv"'},
    )
