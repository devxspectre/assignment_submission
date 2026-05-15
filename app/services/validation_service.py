from app.validators.pjp_validator import validate_pjp_row
from app.validators.store_validator import validate_store_row
from app.validators.user_validator import validate_user_row


def validate_row(file_type: str, row: dict, row_number: int) -> dict:
    if file_type == "stores":
        return validate_store_row(row, row_number)
    if file_type == "users":
        return validate_user_row(row, row_number)
    if file_type == "pjp":
        return validate_pjp_row(row, row_number)
    raise ValueError(f"Unsupported file type: {file_type}")

