import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.migrator import run_migrations
from app.core.sanitize import configure_logging
from app.api.health import router as health_router
from app.api.approvals import router as approvals_router

configure_logging()
logger = logging.getLogger(__name__)

try:
    applied = run_migrations()
    if applied:
        logger.info("Applied migrations: %s", applied)
except Exception:
    logger.exception("Failed to run migrations")
    raise

app = FastAPI(title=settings.app_name, version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)

app.include_router(health_router)
app.include_router(approvals_router)


@app.get("/", tags=["meta"])
def root():
    return {"service": settings.app_name, "version": "1.0.0"}
