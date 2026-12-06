import pytest

from tests.conftest import FakeAI, ai_payload, upload

API = "/api/v1"
BASE = {"latitude": 37.96, "longitude": 58.32}


def analysis(client, h, **kw):
    return upload(client, h, **kw).json()["analysis_id"]


def test_manual_report(client, make_user, auth):
    u = make_user(name="Alice")
    r = client.post(f"{API}/reports", headers=auth(u), json={**BASE, "damage_category": "alligator_crack",
                    "location_description": "  Main St ", "description": "bad"})
    assert r.status_code == 201, r.text
    b = r.json()
    assert b["source"] == "manual" and b["is_demo"] is False and b["confidence"] is None
    assert b["code"] == f"RE-{b['id']:06d}" and b["category_label"] == "Alligator Crack"
    assert b["verification_status"] == "unverified" and b["location_description"] == "Main St"
    assert b["detections"] == [] and b["notes"] == [] and b["detection_count"] == 0
    assert b["created_by"] == {"id": u["id"], "display_name": "Alice"}
    assert b["image_url"] is None and b["annotated_image_url"] is None
    assert client.get(f"{API}/reports/{b['id']}").json() == b


@pytest.mark.parametrize("payload,field", [
    ({"latitude": 91, "longitude": 0, "damage_category": "pothole"}, "latitude"),
    ({"latitude": 0, "longitude": -181, "damage_category": "pothole"}, "longitude"),
    ({"longitude": 0, "damage_category": "pothole"}, "latitude"),
    ({"latitude": "abc", "longitude": 0, "damage_category": "pothole"}, "latitude"),
    ({"latitude": 0, "longitude": 0, "damage_category": "sinkhole"}, "damage_category"),
    ({"latitude": 0, "longitude": 0, "damage_category": "pothole", "location_description": "x" * 301}, "location_description"),
    ({"latitude": 0, "longitude": 0, "damage_category": "pothole", "description": "x" * 2001}, "description"),
    ({"latitude": 0, "longitude": 0, "damage_category": "pothole", "analysis_id": "not-a-uuid"}, "analysis_id"),
    ({"latitude": 0, "longitude": 0}, "damage_category"),
])
def test_validation_errors_have_field_details(client, make_user, auth, payload, field):
    r = client.post(f"{API}/reports", headers=auth(make_user()), json=payload)
    assert r.status_code == 422, r.text
    err = r.json()["error"]
    assert err["code"] == "validation_error" and field in err["details"]


def test_nan_coordinates_rejected(client, make_user, auth):
    r = client.post(f"{API}/reports", headers={**auth(make_user()), "Content-Type": "application/json"},
                    content='{"latitude": NaN, "longitude": 0, "damage_category": "pothole"}')
    assert r.status_code == 422


def test_report_from_analysis_copies_everything(client, make_user, auth, conn):
    u = make_user()
    h = auth(u)
    a = upload(client, h).json()
    r = client.post(f"{API}/reports", headers=h, json={**BASE, "analysis_id": a["analysis_id"]})
    assert r.status_code == 201, r.text
    b = r.json()
    assert b["source"] == "ai_model" and b["is_demo"] is False
    assert b["damage_category"] == "pothole" and b["confidence"] == 0.91  # highest-confidence detection
    assert b["image_url"] == a["image"]["url"] and b["annotated_image_url"] == a["annotated_image_url"]
    assert b["detection_count"] == 2 and [d["category"] for d in b["detections"]] == ["pothole", "longitudinal_crack"]
    assert all("id" in d and d["bbox"]["width"] > 0 for d in b["detections"])
    row = conn.execute("SELECT consumed_report_id FROM analyses WHERE id=%s", (a["analysis_id"],)).fetchone()
    assert row["consumed_report_id"] == b["id"]
    stored = conn.execute("SELECT model_name, is_demo FROM detections WHERE report_id=%s LIMIT 1", (b["id"],)).fetchone()
    assert stored == {"model_name": "YOLO-test", "is_demo": False}


def test_report_from_demo_analysis_is_ai_demo(make_client, make_user, auth):
    c = make_client(FakeAI(ai_payload("demo")))
    h = auth(make_user())
    aid = upload(c, h).json()["analysis_id"]
    b = c.post(f"{API}/reports", headers=h, json={**BASE, "analysis_id": aid}).json()
    assert b["source"] == "ai_demo" and b["is_demo"] is True and all(d["is_demo"] for d in b["detections"])


def test_category_override_and_confidence_rule(client, make_user, auth):
    h = auth(make_user())
    aid = analysis(client, h)
    b = client.post(f"{API}/reports", headers=h, json={**BASE, "analysis_id": aid,
                                                       "damage_category": "longitudinal_crack"}).json()
    assert b["damage_category"] == "longitudinal_crack" and b["confidence"] == 0.55
    aid2 = analysis(client, h)
    b2 = client.post(f"{API}/reports", headers=h, json={**BASE, "analysis_id": aid2, "damage_category": "other_damage"}).json()
    assert b2["damage_category"] == "other_damage" and b2["confidence"] is None  # no AI detection of that class


def test_analysis_without_detections_requires_category(make_client, make_user, auth):
    c = make_client(FakeAI(ai_payload(detections=[])))
    h = auth(make_user())
    aid = upload(c, h).json()["analysis_id"]
    r = c.post(f"{API}/reports", headers=h, json={**BASE, "analysis_id": aid})
    assert r.status_code == 422 and "damage_category" in r.json()["error"]["details"]
    ok = c.post(f"{API}/reports", headers=h, json={**BASE, "analysis_id": aid, "damage_category": "pothole"})
    assert ok.status_code == 201 and ok.json()["confidence"] is None and ok.json()["source"] == "ai_model"


def test_analysis_ownership_unknown_and_consumed(client, make_user, auth):
    owner, other = make_user(), make_user()
    aid = analysis(client, auth(owner))
    r = client.post(f"{API}/reports", headers=auth(other), json={**BASE, "analysis_id": aid})
    assert r.status_code == 404  # not revealed to other users
    r = client.post(f"{API}/reports", headers=auth(owner), json={**BASE, "analysis_id": "8f14e45f-ceea-467f-a0e6-0a0b1b4c4c11"})
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    assert client.post(f"{API}/reports", headers=auth(owner), json={**BASE, "analysis_id": aid}).status_code == 201
    again = client.post(f"{API}/reports", headers=auth(owner), json={**BASE, "analysis_id": aid})
    assert again.status_code == 409 and again.json()["error"]["code"] == "conflict"
    assert client.get(f"{API}/reports").json()["total"] == 1


def test_validation_failure_does_not_consume_analysis(client, make_user, auth):
    h = auth(make_user())
    aid = analysis(client, h)
    assert client.post(f"{API}/reports", headers=h, json={"analysis_id": aid, "latitude": 99, "longitude": 0}).status_code == 422
    assert client.post(f"{API}/reports", headers=h, json={**BASE, "analysis_id": aid}).status_code == 201


def test_client_cannot_inject_detections(client, make_user, auth):
    h = auth(make_user())
    aid = analysis(client, h)
    b = client.post(f"{API}/reports", headers=h, json={**BASE, "analysis_id": aid, "confidence": 0.99,
                    "detections": [{"category": "pothole", "confidence": 1}], "source": "seed_demo"}).json()
    assert b["source"] == "ai_model" and b["confidence"] == 0.91 and b["detection_count"] == 2


def test_notes(client, make_user, auth, insert_report):
    rid = insert_report()
    u = make_user(name="Bob")
    r = client.post(f"{API}/reports/{rid}/notes", headers=auth(u), json={"body": "  seen it "})
    assert r.status_code == 201
    n = r.json()
    assert n["body"] == "seen it" and n["author"] == {"id": u["id"], "display_name": "Bob"} and n["created_at"].endswith("Z")
    assert client.get(f"{API}/reports/{rid}").json()["notes"][0]["body"] == "seen it"
    for bad in ({"body": ""}, {"body": "   "}, {"body": "x" * 2001}, {}):
        assert client.post(f"{API}/reports/{rid}/notes", headers=auth(u), json=bad).status_code == 422
    assert client.post(f"{API}/reports/999/notes", headers=auth(u), json={"body": "x"}).status_code == 404


def test_delete_permissions_and_file_cleanup(client, make_user, auth):
    owner, other, admin = make_user(), make_user(), make_user("admin")
    h = auth(owner)
    a = upload(client, h).json()
    rid = client.post(f"{API}/reports", headers=h, json={**BASE, "analysis_id": a["analysis_id"]}).json()["id"]
    assert client.delete(f"{API}/reports/{rid}", headers=auth(other)).status_code == 403
    assert client.get(a["image"]["url"]).status_code == 200
    r = client.delete(f"{API}/reports/{rid}", headers=h)
    assert r.status_code == 204 and r.content == b""
    assert client.get(f"{API}/reports/{rid}").status_code == 404
    assert client.get(a["image"]["url"]).status_code == 404 and client.get(a["annotated_image_url"]).status_code == 404
    assert client.delete(f"{API}/reports/{rid}", headers=h).status_code == 404
    rid2 = client.post(f"{API}/reports", headers=h, json={**BASE, "damage_category": "pothole"}).json()["id"]
    assert client.delete(f"{API}/reports/{rid2}", headers=auth(admin)).status_code == 204


def test_get_report_not_found_and_weird_ids(client):
    assert client.get(f"{API}/reports/424242").status_code == 404
    assert client.get(f"{API}/reports/abc").status_code == 422
    assert client.get(f"{API}/reports/99999999999999999999999").status_code in (404, 422)
    assert client.get(f"{API}/reports/-1").status_code == 404
