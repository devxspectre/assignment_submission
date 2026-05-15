from fastapi import FastAPI

from app.api.v1.health import router as health_router
from app.api.v1.imports import router as imports_router
from app.logging_config import configure_logging


def create_app() -> FastAPI:
    configure_logging()
    app = FastAPI(title="Enterprise Data Ingestion Service")
    app.include_router(health_router)
    app.include_router(imports_router, prefix="/api/v1")
    return app


app = create_app()

