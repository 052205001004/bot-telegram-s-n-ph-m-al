"""Loopback-only administration for the local BWD database."""
import base64
import hmac
import os
import secrets
from contextlib import closing
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

from care import CustomerCare
from shop import Shop
from product_admin import ProductAdmin
from restock import Restock


def ticket_rows(shop):
    with closing(shop.connect()) as db:
        return db.execute(
            "SELECT id, order_id, body, status FROM tickets ORDER BY id DESC LIMIT 100"
        ).fetchall()


def close_ticket(shop, ticket_id):
    with closing(shop.connect()) as db, db:
        return bool(db.execute(
            "UPDATE tickets SET status='CLOSED' WHERE id=?", (ticket_id,)
        ).rowcount)


def order_overview(db):
    tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    has_stars = {"stars_invoices", "stars_jobs", "stars_refunds"} <= tables
    joins = ""
    fields = "NULL AS xtr, NULL AS job, NULL AS refund, NULL AS supplier"
    if has_stars:
        joins = (
            " LEFT JOIN stars_invoices i ON i.order_id=o.id"
            " LEFT JOIN stars_jobs j ON j.order_id=o.id"
            " LEFT JOIN stars_refunds r ON r.order_id=o.id"
        )
        fields = "i.amount AS xtr,j.state AS job,r.state AS refund,NULL AS supplier"
        if "supplier_jobs" in tables:
            joins += " LEFT JOIN supplier_jobs s ON s.order_id=o.id"
            fields = fields.replace("NULL AS supplier", "s.state AS supplier")
    rows = db.execute(
        "SELECT o.id,o.qty,o.total,p.name,m.amount AS mock_paid,"
        "o.delivery IS NOT NULL AS mock_delivered," + fields +
        " FROM orders o JOIN products p ON p.id=o.product"
        " LEFT JOIN mock_payments m ON m.order_id=o.id" + joins +
        " ORDER BY o.rowid DESC LIMIT 50"
    ).fetchall()
    result = []
    for row in rows:
        if row["refund"]:
            status = "Hoàn tiền: " + row["refund"]
        elif row["supplier"] in ("NEEDS_REVIEW", "PURCHASING") and row["job"] == "QUEUED":
            status = "Nhà cung cấp: " + row["supplier"]
        elif row["job"]:
            status = "Giao Stars: " + row["job"]
        elif row["xtr"] is not None:
            status = "Chờ thanh toán Stars"
        elif row["mock_delivered"]:
            status = "Đã giao giả lập"
        elif row["mock_paid"] is not None:
            status = "Đã xác nhận giả lập"
        else:
            status = "Chờ xác nhận"
        amount = f"{row['xtr']:,} XTR" if row["xtr"] is not None else f"{row['total']:,} đ"
        result.append(
            f"<tr><td>{escape(row['id'])}</td><td>{escape(row['name'])}</td>"
            f"<td>{row['qty']}</td><td>{amount}</td><td>{escape(status)}</td></tr>"
        )
    return "".join(result)


def inventory_section(shop, csrf):
    products = shop.catalog()[:50]
    rows = "".join(
        f"<li>#{p['id']} · {escape(p['name'])} · tồn {p['stock']} · "
        f"vốn {p['cost']:,} đ · bán {shop.mock_price(p):,} đ</li>"
        for p in products
    )
    return f"""<h2>Sản phẩm giả lập</h2><ul>{rows}</ul>
<form method="post" action="/products">
<input type="hidden" name="csrf" value="{csrf}">
<label>ID (0 để tạo mới) <input name="id" type="number" min="0" value="0" required></label>
<label>Tên <input name="name" maxlength="120" required></label>
<label>Giá vốn <input name="cost" type="number" min="0" required></label>
<label>Tồn kho <input name="stock" type="number" min="0" required></label>
<button>Lưu sản phẩm</button></form>"""


def dashboard(shop, csrf, *, mock_products=False):
    with closing(shop.connect()) as db:
        stats = [
            ("Khách hàng", db.execute("SELECT COUNT(*) FROM customers").fetchone()[0]),
            ("Đơn hàng", db.execute("SELECT COUNT(*) FROM orders").fetchone()[0]),
            ("Tồn kho", db.execute("SELECT COALESCE(SUM(stock),0) FROM products").fetchone()[0]),
            ("Giá trị đơn giả lập đã xác nhận", db.execute(
                "SELECT COALESCE(SUM(amount),0) FROM mock_payments"
            ).fetchone()[0]),
        ]
        order_rows = order_overview(db)
        rules = db.execute(
            "SELECT scope, target, basis_points FROM pricing_rules ORDER BY scope,target LIMIT 50"
        ).fetchall()
    prices = "".join(
        f"<li>{escape(r['scope'])} · {escape(r['target'])} · {r['basis_points']} điểm cơ bản</li>"
        for r in rules
    )
    cards = "".join(f"<div><b>{value:,}</b><br>{label}</div>" for label, value in stats)
    rows = []
    for row in ticket_rows(shop):
        ident = row["id"]
        kind = "Bảo hành" if row["order_id"] else "Hỗ trợ"
        action = ""
        if row["status"] == "OPEN":
            action = (
                f'<form method="post" action="/tickets/close">'
                f'<input type="hidden" name="csrf" value="{csrf}">'
                f'<button name="id" value="{ident}">Đóng yêu cầu</button></form>'
            )
        rows.append(
            f"<tr><td>{ident}</td><td>{kind}</td><td>{escape(row['body'])}</td>"
            f"<td>{row['status']}</td><td>{action}</td></tr>"
        )
    return f"""<!doctype html><html lang="vi"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>BWD · Quản trị</title>
<style>
body{{background:#101522;color:#edf0f7;font:16px system-ui;margin:0;padding:24px}}
main{{max-width:1100px;margin:auto}} section{{display:flex;gap:12px;flex-wrap:wrap}}
section div{{background:#1d2941;border-radius:12px;padding:18px;flex:1;min-width:150px}}
b{{font-size:1.5rem}} table{{width:100%;border-collapse:collapse}}
td,th{{text-align:left;padding:10px;border-bottom:1px solid #44516b;overflow-wrap:anywhere}}
button{{padding:8px;background:#a9cdff;color:#101522;border:0;border-radius:6px}}
</style><main><h1>BWD Auto Shop · Quản trị</h1><section>{cards}</section>
<h2>Đơn hàng gần đây</h2>
<table><thead><tr><th>Mã đơn</th><th>Sản phẩm</th><th>Số lượng</th><th>Giá trị</th>
<th>Trạng thái</th></tr></thead><tbody>{order_rows}</tbody></table>
{inventory_section(shop, csrf) if mock_products else ""}
<h2>Quy tắc giá</h2>
<form method="post" action="/pricing">
<input type="hidden" name="csrf" value="{csrf}">
<label>Phạm vi <select name="scope"><option value="shop">Toàn shop</option>
<option value="kind">Loại hàng</option><option value="sku">SKU</option></select></label>
<label>Mục <input name="target" value="*" maxlength="128" required></label>
<label>Điểm cơ bản <input name="points" type="number" min="0" max="100000" value="1300" required></label>
<button>Lưu quy tắc</button></form><ul>{prices}</ul>
<h2>Yêu cầu mới nhất</h2><table><thead><tr><th>Mã</th><th>Loại</th><th>Nội dung</th>
<th>Trạng thái</th><th>Thao tác</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
</main></html>"""


def handler_for(shop, password, *, mode="MOCK"):
    if not password:
        raise ValueError("Cần cấu hình ADMIN_PASSWORD.")
    CustomerCare(shop)
    products = ProductAdmin(shop) if mode == "MOCK" else None
    if products is not None:
        Restock(shop)
    expected = b"Basic " + base64.b64encode(("admin:" + password).encode())
    csrf = secrets.token_urlsafe(32)

    class Handler(BaseHTTPRequestHandler):
        def respond(self, status, body="", headers=()):
            data = body.encode()
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'"
            )
            for key, value in headers:
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(data)

        def authorized(self):
            if hmac.compare_digest(self.headers.get("Authorization", "").encode(), expected):
                return True
            self.respond(401, "Cần đăng nhập.", (("WWW-Authenticate", 'Basic realm="BWD"'),))
            return False

        def do_GET(self):
            if self.authorized():
                if self.path == "/":
                    self.respond(200, dashboard(shop, csrf, mock_products=products is not None))
                else:
                    self.respond(404)

        def do_POST(self):
            if not self.authorized():
                return
            if self.path not in ("/tickets/close", "/pricing", "/products"):
                self.respond(404)
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 1024:
                    raise ValueError
                form = parse_qs(self.rfile.read(size).decode(), max_num_fields=5)
                token, = form["csrf"]
            except (KeyError, ValueError):
                self.respond(400)
                return
            if not hmac.compare_digest(token.encode(), csrf.encode()):
                self.respond(403)
                return
            try:
                if self.path == "/products":
                    if products is None:
                        self.respond(403)
                        return
                    identifier, = form["id"]
                    name, = form["name"]
                    cost, = form["cost"]
                    stock, = form["stock"]
                    if products.save(int(identifier), name, int(cost), int(stock)) is None:
                        self.respond(404)
                        return
                elif self.path == "/pricing":
                    scope, = form["scope"]
                    target, = form["target"]
                    points, = form["points"]
                    shop.pricing.set_rule(0, scope, target, int(points))
                else:
                    identifier, = form["id"]
                    ticket_id = int(identifier)
                    if not 0 < ticket_id < 2**63:
                        raise ValueError
                    if not close_ticket(shop, ticket_id):
                        self.respond(404)
                        return
            except (KeyError, ValueError):
                self.respond(400)
                return
            self.respond(303, headers=(("Location", "/"),))

    return Handler


def main():
    password = os.getenv("ADMIN_PASSWORD")
    if not password:
        raise SystemExit("Cần cấu hình ADMIN_PASSWORD.")
    shop = Shop(os.getenv("SHOP_DB", "shop.sqlite"))
    handler = handler_for(shop, password)
    with ThreadingHTTPServer(("127.0.0.1", 8765), handler) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
