from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from poultry_fieldops.admin.router import router as admin_router
from poultry_fieldops.agenda.router import router as agenda_router
from poultry_fieldops.alerts.router import alerts_router, rules_router
from poultry_fieldops.analytics.router import router as analytics_router
from poultry_fieldops.assistant.router import router as assistant_router
from poultry_fieldops.auth.router import router as auth_router
from poultry_fieldops.config import get_settings
from poultry_fieldops.daily_records.router import router as daily_records_router
from poultry_fieldops.database import SessionLocal
from poultry_fieldops.events import router as events_router
from poultry_fieldops.feed.router import router as feed_router
from poultry_fieldops.feed_center.router import router as feed_center_router
from poultry_fieldops.field_operations.router import router as field_operations_router
from poultry_fieldops.logging import configure_logging
from poultry_fieldops.middleware import CorrelationAndSecurityMiddleware, RateLimitMiddleware
from poultry_fieldops.notifications.router import router as notifications_router
from poultry_fieldops.occurrences.router import router as occurrences_router
from poultry_fieldops.operations import router as operations_router
from poultry_fieldops.whatsapp.router import router as whatsapp_router
from poultry_fieldops.work_management.router import router as work_router

settings = get_settings()
configure_logging(settings.log_level)
logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    logger.info("application_started", environment=settings.environment)
    yield
    logger.info("application_stopped")


app = FastAPI(
    title=settings.app_name,
    version="0.4.0",
    docs_url="/docs" if settings.environment != "production" else None,
    redoc_url=None,
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Correlation-ID"],
)
if settings.environment != "test":
    app.add_middleware(RateLimitMiddleware, requests_per_minute=120)
app.add_middleware(CorrelationAndSecurityMiddleware)

app.include_router(whatsapp_router)
app.include_router(admin_router, prefix=settings.api_prefix)
app.include_router(agenda_router, prefix=settings.api_prefix)
app.include_router(alerts_router, prefix=settings.api_prefix)
app.include_router(rules_router, prefix=settings.api_prefix)
app.include_router(auth_router, prefix=settings.api_prefix)
app.include_router(operations_router, prefix=settings.api_prefix)
app.include_router(daily_records_router, prefix=settings.api_prefix)
app.include_router(occurrences_router, prefix=settings.api_prefix)
app.include_router(notifications_router, prefix=settings.api_prefix)
app.include_router(feed_router, prefix=settings.api_prefix)
app.include_router(feed_center_router, prefix=settings.api_prefix)
app.include_router(field_operations_router, prefix=settings.api_prefix)
app.include_router(assistant_router, prefix=settings.api_prefix)
app.include_router(analytics_router, prefix=settings.api_prefix)
app.include_router(events_router, prefix=settings.api_prefix)
app.include_router(work_router, prefix=settings.api_prefix)


@app.get("/")
async def root() -> dict[str, str]:
    return {"name": settings.app_name, "status": "available"}


@app.get("/health/live")
async def live() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/ready")
async def ready() -> dict[str, str]:
    async with SessionLocal() as session:
        await session.execute(text("SELECT 1"))
    return {"status": "ready"}


def run() -> None:
    uvicorn.run("poultry_fieldops.main:app", host="0.0.0.0", port=settings.port, reload=False)
