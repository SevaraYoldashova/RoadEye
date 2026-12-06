import pytest

from app.config import ConfigError, Settings
from app.main import create_app

API = "/api/v1"


def test_login_me_and_bad_credentials(client, make_user):
    u = make_user("admin", email="boss@example.test")
    r = client.post(f"{API}/auth/login", json={"email": " BOSS@example.test ", "password": "password-admin"})
    assert r.status_code == 200
    body = r.json()
    assert body["user"] == {"id": u["id"], "email": "boss@example.test", "display_name": u["display_name"], "role": "admin"}
    assert "password_hash" not in str(body)
    me = client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {body['token']}"})
    assert me.status_code == 200 and me.json()["id"] == u["id"]
    for payload in ({"email": "boss@example.test", "password": "wrong"}, {"email": "nobody@example.test", "password": "x"}):
        bad = client.post(f"{API}/auth/login", json=payload)
        assert bad.status_code == 401 and bad.json()["error"]["code"] == "unauthorized"
    assert client.post(f"{API}/auth/login", json={"email": "a"}).status_code == 422


@pytest.mark.parametrize("hdr", [None, "Bearer", "Bearer garbage", "Basic abc", "Bearer a.b.c"])
def test_bad_tokens_rejected(client, hdr):
    r = client.get(f"{API}/auth/me", headers={"Authorization": hdr} if hdr else {})
    assert r.status_code == 401 and r.json()["error"]["code"] == "unauthorized"


def test_expired_and_foreign_tokens(client, make_user):
    from datetime import datetime, timedelta, timezone
    from app.security import create_token
    u = make_user()
    old, _ = create_token(u["id"], "t" * 48, 1, datetime.now(timezone.utc) - timedelta(hours=3))
    other, _ = create_token(u["id"], "x" * 48, 1, datetime.now(timezone.utc))
    for t in (old, other):
        assert client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {t}"}).status_code == 401


def test_token_for_deleted_user_rejected(client, conn, make_user, auth):
    u = make_user()
    h = auth(u)
    conn.execute("DELETE FROM users WHERE id=%s", (u["id"],))
    assert client.get(f"{API}/auth/me", headers=h).status_code == 401


def test_write_endpoints_require_auth_reads_public(client, insert_report):
    rid = insert_report()
    assert client.get(f"{API}/reports").status_code == 200
    assert client.get(f"{API}/reports/{rid}").status_code == 200
    assert client.get(f"{API}/dashboard/stats").status_code == 200
    assert client.get(f"{API}/analytics").status_code == 200
    assert client.post(f"{API}/reports", json={}).status_code == 401
    assert client.post(f"{API}/detections/analyze").status_code == 401
    assert client.patch(f"{API}/reports/{rid}/status", json={"status": "verified"}).status_code == 401
    assert client.post(f"{API}/reports/{rid}/notes", json={"body": "x"}).status_code == 401
    assert client.delete(f"{API}/reports/{rid}").status_code == 401


def test_status_patch_roles(client, make_user, auth, insert_report):
    rid = insert_report()
    user, rev, adm = make_user("user"), make_user("reviewer"), make_user("admin")
    r = client.patch(f"{API}/reports/{rid}/status", headers=auth(user), json={"status": "verified"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "forbidden"
    ok = client.patch(f"{API}/reports/{rid}/status", headers=auth(rev), json={"status": "verified", "note": "  checked on site "})
    assert ok.status_code == 200
    d = ok.json()
    assert d["verification_status"] == "verified" and d["notes"][0]["body"] == "checked on site"
    assert d["notes"][0]["author"] == {"id": rev["id"], "display_name": rev["display_name"]}
    assert client.patch(f"{API}/reports/{rid}/status", headers=auth(adm), json={"status": "rejected"}).status_code == 200
    assert client.patch(f"{API}/reports/{rid}/status", headers=auth(adm), json={"status": "nope"}).status_code == 422
    assert client.patch(f"{API}/reports/9999/status", headers=auth(adm), json={"status": "verified"}).status_code == 404


def test_production_refuses_weak_secret(make_settings):
    for secret in ("short", "change-me-" + "x" * 40, "dev-insecure-secret-do-not-use-in-production"):
        with pytest.raises(ConfigError):
            create_app(Settings(app_env="production", jwt_secret=secret, database_url="postgres://x"))
    s = Settings(app_env="production", jwt_secret="q8Zr1vK7pLw3Xn5Tg9Bd2Hs6Jm4Cf0Ya8Ue1Io3Pk5Rt", database_url="postgres://x")
    s.validate_runtime()


def test_error_envelope_for_404_405_and_unhandled(client):
    r = client.get(f"{API}/nope")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    r = client.put(f"{API}/reports")
    assert r.status_code == 405 and "error" in r.json()
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-request-id"]


def test_unhandled_exception_hides_details(make_client, monkeypatch):
    c = make_client()
    import app.routes.reports as rr
    monkeypatch.setattr(rr.store, "list_reports", lambda *a, **k: 1 / 0)
    r = c.get(f"{API}/reports")
    assert r.status_code == 500
    assert r.json() == {"error": {"code": "internal_error", "message": "Internal server error"}}


def test_cors(make_client):
    c = make_client(cors_allowed_origins="http://good.test")
    ok = c.get(f"{API}/meta", headers={"Origin": "http://good.test"})
    assert ok.headers["access-control-allow-origin"] == "http://good.test"
    bad = c.get(f"{API}/meta", headers={"Origin": "http://evil.test"})
    assert "access-control-allow-origin" not in bad.headers
