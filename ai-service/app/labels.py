"""Map raw model labels to the five RoadEye damage categories.

The mapping is derived from the labels actually emitted by the loaded weights
(`model.names`); nothing is assumed about the weights beforehand.
"""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Dict, Iterable, Optional

log = logging.getLogger("roadeye.labels")

CATEGORIES = ("pothole", "longitudinal_crack", "transverse_crack", "alligator_crack", "other_damage")
CATEGORY_LABELS: Dict[str, str] = {
    "pothole": "Pothole",
    "longitudinal_crack": "Longitudinal Crack",
    "transverse_crack": "Transverse Crack",
    "alligator_crack": "Alligator Crack",
    "other_damage": "Other Road Damage",
}
CATEGORY_COLORS: Dict[str, str] = {
    "pothole": "#DC2626",
    "longitudinal_crack": "#D97706",
    "transverse_crack": "#2563EB",
    "alligator_crack": "#7C3AED",
    "other_damage": "#475569",
}

# RDD (Road Damage Detection) codes.
_CODE_MAP = {
    "d00": "longitudinal_crack",
    "d01": "longitudinal_crack",
    "d10": "transverse_crack",
    "d11": "transverse_crack",
    "d20": "alligator_crack",
    "d40": "pothole",
}
_KEYWORDS = (
    ("longitudinal", "longitudinal_crack"),
    ("transverse", "transverse_crack"),
    ("alligator", "alligator_crack"),
    ("fatigue", "alligator_crack"),
    ("pothole", "pothole"),
)
_CODE_RE = re.compile(r"(?<![a-z0-9])d(\d{2})(?!\d)")


def _key(raw: str) -> str:
    """Case/space/underscore/punctuation-insensitive lookup key."""
    return re.sub(r"[^a-z0-9]+", "", str(raw).lower())


def builtin_category(raw: str) -> Optional[str]:
    """Return the built-in category for a raw label, or None when unrecognised."""
    s = str(raw).lower().strip()
    m = _CODE_RE.search(s)
    if m and ("d" + m.group(1)) in _CODE_MAP:
        return _CODE_MAP["d" + m.group(1)]
    flat = _key(s)
    for kw, cat in _KEYWORDS:
        if kw in flat:
            return cat
    return None


def load_override(path: Optional[str]) -> Dict[str, str]:
    """Load a JSON {raw_label: category} override file. Invalid entries raise ValueError."""
    if not path:
        return {}
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("label map must be a JSON object {raw_label: category}")
    out: Dict[str, str] = {}
    for k, v in data.items():
        if v not in CATEGORIES:
            raise ValueError(f"label map: {k!r} -> {v!r} is not one of {', '.join(CATEGORIES)}")
        out[str(k)] = v
    return out


class LabelMapper:
    def __init__(self, override: Optional[Dict[str, str]] = None):
        self._override = {_key(k): v for k, v in (override or {}).items()}

    def lookup(self, raw: str) -> tuple[str, bool]:
        """Return (category, recognised). recognised is False for the other_damage fallback."""
        k = _key(raw)
        if k in self._override:
            return self._override[k], True
        cat = builtin_category(raw)
        if cat:
            return cat, True
        return "other_damage", False

    def category(self, raw: str) -> str:
        return self.lookup(raw)[0]

    def describe(self, raw_labels: Iterable[str]) -> tuple[Dict[str, str], list[str]]:
        mapping: Dict[str, str] = {}
        unmapped: list[str] = []
        for raw in raw_labels:
            cat, ok = self.lookup(raw)
            mapping[raw] = cat
            if not ok:
                unmapped.append(raw)
        return mapping, unmapped
