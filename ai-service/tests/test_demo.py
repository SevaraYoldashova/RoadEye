import io

import pytest
from PIL import Image

from conftest import decode_b64, img_bytes, post

NOTICE = "DEMO MODE: sample detections, not real AI output."


def test_demo_flags_and_shape(demo_client):
    r = post(demo_client, img_bytes("JPEG", (1920, 1080)))
    assert r.status_code == 200
    b = r.json()
    assert b["mode"] == "demo" and b["is_demo"] is True and b["notice"] == NOTICE
    assert b["model"] == {"name": "demo-sample-detections", "version": None, "labels": []}
    assert b["confidence_threshold"] == 0.25
    assert b["image"] == {"width": 1920, "height": 1080, "format": "jpeg"}
    assert isinstance(b["processing_ms"], int)
    assert len(b["detections"]) == 2
    for d in b["detections"]:
        assert d["is_demo"] is True and d["raw_label"].startswith("demo:")
        assert set(d) == {"category", "category_label", "raw_label", "confidence", "bbox", "is_demo"}
        bb = d["bbox"]
        assert 0 <= bb["x"] and bb["x"] + bb["width"] <= 1 and bb["y"] + bb["height"] <= 1
    assert {d["category"] for d in b["detections"]} == {"pothole", "longitudinal_crack"}


def test_demo_annotated_banner_and_size(demo_client):
    src = img_bytes("JPEG", (1920, 1080), (90, 90, 90))
    b = post(demo_client, src).json()
    out = decode_b64(b["annotated_image_base64"])
    assert out.format == "JPEG" and max(out.size) == 1600
    plain = Image.open(io.BytesIO(src)).convert("RGB").resize(out.size)
    # banner strip: strongly red + has white text pixels, and differs from plain resize
    strip = out.crop((0, 0, out.width, 20))
    px = list(strip.getdata())
    reds = sum(1 for r, g, bl in px if r > 150 and g < 80 and bl < 80)
    whites = sum(1 for r, g, bl in px if r > 220 and g > 220 and bl > 220)
    assert reds > len(px) * 0.5 and whites > 20
    pstrip = list(plain.crop((0, 0, out.width, 20)).getdata())
    assert sum(1 for r, g, bl in pstrip if r > 150 and g < 80) == 0
    # body is untouched grey away from boxes/banner (bottom-left corner)
    r, g, bl = out.getpixel((10, out.height - 10))
    assert abs(r - 90) < 8 and abs(g - 90) < 8
    # a demo box exists: some pothole-red pixels (dashed outline)
    assert any(p[0] > 190 and p[1] < 70 and p[2] < 70 for p in list(out.crop((0, 100, out.width, out.height)).getdata()))


def test_demo_banner_on_small_image(demo_client):
    out = decode_b64(post(demo_client, img_bytes("PNG", (64, 64)), "a.png", "image/png").json()["annotated_image_base64"])
    assert out.size == (64, 64)
    px = list(out.crop((0, 0, 64, 12)).getdata())
    assert sum(1 for r, g, bl in px if r > 150 and g < 80) > 100  # wrapped banner still present


def test_demo_deterministic(demo_client):
    d = img_bytes("JPEG", (640, 480), (40, 80, 120))
    a, b = post(demo_client, d).json(), post(demo_client, d).json()
    assert a["annotated_image_base64"] == b["annotated_image_base64"]
    assert a["detections"] == b["detections"]


def test_demo_independent_of_image_content(demo_client):
    a = post(demo_client, img_bytes("JPEG", (640, 480), (0, 0, 0))).json()["detections"]
    b = post(demo_client, img_bytes("JPEG", (640, 480), (255, 255, 255))).json()["detections"]
    assert a == b  # fixed samples: demo never analyses the image


def test_health_demo(demo_client):
    h = demo_client.get("/health").json()
    assert h["status"] == "ok" and h["mode"] == "demo" and h["model_loaded"] is False
    assert h["model"] is None and "not found" in h["demo_reason"] and h["uptime_s"] >= 0
    assert set(h) == {"status", "mode", "model_loaded", "demo_reason", "model", "uptime_s"}


def test_forced_demo_even_if_weights_exist(tmp_path):
    from fastapi.testclient import TestClient
    from app.main import create_app
    from conftest import make_settings
    w = tmp_path / "best.pt"; w.write_bytes(b"x" * 10)
    with TestClient(create_app(make_settings(model_path=str(w), demo_mode="true"))) as c:
        h = c.get("/health").json()
        assert h["mode"] == "demo" and "forced" in h["demo_reason"]


def test_unloadable_weights_fall_back_to_demo(tmp_path):
    from fastapi.testclient import TestClient
    from app.main import create_app
    from conftest import make_settings
    w = tmp_path / "best.pt"; w.write_bytes(b"not a real checkpoint")
    with TestClient(create_app(make_settings(model_path=str(w), demo_mode="auto"))) as c:
        h = c.get("/health").json()
        assert h["mode"] == "demo" and "could not be loaded" in h["demo_reason"]
    with TestClient(create_app(make_settings(model_path=str(w), demo_mode="false"))) as c:
        assert c.get("/health").json()["mode"] == "unavailable"


# ---------------- unavailable
def test_unavailable_503(unavailable_client):
    r = post(unavailable_client, img_bytes())
    assert r.status_code == 503
    assert r.json()["error"]["code"] == "ai_unavailable"
    h = unavailable_client.get("/health").json()
    assert h["mode"] == "unavailable" and h["model_loaded"] is False and h["demo_reason"] and h["model"] is None


# ---------------- validation / envelopes
@pytest.mark.parametrize("val", ["0.04", "0.96", "abc", "nan", "-1", "2"])
def test_confidence_validation(demo_client, val):
    r = post(demo_client, img_bytes(), confidence=val)
    assert r.status_code == 422
    e = r.json()["error"]
    assert e["code"] == "validation_error" and "confidence" in e["details"]


@pytest.mark.parametrize("val,expected", [("0.05", 0.05), ("0.95", 0.95), ("0.5", 0.5)])
def test_confidence_bounds_ok(demo_client, val, expected):
    r = post(demo_client, img_bytes(), confidence=val)
    assert r.status_code == 200 and r.json()["confidence_threshold"] == expected


def test_missing_image_field(demo_client):
    r = demo_client.post("/v1/detect", data={"confidence": "0.3"})
    assert r.status_code == 422
    e = r.json()["error"]
    assert e["code"] == "validation_error" and "image" in e["details"]


def test_not_found_and_method_envelope(demo_client):
    r = demo_client.get("/nope")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    r = demo_client.get("/v1/detect")
    assert r.status_code == 405 and "error" in r.json()


def test_unhandled_exception_no_traceback(demo_client, monkeypatch):
    import app.imaging as imaging
    def boom(*a, **k): raise RuntimeError("secret internals /etc/passwd")
    monkeypatch.setattr(imaging, "annotate", boom)
    from fastapi.testclient import TestClient
    c = TestClient(demo_client.app, raise_server_exceptions=False)
    r = post(c, img_bytes())
    assert r.status_code == 500
    assert r.json() == {"error": {"code": "internal_error", "message": "Internal server error"}}
