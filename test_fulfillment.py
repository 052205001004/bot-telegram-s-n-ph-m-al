import tempfile
import unittest
from decimal import Decimal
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

    def test_abandoned_purchasing_job_moves_to_review_without_purchase_retry(self):
        from contextlib import closing

        self.flow.bind(12, self.order, "sku")
        self.assertTrue(self.stars.precheckout(12, self.event))
        self.stars.paid(12, self.event)
        with closing(self.shop.connect()) as db, db:
            db.execute(
                "UPDATE supplier_jobs SET state='PURCHASING',purchasing_at='2000-01-01 00:00:00' "
                "WHERE order_id=?", (self.order,),
            )

        retry = Mock(side_effect=AssertionError("unknown purchase must not be replayed"))

        self.assertIsNone(self.flow.process_one(retry))
        retry.assert_not_called()
        with closing(self.shop.connect()) as db:
            states = db.execute(
                "SELECT s.state AS supplier,j.state AS payment FROM supplier_jobs s "
                "JOIN stars_jobs j ON j.order_id=s.order_id WHERE s.order_id=?", (self.order,),
            ).fetchone()
        self.assertEqual((states["supplier"], states["payment"]), ("NEEDS_REVIEW", "NEEDS_REVIEW"))

    def test_recent_purchasing_job_is_not_treated_as_abandoned(self):
        from contextlib import closing

        self.flow.bind(12, self.order, "sku")
        self.assertTrue(self.stars.precheckout(12, self.event))
        self.stars.paid(12, self.event)
        with closing(self.shop.connect()) as db, db:
            db.execute(
                "UPDATE supplier_jobs SET state='PURCHASING',purchasing_at=CURRENT_TIMESTAMP "
                "WHERE order_id=?", (self.order,),
            )

        retry = Mock(side_effect=AssertionError("active purchase must not be replayed"))

        self.assertIsNone(self.flow.process_one(retry))
        retry.assert_not_called()
        with closing(self.shop.connect()) as db:
            state = db.execute(
                "SELECT state FROM supplier_jobs WHERE order_id=?", (self.order,),
            ).fetchone()[0]
        self.assertEqual(state, "PURCHASING")

    def test_migration_marks_legacy_purchasing_jobs_for_safe_review(self):
        from contextlib import closing

        self.flow.bind(12, self.order, "sku")
        self.assertTrue(self.stars.precheckout(12, self.event))
        self.stars.paid(12, self.event)
        with closing(self.shop.connect()) as db, db:
            db.execute("DROP TABLE supplier_observations")
            db.execute("DROP TABLE supplier_purchase_charges")
            db.execute("DROP TABLE supplier_pending_charges")
            db.execute("DROP TABLE supplier_balance_resume_audit")
            db.execute("DROP TABLE supplier_order_poll_control")
            db.execute("DROP TABLE supplier_jobs")
            db.execute("DELETE FROM schema_versions WHERE component='fulfillment'")
            db.execute("""
                CREATE TABLE supplier_jobs (
                    order_id TEXT PRIMARY KEY REFERENCES stars_invoices(order_id),
                    sku TEXT NOT NULL,
                    state TEXT NOT NULL DEFAULT 'WAITING_PAYMENT'
                        CHECK(state IN ('WAITING_PAYMENT','PURCHASING','READY','NEEDS_REVIEW')),
                    supplier_order TEXT
                )
            """)
            db.execute("""
                CREATE TABLE supplier_observations (
                    id INTEGER PRIMARY KEY, order_id TEXT NOT NULL REFERENCES supplier_jobs(order_id),
                    supplier_order TEXT NOT NULL, status TEXT NOT NULL,
                    checked_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)
            db.execute("INSERT INTO schema_versions VALUES ('fulfillment',2)")
            db.execute(
                "INSERT INTO supplier_jobs(order_id,sku,state) VALUES (?,?,'PURCHASING')",
                (self.order, "sku"),
            )

        restarted = Fulfillment(Stars(self.shop, bytes(32)))
        retry = Mock(side_effect=AssertionError("legacy unknown purchase must not be replayed"))

        self.assertIsNone(restarted.process_one(retry))
        retry.assert_not_called()
        with closing(self.shop.connect()) as db:
            states = db.execute(
                "SELECT s.state AS supplier,j.state AS payment FROM supplier_jobs s "
                "JOIN stars_jobs j ON j.order_id=s.order_id WHERE s.order_id=?", (self.order,),
            ).fetchone()
        self.assertEqual((states["supplier"], states["payment"]), ("NEEDS_REVIEW", "NEEDS_REVIEW"))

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

    def test_confirmed_supplier_charge_is_saved_separately_from_catalog_estimate(self):
        from contextlib import closing

        self.flow.bind(12, self.order, "sku")
        self.stars.precheckout(12, self.event)
        self.stars.paid(12, self.event)
        buy = Mock(return_value=PurchaseResult(
            "S2", "COMPLETED", (("user", "fixture"),), Decimal("1.25"), "USD", Decimal("8.75")
        ))
        balance = Mock()
        self.assertEqual(self.flow.process_one(buy, balance_book=balance), "READY")
        with closing(self.shop.connect()) as db:
            charge = db.execute("SELECT * FROM supplier_purchase_charges WHERE order_id=?",
                                (self.order,)).fetchone()
        self.assertEqual((charge["supplier_order"], charge["amount"], charge["currency"],
                          charge["balance_after"]), ("S2", "1.25", "USD", "8.75"))
        balance.record_purchase_response.assert_called_once_with(Decimal("8.75"), "USD", unittest.mock.ANY)

    def test_completed_charge_is_recorded_when_delivery_payload_needs_review(self):
        from contextlib import closing
        from supplier_balance import SupplierBalanceBook

        self.flow.bind(12, self.order, "sku")
        self.stars.precheckout(12, self.event)
        self.stars.paid(12, self.event)
        balance = SupplierBalanceBook(self.shop)
        buy = Mock(return_value=PurchaseResult(
            "S3", "COMPLETED", (("user", "x" * 4100),), Decimal("159000"),
            "VND", Decimal("841000"),
        ))
        self.assertEqual(self.flow.process_one(buy, balance_book=balance), "NEEDS_REVIEW")
        with closing(self.shop.connect()) as db:
            charge = db.execute("SELECT amount,currency,balance_after FROM supplier_purchase_charges "
                                "WHERE order_id=?", (self.order,)).fetchone()
            pending = db.execute("SELECT COUNT(*) FROM supplier_pending_charges WHERE order_id=?",
                                 (self.order,)).fetchone()[0]
        self.assertEqual(tuple(charge), ("159000", "VND", "841000"))
        self.assertEqual(pending, 0)
        self.assertEqual(balance.assess(1, "VND").amount, Decimal("841000"))

    def test_pending_charge_is_promoted_only_after_completed_reconciliation(self):
        from contextlib import closing
        from purchase import OrderObservation
        from supplier_balance import SupplierBalanceBook

        self.flow.bind(12, self.order, "sku")
        self.stars.precheckout(12, self.event)
        self.stars.paid(12, self.event)
        balance = SupplierBalanceBook(self.shop)
        buy = Mock(return_value=PurchaseResult(
            "S4", "PENDING", (), Decimal("159000"), "VND", Decimal("841000")
        ))
        self.assertEqual(self.flow.process_one(buy, balance_book=balance), "NEEDS_REVIEW")
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM supplier_purchase_charges WHERE order_id=?",
                                        (self.order,)).fetchone()[0], 0)
            pending = db.execute("SELECT amount,currency,balance_after,state FROM supplier_pending_charges "
                                 "WHERE order_id=?", (self.order,)).fetchone()
        self.assertEqual(tuple(pending), ("159000", "VND", "841000", "PENDING"))
        self.assertEqual(balance.assess(1, "VND").amount, Decimal("841000"))
        result = self.flow.reconcile(
            self.order, Mock(return_value=OrderObservation("S4", "completed", 1))
        )
        self.assertEqual(result.status, "completed")
        with closing(self.shop.connect()) as db:
            charge = db.execute("SELECT amount,currency FROM supplier_purchase_charges WHERE order_id=?",
                                (self.order,)).fetchone()
            state = db.execute("SELECT state FROM supplier_pending_charges WHERE order_id=?",
                               (self.order,)).fetchone()[0]
        self.assertEqual(tuple(charge), ("159000", "VND"))
        self.assertEqual(state, "CONFIRMED")

    def test_completed_slot_order_lookup_queues_invitation_notice_once(self):
        from contextlib import closing
        from purchase import OrderObservation

        self.flow.bind(12, self.order, "slot-sku", {"customer_email": "buyer@example.com"})
        self.stars.precheckout(12, self.event)
        self.stars.paid(12, self.event)
        buy = Mock(return_value=PurchaseResult(
            "SLOT42", "PENDING", (), Decimal("159000"), "VND", Decimal("4841000"), "waiting_seller"
        ))
        self.assertEqual(self.flow.process_one(buy), "NEEDS_REVIEW")
        observation = OrderObservation("SLOT42", "completed", 1, "2026-12-11T10:00:00.000Z")

        result = self.flow.reconcile(self.order, Mock(return_value=observation))
        self.assertEqual(result, observation)
        send = Mock()
        self.assertTrue(self.stars.deliver_one(send))
        self.assertEqual(send.call_args.kwargs["chat_id"], 12)
        self.assertIn("buyer@example.com", send.call_args.kwargs["text"])
        self.assertEqual(self.flow.process_one(lambda *args, **kwargs: self.fail("must not repurchase")), None)
        with closing(self.shop.connect()) as db:
            states = db.execute("SELECT s.state AS supplier,j.state AS delivery FROM supplier_jobs s "
                                "JOIN stars_jobs j ON j.order_id=s.order_id WHERE s.order_id=?",
                                (self.order,)).fetchone()
        self.assertEqual((states["supplier"], states["delivery"]), ("READY", "SENT"))

    def test_completed_slot_without_supplier_delivery_timestamp_stays_review(self):
        from contextlib import closing
        from purchase import OrderObservation

        self.flow.bind(12, self.order, "slot-sku", {"customer_email": "buyer@example.com"})
        self.stars.precheckout(12, self.event)
        self.stars.paid(12, self.event)
        buy = Mock(return_value=PurchaseResult(
            "SLOT43", "PENDING", (), Decimal("159000"), "VND", Decimal("4841000"), "waiting_seller"
        ))
        self.assertEqual(self.flow.process_one(buy), "NEEDS_REVIEW")

        self.flow.reconcile(self.order, Mock(return_value=OrderObservation("SLOT43", "completed", 1)))
        self.assertFalse(self.stars.deliver_one(Mock()))
        with closing(self.shop.connect()) as db:
            states = db.execute("SELECT s.state AS supplier,j.state AS delivery FROM supplier_jobs s "
                                "JOIN stars_jobs j ON j.order_id=s.order_id WHERE s.order_id=?",
                                (self.order,)).fetchone()
        self.assertEqual((states["supplier"], states["delivery"]), ("NEEDS_REVIEW", "QUEUED"))
