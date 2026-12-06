"""Centralised error envelope: {"error": {"code", "message", "details"?}}."""
from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("roadeye.errors")


class AppError(Exception):
    def __init__(self, status: int, code: str, message: str, details: dict[str, Any] | None = None,
                 headers: dict[str, str] | None = None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.details = details
        self.headers = headers


def envelope(code: str, message: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    err: dict[str, Any] = {"code": code, "message": message}
    if details:
        err["details"] = details
    return {"error": err}


def validation_error(details: dict[str, Any], message: str = "Validation failed", status: int = 422) -> AppError:
    return AppError(status, "validation_error", message, details)


def not_found(message: str = "Resource not found") -> AppError:
    return AppError(404, "not_found", message)


def unauthorized(message: str = "Authentication required") -> AppError:
    return AppError(401, "unauthorized", message, headers={"WWW-Authenticate": "Bearer"})


def forbidden(message: str = "You do not have permission to perform this action") -> AppError:
    return AppError(403, "forbidden", message)


def conflict(message: str) -> AppError:
    return AppError(409, "conflict", message)


def _response(status: int, code: str, message: str, details=None, headers=None) -> JSONResponse:
    return JSONResponse(envelope(code, message, details), status_code=status, headers=headers)


_STATUS_CODES = {
    400: "validation_error", 401: "unauthorized", 403: "forbidden", 404: "not_found",
    405: "not_found", 409: "conflict", 413: "payload_too_large", 415: "unsupported_media_type",
}


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError):
        return _response(exc.status, exc.code, exc.message, exc.details, exc.headers)

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException):
        code = _STATUS_CODES.get(exc.status_code, "internal_error" if exc.status_code >= 500 else "validation_error")
        if exc.status_code == 404:
            message = "Resource not found"
        elif exc.status_code == 405:
            message = "Method not allowed for this resource"
        else:
            message = str(exc.detail) if exc.detail else code.replace("_", " ").capitalize()
        return _response(exc.status_code, code, message, headers=getattr(exc, "headers", None))

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        details: dict[str, str] = {}
        for err in exc.errors():
            loc = [str(p) for p in err.get("loc", ()) if p not in ("body", "query", "path", "form")]
            key = ".".join(loc) or "body"
            msg = err.get("msg", "invalid")
            if msg.startswith("Value error, "):
                msg = msg[len("Value error, "):]
            details.setdefault(key, msg)
        return _response(422, "validation_error", "Validation failed", details)

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        # Traceback goes to the log only, never to the client.
        log.error("unhandled exception", exc_info=exc)
        return _response(500, "internal_error", "Internal server error")
