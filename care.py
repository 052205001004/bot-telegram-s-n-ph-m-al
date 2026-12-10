from contextlib import closing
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
            """)), ("ALTER TABLE tickets ADD COLUMN resolution TEXT",)))

    def register(self, owner):
        with closing(self.shop.connect()) as db, db:
            db.execute("INSERT OR IGNORE INTO customers(id) VALUES (?)", (owner,))
            return db.execute("SELECT joined_at FROM customers WHERE id=?", (owner,)).fetchone()[0]

    def create(self, owner, body, order_id=None):
        body = body.strip()
        if not 1 <= len(body) <= 500:
            raise ValueError("Mô tả cần có từ 1 đến 500 ký tự.")
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT OR IGNORE INTO customers(id) VALUES (?)", (owner,))
            if order_id is not None:
                eligible = db.execute(
                    "SELECT 1 FROM orders WHERE id=? AND owner=? AND delivery IS NOT NULL",
                    (order_id, owner)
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
                if not eligible:
                    raise ValueError("Không tìm thấy đơn đã giao của bạn.")
                existing = db.execute(
                    "SELECT id FROM tickets WHERE order_id=? AND owner=? AND status='OPEN'",
                    (order_id, owner)
                ).fetchone()
                if existing:
                    return existing[0]
            return db.execute(
                "INSERT INTO tickets(owner, order_id, body) VALUES (?, ?, ?)",
                (owner, order_id, body)
            ).lastrowid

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
            return tr(locale, "Gửi yêu cầu bằng /support <mô tả>. Xem trạng thái bằng /tickets.",
                      "Open a ticket with /support <description>. Check its status with /tickets.")
        case ["/support", *words]:
            ticket = care.create(owner, " ".join(words))
            return tr(locale, f"Yêu cầu hỗ trợ #{ticket} đang mở.", f"Support ticket #{ticket} is open.")
        case ["Bảo", "hành"] | ["/warranty"]:
            return tr(locale, "Lấy mã đơn đã giao từ /orders rồi báo lỗi bằng /warranty <mã đơn> <mô tả>.\n"
                      "Xem lịch sử bằng /warranty_history. BWD hiện chưa hỗ trợ đổi email cho slot.",
                      "Find a delivered order in /orders, then report a problem with /warranty <order ID> <description>.\n"
                      "View your warranty requests with /warranty_history. Slot email changes are currently unavailable.")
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
            return "\n".join(lines)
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
