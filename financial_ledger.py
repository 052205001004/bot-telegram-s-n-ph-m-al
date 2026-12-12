"""Append-only financial event history with idempotent recording."""
from contextlib import closing

from schema import migrate


class FinancialLedger:
    EXPENSE_TYPES = {"SUPPLIER_EXPENSE", "PAYMENT_FEE", "WARRANTY_EXPENSE", "OPERATING_EXPENSE"}
    TYPES = {"SALE", "REFUND", *EXPENSE_TYPES, "BALANCE_ADJUSTMENT"}
    CURRENCIES = {"VND", "XTR", "USD"}

    def __init__(self, shop):
        self.shop = shop
        migrate(shop.path, "financial_ledger", ((
            """CREATE TABLE financial_events (
                id INTEGER PRIMARY KEY,
                idempotency_key TEXT NOT NULL UNIQUE CHECK(length(idempotency_key) BETWEEN 1 AND 200),
                order_id TEXT REFERENCES orders(id),
                event_type TEXT NOT NULL CHECK(event_type IN
                    ('SALE','REFUND','SUPPLIER_EXPENSE','BALANCE_ADJUSTMENT')),
                amount INTEGER NOT NULL CHECK(amount != 0),
                currency TEXT NOT NULL CHECK(currency IN ('VND','XTR','USD')),
                source TEXT NOT NULL CHECK(length(source) BETWEEN 1 AND 80),
                reference TEXT,
                actor INTEGER,
                evidence TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            "CREATE INDEX financial_events_order_idx ON financial_events(order_id,id)",
            "CREATE INDEX financial_events_currency_idx ON financial_events(currency,id)",
        ), (
            """CREATE TRIGGER financial_events_no_update BEFORE UPDATE ON financial_events
               BEGIN SELECT RAISE(ABORT,'financial events are append-only'); END""",
            """CREATE TRIGGER financial_events_no_delete BEFORE DELETE ON financial_events
               BEGIN SELECT RAISE(ABORT,'financial events are append-only'); END""",
        ), (
            "DROP TRIGGER IF EXISTS financial_events_no_update",
            "DROP TRIGGER IF EXISTS financial_events_no_delete",
            "ALTER TABLE financial_events RENAME TO financial_events_legacy_v2",
            "DROP INDEX IF EXISTS financial_events_order_idx",
            "DROP INDEX IF EXISTS financial_events_currency_idx",
            """CREATE TABLE financial_events (
                id INTEGER PRIMARY KEY,
                idempotency_key TEXT NOT NULL UNIQUE CHECK(length(idempotency_key) BETWEEN 1 AND 200),
                order_id TEXT REFERENCES orders(id),
                event_type TEXT NOT NULL CHECK(event_type IN
                    ('SALE','REFUND','SUPPLIER_EXPENSE','PAYMENT_FEE','WARRANTY_EXPENSE','BALANCE_ADJUSTMENT')),
                amount INTEGER NOT NULL CHECK(amount != 0),
                currency TEXT NOT NULL CHECK(currency IN ('VND','XTR','USD')),
                source TEXT NOT NULL CHECK(length(source) BETWEEN 1 AND 80),
                reference TEXT,
                actor INTEGER,
                evidence TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            """INSERT INTO financial_events(id,idempotency_key,order_id,event_type,amount,currency,
                source,reference,actor,evidence,created_at)
                SELECT id,idempotency_key,order_id,event_type,amount,currency,source,reference,
                    actor,evidence,created_at FROM financial_events_legacy_v2""",
            "DROP TABLE financial_events_legacy_v2",
            "CREATE INDEX financial_events_order_idx ON financial_events(order_id,id)",
            "CREATE INDEX financial_events_currency_idx ON financial_events(currency,id)",
            """CREATE TRIGGER financial_events_no_update BEFORE UPDATE ON financial_events
               BEGIN SELECT RAISE(ABORT,'financial events are append-only'); END""",
            """CREATE TRIGGER financial_events_no_delete BEFORE DELETE ON financial_events
               BEGIN SELECT RAISE(ABORT,'financial events are append-only'); END""",
        ), (
            "DROP TRIGGER IF EXISTS financial_events_no_update",
            "DROP TRIGGER IF EXISTS financial_events_no_delete",
            "ALTER TABLE financial_events RENAME TO financial_events_legacy_v3",
            "DROP INDEX IF EXISTS financial_events_order_idx",
            "DROP INDEX IF EXISTS financial_events_currency_idx",
            """CREATE TABLE financial_events (
                id INTEGER PRIMARY KEY,
                idempotency_key TEXT NOT NULL UNIQUE CHECK(length(idempotency_key) BETWEEN 1 AND 200),
                order_id TEXT REFERENCES orders(id),
                event_type TEXT NOT NULL CHECK(event_type IN
                    ('SALE','REFUND','SUPPLIER_EXPENSE','PAYMENT_FEE','WARRANTY_EXPENSE','OPERATING_EXPENSE','BALANCE_ADJUSTMENT')),
                amount INTEGER NOT NULL CHECK(amount != 0),
                currency TEXT NOT NULL CHECK(currency IN ('VND','XTR','USD')),
                source TEXT NOT NULL CHECK(length(source) BETWEEN 1 AND 80),
                reference TEXT,
                actor INTEGER,
                evidence TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            """INSERT INTO financial_events(id,idempotency_key,order_id,event_type,amount,currency,
                source,reference,actor,evidence,created_at)
                SELECT id,idempotency_key,order_id,event_type,amount,currency,source,reference,
                    actor,evidence,created_at FROM financial_events_legacy_v3""",
            "DROP TABLE financial_events_legacy_v3",
            "CREATE INDEX financial_events_order_idx ON financial_events(order_id,id)",
            "CREATE INDEX financial_events_currency_idx ON financial_events(currency,id)",
            """CREATE TRIGGER financial_events_no_update BEFORE UPDATE ON financial_events
               BEGIN SELECT RAISE(ABORT,'financial events are append-only'); END""",
            """CREATE TRIGGER financial_events_no_delete BEFORE DELETE ON financial_events
               BEGIN SELECT RAISE(ABORT,'financial events are append-only'); END""",
        )))

    @classmethod
    def _validate(cls, *, idempotency_key, order_id, event_type, amount, currency,
                  source, reference, actor, evidence):
        if (not isinstance(idempotency_key, str) or not 1 <= len(idempotency_key.strip()) <= 200
                or any(ord(c) < 32 for c in idempotency_key)):
            raise ValueError("Invalid financial event idempotency key.")
        if event_type not in cls.TYPES or type(amount) is not int or amount == 0:
            raise ValueError("Invalid financial event type or amount.")
        if ((event_type == "SALE" and amount < 0)
                or (event_type in {"REFUND", *cls.EXPENSE_TYPES} and amount > 0)):
            raise ValueError("Financial event amount has the wrong sign.")
        if currency not in cls.CURRENCIES:
            raise ValueError("Unsupported financial event currency.")
        if event_type not in {"BALANCE_ADJUSTMENT", "OPERATING_EXPENSE"} and not order_id:
            raise ValueError("Order reference is required for this financial event.")
        if not isinstance(source, str) or not 1 <= len(source.strip()) <= 80:
            raise ValueError("A bounded financial event source is required.")
        if reference is not None and (not isinstance(reference, str) or len(reference) > 200):
            raise ValueError("Invalid financial reference.")
        if event_type in {*cls.EXPENSE_TYPES, "BALANCE_ADJUSTMENT"}:
            if type(actor) is not int or not isinstance(evidence, str) or not 1 <= len(evidence.strip()) <= 500:
                raise ValueError("Expenses and balance adjustments require an actor and evidence note.")
        if evidence is not None and (not isinstance(evidence, str) or len(evidence) > 500):
            raise ValueError("Invalid financial evidence note.")

    def record(self, *, idempotency_key, event_type, amount, currency, source,
               order_id=None, reference=None, actor=None, evidence=None):
        self._validate(
            idempotency_key=idempotency_key, order_id=order_id, event_type=event_type,
            amount=amount, currency=currency, source=source, reference=reference,
            actor=actor, evidence=evidence,
        )
        values = (idempotency_key.strip(), order_id, event_type, amount, currency,
                  source.strip(), reference, actor, evidence.strip() if evidence else None)
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            return self.record_in(db, values)

    def record_in(self, db, values):
        """Record a prevalidated event in the caller's transaction."""
        old = db.execute(
            "SELECT id,order_id,event_type,amount,currency,source,reference,actor,evidence "
            "FROM financial_events WHERE idempotency_key=?", (values[0],),
        ).fetchone()
        if old:
            if tuple(old[index] for index in range(1, 9)) != values[1:]:
                raise ValueError("Financial event key was already used with different facts.")
            return old["id"]
        cursor = db.execute(
            "INSERT INTO financial_events(idempotency_key,order_id,event_type,amount,currency,"
            "source,reference,actor,evidence) VALUES (?,?,?,?,?,?,?,?,?)", values,
        )
        return cursor.lastrowid

    @classmethod
    def event_values(cls, *, idempotency_key, event_type, amount, currency, source,
                     order_id=None, reference=None, actor=None, evidence=None):
        cls._validate(idempotency_key=idempotency_key, order_id=order_id, event_type=event_type,
                      amount=amount, currency=currency, source=source, reference=reference,
                      actor=actor, evidence=evidence)
        return (idempotency_key.strip(), order_id, event_type, amount, currency,
                source.strip(), reference, actor, evidence.strip() if evidence else None)

    def events_for_order(self, order_id):
        with closing(self.shop.connect()) as db:
            return db.execute(
                "SELECT id,idempotency_key,order_id,event_type,amount,currency,source,reference,"
                "actor,evidence,created_at FROM financial_events WHERE order_id=? ORDER BY id",
                (order_id,),
            ).fetchall()

    def totals(self, currency):
        if currency not in self.CURRENCIES:
            raise ValueError("Unsupported financial event currency.")
        with closing(self.shop.connect()) as db:
            return {row["event_type"]: row["total"] for row in db.execute(
                "SELECT event_type,SUM(amount) AS total FROM financial_events WHERE currency=? "
                "GROUP BY event_type", (currency,),
            )}
