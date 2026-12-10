import tempfile
import unittest
from pathlib import Path

from catalog_snapshot import CatalogSnapshot
from catalog_ui import catalog_request
from shop import Shop, price
from supplier import SupplierProduct


class CatalogNavigationTests(unittest.TestCase):
    def test_parse_search_category_and_validate(self):
        self.assertEqual(catalog_request(["/search", "gói", "số"]), (1, "gói số", None))
        self.assertEqual(catalog_request(["/category", "account", "2"]), (2, "", "account"))
        self.assertEqual(catalog_request(["Danh", "mục"]), (1, "", None))
        with self.assertRaises(ValueError):
            catalog_request(["/category", "unknown"])

    def test_catalog_filters_by_supplier_type_before_paging(self):
        with tempfile.TemporaryDirectory() as folder:
            catalog = CatalogSnapshot(Shop(Path(folder) / "test.sqlite"))
            catalog.store([
                SupplierProduct("a", "Gói A", 10000, 1, "account"),
                SupplierProduct("b", "Slot B", 10000, 1, "slot"),
            ], 100)
            result = catalog.show(None, price, 1, "", clock=lambda: 101, kind="slot")
            self.assertIn("Slot B", result)
            self.assertNotIn("Gói A", result)
