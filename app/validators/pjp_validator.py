from app.validators.common import RowError, clean, parse_bool, parse_date, validate_required


def validate_pjp_row(row: dict, row_number: int) -> dict:
    errors: list[RowError] = []
    for column in ("username", "store_id", "date"):
        error = validate_required(row.get(column), column, row_number)
        if error:
            errors.append(error)

    parsed_date, error = parse_date(row.get("date"), column="date", row_number=row_number)
    if error:
        errors.append(error)

    is_active, error = parse_bool(row.get("is_active"), default=True)
    if error:
        errors.append(RowError(row_number, "is_active", error.error_code, error.reason, clean(row.get("is_active"))))

    data = {
        "username": clean(row.get("username")),
        "store_id": clean(row.get("store_id")),
        "date": parsed_date,
        "is_active": is_active,
    }
    return {"is_valid": not errors, "data": data, "errors": [error.as_dict() for error in errors]}

