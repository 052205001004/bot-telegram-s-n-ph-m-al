import unittest
from decimal import Decimal
from io import BytesIO
from unittest.mock import MagicMock, Mock

from shop import price
from supplier import CatalogError, fetch_balance, parse_balance, parse_catalog, parse_products, render_catalog


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.item = {
            "productId": "example", "name": "Gói số",
            "price": {"amount": Decimal("159000.0"), "currency": "VND"},
            "availability": {"available": None},
            "promotions": [], "purchaseRequirements": {},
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

    def test_supplier_promotions_and_purchase_requirements_are_preserved(self):
        self.item["promotions"] = [{"type": "discount", "value": Decimal("0.125")}]
        self.item["purchaseRequirements"] = {"customerEmail": True}
        product, = parse_products(self.payload)
        self.assertEqual(product.promotions_json, '[{"type":"discount","value":"0.125"}]')
        self.assertEqual(product.purchase_requirements_json, '{"customerEmail":true}')
        self.assertFalse(product.automatic_purchase_supported)

    def test_supplier_unknown_purchase_metadata_fails_closed(self):
        self.item["promotions"] = "unknown-shape"
        with self.assertRaises(CatalogError):
            parse_products(self.payload)

    def test_supplier_missing_required_metadata_does_not_become_empty(self):
        del self.item["promotions"]
        with self.assertRaises(CatalogError):
            parse_products(self.payload)

    def test_upgrade_account_is_not_automatically_supported_without_customer_accounts(self):
        self.item["productType"] = "upgrade_account"
        self.item["purchaseRequirements"] = {"customerAccounts": True}
        product, = parse_products(self.payload)
        self.assertFalse(product.automatic_purchase_supported)
        self.item["purchaseRequirements"]["quantityFixed"] = 2
        product, = parse_products(self.payload)
        self.assertFalse(product.automatic_purchase_supported)
        self.item["purchaseRequirements"] = {"customerAccounts": True, "password": True}
        product, = parse_products(self.payload)
        self.assertFalse(product.automatic_purchase_supported)
        self.item["promotions"] = []
        del self.item["purchaseRequirements"]
        with self.assertRaises(CatalogError):
            parse_products(self.payload)
        self.item["promotions"] = []
        self.item["purchaseRequirements"] = ["unknown-shape"]
        with self.assertRaises(CatalogError):
            parse_products(self.payload)

    def test_paging(self):
        products = [(f"Gói {i}", 159000, 1) for i in range(9)]
        self.assertIn("Trang 2/2", render_catalog(products, price, page=2))
        self.assertIn("Không tìm thấy", render_catalog(products, price, query="khác"))

    def test_documented_balance_schema_and_transport(self):
        payload = {
            "success": True, "lang": "en", "currency": "USD",
            "balance": Decimal("12.50"), "updatedAt": "2026-12-10T08:30:00Z",
        }
        parsed = parse_balance(payload)
        self.assertEqual(parsed.currency, "USD")
        self.assertEqual(parsed.amount, Decimal("12.50"))
        self.assertEqual(parsed.updated_at.isoformat(), "2026-12-10T08:30:00+00:00")
        response = MagicMock()
        response.__enter__.return_value = BytesIO(
            b'{"success":true,"lang":"vi","currency":"VND","balance":1000,"updatedAt":null}'
        )
        opener = Mock()
        opener.open.return_value = response
        balance = fetch_balance("secret-fixture", opener=opener)
        self.assertEqual(balance.amount, Decimal(1000))
        request = opener.open.call_args.args[0]
        self.assertIn("key=secret-fixture", request)
        self.assertEqual(opener.open.call_args.kwargs["timeout"], 10)

    def test_balance_parser_rejects_untrusted_or_incomplete_shapes(self):
        base = {"success": True, "lang": "en", "currency": "VND", "balance": 10, "updatedAt": None}
        for update in (
            {"currency": "EUR"}, {"balance": -1}, {"balance": True},
            {"updatedAt": "not-a-date"}, {"unexpected": "field"},
        ):
            with self.subTest(update=update), self.assertRaises(CatalogError):
                parse_balance({**base, **update})
