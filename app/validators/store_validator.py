from app.utils.normalizer import clean_display_name, normalize_lookup
from app.validators.common import RowError, clean, parse_bool, parse_float, validate_max_length, validate_required


def validate_store_row(row: dict, row_number: int) -> dict:
    errors: list[RowError] = []
    for column in ("store_id", "name", "title"):
        error = validate_required(row.get(column), column, row_number)
        if error:
            errors.append(error)

    for column in (
        "store_id",
        "store_external_id",
        "name",
        "title",
        "store_brand",
        "store_type",
        "city",
        "state",
        "country",
        "region",
    ):
        error = validate_max_length(row.get(column), 255, column, row_number)
        if error:
            errors.append(error)

    latitude, error = parse_float(row.get("latitude"), column="latitude", row_number=row_number, default=0.0, minimum=-90, maximum=90)
    if error:
        errors.append(error)
    longitude, error = parse_float(row.get("longitude"), column="longitude", row_number=row_number, default=0.0, minimum=-180, maximum=180)
    if error:
        errors.append(error)
    is_active, error = parse_bool(row.get("is_active"), default=True)
    if error:
        errors.append(RowError(row_number, "is_active", error.error_code, error.reason, clean(row.get("is_active"))))

    data = {
        "store_id": clean(row.get("store_id")),
        "store_external_id": clean(row.get("store_external_id")),
        "name": clean(row.get("name")),
        "title": clean(row.get("title")),
        "store_brand": clean_display_name(row.get("store_brand")),
        "store_type": clean_display_name(row.get("store_type")),
        "city": clean_display_name(row.get("city")),
        "state": clean_display_name(row.get("state")),
        "country": clean_display_name(row.get("country")),
        "region": clean_display_name(row.get("region")),
        "normalized_store_brand": normalize_lookup(row.get("store_brand")),
        "normalized_store_type": normalize_lookup(row.get("store_type")),
        "normalized_city": normalize_lookup(row.get("city")),
        "normalized_state": normalize_lookup(row.get("state")),
        "normalized_country": normalize_lookup(row.get("country")),
        "normalized_region": normalize_lookup(row.get("region")),
        "latitude": latitude,
        "longitude": longitude,
        "is_active": is_active,
    }
    return {"is_valid": not errors, "data": data, "errors": [error.as_dict() for error in errors]}

