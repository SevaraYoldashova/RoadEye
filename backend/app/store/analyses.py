from __future__ import annotations

from datetime import datetime
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb


def insert(conn: psycopg.Connection, *, analysis_id: UUID, user_id: int, image_path: str, annotated_path: str,
           original_name: str, mime: str, fmt: str, size: int, width: int, height: int, mode: str, is_demo: bool,
           model_name: str | None, model_version: str | None, threshold: float, processing_ms: int,
           result: dict) -> datetime:
    row = conn.execute(
        "INSERT INTO analyses (id, user_id, image_path, annotated_image_path, image_original_name, image_mime, "
        "image_format, image_size_bytes, image_width, image_height, mode, is_demo, model_name, model_version, "
        "confidence_threshold, processing_ms, result) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING created_at",
        (analysis_id, user_id, image_path, annotated_path, original_name, mime, fmt, size, width, height, mode,
         is_demo, model_name, model_version, threshold, processing_ms, Jsonb(result))).fetchone()
    return row["created_at"]


def get_for_update(conn: psycopg.Connection, analysis_id: UUID) -> dict | None:
    return conn.execute("SELECT * FROM analyses WHERE id = %s FOR UPDATE", (analysis_id,)).fetchone()


def mark_consumed(conn: psycopg.Connection, analysis_id: UUID, report_id: int) -> None:
    conn.execute("UPDATE analyses SET consumed_report_id = %s WHERE id = %s", (report_id, analysis_id))


def delete_stale(conn: psycopg.Connection, max_age_hours: float) -> list[dict]:
    """Remove unconsumed analyses older than the cutoff; returns their file paths for deletion."""
    return conn.execute(
        "DELETE FROM analyses WHERE consumed_report_id IS NULL AND created_at < now() - make_interval(secs => %s) "
        "RETURNING image_path, annotated_image_path", (max_age_hours * 3600,)).fetchall()
