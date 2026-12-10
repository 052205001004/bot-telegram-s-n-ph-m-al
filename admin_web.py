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


def dashboard(shop, csrf):
    with closing(shop.connect()) as db:
        stats = [
            ("Khách hàng", db.execute("SELECT COUNT(*) FROM customers").fetchone()[0]),
            ("Đơn hàng", db.execute("SELECT COUNT(*) FROM orders").fetchone()[0]),
            ("Tồn kho", db.execute("SELECT COALESCE(SUM(stock),0) FROM products").fetchone()[0]),
            ("Giá trị đơn giả lập đã xác nhận", db.execute(
                "SELECT COALESCE(SUM(amount),0) FROM mock_payments"
            ).fetchone()[0]),
        ]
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


def handler_for(shop, password):
    if not password:
        raise ValueError("Cần cấu hình ADMIN_PASSWORD.")
    CustomerCare(shop)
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
                    self.respond(200, dashboard(shop, csrf))
                else:
                    self.respond(404)

        def do_POST(self):
            if not self.authorized():
                return
            if self.path not in ("/tickets/close", "/pricing"):
                self.respond(404)
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 1024:
                    raise ValueError
                form = parse_qs(self.rfile.read(size).decode(), max_num_fields=4)
                token, = form["csrf"]
            except (KeyError, ValueError):
                self.respond(400)
                return
            if not hmac.compare_digest(token.encode(), csrf.encode()):
                self.respond(403)
                return
            try:
                if self.path == "/pricing":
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
