"""FastAPI application factory."""

from __future__ import annotations

from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request

from app import __version__
from app.config import get_settings
from app.errors import AppError, install_error_handlers
from app.ingestion.worker import IngestWorker, recover_interrupted_jobs
from app.observability.logging import RequestContextMiddleware, configure_logging
from app.storage import db

log = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level)
    db.init_db()
    recovered = recover_interrupted_jobs()
    from app.storage import repo

    backfilled = repo.backfill_enrichment_origins()
    worker = IngestWorker(concurrency=1, max_queued=settings.max_queued_jobs)  # PyMuPDF is not thread-safe
    worker.start()
    app.state.worker = worker
    app.state.embedder_loaded = False
    log.info("startup", version=__version__, data_dir=str(settings.data_dir), recovered_jobs=recovered,
             enrichment_origins_backfilled=backfilled)
    yield
    worker.stop()
    log.info("shutdown")


def create_app() -> FastAPI:
    app = FastAPI(title="Multimodal Document Intelligence Engine", version=__version__, lifespan=lifespan)
    app.add_middleware(RequestContextMiddleware)
    install_error_handlers(app)

    settings = get_settings()

    @app.middleware("http")
    async def api_key_guard(request: Request, call_next):
        if settings.api_key and request.url.path.startswith("/v1"):
            if request.headers.get("X-API-Key") != settings.api_key:
                from fastapi.responses import JSONResponse

                return JSONResponse(status_code=401, content={"error": {
                    "code": "UNAUTHORIZED", "message": "Missing or invalid X-API-Key.", "details": {},
                    "request_id": getattr(request.state, "request_id", None)}})
        return await call_next(request)

    from pathlib import Path

    from fastapi.responses import FileResponse

    index_html = Path(__file__).parent / "static" / "index.html"

    @app.get("/", include_in_schema=False)
    async def web_page() -> FileResponse:
        """The single-page web interface. It calls the /v1 API, sending the access code (X-API-Key) when one is set."""
        return FileResponse(index_html, media_type="text/html")

    from app.api import documents, system

    app.include_router(system.router)
    app.include_router(documents.router, prefix="/v1")
    try:
        from app.api import query
    except ImportError:  # built in M2
        query = None
    if query is not None:
        app.include_router(query.router, prefix="/v1")
    return app


app = create_app()

__all__ = ["app", "AppError"]
