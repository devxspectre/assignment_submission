from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ImportJobStatus(BaseModel):
    job_id: UUID
    file_type: str
    status: str
    total_rows: int
    success_rows: int
    failed_rows: int
    started_at: datetime | None
    completed_at: datetime | None
    duration_seconds: float | None
    error_message: str | None = None

    model_config = ConfigDict(from_attributes=True)

