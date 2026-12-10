"""SQLite restock events and a persistent opt-in notification inbox."""

from contextlib import closing

from bot_locale import tr
from shop import Shop
from schema import migrate, statements


RESTOCK_SCHEMA = """
CREATE TABLE IF NOT EXISTS restock_subscriptions (
    owner INTEGER NOT NULL CHECK(owner > 0),
    product INTEGER NOT NULL REFERENCES products(id),
    PRIMARY KEY (owner, product)
);
CREATE INDEX IF NOT EXISTS restock_subscriptions_product
    ON restock_subscriptions(product);
CREATE TABLE IF NOT EXISTS restock_events (
    id INTEGER PRIMARY KEY,
    product INTEGER NOT NULL,
    name TEXT NOT NULL,
    added INTEGER NOT NULL CHECK(added > 0),
    stock INTEGER NOT NULL CHECK(stock >= added),
    cost INTEGER NOT NULL CHECK(cost >= 0),
    occurred_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS restock_inbox (
    event INTEGER NOT NULL REFERENCES restock_events(id),
    owner INTEGER NOT NULL,
    read_at TEXT,
    PRIMARY KEY (owner, event)
);
CREATE TRIGGER IF NOT EXISTS products_restock
AFTER UPDATE OF stock ON products
WHEN NEW.stock > OLD.stock
BEGIN
    INSERT INTO restock_events(product, name, added, stock, cost)
    VALUES (NEW.id, NEW.name, NEW.stock - OLD.stock, NEW.stock, NEW.cost);
    INSERT INTO restock_inbox(event, owner)
    SELECT last_insert_rowid(), owner FROM restock_subscriptions
    WHERE product = NEW.id;
END;
"""

RESTOCK_CALLBACK_SCHEMA = """
CREATE TABLE restock_callback_actions (
    owner INTEGER NOT NULL,
    message_id INTEGER NOT NULL,
    product INTEGER NOT NULL,
    state TEXT NOT NULL CHECK(state IN ('PROCESSING','CREATED','FAILED')),
    response TEXT,
    invoice TEXT,
    PRIMARY KEY(owner,message_id,product)
);
"""

STALE_WORK_SECONDS = 60
LEGACY_CALLBACK_REVIEW = "legacy:needs-review"


class Restock:
    def sql(self, statement):
        return statement

    def __init__(self, shop: Shop):
        self.shop = shop
        self.checkout = getattr(self, "checkout", True)
        migrate(shop.path, self.sql("restock_schema"), (tuple(statements(self.sql(RESTOCK_SCHEMA))),))
        migrate(shop.path, self.sql("restock_delivery"), (
            tuple(self.sql(stmt) for stmt in (
                """ALTER TABLE restock_inbox ADD COLUMN send_state TEXT NOT NULL DEFAULT 'PENDING'
                   CHECK(send_state IN ('PENDING','SENDING','SENT','NEEDS_REVIEW','CANCELED'))""",
                "CREATE INDEX restock_pending ON restock_inbox(send_state, event, owner)",
            )),
            tuple(self.sql(stmt) for stmt in (
                "ALTER TABLE restock_inbox ADD COLUMN sending_at TEXT",
                "UPDATE restock_inbox SET sending_at=datetime('now','-61 seconds') WHERE send_state='SENDING'",
            )),
            tuple(statements(self.sql("""
                CREATE TABLE restock_delivery_reviews (
                    id INTEGER PRIMARY KEY,
                    owner INTEGER NOT NULL,
                    event INTEGER NOT NULL,
                    decision TEXT NOT NULL CHECK(decision IN ('confirm-sent','retry')),
                    evidence TEXT NOT NULL,
                    actor INTEGER NOT NULL,
                    reviewed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE INDEX restock_reviews_recent ON restock_delivery_reviews(reviewed_at,id);
            """))),
        ))
        migrate(shop.path, self.sql("restock_callback_actions"),
                (tuple(statements(self.sql(RESTOCK_CALLBACK_SCHEMA))), (
                    self.sql("ALTER TABLE restock_callback_actions ADD COLUMN processing_at TEXT"),
                    self.sql("UPDATE restock_callback_actions SET state='FAILED',"
                             "response='legacy:needs-review',processing_at=NULL "
                             "WHERE state='PROCESSING'"),
                )))

    def subscribe(self, owner: int, product: int) -> None:
        with closing(self.shop.connect()) as db, db:
            db.execute(self.sql("BEGIN IMMEDIATE"))
            if db.execute(self.sql("SELECT 1 FROM products WHERE id=?"), (product,)).fetchone() is None:
                raise ValueError("Không tìm thấy sản phẩm.")
            db.execute(self.sql("INSERT OR IGNORE INTO restock_subscriptions VALUES (?, ?)"), (owner, product)
            )

    def unsubscribe(self, owner: int, product: int) -> None:
        with closing(self.shop.connect()) as db, db:
            db.execute(self.sql("DELETE FROM restock_subscriptions WHERE owner=? AND product=?"), (owner, product)
            )

            db.execute(self.sql("UPDATE restock_inbox SET send_state='CANCELED' WHERE owner=? "
                "AND send_state='PENDING' AND event IN (SELECT id FROM restock_events WHERE product=?)"),
                (owner, product),
            )

    def deliver_one(self, send):
        with closing(self.shop.connect()) as db, db:
            db.execute(self.sql("BEGIN IMMEDIATE"))
            db.execute(self.sql(
                "UPDATE restock_inbox SET send_state='NEEDS_REVIEW',sending_at=NULL "
                "WHERE send_state='SENDING' AND (sending_at IS NULL OR "
                "sending_at <= datetime('now',?))"
            ), (f"-{STALE_WORK_SECONDS} seconds",))
            job = db.execute(self.sql("""
                SELECT e.*, i.owner FROM restock_inbox i JOIN restock_events e ON e.id=i.event
                JOIN restock_subscriptions s ON s.owner=i.owner AND s.product=e.product
                WHERE i.send_state='PENDING' AND i.read_at IS NULL
                ORDER BY i.event, i.owner LIMIT 1
            """)).fetchone()
            if job is None:
                return False
            db.execute(self.sql("UPDATE restock_inbox SET send_state='SENDING',sending_at=CURRENT_TIMESTAMP "
                                "WHERE owner=? AND event=? AND send_state='PENDING'"),
                       (job["owner"], job["id"]))
        try:
            locale = self.shop.languages.get(job["owner"])
            message = {"chat_id": job["owner"], "text": self.format_event(job, locale)}
            if self.checkout:
                message["reply_markup"] = {"inline_keyboard": [[{
                    "text": tr(locale, "🛒 Mua ngay", "🛒 Buy now"),
                    "callback_data": f"restock_buy:{job['product']}",
                }]]}
            send("sendMessage", **message)
        except OSError:
            result = "NEEDS_REVIEW"
        else:
            result = "SENT"
        with closing(self.shop.connect()) as db, db:
            db.execute(self.sql("UPDATE restock_inbox SET send_state=?,sending_at=NULL "
                                "WHERE owner=? AND event=? AND send_state='SENDING'"),
                       (result, job["owner"], job["id"]))
        return result == "SENT"

    def review_delivery(self, owner, event, action, evidence, *, actor=0):
        if (action not in ("confirm-sent", "retry") or not isinstance(evidence, str)
                or not 1 <= len(evidence.strip()) <= 200):
            raise ValueError("Cần kết quả đối soát và ghi chú từ 1 đến 200 ký tự.")
        with closing(self.shop.connect()) as db, db:
            db.execute(self.sql("BEGIN IMMEDIATE"))
            row = db.execute(self.sql(
                "SELECT send_state FROM restock_inbox WHERE owner=? AND event=?"
            ), (owner, event)).fetchone()
            if row is None or row["send_state"] != "NEEDS_REVIEW":
                raise ValueError("Thông báo không ở trạng thái cần đối soát.")
            if action == "retry" and db.execute(self.sql(
                "SELECT 1 FROM restock_inbox i JOIN restock_events e ON e.id=i.event "
                "JOIN restock_subscriptions s ON s.owner=i.owner AND s.product=e.product "
                "WHERE i.owner=? AND i.event=?"
            ), (owner, event)).fetchone() is None:
                raise ValueError("Khách hàng hiện không đăng ký nhận thông báo này.")
            state = "SENT" if action == "confirm-sent" else "PENDING"
            updated = db.execute(self.sql(
                "UPDATE restock_inbox SET send_state=?,sending_at=NULL,"
                "read_at=CASE WHEN ?='PENDING' THEN NULL ELSE read_at END "
                "WHERE owner=? AND event=? AND send_state='NEEDS_REVIEW'"
            ), (state, state, owner, event))
            if updated.rowcount != 1:
                raise ValueError("Thông báo vừa được xử lý ở nơi khác.")
            db.execute(self.sql(
                "INSERT INTO restock_delivery_reviews(owner,event,decision,evidence,actor) "
                "VALUES (?,?,?,?,?)"
            ), (owner, event, action, evidence.strip(), actor))
            return state

    def claim_callback(self, owner, message_id, product):
        with closing(self.shop.connect()) as db, db:
            db.execute(self.sql("BEGIN IMMEDIATE"))
            inserted = db.execute(self.sql("""
                INSERT OR IGNORE INTO restock_callback_actions(owner,message_id,product,state,processing_at)
                VALUES (?, ?, ?, 'PROCESSING',CURRENT_TIMESTAMP)
            """), (owner, message_id, product))
            row = db.execute(self.sql("""
                SELECT state,response,invoice,processing_at FROM restock_callback_actions
                WHERE owner=? AND message_id=? AND product=?
            """), (owner, message_id, product)).fetchone()
            if inserted.rowcount == 1:
                return True, row
            if row["state"] == "PROCESSING":
                recovered = db.execute(self.sql(
                    "UPDATE restock_callback_actions SET processing_at=CURRENT_TIMESTAMP "
                    "WHERE owner=? AND message_id=? AND product=? AND state='PROCESSING' "
                    "AND (processing_at IS NULL OR processing_at <= datetime('now',?))"
                ), (owner, message_id, product, f"-{STALE_WORK_SECONDS} seconds"))
                if recovered.rowcount == 1:
                    row = db.execute(self.sql("""
                        SELECT state,response,invoice,processing_at FROM restock_callback_actions
                        WHERE owner=? AND message_id=? AND product=?
                    """), (owner, message_id, product)).fetchone()
                    return True, row
            return False, row

    def finish_callback(self, owner, message_id, product, state, *, response=None, invoice=None):
        if state not in ("CREATED", "FAILED"):
            raise ValueError("Invalid restock callback state.")
        with closing(self.shop.connect()) as db, db:
            return db.execute(self.sql("""
                UPDATE restock_callback_actions SET state=?,response=?,invoice=?,processing_at=NULL
                WHERE owner=? AND message_id=? AND product=? AND state='PROCESSING'
            """), (state, response, invoice, owner, message_id, product)).rowcount == 1

    def format_event(self, event, locale="vi"):
        retail = self.shop.pricing.resolve(event["cost"], f"mock:{event['product']}", None)
        return render_event(event, retail, f"/buy {event['product']} 1", locale)

    def unread(self, owner: int):
        with closing(self.shop.connect()) as db:
            return db.execute(self.sql("SELECT e.* FROM restock_inbox i JOIN restock_events e ON e.id=i.event "
                "WHERE i.owner=? AND i.read_at IS NULL ORDER BY i.event LIMIT 10"), (owner,)
            ).fetchall()

    def acknowledge(self, owner: int, event: int) -> bool:
        with closing(self.shop.connect()) as db, db:
            return db.execute(self.sql("UPDATE restock_inbox SET read_at=COALESCE(read_at,CURRENT_TIMESTAMP) "
                "WHERE owner=? AND event=?"), (owner, event)
            ).rowcount == 1


def render_event(event, retail, action, locale):
    summary = tr(locale, f"Thêm {event['added']} · Còn {event['stock']} · {retail:,} đ",
                 f"Added {event['added']} · Stock {event['stock']} · {retail:,} VND")
    return f"#{event['id']} · {event['name'][:120]}\n{summary}\n{event['occurred_at']} UTC · {action}"


def restock_reply(restock: Restock, owner: int, args: list[str], *, locale="vi") -> str | None:
    match args:
        case ["Thông", "báo"] | ["/notifications"]:
            events = restock.unread(owner)
            if not events:
                return tr(
                    locale,
                    "Chưa có thông báo nhập hàng mới. Dùng /subscribe <mã sản phẩm> "
                    "để theo dõi hoặc /unsubscribe <mã sản phẩm> để ngừng theo dõi.",
                    "No new restock notifications. Use /subscribe <product ID> to follow a product "
                    "or /unsubscribe <product ID> to stop.",
                )
            messages = [restock.format_event(event, locale) for event in events]
            read_hint = tr(locale, "Đánh dấu đã đọc: /notification_read <mã>", "Mark as read: /notification_read <ID>")
            return "\n\n".join([*messages, read_hint])
        case ["/subscribe", product]:
            restock.subscribe(owner, int(product))
            return tr(locale, "Đã theo dõi thông báo nhập hàng của sản phẩm.", "Restock notifications enabled for this product.")
        case ["/unsubscribe", product]:
            restock.unsubscribe(owner, int(product))
            return tr(locale, "Đã ngừng theo dõi thông báo nhập hàng của sản phẩm.", "Restock notifications disabled for this product.")
        case ["/notification_read", event]:
            if restock.acknowledge(owner, int(event)):
                return tr(locale, "Đã đánh dấu thông báo là đã đọc.", "Notification marked as read.")
            return tr(locale, "Không tìm thấy thông báo của bạn.", "Your notification could not be found.")
        case _:
            return None


def handle_restock_callback(query, restock, shop, sandbox, mode, call):
    """Turn a private-chat restock button into one product order or invoice."""
    import json

    from bot_locale import customer_error, customer_invoice
    from shop import mock_reply
    from supplier import CatalogError

    query_id = query.get("id")
    if not isinstance(query_id, str) or not query_id:
        return True
    message = query.get("message", {})
    chat = message.get("chat", {})
    sender = query.get("from", {})
    owner = sender.get("id")
    if (chat.get("type") != "private" or type(owner) is not int or chat.get("id") != owner):
        call("answerCallbackQuery", callback_query_id=query_id,
             text="Chỉ khách hàng trong chat riêng có thể dùng nút này.")
        return True

    locale = shop.languages.get(owner)
    data = query.get("data", "")
    prefix = "restock_buy:"
    product_text = data[len(prefix):] if isinstance(data, str) and data.startswith(prefix) else ""
    if (not product_text.isascii() or not product_text.isdigit() or len(product_text) > 12
            or int(product_text or "0") < 1):
        call("answerCallbackQuery", callback_query_id=query_id,
             text=tr(locale, "Nút này không hợp lệ hoặc đã hết hạn.", "This button is invalid or expired."))
        return True
    if restock is None or not restock.checkout or mode == "LIVE_READ_ONLY":
        call("answerCallbackQuery", callback_query_id=query_id,
             text=tr(locale, "Mua hàng đang bị khóa.", "Purchases are disabled."))
        return True

    product = int(product_text)
    message_id = message.get("message_id")
    if type(message_id) is not int or message_id < 1:
        call("answerCallbackQuery", callback_query_id=query_id,
             text=tr(locale, "Nút này không hợp lệ hoặc đã hết hạn.", "This button is invalid or expired."))
        return True
    call("answerCallbackQuery", callback_query_id=query_id,
         text=tr(locale, "Đang mở sản phẩm…", "Opening product…"))
    claimed, previous = restock.claim_callback(owner, message_id, product)
    if not claimed:
        if previous["invoice"]:
            call("sendInvoice", **customer_invoice(json.loads(previous["invoice"]), locale))
        elif previous["response"] == LEGACY_CALLBACK_REVIEW:
            call("sendMessage", chat_id=owner, text=tr(
                locale,
                "Nút mua cũ đã bị gián đoạn khi cập nhật. Kiểm tra /orders trước. "
                "Nếu chưa có đơn, mở lại sản phẩm để thử lần nữa.",
                "This old purchase button was interrupted during an update. Check /orders first. "
                "If there is no order, reopen the product to try again.",
            ))
        elif previous["response"]:
            call("sendMessage", chat_id=owner, text=previous["response"])
        else:
            call("sendMessage", chat_id=owner, text=tr(
                locale, "Yêu cầu đang được xử lý. Kiểm tra /orders trước khi gửi lại.",
                "This request is still processing. Check /orders before retrying.",
            ))
        return True

    try:
        intent_key = f"restock:{message_id}:{product}"
        if sandbox:
            invoice = sandbox.create_invoice(owner, product, 1, idempotency_key=intent_key)
            restock.finish_callback(owner, message_id, product, "CREATED",
                                    invoice=json.dumps(invoice, ensure_ascii=False))
            call("sendInvoice", **customer_invoice(invoice, locale))
        else:
            answer = mock_reply(
                shop, owner, ["/buy", str(product), "1"], mode, locale,
                idempotency_key=intent_key,
            )
            restock.finish_callback(owner, message_id, product, "CREATED", response=answer)
            call("sendMessage", chat_id=owner, text=answer)
    except (ValueError, CatalogError) as error:
        answer = customer_error(error, locale)
        restock.finish_callback(owner, message_id, product, "FAILED", response=answer)
        call("sendMessage", chat_id=owner, text=answer)
    return True
