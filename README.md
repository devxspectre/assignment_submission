# Enterprise Data Ingestion Service

FastAPI service for staged CSV ingestion of store master, user master, and PJP mapping files. upload files, create import jobs, stream rows in chunks, stage raw values, validate row-level data, bulk resolve lookups, bulk upsert final tables, and expose status/error report APIs.

## Stack

- FastAPI
- Python 3.11+
- SQLAlchemy 2.x
- Alembic
- PostgreSQL
- MinIO
- Celery
- Redis
- Docker Compose
- uv

## Setup

```bash
uv sync
cp .env.example .env
docker compose up -d postgres redis minio
uv run alembic upgrade head
```

Start the API:

```bash
uv run uvicorn app.main:app --reload
```

Start the worker:

```bash
uv run celery -A app.workers.celery_app.celery_app worker --loglevel=info
```

For local single-process set `USE_CELERY=false` in `.env`; uploads will use FastAPI background tasks instead of Redis/Celery.

## Environment

- `DATABASE_URL`: PostgreSQL SQLAlchemy URL
- `REDIS_URL`: Celery broker/backend URL
- `INGESTION_CHUNK_SIZE`: default `10000`
- `MAX_UPLOAD_SIZE_MB`: upload limit
- `USE_CELERY`: queue imports through Celery when true
- `MINIO_ENDPOINT`: MinIO/S3-compatible endpoint
- `MINIO_ACCESS_KEY`: MinIO access key
- `MINIO_SECRET_KEY`: MinIO secret key
- `MINIO_SECURE`: use HTTPS for MinIO when true
- `MINIO_BUCKET`: raw upload bucket, default `ingestion-raw-files`

## API Examples

```bash
curl -X POST "http://localhost:8000/api/v1/imports/stores" -F "file=@sample_data/stores_master.csv"
curl -X POST "http://localhost:8000/api/v1/imports/users" -F "file=@sample_data/users_master.csv"
curl -X POST "http://localhost:8000/api/v1/imports/pjp" -F "file=@sample_data/store_user_mapping.csv"
curl "http://localhost:8000/api/v1/imports/{job_id}"
curl "http://localhost:8000/api/v1/imports/{job_id}/errors?page=1&page_size=100"
curl -o errors.csv "http://localhost:8000/api/v1/imports/{job_id}/errors.csv"
```

## Architecture Summary

Raw CSV rows are never written directly into business tables. Each import creates an `import_jobs` row, stores the file in the MinIO bucket `ingestion-raw-files`, records the raw file `object_key`, streams rows through `csv.DictReader`, writes raw data to staging tables, validates rows, records `import_errors`, then bulk upserts valid rows into final tables.

File-level failures mark jobs `REJECTED`. Row-level failures are skipped and reported. Valid rows continue processing, so large uploads can complete partially with clear error reports.

## Engineering Rationale

The main goal was to build this as a real ingestion pipeline, not as a simple CSV upload endpoint. A direct CSV-to-table insert is easy to write, but it is risky at scale because bad rows can corrupt business tables before the system has a chance to validate them. I used the safer pattern below:

```txt
CSV upload
  -> import job
  -> MinIO raw object
  -> import_jobs.object_key
  -> worker streams chunks from MinIO
  -> staging tables
  -> row validation
  -> lookup/reference resolution
  -> bulk upsert into final tables
  -> error reports
```

### API and Worker Architecture

The upload API only accepts the file, saves it, creates an `import_jobs` row, and queues processing. It does not parse or ingest the CSV inside the HTTP request. This keeps the API responsive and avoids request timeouts for large files.

I used Celery with Redis for the async worker because a 500K-row import is a background job, not a normal request-response operation. FastAPI `BackgroundTasks` would be simpler, and the code supports it through `USE_CELERY=false`, but Celery is a better production-style option because it gives a real worker process, retry behavior, and separation between API traffic and ingestion work.

### Database Choice

PostgreSQL was used because this workload needs strong constraints, foreign keys, transactions, staging tables, indexes, and `ON CONFLICT` upserts. A document store or flat-file approach would make validation and idempotency harder.

SQLAlchemy is used for schema and normal database access, while PostgreSQL-specific insert statements are used for bulk upserts. This is intentional: row-by-row ORM writes are too slow for 500K rows, but SQLAlchemy still keeps the code structured and maintainable.

### Schema Decisions

The final business tables use natural keys for idempotency:

- `stores.store_id`
- `users.username`
- `permanent_journey_plans.user_id + store_id + date`

This means the same file can be uploaded again safely. Existing stores/users/PJP rows are updated instead of duplicated.

Lookup tables such as cities, states, countries, regions, store brands, and store types have both `name` and `normalized_name`. The display name preserves a clean human-readable value, while `normalized_name` prevents duplicates like `Bangalore`, ` bangalore `, and `BANGALORE`. I did not merge semantic aliases like `Bangalore` and `Bengaluru` because that requires business-specific alias rules and automatic merging could corrupt data.

Staging tables intentionally store raw values as text. This is important because invalid CSV values should be captured and reported as row-level errors. If staging columns were strongly typed, the database could reject bad rows before the application had a chance to produce a useful error report.

### Validation and Failure Policy

I used a hybrid failure policy:

- File-level problems reject the whole file.
- Row-level problems skip only that row and write errors to `import_errors`.

File-level problems include missing files, empty CSVs, duplicate headers, missing required headers, bad encoding, and parse failures. In these cases the system cannot trust the shape of the file.

Row-level problems include invalid email, invalid phone, invalid boolean, invalid latitude/longitude, duplicate natural keys inside the upload, missing user/store references, and invalid dates. For large files, rejecting all 500K rows because a few rows are bad is operationally painful, so valid rows are still ingested.

### Chunking and Transactions

The ingestion chunk size is `10000` rows. This gives a good balance between memory usage, database round trips, and transaction size. The system does not load the full CSV into memory.

Each chunk is committed separately. A single giant transaction for 500K rows would hold locks for too long and would be expensive to roll back. Chunk-level commits mean a job can be partially completed if something unexpected happens, but idempotent upserts make retrying safe.

### Lookup Resolution

Lookups are not resolved row by row. That would create thousands or millions of repeated `SELECT` and `INSERT` statements. Instead, each chunk collects unique lookup values, bulk inserts missing values with `ON CONFLICT DO NOTHING`, then fetches the IDs in one query per lookup type. This is much faster and avoids race conditions when two imports create the same lookup value.



###  SQL Injection Risk From Unsafe Dynamic SQL

If CSV values are interpolated into raw SQL strings, an attacker could inject SQL. SQLAlchemy parameter binding protects against this when used correctly, but direct string formatting would be dangerous.

Bad pattern:

```txt
INSERT INTO stores (name) VALUES ('{csv_value}')
```

Safe pattern:

```txt
Use SQLAlchemy parameters / bound values.
```

This project uses SQLAlchemy insert statements and bound parameters instead of manually concatenating CSV values into SQL.

### Type Confusion and Constraint Bypass

CSV files store everything as text. If the system trusts raw CSV values, fields like booleans, dates, floats, and enums can be misread or coerced incorrectly.

Examples:

- `yes`, `active`, `1`, and `true` need clear boolean handling.
- `2026-03-21` should be accepted, but `21/03/26` should not be silently guessed.
- `user_type=99` should not be inserted if only `1, 2, 3, 7` are valid.

The mitigation is explicit parsing and validation. Do not rely on accidental database casts or loose application coercion.

###  Denial of Service Through Large or Bad Files

A large CSV can consume memory, CPU, disk, or database capacity if it is loaded all at once or inserted without limits.

Examples:

- Loading a 500K-row file fully into memory.
- One giant transaction locking tables for too long.
- Huge SQL statements exceeding database or driver limits.
- Extremely large uploaded files filling disk.

The mitigation is file size limits, streaming parsing, chunk-level processing, and bounded database batches. This project streams CSV rows and processes them in chunks.

###  Auditability Loss

If raw rows go straight into final tables, it becomes hard to answer:

- Which file created this bad row?
- Which CSV row had the problem?
- What was the original raw value?
- Was this row inserted, skipped, or updated?

That is a security and operations problem because incident investigation depends on traceability.

The mitigation is `import_jobs`, `staging_*` tables, and `import_errors`. They preserve job-level and row-level context.

###  File Handling Risks

Uploads can also attack the file handling layer.

Examples:

- Path traversal in filenames like `../../something.csv`.
- Uploading a non-CSV file with a `.csv` name.
- Empty or malformed files.
- Invalid encodings.

The mitigation is filename sanitization, extension checks, max upload size checks, UTF-8 parsing, and file-level rejection before ingestion.

In short: direct CSV-to-final-table ingestion is faster to write, but it trusts untrusted input too early. The safer approach is to store the raw file, stage rows, validate everything, report errors, and only then upsert clean data into final business tables.

## Bottlenecks and Runtime Issues Faced

### 1. Large Single Upsert Hit PostgreSQL Driver Parameter Limits

During the first 500K test, the system processed rows in 10K chunks, but the store upsert tried to send almost all valid rows from a chunk in one huge `INSERT ... VALUES ... ON CONFLICT` statement.

That failed with:

```txt
number of parameters must be between 0 and 65535
```

In plain English: each store row has many columns, and PostgreSQL/psycopg can only accept a limited number of bind parameters in one statement. A 10K-row upsert with 13 columns can exceed that limit.

Solution: keep the outer ingestion chunk size at `10000`, but split the final database upsert into smaller internal batches. For stores, the repository now uses a `4000` row upsert batch size. This preserves streaming and chunk-level transaction behavior while keeping each SQL statement under the driver limit.

Possible alternatives:

- Reduce `INGESTION_CHUNK_SIZE` globally.
- Use PostgreSQL `COPY` into staging and SQL-based `INSERT INTO final SELECT ...`.
- Use temporary tables for final upsert.

I chose internal upsert batching because it was the smallest change that fixed the real bottleneck while keeping the architecture from the spec intact. In a more performance-focused production version, `COPY` plus SQL-based transformations would be the next optimization.

### 2. Staging Every Row Adds Write Cost

The pipeline writes raw rows to staging before writing valid rows to final tables. This is slower than inserting directly into final tables, but it gives auditability and debuggability. For an enterprise ingestion system, that tradeoff is worth it because users need to know exactly which row failed and why.

Possible alternative:

- Validate in memory and only write final rows plus errors.

I kept staging because it prevents silent data corruption, supports reprocessing/debugging, and matches the required architecture.

### 3. Row-Level Python Validation Is Slower Than Pure SQL Validation

Python validation is easy to understand and gives detailed per-field errors, but SQL set-based validation can be faster for very large files.

Possible alternatives:

- Validate everything in SQL after loading into staging.
- Use a hybrid approach where Python handles format parsing and SQL handles duplicates/reference checks.

I used Python validators for clarity and testability, then used bulk database queries for lookup/reference resolution. This keeps error messages precise while avoiding the worst row-by-row database bottlenecks.

### 4. Lookup Creation Can Become Chatty If Done Per Row

A naive approach would query or insert city/state/brand/type values for every row. That would be a major bottleneck with 500K rows.

Solution: collect unique lookup values per chunk, bulk insert missing values, then fetch ID maps. This reduces database round trips and makes concurrent imports safer through unique `normalized_name` constraints.



## Why These Tools

- FastAPI: clean API routing, request handling, and response schemas.
- PostgreSQL: constraints, transactions, indexes, foreign keys, and upserts.
- SQLAlchemy: maintainable schema/models plus access to raw PostgreSQL bulk operations.
- Alembic: explicit schema migrations instead of hidden schema drift.
- Celery + Redis: real async processing for large imports.
- Docker Compose: reproducible local database and queue setup.
- uv: fast Python dependency and command management.


## Performance Test

Run after PostgreSQL, Redis, migrations, API, and worker are up:

```bash
time curl -X POST "http://localhost:8000/api/v1/imports/stores" -F "file=@sample_data/stores_master_500k.csv"
curl "http://localhost:8000/api/v1/imports/{job_id}"
```

Latest local result captured on 2026-05-14:

```txt
File: stores_master_500k.csv
Total rows: 500000
Succeeded rows: 491436
Failed rows: 8564
Duration: 127.32 seconds
Chunk size: 10000
Processing mode: async celery worker
Insert strategy: staging + bulk upsert
Lookup strategy: bulk get-or-create by normalized_name
Failure policy: row-level failures skipped and reported
```

## Design Tradeoffs

This implementation keeps the production-grade shape from the spec: staging tables, chunk-level transactions, idempotent natural-key upserts, lookup normalization by `normalized_name`, row-level error reporting, MinIO raw file storage, and Celery worker processing. Authentication, multi-tenancy, complex alias matching, and dashboards are future extensions.
