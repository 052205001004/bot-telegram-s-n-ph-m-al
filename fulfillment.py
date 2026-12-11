"""Durable bridge from Stars payments to supplier purchases."""
from contextlib import closing
import json

from purchase import PurchaseNeedsReview
from schema import migrate

STALE_PURCHASE_SECONDS = 60


class Fulfillment:
    def __init__(self, stars):
        self.shop = stars.shop
        self.stars = stars
        migrate(self.shop.path, "fulfillment", ((
            """CREATE TABLE supplier_jobs (
                order_id TEXT PRIMARY KEY REFERENCES stars_invoices(order_id),
                sku TEXT NOT NULL,
                state TEXT NOT NULL DEFAULT 'WAITING_PAYMENT'
                    CHECK(state IN ('WAITING_PAYMENT','PURCHASING','READY','NEEDS_REVIEW')),
                supplier_order TEXT
            )""",
        ), (
            """CREATE TABLE supplier_observations (
                id INTEGER PRIMARY KEY, order_id TEXT NOT NULL REFERENCES supplier_jobs(order_id),
                supplier_order TEXT NOT NULL, status TEXT NOT NULL,
                checked_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
        ), (
            "ALTER TABLE supplier_jobs ADD COLUMN purchasing_at TEXT",
            "UPDATE supplier_jobs SET purchasing_at=datetime('now','-61 seconds') WHERE state='PURCHASING'",
        ), (
            """CREATE TABLE supplier_purchase_charges (
                order_id TEXT PRIMARY KEY REFERENCES supplier_jobs(order_id),
                supplier_order TEXT NOT NULL UNIQUE,
                amount TEXT NOT NULL,
                currency TEXT NOT NULL CHECK(currency IN ('VND','USD')),
                balance_after TEXT,
                recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
        ), (
            """CREATE TABLE supplier_pending_charges (
                order_id TEXT PRIMARY KEY REFERENCES supplier_jobs(order_id),
                supplier_order TEXT NOT NULL UNIQUE,
                amount TEXT NOT NULL,
                currency TEXT NOT NULL CHECK(currency IN ('VND','USD')),
                balance_after TEXT,
                state TEXT NOT NULL DEFAULT 'PENDING' CHECK(state IN ('PENDING','CONFIRMED')),
                recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
        ), (
            "ALTER TABLE supplier_jobs ADD COLUMN review_reason TEXT",
        ), (
            """CREATE TABLE supplier_balance_resume_audit (
                id INTEGER PRIMARY KEY,
                order_id TEXT NOT NULL REFERENCES supplier_jobs(order_id),
                evidence TEXT NOT NULL,
                observed_amount TEXT NOT NULL,
                currency TEXT NOT NULL CHECK(currency IN ('VND','USD')),
                observed_at REAL NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            "CREATE INDEX supplier_balance_resume_order_idx ON supplier_balance_resume_audit(order_id,id)",
        ), (
            "ALTER TABLE supplier_jobs ADD COLUMN purchase_inputs BLOB",
        ), (
            "CREATE TABLE supplier_order_poll_control (singleton INTEGER PRIMARY KEY CHECK(singleton=1), next_at REAL NOT NULL)",
            "INSERT OR IGNORE INTO supplier_order_poll_control(singleton,next_at) VALUES (1,0)",
        )))

    def bind(self, owner, order, sku, purchase_inputs=None):
        if not isinstance(sku, str) or not sku.strip() or len(sku) > 128:
            raise ValueError("SKU nhà cung cấp không hợp lệ.")
        if purchase_inputs is not None and (not isinstance(purchase_inputs, dict)
                or set(purchase_inputs) - {"customer_email", "slot_months"}):
            raise ValueError("Thông tin đặt hàng của nhà cung cấp không hợp lệ.")
        purchase_blob = (self.stars.seal(order, json.dumps(
            purchase_inputs, sort_keys=True, separators=(",", ":"),
        )) if purchase_inputs else None)
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            invoice = db.execute(
                "SELECT 1 FROM stars_invoices i JOIN orders o ON o.id=i.order_id "
                "WHERE o.id=? AND o.owner=?",
                (order, owner),
            ).fetchone()
            if not invoice:
                raise ValueError("Không tìm thấy hóa đơn của khách.")
            db.execute(
                "INSERT INTO supplier_jobs(order_id, sku, purchase_inputs) VALUES (?, ?, ?) "
                "ON CONFLICT DO NOTHING",
                (order, sku, purchase_blob),
            )
            saved = db.execute("SELECT sku,purchase_inputs FROM supplier_jobs WHERE order_id=?",
                               (order,)).fetchone()
            if saved["sku"] != sku:
                raise ValueError("Đơn đã gắn với SKU khác.")
            current = (self.stars.open(order, saved["purchase_inputs"])
                       if saved["purchase_inputs"] is not None else None)
            requested = (json.dumps(
                purchase_inputs, sort_keys=True, separators=(",", ":"),
            ) if purchase_inputs else None)
            if current != requested:
                raise ValueError("Đơn đã gắn với thông tin mua hàng khác.")

    def process_one(self, buy, balance_book=None, purchase_guard=None):
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "UPDATE stars_jobs SET state='NEEDS_REVIEW' WHERE state='QUEUED' AND order_id IN "
                "(SELECT order_id FROM supplier_jobs WHERE state='PURCHASING' "
                "AND purchasing_at <= datetime('now',?))",
                (f"-{STALE_PURCHASE_SECONDS} seconds",),
            )
            db.execute(
                "UPDATE supplier_jobs SET state='NEEDS_REVIEW',purchasing_at=NULL "
                "WHERE state='PURCHASING' AND purchasing_at <= datetime('now',?)",
                (f"-{STALE_PURCHASE_SECONDS} seconds",),
            )
            has_quotes = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                                    "AND name='supplier_quotes'").fetchone() is not None
            quote_join = "LEFT JOIN supplier_quotes q ON q.order_id=s.order_id" if has_quotes else ""
            quote_cost = "q.cost" if has_quotes else "NULL"
            quote_kind = "q.kind" if has_quotes else "NULL"
            job = db.execute(
                "SELECT s.order_id, s.sku, s.purchase_inputs, o.qty, " + quote_cost + " AS quoted_cost, "
                + quote_kind + " AS product_type FROM supplier_jobs s "
                "JOIN stars_jobs j ON j.order_id=s.order_id JOIN orders o ON o.id=s.order_id "
                + quote_join + " WHERE s.state='WAITING_PAYMENT' AND j.state='QUEUED' "
                "AND NOT EXISTS (SELECT 1 FROM stars_refunds r WHERE r.order_id=s.order_id) "
                "ORDER BY s.rowid LIMIT 1"
            ).fetchone()
            if job is None:
                return None
            order = job["order_id"]
            if job["product_type"] == "upgrade_account":
                db.execute("UPDATE stars_jobs SET state='NEEDS_REVIEW' "
                           "WHERE order_id=? AND state='QUEUED'", (order,))
                db.execute("UPDATE supplier_jobs SET state='NEEDS_REVIEW',purchasing_at=NULL, "
                           "review_reason='UNSUPPORTED_SUPPLIER_CONTRACT' "
                           "WHERE order_id=? AND state='WAITING_PAYMENT'", (order,))
                return "NEEDS_REVIEW"
            if balance_book is not None and job["quoted_cost"] is not None:
                assessment = balance_book.assess(job["quoted_cost"] * job["qty"], "VND")
                if assessment.status == "INSUFFICIENT":
                    db.execute("UPDATE stars_jobs SET state='NEEDS_REVIEW' "
                               "WHERE order_id=? AND state='QUEUED'", (order,))
                    db.execute("UPDATE supplier_jobs SET state='NEEDS_REVIEW',supplier_order=NULL, "
                               "purchasing_at=NULL,review_reason='BALANCE_INSUFFICIENT' "
                               "WHERE order_id=? AND state='WAITING_PAYMENT'", (order,))
                    return "NEEDS_REVIEW"
            db.execute(
                "UPDATE supplier_jobs SET state='PURCHASING',purchasing_at=CURRENT_TIMESTAMP, "
                "review_reason=NULL "
                "WHERE order_id=? AND state='WAITING_PAYMENT'", (order,),
            )

        if purchase_guard is not None and not purchase_guard(job):
            with closing(self.shop.connect()) as db, db:
                db.execute("BEGIN IMMEDIATE")
                db.execute("UPDATE stars_jobs SET state='NEEDS_REVIEW' "
                           "WHERE order_id=? AND state='QUEUED'", (order,))
                db.execute("UPDATE supplier_jobs SET state='NEEDS_REVIEW',purchasing_at=NULL,"
                           "review_reason='CATALOG_CHANGED' WHERE order_id=? AND state='PURCHASING'",
                           (order,))
            return "NEEDS_REVIEW"

        code = None
        body = None
        result = None
        purchase_inputs = None
        try:
            if job["purchase_inputs"] is not None:
                purchase_inputs = json.loads(
                    self.stars.open(order, job["purchase_inputs"]),
                )
                result = buy(job["sku"], job["qty"], order,
                             purchase_inputs=purchase_inputs,
                             product_type=(job["product_type"]
                                           if job["product_type"] in ("slot", "upgrade_account")
                                           else "slot"))
            else:
                result = buy(job["sku"], job["qty"], order)
            code = result.order_code
            if result.state == "COMPLETED" and result.accounts:
                lines = [f"Đơn BWD {order}"]
                for username, password in result.accounts:
                    lines.append(f"Tài khoản: {username}\nMật khẩu: {password}")
                text = "\n\n".join(lines)
                if len(text) <= 4000:
                    body = text
            elif (result.state == "COMPLETED"
                  and getattr(result, "fulfillment_status", None) == "invited"
                  and purchase_inputs and purchase_inputs.get("customer_email")):
                body = (f"Đơn BWD {order}\nNhà cung cấp xác nhận đã gửi lời mời đến "
                        f"{purchase_inputs['customer_email']}. Kiểm tra hộp thư và thư rác.")
            elif (result.state == "COMPLETED"
                  and getattr(result, "fulfillment_status", None) == "upgraded"):
                body = f"Đơn BWD {order}\nNhà cung cấp xác nhận đã hoàn tất nâng cấp tài khoản."
        except (PurchaseNeedsReview, ValueError, TypeError, KeyError):
            pass

        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if body is not None:
                updated = db.execute(
                    "UPDATE stars_jobs SET state='READY', body=?, encrypted=1 WHERE order_id=? AND state='QUEUED'",
                    (self.stars.seal(order, body), order),
                )
                if updated.rowcount != 1:
                    body = None
            state = "READY" if body is not None else "NEEDS_REVIEW"
            db.execute(
                "UPDATE supplier_jobs SET state=?, supplier_order=?,purchasing_at=NULL,review_reason=? WHERE order_id=?",
                (state, code, None if state == "READY" else "SUPPLIER_OUTCOME_UNKNOWN", order),
            )
            if (result is not None and result.state == "PENDING" and code is not None
                    and result.charged_amount is not None and result.charged_currency is not None):
                db.execute("""INSERT INTO supplier_pending_charges
                    (order_id,supplier_order,amount,currency,balance_after)
                    VALUES (?,?,?,?,?) ON CONFLICT(order_id) DO NOTHING""",
                           (order, code, str(result.charged_amount), result.charged_currency,
                            str(result.balance_after) if result.balance_after is not None else None))
                if balance_book is not None and result.balance_after is not None:
                    balance_book.record_purchase_response(result.balance_after,
                                                          result.charged_currency, db)
            if (result is not None and result.state == "COMPLETED" and code is not None
                    and result.charged_amount is not None and result.charged_currency is not None):
                db.execute("""INSERT INTO supplier_purchase_charges
                    (order_id,supplier_order,amount,currency,balance_after)
                    VALUES (?,?,?,?,?) ON CONFLICT(order_id) DO NOTHING""",
                           (order, code, str(result.charged_amount), result.charged_currency,
                            str(result.balance_after) if result.balance_after is not None else None))
                if balance_book is not None and result.balance_after is not None:
                    balance_book.record_purchase_response(result.balance_after,
                                                          result.charged_currency, db)
            return state

    def resume_balance_hold(self, order, balance_book, evidence):
        if not isinstance(evidence, str) or not 1 <= len(evidence.strip()) <= 200:
            raise ValueError("Ghi chú xác minh số dư là bắt buộc.")
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            job = db.execute("""SELECT s.sku,o.qty,q.cost,s.supplier_order
                FROM supplier_jobs s JOIN orders o ON o.id=s.order_id
                JOIN supplier_quotes q ON q.order_id=s.order_id
                JOIN stars_invoices i ON i.order_id=s.order_id
                JOIN stars_jobs j ON j.order_id=s.order_id
                WHERE s.order_id=? AND s.state='NEEDS_REVIEW'
                  AND s.review_reason='BALANCE_INSUFFICIENT' AND s.supplier_order IS NULL
                  AND j.state='NEEDS_REVIEW' AND i.charge_id IS NOT NULL
                  AND NOT EXISTS (SELECT 1 FROM stars_refunds r WHERE r.order_id=s.order_id)
                  AND NOT EXISTS (SELECT 1 FROM supplier_observations x WHERE x.order_id=s.order_id)
                  AND NOT EXISTS (SELECT 1 FROM supplier_purchase_charges c WHERE c.order_id=s.order_id)
                  AND NOT EXISTS (SELECT 1 FROM supplier_pending_charges p WHERE p.order_id=s.order_id)""",
                               (order,)).fetchone()
            if job is None:
                raise ValueError("Only a balance-only hold with no supplier request can be resumed.")
            assessment = balance_book.assess(job["cost"] * job["qty"], "VND")
            if assessment.status != "SUFFICIENT":
                raise ValueError("Cần quan sát số dư mới đã xác nhận đủ trước khi tiếp tục.")
            stars = db.execute("UPDATE stars_jobs SET state='QUEUED' WHERE order_id=? AND state='NEEDS_REVIEW'",
                               (order,))
            supplier = db.execute("""UPDATE supplier_jobs SET state='WAITING_PAYMENT',review_reason=NULL
                WHERE order_id=? AND state='NEEDS_REVIEW' AND review_reason='BALANCE_INSUFFICIENT'
                  AND supplier_order IS NULL""", (order,))
            if stars.rowcount != 1 or supplier.rowcount != 1:
                raise ValueError("Trạng thái đơn đã đổi; chưa tiếp tục được.")
            db.execute("INSERT INTO supplier_balance_resume_audit"
                       "(order_id,evidence,observed_amount,currency,observed_at) VALUES (?,?,?,?,?)",
                       (order, evidence.strip(), str(assessment.amount), assessment.currency,
                        balance_book.clock()))
            return assessment

    def reconcile(self, order, lookup):
        with closing(self.shop.connect()) as db:
            has_quotes = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                                    "AND name='supplier_quotes'").fetchone() is not None
            quote_join = "LEFT JOIN supplier_quotes q ON q.order_id=s.order_id" if has_quotes else ""
            quote_kind = "q.kind" if has_quotes else "NULL"
            job = db.execute(
                "SELECT s.supplier_order,s.purchase_inputs,o.qty," + quote_kind + " AS product_type "
                "FROM supplier_jobs s JOIN orders o ON o.id=s.order_id " + quote_join +
                " WHERE s.order_id=? AND s.state='NEEDS_REVIEW'",
                (order,),
            ).fetchone()
        if job is None or not job["supplier_order"]:
            raise ValueError("Chỉ đối soát được đơn cần xem lại và đã có mã CanBoSo.")
        observation = lookup(job["supplier_order"])
        if (observation.code.casefold() != job["supplier_order"].casefold()
                or observation.quantity != job["qty"]):
            raise ValueError("Thông tin đối soát không khớp đơn.")
        product_type = job["product_type"]
        slot_inputs = None
        if job["purchase_inputs"] is not None and product_type != "upgrade_account":
            try:
                slot_inputs = json.loads(self.stars.open(order, job["purchase_inputs"]))
            except (TypeError, ValueError, KeyError):
                raise ValueError("Không giải mã được dữ liệu slot đã lưu.") from None
            email = slot_inputs.get("customer_email") if isinstance(slot_inputs, dict) else None
            if not isinstance(email, str) or not email.strip():
                raise ValueError("Đơn slot thiếu email đã xác minh.")
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "INSERT INTO supplier_observations(order_id, supplier_order, status) VALUES (?,?,?)",
                (order, observation.code, observation.status),
            )
            if observation.status.casefold() == "completed":
                pending = db.execute("SELECT amount,currency,balance_after FROM supplier_pending_charges "
                                     "WHERE order_id=? AND state='PENDING'", (order,)).fetchone()
                if pending is not None:
                    db.execute("""INSERT INTO supplier_purchase_charges
                        (order_id,supplier_order,amount,currency,balance_after)
                        VALUES (?,?,?,?,?) ON CONFLICT(order_id) DO NOTHING""",
                               (order, observation.code, pending["amount"], pending["currency"],
                                pending["balance_after"]))
                    db.execute("UPDATE supplier_pending_charges SET state='CONFIRMED' WHERE order_id=?",
                               (order,))
                if slot_inputs is not None and observation.delivered_at is not None:
                    email = slot_inputs["customer_email"]
                    body = (f"Đơn BWD {order}\nNhà cung cấp xác nhận đã hoàn tất và gửi lời mời đến "
                            f"{email}. Kiểm tra hộp thư và thư rác.")
                    queued = db.execute(
                        "UPDATE stars_jobs SET state='READY',body=?,encrypted=1 "
                        "WHERE order_id=? AND state IN ('QUEUED','NEEDS_REVIEW') AND body IS NULL "
                        "AND NOT EXISTS (SELECT 1 FROM stars_refunds r WHERE r.order_id=stars_jobs.order_id)",
                        (self.stars.seal(order, body), order),
                    )
                    if queued.rowcount == 1:
                        db.execute("UPDATE supplier_jobs SET state='READY',review_reason=NULL "
                                   "WHERE order_id=? AND state='NEEDS_REVIEW'", (order,))
                elif product_type == "upgrade_account" and observation.delivered_at is not None:
                    body = f"Đơn BWD {order}\nNhà cung cấp xác nhận đã hoàn tất nâng cấp tài khoản."
                    queued = db.execute(
                        "UPDATE stars_jobs SET state='READY',body=?,encrypted=1 "
                        "WHERE order_id=? AND state IN ('QUEUED','NEEDS_REVIEW') AND body IS NULL "
                        "AND NOT EXISTS (SELECT 1 FROM stars_refunds r WHERE r.order_id=stars_jobs.order_id)",
                        (self.stars.seal(order, body), order),
                    )
                    if queued.rowcount == 1:
                        db.execute("UPDATE supplier_jobs SET state='READY',review_reason=NULL "
                                   "WHERE order_id=? AND state='NEEDS_REVIEW'", (order,))
        return observation

    def pending_slot_reconciliation_orders(self):
        with closing(self.shop.connect()) as db:
            return [row["order_id"] for row in db.execute("""
                SELECT s.order_id FROM supplier_jobs s
                JOIN supplier_pending_charges p ON p.order_id=s.order_id AND p.state='PENDING'
                JOIN stars_jobs j ON j.order_id=s.order_id
                WHERE s.state='NEEDS_REVIEW' AND s.supplier_order IS NOT NULL
                  AND s.purchase_inputs IS NOT NULL AND j.state IN ('QUEUED','NEEDS_REVIEW')
                  AND NOT EXISTS (SELECT 1 FROM stars_refunds r WHERE r.order_id=s.order_id)
                ORDER BY s.rowid
            """).fetchall()]

    def claim_slot_reconciliation(self, now, interval=12):
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT next_at FROM supplier_order_poll_control WHERE singleton=1").fetchone()
            if row is None or row["next_at"] > now:
                return False
            db.execute("UPDATE supplier_order_poll_control SET next_at=? WHERE singleton=1",
                       (now + interval,))
            return True

    def defer_slot_reconciliation(self, now, retry_after):
        delay = max(12, retry_after if type(retry_after) is int and retry_after > 0 else 12)
        with closing(self.shop.connect()) as db, db:
            db.execute("UPDATE supplier_order_poll_control SET next_at=MAX(next_at,?) WHERE singleton=1",
                       (now + delay,))
