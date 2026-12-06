"""FastAPI app factory for the RoadEye AI inference service."""
from __future__ import annotations

import json
import logging
import time
import uuid
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import JSONResponse
from PIL import Image

from . import imaging
from .config import SERVICE_VERSION, Settings
from .demo import DEMO_BANNER, DEMO_MODEL_NAME, DEMO_NOTICE, sample_detections
from .errors import AppError, envelope, install_handlers
from .inference import Detector
from .schemas import DetectResponse, ErrorEnvelope, HealthResponse

log = logging.getLogger("roadeye.ai")
access = logging.getLogger("roadeye.access")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(record.created)) + "Z",
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        extra = getattr(record, "fields", None)
        if extra:
            payload.update(extra)
        if record.exc_info:
            payload["exc"] = record.exc_info[0].__name__ if record.exc_info[0] else "error"
        return json.dumps(payload, default=str)


def setup_logging(level: str = "INFO") -> None:
    root = logging.getLogger()
    if not any(isinstance(h.formatter, JsonFormatter) for h in root.handlers):
        h = logging.StreamHandler()
        h.setFormatter(JsonFormatter())
        root.handlers[:] = [h]
    root.setLevel(level)


def parse_confidence(raw: Optional[str], settings: Settings) -> float:
    if raw is None or raw.strip() == "":
        return settings.confidence_threshold
    try:
        v = float(raw)
    except ValueError:
        raise AppError(422, "validation_error", "confidence must be a number",
                       {"confidence": "must be a number between 0.05 and 0.95"})
    if not (settings.min_confidence <= v <= settings.max_confidence) or v != v:
        raise AppError(422, "validation_error", "confidence out of range",
                       {"confidence": f"must be between {settings.min_confidence} and {settings.max_confidence}"})
    return v


def create_app(settings: Optional[Settings] = None, detector: Optional[Detector] = None) -> FastAPI:
    settings = settings or Settings.from_env()
    setup_logging(settings.log_level)
    started = time.monotonic()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        Image.MAX_IMAGE_PIXELS = settings.max_image_pixels
        app.state.detector = detector or Detector.load(settings)  # model loaded once
        st = app.state.detector.state
        log.info("startup complete: mode=%s", st.mode, extra={"fields": {
            "mode": st.mode, "reason": st.reason, "labels": st.labels,
            "label_mapping": st.label_mapping, "unmapped_labels": st.unmapped}})
        yield

    app = FastAPI(title="RoadEye AI service", version=SERVICE_VERSION, lifespan=lifespan,
                  docs_url=None, redoc_url=None)
    install_handlers(app)

    @app.middleware("http")
    async def guard_and_log(request: Request, call_next):
        t0 = time.perf_counter()
        request.state.log = {}
        cl = request.headers.get("content-length")
        if cl and cl.isdigit() and int(cl) > settings.max_image_bytes + 64 * 1024:
            resp = JSONResponse(status_code=413, content=envelope(
                "payload_too_large", f"Request exceeds the maximum size of {settings.max_image_bytes} bytes"))
        else:
            resp = await call_next(request)
        access.info("request", extra={"fields": {
            "method": request.method, "path": request.url.path, "status": resp.status_code,
            "duration_ms": round((time.perf_counter() - t0) * 1000), **request.state.log}})
        return resp

    @app.get("/health", response_model=HealthResponse)
    def health() -> dict:
        st = app.state.detector.state
        model = None
        if st.mode == "model":
            model = {"name": settings.display_name, "version": settings.model_version, "labels": st.labels,
                     "label_mapping": st.label_mapping, "unmapped_labels": st.unmapped}
        return {
            "status": "unavailable" if st.mode == "unavailable" else "ok",
            "mode": st.mode,
            "model_loaded": st.mode == "model",
            "demo_reason": st.reason if st.mode in ("demo", "unavailable") else None,
            "model": model,
            "uptime_s": round(time.monotonic() - started, 1),
        }

    @app.post("/v1/detect", response_model=DetectResponse,
              responses={e: {"model": ErrorEnvelope} for e in (400, 413, 415, 422, 500, 503)})
    def detect(request: Request, image: UploadFile = File(...), confidence: Optional[str] = Form(None)) -> dict:
        det: Detector = app.state.detector
        st = det.state
        if st.mode == "unavailable":
            raise AppError(503, "ai_unavailable", "No model is loaded and demo mode is disabled",
                           {"reason": st.reason} if st.reason else None)
        threshold = parse_confidence(confidence, settings)
        data = imaging.read_limited(image.file, settings.max_image_bytes)
        loaded = imaging.load_image(data, settings.max_image_pixels)

        t0 = time.perf_counter()
        if st.mode == "demo":
            detections = sample_detections()
            annotated = imaging.annotate(loaded.image, detections, demo=True, banner_text=DEMO_BANNER)
            model_info = {"name": DEMO_MODEL_NAME, "version": None, "labels": []}
            notice = DEMO_NOTICE
        else:
            try:
                detections = det.predict(loaded.image, threshold)
            except AppError:
                raise
            except Exception as e:
                log.error("inference failed: %r", e, exc_info=e)
                raise AppError(500, "internal_error", "Inference failed")
            annotated = imaging.annotate(loaded.image, detections, demo=False)
            model_info = {"name": settings.display_name, "version": settings.model_version, "labels": st.labels}
            notice = None
        ms = round((time.perf_counter() - t0) * 1000)

        request.state.log = {"mode": st.mode, "detections": len(detections), "processing_ms": ms,
                             "image_format": loaded.format, "request_id": uuid.uuid4().hex[:12]}
        return {
            "mode": st.mode,
            "is_demo": st.mode == "demo",
            "notice": notice,
            "model": model_info,
            "confidence_threshold": threshold,
            "processing_ms": ms,
            "image": {"width": loaded.width, "height": loaded.height, "format": loaded.format},
            "detections": detections,
            "annotated_image_base64": annotated,
        }

    return app


def _default_app() -> FastAPI:
    return create_app()


app = _default_app()

if __name__ == "__main__":  # pragma: no cover
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=Settings.from_env().port)
