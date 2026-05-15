import json
import logging
from datetime import datetime, timezone


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "service": "data-ingestion-service",
            "message": record.getMessage(),
        }
        for key in (
            "event",
            "job_id",
            "file_type",
            "status",
            "upload_filename",
            "object_key",
            "bucket",
            "bytes_read",
            "file_hash",
            "task_id",
            "retry_count",
            "chunk_number",
            "total_rows",
            "success_rows",
            "failed_rows",
            "duration_seconds",
            "error_type",
            "error_message",
        ):
            value = getattr(record, key, None)
            if value is not None:
                payload[key] = value
        return json.dumps(payload, default=str)


def configure_logging() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(logging.INFO)
