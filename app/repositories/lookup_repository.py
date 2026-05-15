from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.utils.normalizer import clean_display_name, normalize_lookup


def bulk_get_or_create_lookup(db: Session, model: type, values: list[str]) -> dict[str, int]:
    unique: dict[str, str] = {}
    for value in values:
        normalized = normalize_lookup(value)
        if normalized:
            unique[normalized] = clean_display_name(value)
    if not unique:
        return {}

    rows = [{"name": display, "normalized_name": normalized} for normalized, display in unique.items()]
    statement = pg_insert(model).values(rows).on_conflict_do_nothing(index_elements=["normalized_name"])
    db.execute(statement)
    result = db.execute(select(model.id, model.normalized_name).where(model.normalized_name.in_(unique.keys())))
    return {normalized_name: row_id for row_id, normalized_name in result}

