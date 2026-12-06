"""Pure-ASGI middleware: request ids + access log + security headers, and request body size limits."""
from __future__ import annotations

import logging
import time
import uuid

from fastapi import HTTPException
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.errors import envelope
from app.logging_setup import request_id_var

log = logging.getLogger("roadeye.access")
OVERHEAD_BYTES = 1024 * 1024  # multipart framing + form fields; also the cap for JSON bodies


class RequestContextMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = dict(scope["headers"])
        rid = headers.get(b"x-request-id", b"").decode("latin-1")[:64]
        if not rid or not rid.replace("-", "").replace("_", "").isalnum():
            rid = uuid.uuid4().hex[:16]
        token = request_id_var.set(rid)
        started = time.perf_counter()
        status = 500

        async def send_wrapper(message: Message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                hdrs = message.setdefault("headers", [])
                hdrs.append((b"x-request-id", rid.encode()))
                if not any(k.lower() == b"x-content-type-options" for k, _ in hdrs):
                    hdrs.append((b"x-content-type-options", b"nosniff"))
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            log.info("request", extra={"method": scope["method"], "path": scope["path"], "status": status,
                                       "duration_ms": round((time.perf_counter() - started) * 1000, 1)})
            request_id_var.reset(token)


class BodyLimitMiddleware:
    """413 for oversized bodies: by Content-Length up front, and by counting bytes for chunked uploads."""

    def __init__(self, app: ASGIApp, max_upload_bytes: int):
        self.app = app
        self.upload_limit = max_upload_bytes + OVERHEAD_BYTES

    def _limit(self, scope: Scope) -> int:
        return self.upload_limit if scope["path"].rstrip("/").endswith("/detections/analyze") else OVERHEAD_BYTES

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http" or scope["method"] in ("GET", "HEAD", "OPTIONS"):
            return await self.app(scope, receive, send)
        limit = self._limit(scope)
        declared = dict(scope["headers"]).get(b"content-length")
        if declared is not None:
            try:
                too_big = int(declared) > limit
            except ValueError:
                too_big = False
            if too_big:
                resp = JSONResponse(envelope("payload_too_large", f"Request body exceeds {limit} bytes"), status_code=413)
                return await resp(scope, receive, send)
        seen = 0

        async def limited_receive() -> Message:
            nonlocal seen
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > limit:
                    raise HTTPException(413, f"Request body exceeds {limit} bytes")
            return message

        await self.app(scope, limited_receive, send)
