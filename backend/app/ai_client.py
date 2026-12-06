"""Client for the Python AI service (docs/API_CONTRACT.md section 2).

`AIClient` is a Protocol so tests inject a fake. `detect` returns the *raw* parsed payload; `validate_detect_payload`
(used by the route) checks and normalises it, so a misbehaving AI service can never put bad data into the database.
"""
from __future__ import annotations

import base64
import binascii
import math
from typing import Any, Protocol

import httpx

from app.constants import CATEGORIES

MAX_DETECTIONS = 200
MAX_ANNOTATED_BYTES = 25 * 1024 * 1024


class AIClientError(Exception):
    """kind: 'unavailable' -> 503 ai_unavailable, 'error' -> 502 ai_error, 'invalid_image' -> 400 invalid_image."""

    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind
        self.message = message


class AIClient(Protocol):
    def detect(self, image: bytes, *, filename: str, content_type: str, confidence: float) -> dict[str, Any]: ...

    def health(self) -> dict[str, Any]: ...

    def close(self) -> None: ...


class HttpAIClient:
    def __init__(self, base_url: str, timeout: float = 60.0, transport: httpx.BaseTransport | None = None):
        self._client = httpx.Client(base_url=base_url.rstrip("/"), transport=transport,
                                    timeout=httpx.Timeout(timeout, connect=min(5.0, timeout)))

    def close(self) -> None:
        self._client.close()

    @staticmethod
    def _error_code(resp: httpx.Response) -> str | None:
        try:
            return resp.json()["error"]["code"]
        except Exception:
            return None

    def detect(self, image: bytes, *, filename: str, content_type: str, confidence: float) -> dict[str, Any]:
        try:
            resp = self._client.post("/v1/detect", files={"image": (filename, image, content_type)},
                                     data={"confidence": f"{confidence:g}"})
        except httpx.TimeoutException:
            raise AIClientError("unavailable", "The AI service timed out") from None
        except httpx.TransportError:
            raise AIClientError("unavailable", "The AI service is unreachable") from None
        if resp.status_code == 503:
            raise AIClientError("unavailable", "The AI service is unavailable")
        if resp.status_code == 400 and self._error_code(resp) == "invalid_image":
            raise AIClientError("invalid_image", "The AI service could not read the image")
        if resp.status_code != 200:
            raise AIClientError("error", f"The AI service returned HTTP {resp.status_code}")
        try:
            payload = resp.json()
        except ValueError:
            raise AIClientError("error", "The AI service returned invalid JSON") from None
        if not isinstance(payload, dict):
            raise AIClientError("error", "The AI service returned an unexpected payload")
        return payload

    def health(self) -> dict[str, Any]:
        try:
            resp = self._client.get("/health", timeout=2.0)
            payload = resp.json()
        except (httpx.HTTPError, ValueError):
            raise AIClientError("unavailable", "The AI service is unreachable") from None
        if resp.status_code != 200 or not isinstance(payload, dict):
            raise AIClientError("unavailable", f"The AI service health check returned HTTP {resp.status_code}")
        return payload


def _bad(msg: str) -> AIClientError:
    return AIClientError("error", f"The AI service returned an invalid response: {msg}")


def _number(v: Any, name: str) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise _bad(f"{name} is not a finite number")
    return float(v)


def _clamp(v: float) -> float:
    return min(1.0, max(0.0, v))


def validate_detect_payload(p: dict[str, Any]) -> dict[str, Any]:
    """Return a normalised copy of the AI response or raise AIClientError('error')."""
    mode = p.get("mode")
    if mode not in ("model", "demo"):
        raise _bad("mode must be 'model' or 'demo'")
    raw = p.get("detections")
    if not isinstance(raw, list) or len(raw) > MAX_DETECTIONS:
        raise _bad("detections must be a list")
    dets = []
    for i, d in enumerate(raw):
        if not isinstance(d, dict):
            raise _bad(f"detections[{i}] is not an object")
        cat = d.get("category")
        if cat not in CATEGORIES:
            raise _bad(f"detections[{i}].category is not a known category")
        conf = _number(d.get("confidence"), f"detections[{i}].confidence")
        if not 0.0 <= conf <= 1.0:
            raise _bad(f"detections[{i}].confidence is outside 0..1")
        box = d.get("bbox")
        if not isinstance(box, dict):
            raise _bad(f"detections[{i}].bbox is missing")
        x, y, w, h = (_clamp(_number(box.get(k), f"detections[{i}].bbox.{k}")) for k in ("x", "y", "width", "height"))
        w, h = min(w, 1.0 - x), min(h, 1.0 - y)
        label = d.get("raw_label", "")
        dets.append({
            "category": cat,
            "raw_label": label if isinstance(label, str) else "",
            "confidence": round(conf, 4),
            "bbox": {"x": round(x, 6), "y": round(y, 6), "width": round(w, 6), "height": round(h, 6)},
            "is_demo": True if mode == "demo" else False,
        })
    b64 = p.get("annotated_image_base64")
    if not isinstance(b64, str) or not b64:
        raise _bad("annotated_image_base64 is missing")
    try:
        annotated = base64.b64decode(b64, validate=True)
    except (binascii.Error, ValueError):
        raise _bad("annotated_image_base64 is not valid base64") from None
    if not annotated.startswith(b"\xff\xd8") or len(annotated) > MAX_ANNOTATED_BYTES:
        raise _bad("annotated image is not a JPEG of acceptable size")
    model = p.get("model") if isinstance(p.get("model"), dict) else {}
    labels = model.get("labels")
    ms = p.get("processing_ms")
    ms = int(round(_number(ms, "processing_ms"))) if ms is not None else 0
    thr = p.get("confidence_threshold")
    return {
        "mode": mode,
        "notice": p.get("notice") if isinstance(p.get("notice"), str) else None,
        "model": {
            "name": model.get("name") if isinstance(model.get("name"), str) else None,
            "version": model.get("version") if isinstance(model.get("version"), str) else None,
            "labels": [x for x in labels if isinstance(x, str)] if isinstance(labels, list) else [],
        },
        "confidence_threshold": _clamp(_number(thr, "confidence_threshold")) if thr is not None else None,
        "processing_ms": max(0, ms),
        "detections": dets,
        "annotated_jpeg": annotated,
    }
