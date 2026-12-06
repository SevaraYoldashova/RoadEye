import base64

import httpx
import pytest

from app.ai_client import AIClientError
from tests.conftest import JPEG, PNG, WEBP, FakeAI, ai_payload, img_bytes, upload

API = "/api/v1"


def files_in(client):
    d = client.app.state.settings.upload_path
    return sorted(p.name for p in d.iterdir()) if d.exists() else []


def test_analyze_success_model_mode(client, make_user, auth, conn):
    h = auth(make_user())
    r = upload(client, h, confidence="0.4")
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["mode"] == "model" and b["is_demo"] is False and b["notice"] is None
    assert b["disclaimer"] == "Preliminary AI observation. Requires human verification."
    assert b["model"]["name"] == "YOLO-test" and b["processing_ms"] == 42
    assert b["image"] == {"url": b["image"]["url"], "width": 96, "height": 64, "size_bytes": len(JPEG), "format": "jpeg"}
    assert [d["category_label"] for d in b["detections"]] == ["Pothole", "Longitudinal Crack"]
    assert all(d["is_demo"] is False and "id" not in d for d in b["detections"])
    assert b["created_at"].endswith("Z")
    assert client.fake_ai.calls[0]["confidence"] == 0.4 and client.fake_ai.calls[0]["content_type"] == "image/jpeg"
    # stored original and annotated files are served
    assert client.get(b["image"]["url"]).content == JPEG
    ann = client.get(b["annotated_image_url"])
    assert ann.status_code == 200 and ann.headers["content-type"] == "image/jpeg"
    row = conn.execute("SELECT * FROM analyses WHERE id=%s", (b["analysis_id"],)).fetchone()
    assert row["mode"] == "model" and row["consumed_report_id"] is None and row["image_mime"] == "image/jpeg"
    assert len(files_in(client)) == 2


def test_analyze_demo_mode_and_no_detections(make_client, make_user, auth):
    c = make_client(FakeAI(ai_payload("demo")))
    b = upload(c, auth(make_user())).json()
    assert b["mode"] == "demo" and b["is_demo"] is True and b["notice"].startswith("DEMO MODE")
    assert all(d["is_demo"] for d in b["detections"])
    c2 = make_client(FakeAI(ai_payload(detections=[])))
    r = upload(c2, auth(make_user()))
    assert r.status_code == 200 and r.json()["detections"] == []


@pytest.mark.parametrize("data,name,ctype", [(PNG, "a.png", "image/png"), (WEBP, "a.webp", "image/webp"),
                                             (PNG, "liar.jpg", "image/jpeg")])
def test_analyze_formats_sniffed_from_bytes(client, make_user, auth, data, name, ctype):
    r = upload(client, auth(make_user()), data=data, name=name, ctype=ctype)
    assert r.status_code == 200
    assert r.json()["image"]["format"] == {PNG: "png", WEBP: "webp"}[data]


def test_analyze_rejects_bad_uploads_and_leaves_no_files(client, make_user, auth):
    h = auth(make_user())
    r = upload(client, h, data=b"<html>not an image</html>", name="evil.jpg", ctype="image/jpeg")
    assert r.status_code == 415 and r.json()["error"]["code"] == "unsupported_media_type"
    assert upload(client, h, data=JPEG[:200]).json()["error"]["code"] == "invalid_image"
    assert upload(client, h, data=b"").status_code == 400
    assert upload(client, h, data=img_bytes("PNG", size=(10, 10))).status_code == 400
    assert upload(client, h, confidence="0.01").status_code == 422
    assert upload(client, h, confidence="0.99").status_code == 422
    assert upload(client, h, confidence="abc").json()["error"]["details"]["confidence"]
    assert upload(client, h, confidence="nan").status_code == 422
    r = client.post(f"{API}/detections/analyze", headers=h)
    assert r.status_code == 422 and "image" in r.json()["error"]["details"]
    assert files_in(client) == [] and client.fake_ai.calls == []


def test_analyze_too_large(make_client, make_user, auth):
    c = make_client(max_upload_bytes=1000)
    h = auth(make_user())
    r = upload(c, h, data=img_bytes("PNG", size=(200, 200), color=(1, 2, 3)) + b"\0" * 2000)
    assert r.status_code == 413 and r.json()["error"]["code"] == "payload_too_large"
    big = upload(c, h, data=b"\0" * (1024 * 1024 + 5000))  # beyond Content-Length limit: rejected before parsing
    assert big.status_code == 413 and big.json()["error"]["code"] == "payload_too_large"
    assert files_in(c) == []


def test_chunked_body_limit_enforced_while_streaming(make_client, make_user, auth):
    c = make_client(max_upload_bytes=1000)

    def gen():
        for _ in range(40):
            yield b"x" * 65536
    r = c.post(f"{API}/reports", headers=auth(make_user()), content=gen())  # JSON endpoints cap at 1 MiB
    assert r.status_code == 413


@pytest.mark.parametrize("exc,status,code", [
    (AIClientError("unavailable", "The AI service is unreachable"), 503, "ai_unavailable"),
    (AIClientError("unavailable", "The AI service timed out"), 503, "ai_unavailable"),
    (AIClientError("error", "HTTP 500"), 502, "ai_error"),
    (AIClientError("invalid_image", "bad"), 400, "invalid_image"),
])
def test_analyze_ai_failures(make_client, make_user, auth, exc, status, code):
    c = make_client(FakeAI(raises=exc))
    r = upload(c, auth(make_user()))
    assert (r.status_code, r.json()["error"]["code"]) == (status, code)
    assert files_in(c) == []


@pytest.mark.parametrize("payload", [
    ai_payload(mode="bogus"),
    ai_payload(detections=[{"category": "unicorn", "confidence": 0.5, "bbox": {"x": 0, "y": 0, "width": 1, "height": 1}}]),
    ai_payload(detections=[{"category": "pothole", "confidence": 7, "bbox": {"x": 0, "y": 0, "width": 1, "height": 1}}]),
    ai_payload(annotated_image_base64="!!!"),
    {"garbage": True},
])
def test_analyze_malformed_ai_response_is_502(make_client, make_user, auth, payload):
    c = make_client(FakeAI(payload))
    r = upload(c, auth(make_user()))
    assert r.status_code == 502 and r.json()["error"]["code"] == "ai_error"
    assert "unicorn" not in r.text and files_in(c) == []


def test_analyze_clamps_out_of_range_bbox(make_client, make_user, auth):
    d = [{"category": "pothole", "confidence": 0.7, "bbox": {"x": 0.8, "y": 0.1, "width": 0.9, "height": 0.2}}]
    r = upload(make_client(FakeAI(ai_payload(detections=d))), auth(make_user()))
    assert r.json()["detections"][0]["bbox"] == {"x": 0.8, "y": 0.1, "width": 0.2, "height": 0.2}


def test_analyze_with_real_http_client_unreachable(make_settings, make_user, auth):
    """End to end through HttpAIClient against a port nobody listens on."""
    from fastapi.testclient import TestClient
    from app.main import create_app
    with TestClient(create_app(make_settings())) as c:
        r = upload(c, auth(make_user()))
        assert r.status_code == 503 and r.json()["error"]["code"] == "ai_unavailable"


def test_cleanup_removes_only_stale_unconsumed(client, make_user, auth, conn):
    from app.cleanup import cleanup_analyses
    h = auth(make_user())
    old = upload(client, h).json()["analysis_id"]
    fresh = upload(client, h).json()["analysis_id"]
    used = upload(client, h).json()["analysis_id"]
    client.post(f"{API}/reports", headers=h, json={"analysis_id": used, "latitude": 1, "longitude": 1})
    conn.execute("UPDATE analyses SET created_at = now() - interval '30 hours' WHERE id IN (%s, %s)", (old, used))
    assert cleanup_analyses(client.app.state.db, client.app.state.settings.upload_path) == 1
    ids = {str(r["id"]) for r in conn.execute("SELECT id FROM analyses")}
    assert ids == {fresh, used}
    assert len(files_in(client)) == 4
