"""Private-chat administration with a numeric Telegram user allowlist."""
from contextlib import closing

from schema import migrate
from pricing import Pricing
from care import CustomerCare
from product_categories import ProductCategories



ADMIN_REPLY_EN = {
    "Bạn không có quyền quản trị.": "You do not have administrator access.",
    "Dùng /admin_customers <trang>.": "Usage: /admin_customers <page>.",
    "Chưa có khách hàng trên trang này.": "No customers on this page.",
    "Dùng /admin_customer <Telegram ID>.": "Usage: /admin_customer <Telegram ID>.",
    "Không tìm thấy khách hàng.": "Customer not found.",
    "Dùng /admin_resellers <trang>.": "Usage: /admin_resellers <page>.",
    "Dùng /admin_reseller_approve <Telegram ID>.": "Usage: /admin_reseller_approve <Telegram ID>.",
    "Dùng /admin_reseller_suspend <Telegram ID>.": "Usage: /admin_reseller_suspend <Telegram ID>.",
    "Chưa có khóa đại lý trên trang này.": "No reseller keys on this page.",
    "Không có hồ sơ đại lý đang chờ duyệt.": "No reseller applications are pending.",
    "Đã duyệt hồ sơ đại lý.": "Reseller application approved.",
    "Không tìm thấy hồ sơ đang chờ duyệt.": "No pending reseller application was found.",
    "Đã tạm dừng hồ sơ và thu hồi khóa.": "Reseller profile suspended and key revoked.",
    "Không tìm thấy hồ sơ đang hoạt động.": "No active reseller profile was found.",
    "Chưa có đăng ký thông báo nhập kho.": "No restock notification subscriptions.",
    "Dùng /admin_orders <trang>.": "Usage: /admin_orders <page>.",
    "Không có đơn trên trang này.": "No orders on this page.",
    "Dùng /admin_order <mã đơn>.": "Usage: /admin_order <order ID>.",
    "Không tìm thấy đơn.": "Order not found.",
    "Chưa có yêu cầu.": "No tickets found.",
    "Dùng /admin_ticket <mã>.": "Usage: /admin_ticket <ticket ID>.",
    "Không tìm thấy yêu cầu.": "Ticket not found.",
    "Dùng /admin_reply <mã> <nội dung>.": "Usage: /admin_reply <ticket ID> <message>.",
    "Nội dung cần có từ 1 đến 500 ký tự.": "Message must contain 1 to 500 characters.",
    "Yêu cầu đã đóng, không thể gửi phản hồi.": "This ticket is closed; a reply cannot be sent.",
    "Danh mục CanBoSo được đồng bộ từ nhà cung cấp.": "The CanBoSo catalog is synced from the supplier.",
    "Chưa có sản phẩm.": "No products.",
    "Không tìm thấy nhóm sản phẩm.": "Product category not found.",
    "Đã ghi nhận thay đổi giá.": "Pricing rule saved.",
    "Không thể cập nhật giá.": "Could not update the price.",
    "Đã lưu quy tắc giá.": "Pricing rule saved.",
    "Đã lưu thay đổi.": "Change saved.",
    "Không tìm thấy mục cần thay đổi hoặc trạng thái đã giống yêu cầu.":
        "The item was not found or already has the requested state.",
    "Không tìm thấy đăng ký thông báo.": "Restock subscription not found.",
    "Đã hủy đăng ký thông báo nhập kho.": "Restock notification subscription cancelled.",
    "Phản hồi cho khách tối đa 500 ký tự.": "Customer reply is limited to 500 characters.",
    "Tồn kho phải từ 0 đến 1.000.000.": "Stock must be between 0 and 1,000,000.",
    "Dùng /admin để xem các lệnh khả dụng.": "Use /admin to see the available commands.",
    "Dùng /admin_ticket <mã>.": "Usage: /admin_ticket <ticket ID>.",
    "Dùng /admin_warranty_state <ticket> <STATE> <lý do>.":
        "Usage: /admin_warranty_state <ticket> <STATE> <reason>.",
    "Dùng /admin_warranty_assign <ticket> <admin ID> <ghi chú>.":
        "Usage: /admin_warranty_assign <ticket> <admin ID> <note>.",
    "Dùng /admin_warranty_expiry <ticket> <ISO-8601|none> <chính sách>.":
        "Usage: /admin_warranty_expiry <ticket> <ISO-8601|none> <policy>.",
    "Dùng /admin_subscribers <trang>.": "Usage: /admin_subscribers <page>.",
    "Dùng /admin_unsubscribe <Telegram ID> <mock|canboso> <mã>.":
        "Usage: /admin_unsubscribe <Telegram ID> <mock|canboso> <ID>.",
    "Dùng /admin_markup category <mã nhóm> <điểm cơ bản>.":
        "Usage: /admin_markup category <category ID> <basis points>.",
    "Đã lưu quy tắc giá.": "Pricing rule saved.",
    "Dùng /admin_products <trang>.": "Usage: /admin_products <page>.",
    "Dùng /admin_markup <shop|kind|category|sku> <mục> <điểm cơ bản>.":
        "Usage: /admin_markup <shop|kind|category|sku> <target> <basis points>.",
}


def translate_admin_reply(text):
    """Translate exact static replies; preserve any customer supplied content."""
    return ADMIN_REPLY_EN.get(text, text)


class TelegramAdmin:
    commands = {"/admin", "/admin_tickets", "/admin_ticket", "/admin_reply", "/admin_warranties", "/admin_close",
                "/admin_products", "/admin_stock", "/admin_markup", "/admin_orders", "/admin_order",
                "/admin_customers", "/admin_customer", "/admin_resellers", "/admin_subscribers",
                "/admin_unsubscribe", "/admin_reseller_pending", "/admin_reseller_approve",
                "/admin_reseller_suspend", "/admin_warranty_state", "/admin_warranty_assign",
                "/admin_warranty_expiry"}

    def __init__(self, shop, ids, *, mock=False):
        self.shop = shop
        self.ids = frozenset(ids)
        self.mock = mock
        self.pricing = Pricing(shop)
        self.care = CustomerCare(shop)
        from reseller import Resellers
        self.resellers = Resellers(shop)
        migrate(shop.path, "telegram_admin", ((
            """CREATE TABLE admin_actions (
                id INTEGER PRIMARY KEY, actor INTEGER NOT NULL, action TEXT NOT NULL,
                target INTEGER NOT NULL, value INTEGER,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
        ),))

    def reply(self, owner, args, *, locale="vi"):
        text = self._reply(owner, args, locale=locale)
        if locale != "en" or text is None:
            return text
        if args == ["/admin"] and owner in self.ids:
            stock = "\n/admin_stock <product ID> <stock>" if self.mock else ""
            return ("BWD administration\n/admin_tickets\n/admin_warranties\n/admin_ticket <ID>\n"
                    "/admin_reply <ID> <message>\n/admin_close <ID> [customer reply]\n"
                    "/admin_orders [page]\n/admin_order <order ID>\n/admin_products\n"
                    "/admin_customers [page]\n/admin_customer <Telegram ID>\n"
                    "/admin_resellers [page]\n/admin_reseller_pending\n"
                    "/admin_reseller_approve <Telegram ID>\n/admin_reseller_suspend <Telegram ID>\n"
                    "/admin_warranty_state <ticket> <STATE> <reason>\n"
                    "/admin_warranty_assign <ticket> <admin ID> <note>\n"
                    "/admin_warranty_expiry <ticket> <ISO-8601|none> <policy>\n"
                    "/admin_subscribers [page]\n/admin_unsubscribe <Telegram ID> <mock|canboso> <ID>\n"
                    "/admin_markup <shop|kind|category|sku> <target|category ID> <basis points>" + stock)
        return translate_admin_reply(text)

    def _reply(self, owner, args, *, locale="vi"):
        if not args or args[0] not in self.commands:
            return None
        if owner not in self.ids:
            return "Bạn không có quyền quản trị."
        match args:
            case ["/admin"]:
                stock_menu = "\n/admin_stock <mã> <tồn kho>" if self.mock else ""
                return ("Quản trị BWD\n/admin_tickets\n/admin_warranties\n/admin_ticket <mã>\n"
                        "/admin_reply <mã> <nội dung>\n"
                        "/admin_close <mã> [phản hồi cho khách]\n/admin_orders [trang]\n"
                        "/admin_order <mã đơn>\n/admin_products\n/admin_customers [trang]\n"
                        "/admin_customer <Telegram ID>\n/admin_resellers [trang]\n"
                        "/admin_reseller_pending\n/admin_reseller_approve <Telegram ID>\n"
                        "/admin_reseller_suspend <Telegram ID>\n"
                        "/admin_warranty_state <ticket> <STATE> <lý do>\n"
                        "/admin_warranty_assign <ticket> <admin ID> <ghi chú>\n"
                        "/admin_warranty_expiry <ticket> <ISO-8601|none> <chính sách>\n"
                        "/admin_subscribers [trang]\n/admin_unsubscribe <Telegram ID> <mock|canboso> <mã>\n"
                        "/admin_markup <shop|kind|category|sku> <mục|mã nhóm> <điểm cơ bản>" + stock_menu)
            case ["/admin_customers", *params]:
                page = self.parse_page(params)
                if page is None:
                    return "Dùng /admin_customers <trang>."
                rows = self.customer_rows(limit=11, offset=(page - 1) * 10)
                lines = [self.customer_line(row, locale=locale) for row in rows[:10]]
                if not lines:
                    return "Chưa có khách hàng trên trang này."
                if len(rows) > 10:
                    lines.append(f"/admin_customers {page + 1}")
                return "\n".join(lines)
            case ["/admin_customer", customer]:
                if not self.valid_identifier(customer):
                    return "Dùng /admin_customer <Telegram ID>."
                rows = self.customer_rows(owner=int(customer))
                return self.customer_line(rows[0], detail=True, locale=locale) if rows else "Không tìm thấy khách hàng."
            case ["/admin_resellers", *params]:
                page = self.parse_page(params)
                if page is None:
                    return "Dùng /admin_resellers <trang>."
                rows = self.reseller_rows(limit=11, offset=(page - 1) * 10)
                lines = [self.reseller_line(row, locale=locale) for row in rows[:10]]
                if not lines:
                    return "Chưa có khóa đại lý trên trang này."
                if len(rows) > 10:
                    lines.append(f"/admin_resellers {page + 1}")
                return "\n".join(lines)
            case ["/admin_reseller_pending"]:
                rows = self.resellers.pending_profiles()
                return "\n".join(
                    f"#{row['owner']} · {row['label'][:100]} · /admin_reseller_approve {row['owner']}"
                    for row in rows
                ) or "Không có hồ sơ đại lý đang chờ duyệt."
            case ["/admin_reseller_approve", owner_id]:
                if not self.valid_identifier(owner_id):
                    return "Dùng /admin_reseller_approve <Telegram ID>."
                changed = self.resellers.approve(int(owner_id), owner)
                if changed:
                    self.audit(owner, "approve_reseller_profile", int(owner_id))
                return "Đã duyệt hồ sơ đại lý." if changed else "Không tìm thấy hồ sơ đang chờ duyệt."
            case ["/admin_reseller_suspend", owner_id]:
                if not self.valid_identifier(owner_id):
                    return "Dùng /admin_reseller_suspend <Telegram ID>."
                changed = self.resellers.suspend(int(owner_id), owner)
                if changed:
                    self.audit(owner, "suspend_reseller_profile", int(owner_id))
                return "Đã tạm dừng hồ sơ và thu hồi khóa." if changed else "Không tìm thấy hồ sơ đang hoạt động."
            case ["/admin_warranty_state", ticket, state, *words]:
                if not self.valid_identifier(ticket) or not words:
                    return "Dùng /admin_warranty_state <ticket> <STATE> <lý do>."
                result = self.care.transition_warranty(int(ticket), state.upper(), owner, " ".join(words))
                return (f"Updated warranty case #{ticket}: {result}." if locale == "en"
                        else f"Đã cập nhật hồ sơ bảo hành #{ticket}: {result}.")
            case ["/admin_warranty_assign", ticket, admin_id, *words]:
                if not self.valid_identifier(ticket) or not self.valid_identifier(admin_id) or not words:
                    return "Dùng /admin_warranty_assign <ticket> <admin ID> <ghi chú>."
                self.care.assign_warranty(int(ticket), int(admin_id), owner, " ".join(words))
                return (f"Assigned warranty case #{ticket} to administrator {admin_id}." if locale == "en"
                        else f"Đã gán hồ sơ bảo hành #{ticket} cho quản trị viên {admin_id}.")
            case ["/admin_warranty_expiry", ticket, expires, *words]:
                if not self.valid_identifier(ticket) or not words:
                    return "Dùng /admin_warranty_expiry <ticket> <ISO-8601|none> <chính sách>."
                value = None if expires.casefold() == "none" else expires
                eligibility = self.care.set_warranty_expiry(int(ticket), value, owner, " ".join(words))
                return (f"Recorded warranty policy for case #{ticket}: {eligibility}." if locale == "en"
                        else f"Đã ghi chính sách hồ sơ bảo hành #{ticket}: {eligibility}.")
            case ["/admin_subscribers", *params]:
                page = self.parse_page(params)
                if page is None:
                    return "Dùng /admin_subscribers <trang>."
                rows = self.subscriber_rows(limit=11, offset=(page - 1) * 10)
                lines = [self.subscriber_line(row, locale=locale) for row in rows[:10]]
                if not lines:
                    return "Chưa có đăng ký thông báo nhập kho."
                if len(rows) > 10:
                    lines.append(f"/admin_subscribers {page + 1}")
                return "\n".join(lines)
            case ["/admin_unsubscribe", owner_id, source, product_id]:
                if (not self.valid_identifier(owner_id) or not self.valid_identifier(product_id)
                        or source not in ("mock", "canboso")):
                    return "Dùng /admin_unsubscribe <Telegram ID> <mock|canboso> <mã>."
                return self.unsubscribe(owner, int(owner_id), source, int(product_id))
            case ["/admin_orders", *params]:
                if params and (len(params) != 1 or not params[0].isascii() or not params[0].isdigit()
                               or len(params[0]) > 8 or int(params[0]) == 0):
                    return "Dùng /admin_orders <trang>."
                page = int(params[0]) if params else 1
                rows = self.order_rows(limit=11, offset=(page - 1) * 10)
                lines = [self.order_line(row, locale=locale) for row in rows[:10]]
                if not lines:
                    return "Không có đơn trên trang này."
                if len(rows) > 10:
                    lines.append(f"/admin_orders {page + 1}")
                return "\n\n".join(lines)
            case ["/admin_order", order]:
                if not order or len(order) > 128:
                    return "Dùng /admin_order <mã đơn>."
                rows = self.order_rows(order=order)
                return self.order_line(rows[0], locale=locale) if rows else "Không tìm thấy đơn."
            case ["/admin_tickets"] | ["/admin_warranties"]:
                with closing(self.shop.connect()) as db:
                    rows = db.execute(
                        "SELECT t.id,t.order_id,COALESCE(w.status,t.status) AS status,w.eligibility "
                        "FROM tickets t LEFT JOIN warranty_cases w ON w.ticket_id=t.id" +
                        (" WHERE t.order_id IS NOT NULL AND t.status='OPEN' ORDER BY t.id"
                         if args[0] == "/admin_warranties" else " ORDER BY t.id DESC") + " LIMIT 15"
                    ).fetchall()
                return "\n".join(
                    f"#{r['id']} · "
                    f"{('Warranty' if r['order_id'] else 'Support') if locale == 'en' else ('Bảo hành' if r['order_id'] else 'Hỗ trợ')} · {r['status']}"
                    + (f" · {r['eligibility']}" if r["order_id"] else "")
                    for r in rows
                ) or "Chưa có yêu cầu."
            case ["/admin_ticket", ticket]:
                if not self.valid_identifier(ticket):
                    return "Dùng /admin_ticket <mã>."
                with closing(self.shop.connect()) as db:
                    row = db.execute("SELECT id,owner,order_id,status,body,resolution FROM tickets WHERE id=?",
                                     (ticket,)).fetchone()
                    case = (db.execute(
                        "SELECT status,eligibility,expires_at,assigned_admin,supplier_reference "
                        "FROM warranty_cases WHERE ticket_id=?", (ticket,),
                    ).fetchone() if row and row["order_id"] else None)
                if not row:
                    return "Không tìm thấy yêu cầu."
                lines = ([f"Ticket #{row['id']} · {row['status']}", row['body']] if locale == "en"
                         else [f"#{row['id']} · {row['status']}", row['body']])
                if row['order_id']:
                    lines.insert(1, f"Order {row['order_id']}" if locale == "en" else f"Đơn {row['order_id']}")
                if row['resolution']:
                    lines.append(f"Reply · {row['resolution']}" if locale == "en" else f"Phản hồi · {row['resolution']}")
                if row["order_id"]:
                    if case:
                        lines.append(
                            (f"Warranty · {case['status']} · {case['eligibility']} · "
                             f"Expires {case['expires_at'] or 'unknown'} · "
                             f"Assigned admin {case['assigned_admin'] or 'unassigned'} · "
                             f"Supplier reference {case['supplier_reference'] or 'none'}")
                            if locale == "en" else
                            (f"Bảo hành · {case['status']} · {case['eligibility']} · "
                             f"Hết hạn {case['expires_at'] or 'chưa xác định'} · "
                             f"Phụ trách {case['assigned_admin'] or 'chưa gán'} · "
                             f"Tham chiếu NCC {case['supplier_reference'] or 'chưa có'}")
                        )
                        history = self.care.warranty_history(row["owner"], int(ticket), limit=8,
                                                             include_reasons=True)
                        lines.extend(f"{event['created_at']} · {event['event']} · {event['reason']}"
                                     for event in reversed(history))
                messages = self.care.messages(row["id"], limit=6)
                if len(messages) > 5:
                    lines.append("Showing 5 latest replies; older replies omitted." if locale == "en"
                                 else "Hiển thị 5 phản hồi mới nhất; còn phản hồi cũ hơn.")
                    messages = messages[-5:]
                for message in messages:
                    label = (("Admin" if message["sender"] == "ADMIN" else "Customer") if locale == "en"
                             else ("Quản trị" if message["sender"] == "ADMIN" else "Khách"))
                    lines.append(f"{label} · {message['created_at']}\n{message['body']}")
                return "\n".join(lines)
            case ["/admin_reply", ticket, *words]:
                if not self.valid_identifier(ticket) or not words:
                    return "Dùng /admin_reply <mã> <nội dung>."
                body = " ".join(words).strip()
                if not 1 <= len(body) <= 500:
                    return "Nội dung cần có từ 1 đến 500 ký tự."
                result = self.care.append_admin_message(int(ticket), body, owner)
                if result is None:
                    return "Không tìm thấy yêu cầu."
                if result is False:
                    return "Yêu cầu đã đóng, không thể gửi phản hồi."
                return (f"Reply sent for ticket #{ticket}." if locale == "en"
                        else f"Đã gửi phản hồi cho yêu cầu #{ticket}.")
            case ["/admin_products"]:
                if not self.mock:
                    return "Danh mục CanBoSo được đồng bộ từ nhà cung cấp."
                if locale == "en":
                    return "\n".join(
                        f"#{p['id']} · {p['name'][:100]} · {self.shop.mock_price(p):,} VND · stock {p['stock']}"
                        for p in self.shop.catalog()[:15]
                    ) or "Chưa có sản phẩm."
                return "\n".join(
                    f"#{p['id']} · {p['name'][:100]} · {self.shop.mock_price(p):,} đ · tồn {p['stock']}"
                    for p in self.shop.catalog()[:15]
                ) or "Chưa có sản phẩm."
            case ["/admin_markup", scope, target, points]:
                categories = None
                if scope == "category":
                    if not self.valid_identifier(target):
                        return "Dùng /admin_markup category <mã nhóm> <điểm cơ bản>."
                    category_id = int(target)
                    categories = ProductCategories(self.shop)
                    if not categories.exists(category_id):
                        return "Không tìm thấy nhóm sản phẩm."
                    target = str(category_id)
                self.pricing.set_rule(owner, scope, target, int(points))
                if categories is not None and not categories.exists(category_id):
                    with closing(self.shop.connect()) as db, db:
                        db.execute(
                            "DELETE FROM pricing_rules WHERE scope='category' AND target=?",
                            (target,),
                        )
                    return "Không tìm thấy nhóm sản phẩm."
                return "Đã lưu quy tắc giá."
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

    @staticmethod
    def valid_identifier(value):
        return (isinstance(value, str) and value.isascii() and value.isdigit()
                and 0 < len(value) <= 19 and 0 < int(value) < 2**63)

    @classmethod
    def parse_page(cls, params):
        if not params:
            return 1
        if len(params) != 1 or not cls.valid_identifier(params[0]) or len(params[0]) > 8:
            return None
        return int(params[0])

    def customer_rows(self, *, owner=None, limit=1, offset=0):
        with closing(self.shop.connect()) as db:
            where = " WHERE c.id=?" if owner is not None else ""
            parameters = (owner,) if owner is not None else (limit, offset)
            sql = ("SELECT c.id,c.joined_at,COUNT(DISTINCT o.id) AS orders,"
                   "(SELECT COUNT(*) FROM tickets t WHERE t.owner=c.id AND t.status='OPEN') AS open_tickets "
                   "FROM customers c LEFT JOIN orders o ON o.owner=c.id" + where +
                   " GROUP BY c.id,c.joined_at ORDER BY c.joined_at DESC,c.id DESC")
            if owner is not None:
                sql += " LIMIT 1"
            else:
                sql += " LIMIT ? OFFSET ?"
            return db.execute(sql, parameters).fetchall()

    @staticmethod
    def customer_line(row, detail=False, *, locale="vi"):
        if locale == "en":
            line = (f"Customer {row['id']} · joined {row['joined_at']} · "
                    f"{row['orders']} orders · {row['open_tickets']} open tickets")
            return line if detail else f"#{row['id']} · {row['orders']} orders · {row['open_tickets']} open tickets"
        line = (f"Khách {row['id']} · tham gia {row['joined_at']} · "
                f"{row['orders']} đơn · {row['open_tickets']} yêu cầu đang mở")
        return line if detail else f"#{row['id']} · {row['orders']} đơn · {row['open_tickets']} yêu cầu mở"

    def reseller_rows(self, *, limit=1, offset=0):
        with closing(self.shop.connect()) as db:
            exists = db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='reseller_keys'"
            ).fetchone()
            if not exists:
                return []
            return db.execute(
                "SELECT id,label,revoked,uses FROM reseller_keys ORDER BY id DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()

    @staticmethod
    def reseller_line(row, *, locale="vi"):
        if locale == "en":
            state = "revoked" if row["revoked"] else "active"
            label = row["label"].replace("\n", " ").replace("\r", " ")[:80]
            return f"Key #{row['id']} · {label} · {state} · {row['uses']} requests this minute"
        state = "đã thu hồi" if row["revoked"] else "đang hoạt động"
        label = row["label"].replace("\n", " ").replace("\r", " ")[:80]
        return f"Khóa #{row['id']} · {label} · {state} · {row['uses']} lượt trong phút hiện tại"

    def subscriber_rows(self, *, limit=1, offset=0):
        with closing(self.shop.connect()) as db:
            tables = {row[0] for row in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            queries = []
            if {"restock_subscriptions", "products"} <= tables:
                queries.append(
                    "SELECT s.owner AS owner,'mock' AS source,s.product AS product,p.name AS name "
                    "FROM restock_subscriptions s JOIN products p ON p.id=s.product"
                )
            if {"supplier_restock_subscriptions", "canboso_products"} <= tables:
                queries.append(
                    "SELECT s.owner AS owner,'CanBoSo' AS source,s.product AS product,p.name AS name "
                    "FROM supplier_restock_subscriptions s JOIN canboso_products p ON p.id=s.product"
                )
            if not queries:
                return []
            return db.execute(
                "SELECT owner,source,product,name FROM (" + " UNION ALL ".join(queries) +
                ") ORDER BY owner,source,product LIMIT ? OFFSET ?", (limit, offset),
            ).fetchall()

    def unsubscribe(self, actor, owner, source, product):
        names = {
            "mock": ("restock_subscriptions", "restock_inbox", "restock_events"),
            "canboso": ("supplier_restock_subscriptions", "supplier_restock_inbox",
                        "supplier_restock_events"),
        }
        subscriptions, inbox, events = names[source]
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            tables = {row[0] for row in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            if not {subscriptions, inbox, events} <= tables:
                return "Không tìm thấy đăng ký thông báo."
            result = db.execute(
                f"DELETE FROM {subscriptions} WHERE owner=? AND product=?", (owner, product)
            )
            if result.rowcount != 1:
                return "Không tìm thấy đăng ký thông báo."
            db.execute(
                f"UPDATE {inbox} SET send_state='CANCELED' WHERE owner=? AND send_state='PENDING' "
                f"AND event IN (SELECT id FROM {events} WHERE product=?)", (owner, product)
            )
            db.execute(
                "INSERT INTO admin_actions(actor,action,target,value) VALUES (?,?,?,?)",
                (actor, "unsubscribe_" + source, owner, product),
            )
            return "Đã hủy đăng ký thông báo nhập kho."

    @staticmethod
    def subscriber_line(row, *, locale="vi"):
        if locale == "en":
            return f"Customer {row['owner']} · {row['source']} · #{row['product']} · {row['name'][:80]}"
        return f"Khách {row['owner']} · {row['source']} · #{row['product']} · {row['name'][:80]}"

    def order_rows(self, *, order=None, limit=1, offset=0):
        with closing(self.shop.connect()) as db:
            tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            fields = [
                "o.id", "o.owner", "p.name AS product", "o.qty", "o.total",
                "(o.delivery IS NOT NULL) AS delivered", "0 AS mock_paid",
                "NULL AS stars_amount", "0 AS stars_paid", "NULL AS stars_state",
                "NULL AS supplier_state", "NULL AS refund_state",
            ]
            joins = []
            if "mock_payments" in tables:
                fields[6] = "(mp.order_id IS NOT NULL) AS mock_paid"
                joins.append("LEFT JOIN mock_payments mp ON mp.order_id=o.id")
            if "stars_invoices" in tables:
                fields[7] = "i.amount AS stars_amount"
                fields[8] = "(i.charge_id IS NOT NULL) AS stars_paid"
                joins.append("LEFT JOIN stars_invoices i ON i.order_id=o.id")
            if "stars_jobs" in tables:
                fields[9] = "sj.state AS stars_state"
                joins.append("LEFT JOIN stars_jobs sj ON sj.order_id=o.id")
            if "supplier_jobs" in tables:
                fields[10] = "purch.state AS supplier_state"
                joins.append("LEFT JOIN supplier_jobs purch ON purch.order_id=o.id")
            if "stars_refunds" in tables:
                fields[11] = "refund.state AS refund_state"
                joins.append("LEFT JOIN stars_refunds refund ON refund.order_id=o.id")
            where = " WHERE o.id=?" if order is not None else ""
            parameters = (order,) if order is not None else (limit, offset)
            sql = ("SELECT " + ",".join(fields) + " FROM orders o JOIN products p ON p.id=o.product "
                   + " ".join(joins) + where + " ORDER BY o.rowid DESC LIMIT ? OFFSET ?")
            if order is not None:
                sql = ("SELECT " + ",".join(fields) + " FROM orders o JOIN products p ON p.id=o.product "
                       + " ".join(joins) + where + " LIMIT 1")
            return db.execute(sql, parameters).fetchall()

    @staticmethod
    def order_line(row, *, locale="vi"):
        if locale == "en":
            payment = (f"Stars: {'paid' if row['stars_paid'] else 'awaiting payment'} "
                       f"({row['stars_amount']} XTR)" if row["stars_amount"] is not None else
                       "Mock payment: confirmed" if row["mock_paid"] else "Payment not recorded")
            delivery_states = {
                "QUEUED": "paid, pending", "READY": "awaiting delivery", "SENDING": "sending",
                "SENT": "sent", "NEEDS_REVIEW": "needs review",
            }
            delivery = delivery_states.get(row["stars_state"], "delivered" if row["delivered"] else "not delivered")
            lines = [
                f"#{row['id']} · customer {row['owner']} · {row['product'][:80]} × {row['qty']}",
                f"Total {row['total']:,} VND · {payment}", f"Delivery: {delivery}",
            ]
            if row["supplier_state"]:
                lines.append(f"Supplier purchase: {row['supplier_state']}")
            if row["refund_state"]:
                lines.append(f"Stars refund: {row['refund_state']}")
            return "\n".join(lines)
        payment = (f"Stars: {'đã trả' if row['stars_paid'] else 'chờ thanh toán'} "
                   f"({row['stars_amount']} XTR)" if row["stars_amount"] is not None else
                   "Thanh toán thử: đã xác nhận" if row["mock_paid"] else "Chưa ghi nhận thanh toán")
        delivery_states = {
            "QUEUED": "đã thanh toán, chờ xử lý", "READY": "chờ gửi", "SENDING": "đang gửi",
            "SENT": "đã gửi", "NEEDS_REVIEW": "chờ đối soát",
        }
        delivery = delivery_states.get(row["stars_state"], "đã giao" if row["delivered"] else "chưa giao")
        lines = [
            f"#{row['id']} · khách {row['owner']} · {row['product'][:80]} × {row['qty']}",
            f"Tổng {row['total']:,} VND · {payment}",
            f"Giao hàng: {delivery}",
        ]
        if row["supplier_state"]:
            lines.append(f"Mua nhà cung cấp: {row['supplier_state']}")
        if row["refund_state"]:
            lines.append(f"Hoàn Stars: {row['refund_state']}")
        return "\n".join(lines)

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

    def audit(self, actor, action, target):
        with closing(self.shop.connect()) as db, db:
            db.execute(
                "INSERT INTO admin_actions(actor,action,target) VALUES (?,?,?)",
                (actor, action, target),
            )
