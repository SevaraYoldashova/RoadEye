"""Safe static serving of stored images: strict file-name whitelist, no listing, no traversal."""
from __future__ import annotations

import re

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse

from app.errors import not_found

router = APIRouter()
_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_\-]{0,100}\.(jpg|jpeg|png|webp)$")
_MIME = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp"}


@router.get("/uploads/{filename}")
def serve_upload(filename: str, request: Request):
    m = _NAME.fullmatch(filename)
    if not m:
        raise not_found()
    root = request.app.state.settings.upload_path
    path = (root / filename).resolve()
    if path.parent != root or not path.is_file():
        raise not_found()
    return FileResponse(path, media_type=_MIME[m.group(1)],
                        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "public, max-age=3600",
                                 "Content-Disposition": "inline"})
