from __future__ import annotations

import psycopg


def get_by_id(conn: psycopg.Connection, user_id: int) -> dict | None:
    return conn.execute("SELECT * FROM users WHERE id = %s", (user_id,)).fetchone()


def get_by_email(conn: psycopg.Connection, email: str) -> dict | None:
    return conn.execute("SELECT * FROM users WHERE email = %s", (email.strip().lower(),)).fetchone()


def create(conn: psycopg.Connection, email: str, password_hash: str, display_name: str, role: str = "user") -> dict:
    return conn.execute(
        "INSERT INTO users (email, password_hash, display_name, role) VALUES (%s, %s, %s, %s) RETURNING *",
        (email.strip().lower(), password_hash, display_name, role)).fetchone()


def create_if_missing(conn: psycopg.Connection, email: str, password_hash: str, display_name: str, role: str) -> bool:
    row = conn.execute(
        "INSERT INTO users (email, password_hash, display_name, role) VALUES (%s, %s, %s, %s) "
        "ON CONFLICT (email) DO NOTHING RETURNING id",
        (email.strip().lower(), password_hash, display_name, role)).fetchone()
    return row is not None
