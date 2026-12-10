from contextlib import closing
from hashlib import sha256
from threading import Event, Lock, Thread
from schema import migrate, statements
from bot_locale import tr


class CustomerCare:
    WARRANTY_TRANSITIONS = {
        "OPEN": {"IN_REVIEW", "WAITING_CUSTOMER", "WAITING_SUPPLIER", "REJECTED"},
        "IN_REVIEW": {"WAITING_CUSTOMER", "WAITING_SUPPLIER", "APPROVED", "REJECTED"},
        "WAITING_CUSTOMER": {"IN_REVIEW", "WAITING_SUPPLIER", "REJECTED"},
        "WAITING_SUPPLIER": {"IN_REVIEW", "APPROVED", "REJECTED"},
        "APPROVED": {"REPLACEMENT_PENDING", "REFUND_PENDING", "RESOLVED", "CLOSED"},
        "REPLACEMENT_PENDING": {"IN_REVIEW", "RESOLVED", "CLOSED"},
        "REFUND_PENDING": {"IN_REVIEW", "RESOLVED", "CLOSED"},
        "REJECTED": {"OPEN"}, "RESOLVED": {"OPEN"}, "CLOSED": {"OPEN"},
    }

    def __init__(self, shop):
        self.shop = shop
        self._active_notice_lock = Lock()
        self._active_notice_ids = set()
        migrate(shop.path, "customer_care", (tuple(statements("""
                CREATE TABLE IF NOT EXISTS customers (
                    id INTEGER PRIMARY KEY,
                    joined_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS tickets (
                    id INTEGER PRIMARY KEY,
                    owner INTEGER NOT NULL REFERENCES customers(id),
                    order_id TEXT REFERENCES orders(id),
                    body TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'OPEN'
                        CHECK(status IN ('OPEN', 'CLOSED'))
                );
                CREATE INDEX IF NOT EXISTS tickets_owner ON tickets(owner, id);
                CREATE UNIQUE INDEX IF NOT EXISTS one_open_warranty
                    ON tickets(order_id) WHERE status='OPEN' AND order_id IS NOT NULL;
            """)), ("ALTER TABLE tickets ADD COLUMN resolution TEXT",), tuple(statements("""
                CREATE TABLE ticket_messages (
                    id INTEGER PRIMARY KEY,
                    ticket_id INTEGER NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
                    sender TEXT NOT NULL CHECK(sender IN ('CUSTOMER','ADMIN')),
                    body TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE INDEX ticket_messages_ticket ON ticket_messages(ticket_id,id);
            """)), (
                """CREATE TABLE warranty_slot_email_requests (
                    ticket_id INTEGER NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
                    request_hash TEXT NOT NULL CHECK(length(request_hash)=64),
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY(ticket_id,request_hash)
                )""",
            ), (
                """CREATE TABLE IF NOT EXISTS warranty_cases (
                    ticket_id INTEGER PRIMARY KEY REFERENCES tickets(id) ON DELETE CASCADE,
                    owner INTEGER NOT NULL REFERENCES customers(id),
                    order_id TEXT NOT NULL REFERENCES orders(id),
                    status TEXT NOT NULL CHECK(status IN ('OPEN','IN_REVIEW','WAITING_CUSTOMER','WAITING_SUPPLIER','APPROVED','REJECTED','REPLACEMENT_PENDING','REFUND_PENDING','RESOLVED','CLOSED')),
                    eligibility TEXT NOT NULL CHECK(eligibility IN ('UNKNOWN','ELIGIBLE','EXPIRED')) DEFAULT 'UNKNOWN',
                    expires_at TEXT,
                    assigned_admin INTEGER,
                    supplier_reference TEXT,
                    resolution TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )""",
                """INSERT OR IGNORE INTO warranty_cases(ticket_id,owner,order_id,status)
                   SELECT id,owner,order_id,status FROM tickets WHERE order_id IS NOT NULL""",
                """CREATE TABLE IF NOT EXISTS warranty_events (
                    id INTEGER PRIMARY KEY,
                    ticket_id INTEGER NOT NULL REFERENCES warranty_cases(ticket_id) ON DELETE CASCADE,
                    actor INTEGER NOT NULL,
                    event TEXT NOT NULL,
                    old_state TEXT,
                    new_state TEXT,
                    reason TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )""",
                """CREATE TABLE IF NOT EXISTS warranty_notifications (
                    id INTEGER PRIMARY KEY,
                    ticket_id INTEGER NOT NULL REFERENCES warranty_cases(ticket_id) ON DELETE CASCADE,
                    owner INTEGER NOT NULL,
                    text TEXT NOT NULL,
                    state TEXT NOT NULL CHECK(state IN ('PENDING','SENDING','SENT','NEEDS_REVIEW')) DEFAULT 'PENDING',
                    sending_at TEXT,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )""",
                "CREATE INDEX IF NOT EXISTS warranty_events_ticket ON warranty_events(ticket_id,id)",
                "CREATE INDEX IF NOT EXISTS warranty_notifications_state ON warranty_notifications(state,id)",
            ), (
                """CREATE TABLE IF NOT EXISTS warranty_notification_reviews (
                    id INTEGER PRIMARY KEY,
                    notification_id INTEGER NOT NULL REFERENCES warranty_notifications(id),
                    actor INTEGER NOT NULL,
                    decision TEXT NOT NULL CHECK(decision IN ('confirm_sent','retry')),
                    evidence TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )""",
            ), (
                """CREATE TABLE IF NOT EXISTS warranty_supplier_reference_events (
                    id INTEGER PRIMARY KEY,
                    ticket_id INTEGER NOT NULL REFERENCES warranty_cases(ticket_id) ON DELETE CASCADE,
                    actor INTEGER NOT NULL,
                    supplier_reference TEXT NOT NULL CHECK(length(supplier_reference) BETWEEN 1 AND 160),
                    evidence TEXT NOT NULL CHECK(length(evidence) BETWEEN 1 AND 200),
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )""",
                "CREATE INDEX IF NOT EXISTS warranty_supplier_reference_ticket "
                "ON warranty_supplier_reference_events(ticket_id,id)",
            )))
        migrate(shop.path, "customer_profiles", ((
            "ALTER TABLE customers ADD COLUMN username TEXT",
        ),))

    def register(self, owner, username=None):
        if username is not None:
            if (not isinstance(username, str) or len(username) > 32
                    or any(not (char.isascii() and (char.isalnum() or char == "_")) for char in username)):
                username = None
        with closing(self.shop.connect()) as db, db:
            db.execute("INSERT OR IGNORE INTO customers(id) VALUES (?)", (owner,))
            if username:
                db.execute("UPDATE customers SET username=? WHERE id=?", (username, owner))
            return db.execute("SELECT joined_at FROM customers WHERE id=?", (owner,)).fetchone()[0]

    @staticmethod
    def _has_delivered_order(db, owner, order_id):
        eligible = db.execute(
            "SELECT 1 FROM orders WHERE id=? AND owner=? AND delivery IS NOT NULL",
            (order_id, owner),
        ).fetchone()
        if not eligible and db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='stars_jobs'"
        ).fetchone():
            eligible = db.execute(
                "SELECT 1 FROM orders o JOIN stars_jobs j ON j.order_id=o.id "
                "WHERE o.id=? AND o.owner=? AND j.state='SENT' "
                "AND NOT EXISTS (SELECT 1 FROM stars_refunds r WHERE r.order_id=o.id)",
                (order_id, owner),
            ).fetchone()
        return eligible is not None

    @staticmethod
    def _slot_email_request_hash(order_id, email):
        normalized = email.strip().casefold()
        return sha256(f"{order_id}\0{normalized}".encode("utf-8")).hexdigest()

    @staticmethod
    def _slot_email_request_already_visible(db, ticket_id, email):
        normalized = email.strip().casefold()
        prefixes = (
            "Request to change the slot email to ",
            "Yêu cầu đổi email slot sang ",
        )
        bodies = db.execute(
            "SELECT body FROM tickets WHERE id=? UNION ALL "
            "SELECT body FROM ticket_messages WHERE ticket_id=?",
            (ticket_id, ticket_id),
        ).fetchall()
        for row in bodies:
            for prefix in prefixes:
                if row["body"].startswith(prefix):
                    candidate = row["body"][len(prefix):].split(". ", 1)[0].strip()
                    if candidate.casefold() == normalized:
                        return True
        return False

    def create(self, owner, body, order_id=None):
        body = body.strip()
        if not 1 <= len(body) <= 500:
            raise ValueError("Mô tả cần có từ 1 đến 500 ký tự.")
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT OR IGNORE INTO customers(id) VALUES (?)", (owner,))
            if order_id is not None:
                if not self._has_delivered_order(db, owner, order_id):
                    raise ValueError("Không tìm thấy đơn đã giao của bạn.")
                existing = db.execute(
                    "SELECT id,body FROM tickets WHERE order_id=? AND owner=? AND status='OPEN'",
                    (order_id, owner)
                ).fetchone()
                if existing:
                    if body != existing["body"]:
                        db.execute("""
                            INSERT INTO ticket_messages(ticket_id,sender,body)
                            SELECT ?, 'CUSTOMER', ? WHERE NOT EXISTS (
                                SELECT 1 FROM ticket_messages
                                WHERE ticket_id=? AND sender='CUSTOMER' AND body=?
                            )
                        """, (existing["id"], body, existing["id"], body))
                    return existing["id"]
            ticket = db.execute(
                "INSERT INTO tickets(owner, order_id, body) VALUES (?, ?, ?)",
                (owner, order_id, body)
            ).lastrowid
            if order_id is not None:
                self._create_warranty_case(db, ticket, owner, order_id)
            return ticket

    @staticmethod
    def _create_warranty_case(db, ticket, owner, order_id):
        inserted = db.execute(
            "INSERT OR IGNORE INTO warranty_cases(ticket_id,owner,order_id,status) "
            "VALUES (?,?,?,'OPEN')", (ticket, owner, order_id),
        ).rowcount
        if inserted:
            db.execute(
                "INSERT INTO warranty_events(ticket_id,actor,event,new_state,reason) "
                "VALUES (?,?,'CREATED','OPEN','Customer warranty request')", (ticket, owner),
            )

    def create_slot_email_change(self, owner, order_id, email, *, locale="vi"):
        email = email.strip() if isinstance(email, str) else ""
        local, separator, domain = email.partition("@")
        labels = domain.split(".")
        if (len(email) > 254 or not separator or not local or len(local) > 64
                or not domain or "@" in domain or any(character.isspace() for character in email)
                or local.startswith(".") or local.endswith(".") or ".." in local
                or any(not (character.isalnum() or character in ".!#$%&'*+/=?^_`{|}~-")
                       for character in local)
                or len(labels) < 2 or any(not label or len(label) > 63
                                          or label.startswith("-") or label.endswith("-")
                                          or any(not (character.isalnum() or character == "-")
                                                 for character in label)
                                          for label in labels)):
            raise ValueError("Email không hợp lệ.")
        body = tr(
            locale,
            f"Yêu cầu đổi email slot sang {email}. Cần quản trị viên xem xét thủ công; "
            "BWD chưa thay đổi tài khoản tại nhà cung cấp.",
            f"Request to change the slot email to {email}. Pending manual review; "
            "BWD has not changed the provider account.",
        )
        request_hash = self._slot_email_request_hash(order_id, email)
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT OR IGNORE INTO customers(id) VALUES (?)", (owner,))
            if not self._has_delivered_order(db, owner, order_id):
                raise ValueError("Không tìm thấy đơn đã giao của bạn.")

            existing = db.execute(
                "SELECT id FROM tickets WHERE order_id=? AND owner=? AND status='OPEN'",
                (order_id, owner),
            ).fetchone()
            if existing is None:
                ticket = db.execute(
                    "INSERT INTO tickets(owner,order_id,body) VALUES (?,?,?)",
                    (owner, order_id, body),
                ).lastrowid
                self._create_warranty_case(db, ticket, owner, order_id)
                db.execute(
                    "INSERT INTO warranty_slot_email_requests(ticket_id,request_hash) VALUES (?,?)",
                    (ticket, request_hash),
                )
                return ticket

            ticket = existing["id"]
            inserted = db.execute(
                "INSERT OR IGNORE INTO warranty_slot_email_requests(ticket_id,request_hash) "
                "VALUES (?,?)", (ticket, request_hash),
            ).rowcount
            if not inserted or self._slot_email_request_already_visible(db, ticket, email):
                return ticket

            db.execute(
                "INSERT INTO ticket_messages(ticket_id,sender,body) VALUES (?,'CUSTOMER',?)",
                (ticket, body),
            )
            return ticket

    def warranty_case(self, owner, ticket):
        with closing(self.shop.connect()) as db:
            return db.execute(
                "SELECT ticket_id,owner,order_id,status,eligibility,expires_at,assigned_admin,"
                "supplier_reference,resolution,created_at,changed_at FROM warranty_cases "
                "WHERE owner=? AND ticket_id=?", (owner, ticket),
            ).fetchone()

    def transition_warranty(self, ticket, new_state, actor, reason, *, locale="vi"):
        if (not isinstance(new_state, str) or not isinstance(reason, str)
                or not 1 <= len(reason.strip()) <= 300 or type(actor) is not int):
            raise ValueError("Trạng thái hoặc lý do cập nhật bảo hành không hợp lệ.")
        terminal = new_state in ("REJECTED", "RESOLVED", "CLOSED")
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            case = db.execute("SELECT * FROM warranty_cases WHERE ticket_id=?", (ticket,)).fetchone()
            if case is None:
                raise ValueError("Không tìm thấy hồ sơ bảo hành.")
            old = case["status"]
            if new_state not in self.WARRANTY_TRANSITIONS.get(old, set()):
                raise ValueError("Chuyển trạng thái bảo hành không được phép.")
            if case["eligibility"] == "ELIGIBLE" and case["expires_at"]:
                from datetime import datetime, timezone
                try:
                    expiry = datetime.fromisoformat(case["expires_at"].replace("Z", "+00:00"))
                    if expiry.tzinfo is None:
                        expiry = expiry.replace(tzinfo=timezone.utc)
                except ValueError:
                    expiry = None
                if expiry is not None and expiry <= datetime.now(timezone.utc):
                    db.execute("UPDATE warranty_cases SET eligibility='EXPIRED',changed_at=CURRENT_TIMESTAMP "
                               "WHERE ticket_id=?", (ticket,))
                    db.execute(
                        "INSERT INTO warranty_events(ticket_id,actor,event,old_state,new_state,reason) "
                        "VALUES (?,?,'ELIGIBILITY','ELIGIBLE','EXPIRED','Recorded warranty expiry elapsed')",
                        (ticket, actor),
                    )
                    case = db.execute("SELECT * FROM warranty_cases WHERE ticket_id=?", (ticket,)).fetchone()
            if old in ("REJECTED", "RESOLVED", "CLOSED") and new_state == "OPEN":
                other_open = db.execute(
                    "SELECT 1 FROM tickets WHERE order_id=? AND status='OPEN' AND id<>?",
                    (case["order_id"], ticket),
                ).fetchone()
                if other_open:
                    raise ValueError("Đơn hàng đã có một yêu cầu bảo hành đang mở.")
            if new_state in ("APPROVED", "REPLACEMENT_PENDING", "REFUND_PENDING") and case["eligibility"] == "EXPIRED":
                # Preserve the elapsed-expiry event even though approval is rejected.
                db.commit()
                raise ValueError("Đơn đã hết hạn bảo hành theo chính sách đã ghi.")
            closed = "CLOSED" if terminal else "OPEN"
            db.execute(
                "UPDATE warranty_cases SET status=?,resolution=?,changed_at=CURRENT_TIMESTAMP WHERE ticket_id=?",
                (new_state, reason.strip() if terminal else case["resolution"], ticket),
            )
            db.execute(
                "UPDATE tickets SET status=?,resolution=? WHERE id=?",
                (closed, reason.strip() if terminal else None, ticket),
            )
            db.execute(
                "INSERT INTO warranty_events(ticket_id,actor,event,old_state,new_state,reason) "
                "VALUES (?,?,'STATUS',?,?,?)", (ticket, actor, old, new_state, reason.strip()),
            )
            notification = tr(
                locale,
                f"Cập nhật bảo hành #{ticket}: {new_state}.",
                f"Warranty case #{ticket} updated: {new_state}.",
            )
            db.execute(
                "INSERT INTO warranty_notifications(ticket_id,owner,text) VALUES (?,?,?)",
                (ticket, case["owner"], notification),
            )
            return new_state

    def assign_warranty(self, ticket, admin_id, actor, reason):
        if (type(admin_id) is not int or not 0 < admin_id < 2**63
                or type(actor) is not int or not isinstance(reason, str)
                or not 1 <= len(reason.strip()) <= 200):
            raise ValueError("Người phụ trách hoặc ghi chú không hợp lệ.")
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            case = db.execute("SELECT assigned_admin FROM warranty_cases WHERE ticket_id=?", (ticket,)).fetchone()
            if case is None:
                raise ValueError("Không tìm thấy hồ sơ bảo hành.")
            db.execute("UPDATE warranty_cases SET assigned_admin=?,changed_at=CURRENT_TIMESTAMP WHERE ticket_id=?",
                       (admin_id, ticket))
            db.execute(
                "INSERT INTO warranty_events(ticket_id,actor,event,reason) VALUES (?,?,'ASSIGN',?)",
                (ticket, actor, reason.strip()),
            )
            return admin_id

    def set_warranty_supplier_reference(self, ticket, supplier_reference, actor, evidence):
        if (type(ticket) is not int or ticket <= 0 or type(actor) is not int
                or not isinstance(supplier_reference, str)
                or not 1 <= len(supplier_reference.strip()) <= 160
                or any(ord(char) < 32 for char in supplier_reference)
                or not isinstance(evidence, str) or not 1 <= len(evidence.strip()) <= 200):
            raise ValueError("Tham chiếu nhà cung cấp hoặc bằng chứng không hợp lệ.")
        supplier_reference = supplier_reference.strip()
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            case = db.execute("SELECT supplier_reference FROM warranty_cases WHERE ticket_id=?", (ticket,)).fetchone()
            if case is None:
                raise ValueError("Không tìm thấy hồ sơ bảo hành.")
            if case["supplier_reference"] == supplier_reference:
                return False
            db.execute("UPDATE warranty_cases SET supplier_reference=?,changed_at=CURRENT_TIMESTAMP "
                       "WHERE ticket_id=?", (supplier_reference, ticket))
            db.execute("INSERT INTO warranty_supplier_reference_events "
                       "(ticket_id,actor,supplier_reference,evidence) VALUES (?,?,?,?)",
                       (ticket, actor, supplier_reference, evidence.strip()))
            return True

    def warranty_supplier_reference_history(self, ticket, *, limit=50):
        with closing(self.shop.connect()) as db:
            return db.execute(
                "SELECT actor,supplier_reference,evidence,created_at FROM warranty_supplier_reference_events "
                "WHERE ticket_id=? ORDER BY id DESC LIMIT ?", (ticket, min(max(int(limit), 1), 100)),
            ).fetchall()

    def set_warranty_expiry(self, ticket, expires_at, actor, reason):
        if not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 200:
            raise ValueError("Ghi chú chính sách hết hạn là bắt buộc.")
        normalized = None
        eligibility = "UNKNOWN"
        if expires_at:
            from datetime import datetime, timezone
            if not isinstance(expires_at, str):
                raise ValueError("Hạn bảo hành phải là ISO-8601 có múi giờ.")
            try:
                value = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
                if value.tzinfo is None:
                    raise ValueError
                value = value.astimezone(timezone.utc)
                normalized = value.isoformat(timespec="seconds")
                eligibility = "EXPIRED" if value <= datetime.now(timezone.utc) else "ELIGIBLE"
            except ValueError:
                raise ValueError("Hạn bảo hành phải là ISO-8601 có múi giờ.") from None
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            case = db.execute("SELECT expires_at,eligibility FROM warranty_cases WHERE ticket_id=?", (ticket,)).fetchone()
            if case is None:
                raise ValueError("Không tìm thấy hồ sơ bảo hành.")
            db.execute(
                "UPDATE warranty_cases SET expires_at=?,eligibility=?,changed_at=CURRENT_TIMESTAMP WHERE ticket_id=?",
                (normalized, eligibility, ticket),
            )
            db.execute(
                "INSERT INTO warranty_events(ticket_id,actor,event,old_state,new_state,reason) "
                "VALUES (?,?,'ELIGIBILITY',?,?,?)",
                (ticket, actor, case["eligibility"], eligibility, reason.strip()),
            )
            return eligibility

    def warranty_history(self, owner, ticket, *, limit=50, include_reasons=False):
        with closing(self.shop.connect()) as db:
            return db.execute(
                "SELECT e.event,e.old_state,e.new_state,"
                "CASE WHEN ? THEN e.reason ELSE '' END AS reason,e.created_at FROM warranty_events e "
                "JOIN warranty_cases w ON w.ticket_id=e.ticket_id WHERE w.owner=? AND w.ticket_id=? "
                "ORDER BY e.id DESC LIMIT ?",
                (int(include_reasons), owner, ticket, min(max(int(limit), 1), 100)),
            ).fetchall()

    def deliver_warranty_notification(self, call):
        with self._active_notice_lock:
            active_ids = tuple(self._active_notice_ids)
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            stale_sql = (
                "UPDATE warranty_notifications SET state='NEEDS_REVIEW' WHERE state='SENDING' "
                "AND datetime(sending_at)<=datetime('now','-120 seconds')"
            )
            if active_ids:
                stale_sql += " AND id NOT IN (" + ",".join("?" for _ in active_ids) + ")"
            db.execute(stale_sql, active_ids)
            row = db.execute(
                "SELECT id,owner,text FROM warranty_notifications WHERE state='PENDING' ORDER BY id LIMIT 1"
            ).fetchone()
            if row is None:
                return False
            changed = db.execute(
                "UPDATE warranty_notifications SET state='SENDING',sending_at=CURRENT_TIMESTAMP,attempts=attempts+1 "
                "WHERE id=? AND state='PENDING'", (row["id"],),
            ).rowcount
            if changed != 1:
                return False
            notification = dict(row)
            with self._active_notice_lock:
                self._active_notice_ids.add(notification["id"])

        stop_heartbeat = Event()

        def heartbeat():
            while not stop_heartbeat.wait(10):
                try:
                    with closing(self.shop.connect()) as db, db:
                        db.execute(
                            "UPDATE warranty_notifications SET sending_at=CURRENT_TIMESTAMP "
                            "WHERE id=? AND state='SENDING'",
                            (notification["id"],),
                        )
                except Exception:
                    # The lease may expire if storage is unavailable; delivery remains
                    # NEEDS_REVIEW on an uncertain result and is never blindly retried.
                    return

        heartbeat_thread = Thread(target=heartbeat, name="warranty-notice-heartbeat", daemon=True)
        heartbeat_thread.start()
        try:
            call("sendMessage", chat_id=notification["owner"], text=notification["text"], protect_content=True)
        except Exception:
            with closing(self.shop.connect()) as db, db:
                db.execute(
                    "UPDATE warranty_notifications SET state='NEEDS_REVIEW',sending_at=NULL "
                    "WHERE id=? AND state='SENDING'",
                    (notification["id"],),
                )
            return False
        finally:
            stop_heartbeat.set()
            heartbeat_thread.join(timeout=1)
            with self._active_notice_lock:
                self._active_notice_ids.discard(notification["id"])
        with closing(self.shop.connect()) as db, db:
            db.execute(
                "UPDATE warranty_notifications SET state='SENT',sending_at=NULL WHERE id=? AND state='SENDING'",
                (notification["id"],),
            )
        return True

    def review_warranty_notification(self, notification_id, decision, evidence, actor):
        if (type(notification_id) is not int or notification_id <= 0
                or decision not in ("confirm_sent", "retry") or not isinstance(evidence, str)
                or not 1 <= len(evidence.strip()) <= 200 or type(actor) is not int):
            raise ValueError("Đối soát thông báo không hợp lệ.")
        with self._active_notice_lock:
            if notification_id in self._active_notice_ids:
                raise ValueError("Lệnh gửi thông báo vẫn đang chạy; chưa thể thử lại.")
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT state FROM warranty_notifications WHERE id=?", (notification_id,)).fetchone()
            if row is None or row["state"] != "NEEDS_REVIEW":
                raise ValueError("Thông báo không ở trạng thái cần đối soát.")
            state = "SENT" if decision == "confirm_sent" else "PENDING"
            db.execute(
                "UPDATE warranty_notifications SET state=?,sending_at=NULL WHERE id=? AND state='NEEDS_REVIEW'",
                (state, notification_id),
            )
            db.execute(
                "INSERT INTO warranty_notification_reviews(notification_id,actor,decision,evidence) VALUES (?,?,?,?)",
                (notification_id, actor, decision, evidence.strip()),
            )
            return state

    def warranty_notification_queue(self, limit=50):
        with closing(self.shop.connect()) as db:
            return db.execute(
                "SELECT n.id,n.ticket_id,n.owner,n.state,n.attempts,n.created_at "
                "FROM warranty_notifications n ORDER BY n.id DESC LIMIT ?",
                (min(max(int(limit), 1), 100),),
            ).fetchall()

    def list(self, owner):
        with closing(self.shop.connect()) as db:
            return db.execute(
                "SELECT id, order_id, status FROM tickets WHERE owner=? ORDER BY id DESC LIMIT 10",
                (owner,)
            ).fetchall()

    def warranties(self, owner, page):
        with closing(self.shop.connect()) as db:
            return db.execute(
                "SELECT t.id,t.order_id,t.status,w.status AS warranty_status,w.eligibility,w.expires_at "
                "FROM tickets t JOIN warranty_cases w ON w.ticket_id=t.id WHERE t.owner=? "
                "ORDER BY t.id DESC LIMIT 11 OFFSET ?", (owner, (page - 1) * 10)
            ).fetchall()

    def ticket(self, owner, ticket):
        with closing(self.shop.connect()) as db:
            return db.execute(
                "SELECT id,body,status,resolution FROM tickets WHERE owner=? AND id=?",
                (owner, ticket)
            ).fetchone()

    def messages(self, ticket, limit=50):
        limit = min(max(int(limit), 1), 50)
        with closing(self.shop.connect()) as db:
            return db.execute(
                "SELECT sender,body,created_at FROM ("
                "SELECT id,sender,body,created_at FROM ticket_messages WHERE ticket_id=? "
                "ORDER BY id DESC LIMIT ?) ORDER BY id", (ticket, limit)
            ).fetchall()

    def messages_for_tickets(self, tickets, *, per_ticket_limit=2, total_limit=200):
        ticket_ids = list(dict.fromkeys(int(ticket) for ticket in tickets))[:100]
        if not ticket_ids:
            return {}
        per_ticket_limit = min(max(int(per_ticket_limit), 1), 20)
        total_limit = min(max(int(total_limit), 1), 200)
        placeholders = ",".join("?" for _ in ticket_ids)
        with closing(self.shop.connect()) as db:
            rows = db.execute(
                "WITH ranked AS ("
                " SELECT ticket_id,sender,body,created_at,id,"
                " ROW_NUMBER() OVER (PARTITION BY ticket_id ORDER BY id DESC) AS position,"
                " COUNT(*) OVER (PARTITION BY ticket_id) AS message_count"
                " FROM ticket_messages WHERE ticket_id IN (" + placeholders + ")"
                "), limited AS ("
                " SELECT *,ROW_NUMBER() OVER (ORDER BY ticket_id DESC,id DESC) AS display_position"
                " FROM ranked WHERE position <= ?"
                ") SELECT ticket_id,sender,body,created_at,message_count"
                " FROM limited WHERE display_position <= ? ORDER BY ticket_id DESC,id",
                (*ticket_ids, per_ticket_limit, total_limit),
            ).fetchall()
        result = {ticket: {"messages": [], "total": 0} for ticket in ticket_ids}
        for row in rows:
            entry = result[row["ticket_id"]]
            entry["total"] = row["message_count"]
            entry["messages"].append(row)
        return result

    @staticmethod
    def validate_message(body):
        body = body.strip() if isinstance(body, str) else ""
        if not 1 <= len(body) <= 500:
            raise ValueError("Nội dung cần có từ 1 đến 500 ký tự.")
        return body

    def append_customer_message(self, owner, ticket, body):
        body = self.validate_message(body)
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT status FROM tickets WHERE id=? AND owner=?", (ticket, owner)
            ).fetchone()
            if row is None:
                return None
            if row["status"] != "OPEN":
                return False
            db.execute(
                "INSERT INTO ticket_messages(ticket_id,sender,body) VALUES (?,'CUSTOMER',?)",
                (ticket, body),
            )
            return True

    def append_admin_message(self, ticket, body, actor):
        body = self.validate_message(body)
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT status FROM tickets WHERE id=?", (ticket,)).fetchone()
            if row is None:
                return None
            if row["status"] != "OPEN":
                return False
            db.execute(
                "INSERT INTO ticket_messages(ticket_id,sender,body) VALUES (?,'ADMIN',?)",
                (ticket, body),
            )
            db.execute(
                "INSERT INTO admin_actions(actor,action,target) VALUES (?, 'reply_ticket', ?)",
                (actor, ticket),
            )
            return True


def customer_reply(care, owner, args, *, locale="vi"):
    match args:
        case ["API"] | ["/api"]:
            return tr(
                locale,
                "API đại lý BWD (MOCK)\n/api_register <tên đại lý> đăng ký. Sau khi được duyệt: /api_key tạo khóa; /api_key_rotate xoay khóa; /api_key_revoke thu hồi. Khóa chỉ hiện một lần, hết hạn sau 90 ngày.\nTài liệu API",
                "BWD reseller API (MOCK)\nUse /api_register <reseller name> to apply. After approval: /api_key creates a key; /api_key_rotate rotates it; /api_key_revoke revokes it. The key is shown once and expires after 90 days.\nAPI documentation",
            ) + ": https://github.com/052205001004/bot-telegram-s-n-ph-m-al/blob/main/docs/reseller-openapi.yaml"
        case ["/api_register", *words]:
            if not words:
                return tr(locale, "Dùng /api_register <tên đại lý>.", "Use /api_register <reseller name>.")
            from reseller import Resellers
            status = Resellers(care.shop).apply(owner, " ".join(words))
            return tr(
                locale,
                "Hồ sơ đại lý đang chờ quản trị viên duyệt." if status == "PENDING"
                else "Hồ sơ đại lý của bạn đã được duyệt." if status == "APPROVED"
                else "Hồ sơ đại lý đang tạm dừng.",
                "Your reseller application is awaiting admin approval." if status == "PENDING"
                else "Your reseller profile is approved." if status == "APPROVED"
                else "Your reseller profile is suspended.",
            )
        case ["/api_key"]:
            from reseller import Resellers
            try:
                token = Resellers(care.shop).create_profile_key(owner)
            except ValueError as error:
                return str(error) if locale != "en" else {
                    "Hồ sơ đại lý chưa được duyệt hoặc đang tạm dừng.": "Your reseller profile is not approved or is suspended.",
                    "Đại lý đã có khóa đang hoạt động; dùng /api_key_rotate.": "You already have an active key; use /api_key_rotate.",
                }.get(str(error), "Could not create an API key.")
            return tr(locale, f"Khóa API mới (chỉ hiển thị lần này):\n{token}",
                      f"New API key (shown only once):\n{token}")
        case ["/api_key_rotate"]:
            from reseller import Resellers
            try:
                token = Resellers(care.shop).rotate_profile_key(owner)
            except ValueError:
                return tr(locale, "Không thể xoay khóa; kiểm tra trạng thái hồ sơ và khóa hiện tại.",
                          "Cannot rotate the key; check profile approval and active key status.")
            return tr(locale, f"Khóa API đã xoay (chỉ hiển thị lần này):\n{token}",
                      f"API key rotated (shown only once):\n{token}")
        case ["/api_key_revoke"]:
            from reseller import Resellers
            revoked = Resellers(care.shop).revoke_profile_key(owner)
            return tr(locale, "Đã thu hồi khóa API." if revoked else "Không có khóa đang hoạt động.",
                      "API key revoked." if revoked else "No active API key.")
        case ["/account"] | ["Tài", "khoản"]:
            joined = care.register(owner)
            with closing(care.shop.connect()) as db:
                count = db.execute("SELECT COUNT(*) FROM orders WHERE owner=?", (owner,)).fetchone()[0]
                paid_vnd = db.execute(
                    "SELECT COALESCE(SUM(o.total),0) FROM orders o "
                    "JOIN mock_payments p ON p.order_id=o.id WHERE o.owner=?", (owner,)
                ).fetchone()[0]
                tables = {row[0] for row in db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )}
                paid_xtr = 0
                if "stars_invoices" in tables:
                    refund_filter = (
                        "AND NOT EXISTS (SELECT 1 FROM stars_refunds r "
                        "WHERE r.order_id=i.order_id AND r.state='REFUNDED')"
                        if "stars_refunds" in tables else ""
                    )
                    paid_xtr = db.execute(
                        "SELECT COALESCE(SUM(i.amount),0) FROM stars_invoices i "
                        "JOIN orders o ON o.id=i.order_id "
                        "WHERE o.owner=? AND i.charge_id IS NOT NULL " + refund_filter,
                        (owner,),
                    ).fetchone()[0]
            return tr(
                locale,
                f"Tài khoản BWD #{owner}\nNgày đăng ký (UTC): {joined}\nSố đơn đã tạo: {count}\n"
                f"Đã thanh toán: {paid_vnd:,} VND · {paid_xtr:,} XTR\nXem /orders hoặc /wallet.",
                f"BWD account #{owner}\nJoined (UTC): {joined}\nOrders placed: {count}\n"
                f"Paid: {paid_vnd:,} VND · {paid_xtr:,} XTR\nSee /orders or /wallet.",
            )
        case ["Hỗ", "trợ"] | ["/support"] | ["/paysupport"]:
            return tr(locale, "Xem hướng dẫn bằng /faq. Gửi yêu cầu bằng /support <mô tả>; "
                      "xem trạng thái bằng /tickets.",
                      "See /faq for help. Open a ticket with /support <description>; "
                      "check its status with /tickets.")
        case ["/faq"] | ["FAQ"] | ["Câu", "hỏi", "thường", "gặp"]:
            return tr(
                locale,
                "Hỏi đáp BWD\n"
                "• Mua hàng: /catalog, chọn sản phẩm rồi dùng nút mua hoặc /cart.\n"
                "• Xem đơn: /orders; xem chi tiết: /order <mã>.\n"
                "• MOCK không thu tiền thật. Hóa đơn Stars chỉ hoạt động trong chế độ Stars được cấu hình.\n"
                "• Hỗ trợ thanh toán: /paysupport <mô tả>; cần trợ giúp chung: /support <mô tả>.\n"
                "• Báo lỗi đơn đã giao của bạn: /warranty <mã đơn> <mô tả>.\n"
                "• Hỗ trợ: /support <mô tả>; xem ticket: /ticket <mã>; phản hồi: /ticket_reply <mã> <nội dung>.\n"
                "• Xuất CSV/XLSX có từ 11 đơn: /orders_export [csv|xlsx].",
                "BWD FAQ\n"
                "• Shop: open /catalog, choose a product, then use its buy button or /cart.\n"
                "• Orders: /orders; view one order: /order <ID>.\n"
                "• MOCK never charges real money. Stars invoices run only in a configured Stars mode.\n"
                "• Payment help: /paysupport <description>; general support: /support <description>.\n"
                "• Report an issue with your delivered order: /warranty <order ID> <description>.\n"
                "• Support: /support <description>; view a ticket: /ticket <ID>; reply: /ticket_reply <ID> <message>.\n"
                "• Export CSV/XLSX after 11 orders: /orders_export [csv|xlsx].",
            )
        case ["/support", *words] | ["/paysupport", *words]:
            ticket = care.create(owner, " ".join(words))
            return tr(locale, f"Yêu cầu hỗ trợ #{ticket} đang mở.", f"Support ticket #{ticket} is open.")
        case ["Bảo", "hành"] | ["/warranty"]:
            return tr(locale, "Lấy mã đơn đã giao từ /orders rồi báo lỗi bằng /warranty <mã đơn> <mô tả>.\n"
                      "Yêu cầu đổi email slot cần quản trị viên kiểm tra: /warranty_email <mã đơn> <email>. "
                      "Yêu cầu được xem xét thủ công; BWD không đổi email tại nhà cung cấp. "
                      "Xem lịch sử bằng /warranty_history.",
                      "Find a delivered order in /orders, then report a problem with /warranty <order ID> <description>.\n"
                      "Request a slot email change for manual review with /warranty_email <order ID> <email>. "
                      "BWD does not change the provider account. View history with /warranty_history.")
        case ["/warranty_email", *params]:
            if (len(params) != 2 or not params[0] or len(params[0]) > 128
                    or any(ord(character) < 32 for character in params[0])):
                return tr(locale, "Dùng /warranty_email <mã đơn> <email>.",
                          "Use /warranty_email <order ID> <email>.")
            ticket = care.create_slot_email_change(owner, params[0], params[1], locale=locale)
            return tr(
                locale,
                f"Yêu cầu đổi email slot #{ticket} đã được gửi để quản trị viên xem xét. "
                "Email tại nhà cung cấp chưa thay đổi.",
                f"Slot email request #{ticket} was submitted for admin review. "
                "The provider email has not changed.",
            )
        case ["/warranty_history", *params]:
            if params and (len(params) != 1 or not params[0].isascii() or not params[0].isdigit()
                           or len(params[0]) > 8 or int(params[0]) == 0):
                return tr(locale, "Dùng /warranty_history <trang>.", "Use /warranty_history <page>.")
            page = int(params[0]) if params else 1
            rows = care.warranties(owner, page)
            lines = [f"#{r['id']} · {r['order_id']} · {warranty_state_label(r['warranty_status'], locale)} · "
                     f"{warranty_eligibility_label(r['eligibility'], locale)}"
                     for r in rows[:10]]
            if not lines:
                return tr(locale, "Trang này chưa có yêu cầu bảo hành.", "There are no warranty requests on this page.")
            lines.append(tr(locale, "Xem phản hồi bằng /ticket <mã yêu cầu>.", "View a reply with /ticket <ticket ID>."))
            if len(rows) > 10:
                lines.append(f"/warranty_history {page + 1}")
            return "\n".join(lines)
        case ["/ticket", *params]:
            if len(params) != 1 or not params[0].isascii() or not params[0].isdigit() or len(params[0]) > 18:
                return tr(locale, "Dùng /ticket <mã yêu cầu>.", "Use /ticket <ticket ID>.")
            ticket = care.ticket(owner, int(params[0]))
            if not ticket:
                return tr(locale, "Không tìm thấy yêu cầu của bạn.", "Your ticket could not be found.")
            lines = [f"#{ticket['id']} · {ticket_status(ticket['status'], locale)}", ticket['body']]
            case = care.warranty_case(owner, int(params[0]))
            if case:
                lines.append(tr(locale, "Bảo hành", "Warranty") + f" · {warranty_state_label(case['status'], locale)} · "
                             f"{warranty_eligibility_label(case['eligibility'], locale)}")
                if case["expires_at"]:
                    lines.append(tr(locale, "Hết hạn", "Expires") + f" · {case['expires_at']}")
                events = care.warranty_history(owner, int(params[0]), limit=10)
                lines.extend(
                    f"{event['created_at']} · {warranty_state_label(event['new_state'], locale)}"
                    for event in reversed(events) if event["new_state"]
                )
            if ticket['resolution']:
                lines.append(tr(locale, "Phản hồi", "Reply") + " · " + ticket['resolution'])
            messages = care.messages(ticket['id'], limit=6)
            if len(messages) > 5:
                lines.append(tr(locale, "Hiển thị 5 phản hồi mới nhất; còn phản hồi cũ hơn.",
                                "Showing the 5 latest replies; older replies are omitted."))
                messages = messages[-5:]
            for message in messages:
                label = tr(locale, "Quản trị" if message["sender"] == "ADMIN" else "Bạn",
                           "Admin" if message["sender"] == "ADMIN" else "You")
                lines.append(f"{label} · {message['created_at']}\n{message['body']}")
            return "\n".join(lines)
        case ["/ticket_reply", *params]:
            if (len(params) < 2 or not params[0].isascii() or not params[0].isdigit()
                    or len(params[0]) > 18 or int(params[0]) == 0):
                return tr(locale, "Dùng /ticket_reply <mã yêu cầu> <nội dung>.",
                          "Use /ticket_reply <ticket ID> <message>.")
            ticket = care.ticket(owner, int(params[0]))
            if not ticket:
                return tr(locale, "Không tìm thấy yêu cầu của bạn.", "Your ticket could not be found.")
            if ticket["status"] != "OPEN":
                return tr(locale, "Yêu cầu đã đóng, không thể gửi phản hồi.",
                          "This ticket is closed; replies are unavailable.")
            try:
                result = care.append_customer_message(owner, int(params[0]), " ".join(params[1:]))
            except ValueError:
                return tr(locale, "Nội dung cần có từ 1 đến 500 ký tự.",
                          "Message must be 1 to 500 characters.")
            if result is None:
                return tr(locale, "Không tìm thấy yêu cầu của bạn.", "Your ticket could not be found.")
            if result is False:
                return tr(locale, "Yêu cầu đã đóng, không thể gửi phản hồi.",
                          "This ticket is closed; replies are unavailable.")
            return tr(locale, f"Đã gửi phản hồi cho yêu cầu #{params[0]}.",
                      f"Reply sent for ticket #{params[0]}.")
        case ["/warranty", order, *words]:
            ticket = care.create(owner, " ".join(words), order)
            return tr(locale, f"Yêu cầu bảo hành #{ticket} đang mở.", f"Warranty ticket #{ticket} is open.")
        case ["/tickets"]:
            labels = {
                "warranty": tr(locale, "Bảo hành", "Warranty"),
                "support": tr(locale, "Hỗ trợ", "Support"),
            }
            return "\n".join(
                f"#{t['id']} · {labels['warranty' if t['order_id'] else 'support']} · {ticket_status(t['status'], locale)}"
                for t in care.list(owner)
            ) or tr(locale, "Bạn chưa gửi yêu cầu nào.", "You have not opened any tickets.")
        case _:
            return None


def ticket_status(status, locale):
    return tr(locale, "Đang mở", "Open") if status == "OPEN" else tr(locale, "Đã đóng", "Closed")


def warranty_state_label(status, locale):
    labels = {
        "OPEN": ("Mới mở", "Open"), "IN_REVIEW": ("Đang xem xét", "In review"),
        "WAITING_CUSTOMER": ("Chờ khách hàng", "Waiting for customer"),
        "WAITING_SUPPLIER": ("Chờ nhà cung cấp", "Waiting for supplier"),
        "APPROVED": ("Được chấp thuận", "Approved"), "REJECTED": ("Từ chối", "Rejected"),
        "REPLACEMENT_PENDING": ("Chờ thay thế thủ công", "Manual replacement pending"),
        "REFUND_PENDING": ("Chờ hoàn tiền thủ công", "Manual refund pending"),
        "RESOLVED": ("Đã xử lý", "Resolved"), "CLOSED": ("Đã đóng", "Closed"),
    }
    return tr(locale, *labels.get(status, ("Chưa rõ", "Unknown")))


def warranty_eligibility_label(status, locale):
    labels = {"UNKNOWN": ("Chưa xác định", "Unknown"), "ELIGIBLE": ("Còn hạn", "Eligible"),
              "EXPIRED": ("Hết hạn", "Expired")}
    return tr(locale, *labels.get(status, ("Chưa xác định", "Unknown")))
