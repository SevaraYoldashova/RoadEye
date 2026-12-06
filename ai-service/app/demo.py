"""Demo mode: fixed SAMPLE detections. Nothing here analyses the image."""
from __future__ import annotations

from typing import List

from .labels import CATEGORY_LABELS

DEMO_NOTICE = "DEMO MODE: sample detections, not real AI output."
DEMO_BANNER = "DEMO - sample detections, not real AI output"
DEMO_MODEL_NAME = "demo-sample-detections"

# (category, confidence, x, y, w, h) relative to the image; fixed and image-independent.
_SAMPLES = (
    ("pothole", 0.91, 0.30, 0.55, 0.20, 0.18),
    ("longitudinal_crack", 0.78, 0.55, 0.20, 0.08, 0.50),
)


def sample_detections() -> List[dict]:
    return [
        {
            "category": cat,
            "category_label": CATEGORY_LABELS[cat],
            "raw_label": f"demo:{cat}",
            "confidence": conf,
            "bbox": {"x": x, "y": y, "width": w, "height": h},
            "is_demo": True,
        }
        for cat, conf, x, y, w, h in _SAMPLES
    ]
