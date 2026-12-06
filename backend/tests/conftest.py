from __future__ import annotations

import base64
import io
import os
from contextlib import ExitStack
from datetime import datetime, timezone

import psycopg
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from psycopg.rows import dict_row

from app import security
from app.config import Settings
from app.db import Database, run_migrations
from app.main import create_app
from app.security import create_token

security.BCRYPT_ROUNDS = 4  # fast hashing in tests

TEST_DB_URL = os.environ.get("TEST_DATABASE_URL")
FIXED_NOW = datetime(2026, 11, 27, 12, 0, tzinfo=timezone.utc)
TABLES = "analyses, report_notes, detections, reports, users"


def img_bytes(fmt: str = "JPEG", size=(96, 64), color=(120, 120, 120)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, format=fmt)
    return buf.getvalue()


JPEG = img_bytes("JPEG")
PNG = img_bytes("PNG")
WEBP = img_bytes("WEBP")


def ai_payload(mode="model", detections=None, **over):
    ann = base64.b64encode(img_bytes("JPEG")).decode()
    if detections is None:
        detections = [
            {"category": "pothole", "category_label": "Pothole", "raw_label": "D40 Pothole", "confidence": 0.91,
             "bbox": {"x": 0.3, "y": 0.5, "width": 0.2, "height": 0.1}, "is_demo": mode == "demo"},
            {"category": "longitudinal_crack", "raw_label": "D00 Longitudinal", "confidence": 0.55,
             "bbox": {"x": 0.1, "y": 0.1, "width": 0.3, "height": 0.05}, "is_demo": mode == "demo"},
        ]
    p = {"mode": mode, "is_demo": mode == "demo",
         "notice": "DEMO MODE: sample detections, not real AI output." if mode == "demo" else None,
         "model": {"name": "YOLO-test" if mode == "model" else "demo-sample-detections", "version": None,
                   "labels": ["D00 Longitudinal", "D40 Pothole"] if mode == "model" else []},
         "confidence_threshold": 0.25, "processing_ms": 42, "image": {"width": 96, "height": 64, "format": "jpeg"},
         "detections": detections, "annotated_image_base64": ann}
    p.update(over)
    return p


class FakeAI:
    def __init__(self, payload=None, raises=None, health=None):
        self.payload = payload if payload is not None else ai_payload()
        self.raises = raises
        self.health_payload = health if health is not None else {"status": "ok", "mode": "model",
                                                                 "model": {"name": "YOLO-test", "version": None}}
        self.calls: list[dict] = []
        self.health_calls = 0

    def detect(self, image, *, filename, content_type, confidence):
        self.calls.append({"size": len(image), "filename": filename, "content_type": content_type,
                           "confidence": confidence})
        if self.raises:
            raise self.raises
        return self.payload

    def health(self):
        self.health_calls += 1
        if isinstance(self.health_payload, Exception):
            raise self.health_payload
        return self.health_payload

    def close(self):
        pass


@pytest.fixture
def db_url():
    if not TEST_DB_URL:
        pytest.skip("TEST_DATABASE_URL not set")
    return TEST_DB_URL


@pytest.fixture
def clean_db(db_url):
    """Migrated database with every table emptied: each test starts from nothing."""
    db = Database(db_url, max_size=2)
    db.open()
    try:
        run_migrations(db)
        with db.connection() as conn:
            conn.execute(f"TRUNCATE {TABLES} RESTART IDENTITY CASCADE")
    finally:
        db.close()
    return db_url


@pytest.fixture
def conn(clean_db):
    c = psycopg.connect(clean_db, row_factory=dict_row, autocommit=True)
    yield c
    c.close()


@pytest.fixture
def make_settings(clean_db, tmp_path):
    def make(**kw):
        return Settings(database_url=clean_db, upload_dir=str(tmp_path / "uploads"), jwt_secret="t" * 48,
                        ai_service_url="http://127.0.0.1:9", **kw)
    return make


@pytest.fixture
def make_client(make_settings):
    stack = ExitStack()

    def make(ai=None, now=FIXED_NOW, **settings_kw):
        ai = ai if ai is not None else FakeAI()
        app = create_app(make_settings(**settings_kw), ai_client=ai)
        c = stack.enter_context(TestClient(app, raise_server_exceptions=False))
        if now is not None:
            app.state.now = lambda: now
        c.fake_ai = ai
        return c

    yield make
    stack.close()


@pytest.fixture
def client(make_client):
    return make_client()


@pytest.fixture
def make_user(conn):
    def make(role="user", name=None, email=None):
        n = conn.execute("SELECT count(*) AS n FROM users").fetchone()["n"] + 1
        return conn.execute(
            "INSERT INTO users (email, password_hash, display_name, role) VALUES (%s,%s,%s,%s) RETURNING *",
            (email or f"{role}{n}@example.test", security.hash_password("password-" + role), name or f"{role.title()} {n}",
             role)).fetchone()
    return make


@pytest.fixture
def auth():
    def headers(user):
        token, _ = create_token(user["id"], "t" * 48, 1, datetime.now(timezone.utc))
        return {"Authorization": f"Bearer {token}"}
    return headers


@pytest.fixture
def insert_report(conn):
    def ins(category="pothole", confidence=0.8, lat=37.95, lng=58.38, loc="", desc="", status="unverified",
            source="manual", created_at=FIXED_NOW, user_id=None):
        return conn.execute(
            "INSERT INTO reports (user_id, damage_category, confidence, latitude, longitude, location_description, "
            "description, verification_status, source, created_at, updated_at) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",
            (user_id, category, confidence, lat, lng, loc, desc, status, source, created_at, created_at)
        ).fetchone()["id"]
    return ins


def upload(client, headers, data=JPEG, name="road.jpg", ctype="image/jpeg", **form):
    return client.post("/api/v1/detections/analyze", headers=headers, files={"image": (name, data, ctype)}, data=form)
