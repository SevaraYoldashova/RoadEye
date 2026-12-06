"""Integration test through the REAL Ultralytics loader and predict().

IMPORTANT: the model used here is RANDOMLY INITIALISED (yolo26n architecture from the yaml bundled in the
ultralytics package, 4 classes with the RDD names). It has never seen a road. Any boxes it emits are
random-weight artefacts used ONLY to test plumbing (load -> names -> predict -> label mapping -> drawing
-> API). They are never shipped and must never be presented as detections.
"""
import importlib.util
from pathlib import Path

import pytest

pytestmark = pytest.mark.integration

if importlib.util.find_spec("torch") is None or importlib.util.find_spec("ultralytics") is None:
    pytest.skip("torch/ultralytics not installed", allow_module_level=True)

from fastapi.testclient import TestClient  # noqa: E402

from app.main import create_app  # noqa: E402
from conftest import RDD_NAMES, decode_b64, make_settings, noise_bytes, post  # noqa: E402


@pytest.fixture(scope="module")
def random_weights(tmp_path_factory):
    import yaml
    from app.inference import configure_ultralytics_env
    configure_ultralytics_env()
    import ultralytics
    from ultralytics import YOLO

    d = tmp_path_factory.mktemp("rnd")
    cfg = yaml.safe_load((Path(ultralytics.__file__).parent / "cfg/models/26/yolo26.yaml").read_text())
    cfg["nc"] = 4
    (d / "yolo26n.yaml").write_text(yaml.safe_dump(cfg))
    m = YOLO(str(d / "yolo26n.yaml"), task="detect")   # random init, no download
    m.model.names = dict(RDD_NAMES)
    out = d / "random_init.pt"
    m.save(str(out))
    return out


def test_real_loader_and_api(random_weights):
    s = make_settings(model_path=str(random_weights), demo_mode="false", model_name="RANDOM_INIT_TEST_ONLY")
    with TestClient(create_app(s)) as c:
        h = c.get("/health").json()
        assert h["mode"] == "model" and h["model_loaded"] is True
        assert h["model"]["labels"] == list(RDD_NAMES.values())           # read from loaded weights' names
        assert h["model"]["label_mapping"]["D40 Pothole"] == "pothole"
        assert h["model"]["unmapped_labels"] == []
        r = post(c, noise_bytes("JPEG", (640, 480)), confidence=0.05)      # very low conf just to get boxes
        assert r.status_code == 200, r.text
        b = r.json()
        assert b["mode"] == "model" and b["is_demo"] is False
        assert b["model"]["labels"] == list(RDD_NAMES.values())
        for d in b["detections"]:
            assert d["raw_label"] in RDD_NAMES.values() and d["confidence"] >= 0.05
            bb = d["bbox"]
            assert 0 <= bb["x"] <= 1 and 0 <= bb["y"] <= 1 and bb["x"] + bb["width"] <= 1.0001
        assert decode_b64(b["annotated_image_base64"]).size == (640, 480)
        print("random-init detections (plumbing artefacts, NOT real):", len(b["detections"]))


def test_real_tensors_converted_and_drawn(random_weights):
    """Bypass the API's 0.05 floor (detector-level) so the random model yields boxes from real torch tensors."""
    from PIL import Image
    from app.imaging import annotate
    from app.inference import Detector
    s = make_settings(model_path=str(random_weights), demo_mode="false")
    det = Detector.load(s)
    img = Image.new("RGB", (640, 480), (128, 128, 128))
    dets = det.predict(img, 0.0001)
    assert dets, "random-init model emitted no boxes even at conf 1e-4"
    for d in dets:
        assert d["raw_label"] in RDD_NAMES.values() and d["is_demo"] is False
        b = d["bbox"]
        assert 0 <= b["x"] <= 1 and 0 <= b["y"] <= 1 and b["x"] + b["width"] <= 1.0001 and b["y"] + b["height"] <= 1.0001
    assert decode_b64(annotate(img, dets, demo=False)).size == (640, 480)
