from uuid import UUID

from pydantic import BaseModel


class ImportErrorItem(BaseModel):
    row_number: int
    column_name: str | None
    error_code: str | None
    reason: str
    raw_value: str | None


class ImportErrorsResponse(BaseModel):
    job_id: UUID
    page: int
    page_size: int
    total_errors: int
    errors: list[ImportErrorItem]

