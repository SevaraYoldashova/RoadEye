from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from app.constants import CATEGORY_LABELS, DEMO_SOURCES


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def num(v: Any) -> float | None:
    return None if v is None else float(v) if isinstance(v, Decimal) else v


def public_user(uid: int | None, name: str | None) -> dict | None:
    return None if uid is None else {"id": uid, "display_name": name}


def upload_url(path: str | None) -> str | None:
    return f"/uploads/{path}" if path else None


def report_item(r: dict) -> dict:
    return {
        "id": r["id"],
        "code": f"RE-{r['id']:06d}",
        "damage_category": r["damage_category"],
        "category_label": CATEGORY_LABELS[r["damage_category"]],
        "confidence": num(r["confidence"]),
        "latitude": r["latitude"],
        "longitude": r["longitude"],
        "location_description": r["location_description"],
        "description": r["description"],
        "verification_status": r["verification_status"],
        "source": r["source"],
        "is_demo": r["source"] in DEMO_SOURCES,
        "image_url": upload_url(r["image_path"]),
        "annotated_image_url": upload_url(r["annotated_image_path"]),
        "detection_count": r["detection_count"],
        "created_by": public_user(r["user_id"], r.get("creator_name")),
        "created_at": iso(r["created_at"]),
        "updated_at": iso(r["updated_at"]),
    }


def detection_out(d: dict, *, with_id: bool = True) -> dict:
    out = {
        "category": d["category"],
        "category_label": CATEGORY_LABELS[d["category"]],
        "raw_label": d["raw_label"],
        "confidence": num(d["confidence"]),
        "bbox": d["bbox"],
        "is_demo": d["is_demo"],
    }
    return {"id": d["id"], **out} if with_id else out


def detection_row(d: dict) -> dict:
    return {**d, "bbox": {"x": d["bbox_x"], "y": d["bbox_y"], "width": d["bbox_w"], "height": d["bbox_h"]}}


def note_out(n: dict) -> dict:
    return {"id": n["id"], "body": n["body"], "author": public_user(n["user_id"], n.get("author_name")),
            "created_at": iso(n["created_at"])}
