from __future__ import annotations

import logging
import math
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile

from app.ai_client import AIClientError, validate_detect_payload
from app.constants import CATEGORY_LABELS, DEMO_NOTICE, DISCLAIMER, MAX_CONFIDENCE, MIN_CONFIDENCE
from app.deps import current_user
from app.errors import AppError, validation_error
from app.imagecheck import inspect_image, sanitize_filename
from app.serializers import iso
from app.store import analyses as analyses_store

router = APIRouter()
log = logging.getLogger("roadeye.analyze")


def parse_confidence(raw: str | None, default: float) -> float:
    if raw is None or not raw.strip():
        return default
    try:
        v = float(raw)
    except ValueError:
        raise validation_error({"confidence": "must be a number"}) from None
    if not math.isfinite(v) or not MIN_CONFIDENCE <= v <= MAX_CONFIDENCE:
        raise validation_error({"confidence": f"must be between {MIN_CONFIDENCE} and {MAX_CONFIDENCE}"})
    return v


def _unlink(*paths: Path) -> None:
    for p in paths:
        try:
            p.unlink(missing_ok=True)
        except OSError:
            log.warning("could not remove file", extra={"file": str(p)})


@router.post("/detections/analyze")
def analyze(request: Request, user: dict = Depends(current_user), image: UploadFile = File(...),
            confidence: str | None = Form(None)):
    s = request.app.state.settings
    threshold = parse_confidence(confidence, s.default_confidence)
    data = image.file.read(s.max_upload_bytes + 1)
    info = inspect_image(data, s.max_upload_bytes)

    analysis_id = uuid.uuid4()
    upload_dir = s.upload_path
    upload_dir.mkdir(parents=True, exist_ok=True)
    orig_name = f"{analysis_id}{info.ext}"
    ann_name = f"{analysis_id}_annotated.jpg"
    orig_path, ann_path = upload_dir / orig_name, upload_dir / ann_name
    orig_path.write_bytes(data)
    try:
        try:
            raw = request.app.state.ai.detect(data, filename=f"upload{info.ext}", content_type=info.mime,
                                              confidence=threshold)
            ai = validate_detect_payload(raw)
        except AIClientError as e:
            status, code = {"unavailable": (503, "ai_unavailable"), "invalid_image": (400, "invalid_image")}.get(
                e.kind, (502, "ai_error"))
            message = {"unavailable": "The AI service is unavailable", "invalid_image": e.message}.get(
                e.kind, "The AI service returned an invalid response")
            if e.kind == "error":
                log.error("AI service error", extra={"detail": e.message})
            raise AppError(status, code, message) from None
        ann_path.write_bytes(ai["annotated_jpeg"])
        is_demo = ai["mode"] == "demo"
        detections = [{**d, "category_label": CATEGORY_LABELS[d["category"]]} for d in ai["detections"]]
        result = {
            "analysis_id": str(analysis_id),
            "mode": ai["mode"],
            "is_demo": is_demo,
            "notice": (ai["notice"] or DEMO_NOTICE) if is_demo else None,
            "disclaimer": DISCLAIMER,
            "model": ai["model"],
            "confidence_threshold": ai["confidence_threshold"] if ai["confidence_threshold"] is not None else threshold,
            "processing_ms": ai["processing_ms"],
            "image": {"url": f"/uploads/{orig_name}", "width": info.width, "height": info.height,
                      "size_bytes": info.size_bytes, "format": info.format},
            "annotated_image_url": f"/uploads/{ann_name}",
            "detections": detections,
        }
        with request.app.state.db.connection() as conn:
            created = analyses_store.insert(
                conn, analysis_id=analysis_id, user_id=user["id"], image_path=orig_name, annotated_path=ann_name,
                original_name=sanitize_filename(image.filename), mime=info.mime, fmt=info.format,
                size=info.size_bytes, width=info.width, height=info.height, mode=ai["mode"], is_demo=is_demo,
                model_name=ai["model"]["name"], model_version=ai["model"]["version"],
                threshold=result["confidence_threshold"], processing_ms=ai["processing_ms"],
                result={**result})
        result["created_at"] = iso(created)
        return result
    except BaseException:
        _unlink(orig_path, ann_path)
        raise
