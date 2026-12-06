from datetime import timedelta

from tests.conftest import FIXED_NOW

API = "/api/v1"
D = lambda days, hours=0: FIXED_NOW - timedelta(days=days) + timedelta(hours=hours)
# FIXED_NOW = Fri 2026-11-27 12:00 UTC


def build(insert_report, conn, make_user):
    u = make_user()
    insert_report("pothole", 0.95, 37.951, 58.381, "Site A", created_at=D(0), source="ai_model", user_id=u["id"])
    insert_report("pothole", 0.05, 37.954, 58.384, "Site A", created_at=D(0, -6), source="manual", status="verified")
    insert_report("longitudinal_crack", 0.55, 37.951, 58.381, "Site A", created_at=D(1), source="ai_model", status="verified")
    insert_report("transverse_crack", 0.60, 37.99, 58.40, "Site B", created_at=D(3), source="seed_demo")
    insert_report("alligator_crack", 1.0, 37.99, 58.40, "Site B", created_at=D(3, -2), source="ai_demo", status="rejected")
    insert_report("other_damage", None, 37.80, 58.20, "", created_at=D(10), source="manual")
    insert_report("pothole", 0.30, 37.80, 58.20, "Site C", created_at=D(40), source="ai_model")  # outside 30 days


def test_dashboard_stats_exact(client, insert_report, conn, make_user):
    build(insert_report, conn, make_user)
    b = client.get(f"{API}/dashboard/stats").json()
    assert b["includes_demo"] is True
    assert b["totals"] == {"total_reports": 7, "potholes": 3, "cracks": 3, "verified": 2, "demo_reports": 2}
    assert len(b["over_time"]) == 30
    assert b["over_time"][0] == {"date": "2026-10-29", "count": 0} and b["over_time"][-1] == {"date": "2026-11-27", "count": 2}
    counts = {x["date"]: x["count"] for x in b["over_time"]}
    assert counts["2026-11-26"] == 1 and counts["2026-11-24"] == 2 and counts["2026-11-17"] == 1
    assert counts["2026-11-23"] == 0 and sum(counts.values()) == 6  # the 40-day-old one is outside the window
    assert b["categories"] == [
        {"category": "pothole", "label": "Pothole", "count": 3},
        {"category": "longitudinal_crack", "label": "Longitudinal Crack", "count": 1},
        {"category": "transverse_crack", "label": "Transverse Crack", "count": 1},
        {"category": "alligator_crack", "label": "Alligator Crack", "count": 1},
        {"category": "other_damage", "label": "Other Road Damage", "count": 1}]
    assert b["locations"] == [{"label": "Site A", "count": 3}, {"label": "Site B", "count": 2}, {"label": "Site C", "count": 1}]


def test_dashboard_stats_exclude_demo(client, insert_report, conn, make_user):
    build(insert_report, conn, make_user)
    b = client.get(f"{API}/dashboard/stats?include_demo=false").json()
    assert b["includes_demo"] is False
    assert b["totals"] == {"total_reports": 5, "potholes": 3, "cracks": 1, "verified": 2, "demo_reports": 0}
    assert sum(x["count"] for x in b["over_time"]) == 4
    assert [x["count"] for x in b["categories"]] == [3, 1, 0, 0, 1]
    assert {x["label"]: x["count"] for x in b["locations"]} == {"Site A": 3, "Site C": 1}


def test_dashboard_empty_database(client):
    b = client.get(f"{API}/dashboard/stats").json()
    assert b["totals"] == {"total_reports": 0, "potholes": 0, "cracks": 0, "verified": 0, "demo_reports": 0}
    assert len(b["over_time"]) == 30 and b["locations"] == [] and len(b["categories"]) == 5


def test_locations_capped_at_8(client, insert_report):
    for i in range(12):
        for _ in range(12 - i):
            insert_report(loc=f"Place {i:02d}")
    b = client.get(f"{API}/dashboard/stats").json()["locations"]
    assert len(b) == 8 and b[0] == {"label": "Place 00", "count": 12} and b[-1]["label"] == "Place 07"


def test_analytics_exact(client, insert_report, conn, make_user):
    build(insert_report, conn, make_user)
    b = client.get(f"{API}/analytics?days=30").json()
    assert b["includes_demo"] is True and b["generated_at"] == "2026-11-27T12:00:00Z"
    assert sum(x["count"] for x in b["categories"]) == 6 and b["categories"][0]["count"] == 2  # 40-day-old excluded
    assert len(b["timeline"]) == 30 and b["timeline"][-1] == {"date": "2026-11-27", "count": 2}
    assert b["verification"] == [{"status": "unverified", "label": "Unverified", "count": 3},
                                 {"status": "verified", "label": "Verified", "count": 2},
                                 {"status": "rejected", "label": "Rejected", "count": 1}]
    geo = b["geographic"]
    assert geo[0] == {"latitude": 37.95, "longitude": 58.38, "count": 3, "label": "Site A"}
    assert geo[1] == {"latitude": 37.99, "longitude": 58.4, "count": 2, "label": "Site B"}
    assert geo[2] == {"latitude": 37.8, "longitude": 58.2, "count": 1, "label": ""}
    dist = b["confidence_distribution"]
    assert len(dist) == 10 and dist[0] == {"from": 0.0, "to": 0.1, "count": 1}  # 0.05
    # in-window confidences 0.95, 0.05, 0.55, 0.60, 1.0 (NULL excluded) -> buckets 9, 0, 5, 6, 9 (1.0 joins the last bucket)
    assert [x["count"] for x in dist] == [1, 0, 0, 0, 0, 1, 1, 0, 0, 2]
    assert (dist[9]["from"], dist[9]["to"]) == (0.9, 1.0)


def test_analytics_exclude_demo_and_window(client, insert_report, conn, make_user):
    build(insert_report, conn, make_user)
    b = client.get(f"{API}/analytics?days=7&include_demo=false").json()
    assert len(b["timeline"]) == 7 and sum(x["count"] for x in b["timeline"]) == 3
    assert sum(x["count"] for x in b["categories"]) == 3
    assert sum(x["count"] for x in b["verification"]) == 3
    assert sum(x["count"] for x in b["confidence_distribution"]) == 3
    wide = client.get(f"{API}/analytics?days=365").json()
    assert sum(x["count"] for x in wide["categories"]) == 7 and len(wide["timeline"]) == 365


def test_analytics_weekly_buckets_start_on_monday(client, insert_report):
    # Fri 2026-11-27: Monday of that week is 2026-11-23. Window of 14 days starts Sat 2026-11-14 (week of 11-09).
    insert_report(created_at=D(0))           # Fri 11-27 -> week 11-23
    insert_report(created_at=D(4))           # Mon 11-23 -> week 11-23
    insert_report(created_at=D(5))           # Sun 11-22 -> week 11-16
    insert_report(created_at=D(13))          # Sat 11-14 -> week 11-09 (first, partial week)
    b = client.get(f"{API}/analytics?days=14&granularity=week").json()
    assert b["timeline"] == [{"date": "2026-11-09", "count": 1}, {"date": "2026-11-16", "count": 1},
                             {"date": "2026-11-23", "count": 2}]


def test_analytics_param_validation(client):
    for q in ("days=6", "days=366", "days=x", "granularity=month"):
        assert client.get(f"{API}/analytics?{q}").status_code == 422
