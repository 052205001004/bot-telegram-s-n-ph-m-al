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
        self.example["order"].pop("productId")
        self.opener.open.return_value = io.BytesIO(json.dumps(self.example).encode())
        with self.assertRaises(PurchaseNeedsReview):
            client.buy("sku", 1, "order-missing-product")
        self.assertEqual(self.opener.open.call_count, 2)
        self.example["order"]["productId"] = "other"
        self.opener.open.return_value = io.BytesIO(json.dumps(self.example).encode())
        with self.assertRaises(PurchaseNeedsReview):
            client.buy("sku", 1, "order-123")

    def test_chatgpt_slot_sends_email_and_duration_and_accepts_invitation(self):
        slot = {
            "success": True,
            "order": {
                "orderCode": "ORDER_SLOT_1", "status": "completed",
                "productId": "slot_chatgpt_business", "productType": "slot",
                "quantity": 1, "finalQuantity": 1, "slotMonths": 3,
                "customerEmail": "buyer@example.com", "fulfillmentStatus": "invited",
            },
            "payment": {"amount": 150000, "currency": "VND", "balance": 350000},
        }
        self.opener.open.return_value = io.BytesIO(json.dumps(slot).encode())

        result = CanBoSoPurchase("fixture", enabled=True, opener=self.opener).buy(
            "slot_chatgpt_business", 1, "order-slot-123",
            purchase_inputs={"customer_email": "buyer@example.com", "slot_months": 3},
            product_type="slot",
        )

        request = self.opener.open.call_args.args[0]
        body = json.loads(request.data)
        self.assertEqual(body["customer_email"], "buyer@example.com")
        self.assertEqual(body["slot_months"], 3)
        self.assertEqual(body["product_id"], "slot_chatgpt_business")
        self.assertEqual(request.get_header("Idempotency-key"), "order-slot-123")
        self.assertEqual(result.state, "COMPLETED")
        self.assertEqual(result.accounts, ())
        self.assertEqual(result.fulfillment_status, "invited")
        self.assertNotIn("buyer@example.com", repr(result))

    def test_catalog_slot_requires_quantity_one_and_omits_slot_months(self):
        slot = {
            "success": True,
            "order": {
                "orderCode": "ORDER_SLOT_2", "status": "paid", "productId": "catalog-slot",
                "productType": "slot", "quantity": 1, "finalQuantity": 1,
                "customerEmail": "buyer@example.com", "fulfillmentStatus": "waiting_seller",
                "autoCompleted": False,
            },
            "payment": {"amount": 100000, "currency": "VND", "balance": 250000},
        }
        self.opener.open.return_value = io.BytesIO(json.dumps(slot).encode())

        result = CanBoSoPurchase("fixture", enabled=True, opener=self.opener).buy(
            "catalog-slot", 1, "order-slot-456",
            purchase_inputs={"customer_email": "buyer@example.com"},
            product_type="slot",
        )

        body = json.loads(self.opener.open.call_args.args[0].data)
        self.assertNotIn("slot_months", body)
        self.assertEqual(result.state, "PENDING")
        self.assertEqual(result.fulfillment_status, "waiting_seller")
        self.assertEqual(result.order_code, "ORDER_SLOT_2")

    def test_upgrade_account_uses_single_email_without_account_credentials(self):
        upgrade = {
            "success": True,
            "order": {
                "orderCode": "ORDER_UPGRADE_1", "status": "completed", "productId": "upgrade-sku",
                "productType": "upgrade_account", "quantity": 1, "bonusQuantity": 0, "finalQuantity": 1,
            },
            "payment": {"amount": 159000, "currency": "VND", "balance": 841000},
        }
        self.opener.open.return_value = io.BytesIO(json.dumps(upgrade).encode())
        email = "buyer@example.com"
        result = CanBoSoPurchase("fixture", enabled=True, opener=self.opener).buy(
            "upgrade-sku", 1, "upgrade-operation-1", purchase_inputs={"customer_email": email},
            product_type="upgrade_account",
        )
        body = json.loads(self.opener.open.call_args.args[0].data)
        self.assertEqual(body["customer_email"], email)
        self.assertNotIn("customer_accounts", body)
        self.assertEqual(result.state, "COMPLETED")
        self.assertEqual(result.fulfillment_status, "upgraded")
        self.assertEqual(result.accounts, ())
        self.assertNotIn(email, repr(result))

    def test_upgrade_account_rejects_multiple_accounts_and_secret_fields_before_network(self):
        client = CanBoSoPurchase("fixture", enabled=True, opener=self.opener)
        with self.assertRaises(ValueError):
            client.buy("upgrade-sku", 2, "upgrade-operation-2",
                       purchase_inputs={"customer_email": "buyer@example.com"},
                       product_type="upgrade_account")
        with self.assertRaises(ValueError):
            client.buy("upgrade-sku", 1, "upgrade-operation-3",
                       purchase_inputs={"customer_accounts": ["buyer@example.com"]},
                       product_type="upgrade_account")
        self.opener.open.assert_not_called()

    def test_paid_upgrade_requires_payment_details_and_final_quantity(self):
        from purchase import PurchaseNeedsReview

        pending = {
            "success": True,
            "order": {
                "orderCode": "ORDER_UPGRADE_PENDING", "status": "paid", "productId": "upgrade-sku",
                "productType": "upgrade_account", "quantity": 1,
            },
        }
        client = CanBoSoPurchase("fixture", enabled=True, opener=self.opener)
        for response in (pending,
                         {**pending, "payment": {"amount": 159000, "currency": "VND"}},
                         {**pending, "order": {**pending["order"], "finalQuantity": 1}}):
            self.opener.open.return_value = io.BytesIO(json.dumps(response).encode())
            with self.subTest(response=response), self.assertRaises(PurchaseNeedsReview):
                client.buy("upgrade-sku", 1, "upgrade-pending-operation",
                           purchase_inputs={"customer_email": "buyer@example.com"},
                           product_type="upgrade_account")

        pending_valid = {
            **pending,
            "order": {**pending["order"], "finalQuantity": 1},
            "payment": {"amount": 159000, "currency": "VND", "balance": 841000},
        }
        self.opener.open.return_value = io.BytesIO(json.dumps(pending_valid).encode())
        result = client.buy("upgrade-sku", 1, "upgrade-pending-operation",
                            purchase_inputs={"customer_email": "buyer@example.com"},
                            product_type="upgrade_account")
        self.assertEqual((result.state, result.fulfillment_status), ("PENDING", "processing"))

    def test_slot_inputs_and_response_fail_closed_before_or_after_request(self):
        client = CanBoSoPurchase("fixture", enabled=True, opener=self.opener)
        invalid = (
            ("slot_chatgpt_business", 1, None, "slot"),
            ("slot_chatgpt_business", 1, {"customer_email": "buyer@example.com"}, "slot"),
            ("slot_chatgpt_business", 1, {"customer_email": "buyer@example.com", "slot_months": "3"}, "slot"),
            ("catalog-slot", 2, {"customer_email": "buyer@example.com"}, "slot"),
            ("catalog-slot", 1, {"customer_email": "buyer@example.com", "slot_months": 3}, "slot"),
            ("catalog-slot", 1, {"customer_email": "not-an-email"}, "slot"),
            ("regular-account", 1, {"customer_email": "buyer@example.com"}, "account"),
        )
        for product_id, quantity, inputs, product_type in invalid:
            with self.subTest(product_id=product_id, inputs=inputs):
                with self.assertRaises(ValueError):
                    client.buy(product_id, quantity, "order-slot-invalid", purchase_inputs=inputs,
                               product_type=product_type)
        self.opener.open.assert_not_called()

        slot = {
            "success": True,
            "order": {
                "orderCode": "ORDER_SLOT_BAD", "status": "completed",
                "productId": "slot_chatgpt_business", "productType": "slot",
                "quantity": 1, "finalQuantity": 1, "customerEmail": "buyer@example.com",
                "slotMonths": 3, "fulfillmentStatus": "waiting_seller",
            },
        }
        self.opener.open.return_value = io.BytesIO(json.dumps(slot).encode())
        with self.assertRaises(PurchaseNeedsReview):
            client.buy("slot_chatgpt_business", 1, "order-slot-bad",
                       purchase_inputs={"customer_email": "buyer@example.com", "slot_months": 3},
                       product_type="slot")

        slot["order"]["status"] = "completed"
        slot["order"]["fulfillmentStatus"] = "invited"
        slot["order"]["customerEmail"] = "other@example.com"
        self.opener.open.return_value = io.BytesIO(json.dumps(slot).encode())
        with self.assertRaises(PurchaseNeedsReview):
            client.buy("slot_chatgpt_business", 1, "order-slot-email-mismatch",
                       purchase_inputs={"customer_email": "buyer@example.com", "slot_months": 3},
                       product_type="slot")

        slot["order"]["customerEmail"] = "buyer@example.com"
        slot["order"]["slotMonths"] = 6
        self.opener.open.return_value = io.BytesIO(json.dumps(slot).encode())
        with self.assertRaises(PurchaseNeedsReview):
            client.buy("slot_chatgpt_business", 1, "order-slot-month-mismatch",
                       purchase_inputs={"customer_email": "buyer@example.com", "slot_months": 3},
                       product_type="slot")

        slot["order"]["slotMonths"] = 3
        self.opener.open.return_value = io.BytesIO(json.dumps(slot).encode())
        with self.assertRaises(PurchaseNeedsReview):
            client.buy("slot_chatgpt_business", 1, "order-slot-missing-payment",
                       purchase_inputs={"customer_email": "buyer@example.com", "slot_months": 3},
                       product_type="slot")
        self.assertEqual(self.opener.open.call_count, 4)

    def test_exact_lookup_uses_read_only_header(self):
        from purchase import lookup_order

        self.opener.open.return_value = io.BytesIO(json.dumps({
            "success": True, "orders": [{"orderCode": "ORDER42", "status": "paid", "quantity": 1,
                                            "deliveredAt": None}]
        }).encode())
        result = lookup_order("fixture", "ORDER42", opener=self.opener)
        request = self.opener.open.call_args.args[0]
        self.assertEqual(request.get_method(), "GET")
        self.assertTrue(request.full_url.endswith("?orderCode=ORDER42"))
        self.assertEqual(request.get_header("X-buyer-key"), "fixture")
        self.assertEqual(result.status, "paid")
        self.assertIsNone(result.delivered_at)

    def test_exact_lookup_retains_supplier_delivery_timestamp(self):
        from purchase import lookup_order

        self.opener.open.return_value = io.BytesIO(json.dumps({
            "success": True, "orders": [{"orderCode": "ORDER42", "status": "completed", "quantity": 1,
                                            "deliveredAt": "2026-12-11T10:00:00.000Z"}]
        }).encode())
        result = lookup_order("fixture", "ORDER42", opener=self.opener)
        self.assertEqual(result.delivered_at, "2026-12-11T10:00:00.000Z")

    def test_order_lookup_exposes_supplier_retry_after_on_rate_limit(self):
        from urllib.error import HTTPError
        from purchase import lookup_order

        self.opener.open.side_effect = HTTPError(
            "https://canboso.com/api/v2/telegram-buyer/orders", 429, "Too Many Requests",
            {"Retry-After": "300"}, None,
        )
        with self.assertRaises(PurchaseNeedsReview) as raised:
            lookup_order("fixture", "ORDER42", opener=self.opener)
        self.assertEqual(raised.exception.retry_after, 300)
