"""Dashboard + analytics aggregates, computed in SQL. All bucketing is in UTC."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import psycopg

from app.constants import CATEGORIES, CATEGORY_LABELS, CRACK_CATEGORIES, DEMO_SOURCES, STATUS_LABELS, STATUSES

_DEMO_FILTER = "(%(inc)s OR NOT (r.source = ANY(%(demo)s)))"
_BUCKET_EXPR = {  # fixed whitelist, never user text
    "day": "(r.created_at AT TIME ZONE 'UTC')::date",
    "week": "date_trunc('week', r.created_at AT TIME ZONE 'UTC')::date",  # PostgreSQL weeks start on Monday
}
_SINCE = "r.created_at >= (%(since)s::date)::timestamp AT TIME ZONE 'UTC'"


def _base(include_demo: bool) -> dict[str, Any]:
    return {"inc": include_demo, "demo": list(DEMO_SOURCES)}


def _timeline(conn, buckets: list[date], granularity: str, params: dict, extra: str = "") -> list[dict]:
    rows = conn.execute(
        "SELECT b.day, count(r.id)::int AS n FROM unnest(%(buckets)s::date[]) AS b(day) "
        f"LEFT JOIN reports r ON {_BUCKET_EXPR[granularity]} = b.day AND {_DEMO_FILTER}{extra} "
        "GROUP BY b.day ORDER BY b.day", {**params, "buckets": buckets}).fetchall()
    return [{"date": r["day"].isoformat(), "count": r["n"]} for r in rows]


def _categories(conn, params: dict, extra: str = "") -> list[dict]:
    rows = conn.execute(f"SELECT r.damage_category AS k, count(*)::int AS n FROM reports r WHERE {_DEMO_FILTER}{extra} "
                        "GROUP BY r.damage_category", params).fetchall()
    counts = {r["k"]: r["n"] for r in rows}
    return [{"category": c, "label": CATEGORY_LABELS[c], "count": counts.get(c, 0)} for c in CATEGORIES]


def dashboard_stats(conn: psycopg.Connection, include_demo: bool, today: date) -> dict:
    params = _base(include_demo)
    t = conn.execute(
        "SELECT count(*)::int AS total, "
        "count(*) FILTER (WHERE r.damage_category = 'pothole')::int AS potholes, "
        "count(*) FILTER (WHERE r.damage_category = ANY(%(cracks)s))::int AS cracks, "
        "count(*) FILTER (WHERE r.verification_status = 'verified')::int AS verified, "
        "count(*) FILTER (WHERE r.source = ANY(%(demo)s))::int AS demo_reports "
        f"FROM reports r WHERE {_DEMO_FILTER}", {**params, "cracks": list(CRACK_CATEGORIES)}).fetchone()
    days = [today - timedelta(days=i) for i in range(29, -1, -1)]
    locations = conn.execute(
        f"SELECT r.location_description AS label, count(*)::int AS n FROM reports r WHERE {_DEMO_FILTER} "
        "AND r.location_description <> '' GROUP BY r.location_description ORDER BY n DESC, label LIMIT 8",
        params).fetchall()
    return {
        "includes_demo": include_demo,
        "totals": {"total_reports": t["total"], "potholes": t["potholes"], "cracks": t["cracks"],
                   "verified": t["verified"], "demo_reports": t["demo_reports"]},
        "over_time": _timeline(conn, days, "day", params),
        "categories": _categories(conn, params),
        "locations": [{"label": r["label"], "count": r["n"]} for r in locations],
    }


def analytics(conn: psycopg.Connection, include_demo: bool, days: int, granularity: str, today: date) -> dict:
    """Every section covers the same window: the last `days` days including today (UTC)."""
    since = today - timedelta(days=days - 1)
    params = {**_base(include_demo), "since": since}
    if granularity == "week":
        cur = since - timedelta(days=since.weekday())
        buckets = []
        while cur <= today:
            buckets.append(cur)
            cur += timedelta(days=7)
    else:
        buckets = [since + timedelta(days=i) for i in range(days)]
    extra = f" AND {_SINCE}"

    ver = {r["k"]: r["n"] for r in conn.execute(
        f"SELECT r.verification_status AS k, count(*)::int AS n FROM reports r WHERE {_DEMO_FILTER}{extra} "
        "GROUP BY r.verification_status", params).fetchall()}
    geo = conn.execute(
        "SELECT round(r.latitude::numeric, 2)::float8 AS lat, round(r.longitude::numeric, 2)::float8 AS lng, "
        "count(*)::int AS n, coalesce(mode() WITHIN GROUP (ORDER BY NULLIF(r.location_description, '')), '') AS label "
        f"FROM reports r WHERE {_DEMO_FILTER}{extra} GROUP BY 1, 2 ORDER BY n DESC, lat, lng LIMIT 500",
        params).fetchall()
    buckets_conf = {r["b"]: r["n"] for r in conn.execute(
        "SELECT LEAST(floor(r.confidence * 10), 9)::int AS b, count(*)::int AS n FROM reports r "
        f"WHERE r.confidence IS NOT NULL AND {_DEMO_FILTER}{extra} GROUP BY 1", params).fetchall()}
    return {
        "includes_demo": include_demo,
        "categories": _categories(conn, params, extra),
        "timeline": _timeline(conn, buckets, granularity, params, extra),
        "verification": [{"status": s, "label": STATUS_LABELS[s], "count": ver.get(s, 0)} for s in STATUSES],
        "geographic": [{"latitude": r["lat"], "longitude": r["lng"], "count": r["n"], "label": r["label"]} for r in geo],
        "confidence_distribution": [{"from": round(i / 10, 1), "to": round((i + 1) / 10, 1),
                                     "count": buckets_conf.get(i, 0)} for i in range(10)],
    }
