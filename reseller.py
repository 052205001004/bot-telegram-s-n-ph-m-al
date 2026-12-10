"""Loopback HTTP API for reseller catalog and mock orders."""
import argparse
import hashlib
import json
import os
import secrets
import time
from datetime import datetime, timedelta, timezone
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
            """)), (
                """CREATE TABLE reseller_profiles (
                    owner INTEGER PRIMARY KEY,
                    label TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('PENDING','APPROVED','SUSPENDED')),
                    approved_by INTEGER,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )""",
                "ALTER TABLE reseller_keys ADD COLUMN profile_owner INTEGER REFERENCES reseller_profiles(owner)",
                "ALTER TABLE reseller_keys ADD COLUMN expires_at TEXT",
                "ALTER TABLE reseller_keys ADD COLUMN scopes TEXT NOT NULL DEFAULT '[\"catalog:read\",\"orders:read\",\"orders:create\",\"orders:confirm_mock\"]'",
                "ALTER TABLE reseller_keys ADD COLUMN last_used_at TEXT",
                """CREATE TABLE reseller_key_usage (
                    id INTEGER PRIMARY KEY,
                    key_id INTEGER NOT NULL REFERENCES reseller_keys(id),
                    scope TEXT NOT NULL,
                    route TEXT NOT NULL,
                    used_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )""",
                "CREATE INDEX reseller_profile_status ON reseller_profiles(status,created_at)",
            ), (
                """CREATE TABLE reseller_profile_events (
                    id INTEGER PRIMARY KEY,
                    owner INTEGER NOT NULL,
                    event TEXT NOT NULL CHECK(event IN ('APPLIED','APPROVED','SUSPENDED','KEY_CREATED','KEY_ROTATED','KEY_REVOKED')),
                    actor INTEGER,
                    key_id INTEGER,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )""",
                "CREATE INDEX reseller_profile_events_owner ON reseller_profile_events(owner,id)",
            ), (
                # Legacy keys get a defined 90-day grace period from upgrade time.
                "UPDATE reseller_keys SET expires_at=datetime('now','+90 days') WHERE expires_at IS NULL",
            )))

    @staticmethod
    def validate_label(label):
        label = label.strip() if isinstance(label, str) else ""
        if not 1 <= len(label) <= 120 or any(ord(char) < 32 for char in label):
            raise ValueError("Tên đại lý cần có từ 1 đến 120 ký tự.")
        return label

    def apply(self, owner, label):
        if type(owner) is not int or not 0 < owner < 2**63:
            raise ValueError("Tài khoản Telegram không hợp lệ.")
        label = self.validate_label(label)
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            inserted = db.execute("INSERT OR IGNORE INTO reseller_profiles(owner,label,status) VALUES (?,?,'PENDING')",
                                  (owner, label)).rowcount
            if inserted:
                db.execute("INSERT INTO reseller_profile_events(owner,event) VALUES (?,'APPLIED')", (owner,))
            row = db.execute("SELECT status,label FROM reseller_profiles WHERE owner=?", (owner,)).fetchone()
            if row["label"] != label and row["status"] == "PENDING":
                db.execute("UPDATE reseller_profiles SET label=?,changed_at=CURRENT_TIMESTAMP WHERE owner=?",
                           (label, owner))
            return row["status"]

    def profile(self, owner):
        with closing(self.shop.connect()) as db:
            row = db.execute("SELECT owner,label,status FROM reseller_profiles WHERE owner=?", (owner,)).fetchone()
            key = db.execute(
                "SELECT id,revoked,expires_at,last_used_at FROM reseller_keys WHERE profile_owner=? "
                "ORDER BY id DESC LIMIT 1", (owner,),
            ).fetchone()
        return {"profile": dict(row) if row else None, "key": dict(key) if key else None}

    def approve(self, owner, actor):
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            changed = db.execute(
                "UPDATE reseller_profiles SET status='APPROVED',approved_by=?,changed_at=CURRENT_TIMESTAMP "
                "WHERE owner=? AND status='PENDING'", (actor, owner),
            ).rowcount
            if changed:
                db.execute("INSERT INTO reseller_profile_events(owner,event,actor) VALUES (?,'APPROVED',?)",
                           (owner, actor))
            return bool(changed)

    def suspend(self, owner, actor):
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            changed = db.execute(
                "UPDATE reseller_profiles SET status='SUSPENDED',approved_by=?,changed_at=CURRENT_TIMESTAMP "
                "WHERE owner=? AND status='APPROVED'", (actor, owner),
            ).rowcount
            if changed:
                db.execute("UPDATE reseller_keys SET revoked=1 WHERE profile_owner=? AND revoked=0", (owner,))
                db.execute("INSERT INTO reseller_profile_events(owner,event,actor) VALUES (?,'SUSPENDED',?)",
                           (owner, actor))
            return bool(changed)

    def _profile_key(self, owner, *, create):
        token = secrets.token_urlsafe(32)
        expiry = (datetime.now(timezone.utc) + timedelta(days=90)).strftime("%Y-%m-%d %H:%M:%S")
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            profile = db.execute("SELECT status,label FROM reseller_profiles WHERE owner=?", (owner,)).fetchone()
            if profile is None or profile["status"] != "APPROVED":
                raise ValueError("Hồ sơ đại lý chưa được duyệt hoặc đang tạm dừng.")
            if create:
                existing = db.execute(
                    "SELECT id FROM reseller_keys WHERE profile_owner=? AND revoked=0", (owner,),
                ).fetchone()
                if existing:
                    raise ValueError("Đại lý đã có khóa đang hoạt động; dùng /api_key_rotate.")
                key_id = db.execute(
                    "INSERT INTO reseller_keys(label,hash,profile_owner,expires_at) VALUES (?,?,?,?)",
                    (profile["label"], digest(token), owner, expiry),
                ).lastrowid
                db.execute("INSERT INTO reseller_profile_events(owner,event,key_id) VALUES (?,'KEY_CREATED',?)",
                           (owner, key_id))
            else:
                updated = db.execute(
                    "UPDATE reseller_keys SET hash=?,expires_at=?,last_used_at=NULL "
                    "WHERE profile_owner=? AND revoked=0 RETURNING id", (digest(token), expiry, owner),
                )
                result = updated.fetchone()
                if result is None:
                    raise ValueError("Không có khóa đang hoạt động để xoay vòng.")
                key_id = result[0]
                db.execute("INSERT INTO reseller_profile_events(owner,event,key_id) VALUES (?,'KEY_ROTATED',?)",
                           (owner, key_id))
            return token

    def create_profile_key(self, owner):
        return self._profile_key(owner, create=True)

    def rotate_profile_key(self, owner):
        return self._profile_key(owner, create=False)

    def revoke_profile_key(self, owner):
        with closing(self.shop.connect()) as db, db:
            keys = db.execute(
                "SELECT id FROM reseller_keys WHERE profile_owner=? AND revoked=0", (owner,),
            ).fetchall()
            changed = db.execute(
                "UPDATE reseller_keys SET revoked=1 WHERE profile_owner=? AND revoked=0", (owner,),
            ).rowcount
            if changed:
                db.executemany(
                    "INSERT INTO reseller_profile_events(owner,event,key_id) VALUES (?,'KEY_REVOKED',?)",
                    ((owner, row["id"]) for row in keys),
                )
            return bool(changed)

    def pending_profiles(self, limit=50):
        with closing(self.shop.connect()) as db:
            return db.execute(
                "SELECT owner,label,created_at FROM reseller_profiles WHERE status='PENDING' "
                "ORDER BY created_at LIMIT ?", (min(max(int(limit), 1), 100),),
            ).fetchall()

    def record_usage(self, key_id, scope, route):
        with closing(self.shop.connect()) as db, db:
            db.execute(
                "INSERT INTO reseller_key_usage(key_id,scope,route) VALUES (?,?,?)",
                (key_id, (scope or "unknown")[:40], route[:100]),
            )

    def issue(self, label):
        token = secrets.token_urlsafe(32)
        expiry = (datetime.now(timezone.utc) + timedelta(days=90)).strftime("%Y-%m-%d %H:%M:%S")
        with closing(self.shop.connect()) as db, db:
            row = db.execute(
                "INSERT INTO reseller_keys(label, hash, expires_at) VALUES (?, ?, ?)",
                (label, digest(token), expiry),
            )
            return row.lastrowid, token

    def revoke(self, key_id):
        with closing(self.shop.connect()) as db, db:
            return bool(db.execute("UPDATE reseller_keys SET revoked=1 WHERE id=?", (key_id,)).rowcount)

    def rotate(self, key_id):
        token = secrets.token_urlsafe(32)
        expiry = (datetime.now(timezone.utc) + timedelta(days=90)).strftime("%Y-%m-%d %H:%M:%S")
        with closing(self.shop.connect()) as db, db:
            updated = db.execute(
                "UPDATE reseller_keys SET hash=?,expires_at=?,last_used_at=NULL WHERE id=? AND revoked=0",
                (digest(token), expiry, key_id)
            )
            return token if updated.rowcount else None

    def authenticate(self, authorization, required_scope=None):
        if not authorization.startswith("Bearer "):
            raise ApiError(401, "Yêu cầu khóa đại lý.")
        minute = int(time.time()) // 60
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT k.*,p.status AS profile_status FROM reseller_keys k "
                "LEFT JOIN reseller_profiles p ON p.owner=k.profile_owner "
                "WHERE k.hash=? AND k.revoked=0",
                (digest(authorization[7:]),)
            ).fetchone()
            if (row is None or row["expires_at"] is None
                    or row["expires_at"] <= datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
                    or (row["profile_owner"] is not None and row["profile_status"] != "APPROVED")):
                raise ApiError(401, "Khóa đại lý không hợp lệ.")
            try:
                scopes = json.loads(row["scopes"])
            except (TypeError, ValueError):
                raise ApiError(401, "Phạm vi khóa đại lý không hợp lệ.") from None
            allowed_scopes = {"catalog:read", "orders:read", "orders:create", "orders:confirm_mock"}
            if (not isinstance(scopes, list)
                    or any(not isinstance(scope, str) or scope not in allowed_scopes for scope in scopes)
                    or len(set(scopes)) != len(scopes)):
                raise ApiError(401, "Phạm vi khóa đại lý không hợp lệ.")
            if required_scope is not None and required_scope not in scopes:
                raise ApiError(403, "Khóa đại lý không có quyền cho thao tác này.")
            uses = row["uses"] if row["minute"] == minute else 0
            if uses >= self.limit:
                raise ApiError(429, "Đã vượt giới hạn yêu cầu.")
            db.execute(
                "UPDATE reseller_keys SET minute=?, uses=?,last_used_at=CURRENT_TIMESTAMP WHERE id=?",
                (minute, uses + 1, row["id"])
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
                "INSERT INTO orders(id, owner, product, qty, total, delivery, created_at) "
                "VALUES (?, ?, ?, ?, ?, NULL, CURRENT_TIMESTAMP)",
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
            key_id = None
            path = urlsplit(self.path).path
            if not post and path.startswith("/api/v1/products"):
                scope = "catalog:read"
            elif not post and path.startswith("/api/v1/orders"):
                scope = "orders:read"
            elif post and path == "/api/v1/orders":
                scope = "orders:create"
            elif post and path.startswith("/api/v1/orders/") and path.endswith("/mock-confirm"):
                scope = "orders:confirm_mock"
            else:
                scope = None
            try:
                key_id = api.authenticate(self.headers.get("Authorization", ""), scope)
                url = urlsplit(self.path)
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
            if key_id is not None:
                api.record_usage(key_id, scope, path)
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
