"""GET /health and GET /metrics."""

from __future__ import annotations

import os

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app import __version__
from app.config import get_settings
from app.storage import db, files

router = APIRouter()


def _credentials_present() -> bool:
    s = get_settings()
    if s.llm_provider == "gemini":
        return bool(s.gemini_api_key and s.gemini_api_key.get_secret_value())
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return True
    # `ant auth login` stores a profile under ~/.config/anthropic
    from pathlib import Path

    return (Path.home() / ".config" / "anthropic").exists()


@router.get("/health")
async def health(request: Request, deep: bool = False):
    worker = getattr(request.app.state, "worker", None)
    checks = {
        "db": "ok" if db.ping() else "error",
        "disk_free_mb": files.disk_free_mb(),
        "embedding_model": "loaded" if getattr(request.app.state, "embedder_loaded", False) else "lazy",
        "llm_provider": get_settings().llm_provider,
        "llm_credentials": "present" if _credentials_present() else "missing",
        "worker": "running" if worker is not None and worker.running else "stopped",
        "queued_jobs": worker.queue_size() if worker is not None else 0,
    }
    if deep:
        from app.llm.client import get_llm

        try:
            llm = get_llm()
            llm.ping()
            checks["llm"] = "ok"
            if hasattr(llm, "quota"):
                checks["quota"] = llm.quota()
        except Exception as exc:  # report, don't raise
            checks["llm"] = f"error: {type(exc).__name__}"
    healthy = checks["db"] == "ok" and checks["worker"] == "running" and checks.get("llm", "ok") == "ok"
    st = get_settings()
    body = {"status": "ok" if healthy else "degraded", "version": __version__, "pipeline_version": st.pipeline_version,
            "models": {"answer": st.answer_model, "enrich": st.enrich_model, "escalation": st.escalation_model or None},
            "checks": checks}
    return JSONResponse(status_code=200 if healthy else 503, content=body)


@router.get("/metrics")
async def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
