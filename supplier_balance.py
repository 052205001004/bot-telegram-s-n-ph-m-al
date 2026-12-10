"""Owner-entered and buyer-key balance observations for checkout safety."""
from contextlib import closing
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from time import time

from schema import migrate


@dataclass(frozen=True)
class BalanceAssessment:
    status: str
    amount: Decimal | None
    currency: str | None
    age_seconds: int | None
    source: str | None
    low: bool | None


class SupplierBalanceBook:
    CURRENCIES = {"VND", "USD"}

    def __init__(self, shop, clock=time, freshness_seconds=300):
        if type(freshness_seconds) is not int or freshness_seconds <= 0:
            raise ValueError("Balance freshness must be positive.")
        self.shop = shop
        self.clock = clock
        self.freshness_seconds = freshness_seconds
        migrate(shop.path, "supplier_balance", ((
            """CREATE TABLE supplier_balance_observations (
                id INTEGER PRIMARY KEY,
                source TEXT NOT NULL CHECK(source IN ('BUYER_KEY','OWNER_MANUAL','PURCHASE_RESPONSE')),
                amount TEXT NOT NULL,
                currency TEXT NOT NULL CHECK(currency IN ('VND','USD')),
                observed_at REAL NOT NULL,
                actor INTEGER,
                evidence TEXT
            )""",
            """CREATE TABLE supplier_balance_threshold (
                singleton INTEGER PRIMARY KEY CHECK(singleton=1),
                amount TEXT NOT NULL,
                currency TEXT NOT NULL CHECK(currency IN ('VND','USD')),
                actor INTEGER NOT NULL,
                changed_at REAL NOT NULL
            )""",
            """CREATE TRIGGER supplier_balance_observations_no_update
               BEFORE UPDATE ON supplier_balance_observations
               BEGIN SELECT RAISE(ABORT,'supplier balance observations are append-only'); END""",
            """CREATE TRIGGER supplier_balance_observations_no_delete
               BEFORE DELETE ON supplier_balance_observations
               BEGIN SELECT RAISE(ABORT,'supplier balance observations are append-only'); END""",
        ),))

    @staticmethod
    def _amount(amount):
        if type(amount) not in (int, Decimal):
            raise ValueError("Balance amount must be an integer or Decimal.")
        try:
            value = Decimal(amount)
        except (InvalidOperation, TypeError, ValueError):
            raise ValueError("Invalid balance amount.") from None
        if not value.is_finite() or value < 0:
            raise ValueError("Balance amount must be finite and nonnegative.")
        return value

    @classmethod
    def _validate_currency(cls, currency):
        if currency not in cls.CURRENCIES:
            raise ValueError("Unsupported supplier balance currency.")

    def set_threshold(self, amount, currency, actor):
        value = self._amount(amount)
        self._validate_currency(currency)
        if type(actor) is not int:
            raise ValueError("An owner id is required to set the low-balance threshold.")
        with closing(self.shop.connect()) as db, db:
            db.execute("""INSERT INTO supplier_balance_threshold VALUES (1,?,?,?,?)
                ON CONFLICT(singleton) DO UPDATE SET amount=excluded.amount,
                    currency=excluded.currency,actor=excluded.actor,changed_at=excluded.changed_at""",
                       (str(value), currency, actor, self.clock()))

    def record_manual(self, amount, currency, actor, evidence):
        value = self._amount(amount)
        self._validate_currency(currency)
        if (type(actor) is not int or not isinstance(evidence, str)
                or not 1 <= len(evidence.strip()) <= 500):
            raise ValueError("Manual balance observations require owner and evidence.")
        with closing(self.shop.connect()) as db, db:
            db.execute("INSERT INTO supplier_balance_observations"
                       "(source,amount,currency,observed_at,actor,evidence) VALUES ('OWNER_MANUAL',?,?,?,?,?)",
                       (str(value), currency, self.clock(), actor, evidence.strip()))

    def record_buyer_key(self, balance):
        value = self._amount(balance.amount)
        self._validate_currency(balance.currency)
        observed_at = balance.updated_at.timestamp() if balance.updated_at else self.clock()
        with closing(self.shop.connect()) as db, db:
            db.execute("INSERT INTO supplier_balance_observations"
                       "(source,amount,currency,observed_at) VALUES ('BUYER_KEY',?,?,?)",
                       (str(value), balance.currency, observed_at))

    def record_purchase_response(self, amount, currency, db):
        value = self._amount(amount)
        self._validate_currency(currency)
        db.execute("INSERT INTO supplier_balance_observations"
                   "(source,amount,currency,observed_at) VALUES ('PURCHASE_RESPONSE',?,?,?)",
                   (str(value), currency, self.clock()))

    def assess(self, required=0, currency="VND"):
        needed = self._amount(required)
        self._validate_currency(currency)
        with closing(self.shop.connect()) as db:
            row = db.execute("""SELECT source,amount,currency,observed_at
                FROM supplier_balance_observations ORDER BY id DESC LIMIT 1""").fetchone()
            threshold = db.execute("SELECT amount,currency FROM supplier_balance_threshold "
                                   "WHERE singleton=1").fetchone()
        if row is None:
            return BalanceAssessment("UNKNOWN", None, None, None, None, None)
        age = max(0, int(self.clock() - row["observed_at"]))
        amount = Decimal(row["amount"])
        if age > self.freshness_seconds or row["currency"] != currency:
            return BalanceAssessment("UNKNOWN", amount, row["currency"], age, row["source"], None)
        insufficient = amount < needed
        low = None
        if threshold and threshold["currency"] == row["currency"]:
            low = amount <= Decimal(threshold["amount"])
        return BalanceAssessment("INSUFFICIENT" if insufficient else "SUFFICIENT",
                                 amount, row["currency"], age, row["source"], low)

    def can_purchase(self, order_id, sku, quantity):
        if (not isinstance(sku, str) or not sku.strip() or type(quantity) is not int
                or quantity < 1 or not isinstance(order_id, str) or not order_id):
            raise ValueError("Invalid supplier purchase gate request.")
        with closing(self.shop.connect()) as db:
            row = db.execute("""SELECT q.cost FROM supplier_quotes q
                JOIN supplier_jobs j ON j.order_id=q.order_id
                WHERE j.order_id=? AND j.sku=?""", (order_id, sku)).fetchone()
        if row is None:
            return False
        return self.assess(row["cost"] * quantity, "VND").status == "SUFFICIENT"

