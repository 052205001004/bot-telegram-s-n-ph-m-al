import tempfile
import unittest
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from threading import Event, Thread
from time import sleep, time

from shop import Shop
from supplier_registry import SupplierOffer, SupplierOutcome, SupplierRegistry


class FakeSupplier:
    max_call_seconds = 30

    def __init__(self, name, price, *, stock=10, state="HEALTHY", capabilities=("purchase",)):
        self.provider_id = name
        self.price = price
        self.stock = stock
        self.state = state
        self.capabilities = frozenset(capabilities)
        self.calls = []
        self.failure = None
        self.outcome = None
        self.reconciliation = None
        self.started = None
        self.release = None

    def offers(self):
        return [SupplierOffer(self.provider_id, self.provider_id + "-sku", "account", "VND",
                              self.price, self.stock, self.capabilities)]

    def health(self):
        return self.state

    def purchase(self, sku, quantity, operation_id, timeout):
        self.calls.append((sku, quantity, operation_id))
        if self.started is not None:
            self.started.set()
            if not self.release.wait(5):
                raise TimeoutError("test provider barrier expired")
        if self.failure:
            raise self.failure
        if self.outcome:
            return self.outcome
        self.reconciliation = SupplierOutcome(
            self.provider_id, "COMPLETED", self.provider_id + "-order", "lookup confirms purchase",
        )
        return SupplierOutcome(self.provider_id, "COMPLETED", self.provider_id + "-order")

    def reconcile(self, operation_id, timeout):
        if self.reconciliation:
            return self.reconciliation
        return SupplierOutcome(self.provider_id, "UNKNOWN", evidence="provider cannot confirm outcome")


class SupplierRegistryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.shop = Shop(Path(self.temp.name) / "registry.sqlite")
        self.shop.seed()
        self.first = FakeSupplier("first", 100)
        self.second = FakeSupplier("second", 80)
        self.registry = SupplierRegistry(self.shop, [(self.first, 20), (self.second, 10)])
        self.registry.map_sku("first", "bwd-product", "first-sku")
        self.registry.map_sku("second", "bwd-product", "second-sku")

    def tearDown(self):
        self.temp.cleanup()

    def test_multiple_sources_compare_health_stock_capability_and_priority(self):
        self.assertEqual([offer.provider for offer in self.registry.offers("bwd-product")],
                         ["second", "first"])
        self.assertEqual(self.registry.select("bwd-product").provider, "second")
        self.second.stock = 0
        self.assertEqual(self.registry.select("bwd-product").provider, "first")
        self.first.state = "STALE"
        with self.assertRaises(LookupError):
            self.registry.select("bwd-product")

    def test_no_failover_after_unknown_outcome_but_definitive_failure_can_be_reviewed(self):
        offer = self.registry.select("bwd-product")
        self.registry.plan("order-one", offer, "operation-one")
        self.assertFalse(self.registry.failover_allowed("order-one"))
        self.second.outcome = SupplierOutcome("second", "UNKNOWN", "maybe-created")
        self.registry.execute("order-one", 1)
        self.assertFalse(self.registry.failover_allowed("order-one"))
        self.second.reconciliation = SupplierOutcome(
            "second", "FAILED_DEFINITIVE", evidence="lookup confirms operation absent", terminal=True,
        )
        self.registry.review_failure("order-one", "supplier operator checked transaction history", 88)
        self.assertTrue(self.registry.failover_allowed("order-one"))
        fallback = next(offer for offer in self.registry.offers("bwd-product") if offer.provider == "first")
        self.registry.plan("order-one", fallback, "operation-two")
        self.second.outcome = None
        self.registry.execute("order-one", 1)
        self.assertFalse(self.registry.failover_allowed("order-one"))

    def test_ambiguous_provider_exception_quarantines_and_never_submits_to_another(self):
        offer = self.registry.select("bwd-product")
        self.registry.plan("ambiguous-order", offer, "operation-ambiguous")
        self.second.failure = TimeoutError("response lost")
        with self.assertRaises(TimeoutError):
            self.registry.execute("ambiguous-order", 1)
        self.assertFalse(self.registry.failover_allowed("ambiguous-order"))
        self.assertEqual(len(self.second.calls), 1)
        self.assertEqual(self.first.calls, [])
        with self.assertRaises(ValueError):
            self.registry.plan("ambiguous-order", self.registry.offers("bwd-product")[1], "fallback")
        self.second.reconciliation = SupplierOutcome(
            "second", "FAILED_DEFINITIVE", evidence="lookup confirms operation absent", terminal=True,
        )
        self.registry.review_failure("ambiguous-order", "supplier confirmed no order was created", 88)
        with closing(self.shop.connect()) as db:
            source, evidence = db.execute(
                "SELECT source,evidence FROM supplier_transaction_reviews WHERE order_id='ambiguous-order' "
                "ORDER BY id DESC LIMIT 1"
            ).fetchone()
        self.assertEqual(source, "PROVIDER_RESPONSE")
        self.assertIn("supplier confirmed no order was created", evidence)
        self.assertIn("lookup confirms operation absent", evidence)

    def test_typed_provider_failure_is_persisted_before_failover(self):
        offer = self.registry.select("bwd-product")
        self.registry.plan("definitive-order", offer, "operation-definitive")
        self.second.outcome = SupplierOutcome(
            "second", "FAILED_DEFINITIVE", "supplier-ref-41", "validated HTTP 422 no order created", True,
        )
        self.registry.execute("definitive-order", 1)
        self.assertTrue(self.registry.failover_allowed("definitive-order"))
        with closing(self.shop.connect()) as db:
            source, evidence, reference = db.execute(
                "SELECT r.source,r.evidence,t.supplier_reference FROM supplier_transaction_reviews r "
                "JOIN supplier_transactions t USING(order_id,attempt) WHERE r.order_id='definitive-order'"
            ).fetchone()
        self.assertEqual((source, evidence, reference),
                         ("PROVIDER_RESPONSE", "validated HTTP 422 no order created", "supplier-ref-41"))

    def test_malformed_non_boolean_terminal_claim_cannot_authorize_failover(self):
        offer = self.registry.select("bwd-product")
        self.registry.plan("malformed-terminal-order", offer, "operation-malformed-terminal")
        self.second.outcome = SupplierOutcome(
            "second", "FAILED_DEFINITIVE", evidence="no row observed", terminal="false",
        )
        self.registry.execute("malformed-terminal-order", 1)
        self.assertFalse(self.registry.failover_allowed("malformed-terminal-order"))

    def test_manual_review_cannot_authorize_failover_while_provider_call_is_active(self):
        started, release = Event(), Event()
        self.second.max_call_seconds = 1
        self.second.started, self.second.release = started, release
        offer = self.registry.select("bwd-product")
        self.registry.plan("active-order", offer, "operation-active")
        timed_out = Event()
        def execute():
            try:
                self.registry.execute("active-order", 1)
            except TimeoutError:
                timed_out.set()
        worker = Thread(target=execute)
        worker.start()
        self.assertTrue(started.wait(2))
        with self.assertRaisesRegex(ValueError, "active"):
            self.registry.review_failure("active-order", "no order created", 88)
        self.assertFalse(self.registry.failover_allowed("active-order"))
        self.assertTrue(timed_out.wait(2))
        with closing(self.shop.connect()) as db:
            state, lease = db.execute("SELECT state,lease_until FROM supplier_transactions "
                                      "WHERE order_id='active-order'").fetchone()
        self.assertEqual(state, "SUBMITTED")
        self.assertGreaterEqual(lease, datetime.now(timezone.utc).isoformat(timespec="seconds"))
        with self.assertRaisesRegex(ValueError, "active"):
            self.registry.review_failure("active-order", "no order created", 88)
        release.set()
        worker.join(3)
        self.assertFalse(worker.is_alive())
        deadline = time() + 2
        while time() < deadline:
            with closing(self.shop.connect()) as db:
                state = db.execute("SELECT state FROM supplier_transactions WHERE order_id='active-order'").fetchone()[0]
            if state == "COMPLETED":
                break
            sleep(0.02)
        self.assertEqual(state, "COMPLETED")
        self.assertFalse(self.registry.failover_allowed("active-order"))
        # Let the provider heartbeat observe completion before deleting its SQLite DB on Windows.
        sleep(0.1)

    def test_expired_process_lease_quarantines_before_operator_failure_review(self):
        offer = self.registry.select("bwd-product")
        self.registry.plan("stale-order", offer, "operation-stale")
        self.registry.mark_submitted("stale-order")
        with closing(self.shop.connect()) as db, db:
            db.execute("UPDATE supplier_transactions SET lease_until='2000-01-01T00:00:00+00:00' "
                       "WHERE order_id='stale-order'")
        self.assertEqual(self.registry.quarantine_expired_leases(), 1)
        with closing(self.shop.connect()) as db:
            state = db.execute("SELECT state FROM supplier_transactions WHERE order_id='stale-order'").fetchone()[0]
            evidence = db.execute("SELECT source FROM supplier_transaction_reviews "
                                  "WHERE order_id='stale-order'").fetchone()[0]
        self.assertEqual((state, evidence), ("UNKNOWN", "STALE_LEASE"))
        self.assertFalse(self.registry.failover_allowed("stale-order"))
        self.second.reconciliation = SupplierOutcome(
            "second", "FAILED_DEFINITIVE", evidence="lookup confirms operation absent", terminal=True,
        )
        self.registry.review_failure("stale-order", "supplier confirmed no purchase exists", 88)
        self.assertTrue(self.registry.failover_allowed("stale-order"))

    def test_stale_lease_during_active_call_still_requires_supplier_reconciliation(self):
        started, release = Event(), Event()
        self.second.max_call_seconds = 1
        self.second.started, self.second.release = started, release
        offer = self.registry.select("bwd-product")
        self.registry.plan("stale-active-order", offer, "operation-stale-active")
        worker = Thread(target=lambda: self._execute_quietly("stale-active-order"))
        worker.start()
        self.assertTrue(started.wait(2))
        with closing(self.shop.connect()) as db, db:
            db.execute("UPDATE supplier_transactions SET lease_until='2000-01-01T00:00:00+00:00' "
                       "WHERE order_id='stale-active-order'")
        self.registry.quarantine_expired_leases()
        with self.assertRaisesRegex(ValueError, "active"):
            self.registry.review_failure("stale-active-order", "operator believes no order exists", 88)
        self.assertFalse(self.registry.failover_allowed("stale-active-order"))
        release.set()
        worker.join(2)
        deadline = time() + 2
        while time() < deadline and self.second.reconciliation is None:
            sleep(0.02)
        with self.assertRaisesRegex(ValueError, "Only an unknown provider outcome"):
            self.registry.review_failure("stale-active-order", "reconciliation checked after lease expiry", 88)
        self.assertFalse(self.registry.failover_allowed("stale-active-order"))

    def _execute_quietly(self, order_id):
        try:
            self.registry.execute(order_id, 1)
        except Exception:
            pass

    def test_cross_registry_reconciliation_requires_terminal_fence(self):
        started, release = Event(), Event()
        self.second.max_call_seconds = 1
        self.second.started, self.second.release = started, release
        offer = self.registry.select("bwd-product")
        self.registry.plan("cross-registry-order", offer, "operation-cross-registry")
        worker = Thread(target=lambda: self._execute_quietly("cross-registry-order"))
        worker.start()
        self.assertTrue(started.wait(2))
        with closing(self.shop.connect()) as db, db:
            db.execute("UPDATE supplier_transactions SET lease_until='2000-01-01T00:00:00+00:00' "
                       "WHERE order_id='cross-registry-order'")
        second_registry = SupplierRegistry(self.shop, [(self.first, 20), (self.second, 10)])
        self.second.reconciliation = SupplierOutcome(
            "second", "FAILED_DEFINITIVE", evidence="no row observed", terminal=False,
        )
        with self.assertRaisesRegex(ValueError, "terminal reconciliation"):
            second_registry.review_failure("cross-registry-order", "operator checked", 88)
        self.assertFalse(second_registry.failover_allowed("cross-registry-order"))
        release.set()
        worker.join(2)
        deadline = time() + 2
        while time() < deadline:
            with closing(self.shop.connect()) as db:
                state = db.execute("SELECT state FROM supplier_transactions WHERE order_id=?",
                                   ("cross-registry-order",)).fetchone()[0]
            if state == "UNKNOWN":
                break
            sleep(0.02)
        self.assertEqual(state, "UNKNOWN")
        self.assertFalse(second_registry.failover_allowed("cross-registry-order"))


if __name__ == "__main__":
    unittest.main()
