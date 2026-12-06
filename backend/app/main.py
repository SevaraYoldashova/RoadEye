from __future__ import annotations

import asyncio
import logging
import threading
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import VERSION
from app.ai_client import AIClient, HttpAIClient
from app.cleanup import cleanup_analyses
from app.config import Settings, get_settings
from app.db import Database, run_migrations
from app.errors import install_error_handlers
from app.logging_setup import setup_logging
from app.middleware import BodyLimitMiddleware, RequestContextMiddleware
from app.routes import dashboard, detections, reports, system, uploads
from app.seed import seed_demo

log = logging.getLogger("roadeye")
CLEANUP_INTERVAL_S = 3600


def create_app(settings: Settings | None = None, ai_client: AIClient | None = None) -> FastAPI:
    settings = settings or get_settings()
    settings.validate_runtime()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        setup_logging(settings.log_level)
        settings.upload_path.mkdir(parents=True, exist_ok=True)
        db = Database(settings.database_url)
        db.open()
        app.state.db = db
        task = None
        try:
            applied = run_migrations(db)
            log.info("database ready", extra={"migrations_applied": applied})
            if settings.seed_demo_data:
                seed_demo(db, settings)

            async def periodic_cleanup():
                while True:
                    try:
                        await asyncio.to_thread(cleanup_analyses, db, settings.upload_path)
                    except Exception:
                        log.exception("analysis cleanup failed")
                    await asyncio.sleep(CLEANUP_INTERVAL_S)

            task = asyncio.create_task(periodic_cleanup())
            log.info("RoadEye backend started", extra={"version": VERSION, "env": settings.app_env})
            yield
        finally:
            if task:
                task.cancel()
            app.state.ai.close()
            db.close()

    app = FastAPI(title="RoadEye API", version=VERSION, lifespan=lifespan, docs_url="/api/v1/docs",
                  openapi_url="/api/v1/openapi.json", redoc_url=None)
    app.state.settings = settings
    app.state.ai = ai_client or HttpAIClient(settings.ai_service_url, settings.ai_timeout)
    app.state.health_cache = {"lock": threading.Lock(), "value": None, "at": 0.0}
    app.state.now = lambda: datetime.now(timezone.utc)
    install_error_handlers(app)

    for module in (system, detections, reports, dashboard):
        app.include_router(module.router, prefix="/api/v1")
    app.include_router(uploads.router)

    # Last added = outermost: CORS wraps everything so even 413/500 responses carry CORS headers.
    app.add_middleware(BodyLimitMiddleware, max_upload_bytes=settings.max_upload_bytes)
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
                       allow_headers=["Authorization", "Content-Type"], expose_headers=["X-Request-ID"], max_age=600)
    return app


def app_factory() -> FastAPI:  # uvicorn --factory app.main:app_factory
    return create_app()
