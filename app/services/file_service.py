import logging
import re
from hashlib import sha256
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException, UploadFile

from app import events
from app.config import settings
from app.services.object_storage_service import delete_raw_file, put_raw_file

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SavedFile:
    original_filename: str
    object_key: str
    file_hash: str


class UploadTooLargeError(ValueError):
    pass


class HashingLimitedReader:
    def __init__(self, raw, max_bytes: int) -> None:
        self.raw = raw
        self.max_bytes = max_bytes
        self.bytes_read = 0
        self._hash = sha256()

    def read(self, size: int = -1) -> bytes:
        chunk = self.raw.read(size)
        if not chunk:
            return chunk
        self.bytes_read += len(chunk)
        if self.bytes_read > self.max_bytes:
            raise UploadTooLargeError("File exceeds configured size limit")
        self._hash.update(chunk)
        return chunk

    @property
    def hexdigest(self) -> str:
        return self._hash.hexdigest()


def sanitize_filename(filename: str) -> str:
    name = Path(filename).name
    return re.sub(r"[^A-Za-z0-9._-]", "_", name) or "upload.csv"


def validate_csv_file(file: UploadFile) -> None:
    if not file or not file.filename:
        raise HTTPException(status_code=400, detail="File is missing")
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are accepted")


def save_upload_file(file: UploadFile, job_id: UUID, file_type: str) -> SavedFile:
    validate_csv_file(file)
    filename = sanitize_filename(file.filename or "upload.csv")
    object_key = f"{file_type}/{job_id}/{filename}"
    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    reader = HashingLimitedReader(file.file, max_bytes)
    logger.info(
        events.FILE_UPLOAD_STARTED,
        extra={"event": events.FILE_UPLOAD_STARTED, "job_id": str(job_id), "file_type": file_type, "upload_filename": filename, "object_key": object_key},
    )
    try:
        put_raw_file(object_key, reader)
    except UploadTooLargeError as exc:
        try:
            delete_raw_file(object_key)
        except Exception:
            pass
        logger.warning(
            events.FILE_UPLOAD_REJECTED,
            extra={
                "event": events.FILE_UPLOAD_REJECTED,
                "job_id": str(job_id),
                "file_type": file_type,
                "upload_filename": filename,
                "object_key": object_key,
                "bytes_read": reader.bytes_read,
                "error_type": type(exc).__name__,
                "error_message": str(exc),
            },
        )
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    if reader.bytes_read == 0:
        try:
            delete_raw_file(object_key)
        except Exception:
            pass
        logger.warning(
            events.FILE_UPLOAD_REJECTED,
            extra={
                "event": events.FILE_UPLOAD_REJECTED,
                "job_id": str(job_id),
                "file_type": file_type,
                "upload_filename": filename,
                "object_key": object_key,
                "bytes_read": reader.bytes_read,
                "error_message": "CSV file is empty",
            },
        )
        raise HTTPException(status_code=400, detail="CSV file is empty")
    logger.info(
        events.FILE_UPLOADED,
        extra={
            "event": events.FILE_UPLOADED,
            "job_id": str(job_id),
            "file_type": file_type,
            "upload_filename": filename,
            "object_key": object_key,
            "bytes_read": reader.bytes_read,
            "file_hash": reader.hexdigest,
        },
    )
    return SavedFile(filename, object_key, reader.hexdigest)


def save_local_file(path: Path, job_id: UUID, file_type: str) -> SavedFile:
    filename = sanitize_filename(path.name)
    object_key = f"{file_type}/{job_id}/{filename}"
    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    logger.info(
        events.FILE_UPLOAD_STARTED,
        extra={"event": events.FILE_UPLOAD_STARTED, "job_id": str(job_id), "file_type": file_type, "upload_filename": filename, "object_key": object_key},
    )
    with path.open("rb") as source:
        reader = HashingLimitedReader(source, max_bytes)
        try:
            put_raw_file(object_key, reader)
        except UploadTooLargeError:
            try:
                delete_raw_file(object_key)
            except Exception:
                pass
            logger.warning(
                events.FILE_UPLOAD_REJECTED,
                extra={
                    "event": events.FILE_UPLOAD_REJECTED,
                    "job_id": str(job_id),
                    "file_type": file_type,
                    "upload_filename": filename,
                    "object_key": object_key,
                    "bytes_read": reader.bytes_read,
                    "error_message": "File exceeds configured size limit",
                },
            )
            raise
    if reader.bytes_read == 0:
        try:
            delete_raw_file(object_key)
        except Exception:
            pass
        raise ValueError("CSV file is empty")
    logger.info(
        events.FILE_UPLOADED,
        extra={
            "event": events.FILE_UPLOADED,
            "job_id": str(job_id),
            "file_type": file_type,
            "upload_filename": filename,
            "object_key": object_key,
            "bytes_read": reader.bytes_read,
            "file_hash": reader.hexdigest,
        },
    )
    return SavedFile(filename, object_key, reader.hexdigest)
