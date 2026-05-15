from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.models.pjp import PermanentJourneyPlan
from app.models.staging import StagingPJP

UPSERT_BATCH_SIZE = 10_000


def _batches(rows: list[dict], size: int):
    for index in range(0, len(rows), size):
        yield rows[index : index + size]


def bulk_stage_pjp(db: Session, rows: list[dict]) -> None:
    if rows:
        db.bulk_insert_mappings(StagingPJP, rows)


def bulk_upsert_pjp(db: Session, rows: list[dict]) -> None:
    if not rows:
        return
    for batch in _batches(rows, UPSERT_BATCH_SIZE):
        statement = pg_insert(PermanentJourneyPlan).values(batch)
        excluded = statement.excluded
        statement = statement.on_conflict_do_update(
            constraint="uq_pjp_user_store_date",
            set_={"is_active": excluded.is_active, "modified_on": text("CURRENT_TIMESTAMP")},
        )
        db.execute(statement)
