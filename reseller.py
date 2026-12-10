"""Loopback HTTP API for reseller catalog and mock orders."""
import argparse
import hashlib
import json
import os
import secrets
import time
from contextlib import closing
from schema import migrate, statements
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from shop import Shop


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
        migrate(shop.path, "reseller", (tuple(statements("""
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
            """)),))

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

    def rotate(self, key_id):
        token = secrets.token_urlsafe(32)
        with closing(self.shop.connect()) as db, db:
            updated = db.execute(
                "UPDATE reseller_keys SET hash=? WHERE id=? AND revoked=0",
                (digest(token), key_id)
            )
            return token if updated.rowcount else None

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

    def products(self, limit=100, offset=0):
        with closing(self.shop.connect()) as db:
            rows = db.execute(
                "SELECT * FROM products ORDER BY id LIMIT ? OFFSET ?", (limit, offset)
            ).fetchall()
            return [
                {"id": row["id"], "name": row["name"], "stock": row["stock"],
                 "price_vnd": self.shop.mock_price(row, db)}
                for row in rows
            ]

    def product(self, product_id):
        with closing(self.shop.connect()) as db:
            row = db.execute("SELECT * FROM products WHERE CAST(id AS TEXT)=?", (product_id,)).fetchone()
        if row is None:
            raise ApiError(404, "Không tìm thấy sản phẩm.")
        return {"id": row["id"], "name": row["name"], "stock": row["stock"],
                "price_vnd": self.shop.mock_price(row)}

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
            order, total = uuid4().hex, qty * self.shop.mock_price(item, db)
            db.execute(
                "INSERT INTO orders(id, owner, product, qty, total, delivery) VALUES (?, ?, ?, ?, ?, NULL)",
                (order, -key_id, product, qty, total)
            )
            db.execute(
                "INSERT INTO reseller_checkouts VALUES (?, ?, ?)", (key_id, request_key, order)
            )
            return self.summary(db.execute("SELECT * FROM orders WHERE id=?", (order,)).fetchone())

    def lookup(self, key_id, order=None, limit=100, offset=0):
        with closing(self.shop.connect()) as db:
            if order is None:
                rows = db.execute(
                    "SELECT o.* FROM reseller_checkouts c JOIN orders o ON c.order_id=o.id "
                    "WHERE c.reseller_id=? ORDER BY o.rowid DESC LIMIT ? OFFSET ?", (key_id, limit, offset)
                )
                return [self.summary(row) for row in rows]
            row = db.execute(
                "SELECT o.* FROM reseller_checkouts c JOIN orders o ON c.order_id=o.id "
                "WHERE c.reseller_id=? AND c.order_id=?", (key_id, order)
            ).fetchone()
            if row is None:
                raise ApiError(404, "Không tìm thấy đơn.")
            return self.summary(row)

    def confirm_mock(self, key_id, order, amount):
        self.lookup(key_id, order)
        if type(amount) is not int:
            raise ApiError(400, "Số tiền phải là số nguyên VND.")
        try:
            self.shop.confirm_mock(-key_id, order, amount)
            delivery = self.shop.fulfill_mock(order)
        except ValueError as error:
            raise ApiError(409, str(error)) from None
        if delivery is None:
            raise ApiError(409, "Đơn chưa giao được.")
        result = self.lookup(key_id, order)
        result["mock_delivery"] = delivery
        return result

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
                url = urlsplit(self.path)
                path = url.path
                filters = parse_qs(url.query, max_num_fields=8)
                limit = int(filters.get("limit", ["100"])[0])
                offset = int(filters.get("offset", ["0"])[0])
                if not 1 <= limit <= 100 or not 0 <= offset < 2**63:
                    raise ValueError
                status = 200
                if not post and path == "/api/v1/products":
                    result = api.products(limit, offset)
                elif not post and path.startswith("/api/v1/products/"):
                    result = api.product(path.rsplit("/", 1)[-1])
                elif not post and path == "/api/v1/orders":
                    result = api.lookup(key_id, limit=limit, offset=offset)
                elif not post and path.startswith("/api/v1/orders/"):
                    result = api.lookup(key_id, path.rsplit("/", 1)[-1])
                elif post and path.startswith("/api/v1/orders/") and path.endswith("/mock-confirm"):
                    if mode != "MOCK":
                        raise ApiError(403, "Chức năng xác nhận giả lập đang khóa.")
                    components = path.split("/")
                    if len(components) != 6 or not components[4]:
                        raise ApiError(404, "Đường dẫn không tồn tại.")
                    length = int(self.headers.get("Content-Length", "0"))
                    if not 0 < length <= 4096:
                        raise ValueError
                    body = json.loads(self.rfile.read(length))
                    result = api.confirm_mock(key_id, components[4], body["total_vnd"])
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
    commands.add_parser("rotate").add_argument("id", type=int)
    args = parser.parse_args()
    mode = os.getenv("SHOP_MODE", "MOCK")
    if mode != "MOCK":
        raise SystemExit("API đại lý hiện chỉ có danh mục giả lập.")
    api = Resellers(Shop(os.getenv("SHOP_DB", "shop.sqlite")))
    if args.command == "issue":
        print(json.dumps(dict(zip(("id", "token"), api.issue(args.label)))))
    elif args.command == "rotate":
        token = api.rotate(args.id)
        if token is None:
            raise SystemExit("Không tìm thấy khóa đang hoạt động.")
        print(json.dumps({"id": args.id, "token": token}))
    elif args.command == "revoke":
        if not api.revoke(args.id):
            raise SystemExit("Không tìm thấy khóa.")
    else:
        api.shop.seed()
        with ThreadingHTTPServer(("127.0.0.1", args.port), handler_for(api)) as server:
            server.serve_forever()


if __name__ == "__main__":
    main()
