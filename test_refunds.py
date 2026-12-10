import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from fulfillment import Fulfillment
from refunds import Refunds
from shop import Shop
from stars import Stars


class RefundTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        shop = Shop(Path(directory.name) / "refund.sqlite")
        shop.seed()
        self.stars = Stars(shop, bytes(32))
        self.fulfillment = Fulfillment(self.stars)
        self.refunds = Refunds(self.stars)
        self.order, _ = shop.checkout(7, 1, 1)
        invoice = self.stars.invoice(7, self.order, 20)
        event = dict(id="query", currency="XTR", total_amount=20,
                     invoice_payload=invoice["payload"], telegram_payment_charge_id="test-charge")
        self.fulfillment.bind(7, self.order, "sku")
        self.assertTrue(self.stars.precheckout(7, event))
        self.stars.paid(7, event)

    def test_refund_blocks_purchase_and_does_not_repeat(self):
        call = Mock(return_value=True)
        self.assertEqual(self.refunds.request(self.order, "Test cancellation", call), "REFUNDED")
        self.assertEqual(self.refunds.request(self.order, "Test replay", call), "REFUNDED")
        call.assert_called_once_with("refundStarPayment", user_id=7,
                                     telegram_payment_charge_id="test-charge")
        buy = Mock()
        self.assertIsNone(self.fulfillment.process_one(buy))
        buy.assert_not_called()
        self.assertEqual(self.stars.history(7)[0]["state"], "REFUND_REFUNDED")
        self.assertEqual(self.stars.shop.financial_ledger.totals("XTR"),
                         {"REFUND": -20, "SALE": 20})

    def test_unknown_refund_holds_order(self):
        call = Mock(side_effect=TimeoutError)
        for _ in range(2):
            self.assertEqual(self.refunds.request(self.order, "Test timeout", call), "NEEDS_REVIEW")
        call.assert_called_once()
        self.assertFalse(self.stars.prepare_delivery(self.order, "fixture"))

    def test_prepared_delivery_blocks_refund(self):
        self.assertTrue(self.stars.prepare_delivery(self.order, "fixture"))
        call = Mock()
        with self.assertRaises(ValueError):
            self.refunds.request(self.order, "Test too late", call)
        call.assert_not_called()

    def test_confirmed_event_resolves_timeout(self):
        from contextlib import closing

        call = Mock(side_effect=TimeoutError)
        self.assertEqual(self.refunds.request(self.order, "Test timeout", call), "NEEDS_REVIEW")
        with closing(self.stars.shop.connect()) as db:
            payload = db.execute("SELECT payload FROM stars_invoices").fetchone()[0]
        event = dict(currency="XTR", total_amount=20, invoice_payload=payload,
                     telegram_payment_charge_id="test-charge")
        with self.assertRaises(ValueError):
            self.refunds.reconcile_event(8, event)
        with self.assertRaises(ValueError):
            self.refunds.reconcile_event(7, dict(event, total_amount=21))
        for _ in range(2):
            self.assertEqual(self.refunds.reconcile_event(7, event), self.order)
        self.assertEqual(self.refunds.request(self.order, "Test replay", call), "REFUNDED")
        call.assert_called_once()

    def test_external_refund_blocks_ready_delivery(self):
        from contextlib import closing

        self.assertTrue(self.stars.prepare_delivery(self.order, "fixture"))
        with closing(self.stars.shop.connect()) as db:
            payload = db.execute("SELECT payload FROM stars_invoices").fetchone()[0]
        self.refunds.reconcile_event(7, dict(
            currency="XTR", total_amount=20, invoice_payload=payload,
            telegram_payment_charge_id="test-charge",
        ))
        send = Mock()
        self.assertFalse(self.stars.deliver_one(send))
        send.assert_not_called()
