from uuid import UUID

from sqlalchemy.orm import Session

from app.config import settings
from app.repositories.error_repository import bulk_insert_errors
from app.repositories.import_job_repository import get_job
from app.repositories.pjp_repository import bulk_stage_pjp, bulk_upsert_pjp
from app.repositories.store_repository import get_store_id_map
from app.repositories.user_repository import get_user_id_map
from app.services import import_job_service
from app.services.csv_stream_service import FileRejectedError, stream_csv_chunks_from_handle, validate_headers_from_handle
from app.services.object_storage_service import open_raw_file_text
from app.validators.pjp_validator import validate_pjp_row

REQUIRED_HEADERS = {"username", "store_id", "date"}


def process_pjp_import(db: Session, job_id: UUID) -> None:
    job = get_job(db, job_id)
    import_job_service.mark_processing(db, job_id)
    total = success = failed = 0
    seen_mappings: set[tuple[str, str, object]] = set()
    try:
        with open_raw_file_text(job.object_key) as handle:
            validate_headers_from_handle(handle, REQUIRED_HEADERS)
        with open_raw_file_text(job.object_key) as handle:
            for chunk in stream_csv_chunks_from_handle(handle, settings.ingestion_chunk_size):
                row_results = [(csv_row, validate_pjp_row(csv_row.data, csv_row.row_number)) for csv_row in chunk]
                user_map = get_user_id_map(db, {result["data"]["username"] for _, result in row_results if result["data"]["username"]})
                store_map = get_store_id_map(db, {result["data"]["store_id"] for _, result in row_results if result["data"]["store_id"]})
                stage_rows: list[dict] = []
                final_rows: list[dict] = []
                errors: list[dict] = []
                for csv_row, result in row_results:
                    total += 1
                    data = result["data"]
                    user_id = user_map.get(data["username"])
                    store_db_id = store_map.get(data["store_id"])
                    if result["is_valid"] and user_id is None:
                        result["is_valid"] = False
                        result["errors"].append(
                            {
                                "row_number": csv_row.row_number,
                                "column_name": "username",
                                "error_code": "REFERENCE_NOT_FOUND",
                                "reason": "username does not exist in users table",
                                "raw_value": data["username"],
                            }
                        )
                    if result["is_valid"] and store_db_id is None:
                        result["is_valid"] = False
                        result["errors"].append(
                            {
                                "row_number": csv_row.row_number,
                                "column_name": "store_id",
                                "error_code": "REFERENCE_NOT_FOUND",
                                "reason": "store_id does not exist in stores table",
                                "raw_value": data["store_id"],
                            }
                        )
                    mapping_key = (data["username"], data["store_id"], data["date"])
                    if result["is_valid"] and mapping_key in seen_mappings:
                        result["is_valid"] = False
                        result["errors"].append(
                            {
                                "row_number": csv_row.row_number,
                                "column_name": "username",
                                "error_code": "DUPLICATE_MAPPING",
                                "reason": "Duplicate user_id + store_id + date appears in uploaded file",
                                "raw_value": f"{data['username']}|{data['store_id']}|{data['date']}",
                            }
                        )
                    if result["is_valid"]:
                        seen_mappings.add(mapping_key)
                    stage_rows.append(
                        {
                            "import_job_id": job_id,
                            "row_number": csv_row.row_number,
                            "username": csv_row.data.get("username"),
                            "store_id": csv_row.data.get("store_id"),
                            "date": csv_row.data.get("date"),
                            "is_active": csv_row.data.get("is_active"),
                            "resolved_user_id": user_id,
                            "resolved_store_db_id": store_db_id,
                            "validation_status": "VALID" if result["is_valid"] else "INVALID",
                            "errors": result["errors"],
                        }
                    )
                    errors.extend({**error, "import_job_id": job_id} for error in result["errors"])
                    if result["is_valid"]:
                        final_rows.append({"user_id": user_id, "store_id": store_db_id, "date": data["date"], "is_active": data["is_active"]})
                    else:
                        failed += 1
                bulk_stage_pjp(db, stage_rows)
                bulk_insert_errors(db, errors)
                bulk_upsert_pjp(db, final_rows)
                success += len(final_rows)
                db.commit()
        import_job_service.mark_completed(db, job_id, total, success, failed)
    except FileRejectedError as exc:
        db.rollback()
        import_job_service.mark_rejected(db, job_id, str(exc))
    except Exception as exc:
        db.rollback()
        import_job_service.mark_failed(db, job_id, str(exc))
        raise
