"""Loopback HTTP API for reseller catalog and mock orders."""
import argparse
import hashlib
import json
import os
import secrets
import time
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from uuid import uuid4

from shop import Shop, price


class ApiError(Exception):
    def __init__(self, status, message):
        self.status = status
        super().__init__(message)


def digest(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class Resellers:
    def __init__(self, shop, limit=60):
        self.shop = shop
        self.limit = limit
        with closing(shop.connect()) as db, db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS reseller_keys (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    label TEXT NOT NULL,
                    hash TEXT NOT NULL UNIQUE,
                    revoked INTEGER NOT NULL DEFAULT 0,
                    minute INTEGER NOT NULL DEFAULT 0,
                    uses INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS reseller_checkouts (
                    reseller_id INTEGER NOT NULL REFERENCES reseller_keys(id),
                    request_key TEXT NOT NULL,
                    order_id TEXT NOT NULL UNIQUE REFERENCES orders(id),
                    PRIMARY KEY (reseller_id, request_key)
                );
            """)

    def issue(self, label):
        token = secrets.token_urlsafe(32)
        with closing(self.shop.connect()) as db, db:
            row = db.execute(
                "INSERT INTO reseller_keys(label, hash) VALUES (?, ?)", (label, digest(token))
            )
            return row.lastrowid, token

    def revoke(self, key_id):
        with closing(self.shop.connect()) as db, db:
            return bool(db.execute("UPDATE reseller_keys SET revoked=1 WHERE id=?", (key_id,)).rowcount)

    def authenticate(self, authorization):
        if not authorization.startswith("Bearer "):
            raise ApiError(401, "Yêu cầu khóa đại lý.")
        minute = int(time.time()) // 60
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT * FROM reseller_keys WHERE hash=? AND revoked=0",
                (digest(authorization[7:]),)
            ).fetchone()
            if row is None:
                raise ApiError(401, "Khóa đại lý không hợp lệ.")
            uses = row["uses"] if row["minute"] == minute else 0
            if uses >= self.limit:
                raise ApiError(429, "Đã vượt giới hạn yêu cầu.")
            db.execute(
                "UPDATE reseller_keys SET minute=?, uses=? WHERE id=?", (minute, uses + 1, row["id"])
            )
            return row["id"]

    def products(self):
        return [
            {"id": row["id"], "name": row["name"], "stock": row["stock"], "price_vnd": price(row["cost"])}
            for row in self.shop.catalog()
        ]

    def checkout(self, key_id, request_key, product, qty):
        if not 8 <= len(request_key) <= 128:
            raise ApiError(400, "Idempotency-Key cần từ 8 đến 128 ký tự.")
        if type(product) is not int or not 1 <= product < 2**63 or type(qty) is not int or not 1 <= qty <= 99:
            raise ApiError(400, "Mã sản phẩm hoặc số lượng không hợp lệ.")
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            previous = db.execute(
                "SELECT o.* FROM reseller_checkouts c JOIN orders o ON o.id=c.order_id "
                "WHERE c.reseller_id=? AND c.request_key=?", (key_id, request_key)
            ).fetchone()
            if previous:
                if (previous["product"], previous["qty"]) != (product, qty):
                    raise ApiError(409, "Khóa yêu cầu đã dùng cho đơn khác.")
                return self.summary(previous)
            item = db.execute("SELECT * FROM products WHERE id=?", (product,)).fetchone()
            if not item or item["stock"] < qty:
                raise ApiError(409, "Sản phẩm không đủ hàng.")
            order, total = uuid4().hex, qty * price(item["cost"])
            db.execute(
                "INSERT INTO orders(id, owner, product, qty, total, delivery) VALUES (?, ?, ?, ?, ?, NULL)",
                (order, -key_id, product, qty, total)
            )
            db.execute(
                "INSERT INTO reseller_checkouts VALUES (?, ?, ?)", (key_id, request_key, order)
            )
            return self.summary(db.execute("SELECT * FROM orders WHERE id=?", (order,)).fetchone())

    def lookup(self, key_id, order=None):
        with closing(self.shop.connect()) as db:
            if order is None:
                rows = db.execute(
                    "SELECT o.* FROM reseller_checkouts c JOIN orders o ON c.order_id=o.id "
                    "WHERE c.reseller_id=? ORDER BY o.rowid DESC LIMIT 100", (key_id,)
                )
                return [self.summary(row) for row in rows]
            row = db.execute(
                "SELECT o.* FROM reseller_checkouts c JOIN orders o ON c.order_id=o.id "
                "WHERE c.reseller_id=? AND c.order_id=?", (key_id, order)
            ).fetchone()
            if row is None:
                raise ApiError(404, "Không tìm thấy đơn.")
            return self.summary(row)

    @staticmethod
    def summary(row):
        return {"id": row["id"], "product_id": row["product"], "quantity": row["qty"],
                "total_vnd": row["total"], "status": "delivered" if row["delivery"] else "pending"}


def handler_for(api, mode="MOCK"):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.dispatch(False)

        def do_POST(self):
            self.dispatch(True)

        def dispatch(self, post):
            try:
                key_id = api.authenticate(self.headers.get("Authorization", ""))
                path = self.path.partition("?")[0]
                status = 200
                if not post and path == "/api/v1/products":
                    result = api.products()
                elif not post and path.startswith("/api/v1/products/"):
                    ident = path.rsplit("/", 1)[-1]
                    result = next((p for p in api.products() if str(p["id"]) == ident), None)
                    if result is None:
                        raise ApiError(404, "Không tìm thấy sản phẩm.")
                elif not post and path == "/api/v1/orders":
                    result = api.lookup(key_id)
                elif not post and path.startswith("/api/v1/orders/"):
                    result = api.lookup(key_id, path.rsplit("/", 1)[-1])
                elif post and path == "/api/v1/orders":
                    if mode != "MOCK":
                        raise ApiError(403, "Chức năng tạo đơn đang khóa.")
                    length = int(self.headers.get("Content-Length", "0"))
                    if not 0 < length <= 4096:
                        raise ValueError
                    body = json.loads(self.rfile.read(length))
                    result = api.checkout(key_id, self.headers.get("Idempotency-Key", ""),
                                          body["product_id"], body["quantity"])
                else:
                    raise ApiError(404, "Đường dẫn không tồn tại.")
            except ApiError as error:
                status, result = error.status, {"error": str(error)}
            except (TypeError, ValueError, KeyError):
                status, result = 400, {"error": "Nội dung yêu cầu không hợp lệ."}
            payload = json.dumps(result, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, format, *args):
            pass

    return Handler


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("serve").add_argument("--port", type=int, default=8081)
    commands.add_parser("issue").add_argument("label")
    commands.add_parser("revoke").add_argument("id", type=int)
    args = parser.parse_args()
    mode = os.getenv("SHOP_MODE", "MOCK")
    if mode != "MOCK":
        raise SystemExit("API đại lý hiện chỉ có danh mục giả lập.")
    api = Resellers(Shop(os.getenv("SHOP_DB", "shop.sqlite")))
    if args.command == "issue":
        print(json.dumps(dict(zip(("id", "token"), api.issue(args.label)))))
    elif args.command == "revoke":
        if not api.revoke(args.id):
            raise SystemExit("Không tìm thấy khóa.")
    else:
        api.shop.seed()
        with ThreadingHTTPServer(("127.0.0.1", args.port), handler_for(api)) as server:
            server.serve_forever()


if __name__ == "__main__":
    main()
