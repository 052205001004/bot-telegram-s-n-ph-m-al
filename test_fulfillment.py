import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from fulfillment import Fulfillment
from purchase import PurchaseNeedsReview, PurchaseResult
from shop import Shop
from stars import Stars


class FulfillmentTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.shop = Shop(Path(directory.name) / "shop.sqlite")
        self.shop.seed()
        self.stars = Stars(self.shop, bytes(32))
        self.flow = Fulfillment(self.stars)
        self.order, _ = self.shop.checkout(12, 1, 1)
        invoice = self.stars.invoice(12, self.order, 100)
        self.event = {
            "id": "test", "invoice_payload": invoice["payload"], "currency": "XTR",
            "total_amount": 100, "telegram_payment_charge_id": "charge-12",
        }

    def test_verified_payment_connects_purchase_to_delivery(self):
        self.flow.bind(12, self.order, "sku")
        with self.assertRaises(ValueError):
            self.flow.bind(12, self.order, "different")
        with self.assertRaises(ValueError):
            self.flow.bind(13, self.order, "sku")
        buy = Mock(return_value=PurchaseResult("S1", "COMPLETED", (("user", "fixture"),)))
        self.assertIsNone(self.flow.process_one(buy))
        buy.assert_not_called()
        self.assertTrue(self.stars.precheckout(12, self.event))
        self.stars.paid(12, self.event)
        restarted = Fulfillment(Stars(self.shop, bytes(32)))
        self.assertEqual(restarted.process_one(buy), "READY")
        self.assertIsNone(self.flow.process_one(buy))
        buy.assert_called_once_with("sku", 1, self.order)
        send = Mock()
        self.assertTrue(self.stars.deliver_one(send))
        self.assertEqual(send.call_args.kwargs["chat_id"], 12)

    def test_unknown_or_interrupted_purchase_is_not_replayed(self):
        self.flow.bind(12, self.order, "sku")
        self.assertTrue(self.stars.precheckout(12, self.event))
        self.stars.paid(12, self.event)

        def unknown(*args):
            self.assertIsNone(Fulfillment(self.stars).process_one(
                lambda *args: self.fail("Concurrent duplicate purchase")
            ))
            raise PurchaseNeedsReview

        self.assertEqual(self.flow.process_one(unknown), "NEEDS_REVIEW")
        self.assertIsNone(Fulfillment(self.stars).process_one(
            lambda *args: self.fail("Unsafe retry")
        ))
        self.assertFalse(self.stars.deliver_one(Mock()))

    def test_known_purchase_reconciliation_does_not_enqueue_delivery(self):
        from purchase import OrderObservation

        self.flow.bind(12, self.order, "sku")
        self.stars.precheckout(12, self.event)
        self.stars.paid(12, self.event)
        buy = Mock(return_value=PurchaseResult("S1", "PENDING"))
        self.assertEqual(self.flow.process_one(buy), "NEEDS_REVIEW")
        lookup = Mock(return_value=OrderObservation("S1", "completed", 1))
        self.assertEqual(self.flow.reconcile(self.order, lookup).status, "completed")
        lookup.assert_called_once_with("S1")
        self.assertFalse(self.stars.deliver_one(Mock()))
        self.assertIsNone(self.flow.process_one(buy))
        buy.assert_called_once()
