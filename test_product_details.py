import tempfile
import unittest
from pathlib import Path
from contextlib import closing

from product_details import ProductDetails
from shop import Shop


class ProductDetailsTests(unittest.TestCase):
    def test_metadata_persists_and_isolated_by_catalog_and_product(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "details.sqlite")
            details = ProductDetails(shop)

            self.assertIsNone(details.get("MOCK", 1))
            saved = details.set("mock", 1, "Email đăng nhập", "1 tháng", "Bảo hành 7 ngày")

            self.assertEqual(saved["description"], "Email đăng nhập")
            self.assertEqual(saved["duration"], "1 tháng")
            self.assertEqual(saved["warranty_policy"], "Bảo hành 7 ngày")
            with closing(shop.connect()) as db:
                audit = db.execute(
                    "SELECT catalog,product_key,description_length,duration_length,"
                    "warranty_policy_length FROM product_details_audit"
                ).fetchone()
            self.assertEqual(tuple(audit), ("MOCK", "1", 15, 7, 15))
            reopened = ProductDetails(Shop(shop.path))
            self.assertEqual(reopened.get("MOCK", "1"), saved)
            self.assertIsNone(reopened.get("CANBOSO", "1"))
            self.assertIsNone(reopened.get("MOCK", "sku-1"))

    def test_supplier_metadata_can_be_overlaid_by_stable_sku_and_cleared(self):
        with tempfile.TemporaryDirectory() as folder:
            details = ProductDetails(Shop(Path(folder) / "details.sqlite"))
            saved = details.set("CanBoSo", "sku-42", "Tài khoản", "30 ngày", "Theo chính sách BWD")
            self.assertEqual(details.get("canboso", "sku-42"), saved)

            cleared = details.set("CANBOSO", "sku-42", "", "", "")
            self.assertEqual(cleared["description"], "")
            self.assertEqual(cleared["duration"], "")
            self.assertEqual(cleared["warranty_policy"], "")

    def test_rejects_unknown_namespace_invalid_key_and_oversized_text(self):
        with tempfile.TemporaryDirectory() as folder:
            details = ProductDetails(Shop(Path(folder) / "details.sqlite"))
            for operation in (
                lambda: details.get("other", "sku"),
                lambda: details.get("MOCK", " "),
                lambda: details.get("MOCK", "x" * 129),
                lambda: details.set("MOCK", "1", "x" * 501, "", ""),
                lambda: details.set("MOCK", "1", "", "x" * 121, ""),
                lambda: details.set("MOCK", "1", "", "", "x" * 501),
                lambda: details.set("MOCK", "1", None, "", ""),
            ):
                with self.subTest(operation=operation), self.assertRaises(ValueError):
                    operation()


if __name__ == "__main__":
    unittest.main()
