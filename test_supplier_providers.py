import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Barrier

from catalog_snapshot import CatalogSnapshot
from purchase import PurchaseResult
from shop import Shop
from supplier import SupplierProduct
from supplier_health import SupplierHealth
from supplier_providers import (
    CanBoSoSupplierProvider,
    InternalInventorySupplierProvider,
    MockSupplierProvider,
)
from supplier_registry import SupplierOffer, SupplierOutcome, SupplierProvider


class FakePurchaseAdapter:
    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error
        self.calls = []

    def buy(self, sku, quantity, operation_id):
        self.calls.append((sku, quantity, operation_id))
        if self.error:
            raise self.error
        return self.result


class SupplierProviderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.shop = Shop(Path(self.temp.name) / "providers.sqlite")
        self.shop.seed()

    def tearDown(self):
        self.temp.cleanup()

    def test_canboso_adapter_only_exposes_fresh_account_offers(self):
        snapshot = CatalogSnapshot(self.shop)
        now = 1000.0
        snapshot.store([
            SupplierProduct("account-sku", "Account", 1000, 5, "account"),
            SupplierProduct("slot-sku", "Slot", 500, 5, "slot"),
            SupplierProduct("unknown-sku", "Unknown type", 300, 5, None),
        ], now)
        snapshot.health.record_success(now)
        purchase = FakePurchaseAdapter()
        provider = CanBoSoSupplierProvider(snapshot, purchase, lambda *_: None, clock=lambda: now)

        self.assertIsInstance(provider, SupplierProvider)
        self.assertEqual(provider.health(), "HEALTHY")
        offers = provider.offers()
        self.assertEqual([offer.sku for offer in offers], ["account-sku"])
        self.assertIn("account", offers[0].capabilities)

        stale = CanBoSoSupplierProvider(snapshot, purchase, lambda *_: None, clock=lambda: now + 61)
        self.assertEqual(stale.health(), "STALE")
        self.assertEqual(stale.offers(), [])

    def test_canboso_purchase_persists_credentials_through_sink_without_exposing_them(self):
        snapshot = CatalogSnapshot(self.shop)
        now = 1000.0
        snapshot.store([SupplierProduct("safe-sku", "Account", 1000, 5, "account")], now)
        snapshot.health.record_success(now)
        secret_credentials = (("fixture-user", "fixture-password"),)
        purchase = FakePurchaseAdapter(PurchaseResult("supplier-ref-1", "COMPLETED", secret_credentials))
        persisted = []
        provider = CanBoSoSupplierProvider(snapshot, purchase, lambda order, accounts: persisted.append((order, accounts)),
                                           clock=lambda: now)

        result = provider.purchase("safe-sku", 1, "operation-order-1", provider.max_call_seconds)

        self.assertEqual(result, SupplierOutcome(
            "canboso", "COMPLETED", "supplier-ref-1",
            "CanBoSo purchase and protected delivery persistence completed.",
        ))
        self.assertEqual(persisted, [("operation-order-1", secret_credentials)])
        self.assertNotIn("fixture-password", repr(result))

    def test_canboso_missing_sink_and_unavailable_reconciliation_never_claim_terminal_failure(self):
        snapshot = CatalogSnapshot(self.shop)
        with self.assertRaisesRegex(ValueError, "delivery sink"):
            CanBoSoSupplierProvider(snapshot, FakePurchaseAdapter(), None)
        provider = CanBoSoSupplierProvider(snapshot, FakePurchaseAdapter(), lambda *_: None)
        result = provider.reconcile("uncertain-op", provider.max_call_seconds)
        self.assertEqual(result.state, "UNKNOWN")
        self.assertIsNot(result.terminal, True)
        self.assertIn("does not publish terminal", result.evidence)

    def test_canboso_pending_result_stays_unknown(self):
        snapshot = CatalogSnapshot(self.shop)
        now = 1000.0
        snapshot.store([SupplierProduct("safe-sku", "Account", 1000, 5, "account")], now)
        snapshot.health.record_success(now)
        provider = CanBoSoSupplierProvider(
            snapshot, FakePurchaseAdapter(PurchaseResult("pending-ref", "PENDING")),
            lambda *_: self.fail("pending purchase must not be delivered"), clock=lambda: now,
        )
        result = provider.purchase("safe-sku", 1, "operation-order-2", provider.max_call_seconds)
        self.assertEqual(result.state, "UNKNOWN")
        self.assertEqual(result.reference, "pending-ref")

    def test_mock_provider_idempotency_is_durable_and_stock_is_not_double_decremented(self):
        offer = SupplierOffer("mock", "digital-1", "license", "VND", 25000, 3,
                              frozenset({"purchase", "digital_delivery"}))
        first = MockSupplierProvider(self.shop, [offer])
        second = MockSupplierProvider(self.shop, [offer])
        self.assertIsInstance(first, SupplierProvider)
        self.assertEqual(first.health(), "HEALTHY")
        self.assertEqual(first.offers()[0].available, 3)
        barrier = Barrier(2)

        def buy(provider):
            barrier.wait()
            return provider.purchase("digital-1", 2, "mock-operation-1", provider.max_call_seconds)

        with ThreadPoolExecutor(2) as pool:
            outcomes = list(pool.map(buy, (first, second)))
        self.assertEqual(outcomes[0], outcomes[1])
        self.assertEqual(outcomes[0].state, "COMPLETED")
        self.assertEqual(first.offers()[0].available, 1)
        self.assertEqual(first.reconcile("mock-operation-1", first.max_call_seconds), outcomes[0])

    def test_mock_provider_records_terminal_local_stock_rejection(self):
        offer = SupplierOffer("mock", "digital-1", "license", "VND", 25000, 1,
                              frozenset({"purchase"}))
        provider = MockSupplierProvider(self.shop, [offer])
        first = provider.purchase("digital-1", 2, "mock-out-of-stock", provider.max_call_seconds)
        retry = provider.purchase("digital-1", 2, "mock-out-of-stock", provider.max_call_seconds)
        self.assertEqual(first, retry)
        self.assertEqual(first.state, "FAILED_DEFINITIVE")
        self.assertIs(first.terminal, True)
        self.assertEqual(provider.offers()[0].available, 1)
        self.assertEqual(provider.reconcile("mock-out-of-stock", provider.max_call_seconds), first)

    def _configured_internal_inventory(self):
        with closing(self.shop.connect()) as db, db:
            db.execute("INSERT INTO products VALUES (2,'Internal codes',1000,0)")
        inventory = self.shop.configure_internal_inventory(bytes(range(32)))
        inventory.enable(2)
        inventory.add(2, "synthetic-license-A\nsynthetic-license-B")
        return inventory

    def test_internal_inventory_provider_requires_payment_and_allocates_once(self):
        inventory = self._configured_internal_inventory()
        provider = InternalInventorySupplierProvider(self.shop, inventory, {"internal-sku": 2})
        self.assertIsInstance(provider, SupplierProvider)
        self.assertEqual(provider.health(), "HEALTHY")
        self.assertEqual(provider.offers()[0].available, 2)

        unpaid, _ = self.shop.checkout(44, 2, 1)
        uncertain = provider.purchase("internal-sku", 1, unpaid, provider.max_call_seconds)
        self.assertEqual(uncertain.state, "UNKNOWN")
        self.assertEqual(inventory.summary(2)["available"], 2)

        order, total = self.shop.checkout(44, 2, 1, idempotency_key="paid-internal-order")
        self.shop.confirm_mock(44, order, total)
        first = provider.purchase("internal-sku", 1, order, provider.max_call_seconds)
        retry = provider.purchase("internal-sku", 1, order, provider.max_call_seconds)
        self.assertEqual(first, retry)
        self.assertEqual(first.state, "COMPLETED")
        self.assertEqual(inventory.summary(2)["available"], 1)
        with closing(self.shop.connect()) as db:
            delivered = db.execute("SELECT state,order_id FROM internal_inventory_items "
                                   "WHERE state='DELIVERED'").fetchone()
        self.assertEqual((delivered["state"], delivered["order_id"]), ("DELIVERED", order))
        self.assertEqual(provider.reconcile(order, provider.max_call_seconds), first)

    def test_internal_inventory_unknown_outcome_does_not_enable_failover(self):
        inventory = self._configured_internal_inventory()
        provider = InternalInventorySupplierProvider(self.shop, inventory, {"internal-sku": 2})
        result = provider.reconcile("unmapped-operation", provider.max_call_seconds)
        self.assertEqual(result.state, "UNKNOWN")
        self.assertIsNot(result.terminal, True)


if __name__ == "__main__":
    unittest.main()
