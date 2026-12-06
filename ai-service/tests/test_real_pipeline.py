"""Real-mode pipeline with an injected FAKE model object (no weights, no torch involved)."""
import threading

import pytest

from conftest import FakeModel, RDD_NAMES, decode_b64, img_bytes, make_detector, make_settings, post
from PIL import Image


ROWS = [
    (100, 50, 300, 150, 0.90, 3),   # pothole
    (10, 10, 50, 200, 0.40, 0),     # longitudinal
    (0, 0, 20, 20, 0.10, 1),        # below default threshold
]


def test_real_mode_basic(real_client_factory):
    fake = FakeModel(ROWS)
    c = real_client_factory(fake)
    r = post(c, img_bytes("JPEG", (400, 200)))
    assert r.status_code == 200
    b = r.json()
    assert b["mode"] == "model" and b["is_demo"] is False and b["notice"] is None
    assert b["model"]["labels"] == list(RDD_NAMES.values())
    assert [d["category"] for d in b["detections"]] == ["pothole", "longitudinal_crack"]  # sorted, filtered
    p = b["detections"][0]
    assert p["raw_label"] == "D40 Pothole" and p["is_demo"] is False and p["category_label"] == "Pothole"
    assert p["confidence"] == 0.9
    assert p["bbox"] == {"x": 0.25, "y": 0.25, "width": 0.5, "height": 0.5}
    out = decode_b64(b["annotated_image_base64"])
    assert out.size == (400, 200)
    # inference kwargs
    src, kw = fake.calls[0]
    assert isinstance(src, Image.Image) and src.mode == "RGB"
    assert kw["conf"] == 0.25 and kw["iou"] == 0.45 and kw["imgsz"] == 640 and kw["verbose"] is False
    assert kw["device"] == "cpu"


def test_confidence_threshold_filtering(real_client_factory):
    c = real_client_factory(FakeModel(ROWS))
    assert len(post(c, img_bytes(), confidence=0.05).json()["detections"]) == 3
    assert len(post(c, img_bytes(), confidence=0.95).json()["detections"]) == 0
    b = post(c, img_bytes(), confidence=0.5).json()
    assert [d["raw_label"] for d in b["detections"]] == ["D40 Pothole"] and b["confidence_threshold"] == 0.5


def test_zero_detections_honest(real_client_factory):
    c = real_client_factory(FakeModel([]))
    src = img_bytes("JPEG", (640, 480), (200, 200, 200))
    b = post(c, src).json()
    assert b["detections"] == [] and b["mode"] == "model" and b["is_demo"] is False
    out = decode_b64(b["annotated_image_base64"])
    assert out.size == (640, 480)
    # no red banner; caption box (navy) present bottom-left
    assert out.getpixel((300, 5))[0] > 180
    navy = sum(1 for p in out.crop((0, 400, 300, 480)).getdata() if p[0] < 60 and p[2] > 40)
    assert navy > 200


def test_label_mapping_from_names_and_unmapped(real_client_factory):
    names = {0: "D00", 1: "d40_pothole", 2: "D44 Crosswalk blur", 3: "Rutting"}
    fake = FakeModel([(0, 0, 10, 10, .9, 0), (0, 0, 10, 10, .8, 1), (0, 0, 10, 10, .7, 2), (0, 0, 10, 10, .6, 3),
                      (0, 0, 10, 10, .5, 9)], names=names)
    c = real_client_factory(fake)
    b = post(c, img_bytes()).json()
    assert [(d["raw_label"], d["category"]) for d in b["detections"]] == [
        ("D00", "longitudinal_crack"), ("d40_pothole", "pothole"), ("D44 Crosswalk blur", "other_damage"),
        ("Rutting", "other_damage"), ("class_9", "other_damage")]
    h = c.get("/health").json()
    assert h["mode"] == "model" and h["model_loaded"] is True and h["demo_reason"] is None
    assert h["model"]["labels"] == ["D00", "d40_pothole", "D44 Crosswalk blur", "Rutting"]
    assert h["model"]["label_mapping"]["d40_pothole"] == "pothole"
    assert h["model"]["unmapped_labels"] == ["D44 Crosswalk blur", "Rutting"]


def test_health_rdd_labels(real_client_factory):
    h = real_client_factory(FakeModel(), model_name="YOLO26n_RDD_Base").get("/health").json()
    assert h["model"]["name"] == "YOLO26n_RDD_Base"
    assert h["model"]["label_mapping"] == {"D00 Longitudinal": "longitudinal_crack", "D10 Transverse": "transverse_crack",
                                           "D20 Alligator": "alligator_crack", "D40 Pothole": "pothole"}
    assert h["model"]["unmapped_labels"] == []


def test_override_applied(real_client_factory):
    fake = FakeModel([(0, 0, 10, 10, .9, 2)], names={2: "Rutting"})
    c = real_client_factory(fake, override={"Rutting": "pothole"})
    assert post(c, img_bytes()).json()["detections"][0]["category"] == "pothole"
    assert c.get("/health").json()["model"]["unmapped_labels"] == []


def test_bbox_clamping_and_degenerate(real_client_factory):
    rows = [(-30, -10, 500, 400, .9, 3),      # exceeds image on all sides
            (390, 190, 391, 191, .8, 0),      # tiny but valid
            (50, 50, 50, 80, .7, 1),          # zero width -> dropped
            (300, 100, 200, 50, .6, 2)]       # inverted -> dropped
    c = real_client_factory(FakeModel(rows))
    ds = post(c, img_bytes("JPEG", (400, 200))).json()["detections"]
    assert len(ds) == 2
    assert ds[0]["bbox"] == {"x": 0.0, "y": 0.0, "width": 1.0, "height": 1.0}
    for d in ds:
        b = d["bbox"]
        assert 0 <= b["x"] <= 1 and 0 <= b["y"] <= 1 and b["x"] + b["width"] <= 1.0001 and b["y"] + b["height"] <= 1.0001


def test_exif_rotated_input(real_client_factory):
    exif = Image.Exif(); exif[0x0112] = 6   # rotate 90 CW: stored 200x100 -> displayed 100x200
    fake = FakeModel([(10, 20, 60, 120, .9, 3)])
    c = real_client_factory(fake)
    b = post(c, img_bytes("JPEG", (200, 100), exif=exif)).json()
    assert b["image"]["width"] == 100 and b["image"]["height"] == 200
    assert fake.calls[0][0].size == (100, 200)               # model saw the upright image
    assert b["detections"][0]["bbox"] == {"x": 0.1, "y": 0.1, "width": 0.5, "height": 0.5}
    assert decode_b64(b["annotated_image_base64"]).size == (100, 200)


def test_large_image_output_downscaled(real_client_factory):
    c = real_client_factory(FakeModel([(100, 100, 900, 700, .9, 3)]))
    b = post(c, img_bytes("PNG", (3200, 1800)), "a.png", "image/png").json()
    assert b["image"]["width"] == 3200            # original dims reported
    assert max(decode_b64(b["annotated_image_base64"]).size) == 1600


def test_inference_failure_is_500_envelope(real_client_factory):
    class Boom(FakeModel):
        def predict(self, *a, **k): raise RuntimeError("cuda exploded at /secret/path")
    c = real_client_factory(Boom())
    r = post(c, img_bytes())
    assert r.status_code == 500
    assert r.json() == {"error": {"code": "internal_error", "message": "Inference failed"}}


def test_predict_calls_are_serialised():
    fake = FakeModel([(0, 0, 10, 10, .9, 0)], delay=0.05)
    det = make_detector(make_settings(), fake)
    img = Image.new("RGB", (64, 64))
    ts = [threading.Thread(target=det.predict, args=(img, 0.25)) for _ in range(6)]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert len(fake.calls) == 6 and fake.max_active == 1


def test_concurrent_requests_through_api(real_client_factory):
    fake = FakeModel([(0, 0, 10, 10, .9, 0)], delay=0.03)
    c = real_client_factory(fake)
    data = img_bytes()
    res = []
    ts = [threading.Thread(target=lambda: res.append(post(c, data).status_code)) for _ in range(5)]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert res == [200] * 5 and fake.max_active == 1


def test_processing_ms_present(real_client_factory):
    b = post(real_client_factory(FakeModel(ROWS)), img_bytes()).json()
    assert isinstance(b["processing_ms"], int) and b["processing_ms"] >= 0
