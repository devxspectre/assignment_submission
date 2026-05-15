from app.validators.common import (
    RowError,
    clean,
    parse_bool,
    validate_email,
    validate_max_length,
    validate_phone,
    validate_required,
)

ALLOWED_USER_TYPES = {1, 2, 3, 7}


def validate_user_row(row: dict, row_number: int) -> dict:
    errors: list[RowError] = []
    for column in ("username", "email"):
        error = validate_required(row.get(column), column, row_number)
        if error:
            errors.append(error)

    for column, max_length in (
        ("username", 150),
        ("first_name", 150),
        ("last_name", 150),
        ("email", 254),
        ("phone_number", 32),
    ):
        error = validate_max_length(row.get(column), max_length, column, row_number)
        if error:
            errors.append(error)

    if clean(row.get("email")):
        error = validate_email(row.get("email"), "email", row_number)
        if error:
            errors.append(error)

    error = validate_phone(row.get("phone_number"), "phone_number", row_number)
    if error:
        errors.append(error)

    raw_user_type = clean(row.get("user_type"))
    user_type = 1
    if raw_user_type:
        try:
            user_type = int(raw_user_type)
            if user_type not in ALLOWED_USER_TYPES:
                raise ValueError
        except ValueError:
            errors.append(
                RowError(row_number, "user_type", "INVALID_ENUM_VALUE", "user_type must be one of 1, 2, 3, 7", raw_user_type)
            )

    is_active, error = parse_bool(row.get("is_active"), default=True)
    if error:
        errors.append(RowError(row_number, "is_active", error.error_code, error.reason, clean(row.get("is_active"))))

    data = {
        "username": clean(row.get("username")),
        "first_name": clean(row.get("first_name")),
        "last_name": clean(row.get("last_name")),
        "email": clean(row.get("email")),
        "user_type": user_type,
        "phone_number": clean(row.get("phone_number")),
        "supervisor_username": clean(row.get("supervisor_username")),
        "is_active": is_active,
    }
    return {"is_valid": not errors, "data": data, "errors": [error.as_dict() for error in errors]}

