from contextlib import closing
from hashlib import sha256
from schema import migrate, statements
from bot_locale import tr


class CustomerCare:
    def __init__(self, shop):
        self.shop = shop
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
            )))

    def register(self, owner):
        with closing(self.shop.connect()) as db, db:
            db.execute("INSERT OR IGNORE INTO customers(id) VALUES (?)", (owner,))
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
            return db.execute(
                "INSERT INTO tickets(owner, order_id, body) VALUES (?, ?, ?)",
                (owner, order_id, body)
            ).lastrowid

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

    def list(self, owner):
        with closing(self.shop.connect()) as db:
            return db.execute(
                "SELECT id, order_id, status FROM tickets WHERE owner=? ORDER BY id DESC LIMIT 10",
                (owner,)
            ).fetchall()

    def warranties(self, owner, page):
        with closing(self.shop.connect()) as db:
            return db.execute(
                "SELECT id,order_id,status FROM tickets WHERE owner=? AND order_id IS NOT NULL "
                "ORDER BY id DESC LIMIT 11 OFFSET ?", (owner, (page - 1) * 10)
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
                locale, "API đại lý BWD · Liên hệ qua /support để yêu cầu cấp khóa.\nHợp đồng API",
                "BWD reseller API · Request an API key with /support.\nAPI contract",
            ) + ": https://github.com/052205001004/bot-telegram-s-n-ph-m-al/blob/main/docs/reseller-openapi.yaml"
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
        case ["Hỗ", "trợ"] | ["/support"]:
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
                "• Báo lỗi đơn đã giao của bạn: /warranty <mã đơn> <mô tả>.\n"
                "• Hỗ trợ: /support <mô tả>; xem ticket: /ticket <mã>; phản hồi: /ticket_reply <mã> <nội dung>.\n"
                "• Xuất CSV có từ 11 đơn: /orders_export.",
                "BWD FAQ\n"
                "• Shop: open /catalog, choose a product, then use its buy button or /cart.\n"
                "• Orders: /orders; view one order: /order <ID>.\n"
                "• MOCK never charges real money. Stars invoices run only in a configured Stars mode.\n"
                "• Report an issue with your delivered order: /warranty <order ID> <description>.\n"
                "• Support: /support <description>; view a ticket: /ticket <ID>; reply: /ticket_reply <ID> <message>.\n"
                "• Export CSV after 11 orders: /orders_export.",
            )
        case ["/support", *words]:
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
            lines = [f"#{r['id']} · {r['order_id']} · {ticket_status(r['status'], locale)}"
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
