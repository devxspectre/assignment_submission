import argparse
import sys
import time
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db import SessionLocal
from app.repositories.import_job_repository import get_job
from app.services.file_service import save_local_file
from app.services.import_job_service import create_job, mark_queued
from app.services.store_ingestion_service import process_store_import


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["direct", "celery"], default="direct")
    parser.add_argument("--file", default="sample_data/stores_master_500k.csv")
    parser.add_argument("--timeout-seconds", type=int, default=300)
    args = parser.parse_args()

    db = SessionLocal()
    path = Path(args.file)
    job_id = uuid4()
    try:
        saved = save_local_file(path, job_id, "stores")
        create_job(db, "stores", saved.original_filename, saved.object_key, saved.file_hash, job_id=job_id)
        if args.mode == "celery":
            from app.workers.tasks import process_import_job

            mark_queued(db, job_id)
            process_import_job.delay(str(job_id))
            terminal = {"COMPLETED", "PARTIALLY_COMPLETED", "FAILED", "REJECTED"}
            deadline = time.time() + args.timeout_seconds
            while time.time() < deadline:
                db.expire_all()
                job = get_job(db, job_id)
                if job.status in terminal:
                    break
                time.sleep(5)
            else:
                job = get_job(db, job_id)
                print({"job_id": str(job_id), "status": job.status, "timeout": True})
                return
        else:
            process_store_import(db, job_id)
            job = get_job(db, job_id)

        print(
            {
                "job_id": str(job.id),
                "file": path.name,
                "status": job.status,
                "total_rows": job.total_rows,
                "success_rows": job.success_rows,
                "failed_rows": job.failed_rows,
                "duration_seconds": job.duration_seconds,
                "chunk_size": 10000,
                "processing": "async celery worker" if args.mode == "celery" else "direct worker service",
                "strategy": "streaming_csv + staging + bulk_upsert",
            }
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()
