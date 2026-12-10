from contextlib import closing
import sqlite3
import tempfile
import unittest
from pathlib import Path

from supplier_health import SupplierHealth
from shop import Shop


class SupplierHealthTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "shop.sqlite"
        self.shop = Shop(self.path)
        self.health = SupplierHealth(self.shop)

    def test_no_history_is_unknown(self):
        self.assertEqual(self.health.snapshot(100), {
            "status": "UNKNOWN",
            "last_attempt_at": None,
            "last_success_at": None,
            "error_type": None,
        })

    def test_recent_success_is_fresh(self):
        self.health.record_success(100)
        self.assertEqual(self.health.snapshot(130, max_age=60), {
            "status": "FRESH",
            "last_attempt_at": 100.0,
            "last_success_at": 100.0,
            "error_type": None,
        })

    def test_success_older_than_max_age_is_stale(self):
        self.health.record_success(100)
        self.assertEqual(self.health.snapshot(161, max_age=60)["status"], "STALE")

    def test_failed_attempt_preserves_success_and_does_not_store_message(self):
        self.health.record_success(100)
        secret_text = "credential=fixture-secret-value"
        self.health.record_failure(120, RuntimeError(secret_text))

        snapshot = self.health.snapshot(125, max_age=600)
        self.assertEqual(snapshot, {
            "status": "REFRESH_FAILED",
            "last_attempt_at": 120.0,
            "last_success_at": 100.0,
            "error_type": "RuntimeError",
        })
        with closing(self.shop.connect()) as db:
            stored = db.execute(
                "SELECT last_outcome,last_error_type,last_success_at FROM supplier_refresh_state"
            ).fetchall()
        self.assertEqual([tuple(row) for row in stored], [("FAILED", "RuntimeError", 100.0)])
        self.assertNotIn(secret_text, repr(snapshot) + repr(stored))

    def test_state_persists_when_database_is_reopened(self):
        self.health.record_success(100)
        self.health.record_failure(110, LookupError("private detail"))

        reopened = SupplierHealth(Shop(self.path))
        self.assertEqual(reopened.snapshot(115), {
            "status": "REFRESH_FAILED",
            "last_attempt_at": 110.0,
            "last_success_at": 100.0,
            "error_type": "LookupError",
        })

    def test_versioned_schema_is_registered(self):
        with closing(self.shop.connect()) as db:
            version = db.execute(
                "SELECT version FROM schema_versions WHERE component='supplier_health'"
            ).fetchone()[0]
        self.assertEqual(version, 2)

    def test_migration_preserves_v1_attempts_and_last_success(self):
        legacy_shop = Shop(Path(self.path).with_name("legacy.sqlite"))
        with closing(sqlite3.connect(legacy_shop.path)) as db, db:
            db.execute("INSERT INTO schema_versions VALUES ('supplier_health',1) "
                       "ON CONFLICT(component) DO UPDATE SET version=1")
            db.execute("""CREATE TABLE supplier_refresh_attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT, attempted_at REAL NOT NULL,
                outcome TEXT NOT NULL, error_type TEXT)""")
            db.executemany(
                "INSERT INTO supplier_refresh_attempts(attempted_at,outcome,error_type) VALUES (?,?,?)",
                ((100, "SUCCESS", None), (200, "FAILED", "CatalogError")),
            )

        reopened = SupplierHealth(legacy_shop)

        self.assertEqual(reopened.snapshot(205), {
            "status": "REFRESH_FAILED",
            "last_attempt_at": 200.0,
            "last_success_at": 100.0,
            "error_type": "CatalogError",
        })
        with closing(legacy_shop.connect()) as db:
            count = db.execute("SELECT COUNT(*) FROM supplier_refresh_attempts").fetchone()[0]
        self.assertEqual(count, 2)

    def test_older_completion_cannot_replace_newer_attempt_and_state_stays_bounded(self):
        self.health.record_failure(200, RuntimeError("newest"))
        self.health.record_success(100)

        self.assertEqual(self.health.snapshot(205), {
            "status": "REFRESH_FAILED",
            "last_attempt_at": 200.0,
            "last_success_at": 100.0,
            "error_type": "RuntimeError",
        })
        for timestamp in range(201, 301):
            self.health.record_success(timestamp)
        with closing(self.shop.connect()) as db:
            count = db.execute("SELECT COUNT(*) FROM supplier_refresh_state").fetchone()[0]
            legacy_count = db.execute("SELECT COUNT(*) FROM supplier_refresh_attempts").fetchone()[0]
        self.assertEqual(count, 1)
        self.assertEqual(legacy_count, 0)


if __name__ == "__main__":
    unittest.main()
