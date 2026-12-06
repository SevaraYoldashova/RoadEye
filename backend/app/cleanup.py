from __future__ import annotations

import logging
from pathlib import Path

from app.db import Database
from app.store import analyses as analyses_store

log = logging.getLogger("roadeye.cleanup")


def cleanup_analyses(db: Database, upload_dir: Path, max_age_hours: float = 24.0) -> int:
    """Delete analyses that were never saved as a report, with their files."""
    with db.connection() as conn:
        rows = analyses_store.delete_stale(conn, max_age_hours)
    for row in rows:
        for name in (row["image_path"], row["annotated_image_path"]):
            try:
                (upload_dir / name).unlink(missing_ok=True)
            except OSError:
                log.warning("could not remove file", extra={"file": name})
    if rows:
        log.info("removed stale analyses", extra={"count": len(rows)})
    return len(rows)
