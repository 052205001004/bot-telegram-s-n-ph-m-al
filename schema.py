"""Apply forward-only SQLite schema changes under a writer transaction."""
from contextlib import closing
import sqlite3


def migrate(path, component, versions):
    with closing(sqlite3.connect(path, timeout=10)) as db, db:
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("BEGIN IMMEDIATE")
        db.execute("""
            CREATE TABLE IF NOT EXISTS schema_versions (
                component TEXT PRIMARY KEY,
                version INTEGER NOT NULL CHECK(version >= 1)
            )
        """)
        row = db.execute(
            "SELECT version FROM schema_versions WHERE component=?", (component,)
        ).fetchone()
        current = row[0] if row else 0
        if current > len(versions):
            raise RuntimeError(f"Database schema is newer than this application: {component}")
        for number, statements in enumerate(versions[current:], current + 1):
            for statement in statements:
                db.execute(statement)
            db.execute("""
                INSERT INTO schema_versions VALUES (?, ?)
                ON CONFLICT(component) DO UPDATE SET version=excluded.version
            """, (component, number))
