"""Demo data. Everything created here is clearly marked: source='seed_demo', no user, no images, 'Demo Site' labels."""
from __future__ import annotations

import logging
import math
import random
from datetime import datetime, timedelta, timezone

from app.config import Settings
from app.db import Database
from app.security import hash_password
from app.store import users as users_store

log = logging.getLogger("roadeye.seed")
SEED_LOCK_KEY = 727_002
SEED_COUNT = 45
SEED_RNG = 20261127
STREETS = ["Central Ave", "Independence St", "Magtymguly Ave", "Bitarap Ave", "Garashsyzlyk St", "Ruhabat St",
           "Archabil Ave", "Oguzhan St", "Mir Rd", "Saparmyrat Turkmenbashy Ave"]
CATEGORY_WEIGHTS = [("pothole", 35), ("longitudinal_crack", 18), ("transverse_crack", 17), ("alligator_crack", 18),
                    ("other_damage", 12)]


def seed_demo(db: Database, settings: Settings, now: datetime | None = None) -> dict:
    """Idempotent: creates the demo admin if missing and the demo reports only if no seed_demo row exists."""
    now = now or datetime.now(timezone.utc)
    out = {"user_created": False, "reports_created": 0}
    with db.connection() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (SEED_LOCK_KEY,))
        if conn.execute("SELECT 1 FROM users WHERE email = %s", (settings.demo_user_email.lower(),)).fetchone() is None:
            out["user_created"] = users_store.create_if_missing(
                conn, settings.demo_user_email, hash_password(settings.demo_user_password), "Demo Admin", "admin")
        if conn.execute("SELECT 1 FROM reports WHERE source = 'seed_demo' LIMIT 1").fetchone():
            return out
        rng = random.Random(SEED_RNG)
        cats, weights = zip(*CATEGORY_WEIGHTS)
        for i in range(SEED_COUNT):
            cat = rng.choices(cats, weights)[0]
            conf = round(rng.uniform(0.35, 0.97), 4)
            roll = rng.random()
            status = "verified" if roll < 0.30 else "rejected" if roll < 0.37 else "unverified"
            radius, theta = 4.0 * math.sqrt(rng.random()), rng.uniform(0, 2 * math.pi)  # km, within ~4 km of centre
            lat = settings.map_default_lat + radius * math.cos(theta) / 111.32
            lng = settings.map_default_lng + radius * math.sin(theta) / (111.32 * math.cos(math.radians(settings.map_default_lat)))
            created = now - timedelta(days=rng.uniform(0, 40))
            site = f"Demo Site {rng.randint(1, 12):02d} - {rng.choice(STREETS)}"
            rid = conn.execute(
                "INSERT INTO reports (user_id, damage_category, confidence, latitude, longitude, location_description, "
                "description, verification_status, source, created_at, updated_at) "
                "VALUES (NULL, %s, %s, %s, %s, %s, %s, %s, 'seed_demo', %s, %s) RETURNING id",
                (cat, conf, round(lat, 6), round(lng, 6), site, "Demonstration record (seed data), not a real observation.",
                 status, created, created)).fetchone()["id"]
            dets = [(cat, conf)]
            for _ in range(rng.choice([0, 0, 1, 2])):
                dets.append((rng.choices(cats, weights)[0], round(rng.uniform(0.25, conf), 4)))
            with conn.cursor() as cur:
                cur.executemany(
                    "INSERT INTO detections (report_id, category, raw_label, confidence, bbox_x, bbox_y, bbox_w, bbox_h, "
                    "is_demo, model_name, created_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,true,'demo-seed',%s)",
                    [(rid, c, f"demo:{c}", cf, *_bbox(rng), created) for c, cf in dets])
            out["reports_created"] += 1
    log.info("demo data seeded", extra=out)
    return out


def _bbox(rng: random.Random) -> tuple[float, float, float, float]:
    w, h = rng.uniform(0.08, 0.35), rng.uniform(0.06, 0.25)
    return round(rng.uniform(0, 1 - w), 4), round(rng.uniform(0, 1 - h), 4), round(w, 4), round(h, 4)
