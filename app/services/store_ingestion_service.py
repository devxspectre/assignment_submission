import logging
from uuid import UUID

from sqlalchemy.orm import Session

from app import events
from app.config import settings
from app.repositories.error_repository import bulk_insert_errors
from app.repositories.import_job_repository import get_job
from app.repositories.store_repository import bulk_stage_stores, bulk_upsert_stores
from app.services import import_job_service, lookup_service
from app.services.csv_stream_service import FileRejectedError, stream_csv_chunks_from_handle, validate_headers_from_handle
from app.services.object_storage_service import open_raw_file_text
from app.utils.normalizer import normalize_lookup
from app.validators.store_validator import validate_store_row

logger = logging.getLogger(__name__)
REQUIRED_HEADERS = {"store_id", "name", "title"}


def _stage_row(job_id: UUID, row_number: int, row: dict, result: dict) -> dict:
    data = result["data"]
    return {
        "import_job_id": job_id,
        "row_number": row_number,
        "store_id": row.get("store_id"),
        "store_external_id": row.get("store_external_id"),
        "name": row.get("name"),
        "title": row.get("title"),
        "store_brand": row.get("store_brand"),
        "store_type": row.get("store_type"),
        "city": row.get("city"),
        "state": row.get("state"),
        "country": row.get("country"),
        "region": row.get("region"),
        "latitude": row.get("latitude"),
        "longitude": row.get("longitude"),
        "is_active": row.get("is_active"),
        "normalized_store_brand": data["normalized_store_brand"],
        "normalized_store_type": data["normalized_store_type"],
        "normalized_city": data["normalized_city"],
        "normalized_state": data["normalized_state"],
        "normalized_country": data["normalized_country"],
        "normalized_region": data["normalized_region"],
        "validation_status": "VALID" if result["is_valid"] else "INVALID",
        "errors": result["errors"],
    }


def process_store_import(db: Session, job_id: UUID) -> None:
    job = get_job(db, job_id)
    import_job_service.mark_processing(db, job_id)
    total = success = failed = 0
    seen_store_ids: set[str] = set()
    try:
        with open_raw_file_text(job.object_key) as handle:
            validate_headers_from_handle(handle, REQUIRED_HEADERS)
        with open_raw_file_text(job.object_key) as handle:
            chunks = stream_csv_chunks_from_handle(handle, settings.ingestion_chunk_size)
            for chunk_number, chunk in enumerate(chunks, start=1):
                stage_rows: list[dict] = []
                valid_rows: list[dict] = []
                errors: list[dict] = []
                for csv_row in chunk:
                    total += 1
                    result = validate_store_row(csv_row.data, csv_row.row_number)
                    store_id = result["data"]["store_id"]
                    if store_id:
                        if store_id in seen_store_ids:
                            result["is_valid"] = False
                            result["errors"].append(
                                {
                                    "row_number": csv_row.row_number,
                                    "column_name": "store_id",
                                    "error_code": "DUPLICATE_NATURAL_KEY",
                                    "reason": "Duplicate store_id appears in uploaded file",
                                    "raw_value": store_id,
                                }
                            )
                        seen_store_ids.add(store_id)
                    stage_rows.append(_stage_row(job_id, csv_row.row_number, csv_row.data, result))
                    errors.extend({**error, "import_job_id": job_id} for error in result["errors"])
                    if result["is_valid"]:
                        valid_rows.append(result["data"])
                    else:
                        failed += 1

                lookup_maps = {
                    "store_brand_id": lookup_service.bulk_get_or_create_store_brands(db, [row["store_brand"] for row in valid_rows]),
                    "store_type_id": lookup_service.bulk_get_or_create_store_types(db, [row["store_type"] for row in valid_rows]),
                    "city_id": lookup_service.bulk_get_or_create_cities(db, [row["city"] for row in valid_rows]),
                    "state_id": lookup_service.bulk_get_or_create_states(db, [row["state"] for row in valid_rows]),
                    "country_id": lookup_service.bulk_get_or_create_countries(db, [row["country"] for row in valid_rows]),
                    "region_id": lookup_service.bulk_get_or_create_regions(db, [row["region"] for row in valid_rows]),
                }
                final_rows = []
                for row in valid_rows:
                    final_rows.append(
                        {
                            "store_id": row["store_id"],
                            "store_external_id": row["store_external_id"],
                            "name": row["name"],
                            "title": row["title"],
                            "store_brand_id": lookup_maps["store_brand_id"].get(normalize_lookup(row["store_brand"])),
                            "store_type_id": lookup_maps["store_type_id"].get(normalize_lookup(row["store_type"])),
                            "city_id": lookup_maps["city_id"].get(normalize_lookup(row["city"])),
                            "state_id": lookup_maps["state_id"].get(normalize_lookup(row["state"])),
                            "country_id": lookup_maps["country_id"].get(normalize_lookup(row["country"])),
                            "region_id": lookup_maps["region_id"].get(normalize_lookup(row["region"])),
                            "latitude": row["latitude"],
                            "longitude": row["longitude"],
                            "is_active": row["is_active"],
                        }
                    )
                bulk_stage_stores(db, stage_rows)
                bulk_insert_errors(db, errors)
                bulk_upsert_stores(db, final_rows)
                success += len(final_rows)
                db.commit()
                logger.info(
                    events.CHUNK_PROCESSED,
                    extra={"event": events.CHUNK_PROCESSED, "job_id": str(job_id), "file_type": "stores", "chunk_number": chunk_number},
                )
        import_job_service.mark_completed(db, job_id, total, success, failed)
    except FileRejectedError as exc:
        db.rollback()
        import_job_service.mark_rejected(db, job_id, str(exc))
    except Exception as exc:
        db.rollback()
        import_job_service.mark_failed(db, job_id, str(exc))
        raise
