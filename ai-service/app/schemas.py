"""Response models matching docs/API_CONTRACT.md section 2."""
from __future__ import annotations

from typing import Dict, List, Literal, Optional

from pydantic import BaseModel


class BBox(BaseModel):
    x: float
    y: float
    width: float
    height: float


class Detection(BaseModel):
    category: str
    category_label: str
    raw_label: str
    confidence: float
    bbox: BBox
    is_demo: bool


class ModelInfo(BaseModel):
    name: str
    version: Optional[str] = None
    labels: List[str]


class ImageInfo(BaseModel):
    width: int
    height: int
    format: str


class DetectResponse(BaseModel):
    mode: Literal["model", "demo"]
    is_demo: bool
    notice: Optional[str] = None
    model: ModelInfo
    confidence_threshold: float
    processing_ms: int
    image: ImageInfo
    detections: List[Detection]
    annotated_image_base64: str


class HealthModel(BaseModel):
    name: str
    version: Optional[str] = None
    labels: List[str]
    label_mapping: Dict[str, str]
    unmapped_labels: List[str]


class HealthResponse(BaseModel):
    status: str
    mode: Literal["model", "demo", "unavailable"]
    model_loaded: bool
    demo_reason: Optional[str] = None
    model: Optional[HealthModel] = None
    uptime_s: float


class ErrorBody(BaseModel):
    code: str
    message: str
    details: Optional[dict] = None


class ErrorEnvelope(BaseModel):
    error: ErrorBody
