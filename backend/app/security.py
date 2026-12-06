from __future__ import annotations

from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

ALGORITHM = "HS256"
MAX_PASSWORD_BYTES = 72  # bcrypt limit
BCRYPT_ROUNDS = 12  # tests lower this for speed
_DUMMY_HASH = bcrypt.hashpw(b"roadeye-dummy-password", bcrypt.gensalt(rounds=10)).decode()


def hash_password(password: str) -> str:
    raw = password.encode()
    if len(raw) > MAX_PASSWORD_BYTES:
        raise ValueError(f"password must be at most {MAX_PASSWORD_BYTES} bytes")
    return bcrypt.hashpw(raw, bcrypt.gensalt(rounds=BCRYPT_ROUNDS)).decode()


def verify_password(password: str, password_hash: str | None) -> bool:
    """Constant-ish time: verifies against a dummy hash when the user is unknown."""
    try:
        return bcrypt.checkpw(password.encode(), (password_hash or _DUMMY_HASH).encode()) and password_hash is not None
    except ValueError:
        return False


def create_token(user_id: int, secret: str, ttl_hours: float, now: datetime) -> tuple[str, datetime]:
    exp = now + timedelta(hours=ttl_hours)
    token = jwt.encode({"sub": str(user_id), "iat": int(now.timestamp()), "exp": int(exp.timestamp())},
                       secret, algorithm=ALGORITHM)
    return token, exp


def decode_token(token: str, secret: str) -> int | None:
    """Returns the user id, or None for any invalid/expired token."""
    try:
        claims = jwt.decode(token, secret, algorithms=[ALGORITHM], options={"require": ["exp", "sub"]})
        return int(claims["sub"])
    except (jwt.PyJWTError, ValueError, KeyError):
        return None
