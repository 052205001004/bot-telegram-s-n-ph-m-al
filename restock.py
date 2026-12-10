"""SQLite restock events and a persistent opt-in notification inbox."""

from contextlib import closing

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


class Restock:
    def sql(self, statement):
        return statement

    def __init__(self, shop: Shop):
        self.shop = shop
        migrate(shop.path, self.sql("restock_schema"), (tuple(statements(self.sql(RESTOCK_SCHEMA))),))
        migrate(shop.path, self.sql("restock_delivery"), (tuple(self.sql(stmt) for stmt in (
            """ALTER TABLE restock_inbox ADD COLUMN send_state TEXT NOT NULL DEFAULT 'PENDING'
               CHECK(send_state IN ('PENDING','SENDING','SENT','NEEDS_REVIEW','CANCELED'))""",
            "CREATE INDEX restock_pending ON restock_inbox(send_state, event, owner)",
        )),))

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
            job = db.execute(self.sql("""
                SELECT e.*, i.owner FROM restock_inbox i JOIN restock_events e ON e.id=i.event
                JOIN restock_subscriptions s ON s.owner=i.owner AND s.product=e.product
                WHERE i.send_state='PENDING' AND i.read_at IS NULL
                ORDER BY i.event, i.owner LIMIT 1
            """)).fetchone()
            if job is None:
                return False
            db.execute(self.sql("UPDATE restock_inbox SET send_state='SENDING' WHERE owner=? AND event=?"),
                       (job["owner"], job["id"]))
        try:
            send("sendMessage", chat_id=job["owner"], text=self.format_event(job))
        except OSError:
            result = "NEEDS_REVIEW"
        else:
            result = "SENT"
        with closing(self.shop.connect()) as db, db:
            db.execute(self.sql("UPDATE restock_inbox SET send_state=? WHERE owner=? AND event=?"),
                       (result, job["owner"], job["id"]))
        return result == "SENT"

    def format_event(self, event):
        retail = self.shop.pricing.resolve(event["cost"], f"mock:{event['product']}", None)
        return (
            f"#{event['id']} · {event['name'][:120]}\n"
            f"Thêm {event['added']} · Còn {event['stock']} · {retail:,} đ\n"
            f"{event['occurred_at']} UTC · /buy {event['product']} 1"
        )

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


def restock_reply(restock: Restock, owner: int, args: list[str]) -> str | None:
    match args:
        case ["Thông", "báo"] | ["/notifications"]:
            events = restock.unread(owner)
            if not events:
                return ("Chưa có thông báo nhập hàng mới. Dùng /subscribe <mã sản phẩm> "
                        "để theo dõi hoặc /unsubscribe <mã sản phẩm> để ngừng theo dõi.")
            messages = [restock.format_event(event) for event in events]
            return "\n\n".join(messages) + "\n\nĐánh dấu đã đọc: /notification_read <mã>"
        case ["/subscribe", product]:
            restock.subscribe(owner, int(product))
            return "Đã theo dõi thông báo nhập hàng của sản phẩm."
        case ["/unsubscribe", product]:
            restock.unsubscribe(owner, int(product))
            return "Đã ngừng theo dõi thông báo nhập hàng của sản phẩm."
        case ["/notification_read", event]:
            if restock.acknowledge(owner, int(event)):
                return "Đã đánh dấu thông báo là đã đọc."
            return "Không tìm thấy thông báo của bạn."
        case _:
            return None
