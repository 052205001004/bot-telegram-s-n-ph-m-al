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
