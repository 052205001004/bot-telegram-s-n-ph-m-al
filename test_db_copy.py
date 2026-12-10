import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from db_copy import copy_database
from shop import Shop


class DatabaseCopyTests(unittest.TestCase):
    def test_backup_wal_and_restore_to_new_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = Shop(root / "source.sqlite")
            source.seed()
            with closing(source.connect()) as writer:
                writer.execute("PRAGMA journal_mode=WAL")
                order, _ = source.checkout(9, 1, 2)
                backup = root / "backup.sqlite"
                copy_database(source.path, backup)
                restored = root / "restored.sqlite"
                copy_database(backup, restored)
                self.assertEqual(Shop(restored).orders(9)[0]["id"], order)
                with self.assertRaises(FileExistsError):
                    copy_database(backup, restored)

    def test_invalid_input_does_not_publish(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "broken.sqlite"
            source.write_bytes(b"not sqlite")
            target = root / "backup.sqlite"
            with self.assertRaises(sqlite3.Error):
                copy_database(source, target)
            self.assertFalse(target.exists())
