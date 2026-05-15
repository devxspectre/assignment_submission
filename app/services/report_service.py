import csv
from io import StringIO
from uuid import UUID

from sqlalchemy.orm import Session

from app.repositories.error_repository import get_errors as repo_get_errors
from app.repositories.error_repository import iter_errors
from app.schemas.errors import ImportErrorItem, ImportErrorsResponse
from app.utils.csv_safety import escape_csv_cell


def get_errors(db: Session, job_id: UUID, page: int, page_size: int) -> ImportErrorsResponse:
    total, rows = repo_get_errors(db, job_id, page, page_size)
    return ImportErrorsResponse(
        job_id=job_id,
        page=page,
        page_size=page_size,
        total_errors=total,
        errors=[
            ImportErrorItem(
                row_number=row.row_number,
                column_name=row.column_name,
                error_code=row.error_code,
                reason=row.reason,
                raw_value=row.raw_value,
            )
            for row in rows
        ],
    )


def generate_error_csv(db: Session, job_id: UUID) -> str:
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["row_number", "column_name", "error_code", "reason", "raw_value"])
    for error in iter_errors(db, job_id):
        writer.writerow(
            [
                error.row_number,
                escape_csv_cell(error.column_name),
                escape_csv_cell(error.error_code),
                escape_csv_cell(error.reason),
                escape_csv_cell(error.raw_value),
            ]
        )
    return output.getvalue()

