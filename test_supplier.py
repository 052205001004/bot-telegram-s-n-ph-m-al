import unittest
from decimal import Decimal

from shop import price
from supplier import CatalogError, parse_catalog, render_catalog


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.item = {
            "productId": "example", "name": "Gói số",
            "price": {"amount": Decimal("159000.0"), "currency": "VND"},
            "availability": {"available": None},
        }
        self.payload = {"success": True, "walletCurrency": "VND", "products": [self.item]}

    def test_vnd_and_unknown_stock(self):
        text = render_catalog(parse_catalog(self.payload), price, query="gói")
        self.assertIn("180,000 đ", text)
        self.assertIn("Chưa rõ", text)
        self.assertNotIn("159,000", text)

    def test_duplicate_and_wrong_currency(self):
        self.payload["products"].append(self.item)
        with self.assertRaises(CatalogError):
            parse_catalog(self.payload)
        self.payload["products"].pop()
        self.item["price"]["currency"] = "USD"
        with self.assertRaises(CatalogError):
            parse_catalog(self.payload)

    def test_paging(self):
        products = [(f"Gói {i}", 159000, 1) for i in range(9)]
        self.assertIn("Trang 2/2", render_catalog(products, price, page=2))
        self.assertIn("Không tìm thấy", render_catalog(products, price, query="khác"))
