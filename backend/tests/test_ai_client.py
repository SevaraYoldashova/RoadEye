import json

import httpx
import pytest

from app.ai_client import AIClientError, HttpAIClient, validate_detect_payload
from tests.conftest import ai_payload


def client_for(handler):
    return HttpAIClient("http://ai.test", timeout=1, transport=httpx.MockTransport(handler))


def call(c):
    return c.detect(b"x", filename="a.jpg", content_type="image/jpeg", confidence=0.3)


def kind(c):
    with pytest.raises(AIClientError) as e:
        call(c)
    return e.value.kind


def test_ok_and_form_fields():
    seen = {}

    def h(req):
        seen["body"] = req.read()
        return httpx.Response(200, json=ai_payload())
    assert call(client_for(h))["mode"] == "model"
    assert b'name="confidence"' in seen["body"] and b"0.3" in seen["body"] and b'name="image"' in seen["body"]


def test_failures_map_to_kinds():
    def refuse(req):
        raise httpx.ConnectError("refused")

    def slow(req):
        raise httpx.ReadTimeout("slow")
    assert kind(client_for(refuse)) == "unavailable"
    assert kind(client_for(slow)) == "unavailable"
    assert kind(client_for(lambda r: httpx.Response(503, json={"error": {"code": "ai_unavailable"}}))) == "unavailable"
    assert kind(client_for(lambda r: httpx.Response(500, text="boom"))) == "error"
    assert kind(client_for(lambda r: httpx.Response(200, text="not json"))) == "error"
    assert kind(client_for(lambda r: httpx.Response(200, json=[1, 2]))) == "error"
    bad_img = httpx.Response(400, json={"error": {"code": "invalid_image", "message": "x"}})
    assert kind(client_for(lambda r: bad_img)) == "invalid_image"


def test_health_unreachable():
    def refuse(req):
        raise httpx.ConnectError("refused")
    with pytest.raises(AIClientError):
        client_for(refuse).health()


def _bad(**over):
    with pytest.raises(AIClientError) as e:
        validate_detect_payload(ai_payload(**over))
    assert e.value.kind == "error"


def test_validation_rejects_bad_payloads():
    det = lambda **k: {"category": "pothole", "confidence": 0.5, "bbox": {"x": 0, "y": 0, "width": 0.1, "height": 0.1}, **k}
    _bad(mode="weird")
    _bad(detections=[det(category="dragon")])
    _bad(detections=[det(confidence=1.5)])
    _bad(detections=[det(confidence=-0.1)])
    _bad(detections=[det(confidence="high")])
    _bad(detections=[det(confidence=True)])
    _bad(detections=[det(bbox={"x": 0})])
    _bad(detections="nope")
    _bad(annotated_image_base64="%%%not base64%%%")
    _bad(annotated_image_base64="aGVsbG8=")  # valid base64, not a JPEG
    _bad(annotated_image_base64=None)


def test_validation_clamps_bbox_and_normalises():
    d = {"category": "pothole", "confidence": 0.5, "bbox": {"x": 0.9, "y": -0.2, "width": 0.5, "height": 2}}
    out = validate_detect_payload(ai_payload(detections=[d]))["detections"][0]
    assert out["bbox"] == {"x": 0.9, "y": 0.0, "width": 0.1, "height": 1.0}
    assert out["is_demo"] is False and out["raw_label"] == ""
    demo = validate_detect_payload(ai_payload("demo", detections=[d]))["detections"][0]
    assert demo["is_demo"] is True
