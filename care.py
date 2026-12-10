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
            """)),))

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
            return tr(
                locale,
                f"Tài khoản BWD #{owner}\nNgày đăng ký (UTC): {joined}\nSố đơn đã tạo: {count}\nXem /orders hoặc /wallet.",
                f"BWD account #{owner}\nJoined (UTC): {joined}\nOrders placed: {count}\nSee /orders or /wallet.",
            )
        case ["Hỗ", "trợ"] | ["/support"]:
            return tr(locale, "Gửi yêu cầu bằng /support <mô tả>. Xem trạng thái bằng /tickets.",
                      "Open a ticket with /support <description>. Check its status with /tickets.")
        case ["/support", *words]:
            ticket = care.create(owner, " ".join(words))
            return tr(locale, f"Yêu cầu hỗ trợ #{ticket} đang mở.", f"Support ticket #{ticket} is open.")
        case ["Bảo", "hành"] | ["/warranty"]:
            return tr(locale, "Lấy mã đơn đã giao từ /orders rồi dùng /warranty <mã đơn> <mô tả>.",
                      "Find a delivered order in /orders, then use /warranty <order ID> <description>.")
        case ["/warranty", order, *words]:
            ticket = care.create(owner, " ".join(words), order)
            return tr(locale, f"Yêu cầu bảo hành #{ticket} đang mở.", f"Warranty ticket #{ticket} is open.")
        case ["/tickets"]:
            labels = {
                "warranty": tr(locale, "Bảo hành", "Warranty"),
                "support": tr(locale, "Hỗ trợ", "Support"),
                "OPEN": tr(locale, "Đang mở", "Open"),
                "CLOSED": tr(locale, "Đã đóng", "Closed"),
            }
            return "\n".join(
                f"#{t['id']} · {labels['warranty' if t['order_id'] else 'support']} · {labels[t['status']]}"
                for t in care.list(owner)
            ) or tr(locale, "Bạn chưa gửi yêu cầu nào.", "You have not opened any tickets.")
        case _:
            return None
