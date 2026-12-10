from contextlib import closing
from pathlib import Path
import tempfile
import sqlite3
import unittest

from product_categories import ProductCategories
from shop import Shop


class ProductCategoriesTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.shop = Shop(Path(self.folder.name) / "categories.sqlite")
        self.shop.seed()
        self.categories = ProductCategories(self.shop)

    def test_create_rename_delete_and_category_counts(self):
        first = self.categories.create("  Gói   AI ")
        second = self.categories.create("Dịch vụ")
        self.categories.assign("MOCK", 1, first)
        self.assertTrue(self.categories.rename(first, "Gói AI cao cấp"))
        self.assertEqual(self.categories.for_product("mock", "01"),
                         {"id": first, "name": "Gói AI cao cấp"})
        counts = {row["id"]: row["product_count"] for row in self.categories.categories()}
        self.assertEqual(counts, {first: 1, second: 0})
        self.assertTrue(self.categories.delete(first))
        self.assertIsNone(self.categories.for_product("MOCK", 1))
        self.assertFalse(self.categories.delete(first))

    def test_delete_clears_active_category_price_and_future_ids_are_not_reused(self):
        category = self.categories.create("Temporary group")
        self.shop.pricing.set_rule(7, "category", category, 4200)
        with closing(self.shop.connect()) as db:
            before = db.execute(
                "SELECT COUNT(*) FROM pricing_changes WHERE scope='category' AND target=?",
                (str(category),),
            ).fetchone()[0]
        self.assertEqual(before, 1)

        self.assertTrue(self.categories.delete(category))
        replacement = self.categories.create("Replacement group")
        self.assertGreater(replacement, category)
        self.assertEqual(self.shop.pricing.resolve(100000, "mock:1", None,
                                                   category_id=replacement), 113000)
        with closing(self.shop.connect()) as db:
            self.assertIsNone(db.execute(
                "SELECT 1 FROM pricing_rules WHERE scope='category' AND target=?",
                (str(category),),
            ).fetchone())
            after = db.execute(
                "SELECT COUNT(*) FROM pricing_changes WHERE scope='category' AND target=?",
                (str(category),),
            ).fetchone()[0]
        self.assertEqual(after, before)

    def test_category_filter_counts_only_requested_catalog_and_exists_is_safe(self):
        from catalog_snapshot import CatalogSnapshot
        from supplier import SupplierProduct

        mock_category = self.categories.create("Mock group")
        canboso_category = self.categories.create("CanBoSo group")
        self.categories.assign("MOCK", 1, mock_category)
        CatalogSnapshot(self.shop).store([
            SupplierProduct("stable-sku", "Current supplier", 1000, 1, "account"),
        ], 1)
        self.categories.assign("CANBOSO", "stable-sku", canboso_category)

        self.assertEqual(self.categories.exists(mock_category), True)
        self.assertEqual(self.categories.exists(999), False)
        with self.assertRaises(ValueError):
            self.categories.exists(0)
        mock_counts = {row["id"]: row["product_count"]
                       for row in self.categories.categories("mock")}
        canboso_counts = {row["id"]: row["product_count"]
                          for row in self.categories.categories("CanBoSo")}
        self.assertEqual(mock_counts, {mock_category: 1, canboso_category: 0})
        self.assertEqual(canboso_counts, {mock_category: 0, canboso_category: 1})

    def test_customer_category_pages_are_bounded_searchable_and_hide_inactive_supplier_skus(self):
        from catalog_snapshot import CatalogSnapshot
        from supplier import SupplierProduct
        from unittest.mock import patch

        mock_category = self.categories.create("Mock items")
        with closing(self.shop.connect()) as db, db:
            db.executemany(
                "INSERT INTO products(id,name,cost,stock) VALUES (?,?,?,?)",
                [(2, "Zulu", 10000, 3), (3, "Alpha", 10000, 3),
                 (4, "Beta 100%", 10000, 3)],
            )
        for product_id in (1, 2, 3, 4):
            self.categories.assign("MOCK", product_id, mock_category)

        with patch.object(self.shop, "catalog", side_effect=AssertionError("full catalog loaded")):
            first = self.categories.products_page("MOCK", mock_category, page_size=2)
            second = self.categories.products_page("MOCK", mock_category, page=2, page_size=2)
            literal_search = self.categories.products_page(
                "MOCK", mock_category, query="100%", page_size=2,
            )
        self.assertEqual(first["total"], 4)
        self.assertEqual(first["pages"], 2)
        self.assertEqual([row["name"] for row in first["items"]], ["Alpha", "Beta 100%"])
        self.assertEqual([row["name"] for row in second["items"]], ["Gói số thử nghiệm", "Zulu"])
        self.assertEqual([row["name"] for row in literal_search["items"]], ["Beta 100%"])
        mock_counts = {row["id"]: row["product_count"] for row in self.categories.categories("MOCK")}
        self.assertEqual(mock_counts[mock_category], 4)

        live_category = self.categories.create("Live accounts")
        snapshot = CatalogSnapshot(self.shop)
        snapshot.store([
            SupplierProduct("sku-a", "Zulu supplier", 20000, 2, "account"),
            SupplierProduct("sku-b", "Alpha supplier", 20000, 4, "account"),
            SupplierProduct("sku-c", "Inactive supplier", 20000, 1, "account"),
        ], 1)
        for sku in ("sku-a", "sku-b", "sku-c"):
            self.categories.assign("CANBOSO", sku, live_category)
        snapshot.store([
            SupplierProduct("sku-a", "Zulu supplier", 20000, 2, "account"),
            SupplierProduct("sku-b", "Alpha supplier", 20000, 4, "account"),
        ], 2)

        live_page = self.categories.products_page(
            "CANBOSO", live_category, page_size=1,
        )
        self.assertEqual(live_page["total"], 2)
        self.assertEqual(live_page["pages"], 2)
        self.assertEqual(live_page["items"][0]["product_key"], "sku-b")
        live_counts = {row["id"]: row["product_count"]
                       for row in self.categories.categories("CANBOSO")}
        self.assertEqual(live_counts[live_category], 2)

    def test_names_are_casefold_unique_and_assignments_can_move_or_clear(self):
        first = self.categories.create("Tài khoản")
        second = self.categories.create("Gói khác")
        with self.assertRaisesRegex(ValueError, "đã tồn tại"):
            self.categories.create("TÀI KHOẢN")

        self.categories.assign("MOCK", 1, first)
        self.categories.assign("mock", "1", second)
        self.assertEqual(self.categories.for_product("MOCK", 1)["id"], second)
        assignments = self.categories.products(second)
        self.assertEqual(len(assignments), 1)
        self.assertEqual(assignments[0]["product_key"], "1")
        self.assertTrue(self.categories.unassign("MOCK", 1))
        self.assertFalse(self.categories.unassign("MOCK", 1))
        self.assertIsNone(self.categories.for_product("MOCK", 1))

    def test_supplier_mapping_is_bwd_owned_and_retained_when_snapshot_product_is_absent(self):
        category = self.categories.create("CanBoSo accounts")
        self.categories.assign("CanBoSo", "sku-archive-42", category)

        with closing(self.shop.connect()) as db:
            self.assertIsNone(db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='canboso_products'"
            ).fetchone())

        self.assertEqual(self.categories.for_product("CANBOSO", "sku-archive-42"),
                         {"id": category, "name": "CanBoSo accounts"})
        self.assertEqual(self.categories.products(category)[0]["product_key"], "sku-archive-42")
        self.assertEqual(self.categories.categories()[0]["product_count"], 1)

    def test_missing_category_is_rejected_and_invalid_values_are_rejected(self):
        for operation in (
            lambda: self.categories.create(" "),
            lambda: self.categories.create("x" * 81),
            lambda: self.categories.create(None),
            lambda: self.categories.rename(1, "x\x00y"),
            lambda: self.categories.assign("OTHER", "sku", 1),
            lambda: self.categories.assign("MOCK", "0", 1),
            lambda: self.categories.assign("MOCK", "1x", 1),
            lambda: self.categories.assign("CANBOSO", " padded ", 1),
            lambda: self.categories.assign("CANBOSO", "sku-" + "x" * 125, 1),
            lambda: self.categories.assign("MOCK", 1, 99),
        ):
            with self.subTest(operation=operation), self.assertRaises(ValueError):
                operation()

    def test_schema_is_versioned_and_survives_reopening(self):
        category = self.categories.create("One")
        self.categories.assign("MOCK", 1, category)
        reopened = ProductCategories(Shop(self.shop.path))
        with closing(self.shop.connect()) as db:
            version = db.execute(
                "SELECT version FROM schema_versions WHERE component='product_categories'"
            ).fetchone()[0]
        self.assertEqual(version, 2)
        self.assertEqual(reopened.for_product("MOCK", 1), {"id": category, "name": "One"})

    def test_v1_migration_preserves_category_ids_and_assignments(self):
        legacy_path = Path(self.folder.name) / "legacy-categories.sqlite"
        with closing(sqlite3.connect(legacy_path)) as db, db:
            db.execute("CREATE TABLE schema_versions (component TEXT PRIMARY KEY, version INTEGER NOT NULL CHECK(version >= 1))")
            db.execute("""CREATE TABLE product_categories (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL CHECK(length(name) BETWEEN 1 AND 80),
                normalized_name TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""")
            db.execute("""CREATE TABLE product_category_assignments (
                catalog TEXT NOT NULL CHECK(catalog IN ('MOCK','CANBOSO')),
                product_key TEXT NOT NULL CHECK(length(product_key) BETWEEN 1 AND 128),
                category_id INTEGER NOT NULL REFERENCES product_categories(id) ON DELETE CASCADE,
                assigned_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY(catalog,product_key)
            )""")
            db.execute("CREATE INDEX product_category_assignments_category ON product_category_assignments(category_id,catalog,product_key)")
            db.executemany(
                "INSERT INTO product_categories(id,name,normalized_name) VALUES (?,?,?)",
                [(4, "Old group", "old group"), (12, "Other group", "other group")],
            )
            db.execute(
                "INSERT INTO product_category_assignments(catalog,product_key,category_id) VALUES ('MOCK','1',12)"
            )
            db.execute("INSERT INTO schema_versions VALUES ('product_categories',1)")

        legacy_shop = Shop(legacy_path)
        migrated = ProductCategories(legacy_shop)
        self.assertEqual(migrated.categories()[0]["id"], 4)
        self.assertEqual(migrated.for_product("MOCK", 1), {"id": 12, "name": "Other group"})
        self.assertEqual(migrated.create("New group"), 13)
        with closing(legacy_shop.connect()) as db:
            self.assertEqual(db.execute(
                "SELECT version FROM schema_versions WHERE component='product_categories'"
            ).fetchone()[0], 2)

    def test_category_id_rejects_values_outside_sqlite_integer_range(self):
        with self.assertRaises(ValueError):
            self.categories.exists(2**63)


if __name__ == "__main__":
    unittest.main()
