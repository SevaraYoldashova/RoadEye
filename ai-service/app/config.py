"""Environment-driven configuration with validation (plain stdlib, no extra deps)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Optional

SERVICE_VERSION = "0.1.0"
DEMO_MODES = ("auto", "true", "false")


class ConfigError(ValueError):
    """Raised when environment configuration is invalid."""


@dataclass(frozen=True)
class Settings:
    port: int = 8000
    model_path: str = "models/best.pt"
    model_name: Optional[str] = None
    model_version: Optional[str] = None
    demo_mode: str = "auto"  # auto | true | false
    confidence_threshold: float = 0.25
    iou_threshold: float = 0.45
    image_size: int = 640
    max_image_bytes: int = 10 * 1024 * 1024
    max_image_pixels: int = 50_000_000
    label_map_path: Optional[str] = None
    max_det: int = 100
    min_confidence: float = 0.05
    max_confidence: float = 0.95
    log_level: str = "INFO"

    @classmethod
    def from_env(cls, env: Optional[Mapping[str, str]] = None) -> "Settings":
        env = os.environ if env is None else env
        errors: list[str] = []

        def get(name: str, default: Optional[str] = None) -> Optional[str]:
            v = env.get(name)
            if v is None or v.strip() == "":
                return default
            return v.strip()

        def num(name: str, default, cast, lo=None, hi=None):
            raw = get(name)
            if raw is None:
                return default
            try:
                val = cast(raw)
            except ValueError:
                errors.append(f"{name}={raw!r} is not a valid {cast.__name__}")
                return default
            if (lo is not None and val < lo) or (hi is not None and val > hi):
                errors.append(f"{name}={raw!r} must be within [{lo}, {hi}]")
                return default
            return val

        demo = (get("DEMO_MODE", "auto") or "auto").lower()
        if demo not in DEMO_MODES:
            errors.append(f"DEMO_MODE={demo!r} must be one of {', '.join(DEMO_MODES)}")
            demo = "auto"

        s = cls(
            port=num("PORT", 8000, int, 1, 65535),
            model_path=get("MODEL_PATH", "models/best.pt") or "models/best.pt",
            model_name=get("MODEL_NAME"),
            model_version=get("MODEL_VERSION"),
            demo_mode=demo,
            confidence_threshold=num("CONFIDENCE_THRESHOLD", 0.25, float, 0.05, 0.95),
            iou_threshold=num("IOU_THRESHOLD", 0.45, float, 0.01, 1.0),
            image_size=num("IMAGE_SIZE", 640, int, 32, 4096),
            max_image_bytes=num("MAX_IMAGE_BYTES", 10 * 1024 * 1024, int, 1024, 1024**3),
            max_image_pixels=num("MAX_IMAGE_PIXELS", 50_000_000, int, 1024, 1_000_000_000),
            label_map_path=get("LABEL_MAP_PATH"),
            log_level=(get("LOG_LEVEL", "INFO") or "INFO").upper(),
        )
        if errors:
            raise ConfigError("Invalid configuration: " + "; ".join(errors))
        return s

    @property
    def model_file(self) -> Path:
        return Path(self.model_path)

    @property
    def display_name(self) -> str:
        return self.model_name or self.model_file.stem
