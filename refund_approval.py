"""Durable owner/admin approval workflow for ordinary customer refund requests.

This module records decisions only. It deliberately does not call Telegram's
payment API; an integration may invoke the existing ``Refunds.request`` only
after a request reaches ``APPROVED``.
"""
from contextlib import closing

from schema import migrate


class RefundApprovals:
    STATES = {
        "REQUESTED", "UNDER_REVIEW", "APPROVED", "REJECTED",
        "REFUND_PROCESSING", "REFUNDED", "CREDIT_COMPENSATED",
        "REPLACEMENT_PENDING", "REPLACED", "NEEDS_RECONCILIATION", "FAILED",
    }
    TRANSITIONS = {
        "REQUESTED": {"UNDER_REVIEW", "APPROVED", "REJECTED", "NEEDS_RECONCILIATION"},
        "UNDER_REVIEW": {"APPROVED", "REJECTED", "NEEDS_RECONCILIATION"},
        "APPROVED": {"REFUND_PROCESSING", "CREDIT_COMPENSATED", "REPLACEMENT_PENDING",
                      "NEEDS_RECONCILIATION", "FAILED"},
        "REFUND_PROCESSING": {"REFUNDED", "NEEDS_RECONCILIATION", "FAILED"},
        "REPLACEMENT_PENDING": {"REPLACED", "NEEDS_RECONCILIATION", "FAILED"},
        "NEEDS_RECONCILIATION": {"UNDER_REVIEW", "REFUND_PROCESSING", "REFUNDED",
                                 "CREDIT_COMPENSATED", "REPLACEMENT_PENDING", "REPLACED",
                                 "REJECTED", "FAILED"},
    }

    def __init__(self, shop):
        self.shop = shop
        migrate(shop.path, "refund_approvals", ((
            """CREATE TABLE refund_approval_requests (
                id INTEGER PRIMARY KEY,
                order_id TEXT NOT NULL UNIQUE REFERENCES orders(id) ON DELETE RESTRICT,
                owner INTEGER NOT NULL,
                reason TEXT NOT NULL CHECK(length(reason) BETWEEN 1 AND 1000),
                state TEXT NOT NULL CHECK(state IN
                    ('REQUESTED','UNDER_REVIEW','APPROVED','REJECTED','REFUND_PROCESSING',
                     'REFUNDED','CREDIT_COMPENSATED','REPLACEMENT_PENDING','REPLACED',
                     'NEEDS_RECONCILIATION','FAILED')),
                idempotency_key TEXT NOT NULL UNIQUE
                    CHECK(length(idempotency_key) BETWEEN 1 AND 200),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            "CREATE INDEX refund_approval_owner_idx ON refund_approval_requests(owner,id)",
            "CREATE INDEX refund_approval_state_idx ON refund_approval_requests(state,id)",
            """CREATE TABLE refund_approval_events (
                id INTEGER PRIMARY KEY,
                request_id INTEGER NOT NULL REFERENCES refund_approval_requests(id) ON DELETE RESTRICT,
                from_state TEXT,
                to_state TEXT NOT NULL CHECK(to_state IN
                    ('REQUESTED','UNDER_REVIEW','APPROVED','REJECTED','REFUND_PROCESSING',
                     'REFUNDED','CREDIT_COMPENSATED','REPLACEMENT_PENDING','REPLACED',
                     'NEEDS_RECONCILIATION','FAILED')),
                actor_id INTEGER NOT NULL,
                actor_is_admin INTEGER NOT NULL CHECK(actor_is_admin IN (0,1)),
                idempotency_key TEXT NOT NULL UNIQUE
                    CHECK(length(idempotency_key) BETWEEN 1 AND 200),
                note TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            "CREATE INDEX refund_approval_events_request_idx ON refund_approval_events(request_id,id)",
            """CREATE TRIGGER refund_approval_events_no_update BEFORE UPDATE ON refund_approval_events
               BEGIN SELECT RAISE(ABORT,'refund approval events are append-only'); END""",
            """CREATE TRIGGER refund_approval_events_no_delete BEFORE DELETE ON refund_approval_events
               BEGIN SELECT RAISE(ABORT,'refund approval events are append-only'); END""",
        ),))

    @staticmethod
    def _text(value, label, limit):
        if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
            raise ValueError(f"Invalid {label}.")
        if any(ord(char) < 32 for char in value):
            raise ValueError(f"Invalid {label}.")
        return value.strip()

    @classmethod
    def _key(cls, value):
        return cls._text(value, "idempotency key", 200)

    @staticmethod
    def _actor(actor_id):
        # 0 is reserved for an authenticated Web Admin action; Telegram admins
        # always use their positive Telegram user ID.
        if type(actor_id) is not int or not 0 <= actor_id < 2**63:
            raise ValueError("Invalid refund workflow actor.")

    @staticmethod
    def _dict(row):
        return dict(row) if row else None

    def request(self, owner, order_id, reason, *, idempotency_key, actor_id=None,
                actor_is_admin=False):
        """Open one support/refund request after verifying order ownership."""
        if type(owner) is not int or not 0 < owner < 2**63:
            raise ValueError("Invalid customer ID.")
        if not isinstance(order_id, str) or not order_id.strip() or len(order_id) > 100:
            raise ValueError("Invalid order reference.")
        order_id = order_id.strip()
        reason = self._text(reason, "request reason", 1000)
        key = self._key(idempotency_key)
        if type(actor_is_admin) is not bool:
            raise ValueError("Explicit admin authorization is required.")
        if actor_is_admin:
            self._actor(actor_id)
            request_actor = actor_id
        else:
            if actor_id is not None:
                raise ValueError("Customer refund requests do not accept an admin actor.")
            request_actor = owner
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute(
                "SELECT * FROM refund_approval_requests WHERE idempotency_key=?", (key,),
            ).fetchone()
            if old:
                if (old["owner"], old["order_id"], old["reason"]) != (owner, order_id, reason):
                    raise ValueError("Refund request key was reused with different facts.")
                return self._dict(old)
            existing = db.execute(
                "SELECT * FROM refund_approval_requests WHERE order_id=?", (order_id,),
            ).fetchone()
            if existing:
                if existing["owner"] != owner:
                    raise ValueError("Order belongs to another customer.")
                raise ValueError("A refund review request already exists for this order.")
            order = db.execute("SELECT owner FROM orders WHERE id=?", (order_id,)).fetchone()
            if order is None or order["owner"] != owner:
                raise ValueError("Order not found for this customer.")
            cursor = db.execute(
                "INSERT INTO refund_approval_requests(order_id,owner,reason,state,idempotency_key) "
                "VALUES (?,?,?,'REQUESTED',?)", (order_id, owner, reason, key),
            )
            request_id = cursor.lastrowid
            db.execute(
                "INSERT INTO refund_approval_events(request_id,from_state,to_state,actor_id,"
                "actor_is_admin,idempotency_key,note) VALUES (?,NULL,'REQUESTED',?,?,?,?)",
                (request_id, request_actor, int(actor_is_admin), f"refund-request-created:{request_id}", reason),
            )
            return self._dict(db.execute(
                "SELECT * FROM refund_approval_requests WHERE id=?", (request_id,),
            ).fetchone())

    def get(self, request_id):
        with closing(self.shop.connect()) as db:
            return self._dict(db.execute(
                "SELECT * FROM refund_approval_requests WHERE id=?", (request_id,),
            ).fetchone())

    def for_order(self, order_id):
        with closing(self.shop.connect()) as db:
            return self._dict(db.execute(
                "SELECT * FROM refund_approval_requests WHERE order_id=?", (order_id,),
            ).fetchone())

    def list(self, *, state=None, owner=None, limit=100):
        if state is not None and state not in self.STATES:
            raise ValueError("Invalid refund request state.")
        if type(limit) is not int or not 1 <= limit <= 500:
            raise ValueError("Invalid refund request limit.")
        clauses, values = [], []
        if state is not None:
            clauses.append("state=?")
            values.append(state)
        if owner is not None:
            if type(owner) is not int or owner <= 0:
                raise ValueError("Invalid customer ID.")
            clauses.append("owner=?")
            values.append(owner)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        with closing(self.shop.connect()) as db:
            return [dict(row) for row in db.execute(
                "SELECT * FROM refund_approval_requests" + where + " ORDER BY id DESC LIMIT ?",
                (*values, limit),
            )]

    def transition(self, request_id, to_state, *, actor_id, actor_is_admin,
                   idempotency_key, note="", system_reconciliation=False):
        """Record an authorized, idempotent transition; performs no payment side effect."""
        self._actor(actor_id)
        if not isinstance(to_state, str) or to_state not in self.STATES:
            raise ValueError("Invalid refund request state.")
        if type(actor_is_admin) is not bool:
            raise ValueError("Explicit admin authorization is required.")
        key = self._key(idempotency_key)
        if system_reconciliation and (actor_id != 0 or actor_is_admin
                                      or to_state != "REFUNDED"
                                      or not key.startswith("stars-refund-reconcile:")):
            raise PermissionError("Invalid system refund reconciliation proof.")
        note = note.strip() if isinstance(note, str) else None
        if note is None or len(note) > 1000 or any(ord(char) < 32 for char in note):
            raise ValueError("Invalid admin note.")
        if not actor_is_admin and not (system_reconciliation and actor_id == 0 and to_state == "REFUNDED"):
            raise PermissionError("Only an authorized admin may decide a refund request.")
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            prior = db.execute(
                "SELECT request_id,to_state,actor_id,note FROM refund_approval_events "
                "WHERE idempotency_key=?", (key,),
            ).fetchone()
            if prior:
                facts = (prior["request_id"], prior["to_state"], prior["actor_id"], prior["note"])
                if facts != (request_id, to_state, actor_id, note):
                    raise ValueError("Transition key was reused with different facts.")
                return self._dict(db.execute(
                    "SELECT * FROM refund_approval_requests WHERE id=?", (request_id,),
                ).fetchone())
            row = db.execute(
                "SELECT * FROM refund_approval_requests WHERE id=?", (request_id,),
            ).fetchone()
            if row is None:
                raise ValueError("Refund request not found.")
            if system_reconciliation:
                charge_id = key.removeprefix("stars-refund-reconcile:")
                verified = db.execute(
                    "SELECT 1 FROM orders o JOIN stars_invoices i ON i.order_id=o.id "
                    "JOIN stars_refunds s ON s.order_id=o.id "
                    "WHERE o.id=? AND o.owner=? AND i.charge_id=? AND s.state='REFUNDED'",
                    (row["order_id"], row["owner"], charge_id),
                ).fetchone()
                if verified is None:
                    raise PermissionError("Telegram refund event is not reconciled in the Stars ledger.")
            previous = row["state"]
            if previous == to_state:
                return self._dict(row)
            if not (system_reconciliation and actor_id == 0 and to_state == "REFUNDED") and \
                    to_state not in self.TRANSITIONS.get(previous, set()):
                raise ValueError(f"Invalid refund request transition: {previous} -> {to_state}.")
            db.execute(
                "UPDATE refund_approval_requests SET state=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (to_state, request_id),
            )
            db.execute(
                "INSERT INTO refund_approval_events(request_id,from_state,to_state,actor_id,"
                "actor_is_admin,idempotency_key,note) VALUES (?,?,?,?,?,?,?)",
                (request_id, previous, to_state, actor_id, int(actor_is_admin), key, note),
            )
            return self._dict(db.execute(
                "SELECT * FROM refund_approval_requests WHERE id=?", (request_id,),
            ).fetchone())

    def reconcile_stars_event(self, owner, charge_id):
        """Reflect only a charge-matched, persisted Telegram refunded_payment fact."""
        if type(owner) is not int or owner <= 0 or not isinstance(charge_id, str) or not charge_id:
            raise ValueError("Invalid Telegram Stars reconciliation reference.")
        with closing(self.shop.connect()) as db:
            row = db.execute(
                "SELECT r.id,r.state FROM refund_approval_requests r "
                "JOIN orders o ON o.id=r.order_id JOIN stars_invoices i ON i.order_id=o.id "
                "JOIN stars_refunds s ON s.order_id=o.id "
                "WHERE r.owner=? AND o.owner=? AND i.charge_id=? AND s.state='REFUNDED'",
                (owner, owner, charge_id),
            ).fetchone()
        if row is None:
            return None
        if row["state"] == "REFUNDED":
            return self.get(row["id"])
        return self.transition(
            row["id"], "REFUNDED", actor_id=0, actor_is_admin=False,
            system_reconciliation=True, idempotency_key="stars-refund-reconcile:" + charge_id,
            note="Verified Telegram refunded_payment event",
        )

    def history(self, request_id):
        with closing(self.shop.connect()) as db:
            return [dict(row) for row in db.execute(
                "SELECT * FROM refund_approval_events WHERE request_id=? ORDER BY id",
                (request_id,),
            )]
