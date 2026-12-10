"""Private-chat administration with a numeric Telegram user allowlist."""
from contextlib import closing

from schema import migrate
from pricing import Pricing



class TelegramAdmin:
    commands = {"/admin", "/admin_tickets", "/admin_ticket", "/admin_warranties", "/admin_close",
                "/admin_products", "/admin_stock", "/admin_markup"}

    def __init__(self, shop, ids, *, mock=False):
        self.shop = shop
        self.ids = frozenset(ids)
        self.mock = mock
        self.pricing = Pricing(shop)
        migrate(shop.path, "telegram_admin", ((
            """CREATE TABLE admin_actions (
                id INTEGER PRIMARY KEY, actor INTEGER NOT NULL, action TEXT NOT NULL,
                target INTEGER NOT NULL, value INTEGER,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
        ),))

    def reply(self, owner, args):
        if not args or args[0] not in self.commands:
            return None
        if owner not in self.ids:
            return "Bạn không có quyền quản trị."
        match args:
            case ["/admin"]:
                stock_menu = "\n/admin_stock <mã> <tồn kho>" if self.mock else ""
                return ("Quản trị BWD\n/admin_tickets\n/admin_warranties\n/admin_ticket <mã>\n"
                        "/admin_close <mã> [phản hồi cho khách]\n/admin_products\n"
                        "/admin_markup <shop|kind|sku> <mục> <điểm cơ bản>" + stock_menu)
            case ["/admin_tickets"] | ["/admin_warranties"]:
                queue = (" WHERE order_id IS NOT NULL AND status='OPEN' ORDER BY id" if args[0] == "/admin_warranties"
                         else " ORDER BY id DESC")
                with closing(self.shop.connect()) as db:
                    rows = db.execute(
                        "SELECT id, order_id, status FROM tickets" + queue + " LIMIT 15"
                    ).fetchall()
                return "\n".join(
                    f"#{r['id']} · {'Bảo hành' if r['order_id'] else 'Hỗ trợ'} · {r['status']}"
                    for r in rows
                ) or "Chưa có yêu cầu."
            case ["/admin_ticket", ticket]:
                with closing(self.shop.connect()) as db:
                    row = db.execute("SELECT id,order_id,status,body,resolution FROM tickets WHERE id=?",
                                     (ticket,)).fetchone()
                if not row:
                    return "Không tìm thấy yêu cầu."
                lines = [f"#{row['id']} · {row['status']}", row['body']]
                if row['order_id']:
                    lines.insert(1, f"Đơn {row['order_id']}")
                if row['resolution']:
                    lines.append(f"Phản hồi · {row['resolution']}")
                return "\n".join(lines)
            case ["/admin_products"]:
                if not self.mock:
                    return "Danh mục CanBoSo được đồng bộ từ nhà cung cấp."
                return "\n".join(
                    f"#{p['id']} · {p['name'][:100]} · {self.shop.mock_price(p):,} đ · tồn {p['stock']}"
                    for p in self.shop.catalog()[:15]
                ) or "Chưa có sản phẩm."
            case ["/admin_markup", scope, target, points]:
                self.pricing.set_rule(owner, scope, target, int(points))
                return "Đã lưu quy tắc giá CanBoSo."
            case ["/admin_close", ticket, *words]:
                resolution = " ".join(words) or None
                if resolution and len(resolution) > 500:
                    return "Phản hồi cho khách tối đa 500 ký tự."
                return self.change(owner, "close_ticket", int(ticket), resolution=resolution)
            case ["/admin_stock", product, stock] if self.mock:
                quantity = int(stock)
                if not 0 <= quantity <= 1000000:
                    raise ValueError("Tồn kho phải từ 0 đến 1.000.000.")
                return self.change(owner, "set_stock", int(product), quantity)
            case _:
                return "Dùng /admin để xem các lệnh khả dụng."

    def change(self, owner, action, target, value=None, *, resolution=None):
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if action == "close_ticket":
                result = db.execute(
                    "UPDATE tickets SET status='CLOSED',resolution=? WHERE id=? AND status='OPEN'",
                    (resolution, target)
                )
            else:
                result = db.execute("UPDATE products SET stock=? WHERE id=? AND stock<>?",
                                    (value, target, value))
            if result.rowcount != 1:
                return "Không tìm thấy mục cần thay đổi hoặc trạng thái đã giống yêu cầu."
            db.execute(
                "INSERT INTO admin_actions(actor, action, target, value) VALUES (?,?,?,?)",
                (owner, action, target, value),
            )
            return "Đã lưu thay đổi."
