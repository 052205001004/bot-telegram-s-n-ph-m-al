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
