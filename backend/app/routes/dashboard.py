from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Query, Request

from app.serializers import iso
from app.store import stats

router = APIRouter()


@router.get("/dashboard/stats")
def dashboard_stats(request: Request, include_demo: bool = True):
    now = request.app.state.now()
    with request.app.state.db.connection() as conn:
        return stats.dashboard_stats(conn, include_demo, now.date())


@router.get("/analytics")
def analytics(request: Request, include_demo: bool = True, days: int = Query(30, ge=7, le=365),
              granularity: Literal["day", "week"] = "day"):
    now = request.app.state.now()
    with request.app.state.db.connection() as conn:
        data = stats.analytics(conn, include_demo, days, granularity, now.date())
    return {"includes_demo": data.pop("includes_demo"), "generated_at": iso(now), **data}
