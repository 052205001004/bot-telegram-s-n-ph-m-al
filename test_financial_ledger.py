import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from financial_ledger import FinancialLedger
from shop import Shop


class FinancialLedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.shop = Shop(Path(self.temp.name) / "ledger.sqlite")
        self.shop.seed()
        self.order, _ = self.shop.checkout(17, 1, 1)
        self.ledger = FinancialLedger(self.shop)

    def tearDown(self):
        self.temp.cleanup()

    def test_event_recording_is_idempotent_and_currency_isolated(self):
        sale = dict(idempotency_key="stars:charge-1", event_type="SALE", amount=50,
                    currency="XTR", source="telegram-stars", order_id=self.order,
                    reference="charge-ref")
        first = self.ledger.record(**sale)
        self.assertEqual(self.ledger.record(**sale), first)
        refund = dict(idempotency_key="refund:charge-1", event_type="REFUND", amount=-50,
                      currency="XTR", source="telegram-stars-refund", order_id=self.order)
        self.ledger.record(**refund)
        self.ledger.record(idempotency_key="supplier:order-1", event_type="SUPPLIER_EXPENSE",
                           amount=-1000, currency="VND", source="canboso", order_id=self.order,
                           actor=88, evidence="Supplier invoice fixture")
        self.assertEqual(self.ledger.totals("XTR"), {"REFUND": -50, "SALE": 50})
        self.assertEqual(self.ledger.totals("VND"), {"SUPPLIER_EXPENSE": -1000})

    def test_mock_payment_is_written_atomically_to_ledger_once(self):
        self.shop.pay_mock(17, self.order)
        with closing(self.shop.connect()) as db:
            total = db.execute("SELECT total FROM orders WHERE id=?", (self.order,)).fetchone()[0]
        self.shop.pay_mock(17, self.order)
        self.assertEqual(self.ledger.totals("VND"), {"SALE": total})

    def test_replay_with_different_financial_facts_is_rejected(self):
        self.ledger.record(idempotency_key="payment-1", event_type="SALE", amount=100,
                           currency="VND", source="mock", order_id=self.order)
        with self.assertRaisesRegex(ValueError, "different facts"):
            self.ledger.record(idempotency_key="payment-1", event_type="SALE", amount=200,
                               currency="VND", source="mock", order_id=self.order)

    def test_balance_adjustment_requires_actor_and_evidence(self):
        with self.assertRaisesRegex(ValueError, "actor and evidence"):
            self.ledger.record(idempotency_key="adjust-1", event_type="BALANCE_ADJUSTMENT",
                               amount=1, currency="VND", source="admin")
        with self.assertRaisesRegex(ValueError, "actor and evidence"):
            self.ledger.record(idempotency_key="expense-missing-proof", event_type="SUPPLIER_EXPENSE",
                               amount=-100, currency="VND", source="canboso", order_id=self.order)
        self.ledger.record(idempotency_key="adjust-2", event_type="BALANCE_ADJUSTMENT",
                           amount=-1, currency="VND", source="admin", actor=99,
                           evidence="verified cashbook correction")

    def test_database_triggers_reject_update_and_delete(self):
        self.ledger.record(idempotency_key="sale-immutable", event_type="SALE", amount=1,
                           currency="VND", source="test", order_id=self.order)
        with self.assertRaises(sqlite3.IntegrityError):
            with closing(self.shop.connect()) as db, db:
                db.execute("UPDATE financial_events SET amount=2 WHERE idempotency_key='sale-immutable'")
        with self.assertRaises(sqlite3.IntegrityError):
            with closing(self.shop.connect()) as db, db:
                db.execute("DELETE FROM financial_events WHERE idempotency_key='sale-immutable'")
        self.assertEqual(self.ledger.totals("VND"), {"SALE": 1})


if __name__ == "__main__":
    unittest.main()
