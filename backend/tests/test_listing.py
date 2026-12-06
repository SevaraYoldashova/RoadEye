from datetime import timedelta

import pytest

from tests.conftest import FIXED_NOW

API = "/api/v1"


@pytest.fixture
def data(insert_report):
    d = lambda n: FIXED_NOW - timedelta(days=n)
    ids = {}
    ids["a"] = insert_report("pothole", 0.9, loc="Central Ave", desc="deep hole", created_at=d(1), source="ai_model")
    ids["b"] = insert_report("transverse_crack", 0.5, loc="Ruhabat St", created_at=d(2), status="verified")
    ids["c"] = insert_report("alligator_crack", None, loc="Demo Site 03 - Central Ave", created_at=d(3), source="seed_demo")
    ids["d"] = insert_report("pothole", 0.7, loc="100% sure_thing", desc="", created_at=d(4), source="ai_demo", status="rejected")
    ids["e"] = insert_report("other_damage", 0.3, loc="Mir Rd", created_at=d(5))
    return ids


def ids_of(r):
    assert r.status_code == 200, r.text
    return [i["id"] for i in r.json()["items"]]


def test_default_order_and_shape(client, data):
    r = client.get(f"{API}/reports")
    b = r.json()
    assert ids_of(r) == [data[k] for k in "abcde"]
    assert (b["page"], b["page_size"], b["total"], b["total_pages"]) == (1, 20, 5, 1)
    item = b["items"][0]
    assert item["code"] == f"RE-{data['a']:06d}" and item["detection_count"] == 0 and item["created_by"] is None
    assert b["items"][2]["is_demo"] is True and b["items"][0]["is_demo"] is False


def test_filters(client, data):
    assert ids_of(client.get(f"{API}/reports?category=pothole")) == [data["a"], data["d"]]
    assert ids_of(client.get(f"{API}/reports?status=verified")) == [data["b"]]
    assert ids_of(client.get(f"{API}/reports?include_demo=false")) == [data[k] for k in "abe"]
    assert ids_of(client.get(f"{API}/reports?include_demo=false&category=pothole")) == [data["a"]]
    assert client.get(f"{API}/reports?category=bogus").status_code == 422
    assert client.get(f"{API}/reports?status=bogus").json()["error"]["details"]["status"]
    assert client.get(f"{API}/reports?category=&status=").json()["total"] == 5  # blank == no filter


def test_search(client, data):
    assert ids_of(client.get(f"{API}/reports", params={"search": "central"})) == [data["a"], data["c"]]
    assert ids_of(client.get(f"{API}/reports", params={"search": "deep hole"})) == [data["a"]]
    assert ids_of(client.get(f"{API}/reports", params={"search": f"RE-{data['b']}"})) == [data["b"]]
    assert ids_of(client.get(f"{API}/reports", params={"search": f"re-{data['b']:06d}"})) == [data["b"]]
    assert ids_of(client.get(f"{API}/reports", params={"search": str(data["e"])})) == [data["e"]]
    assert ids_of(client.get(f"{API}/reports", params={"search": "Alligator"})) == [data["c"]]
    assert set(ids_of(client.get(f"{API}/reports", params={"search": "crack"}))) == {data["b"], data["c"]}
    assert ids_of(client.get(f"{API}/reports", params={"search": "nothing-matches"})) == []


def test_search_treats_like_wildcards_literally(client, data):
    assert ids_of(client.get(f"{API}/reports", params={"search": "100%"})) == [data["d"]]
    assert ids_of(client.get(f"{API}/reports", params={"search": "sure_thing"})) == [data["d"]]
    assert ids_of(client.get(f"{API}/reports", params={"search": "%"})) == [data["d"]]
    assert ids_of(client.get(f"{API}/reports", params={"search": "_"})) == [data["d"]]


@pytest.mark.parametrize("evil", ["' OR '1'='1", "'; DROP TABLE reports; --", "x' UNION SELECT * FROM users --",
                                  "\\", "RE-99999999999999999999999"])
def test_sql_injection_style_input_is_inert(client, data, evil):
    r = client.get(f"{API}/reports", params={"search": evil})
    assert r.status_code in (200, 422), r.text
    if r.status_code == 200:
        assert r.json()["total"] == 0
    assert client.get(f"{API}/reports").json()["total"] == 5  # table intact


@pytest.mark.parametrize("param", ["sort=created_at;DROP TABLE reports", "sort=password_hash", "order=sideways",
                                   "sort=id", "page=0", "page=abc", "page_size=0", "page_size=501", "page_size=-5"])
def test_bad_params_rejected(client, data, param):
    r = client.get(f"{API}/reports?{param}")
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"


def test_sort_and_pagination(client, data):
    assert ids_of(client.get(f"{API}/reports?order=asc")) == [data[k] for k in "edcba"]
    # confidence desc: 0.9, 0.7, 0.5, 0.3, then NULL last
    assert ids_of(client.get(f"{API}/reports?sort=confidence&order=desc")) == [data[k] for k in "adbec"]
    assert ids_of(client.get(f"{API}/reports?sort=confidence&order=asc")) == [data[k] for k in "ebdac"]
    r1 = client.get(f"{API}/reports?page_size=2&page=1").json()
    r3 = client.get(f"{API}/reports?page_size=2&page=3").json()
    r9 = client.get(f"{API}/reports?page_size=2&page=9").json()
    assert (r1["total"], r1["total_pages"], len(r1["items"])) == (5, 3, 2)
    assert [i["id"] for i in r3["items"]] == [data["e"]] and r9["items"] == [] and r9["total"] == 5
    assert client.get(f"{API}/reports?page_size=500").json()["page_size"] == 500
    assert client.get(f"{API}/reports", params={"search": "zzz"}).json()["total_pages"] == 1


def test_nul_byte_in_search_does_not_crash(client, data):
    r = client.get(f"{API}/reports", params={"search": "Central\x00"})
    assert r.status_code == 200 and ids_of(r) == [data["a"], data["c"]]
