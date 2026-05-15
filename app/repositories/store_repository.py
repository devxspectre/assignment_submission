from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.models.staging import StagingStore
from app.models.store import Store

UPSERT_BATCH_SIZE = 4_000


def _batches(rows: list[dict], size: int):
    for index in range(0, len(rows), size):
        yield rows[index : index + size]


def bulk_stage_stores(db: Session, rows: list[dict]) -> None:
    if rows:
        db.bulk_insert_mappings(StagingStore, rows)


def bulk_upsert_stores(db: Session, rows: list[dict]) -> None:
    if not rows:
        return
    for batch in _batches(rows, UPSERT_BATCH_SIZE):
        statement = pg_insert(Store).values(batch)
        excluded = statement.excluded
        statement = statement.on_conflict_do_update(
            index_elements=["store_id"],
            set_={
                "store_external_id": excluded.store_external_id,
                "name": excluded.name,
                "title": excluded.title,
                "store_brand_id": excluded.store_brand_id,
                "store_type_id": excluded.store_type_id,
                "city_id": excluded.city_id,
                "state_id": excluded.state_id,
                "country_id": excluded.country_id,
                "region_id": excluded.region_id,
                "latitude": excluded.latitude,
                "longitude": excluded.longitude,
                "is_active": excluded.is_active,
                "modified_on": text("CURRENT_TIMESTAMP"),
            },
        )
        db.execute(statement)


def get_store_id_map(db: Session, store_ids: set[str]) -> dict[str, int]:
    if not store_ids:
        return {}
    return {store_id: row_id for row_id, store_id in db.execute(select(Store.id, Store.store_id).where(Store.store_id.in_(store_ids)))}
