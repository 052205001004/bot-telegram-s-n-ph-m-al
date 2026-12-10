import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from schema import migrate


class MigrationTests(unittest.TestCase):
    def test_upgrade_and_rollback(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "db.sqlite"
            first = ("CREATE TABLE labels (id INTEGER PRIMARY KEY)",)
            migrate(path, "test", (first,))
            with self.assertRaises(sqlite3.OperationalError):
                migrate(path, "test", (
                    first, ("ALTER TABLE labels ADD COLUMN title TEXT", "INVALID SQL"),
                ))
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute("SELECT version FROM schema_versions").fetchone(), (1,))
                self.assertEqual(len(db.execute("PRAGMA table_info(labels)").fetchall()), 1)
            versions = (first, ("ALTER TABLE labels ADD COLUMN title TEXT",))
            migrate(path, "test", versions)
            migrate(path, "test", versions)
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute("SELECT version FROM schema_versions").fetchone(), (2,))

    def test_existing_restock_tables_are_adopted_without_dropping_data(self):
        from restock import RESTOCK_SCHEMA, Restock
        from shop import Shop

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "legacy.sqlite")
            shop.seed()
            with closing(shop.connect()) as db, db:
                db.executescript(RESTOCK_SCHEMA)
                db.execute("INSERT INTO restock_subscriptions VALUES (100,1)")
                db.execute("UPDATE products SET stock=21 WHERE id=1")
            feed = Restock(shop)
            self.assertEqual(len(feed.unread(100)), 1)
            with closing(shop.connect()) as db:
                self.assertEqual(db.execute(
                    "SELECT version FROM schema_versions WHERE component='restock_schema'"
                ).fetchone()[0], 1)
            self.assertEqual(len(Restock(shop).unread(100)), 1)
