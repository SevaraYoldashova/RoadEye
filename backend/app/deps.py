from __future__ import annotations

from typing import Callable

from fastapi import Depends, Request

from app.errors import forbidden, unauthorized
from app.security import decode_token
from app.store import users as users_store


def current_user(request: Request) -> dict:
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise unauthorized()
    user_id = decode_token(token.strip(), request.app.state.settings.jwt_secret)
    if user_id is None:
        raise unauthorized("Invalid or expired token")
    with request.app.state.db.connection() as conn:
        user = users_store.get_by_id(conn, user_id)
    if user is None:
        raise unauthorized("Invalid or expired token")
    return user


def require_roles(*roles: str) -> Callable[[dict], dict]:
    def dep(user: dict = Depends(current_user)) -> dict:
        if user["role"] not in roles:
            raise forbidden("This action requires the reviewer or admin role")
        return user
    return dep
