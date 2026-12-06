from app.db import Database, migration_files, run_migrations


def test_migrations_run_twice_and_are_recorded(db_url):
    db = Database(db_url, max_size=2)
    db.open()
    try:
        with db.connection() as conn:  # start from a truly empty schema
            conn.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public")
        first = run_migrations(db)
        second = run_migrations(db)
        expected = [p.stem for p in migration_files()]
        assert first == expected and second == []
        with db.connection() as conn:
            versions = [r["version"] for r in conn.execute("SELECT version FROM schema_migrations ORDER BY version")]
            tables = {r["tablename"] for r in conn.execute("SELECT tablename FROM pg_tables WHERE schemaname='public'")}
        assert versions == expected
        assert {"users", "reports", "detections", "report_notes", "analyses", "schema_migrations"} <= tables
    finally:
        db.close()


def test_check_constraints_enforced(conn, insert_report):
    import psycopg
    import pytest
    with pytest.raises(psycopg.errors.CheckViolation):
        insert_report(category="bogus")
    with pytest.raises(psycopg.errors.CheckViolation):
        insert_report(lat=91)
    with pytest.raises(psycopg.errors.CheckViolation):
        insert_report(confidence=1.5)
