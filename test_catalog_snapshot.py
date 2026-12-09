import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from catalog_snapshot import CatalogSnapshot
from shop import Shop, price
from supplier import CatalogError, SupplierProduct


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.shop = Shop(Path(directory.name) / "shop.sqlite")
        self.snapshot = CatalogSnapshot(self.shop)
        self.item = SupplierProduct("sku-A", "Mẫu A", 159000, 4, "account")

    def test_stable_id_and_older_sync_cannot_overwrite(self):
        self.snapshot.store([self.item], 10)
        first = self.snapshot.read()[1][0]["id"]
        self.snapshot.store([], 20)
        self.assertEqual(self.snapshot.read()[1], [])
        self.snapshot.store([self.item], 15)
        self.assertEqual(self.snapshot.read()[1], [])
        updated = SupplierProduct("sku-A", "Mẫu mới", 200000, 3, "account")
        restarted = CatalogSnapshot(self.shop)
        restarted.store([updated], 21)
        row = restarted.read()[1][0]
        self.assertEqual((row["id"], row["cost"], row["stock"]), (first, 200000, 3))

    def test_outage_uses_marked_snapshot_and_short_cache(self):
        fetch = Mock(return_value=[self.item])
        self.assertIn("180,000 đ", self.snapshot.show(fetch, price, 1, "", lambda: 100))
        self.snapshot.show(fetch, price, 1, "", lambda: 110)
        fetch.assert_called_once()
        fetch.side_effect = CatalogError("fixture timeout")
        result = self.snapshot.show(fetch, price, 1, "", lambda: 200)
        self.assertIn("dữ liệu cũ", result)
        self.assertIn("Mẫu A", result)
