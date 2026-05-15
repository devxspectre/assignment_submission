from uuid import UUID

from sqlalchemy.orm import Session

from app.config import settings
from app.repositories.error_repository import bulk_insert_errors
from app.repositories.import_job_repository import get_job
from app.repositories.user_repository import bulk_stage_users, bulk_update_supervisors, bulk_upsert_users, get_user_id_map
from app.services import import_job_service
from app.services.csv_stream_service import FileRejectedError, stream_csv_chunks_from_handle, validate_headers_from_handle
from app.services.object_storage_service import open_raw_file_text
from app.validators.user_validator import validate_user_row

REQUIRED_HEADERS = {"username", "email"}


def process_user_import(db: Session, job_id: UUID) -> None:
    job = get_job(db, job_id)
    import_job_service.mark_processing(db, job_id)
    total = success = failed = 0
    seen_usernames: set[str] = set()
    supervisor_requests: list[dict] = []
    try:
        with open_raw_file_text(job.object_key) as handle:
            validate_headers_from_handle(handle, REQUIRED_HEADERS)
        with open_raw_file_text(job.object_key) as handle:
            for chunk in stream_csv_chunks_from_handle(handle, settings.ingestion_chunk_size):
                stage_rows: list[dict] = []
                final_rows: list[dict] = []
                errors: list[dict] = []
                for csv_row in chunk:
                    total += 1
                    result = validate_user_row(csv_row.data, csv_row.row_number)
                    username = result["data"]["username"]
                    if username:
                        if username in seen_usernames:
                            result["is_valid"] = False
                            result["errors"].append(
                                {
                                    "row_number": csv_row.row_number,
                                    "column_name": "username",
                                    "error_code": "DUPLICATE_NATURAL_KEY",
                                    "reason": "Duplicate username appears in uploaded file",
                                    "raw_value": username,
                                }
                            )
                        seen_usernames.add(username)
                    stage_rows.append(
                        {
                            "import_job_id": job_id,
                            "row_number": csv_row.row_number,
                            **{
                                key: csv_row.data.get(key)
                                for key in (
                                    "username",
                                    "first_name",
                                    "last_name",
                                    "email",
                                    "user_type",
                                    "phone_number",
                                    "supervisor_username",
                                    "is_active",
                                )
                            },
                            "validation_status": "VALID" if result["is_valid"] else "INVALID",
                            "errors": result["errors"],
                        }
                    )
                    errors.extend({**error, "import_job_id": job_id} for error in result["errors"])
                    if result["is_valid"]:
                        data = result["data"]
                        final_rows.append(
                            {
                                "username": data["username"],
                                "first_name": data["first_name"],
                                "last_name": data["last_name"],
                                "email": data["email"],
                                "user_type": data["user_type"],
                                "phone_number": data["phone_number"],
                                "is_active": data["is_active"],
                                "supervisor_id": None,
                            }
                        )
                        if data["supervisor_username"]:
                            supervisor_requests.append(
                                {
                                    "row_number": csv_row.row_number,
                                    "username": data["username"],
                                    "supervisor_username": data["supervisor_username"],
                                }
                            )
                        success += 1
                    else:
                        failed += 1
                bulk_stage_users(db, stage_rows)
                bulk_insert_errors(db, errors)
                bulk_upsert_users(db, final_rows)
                db.commit()

        if supervisor_requests:
            usernames = {item["username"] for item in supervisor_requests} | {item["supervisor_username"] for item in supervisor_requests}
            user_map = get_user_id_map(db, usernames)
            updates: list[dict] = []
            supervisor_errors: list[dict] = []
            rows_with_supervisor_errors: set[int] = set()
            for item in supervisor_requests:
                user_id = user_map.get(item["username"])
                supervisor_id = user_map.get(item["supervisor_username"])
                if user_id and supervisor_id:
                    updates.append({"user_id": user_id, "supervisor_id": supervisor_id})
                else:
                    rows_with_supervisor_errors.add(item["row_number"])
                    supervisor_errors.append(
                        {
                            "import_job_id": job_id,
                            "row_number": item["row_number"],
                            "column_name": "supervisor_username",
                            "error_code": "REFERENCE_NOT_FOUND",
                            "reason": "supervisor_username does not resolve to an existing user",
                            "raw_value": item["supervisor_username"],
                        }
                    )
            bulk_update_supervisors(db, updates)
            bulk_insert_errors(db, supervisor_errors)
            db.commit()
            success -= len(rows_with_supervisor_errors)
            failed += len(rows_with_supervisor_errors)
        import_job_service.mark_completed(db, job_id, total, success, failed)
    except FileRejectedError as exc:
        db.rollback()
        import_job_service.mark_rejected(db, job_id, str(exc))
    except Exception as exc:
        db.rollback()
        import_job_service.mark_failed(db, job_id, str(exc))
        raise
