import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from catalog_snapshot import CatalogSnapshot
from fulfillment import Fulfillment
from purchase import PurchaseResult
from shop import Shop
from stars import Stars
from supplier import SupplierProduct
from supplier_checkout import SupplierCheckout


class SupplierCheckoutTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        shop = Shop(Path(directory.name) / "test.sqlite")
        self.stars = Stars(shop, bytes(32))
        self.fulfillment = Fulfillment(self.stars)
        self.catalog = CatalogSnapshot(shop)
        self.catalog.store([SupplierProduct("fixture-sku", "Fixture", 159000, 4, "account")], 99)
        self.checkout = SupplierCheckout(
            shop, self.catalog, self.stars, self.fulfillment, 1000, clock=lambda: 100
        )

    def event(self):
        invoice = self.checkout.quote(12, 1, 2)
        self.assertEqual(invoice["prices"][0]["amount"], 360)
        return dict(currency="XTR", total_amount=360, invoice_payload=invoice["payload"],
                    id="query", telegram_payment_charge_id="charge")

    def test_snapshot_to_stars_and_supplier_worker(self):
        event = self.event()
        self.assertFalse(self.checkout.precheckout(13, event))
        self.assertTrue(self.checkout.precheckout(12, event))
        order = self.stars.paid(12, event)
        buy = Mock(return_value=PurchaseResult("fixture-1", "COMPLETED",
                                               (("one", "fixture"), ("two", "fixture"))))
        self.assertEqual(self.fulfillment.process_one(buy), "READY")
        buy.assert_called_once_with("fixture-sku", 2, order)

    def test_price_change_and_stock_drop_reject_existing_quote(self):
        event = self.event()
        self.catalog.store([SupplierProduct("fixture-sku", "Fixture", 170000, 4, "account")], 100)
        self.assertFalse(self.checkout.precheckout(12, event))
        self.catalog.store([SupplierProduct("fixture-sku", "Fixture", 159000, 1, "account")], 100)
        self.assertFalse(self.checkout.precheckout(12, event))

    def test_live_telegram_route_with_mock_transports(self):
        from live_commerce import LiveCommerce

        fetch = Mock(return_value=[SupplierProduct("fixture-sku", "Fixture", 159000, 4, "account")])
        buy = Mock(return_value=PurchaseResult("fixture-1", "COMPLETED", (("one", "fixture"),)))
        commerce = LiveCommerce(self.stars.shop, self.catalog, fetch, buy, bytes(32), 1000,
                                clock=lambda: 100)
        telegram = Mock()
        message = {"chat": {"type": "private", "id": 12}, "from": {"id": 12}}
        self.assertTrue(commerce.handle({"message": dict(message, text="/buy 1 1")}, telegram))
        self.assertEqual(telegram.call_args.args, ("sendInvoice",))
        event = dict(currency="XTR", total_amount=180,
                     invoice_payload=telegram.call_args.kwargs["payload"])
        query = dict(event, id="q", **{"from": {"id": 12}})
        commerce.handle({"pre_checkout_query": query}, telegram)
        self.assertTrue(telegram.call_args.kwargs["ok"])
        commerce.handle({"message": dict(message, successful_payment=dict(
            event, telegram_payment_charge_id="fixture-charge"
        ))}, telegram)
        self.assertTrue(commerce.work(telegram))
        self.assertEqual(telegram.call_args.args, ("sendMessage",))
        self.assertEqual(telegram.call_args.kwargs["chat_id"], 12)
        self.assertFalse(commerce.work(telegram))
        buy.assert_called_once()

    def test_price_rules_match_catalog_checkout_and_existing_quote(self):
        event = self.event()
        rules = self.checkout.pricing
        rules.set_rule(1, "shop", "*", 1500)
        rules.set_rule(1, "kind", "account", 2000)
        rules.set_rule(1, "sku", "fixture-sku", 2500)
        text = self.catalog.show(None, None, 1, "", clock=lambda: 100)
        self.assertIn("199,000 đ", text)
        self.assertFalse(self.checkout.precheckout(12, event))
        invoice = self.checkout.quote(12, 1, 2)
        self.assertEqual(invoice["prices"][0]["amount"], 398)
