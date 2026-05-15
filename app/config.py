from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://ingestion:ingestion@localhost:5433/ingestion"
    redis_url: str = "redis://localhost:6379/0"
    ingestion_chunk_size: int = 10_000
    max_upload_size_mb: int = 250
    environment: str = "local"
    use_celery: bool = True
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "minioadmin"
    minio_secret_key: str = "minioadmin"
    minio_secure: bool = False
    minio_bucket: str = "ingestion-raw-files"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


settings = Settings()
