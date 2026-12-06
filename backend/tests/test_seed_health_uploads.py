import os
from pathlib import Path

import pytest

from app.ai_client import AIClientError
from app.cli import main as cli_main
from app.seed import SEED_COUNT, seed_demo
from tests.conftest import FakeAI

API = "/api/v1"


# ---------- seeding ----------
def test_seed_on_startup_is_idempotent_and_labelled(make_client, conn):
    c = make_client(seed_demo_data=True)
    n = lambda: conn.execute("SELECT count(*) AS n FROM reports").fetchone()["n"]
    assert n() == SEED_COUNT
    again = seed_demo(c.app.state.db, c.app.state.settings)
    assert again == {"user_created": False, "reports_created": 0} and n() == SEED_COUNT
    rows = conn.execute("SELECT * FROM reports").fetchall()
    assert {r["source"] for r in rows} == {"seed_demo"} and all(r["user_id"] is None and r["image_path"] is None for r in rows)
    assert all(r["location_description"].startswith("Demo Site ") for r in rows)
    assert all(0.35 <= float(r["confidence"]) <= 0.97 for r in rows)
    verified = sum(r["verification_status"] == "verified" for r in rows) / len(rows)
    assert 0.15 <= verified <= 0.5 and any(r["verification_status"] == "rejected" for r in rows)
    dets = conn.execute("SELECT report_id, count(*) AS n, bool_and(is_demo) AS d, bool_and(raw_label LIKE 'demo:%%') AS l "
                        "FROM detections GROUP BY report_id").fetchall()
    assert len(dets) == SEED_COUNT and all(1 <= d["n"] <= 3 and d["d"] and d["l"] for d in dets)
    assert max(abs(r["latitude"] - 37.95) for r in rows) < 0.04 and max(abs(r["longitude"] - 58.38) for r in rows) < 0.05
    # meta + login with demo credentials
    meta = c.get(f"{API}/meta").json()["demo"]
    assert meta == {"seed_data_enabled": True, "demo_credentials": {"email": "demo@roadeye.local", "password": "roadeye-demo"}}
    r = c.post(f"{API}/auth/login", json=meta["demo_credentials"])
    assert r.status_code == 200 and r.json()["user"]["role"] == "admin"
    items = c.get(f"{API}/reports?page_size=500").json()["items"]
    assert len(items) == SEED_COUNT and all(i["is_demo"] and i["created_by"] is None for i in items)


def test_seed_is_deterministic(make_client, conn):
    make_client(seed_demo_data=True)
    first = conn.execute("SELECT damage_category, latitude, confidence FROM reports ORDER BY id").fetchall()
    conn.execute("TRUNCATE reports, users RESTART IDENTITY CASCADE")
    make_client(seed_demo_data=True)
    assert conn.execute("SELECT damage_category, latitude, confidence FROM reports ORDER BY id").fetchall() == first


def test_no_seed_by_default(client, conn):
    assert conn.execute("SELECT count(*) AS n FROM reports").fetchone()["n"] == 0
    assert conn.execute("SELECT count(*) AS n FROM users").fetchone()["n"] == 0
    meta = client.get(f"{API}/meta").json()
    assert meta["demo"] == {"seed_data_enabled": False, "demo_credentials": None}


def test_meta_shape(client):
    m = client.get(f"{API}/meta").json()
    assert m["limits"] == {"max_upload_bytes": 10485760, "accepted_mime_types": ["image/jpeg", "image/png", "image/webp"],
                           "default_confidence": 0.25, "min_confidence": 0.05, "max_confidence": 0.95}
    assert m["map"] == {"default_center": {"lat": 37.95, "lng": 58.38}, "default_zoom": 12}
    assert [c["key"] for c in m["categories"]] == ["pothole", "longitudinal_crack", "transverse_crack", "alligator_crack", "other_damage"]
    assert [s["key"] for s in m["statuses"]] == ["unverified", "verified", "rejected"]


def test_cli_createuser(clean_db, monkeypatch, conn, capsys):
    monkeypatch.setenv("DATABASE_URL", clean_db)
    assert cli_main(["createuser", "--email", "New@Example.test", "--name", "New", "--role", "reviewer", "--password", "longenough1"]) == 0
    row = conn.execute("SELECT * FROM users").fetchone()
    assert row["email"] == "new@example.test" and row["role"] == "reviewer" and row["password_hash"] != "longenough1"
    assert cli_main(["createuser", "--email", "new@example.test", "--name", "x", "--password", "longenough1"]) == 1
    assert cli_main(["createuser", "--email", "b@example.test", "--name", "x", "--password", "short"]) == 2


# ---------- health ----------
def test_health_ok(make_client):
    c = make_client(FakeAI(health={"status": "ok", "mode": "demo", "demo_reason": "weights missing", "model": None}))
    b = c.get(f"{API}/health").json()
    assert b["status"] == "ok" and b["version"] == "0.1.0" and b["time"].endswith("Z")
    assert b["services"]["database"] == {"status": "ok"}
    assert b["services"]["ai"]["status"] == "ok" and b["services"]["ai"]["mode"] == "demo"


def test_health_degraded_when_ai_down_never_5xx(make_client):
    c = make_client(FakeAI(health=AIClientError("unavailable", "The AI service is unreachable")))
    r = c.get(f"{API}/health")
    assert r.status_code == 200 and r.json()["status"] == "degraded"
    ai = r.json()["services"]["ai"]
    assert ai["status"] == "unavailable" and ai["mode"] == "unavailable" and ai["message"]
    assert r.json()["services"]["database"]["status"] == "ok"
    c2 = make_client(FakeAI(health=RuntimeError("boom")))
    assert c2.get(f"{API}/health").status_code == 200


def test_health_ai_mode_unavailable_is_degraded(make_client):
    c = make_client(FakeAI(health={"status": "unavailable", "mode": "unavailable", "demo_reason": "no weights", "model": None}))
    b = c.get(f"{API}/health").json()
    assert b["status"] == "degraded" and b["services"]["ai"]["message"] == "no weights"


def test_health_is_cached_briefly(make_client):
    c = make_client()
    for _ in range(5):
        c.get(f"{API}/health")
    assert c.fake_ai.health_calls == 1


def test_health_degraded_when_database_down(make_client):
    c = make_client()
    c.app.state.db.pool.close()
    r = c.get(f"{API}/health")
    assert r.status_code == 200 and r.json()["status"] == "degraded"
    assert r.json()["services"]["database"]["status"] == "unavailable"


# ---------- uploads ----------
def test_uploads_serving_and_traversal(client):
    d = client.app.state.settings.upload_path
    (d / "ok.png").write_bytes(b"\x89PNG fake")
    (d / "notes.txt").write_text("secret")
    (d.parent / "outside.jpg").write_bytes(b"outside")
    r = client.get("/uploads/ok.png")
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"
    assert r.headers["x-content-type-options"] == "nosniff"
    for bad in ["/uploads/", "/uploads", "/uploads/notes.txt", "/uploads/missing.jpg", "/uploads/..%2Foutside.jpg",
                "/uploads/../outside.jpg", "/uploads/%2e%2e/outside.jpg", "/uploads/..%5Coutside.jpg",
                "/uploads/.env", "/uploads/ok.png%00.jpg", "/uploads/%252e%252e%252foutside.jpg", "/uploads//etc/passwd"]:
        r = client.get(bad)
        assert r.status_code == 404, bad
        assert b"outside" not in r.content and b"secret" not in r.content


@pytest.mark.skipif(not hasattr(os, "symlink"), reason="no symlinks")
def test_uploads_symlink_escape_blocked(client, tmp_path):
    d = client.app.state.settings.upload_path
    target = tmp_path / "private.jpg"
    target.write_bytes(b"private")
    (d / "link.jpg").symlink_to(target)
    assert client.get("/uploads/link.jpg").status_code == 404
