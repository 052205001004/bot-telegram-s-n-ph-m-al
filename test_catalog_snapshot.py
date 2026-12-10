import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from catalog_snapshot import CatalogSnapshot
from live_commerce import LiveCommerce
from shop import Shop, price
from supplier import CatalogError, SupplierProduct
from supplier_health import SupplierHealth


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

    def test_read_rejects_category_ids_outside_signed_sqlite_range(self):
        for category_id in (0, -1, 2**63, True):
            with self.subTest(category_id=category_id), self.assertRaises(ValueError):
                self.snapshot.read(category_id)

    def test_outage_uses_marked_snapshot_and_short_cache(self):
        fetch = Mock(return_value=[self.item])
        self.assertIn("179,670 đ", self.snapshot.show(fetch, price, 1, "", lambda: 100))
        self.snapshot.show(fetch, price, 1, "", lambda: 110)
        fetch.assert_called_once()
        fetch.side_effect = CatalogError("fixture timeout")
        result = self.snapshot.show(fetch, price, 1, "", lambda: 200)
        self.assertIn("dữ liệu cũ", result)
        self.assertIn("Mẫu A", result)
        self.assertEqual(SupplierHealth(self.shop).snapshot(205), {
            "status": "REFRESH_FAILED",
            "last_attempt_at": 200.0,
            "last_success_at": 100.0,
            "error_type": "CatalogError",
        })

    def test_live_commerce_refresh_records_success_through_catalog_snapshot(self):
        fetch = Mock(return_value=[self.item])
        commerce = LiveCommerce(self.shop, self.snapshot, fetch, Mock(), bytes(32), 1000,
                                clock=lambda: 300)

        self.assertEqual(commerce.refresh(), 1)
        self.assertEqual(fetch.call_count, 1)
        self.assertEqual(self.snapshot.read()[0], 300)
        self.assertEqual(SupplierHealth(self.shop).snapshot(305), {
            "status": "FRESH",
            "last_attempt_at": 300.0,
            "last_success_at": 300.0,
            "error_type": None,
        })

    def test_category_catalog_uses_cached_assignments_and_category_markup(self):
        category = self.shop.categories.create("AI plans")
        self.shop.categories.assign("CANBOSO", "sku-A", category)
        self.snapshot.store([
            self.item,
            SupplierProduct("sku-B", "Other item", 159000, 6, "account"),
        ], 100)
        self.shop.pricing.set_rule(7, "kind", "account", 2000)
        self.shop.pricing.set_rule(7, "category", category, 2500)
        fetch = Mock(side_effect=AssertionError("customer catalog must use local snapshot"))

        all_items = self.snapshot.show(fetch, price, 1, "", clock=lambda: 101)
        category_items = self.snapshot.show(
            fetch, price, 1, "", clock=lambda: 101, category_id=category,
        )

        self.assertIn("Mẫu A · 198,750 đ", all_items)
        self.assertIn("Other item · 190,800 đ", all_items)
        self.assertIn("Mẫu A · 198,750 đ", category_items)
        self.assertNotIn("Other item", category_items)
        fetch.assert_not_called()

        page = self.shop.categories.products_page("CANBOSO", category, page_size=8)
        self.assertEqual((page["total"], page["items"][0]["product_key"]), (1, "sku-A"))

        self.shop.categories.unassign("CANBOSO", "sku-A")
        self.assertIn("Mẫu A · 190,800 đ", self.snapshot.show(
            None, price, 1, "", clock=lambda: 101,
        ))
        self.assertIn("No products found.", self.snapshot.show(
            None, price, 1, "", clock=lambda: 101, category_id=category, locale="en",
        ))

    def test_category_page_handles_only_inactive_supplier_assignments(self):
        category = self.shop.categories.create("Dormant items")
        self.shop.categories.assign("CANBOSO", "sku-A", category)
        self.snapshot.store([self.item], 100)
        self.snapshot.store([], 101)

        answer, products = self.snapshot.category_products_page(
            category, checkout=False, locale="en", clock=lambda: 102,
        )

        self.assertEqual(products, [])
        self.assertIn("Dormant items · Page 1/1", answer)
        self.assertIn("No products found.", answer)

    def test_canboso_category_page_searches_sku_and_name_in_cached_snapshot(self):
        category = self.shop.categories.create("AI plans")
        self.snapshot.store([
            SupplierProduct("ai-pro", "AI Pro", 159000, 4, "account"),
            SupplierProduct("starter", "Starter plan", 99000, 5, "account"),
        ], 100)
        self.shop.categories.assign("CANBOSO", "ai-pro", category)
        self.shop.categories.assign("CANBOSO", "starter", category)

        answer, by_name = self.snapshot.category_products_page(
            category, query="AI Pro", clock=lambda: 101, locale="en",
        )
        self.assertEqual([row["product_key"] for row in by_name], ["ai-pro"])
        self.assertIn("AI Pro", answer)

        _, by_sku = self.snapshot.category_products_page(
            category, query="starter", clock=lambda: 101, locale="en",
        )
        self.assertEqual([row["product_key"] for row in by_sku], ["starter"])
