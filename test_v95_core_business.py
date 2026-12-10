import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import Mock

from admin_web import operations, translate_admin_html
from catalog_snapshot import CatalogSnapshot
from care import CustomerCare
from customer_credit import CustomerCredit
from fulfillment import Fulfillment
from purchase import PurchaseNeedsReview, PurchaseResult
from refund_approval import RefundApprovals
from shop import Shop
from stars import Stars
from supplier import SupplierProduct
from supplier_checkout import SupplierCheckout


class V95CoreBusinessTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.shop = Shop(Path(temp.name) / "core.sqlite")
        self.owner = 8101
        self.stars = Stars(self.shop, bytes(32))
        self.flow = Fulfillment(self.stars)
        self.catalog = CatalogSnapshot(self.shop)
        self.catalog.store([SupplierProduct("fixture-159", "Fixture 159", 159000, 5, "account")], 99)
        self.checkout = SupplierCheckout(
            self.shop, self.catalog, self.stars, self.flow, 1000, clock=lambda: 100,
        )
        self.checkout.balance.record_manual(5_000_000, "VND", 9001, "mock supplier balance fixture")

    def paid_order(self):
        invoice = self.checkout.quote(self.owner, 1, 1)
        self.assertEqual(invoice["prices"][0]["amount"], 180)
        self.assertEqual(self.shop.orders(self.owner)[0]["total"], 179670)
        event = {
            "id": "mock-precheckout-v95", "invoice_payload": invoice["payload"],
            "currency": "XTR", "total_amount": 180,
            "telegram_payment_charge_id": "mock-charge-v95",
        }
        self.assertTrue(self.checkout.precheckout(self.owner, event))
        return self.stars.paid(self.owner, event)

    def test_verified_payment_purchase_actual_cost_delivery_history_profit_and_owner_compensation(self):
        order = self.paid_order()
        buy = Mock(return_value=PurchaseResult(
            "supplier-mock-1", "COMPLETED", (("fixture-user", "fixture-secret"),),
            159000, "VND", 4841000,
        ))

        self.assertEqual(self.flow.process_one(
            buy, balance_book=self.checkout.balance,
            purchase_guard=self.checkout.purchase_guard,
        ), "READY")
        buy.assert_called_once_with("fixture-159", 1, order)
        self.assertEqual(self.checkout.balance.assess(0, "VND").amount, 4_841_000)

        send = Mock()
        self.assertTrue(self.stars.deliver_one(send))
        self.assertEqual(send.call_args.kwargs["chat_id"], self.owner)
        self.assertIn("fixture-user", send.call_args.kwargs["text"])
        self.assertFalse(self.stars.deliver_one(send))
        self.assertIsNone(self.flow.process_one(buy, balance_book=self.checkout.balance))
        buy.assert_called_once()
        self.assertEqual(self.stars.history(self.owner)[0]["state"], "SENT")

        with closing(self.shop.connect()) as db:
            charge = db.execute(
                "SELECT supplier_order,amount,currency,balance_after FROM supplier_purchase_charges WHERE order_id=?",
                (order,),
            ).fetchone()
            snapshot = db.execute(
                "SELECT unit_cost,quantity,total_cost FROM order_cost_snapshots WHERE order_id=?", (order,),
            ).fetchone()
        self.assertEqual(tuple(charge), ("supplier-mock-1", "159000", "VND", "4841000"))
        self.assertEqual(tuple(snapshot), (159000, 1, 159000))
        CustomerCare(self.shop)
        dashboard = operations(self.shop, "STARS_TEST")
        self.assertIn("Chênh lệch giá niêm yết và giá nhập thực tế", dashboard)
        english_dashboard = translate_admin_html(dashboard)
        self.assertIn("VND list-price spread vs confirmed supplier cost", english_dashboard)
        # Default 13% is exactly 179,670 VND for this cost; 180,000 VND in
        # the acceptance prompt is a reference price, not the current quote.
        self.assertIn("20,670", dashboard)

        approvals = RefundApprovals(self.shop)
        request = approvals.request(
            self.owner, order, "Delivered item needs review", idempotency_key="v95-refund-review",
        )
        approved = approvals.transition(
            request["id"], "APPROVED", actor_id=9001, actor_is_admin=True,
            idempotency_key="v95-refund-approved", note="Owner approved customer credit",
        )
        self.assertEqual(approved["state"], "APPROVED")
        CustomerCredit(self.shop).adjust(
            customer_id=self.owner, credit_type="COMPENSATION_CREDIT", operation="ADD",
            amount=21000, actor=9001, reason="Owner-approved compensation",
            idempotency_key="v95-compensation-credit", order_id=order,
        )
        completed = approvals.transition(
            request["id"], "CREDIT_COMPENSATED", actor_id=9001, actor_is_admin=True,
            idempotency_key="v95-compensation-complete", note="Credit written to customer ledger",
        )
        self.assertEqual(completed["state"], "CREDIT_COMPENSATED")
        self.assertEqual(CustomerCredit(self.shop).balance(self.owner, "COMPENSATION_CREDIT"), 21000)

    def test_insufficient_supplier_balance_stops_checkout(self):
        self.checkout.balance.record_manual(100000, "VND", 9001, "mock low balance")
        with self.assertRaisesRegex(ValueError, "Số dư nhà cung cấp"):
            self.checkout.quote(self.owner, 1, 1)

    def test_supplier_timeout_and_successful_purchase_db_write_failure_never_retry(self):
        order = self.paid_order()
        unknown = Mock(side_effect=PurchaseNeedsReview("mock network timeout"))
        self.assertEqual(self.flow.process_one(unknown, balance_book=self.checkout.balance), "NEEDS_REVIEW")
        self.assertIsNone(self.flow.process_one(Mock(side_effect=AssertionError("must not retry"))))
        unknown.assert_called_once()

    def test_supplier_purchase_db_failure_leaves_non_replayable_purchasing_claim(self):
        order = self.paid_order()
        with closing(self.shop.connect()) as db, db:
            db.execute("""CREATE TRIGGER fail_charge_write BEFORE INSERT ON supplier_purchase_charges
                         BEGIN SELECT RAISE(ABORT,'simulated database failure'); END""")
        buy = Mock(return_value=PurchaseResult(
            "supplier-mock-db-failure", "COMPLETED", (("fixture-user", "fixture-secret"),),
            159000, "VND", 4841000,
        ))
        with self.assertRaisesRegex(Exception, "simulated database failure"):
            self.flow.process_one(buy, balance_book=self.checkout.balance)
        buy.assert_called_once()
        with closing(self.shop.connect()) as db, db:
            db.execute("UPDATE supplier_jobs SET purchasing_at='2000-01-01 00:00:00' WHERE order_id=?", (order,))
        self.assertIsNone(self.flow.process_one(Mock(side_effect=AssertionError("must not repurchase"))))
        with closing(self.shop.connect()) as db:
            state = db.execute("SELECT state FROM supplier_jobs WHERE order_id=?", (order,)).fetchone()[0]
            charge_count = db.execute("SELECT COUNT(*) FROM supplier_purchase_charges WHERE order_id=?", (order,)).fetchone()[0]
        self.assertEqual(state, "NEEDS_REVIEW")
        self.assertEqual(charge_count, 0)

    def test_telegram_delivery_failure_requires_review_instead_of_automatic_resend(self):
        order = self.paid_order()
        self.flow.process_one(Mock(return_value=PurchaseResult(
            "supplier-mock-delivery-fail", "COMPLETED", (("fixture-user", "fixture-secret"),),
            159000, "VND", 4841000,
        )), balance_book=self.checkout.balance)
        send = Mock(side_effect=TimeoutError("mock telegram timeout"))
        self.assertFalse(self.stars.deliver_one(send))
        self.assertFalse(self.stars.deliver_one(Mock(side_effect=AssertionError("must not resend"))))
        self.assertEqual(self.stars.history(self.owner)[0]["state"], "NEEDS_REVIEW")


if __name__ == "__main__":
    unittest.main()
