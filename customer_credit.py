"""Auditable internal customer credit ledger, isolated from payment rails."""
from contextlib import closing
from uuid import uuid4

from schema import migrate


class CustomerCredit:
    """Track owner-controlled non-cash credit buckets as immutable ledger events.

    This module deliberately has no payment, checkout, or Stars integration.
    """

    TYPES = {"STORE_CREDIT", "PROMOTIONAL_CREDIT", "COMPENSATION_CREDIT", "RESELLER_BALANCE"}
    OPERATIONS = {"ADD", "SUBTRACT", "SET"}

    def __init__(self, shop):
        self.shop = shop
        migrate(shop.path, "customer_credit", ((
            """CREATE TABLE customer_credit_balances (
                customer_id INTEGER NOT NULL CHECK(customer_id > 0),
                credit_type TEXT NOT NULL CHECK(credit_type IN
                    ('STORE_CREDIT','PROMOTIONAL_CREDIT','COMPENSATION_CREDIT','RESELLER_BALANCE')),
                balance INTEGER NOT NULL CHECK(balance >= 0),
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY(customer_id, credit_type)
            )""",
            """CREATE TABLE customer_credit_transactions (
                id TEXT PRIMARY KEY,
                customer_id INTEGER NOT NULL CHECK(customer_id > 0),
                credit_type TEXT NOT NULL CHECK(credit_type IN
                    ('STORE_CREDIT','PROMOTIONAL_CREDIT','COMPENSATION_CREDIT','RESELLER_BALANCE')),
                operation TEXT NOT NULL CHECK(operation IN ('ADD','SUBTRACT','SET')),
                amount INTEGER NOT NULL CHECK(amount != 0),
                requested_amount INTEGER NOT NULL CHECK(requested_amount > 0),
                balance_before INTEGER NOT NULL CHECK(balance_before >= 0),
                balance_after INTEGER NOT NULL CHECK(balance_after >= 0),
                order_id TEXT REFERENCES orders(id),
                reason TEXT NOT NULL CHECK(length(reason) BETWEEN 1 AND 500),
                actor INTEGER NOT NULL CHECK(actor >= 0),
                idempotency_key TEXT NOT NULL UNIQUE CHECK(length(idempotency_key) BETWEEN 1 AND 200),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                CHECK(balance_after = balance_before + amount)
            )""",
            "CREATE INDEX customer_credit_customer_idx ON customer_credit_transactions(customer_id, id)",
            "CREATE INDEX customer_credit_order_idx ON customer_credit_transactions(order_id, id)",
            "CREATE INDEX customer_credit_type_idx ON customer_credit_transactions(credit_type, id)",
        ), (
            """CREATE TRIGGER customer_credit_transactions_no_update
               BEFORE UPDATE ON customer_credit_transactions
               BEGIN SELECT RAISE(ABORT,'customer credit transactions are append-only'); END""",
            """CREATE TRIGGER customer_credit_transactions_no_delete
               BEFORE DELETE ON customer_credit_transactions
               BEGIN SELECT RAISE(ABORT,'customer credit transactions are append-only'); END""",
        )))

    @staticmethod
    def _validate(customer_id, credit_type, operation, amount, actor, reason, idempotency_key,
                  order_id):
        if type(customer_id) is not int or not 0 < customer_id < 2**63:
            raise ValueError("Invalid customer Telegram ID.")
        if credit_type not in CustomerCredit.TYPES:
            raise ValueError("Unsupported customer credit type.")
        if operation not in CustomerCredit.OPERATIONS:
            raise ValueError("Unsupported customer credit operation.")
        if type(amount) is not int or not 0 < amount < 2**63:
            raise ValueError("Credit amount must be a positive integer.")
        # 0 is reserved for an authenticated Web Admin action; Telegram admins
        # always use their positive Telegram user ID.
        if type(actor) is not int or not 0 <= actor < 2**63:
            raise ValueError("An admin actor is required.")
        if not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 500 or any(ord(c) < 32 for c in reason):
            raise ValueError("A bounded credit reason is required.")
        if (not isinstance(idempotency_key, str) or not 1 <= len(idempotency_key.strip()) <= 200
                or any(ord(c) < 32 for c in idempotency_key)):
            raise ValueError("Invalid credit idempotency key.")
        if order_id is not None and (not isinstance(order_id, str) or not 1 <= len(order_id.strip()) <= 200):
            raise ValueError("Invalid credit order reference.")

    def adjust(self, *, customer_id, credit_type, operation, amount, actor, reason,
               idempotency_key, order_id=None):
        """Apply ADD/SUBTRACT or set the bucket to amount; retries return same event."""
        self._validate(customer_id, credit_type, operation, amount, actor, reason,
                       idempotency_key, order_id)
        reason = reason.strip()
        key = idempotency_key.strip()
        if order_id:
            order_id = order_id.strip()
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            prior = db.execute(
                "SELECT * FROM customer_credit_transactions WHERE idempotency_key=?", (key,)
            ).fetchone()
            request_facts = (customer_id, credit_type, operation, amount, order_id, reason, actor)
            if prior:
                prior_facts = (prior["customer_id"], prior["credit_type"], prior["operation"],
                               prior["requested_amount"], prior["order_id"], prior["reason"],
                               prior["actor"])
                if prior_facts != request_facts:
                    raise ValueError("Credit idempotency key was already used with different facts.")
                return dict(prior)
            if order_id:
                order = db.execute("SELECT owner FROM orders WHERE id=?", (order_id,)).fetchone()
                if order is None or order["owner"] != customer_id:
                    raise ValueError("Credit order reference does not belong to customer.")
            row = db.execute(
                "SELECT balance FROM customer_credit_balances WHERE customer_id=? AND credit_type=?",
                (customer_id, credit_type),
            ).fetchone()
            before = row["balance"] if row else 0
            if operation == "ADD":
                after = before + amount
                delta = amount
            elif operation == "SUBTRACT":
                after = before - amount
                delta = -amount
            else:
                after = amount
                delta = after - before
                if delta == 0:
                    raise ValueError("Credit set amount is already the current balance.")
            if after < 0:
                raise ValueError("Customer credit balance cannot be negative.")
            if after >= 2**63:
                raise ValueError("Customer credit balance exceeds the supported range.")
            db.execute(
                """INSERT INTO customer_credit_balances(customer_id,credit_type,balance)
                   VALUES (?,?,?) ON CONFLICT(customer_id,credit_type) DO UPDATE SET
                   balance=excluded.balance,updated_at=CURRENT_TIMESTAMP""",
                (customer_id, credit_type, after),
            )
            transaction_id = uuid4().hex
            db.execute(
                """INSERT INTO customer_credit_transactions
                   (id,customer_id,credit_type,operation,amount,requested_amount,balance_before,
                    balance_after,order_id,reason,actor,idempotency_key)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (transaction_id, customer_id, credit_type, operation, delta, amount, before,
                 after, order_id, reason, actor, key),
            )
            return dict(db.execute(
                "SELECT * FROM customer_credit_transactions WHERE id=?", (transaction_id,)
            ).fetchone())

    def balance(self, customer_id, credit_type):
        if type(customer_id) is not int or customer_id <= 0:
            raise ValueError("Invalid customer Telegram ID.")
        if credit_type not in self.TYPES:
            raise ValueError("Unsupported customer credit type.")
        with closing(self.shop.connect()) as db:
            row = db.execute(
                "SELECT balance FROM customer_credit_balances WHERE customer_id=? AND credit_type=?",
                (customer_id, credit_type),
            ).fetchone()
            return row["balance"] if row else 0

    def balances(self, customer_id):
        if type(customer_id) is not int or customer_id <= 0:
            raise ValueError("Invalid customer Telegram ID.")
        with closing(self.shop.connect()) as db:
            result = {key: 0 for key in sorted(self.TYPES)}
            result.update({row["credit_type"]: row["balance"] for row in db.execute(
                "SELECT credit_type,balance FROM customer_credit_balances WHERE customer_id=?",
                (customer_id,),
            )})
            return result

    def history(self, *, customer_id=None, order_id=None, credit_type=None, operation=None,
                since=None, until=None, limit=100):
        """Return matching immutable credit audit rows, newest first."""
        if customer_id is not None and (type(customer_id) is not int or customer_id <= 0):
            raise ValueError("Invalid customer Telegram ID.")
        if order_id is not None and (not isinstance(order_id, str) or not order_id.strip()):
            raise ValueError("Invalid credit order reference.")
        if credit_type is not None and credit_type not in self.TYPES:
            raise ValueError("Unsupported customer credit type.")
        if operation is not None and operation not in self.OPERATIONS:
            raise ValueError("Unsupported customer credit operation.")
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError("Credit history limit must be between 1 and 1000.")
        clauses, params = [], []
        for column, value in (("customer_id", customer_id), ("order_id", order_id),
                              ("credit_type", credit_type), ("operation", operation)):
            if value is not None:
                clauses.append(f"{column}=?")
                params.append(value.strip() if column == "order_id" else value)
        if since is not None:
            clauses.append("created_at>=?")
            params.append(since)
        if until is not None:
            clauses.append("created_at<=?")
            params.append(until)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        with closing(self.shop.connect()) as db:
            return [dict(row) for row in db.execute(
                "SELECT * FROM customer_credit_transactions" + where + " ORDER BY created_at DESC,id DESC LIMIT ?",
                (*params, limit),
            ).fetchall()]

    def search_for_order(self, order_id):
        """Resolve the order owner and return that customer's isolated balances."""
        if not isinstance(order_id, str) or not order_id.strip():
            raise ValueError("Invalid credit order reference.")
        with closing(self.shop.connect()) as db:
            row = db.execute("SELECT owner FROM orders WHERE id=?", (order_id.strip(),)).fetchone()
        if row is None:
            return None
        return {"customer_id": row["owner"], "balances": self.balances(row["owner"]),
                "history": self.history(order_id=order_id.strip())}

