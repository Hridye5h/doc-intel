"""Stable error codes and the JSON error envelope used by every 4xx/5xx response."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

import structlog

log = structlog.get_logger()


class AppError(Exception):
    def __init__(self, code: str, message: str, http_status: int = 400,
                 details: dict[str, Any] | None = None, headers: dict[str, str] | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status
        self.details = details or {}
        self.headers = headers or {}


def _envelope(request: Request, code: str, message: str, details: dict | None = None) -> dict:
    return {"error": {"code": code, "message": message, "details": details or {},
                      "request_id": getattr(request.state, "request_id", None)}}


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(request: Request, exc: AppError):
        log.warning("app_error", code=exc.code, status=exc.http_status, message=exc.message)
        return JSONResponse(status_code=exc.http_status, headers=exc.headers,
                            content=_envelope(request, exc.code, exc.message, exc.details))

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError):
        return JSONResponse(status_code=400, content=_envelope(
            request, "INVALID_REQUEST", "Request validation failed.",
            {"errors": [{"loc": list(e.get("loc", [])), "msg": e.get("msg")} for e in exc.errors()]}))

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        log.exception("unhandled_error", error=str(exc))
        return JSONResponse(status_code=500, content=_envelope(
            request, "INTERNAL_ERROR", "An unexpected error occurred."))
