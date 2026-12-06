"""Enumerations shared across the backend (mirrors docs/API_CONTRACT.md)."""

CATEGORY_LABELS: dict[str, str] = {
    "pothole": "Pothole",
    "longitudinal_crack": "Longitudinal Crack",
    "transverse_crack": "Transverse Crack",
    "alligator_crack": "Alligator Crack",
    "other_damage": "Other Road Damage",
}
CATEGORIES = tuple(CATEGORY_LABELS)
CRACK_CATEGORIES = ("longitudinal_crack", "transverse_crack", "alligator_crack")

STATUS_LABELS: dict[str, str] = {
    "unverified": "Unverified",
    "verified": "Verified",
    "rejected": "Rejected",
}
STATUSES = tuple(STATUS_LABELS)

SOURCES = ("ai_model", "ai_demo", "manual", "seed_demo")
DEMO_SOURCES = ("ai_demo", "seed_demo")
ROLES = ("user", "reviewer", "admin")

MIN_CONFIDENCE = 0.05
MAX_CONFIDENCE = 0.95

DISCLAIMER = "Preliminary AI observation. Requires human verification."
DEMO_NOTICE = "DEMO MODE: sample detections, not real AI output."

ACCEPTED_MIME_TYPES = ["image/jpeg", "image/png", "image/webp"]
