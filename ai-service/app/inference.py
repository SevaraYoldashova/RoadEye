"""Model wrapper. Loads weights once, never touches the network, serialises predict() calls."""
from __future__ import annotations

import logging
import os
import tempfile
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from PIL import Image

from .config import Settings
from .labels import CATEGORY_LABELS, LabelMapper, load_override

log = logging.getLogger("roadeye.inference")


def configure_ultralytics_env() -> None:
    """Disable every online feature of Ultralytics. Must run BEFORE importing ultralytics."""
    os.environ.setdefault("YOLO_OFFLINE", "1")        # is_online() -> False
    os.environ.setdefault("YOLO_AUTOINSTALL", "False")  # never pip-install at runtime
    os.environ.setdefault("YOLO_VERBOSE", "False")
    if not os.environ.get("YOLO_CONFIG_DIR"):
        # writable even on a read-only container filesystem
        os.environ["YOLO_CONFIG_DIR"] = str(Path(tempfile.gettempdir()) / "roadeye-ultralytics")
    Path(os.environ["YOLO_CONFIG_DIR"]).mkdir(parents=True, exist_ok=True)


def _to_list(x: Any) -> list:
    if hasattr(x, "detach"):
        x = x.detach()
    if hasattr(x, "cpu"):
        x = x.cpu()
    if hasattr(x, "tolist"):
        return x.tolist()
    return list(x)


@dataclass
class ModelState:
    mode: str  # model | demo | unavailable
    model: Any = None
    names: Dict[int, str] = field(default_factory=dict)
    mapper: LabelMapper = field(default_factory=LabelMapper)
    reason: Optional[str] = None
    label_mapping: Dict[str, str] = field(default_factory=dict)
    unmapped: List[str] = field(default_factory=list)
    device: str = "cpu"

    @property
    def labels(self) -> List[str]:
        return [self.names[k] for k in sorted(self.names)]


class Detector:
    """Holds the loaded model (or demo/unavailable state) for the process lifetime."""

    def __init__(self, settings: Settings, state: ModelState):
        self.settings = settings
        self.state = state
        self._lock = threading.Lock()

    # ------------------------------------------------------------ loading
    @classmethod
    def load(cls, settings: Settings) -> "Detector":
        try:
            override = load_override(settings.label_map_path)
        except Exception as e:  # bad override file is an operator error: be loud
            log.error("could not read LABEL_MAP_PATH=%s: %s", settings.label_map_path, e)
            raise
        mapper = LabelMapper(override)

        if settings.demo_mode == "true":
            return cls(settings, ModelState("demo", mapper=mapper, reason="DEMO_MODE=true (forced)"))

        model, names, reason = None, {}, None
        path = settings.model_file
        if not path.is_file():
            reason = f"model weights not found at {path}"
        else:
            try:
                model, names = _load_ultralytics(path, settings)
            except Exception as e:
                reason = f"model weights at {path} could not be loaded: {type(e).__name__}: {e}"

        if model is not None:
            mapping, unmapped = mapper.describe(names.values())
            log.info("model loaded: %s labels=%s", settings.display_name, list(names.values()))
            log.info("label mapping: %s", mapping)
            if unmapped:
                log.warning("labels not recognised, mapped to other_damage: %s", unmapped)
            return cls(settings, ModelState("model", model, names, mapper, None, mapping, unmapped, _device()))

        if settings.demo_mode == "false":
            log.error("no usable model (%s) and DEMO_MODE=false: service unavailable", reason)
            return cls(settings, ModelState("unavailable", mapper=mapper, reason=reason))
        log.warning("%s: running in DEMO mode (sample detections only)", reason)
        return cls(settings, ModelState("demo", mapper=mapper, reason=reason))

    # ---------------------------------------------------------- inference
    def predict(self, image: Image.Image, confidence: float) -> List[dict]:
        """Run real inference. Returns detection dicts (response shape), sorted by confidence."""
        st = self.state
        if st.mode != "model":
            raise RuntimeError("predict() called without a loaded model")
        with self._lock:  # the model object is not thread-safe
            results = st.model.predict(
                image,  # PIL image = RGB; Ultralytics converts internally
                conf=confidence,
                iou=self.settings.iou_threshold,
                imgsz=self.settings.image_size,
                max_det=self.settings.max_det,
                device=st.device,
                verbose=False,
            )
        return self._convert(results, image.width, image.height, confidence)

    def _convert(self, results, width: int, height: int, threshold: float) -> List[dict]:
        st = self.state
        out: List[dict] = []
        for r in results or []:
            boxes = getattr(r, "boxes", None)
            if boxes is None:
                continue
            names = getattr(r, "names", None) or st.names
            for (x1, y1, x2, y2), conf, cls in zip(_to_list(boxes.xyxy), _to_list(boxes.conf), _to_list(boxes.cls)):
                if conf < threshold:
                    continue
                cid = int(cls)
                raw = str(names.get(cid, st.names.get(cid, f"class_{cid}")))
                category = st.mapper.category(raw)
                nx1, ny1 = min(max(x1 / width, 0.0), 1.0), min(max(y1 / height, 0.0), 1.0)
                nx2, ny2 = min(max(x2 / width, 0.0), 1.0), min(max(y2 / height, 0.0), 1.0)
                bw, bh = nx2 - nx1, ny2 - ny1
                if bw <= 0 or bh <= 0:
                    continue
                out.append({
                    "category": category,
                    "category_label": CATEGORY_LABELS[category],
                    "raw_label": raw,
                    "confidence": round(min(max(float(conf), 0.0), 1.0), 4),
                    "bbox": {"x": round(nx1, 4), "y": round(ny1, 4), "width": round(bw, 4), "height": round(bh, 4)},
                    "is_demo": False,
                })
        out.sort(key=lambda d: d["confidence"], reverse=True)
        return out


def _device() -> str:
    try:
        import torch
        return "cuda:0" if torch.cuda.is_available() else "cpu"
    except Exception:
        return "cpu"


def _load_ultralytics(path: Path, settings: Settings):
    """Load weights with Ultralytics (offline). Reads the labels from the weights themselves."""
    configure_ultralytics_env()
    from ultralytics import YOLO, settings as ul_settings

    try:
        ul_settings.update(sync=False)  # no analytics
    except Exception:
        pass
    # NOTE: .pt files are pickles - only load weights from sources you trust.
    model = YOLO(str(path), task="detect")
    if getattr(model, "task", "detect") != "detect":
        raise ValueError(f"weights are for task {model.task!r}, expected 'detect'")
    names = {int(k): str(v) for k, v in dict(model.names).items()}
    if not names:
        raise ValueError("weights contain no class names")
    return model, names
