"""Encrypted, one-time digital-code stock for the MOCK storefront."""
import hashlib
import hmac
from contextlib import closing
from secrets import token_bytes

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from schema import migrate


class InternalInventory:
    def __init__(self, shop, key):
        if not isinstance(key, bytes) or len(key) != 32:
            raise ValueError("INTERNAL_INVENTORY_KEY must decode to exactly 32 bytes.")
        self.shop = shop
        self.cipher = AESGCM(key)
        self._fingerprint_key = hmac.digest(
            key, b"bwd-internal-inventory/fingerprint/v1", "sha256",
        )
        migrate(shop.path, "internal_inventory", ((
            """CREATE TABLE internal_inventory_products (
                product INTEGER PRIMARY KEY REFERENCES products(id) ON DELETE RESTRICT
            )""",
            """CREATE TABLE internal_inventory_items (
                id INTEGER PRIMARY KEY,
                product INTEGER NOT NULL REFERENCES internal_inventory_products(product),
                fingerprint TEXT NOT NULL UNIQUE,
                ciphertext BLOB NOT NULL,
                state TEXT NOT NULL CHECK(state IN ('AVAILABLE','RESERVED','DELIVERED')),
                order_id TEXT REFERENCES orders(id),
                UNIQUE(order_id, id),
                CHECK((state='AVAILABLE' AND order_id IS NULL) OR
                      (state IN ('RESERVED','DELIVERED') AND order_id IS NOT NULL))
            )""",
            "CREATE INDEX internal_inventory_available ON internal_inventory_items(product,state,id)",
            """CREATE TABLE internal_inventory_deliveries (
                order_id TEXT PRIMARY KEY REFERENCES orders(id),
                ciphertext BLOB NOT NULL
            )""",
        ),))

    def _fingerprint(self, value):
        return hmac.digest(self._fingerprint_key, value.encode("utf-8"), "sha256").hex()

    def _seal_item(self, ident, product, value):
        nonce = token_bytes(12)
        aad = f"inventory:{product}:{ident}".encode()
        return nonce + self.cipher.encrypt(nonce, value.encode("utf-8"), aad)

    def _open_item(self, ident, product, ciphertext):
        aad = f"inventory:{product}:{ident}".encode()
        return self.cipher.decrypt(ciphertext[:12], ciphertext[12:], aad).decode("utf-8")

    def _seal_delivery(self, order, text):
        nonce = token_bytes(12)
        return nonce + self.cipher.encrypt(nonce, text.encode("utf-8"), order.encode())

    def _open_delivery(self, order, ciphertext):
        return self.cipher.decrypt(ciphertext[:12], ciphertext[12:], order.encode()).decode("utf-8")

    def enable(self, product):
        if type(product) is not int or product <= 0:
            raise ValueError("Mã sản phẩm không hợp lệ.")
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT stock FROM products WHERE id=?", (product,)).fetchone()
            if row is None:
                raise ValueError("Không tìm thấy sản phẩm.")
            mapped = db.execute(
                "SELECT 1 FROM internal_inventory_products WHERE product=?", (product,)
            ).fetchone()
            if mapped is None and row["stock"] != 0:
                raise ValueError("Chỉ gán kho mã cho sản phẩm có tồn kho bằng 0.")
            db.execute("INSERT OR IGNORE INTO internal_inventory_products(product) VALUES (?)", (product,))
            return product

    def add(self, product, lines):
        if type(product) is not int or product <= 0:
            raise ValueError("Mã sản phẩm không hợp lệ.")
        if not isinstance(lines, str) or not lines.strip() or len(lines) > 200_000:
            raise ValueError("Nhập tối đa 200 KB mã số, mỗi mã trên một dòng.")
        values = [line.strip() for line in lines.splitlines() if line.strip()]
        if not values or len(values) > 500 or any(len(value) > 500 for value in values):
            raise ValueError("Nhập từ 1 đến 500 mã; mỗi mã tối đa 500 ký tự.")
        fingerprints = [self._fingerprint(value) for value in values]
        if len(set(fingerprints)) != len(fingerprints):
            raise ValueError("Lô nhập có mã trùng nhau.")
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            mapped = db.execute(
                "SELECT 1 FROM internal_inventory_products WHERE product=?", (product,)
            ).fetchone()
            if mapped is None:
                raise ValueError("Hãy gán sản phẩm vào kho mã trước khi nhập.")
            inserted = []
            for value, fingerprint in zip(values, fingerprints):
                try:
                    cursor = db.execute(
                        "INSERT INTO internal_inventory_items(product,fingerprint,ciphertext,state) "
                        "VALUES (?,? ,X'', 'AVAILABLE')", (product, fingerprint),
                    )
                except Exception as exc:
                    if "UNIQUE constraint failed" in str(exc):
                        raise ValueError("Mã này đã có trong kho.") from None
                    raise
                ident = cursor.lastrowid
                ciphertext = self._seal_item(ident, product, value)
                db.execute("UPDATE internal_inventory_items SET ciphertext=? WHERE id=?",
                           (ciphertext, ident))
                inserted.append(ident)
            available = db.execute(
                "SELECT COUNT(*) FROM internal_inventory_items WHERE product=? AND state='AVAILABLE'",
                (product,),
            ).fetchone()[0]
            db.execute("UPDATE products SET stock=? WHERE id=?", (available, product))
            return len(inserted)

    def summary(self, product):
        with closing(self.shop.connect()) as db:
            row = db.execute(
                "SELECT p.name, COUNT(i.id) AS available FROM internal_inventory_products m "
                "JOIN products p ON p.id=m.product LEFT JOIN internal_inventory_items i "
                "ON i.product=m.product AND i.state='AVAILABLE' WHERE m.product=? GROUP BY p.id",
                (product,),
            ).fetchone()
            return dict(row) if row else None

    def reserve(self, db, order, product, quantity):
        """Reserve exactly one key per paid MOCK quantity inside caller's txn."""
        mapped = db.execute(
            "SELECT 1 FROM internal_inventory_products WHERE product=?", (product,),
        ).fetchone()
        if mapped is None:
            return False
        reserved = db.execute(
            "SELECT COUNT(*) FROM internal_inventory_items WHERE product=? AND order_id=? "
            "AND state IN ('RESERVED','DELIVERED')", (product, order),
        ).fetchone()[0]
        if reserved == quantity:
            return True
        if reserved:
            raise ValueError("Đơn có số mã đã giữ không khớp số lượng.")
        items = db.execute(
            "SELECT id FROM internal_inventory_items WHERE product=? AND state='AVAILABLE' "
            "ORDER BY id LIMIT ?", (product, quantity),
        ).fetchall()
        if len(items) != quantity:
            raise ValueError("Kho mã không đủ; cần đối soát đơn giả lập.")
        encrypted = db.execute(
            "SELECT id,ciphertext FROM internal_inventory_items WHERE product=? AND state='AVAILABLE' "
            "ORDER BY id LIMIT ?", (product, quantity),
        ).fetchall()
        try:
            values = [self._open_item(item["id"], product, item["ciphertext"]) for item in encrypted]
        except InvalidTag:
            raise ValueError("INTERNAL_INVENTORY_KEY không khớp dữ liệu đã lưu.") from None
        body = "Mã sản phẩm:\n" + "\n".join(values)
        if len(body.encode("utf-16-le")) // 2 > 3900:
            raise ValueError("Nội dung giao vượt giới hạn an toàn của Telegram.")
        for item in items:
            changed = db.execute(
                "UPDATE internal_inventory_items SET state='RESERVED',order_id=? "
                "WHERE id=? AND state='AVAILABLE'", (order, item["id"]),
            )
            if changed.rowcount != 1:
                raise ValueError("Kho mã vừa được thay đổi; hãy thử lại.")
        return True

    def allocate(self, db, order, product, quantity):
        """Allocate and persist a complete order delivery in caller's transaction."""
        prior = db.execute(
            "SELECT ciphertext FROM internal_inventory_deliveries WHERE order_id=?", (order,),
        ).fetchone()
        if prior:
            return self._open_delivery(order, prior["ciphertext"])
        mapped = db.execute(
            "SELECT 1 FROM internal_inventory_products WHERE product=?", (product,),
        ).fetchone()
        if mapped is None:
            return None
        items = db.execute(
            "SELECT id,ciphertext FROM internal_inventory_items WHERE product=? "
            "AND order_id=? AND state='RESERVED' ORDER BY id LIMIT ?", (product, order, quantity),
        ).fetchall()
        if len(items) != quantity:
            raise ValueError("Kho mã chưa được giữ trọn cho đơn này.")
        if len(items) != quantity:
            raise ValueError("Kho mã không đủ; cần đối soát đơn giả lập.")
        values = []
        for item in items:
            try:
                values.append(self._open_item(item["id"], product, item["ciphertext"]))
            except InvalidTag:
                raise ValueError("INTERNAL_INVENTORY_KEY không khớp dữ liệu đã lưu.") from None
        body = "Mã sản phẩm:\n" + "\n".join(values)
        if len(body.encode("utf-16-le")) // 2 > 3900:
            raise ValueError("Nội dung giao vượt giới hạn an toàn của Telegram.")
        for item in items:
            changed = db.execute(
                "UPDATE internal_inventory_items SET state='DELIVERED',order_id=? "
                "WHERE id=? AND order_id=? AND state='RESERVED'", (order, item["id"], order),
            )
            if changed.rowcount != 1:
                raise ValueError("Kho mã vừa được thay đổi; hãy thử lại.")
        db.execute("INSERT INTO internal_inventory_deliveries(order_id,ciphertext) VALUES (?,?)",
                   (order, self._seal_delivery(order, body)))
        db.execute("UPDATE orders SET delivery=? WHERE id=?", ("INTERNAL_INVENTORY", order))
        return body

    def delivery_for_order(self, order):
        with closing(self.shop.connect()) as db:
            row = db.execute(
                "SELECT ciphertext FROM internal_inventory_deliveries WHERE order_id=?", (order,),
            ).fetchone()
        if row is None:
            raise ValueError("Không tìm thấy bản giao kho mã đã lưu.")
        try:
            return self._open_delivery(order, row["ciphertext"])
        except InvalidTag:
            raise ValueError("INTERNAL_INVENTORY_KEY không khớp dữ liệu đã lưu.") from None
