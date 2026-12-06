"""All SQL for reports, detections and notes. Everything is parameterised; sort columns come from a whitelist."""
from __future__ import annotations

import math
import re
from typing import Any
from uuid import UUID

import psycopg

from app.constants import CATEGORY_LABELS, DEMO_SOURCES
from app.serializers import detection_out, detection_row, note_out, report_item
from app.store import analyses as analyses_store

_BASE = (
    "SELECT r.*, u.display_name AS creator_name, "
    "(SELECT count(*) FROM detections d WHERE d.report_id = r.id)::int AS detection_count "
    "FROM reports r LEFT JOIN users u ON u.id = r.user_id "
)
_SORTS = {
    "created_at": {"asc": "r.created_at ASC, r.id ASC", "desc": "r.created_at DESC, r.id DESC"},
    "confidence": {"asc": "r.confidence ASC NULLS LAST, r.id ASC", "desc": "r.confidence DESC NULLS LAST, r.id DESC"},
}
_CODE_RE = re.compile(r"(?:re-?)?0*(\d{1,15})", re.IGNORECASE)


class AnalysisNotFound(Exception):
    pass


class AnalysisConsumed(Exception):
    pass


class CategoryRequired(Exception):
    pass


def _like(s: str) -> str:
    return "%" + s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def _filters(search: str | None, category: str | None, status: str | None, include_demo: bool):
    where: list[str] = []
    params: dict[str, Any] = {}
    if category:
        where.append("r.damage_category = %(category)s")
        params["category"] = category
    if status:
        where.append("r.verification_status = %(status)s")
        params["status"] = status
    if not include_demo:
        where.append("NOT (r.source = ANY(%(demo)s))")
        params["demo"] = list(DEMO_SOURCES)
    s = (search or "").replace("\x00", "").strip()
    if s:
        ors = ["r.location_description ILIKE %(like)s", "r.description ILIKE %(like)s"]
        params["like"] = _like(s)
        m = _CODE_RE.fullmatch(s)
        if m:
            ors.append("r.id = %(sid)s")
            params["sid"] = int(m.group(1))
        low = s.lower()
        cats = [k for k, label in CATEGORY_LABELS.items() if low in label.lower()]
        if cats:
            ors.append("r.damage_category = ANY(%(cats)s)")
            params["cats"] = cats
        where.append("(" + " OR ".join(ors) + ")")
    return (" WHERE " + " AND ".join(where)) if where else "", params


def list_reports(conn: psycopg.Connection, *, search: str | None, category: str | None, status: str | None,
                 include_demo: bool, page: int, page_size: int, sort: str, order: str) -> dict:
    where, params = _filters(search, category, status, include_demo)
    total = conn.execute("SELECT count(*)::int AS n FROM reports r" + where, params).fetchone()["n"]
    rows = conn.execute(
        _BASE + where + " ORDER BY " + _SORTS[sort][order] + " LIMIT %(limit)s OFFSET %(offset)s",
        {**params, "limit": page_size, "offset": (page - 1) * page_size}).fetchall()
    return {"items": [report_item(r) for r in rows], "page": page, "page_size": page_size, "total": total,
            "total_pages": max(1, math.ceil(total / page_size))}


def get_detail(conn: psycopg.Connection, report_id: int) -> dict | None:
    row = conn.execute(_BASE + "WHERE r.id = %s", (report_id,)).fetchone()
    if row is None:
        return None
    dets = conn.execute("SELECT * FROM detections WHERE report_id = %s ORDER BY confidence DESC, id",
                        (report_id,)).fetchall()
    notes = conn.execute(
        "SELECT n.*, u.display_name AS author_name FROM report_notes n LEFT JOIN users u ON u.id = n.user_id "
        "WHERE n.report_id = %s ORDER BY n.created_at, n.id", (report_id,)).fetchall()
    return {**report_item(row), "detections": [detection_out(detection_row(d)) for d in dets],
            "notes": [note_out(n) for n in notes]}


def get_raw(conn: psycopg.Connection, report_id: int) -> dict | None:
    return conn.execute("SELECT * FROM reports WHERE id = %s", (report_id,)).fetchone()


def create(conn: psycopg.Connection, *, user_id: int, analysis_id: UUID | None, damage_category: str | None,
           latitude: float, longitude: float, location_description: str, description: str) -> int:
    """One transaction (the caller's connection block). Raises AnalysisNotFound/AnalysisConsumed/CategoryRequired."""
    image: dict[str, Any] = {}
    detections: list[dict] = []
    confidence = None
    source = "manual"
    model_name = model_version = None
    analysis = None
    if analysis_id is not None:
        analysis = analyses_store.get_for_update(conn, analysis_id)
        if analysis is None or analysis["user_id"] != user_id:
            raise AnalysisNotFound()
        if analysis["consumed_report_id"] is not None:
            raise AnalysisConsumed()
        detections = list(analysis["result"].get("detections", []))
        source = "ai_demo" if analysis["is_demo"] else "ai_model"
        model_name, model_version = analysis["model_name"], analysis["model_version"]
        image = {"image_path": analysis["image_path"], "annotated_image_path": analysis["annotated_image_path"],
                 "image_original_name": analysis["image_original_name"], "image_mime": analysis["image_mime"],
                 "image_size_bytes": analysis["image_size_bytes"], "image_width": analysis["image_width"],
                 "image_height": analysis["image_height"]}
        top = max(detections, key=lambda d: d["confidence"], default=None)
        if damage_category is None:
            if top is None:
                raise CategoryRequired()
            damage_category = top["category"]
        same = [d["confidence"] for d in detections if d["category"] == damage_category]
        confidence = max(same) if same else None
    elif damage_category is None:
        raise CategoryRequired()

    row = conn.execute(
        "INSERT INTO reports (user_id, image_path, annotated_image_path, image_original_name, image_mime, "
        "image_size_bytes, image_width, image_height, damage_category, confidence, latitude, longitude, "
        "location_description, description, source) "
        "VALUES (%(user_id)s, %(image_path)s, %(annotated_image_path)s, %(image_original_name)s, %(image_mime)s, "
        "%(image_size_bytes)s, %(image_width)s, %(image_height)s, %(cat)s, %(conf)s, %(lat)s, %(lng)s, %(loc)s, "
        "%(desc)s, %(source)s) RETURNING id",
        {"user_id": user_id, "image_path": None, "annotated_image_path": None, "image_original_name": None,
         "image_mime": None, "image_size_bytes": None, "image_width": None, "image_height": None, **image,
         "cat": damage_category, "conf": confidence, "lat": latitude, "lng": longitude,
         "loc": location_description, "desc": description, "source": source}).fetchone()
    report_id = row["id"]
    if detections:
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO detections (report_id, category, raw_label, confidence, bbox_x, bbox_y, bbox_w, bbox_h, "
                "is_demo, model_name, model_version) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                [(report_id, d["category"], d.get("raw_label", ""), d["confidence"], d["bbox"]["x"], d["bbox"]["y"],
                  d["bbox"]["width"], d["bbox"]["height"], bool(d.get("is_demo")), model_name, model_version)
                 for d in detections])
    if analysis is not None:
        analyses_store.mark_consumed(conn, analysis_id, report_id)
    return report_id


def set_status(conn: psycopg.Connection, report_id: int, status: str, note: str | None, user_id: int) -> bool:
    row = conn.execute("UPDATE reports SET verification_status = %s, updated_at = now() WHERE id = %s RETURNING id",
                       (status, report_id)).fetchone()
    if row is None:
        return False
    if note:
        add_note(conn, report_id, user_id, note)
    return True


def add_note(conn: psycopg.Connection, report_id: int, user_id: int, body: str) -> dict:
    return conn.execute(
        "INSERT INTO report_notes (report_id, user_id, body) VALUES (%s, %s, %s) RETURNING id, report_id, user_id, "
        "body, created_at", (report_id, user_id, body)).fetchone()


def delete(conn: psycopg.Connection, report_id: int) -> None:
    conn.execute("DELETE FROM reports WHERE id = %s", (report_id,))
