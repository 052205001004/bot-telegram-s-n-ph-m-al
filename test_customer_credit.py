import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

from customer_credit import CustomerCredit
from shop import Shop


class CustomerCreditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "shop.sqlite"
        self.shop = Shop(self.path)
        self.shop.seed()
        self.order, _ = self.shop.checkout(17, 1, 1)
        self.credit = CustomerCredit(self.shop)

    def tearDown(self):
        self.temp.cleanup()

    def adjustment(self, **kwargs):
        values = dict(customer_id=17, credit_type="STORE_CREDIT", operation="ADD", amount=100,
                      actor=99, reason="Verified admin grant", idempotency_key="credit-1")
        values.update(kwargs)
        return self.credit.adjust(**values)

    def test_add_subtract_set_and_separate_credit_buckets(self):
        added = self.adjustment()
        self.assertEqual((added["amount"], added["balance_before"], added["balance_after"]),
                         (100, 0, 100))
        sub = self.adjustment(operation="SUBTRACT", amount=20, idempotency_key="credit-2")
        self.assertEqual((sub["amount"], sub["balance_after"]), (-20, 80))
        set_tx = self.adjustment(operation="SET", amount=45, idempotency_key="credit-3")
        self.assertEqual((set_tx["amount"], set_tx["balance_before"], set_tx["balance_after"]),
                         (-35, 80, 45))
        self.adjustment(credit_type="COMPENSATION_CREDIT", amount=12,
                        idempotency_key="credit-4", order_id=self.order)
        self.assertEqual(self.credit.balances(17)["STORE_CREDIT"], 45)
        self.assertEqual(self.credit.balances(17)["COMPENSATION_CREDIT"], 12)
        self.assertEqual(self.credit.balance(17, "PROMOTIONAL_CREDIT"), 0)

    def test_invalid_amount_types_and_negative_result_are_rejected(self):
        for amount in (0, -1, True, 1.5, "100"):
            with self.subTest(amount=amount), self.assertRaises(ValueError):
                self.adjustment(amount=amount)
        with self.assertRaisesRegex(ValueError, "cannot be negative"):
            self.adjustment(operation="SUBTRACT", amount=1, idempotency_key="subtract-empty")

    def test_repeated_key_returns_same_event_and_conflicting_replay_fails(self):
        original = self.adjustment()
        replay = self.adjustment()
        self.assertEqual(original["id"], replay["id"])
        with self.assertRaisesRegex(ValueError, "different facts"):
            self.adjustment(amount=101)

    def test_wrong_order_owner_is_rejected_without_ledger_write(self):
        with self.assertRaisesRegex(ValueError, "does not belong"):
            self.adjustment(customer_id=18, order_id=self.order)
        self.assertEqual(self.credit.history(), [])

    def test_history_filters_and_order_search_are_customer_scoped(self):
        self.adjustment(order_id=self.order)
        self.adjustment(customer_id=18, idempotency_key="other-customer")
        self.assertEqual(len(self.credit.history(customer_id=17)), 1)
        self.assertEqual(self.credit.history(order_id=self.order)[0]["customer_id"], 17)
        found = self.credit.search_for_order(self.order)
        self.assertEqual(found["customer_id"], 17)
        self.assertEqual(found["balances"]["STORE_CREDIT"], 100)
        self.assertIsNone(self.credit.search_for_order("missing"))

    def test_append_only_triggers_and_transaction_audit_fields(self):
        tx = self.adjustment(order_id=self.order)
        for field in ("id", "customer_id", "credit_type", "operation", "amount",
                      "balance_before", "balance_after", "order_id", "reason", "actor",
                      "idempotency_key", "created_at"):
            self.assertTrue(tx[field] is not None)
        with self.assertRaises(sqlite3.IntegrityError):
            with closing(self.shop.connect()) as db, db:
                db.execute("UPDATE customer_credit_transactions SET amount=5 WHERE id=?", (tx["id"],))
        with self.assertRaises(sqlite3.IntegrityError):
            with closing(self.shop.connect()) as db, db:
                db.execute("DELETE FROM customer_credit_transactions WHERE id=?", (tx["id"],))

    def test_concurrent_adds_are_atomic_and_reopen_preserves_balance(self):
        def add(index):
            return self.adjustment(amount=1, idempotency_key=f"parallel-{index}")

        with ThreadPoolExecutor(max_workers=8) as pool:
            events = list(pool.map(add, range(40)))
        self.assertEqual(len({event["id"] for event in events}), 40)
        self.assertEqual(self.credit.balance(17, "STORE_CREDIT"), 40)
        reopened = CustomerCredit(Shop(self.path))
        self.assertEqual(reopened.balance(17, "STORE_CREDIT"), 40)
        self.assertEqual(len(reopened.history(customer_id=17)), 40)


if __name__ == "__main__":
    unittest.main()

