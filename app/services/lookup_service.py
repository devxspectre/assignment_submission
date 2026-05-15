from sqlalchemy.orm import Session

from app.models.lookup import City, Country, Region, State, StoreBrand, StoreType
from app.repositories.lookup_repository import bulk_get_or_create_lookup


def bulk_get_or_create_store_brands(db: Session, values: list[str]) -> dict[str, int]:
    return bulk_get_or_create_lookup(db, StoreBrand, values)


def bulk_get_or_create_store_types(db: Session, values: list[str]) -> dict[str, int]:
    return bulk_get_or_create_lookup(db, StoreType, values)


def bulk_get_or_create_cities(db: Session, values: list[str]) -> dict[str, int]:
    return bulk_get_or_create_lookup(db, City, values)


def bulk_get_or_create_states(db: Session, values: list[str]) -> dict[str, int]:
    return bulk_get_or_create_lookup(db, State, values)


def bulk_get_or_create_countries(db: Session, values: list[str]) -> dict[str, int]:
    return bulk_get_or_create_lookup(db, Country, values)


def bulk_get_or_create_regions(db: Session, values: list[str]) -> dict[str, int]:
    return bulk_get_or_create_lookup(db, Region, values)

