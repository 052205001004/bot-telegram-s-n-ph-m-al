import tempfile
import unittest
from pathlib import Path

from catalog_snapshot import CatalogSnapshot
from catalog_ui import category_keyboard, catalog_request, category_help, render_category_page
from shop import Shop, price
from supplier import SupplierProduct


class CatalogNavigationTests(unittest.TestCase):
    def test_parse_search_category_and_validate(self):
        self.assertEqual(catalog_request(["/search", "gói", "số"]), (1, "gói số", None))
        self.assertEqual(catalog_request(["/category", "account", "2"]), (2, "", "account"))
        self.assertEqual(catalog_request(["/category", "bwd-27"]), (1, "", "bwd-27"))
        self.assertEqual(catalog_request(["/category", "bwd-27", "3"]), (3, "", "bwd-27"))
        self.assertEqual(catalog_request(["/category", "bwd-27", "3", "video", "pro"]),
                         (3, "video pro", "bwd-27"))
        self.assertEqual(catalog_request(["Danh", "mục"]), (1, "", None))
        with self.assertRaises(ValueError):
            catalog_request(["/category", "unknown"])

    def test_bwd_category_ids_are_strict_and_commands_are_listed(self):
        for args in (
            ["/category", "bwd-0"], ["/category", "bwd-01"],
            ["/category", "bwd-9223372036854775808"],
            ["/category", "bwd-1", "0"],
        ):
            with self.subTest(args=args), self.assertRaises(ValueError):
                catalog_request(args)

        text = category_help("en", [{"id": 4, "name": "AI plans", "product_count": 3}])
        self.assertIn("AI plans", text)
        self.assertIn("/category bwd-4", text)
        self.assertIn("3", text)

    def test_render_category_page_uses_bounded_rows_and_read_only_copy(self):
        category = {"id": 4, "name": "AI plans"}
        items = [{"id": 17, "name": "Plan", "price": 199000, "stock": 2}]
        live = render_category_page(category, items, 2, 3, checkout=False, locale="en")
        self.assertIn("AI plans · Page 2/3", live)
        self.assertIn("#17 · Plan · 199,000 VND · Stock 2", live)
        self.assertIn("This catalog is read-only.", live)
        self.assertNotIn("/buy", live)

        with self.assertRaises(ValueError):
            render_category_page(category, items, 0, 3, checkout=True)
        self.assertEqual(
            render_category_page(category, items, 4, 3, checkout=True, locale="en"),
            "Choose a page from 1 to 3.",
        )
        empty = render_category_page(category, [], 1, 0, checkout=False, locale="en")
        self.assertEqual(empty, "AI plans\nNo products are currently available in this category.")
        self.assertEqual(category_keyboard(items), {
            "inline_keyboard": [[{
                "text": "#17 · Plan", "callback_data": "shop:product:17",
            }]],
        })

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
