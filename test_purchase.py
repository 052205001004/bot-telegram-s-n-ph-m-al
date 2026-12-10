import io
import json
import unittest
from decimal import Decimal
from unittest.mock import Mock

from purchase import CanBoSoPurchase, PurchaseNeedsReview


class PurchaseTests(unittest.TestCase):
    def setUp(self):
        self.opener = Mock()
        self.example = {
            "success": True,
            "order": {
                "orderCode": "ORDER42", "status": "completed", "productId": "sku",
                "productType": "account", "quantity": 1, "finalQuantity": 1,
            },
            "delivery": {"accounts": [{"user": "example", "password": "fixture-value"}]},
        }

    def test_disabled_default_never_reaches_network(self):
        with self.assertRaises(PermissionError):
            CanBoSoPurchase("fixture", opener=self.opener).buy("sku", 1, "order-123")
        self.opener.open.assert_not_called()

    def test_documented_request_and_response(self):
        self.opener.open.return_value = io.BytesIO(json.dumps(self.example).encode())
        result = CanBoSoPurchase("fixture", enabled=True, opener=self.opener).buy(
            "sku", 1, "order-123"
        )
        request = self.opener.open.call_args.args[0]
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.get_header("Idempotency-key"), "order-123")
        self.assertEqual(json.loads(request.data), {"key": "fixture", "product_id": "sku", "quantity": 1})
        self.assertEqual(result.accounts, (("example", "fixture-value"),))
        self.assertNotIn("fixture-value", repr(result))

    def test_completed_response_captures_supplier_charge_without_currency_conversion(self):
        self.example["payment"] = {"amount": 159000, "currency": "VND", "balance": 841000}
        self.opener.open.return_value = io.BytesIO(json.dumps(self.example).encode())
        result = CanBoSoPurchase("fixture", enabled=True, opener=self.opener).buy(
            "sku", 1, "order-123"
        )
        self.assertEqual(result.charged_amount, Decimal("159000"))
        self.assertEqual(result.charged_currency, "VND")
        self.assertEqual(result.balance_after, Decimal("841000"))

    def test_pending_response_preserves_supplier_charge_until_order_is_confirmed(self):
        self.example["order"]["status"] = "paid"
        self.example["payment"] = {"amount": 159000, "currency": "VND", "balance": 841000}
        self.opener.open.return_value = io.BytesIO(json.dumps(self.example).encode())
        result = CanBoSoPurchase("fixture", enabled=True, opener=self.opener).buy(
            "sku", 1, "order-123"
        )
        self.assertEqual(result.state, "PENDING")
        self.assertEqual(result.charged_amount, Decimal("159000"))
        self.assertEqual(result.charged_currency, "VND")
        self.assertEqual(result.balance_after, Decimal("841000"))

    def test_timeout_and_mismatched_response_fail_closed(self):
        client = CanBoSoPurchase("fixture", enabled=True, opener=self.opener)
        self.opener.open.side_effect = TimeoutError
        with self.assertRaises(PurchaseNeedsReview):
            client.buy("sku", 1, "order-123")
        self.opener.open.assert_called_once()
        self.opener.open.side_effect = None
        self.example["order"]["productId"] = "other"
        self.opener.open.return_value = io.BytesIO(json.dumps(self.example).encode())
        with self.assertRaises(PurchaseNeedsReview):
            client.buy("sku", 1, "order-123")

    def test_exact_lookup_uses_read_only_header(self):
        from purchase import lookup_order

        self.opener.open.return_value = io.BytesIO(json.dumps({
            "success": True, "orders": [{"orderCode": "ORDER42", "status": "paid", "quantity": 1}]
        }).encode())
        result = lookup_order("fixture", "ORDER42", opener=self.opener)
        request = self.opener.open.call_args.args[0]
        self.assertEqual(request.get_method(), "GET")
        self.assertTrue(request.full_url.endswith("?orderCode=ORDER42"))
        self.assertEqual(request.get_header("X-buyer-key"), "fixture")
        self.assertEqual(result.status, "paid")
