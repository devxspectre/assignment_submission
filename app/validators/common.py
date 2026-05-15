import re
from dataclasses import dataclass
from datetime import date, datetime


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^\+?[0-9\s().-]{7,32}$")
TRUE_VALUES = {"true", "1", "yes", "y", "active"}
FALSE_VALUES = {"false", "0", "no", "n", "inactive"}


@dataclass(frozen=True)
class RowError:
    row_number: int
    column_name: str | None
    error_code: str
    reason: str
    raw_value: str | None

    def as_dict(self) -> dict:
        return {
            "row_number": self.row_number,
            "column_name": self.column_name,
            "error_code": self.error_code,
            "reason": self.reason,
            "raw_value": self.raw_value,
        }


def clean(value: object) -> str:
    if value is None:
        return ""
    return str(value).strip()


def validate_required(value: object, column: str, row_number: int) -> RowError | None:
    if clean(value) == "":
        return RowError(row_number, column, "REQUIRED_FIELD_MISSING", f"{column} is required", clean(value) or None)
    return None


def validate_max_length(value: object, max_length: int, column: str, row_number: int) -> RowError | None:
    text = clean(value)
    if len(text) > max_length:
        return RowError(row_number, column, "MAX_LENGTH_EXCEEDED", f"{column} must be at most {max_length} characters", text)
    return None


def parse_bool(value: object, default: bool | None = None) -> tuple[bool | None, RowError | None]:
    text = clean(value)
    if text == "" and default is not None:
        return default, None
    lowered = text.lower()
    if lowered in TRUE_VALUES:
        return True, None
    if lowered in FALSE_VALUES:
        return False, None
    return None, RowError(0, None, "INVALID_BOOLEAN", "Value must be a valid boolean", text)


def parse_float(
    value: object, *, column: str, row_number: int, default: float, minimum: float, maximum: float
) -> tuple[float | None, RowError | None]:
    text = clean(value)
    if text == "":
        return default, None
    try:
        number = float(text)
    except ValueError:
        return None, RowError(row_number, column, "INVALID_FLOAT", f"{column} must be a number", text)
    if number < minimum or number > maximum:
        return None, RowError(row_number, column, "OUT_OF_RANGE", f"{column} must be between {minimum} and {maximum}", text)
    return number, None


def parse_date(value: object, *, column: str, row_number: int) -> tuple[date | None, RowError | None]:
    text = clean(value)
    if text == "":
        return None, RowError(row_number, column, "REQUIRED_FIELD_MISSING", f"{column} is required", None)
    try:
        return datetime.strptime(text, "%Y-%m-%d").date(), None
    except ValueError:
        return None, RowError(row_number, column, "INVALID_DATE", f"{column} must use YYYY-MM-DD", text)


def validate_email(value: object, column: str, row_number: int) -> RowError | None:
    text = clean(value)
    if not EMAIL_RE.match(text):
        return RowError(row_number, column, "INVALID_EMAIL", "Invalid email format", text)
    return None


def validate_phone(value: object, column: str, row_number: int) -> RowError | None:
    text = clean(value)
    if text and not PHONE_RE.match(text):
        return RowError(row_number, column, "INVALID_PHONE", "Invalid phone format", text)
    return None

