import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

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

    def test_manual_fee_and_warranty_costs_are_separate_evidence_bound_expenses(self):
        for event_type in ("PAYMENT_FEE", "WARRANTY_EXPENSE", "OPERATING_EXPENSE"):
            with self.subTest(event_type=event_type):
                with self.assertRaisesRegex(ValueError, "actor and evidence"):
                    self.ledger.record(idempotency_key=event_type + ":missing", event_type=event_type,
                                       amount=-25, currency="VND", source="admin", order_id=self.order)
                self.ledger.record(idempotency_key=event_type + ":ok", event_type=event_type,
                                   amount=-25, currency="VND", source="admin", order_id=self.order,
                                   actor=0, evidence="verified fixture")
        self.assertEqual(self.ledger.totals("VND"), {
            "OPERATING_EXPENSE": -25, "PAYMENT_FEE": -25, "WARRANTY_EXPENSE": -25,
        })

    def test_shop_level_operating_expense_can_be_recorded_without_allocating_to_an_order(self):
        event = dict(idempotency_key="shop-rent-dec-2026", event_type="OPERATING_EXPENSE",
                     amount=-250000, currency="VND", source="ADMIN_WEB", actor=0,
                     evidence="Verified rent invoice fixture")
        first = self.ledger.record(**event)
        self.assertEqual(self.ledger.record(**event), first)
        with closing(self.shop.connect()) as db:
            row = db.execute("SELECT order_id,event_type,amount,evidence FROM financial_events WHERE id=?", (first,)).fetchone()
        self.assertEqual(tuple(row), (None, "OPERATING_EXPENSE", -250000, "Verified rent invoice fixture"))
        self.assertEqual(self.ledger.totals("VND"), {"OPERATING_EXPENSE": -250000})
        with self.assertRaisesRegex(ValueError, "Order reference"):
            self.ledger.record(idempotency_key="shop-fee-not-allowed", event_type="PAYMENT_FEE",
                               amount=-25, currency="VND", source="ADMIN_WEB", actor=0,
                               evidence="A fee still belongs to a specific order")

    def test_v2_migration_preserves_rows_and_enables_typed_expenses(self):
        path = Path(self.temp.name) / "v2.sqlite"
        with closing(sqlite3.connect(path)) as db, db:
            db.executescript("""
                PRAGMA foreign_keys=ON;
                CREATE TABLE orders(id TEXT PRIMARY KEY);
                INSERT INTO orders VALUES ('legacy-order');
                CREATE TABLE schema_versions(component TEXT PRIMARY KEY, version INTEGER NOT NULL);
                INSERT INTO schema_versions VALUES ('financial_ledger', 2);
                CREATE TABLE financial_events (
                    id INTEGER PRIMARY KEY,
                    idempotency_key TEXT NOT NULL UNIQUE CHECK(length(idempotency_key) BETWEEN 1 AND 200),
                    order_id TEXT REFERENCES orders(id),
                    event_type TEXT NOT NULL CHECK(event_type IN
                        ('SALE','REFUND','SUPPLIER_EXPENSE','BALANCE_ADJUSTMENT')),
                    amount INTEGER NOT NULL CHECK(amount != 0),
                    currency TEXT NOT NULL CHECK(currency IN ('VND','XTR','USD')),
                    source TEXT NOT NULL CHECK(length(source) BETWEEN 1 AND 80),
                    reference TEXT, actor INTEGER, evidence TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE INDEX financial_events_order_idx ON financial_events(order_id,id);
                CREATE INDEX financial_events_currency_idx ON financial_events(currency,id);
                CREATE TRIGGER financial_events_no_update BEFORE UPDATE ON financial_events
                    BEGIN SELECT RAISE(ABORT,'financial events are append-only'); END;
                CREATE TRIGGER financial_events_no_delete BEFORE DELETE ON financial_events
                    BEGIN SELECT RAISE(ABORT,'financial events are append-only'); END;
                INSERT INTO financial_events(id,idempotency_key,order_id,event_type,amount,currency,source)
                    VALUES (7,'legacy-sale','legacy-order','SALE',500,'VND','fixture');
            """)
        def connect():
            db = sqlite3.connect(path)
            db.row_factory = sqlite3.Row
            return db
        ledger = FinancialLedger(SimpleNamespace(path=path, connect=connect))
        with closing(sqlite3.connect(path)) as db, db:
            row = db.execute("SELECT id,idempotency_key,order_id,event_type,amount FROM financial_events").fetchone()
            self.assertEqual(row, (7, "legacy-sale", "legacy-order", "SALE", 500))
            db.execute("INSERT INTO financial_events(idempotency_key,order_id,event_type,amount,currency,source,actor,evidence) "
                       "VALUES ('new-fee','legacy-order','PAYMENT_FEE',-20,'VND','admin',0,'fixture')")
            self.assertEqual(db.execute("SELECT version FROM schema_versions WHERE component='financial_ledger'").fetchone()[0], 4)
            db.execute("INSERT INTO financial_events(idempotency_key,order_id,event_type,amount,currency,source,actor,evidence) "
                       "VALUES ('new-operating','legacy-order','OPERATING_EXPENSE',-30,'VND','admin',0,'fixture')")
        self.assertEqual(ledger.totals("VND"), {
            "OPERATING_EXPENSE": -30, "PAYMENT_FEE": -20, "SALE": 500,
        })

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
