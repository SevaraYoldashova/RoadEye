"""/health, /meta, /auth/*"""
from __future__ import annotations

import time
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from app import VERSION
from app.ai_client import AIClientError
from app.constants import (ACCEPTED_MIME_TYPES, CATEGORY_LABELS, MAX_CONFIDENCE, MIN_CONFIDENCE, STATUS_LABELS)
from app.deps import current_user
from app.errors import unauthorized
from app.security import create_token, verify_password
from app.serializers import iso
from app.store import users as users_store

router = APIRouter()
HEALTH_TTL = 5.0


def _ai_health(request: Request) -> dict:
    cache = request.app.state.health_cache
    now = time.monotonic()
    with cache["lock"]:
        if cache["value"] is not None and now - cache["at"] < HEALTH_TTL:
            return cache["value"]
        try:
            h = request.app.state.ai.health()
            mode = h.get("mode") if h.get("mode") in ("model", "demo", "unavailable") else "unavailable"
            model = h.get("model") if isinstance(h.get("model"), dict) else {}
            if mode == "unavailable":
                value = {"status": "unavailable", "mode": mode, "model_name": None, "model_version": None,
                         "message": str(h.get("demo_reason") or "AI service has no model and demo mode is disabled")}
            else:
                value = {"status": "ok", "mode": mode, "model_name": model.get("name"),
                         "model_version": model.get("version"),
                         "message": (str(h.get("demo_reason")) if mode == "demo" and h.get("demo_reason")
                                     else "Model loaded" if mode == "model" else "Demo mode")}
        except AIClientError as e:
            value = {"status": "unavailable", "mode": "unavailable", "model_name": None, "model_version": None,
                     "message": e.message}
        except Exception:  # never let a health probe become a 5xx
            value = {"status": "unavailable", "mode": "unavailable", "model_name": None, "model_version": None,
                     "message": "AI service health check failed"}
        cache["value"], cache["at"] = value, now
        return value


def _db_health(request: Request) -> dict:
    try:
        with request.app.state.db.connection(timeout=2.0) as conn:
            conn.execute("SELECT 1")
        return {"status": "ok"}
    except Exception:
        return {"status": "unavailable"}


@router.get("/health")
def health(request: Request):
    database, ai = _db_health(request), _ai_health(request)
    ok = database["status"] == "ok" and ai["status"] == "ok"
    return {"status": "ok" if ok else "degraded", "version": VERSION, "time": iso(datetime.now(timezone.utc)),
            "services": {"database": database, "ai": ai}}


@router.get("/meta")
def meta(request: Request):
    s = request.app.state.settings
    return {
        "version": VERSION,
        "limits": {"max_upload_bytes": s.max_upload_bytes, "accepted_mime_types": ACCEPTED_MIME_TYPES,
                   "default_confidence": s.default_confidence, "min_confidence": MIN_CONFIDENCE,
                   "max_confidence": MAX_CONFIDENCE},
        "map": {"default_center": {"lat": s.map_default_lat, "lng": s.map_default_lng},
                "default_zoom": s.map_default_zoom},
        "categories": [{"key": k, "label": v} for k, v in CATEGORY_LABELS.items()],
        "statuses": [{"key": k, "label": v} for k, v in STATUS_LABELS.items()],
        "demo": {"seed_data_enabled": s.seed_demo_data,
                 "demo_credentials": ({"email": s.demo_user_email, "password": s.demo_user_password}
                                      if s.seed_demo_data else None)},
    }


class LoginRequest(BaseModel):
    email: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=1024)


def _user_out(u: dict) -> dict:
    return {"id": u["id"], "email": u["email"], "display_name": u["display_name"], "role": u["role"]}


@router.post("/auth/login")
def login(body: LoginRequest, request: Request):
    s = request.app.state.settings
    with request.app.state.db.connection() as conn:
        user = users_store.get_by_email(conn, body.email)
    # verify_password also burns time for unknown users so response timing does not reveal which emails exist
    if not verify_password(body.password, user["password_hash"] if user else None):
        raise unauthorized("Invalid email or password")
    token, exp = create_token(user["id"], s.jwt_secret, s.jwt_ttl_hours, datetime.now(timezone.utc))
    return {"token": token, "expires_at": iso(exp), "user": _user_out(user)}


@router.get("/auth/me")
def me(user: dict = Depends(current_user)):
    return _user_out(user)
