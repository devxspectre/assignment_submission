import logging
from codecs import getincrementaldecoder
from collections.abc import Iterator
from contextlib import contextmanager

from app import events
from app.config import settings

logger = logging.getLogger(__name__)


def _client():
    from minio import Minio

    return Minio(
        settings.minio_endpoint,
        access_key=settings.minio_access_key,
        secret_key=settings.minio_secret_key,
        secure=settings.minio_secure,
    )


def ensure_raw_bucket() -> None:
    client = _client()
    if not client.bucket_exists(settings.minio_bucket):
        client.make_bucket(settings.minio_bucket)
        logger.info(events.MINIO_BUCKET_CREATED, extra={"event": events.MINIO_BUCKET_CREATED, "bucket": settings.minio_bucket})


def put_raw_file(object_key: str, data, part_size: int = 10 * 1024 * 1024) -> None:
    ensure_raw_bucket()
    logger.info(events.MINIO_OBJECT_PUT_STARTED, extra={"event": events.MINIO_OBJECT_PUT_STARTED, "bucket": settings.minio_bucket, "object_key": object_key})
    _client().put_object(settings.minio_bucket, object_key, data, length=-1, part_size=part_size)
    logger.info(events.MINIO_OBJECT_PUT_COMPLETED, extra={"event": events.MINIO_OBJECT_PUT_COMPLETED, "bucket": settings.minio_bucket, "object_key": object_key})


def delete_raw_file(object_key: str) -> None:
    _client().remove_object(settings.minio_bucket, object_key)
    logger.info(events.MINIO_OBJECT_DELETED, extra={"event": events.MINIO_OBJECT_DELETED, "bucket": settings.minio_bucket, "object_key": object_key})


def _iter_decoded_lines(response, chunk_size: int = 1024 * 1024) -> Iterator[str]:
    decoder = getincrementaldecoder("utf-8-sig")()
    pending = ""
    for chunk in response.stream(chunk_size):
        pending += decoder.decode(chunk)
        lines = pending.splitlines(keepends=True)
        if lines and not lines[-1].endswith(("\n", "\r")):
            pending = lines.pop()
        else:
            pending = ""
        yield from lines
    pending += decoder.decode(b"", final=True)
    if pending:
        yield pending


@contextmanager
def open_raw_file_text(object_key: str) -> Iterator[Iterator[str]]:
    logger.info(events.MINIO_OBJECT_GET_STARTED, extra={"event": events.MINIO_OBJECT_GET_STARTED, "bucket": settings.minio_bucket, "object_key": object_key})
    response = _client().get_object(settings.minio_bucket, object_key)
    try:
        yield _iter_decoded_lines(response)
    finally:
        response.close()
        response.release_conn()
        logger.info(events.MINIO_OBJECT_GET_CLOSED, extra={"event": events.MINIO_OBJECT_GET_CLOSED, "bucket": settings.minio_bucket, "object_key": object_key})
