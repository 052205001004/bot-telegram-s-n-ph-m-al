"""Stars payment ledger and durable fulfillment jobs."""
from contextlib import closing
from secrets import token_bytes, token_urlsafe

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from bot_locale import customer_invoice, tr
from schema import migrate

STALE_DELIVERY_SECONDS = 120


class Stars:
    def __init__(self, shop, delivery_key):
        self.shop = shop
        self.cipher = AESGCM(delivery_key)
        migrate(shop.path, "stars", ((
            """CREATE TABLE stars_invoices (
                payload TEXT PRIMARY KEY,
                order_id TEXT NOT NULL UNIQUE REFERENCES orders(id),
                amount INTEGER NOT NULL CHECK(amount > 0),
                approved_query TEXT,
                charge_id TEXT UNIQUE
            )""",
            """CREATE TABLE stars_jobs (
                order_id TEXT PRIMARY KEY REFERENCES orders(id),
                state TEXT NOT NULL DEFAULT 'QUEUED'
                    CHECK(state IN ('QUEUED','READY','SENDING','SENT','NEEDS_REVIEW')),
                body TEXT
            )""",
        ), ("ALTER TABLE stars_jobs ADD COLUMN encrypted INTEGER NOT NULL DEFAULT 0",), (
            """CREATE TABLE delivery_review_log (
                id INTEGER PRIMARY KEY,
                order_id TEXT NOT NULL REFERENCES stars_jobs(order_id),
                decision TEXT NOT NULL,
                evidence TEXT NOT NULL,
                reviewed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
        ), (
            """CREATE TABLE stars_refunds (
                order_id TEXT PRIMARY KEY REFERENCES stars_invoices(order_id),
                state TEXT NOT NULL CHECK(state IN ('REQUESTING','REFUNDED','NEEDS_REVIEW')),
                reason TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
        ), ("ALTER TABLE stars_invoices ADD COLUMN paid_at TEXT",), (
            "ALTER TABLE stars_jobs ADD COLUMN sending_at TEXT",
            "UPDATE stars_jobs SET state='NEEDS_REVIEW', sending_at=NULL "
            "WHERE state='SENDING' AND (sending_at IS NULL OR sending_at <= "
            "datetime('now', '-120 seconds'))",
        )))
        with closing(shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            for row in db.execute(
                "SELECT order_id, body FROM stars_jobs WHERE encrypted=0 AND body IS NOT NULL"
            ).fetchall():
                db.execute(
                    "UPDATE stars_jobs SET body=?, encrypted=1 WHERE order_id=?",
                    (self.seal(row["order_id"], row["body"]), row["order_id"]),
                )

    def seal(self, order, body):
        nonce = token_bytes(12)
        return nonce + self.cipher.encrypt(nonce, body.encode(), order.encode())

    def open(self, order, body):
        return self.cipher.decrypt(body[:12], body[12:], order.encode()).decode()

    def invoice(self, owner, order, amount):
        if type(amount) is not int or amount < 1:
            raise ValueError("Giá Stars không hợp lệ.")
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT id FROM orders WHERE id=? AND owner=? AND delivery IS NULL "
                "AND NOT EXISTS (SELECT 1 FROM mock_payments WHERE order_id=orders.id)",
                (order, owner),
            ).fetchone()
            if row is None:
                raise ValueError("Đơn hàng không thể tạo hóa đơn.")
            db.execute(
                "INSERT INTO stars_invoices(payload, order_id, amount) VALUES (?, ?, ?) "
                "ON CONFLICT(order_id) DO NOTHING",
                (token_urlsafe(24), order, amount),
            )
            saved = db.execute("SELECT * FROM stars_invoices WHERE order_id=?", (order,)).fetchone()
            if saved["charge_id"] is not None or saved["amount"] != amount:
                raise ValueError("Hóa đơn đã đổi trạng thái hoặc giá.")
            return {
                "chat_id": owner, "title": "Đơn hàng BWD", "description": "Sản phẩm số",
                "payload": saved["payload"], "provider_token": "", "currency": "XTR",
                "prices": [{"label": "Đơn hàng", "amount": amount}],
                "start_parameter": "bwd-order",
            }

    def invoice_existing(self, owner, order):
        with closing(self.shop.connect()) as db:
            row = db.execute(
                "SELECT i.amount FROM stars_invoices i JOIN orders o ON o.id=i.order_id "
                "WHERE i.order_id=? AND o.owner=?", (order, owner),
            ).fetchone()
        return self.invoice(owner, order, row["amount"]) if row else None

    def group_orders(self, owner, group_id):
        """Return only this owner's child orders and their payment state."""
        with closing(self.shop.connect()) as db:
            return db.execute(
                "SELECT g.order_id,g.product,g.qty,g.total,i.amount,i.charge_id "
                "FROM order_groups parent JOIN order_group_items g ON g.group_id=parent.id "
                "LEFT JOIN stars_invoices i ON i.order_id=g.order_id "
                "WHERE parent.id=? AND parent.owner=? ORDER BY g.position",
                (group_id, owner),
            ).fetchall()

    def next_group_invoice(self, owner, group_id):
        """Resume the first unpaid child; never return an already-paid invoice."""
        rows = self.group_orders(owner, group_id)
        if not rows:
            return None
        child = next((row for row in rows
                      if row["charge_id"] is None and row["amount"] is not None), None)
        if child is None:
            return None
        return self.invoice(owner, child["order_id"], child["amount"])

    def lookup(self, db, owner, data):
        if data.get("currency") != "XTR" or type(data.get("total_amount")) is not int:
            return None
        return db.execute(
            "SELECT i.*, o.delivery, o.qty, p.stock, "
            "EXISTS (SELECT 1 FROM mock_payments WHERE order_id=o.id) AS mock_paid "
            "FROM stars_invoices i JOIN orders o ON o.id=i.order_id "
            "JOIN products p ON p.id=o.product "
            "WHERE i.payload=? AND o.owner=? AND i.amount=?",
            (data.get("invoice_payload"), owner, data["total_amount"]),
        ).fetchone()

    def precheckout(self, owner, query):
        query_id = query.get("id")
        if not isinstance(query_id, str) or not query_id:
            return False
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = self.lookup(db, owner, query)
            if (row is None or row["charge_id"] or row["delivery"] or row["mock_paid"]
                    or row["stock"] < row["qty"]
                    or row["approved_query"] not in (None, query_id)):
                return False
            db.execute(
                "UPDATE stars_invoices SET approved_query=? WHERE order_id=?",
                (query_id, row["order_id"]),
            )
            return True

    def paid(self, owner, payment):
        charge = payment.get("telegram_payment_charge_id")
        if not isinstance(charge, str) or not charge:
            raise ValueError("Thiếu mã giao dịch Stars.")
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = self.lookup(db, owner, payment)
            if row is None or not row["approved_query"] or row["mock_paid"]:
                raise ValueError("Thanh toán không khớp hóa đơn.")
            if row["charge_id"] == charge:
                return row["order_id"]
            if row["charge_id"] or db.execute(
                "SELECT 1 FROM stars_invoices WHERE charge_id=?", (charge,)
            ).fetchone():
                raise ValueError("Mã giao dịch đã ghi nhận.")
            db.execute(
                "UPDATE stars_invoices SET charge_id=?, paid_at=CURRENT_TIMESTAMP WHERE order_id=?", (charge, row["order_id"])
            )
            self.shop.financial_ledger.record_in(db, self.shop.financial_ledger.event_values(
                idempotency_key=f"stars-sale:{row['order_id']}", event_type="SALE",
                amount=row["amount"], currency="XTR", source="TELEGRAM_STARS",
                order_id=row["order_id"], reference=charge,
            ))
            db.execute("INSERT INTO stars_jobs(order_id) VALUES (?)", (row["order_id"],))
            self.shop.refresh_order_group(db, row["order_id"])
            return row["order_id"]

    def prepare_delivery(self, order, body):
        if not isinstance(body, str) or not body or len(body) > 4000:
            raise ValueError("Nội dung giao hàng không hợp lệ.")
        with closing(self.shop.connect()) as db, db:
            return db.execute(
                "UPDATE stars_jobs SET state='READY', body=?, encrypted=1 WHERE order_id=? AND state='QUEUED' AND NOT EXISTS (SELECT 1 FROM stars_refunds r WHERE r.order_id=stars_jobs.order_id)",
                (self.seal(order, body), order),
            ).rowcount == 1

    def deliver_one(self, send):
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            # A process may exit after Telegram accepted sendMessage but before the
            # local SENT commit. Never replay that delivery automatically: surface
            # stale claims to the existing operator reconciliation workflow.
            db.execute(
                "UPDATE stars_jobs SET state='NEEDS_REVIEW', sending_at=NULL "
                "WHERE state='SENDING' AND (sending_at IS NULL OR sending_at <= "
                "datetime('now', ?))",
                (f"-{STALE_DELIVERY_SECONDS} seconds",),
            )
            job = db.execute(
                "SELECT j.order_id,j.body,o.owner FROM stars_jobs j JOIN orders o "
                "ON o.id=j.order_id WHERE j.state='READY' AND NOT EXISTS (SELECT 1 FROM stars_refunds r WHERE r.order_id=j.order_id) ORDER BY j.rowid LIMIT 1"
            ).fetchone()
            if job is None:
                return False
            db.execute(
                "UPDATE stars_jobs SET state='SENDING', sending_at=CURRENT_TIMESTAMP "
                "WHERE order_id=? AND state='READY'", (job["order_id"],),
            )
        try:
            body = self.open(job["order_id"], job["body"])
            send("sendMessage", chat_id=job["owner"], text=body, protect_content=True)
        except Exception:
            with closing(self.shop.connect()) as db, db:
                db.execute(
                    "UPDATE stars_jobs SET state='NEEDS_REVIEW', sending_at=NULL "
                    "WHERE order_id=? AND state='SENDING'", (job["order_id"],)
                )
                self.shop.refresh_order_group(db, job["order_id"])
            return False
        with closing(self.shop.connect()) as db, db:
            db.execute(
                "UPDATE stars_jobs SET state='SENT', body=NULL, sending_at=NULL "
                "WHERE order_id=? AND state='SENDING'", (job["order_id"],),
            )
            self.shop.refresh_order_group(db, job["order_id"])
        return True

    def history(self, owner, page=1):
        if not 1 <= page <= 1000000:
            raise ValueError("Trang lịch sử không hợp lệ.")
        with closing(self.shop.connect()) as db:
            return db.execute(
                "SELECT i.order_id, i.amount, COALESCE('REFUND_' || r.state, j.state, 'WAITING_PAYMENT') AS state "
                "FROM stars_invoices i JOIN orders o ON o.id=i.order_id "
                "LEFT JOIN stars_jobs j ON j.order_id=i.order_id "
                "LEFT JOIN stars_refunds r ON r.order_id=i.order_id "
                "WHERE o.owner=? ORDER BY i.rowid DESC LIMIT 10 OFFSET ?", (owner, (page - 1) * 10),
            ).fetchall()

    def review_delivery(self, order, action, evidence):
        if action not in ("confirm-sent", "retry") or not evidence.strip() or len(evidence) > 200:
            raise ValueError("Cần kết quả đối soát và ghi chú từ 1 đến 200 ký tự.")
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT state, body FROM stars_jobs WHERE order_id=?", (order,)
            ).fetchone()
            if row is None or row["state"] not in ("NEEDS_REVIEW", "SENDING"):
                raise ValueError("Đơn không ở trạng thái cần đối soát gửi.")
            if action == "retry" and db.execute(
                "SELECT 1 FROM stars_refunds WHERE order_id=?", (order,)
            ).fetchone():
                raise ValueError("Đơn đang hoàn tiền hoặc đã hoàn tiền.")
            if action == "retry" and row["body"] is None:
                raise ValueError("Không còn nội dung giao hàng.")
            state = "SENT" if action == "confirm-sent" else "READY"
            db.execute(
                "UPDATE stars_jobs SET state=?, body=?, sending_at=NULL WHERE order_id=?",
                (state, None if state == "SENT" else row["body"], order),
            )
            db.execute(
                "INSERT INTO delivery_review_log(order_id, decision, evidence) VALUES (?, ?, ?)",
                (order, action, evidence.strip()),
            )
            self.shop.refresh_order_group(db, order)
            return state

    def handle_update(self, update, call):
        query = update.get("pre_checkout_query")
        if query is not None:
            accepted = self.precheckout(query["from"]["id"], query)
            answer = {"pre_checkout_query_id": query["id"], "ok": accepted}
            if not accepted:
                locale = self.shop.languages.get(query["from"]["id"])
                answer["error_message"] = tr(
                    locale, "Đơn hàng không còn khả dụng.", "This order is no longer available."
                )
            call("answerPreCheckoutQuery", **answer)
            return True
        message = update.get("message", {})
        payment = message.get("successful_payment")
        if payment is None:
            return False
        owner = message["from"]["id"]
        order = self.paid(owner, payment)
        with closing(self.shop.connect()) as db:
            group = db.execute(
                "SELECT group_id FROM order_group_items WHERE order_id=?", (order,),
            ).fetchone()
        if group is not None:
            invoice = self.next_group_invoice(owner, group["group_id"])
            if invoice is not None:
                locale = self.shop.languages.get(owner)
                call("sendInvoice", **customer_invoice(invoice, locale))
        return True
