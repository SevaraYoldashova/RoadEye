from __future__ import annotations

import logging
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, Field, field_validator

from app.constants import CATEGORIES, STATUSES
from app.deps import current_user, require_roles
from app.errors import AppError, conflict, forbidden, not_found, validation_error
from app.serializers import iso, note_out, public_user
from app.store import reports as store

router = APIRouter()
log = logging.getLogger("roadeye.reports")
_NOT_FINITE = {"allow_inf_nan": False}


class ReportCreate(BaseModel):
    analysis_id: UUID | None = None
    damage_category: Literal["pothole", "longitudinal_crack", "transverse_crack", "alligator_crack",
                             "other_damage"] | None = None
    latitude: float = Field(ge=-90, le=90, **_NOT_FINITE)
    longitude: float = Field(ge=-180, le=180, **_NOT_FINITE)
    location_description: str = Field("", max_length=300)
    description: str = Field("", max_length=2000)

    @field_validator("location_description", "description", mode="before")
    @classmethod
    def _none_to_empty(cls, v):
        return "" if v is None else v.strip() if isinstance(v, str) else v


class StatusUpdate(BaseModel):
    status: Literal["unverified", "verified", "rejected"]
    note: str | None = Field(None, max_length=2000)


class NoteCreate(BaseModel):
    body: str = Field(max_length=2000)

    @field_validator("body")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("must not be empty")
        return v


def _choice(value: str | None, allowed: tuple[str, ...], name: str) -> str | None:
    if value is None or value == "":
        return None
    if value not in allowed:
        raise validation_error({name: f"must be one of: {', '.join(allowed)}"})
    return value


@router.get("/reports")
def list_reports(request: Request, search: str | None = Query(None, max_length=200), category: str | None = None,
                 status: str | None = None, include_demo: bool = True, page: int = Query(1, ge=1, le=1_000_000),
                 page_size: int = Query(20, ge=1, le=500), sort: Literal["created_at", "confidence"] = "created_at",
                 order: Literal["asc", "desc"] = "desc"):
    category = _choice(category, CATEGORIES, "category")
    status = _choice(status, STATUSES, "status")
    with request.app.state.db.connection() as conn:
        return store.list_reports(conn, search=search, category=category, status=status, include_demo=include_demo,
                                  page=page, page_size=page_size, sort=sort, order=order)


@router.post("/reports", status_code=201)
def create_report(body: ReportCreate, request: Request, user: dict = Depends(current_user)):
    try:
        with request.app.state.db.connection() as conn:
            rid = store.create(conn, user_id=user["id"], analysis_id=body.analysis_id,
                               damage_category=body.damage_category, latitude=body.latitude,
                               longitude=body.longitude, location_description=body.location_description,
                               description=body.description)
            return store.get_detail(conn, rid)
    except store.AnalysisNotFound:
        raise not_found("Analysis not found") from None
    except store.AnalysisConsumed:
        raise conflict("This analysis has already been saved as a report") from None
    except store.CategoryRequired:
        raise validation_error({"damage_category": "required when the analysis has no detections or no analysis_id "
                                                   "is given"}) from None


@router.get("/reports/{report_id}")
def get_report(report_id: int, request: Request):
    with request.app.state.db.connection() as conn:
        detail = store.get_detail(conn, _id(report_id))
    if detail is None:
        raise not_found("Report not found")
    return detail


def _id(report_id: int) -> int:
    if report_id < 1 or report_id > 2**62:
        raise not_found("Report not found")
    return report_id


@router.patch("/reports/{report_id}/status")
def update_status(report_id: int, body: StatusUpdate, request: Request,
                  user: dict = Depends(require_roles("reviewer", "admin"))):
    note = (body.note or "").strip() or None
    with request.app.state.db.connection() as conn:
        if not store.set_status(conn, _id(report_id), body.status, note, user["id"]):
            raise not_found("Report not found")
        return store.get_detail(conn, report_id)


@router.post("/reports/{report_id}/notes", status_code=201)
def add_note(report_id: int, body: NoteCreate, request: Request, user: dict = Depends(current_user)):
    with request.app.state.db.connection() as conn:
        if store.get_raw(conn, _id(report_id)) is None:
            raise not_found("Report not found")
        row = store.add_note(conn, report_id, user["id"], body.body)
    return note_out({**row, "author_name": user["display_name"]})


@router.delete("/reports/{report_id}", status_code=204)
def delete_report(report_id: int, request: Request, user: dict = Depends(current_user)):
    s = request.app.state.settings
    with request.app.state.db.connection() as conn:
        row = store.get_raw(conn, _id(report_id))
        if row is None:
            raise not_found("Report not found")
        if user["role"] != "admin" and row["user_id"] != user["id"]:
            raise forbidden("Only the report owner or an admin can delete this report")
        store.delete(conn, report_id)
    for name in (row["image_path"], row["annotated_image_path"]):  # after commit; best effort
        if name:
            try:
                (s.upload_path / name).unlink(missing_ok=True)
            except OSError:
                log.warning("could not remove file", extra={"file": name})
    return Response(status_code=204)
