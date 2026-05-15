from sqlalchemy import select, text, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.models.staging import StagingUser
from app.models.user import User

UPSERT_BATCH_SIZE = 6_000


def _batches(rows: list[dict], size: int):
    for index in range(0, len(rows), size):
        yield rows[index : index + size]


def bulk_stage_users(db: Session, rows: list[dict]) -> None:
    if rows:
        db.bulk_insert_mappings(StagingUser, rows)


def bulk_upsert_users(db: Session, rows: list[dict]) -> None:
    if not rows:
        return
    for batch in _batches(rows, UPSERT_BATCH_SIZE):
        statement = pg_insert(User).values(batch)
        excluded = statement.excluded
        statement = statement.on_conflict_do_update(
            index_elements=["username"],
            set_={
                "first_name": excluded.first_name,
                "last_name": excluded.last_name,
                "email": excluded.email,
                "user_type": excluded.user_type,
                "phone_number": excluded.phone_number,
                "is_active": excluded.is_active,
                "modified_on": text("CURRENT_TIMESTAMP"),
            },
        )
        db.execute(statement)


def get_user_id_map(db: Session, usernames: set[str]) -> dict[str, int]:
    if not usernames:
        return {}
    return {username: row_id for row_id, username in db.execute(select(User.id, User.username).where(User.username.in_(usernames)))}


def bulk_update_supervisors(db: Session, updates: list[dict]) -> None:
    for item in updates:
        db.execute(update(User).where(User.id == item["user_id"]).values(supervisor_id=item["supervisor_id"]))
