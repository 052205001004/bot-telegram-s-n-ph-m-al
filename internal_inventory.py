"""Encrypted, one-time digital-code stock for the MOCK storefront."""
import hashlib
import hmac
import csv
import io
import zipfile
from datetime import datetime, timezone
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
        ), (
            "DROP INDEX internal_inventory_available",
            """CREATE TABLE internal_inventory_batches (
                id INTEGER PRIMARY KEY,
                product INTEGER NOT NULL REFERENCES internal_inventory_products(product),
                source TEXT NOT NULL CHECK(source IN ('TXT','CSV','XLSX','TEXT')),
                item_count INTEGER NOT NULL CHECK(item_count > 0),
                expires_at TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            "ALTER TABLE internal_inventory_items RENAME TO internal_inventory_items_v1",
            """CREATE TABLE internal_inventory_items (
                id INTEGER PRIMARY KEY,
                product INTEGER NOT NULL REFERENCES internal_inventory_products(product),
                batch_id INTEGER REFERENCES internal_inventory_batches(id),
                fingerprint TEXT NOT NULL UNIQUE,
                ciphertext BLOB NOT NULL,
                state TEXT NOT NULL CHECK(state IN ('AVAILABLE','RESERVED','DELIVERED','EXPIRED','REVOKED')),
                order_id TEXT REFERENCES orders(id),
                expires_at TEXT,
                UNIQUE(order_id, id),
                CHECK((state IN ('AVAILABLE','EXPIRED','REVOKED') AND order_id IS NULL) OR
                      (state IN ('RESERVED','DELIVERED') AND order_id IS NOT NULL))
            )""",
            """INSERT INTO internal_inventory_items(id,product,fingerprint,ciphertext,state,order_id)
               SELECT id,product,fingerprint,ciphertext,state,order_id FROM internal_inventory_items_v1""",
            "DROP TABLE internal_inventory_items_v1",
            "CREATE INDEX internal_inventory_available ON internal_inventory_items(product,state,id)",
            """CREATE TABLE internal_inventory_audit (
                id INTEGER PRIMARY KEY,
                product INTEGER NOT NULL REFERENCES internal_inventory_products(product),
                batch_id INTEGER REFERENCES internal_inventory_batches(id),
                action TEXT NOT NULL CHECK(action IN ('IMPORT','EXPIRE','REVOKE')),
                quantity INTEGER NOT NULL CHECK(quantity > 0),
                reason TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
        ), (
            "ALTER TABLE internal_inventory_batches ADD COLUMN cost_vnd INTEGER NOT NULL DEFAULT 0 CHECK(cost_vnd >= 0)",
            "ALTER TABLE internal_inventory_batches ADD COLUMN received_at TEXT NOT NULL DEFAULT ''",
            "UPDATE internal_inventory_batches SET received_at=created_at WHERE received_at=''",
            "DROP INDEX internal_inventory_available",
            "ALTER TABLE internal_inventory_items RENAME TO internal_inventory_items_v2",
            """CREATE TABLE internal_inventory_items (
                id INTEGER PRIMARY KEY,
                product INTEGER NOT NULL REFERENCES internal_inventory_products(product),
                batch_id INTEGER REFERENCES internal_inventory_batches(id),
                fingerprint TEXT NOT NULL UNIQUE,
                ciphertext BLOB NOT NULL,
                state TEXT NOT NULL CHECK(state IN ('AVAILABLE','RESERVED','DELIVERED','EXPIRED','REVOKED','QUARANTINED','DEFECTIVE')),
                order_id TEXT REFERENCES orders(id),
                expires_at TEXT,
                UNIQUE(order_id, id),
                CHECK((state IN ('AVAILABLE','EXPIRED','REVOKED','QUARANTINED','DEFECTIVE') AND order_id IS NULL) OR
                      (state IN ('RESERVED','DELIVERED') AND order_id IS NOT NULL))
            )""",
            """INSERT INTO internal_inventory_items(id,product,batch_id,fingerprint,ciphertext,state,order_id,expires_at)
               SELECT id,product,batch_id,fingerprint,ciphertext,state,order_id,expires_at FROM internal_inventory_items_v2""",
            "DROP TABLE internal_inventory_items_v2",
            "CREATE INDEX internal_inventory_available ON internal_inventory_items(product,state,expires_at,id)",
            "CREATE INDEX internal_inventory_batch_summary ON internal_inventory_items(batch_id,state)",
        )))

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

    @staticmethod
    def _expiry_timestamp(value):
        if value is None or value == "":
            return None
        if not isinstance(value, str):
            raise ValueError("Ngày hết hạn phải là ISO-8601 có múi giờ.")
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                raise ValueError
            return parsed.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            raise ValueError("Ngày hết hạn phải là ISO-8601 có múi giờ.") from None

    def _expire_due(self, db, *, now=None):
        timestamp = now or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        rows = db.execute(
            "SELECT id,product,batch_id FROM internal_inventory_items "
            "WHERE state='AVAILABLE' AND expires_at IS NOT NULL AND expires_at<=?",
            (timestamp,),
        ).fetchall()
        if not rows:
            return 0
        db.executemany(
            "UPDATE internal_inventory_items SET state='EXPIRED' WHERE id=? AND state='AVAILABLE'",
            ((row["id"],) for row in rows),
        )
        grouped = {}
        for row in rows:
            grouped[(row["product"], row["batch_id"])] = grouped.get((row["product"], row["batch_id"]), 0) + 1
        for (product, batch), count in grouped.items():
            available = db.execute(
                "SELECT COUNT(*) FROM internal_inventory_items WHERE product=? AND state='AVAILABLE'",
                (product,),
            ).fetchone()[0]
            db.execute("UPDATE products SET stock=? WHERE id=?", (available, product))
            db.execute(
                "INSERT INTO internal_inventory_audit(product,batch_id,action,quantity,reason) "
                "VALUES (?,?,'EXPIRE',?,'Automatic expiry')", (product, batch, count),
            )
        return len(rows)

    def expire_due(self):
        """Commit expiry cleanup separately so a later rejected payment can't undo it."""
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            return self._expire_due(db)

    def add(self, product, lines, *, source="TEXT", expires_at=None, cost_vnd=0):
        if type(product) is not int or product <= 0:
            raise ValueError("Mã sản phẩm không hợp lệ.")
        if not isinstance(lines, str) or not lines.strip() or len(lines) > 200_000:
            raise ValueError("Nhập tối đa 200 KB mã số, mỗi mã trên một dòng.")
        values = [line.strip() for line in lines.splitlines() if line.strip()]
        if not values or len(values) > 500 or any(len(value) > 500 for value in values):
            raise ValueError("Nhập từ 1 đến 500 mã; mỗi mã tối đa 500 ký tự.")
        if source not in ("TXT", "CSV", "XLSX", "TEXT"):
            raise ValueError("Nguồn nhập không hợp lệ.")
        expiry = self._expiry_timestamp(expires_at)
        if type(cost_vnd) is not int or not 0 <= cost_vnd <= 10**12:
            raise ValueError("Giá vốn mỗi mã phải là số VND không âm hợp lệ.")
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
            batch = db.execute(
                "INSERT INTO internal_inventory_batches(product,source,item_count,expires_at,cost_vnd,received_at) "
                "VALUES (?,?,?,?,?,?)", (product, source, len(values), expiry, cost_vnd,
                                            datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")),
            )
            batch_id = batch.lastrowid
            inserted = []
            for value, fingerprint in zip(values, fingerprints):
                try:
                    cursor = db.execute(
                        "INSERT INTO internal_inventory_items(product,batch_id,fingerprint,ciphertext,state,expires_at) "
                        "VALUES (?,?,?,X'', 'AVAILABLE',?)", (product, batch_id, fingerprint, expiry),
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
            db.execute(
                "INSERT INTO internal_inventory_audit(product,batch_id,action,quantity,reason) "
                "VALUES (?,?,'IMPORT',?,'Encrypted stock import')", (product, batch_id, len(inserted)),
            )
            return len(inserted)

    @staticmethod
    def _parse_csv_values(content):
        if not isinstance(content, bytes) or not 1 <= len(content) <= 200_000:
            raise ValueError("Tệp CSV phải có kích thước từ 1 đến 200 KB.")
        try:
            text = content.decode("utf-8-sig")
            rows = list(csv.reader(io.StringIO(text, newline="")))
        except (UnicodeError, csv.Error):
            raise ValueError("Tệp CSV cần mã hóa UTF-8 hợp lệ.") from None
        values = []
        for row in rows:
            if not row or all(not cell.strip() for cell in row):
                continue
            if len(row) != 1:
                raise ValueError("CSV chỉ được có một cột chứa mỗi mã.")
            value = row[0].strip()
            if value.casefold() in ("license", "code", "key", "mã", "mã hàng") and not values:
                continue
            values.append(value)
            if len(values) > 500:
                raise ValueError("Mỗi lần nhập tối đa 500 mã.")
        if not values:
            raise ValueError("Tệp không có mã để nhập.")
        return values

    def import_csv(self, product, content, *, expires_at=None, cost_vnd=0):
        values = self._parse_csv_values(content)
        return self.add(product, "\n".join(values), source="CSV", expires_at=expires_at, cost_vnd=cost_vnd)

    @staticmethod
    def _parse_xlsx_values(content):
        if not isinstance(content, bytes) or not 1 <= len(content) <= 2_500_000:
            raise ValueError("Tệp XLSX phải có kích thước từ 1 đến 2,5 MB.")
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                entries = archive.infolist()
                if len(entries) > 100 or sum(item.file_size for item in entries) > 10_000_000:
                    raise ValueError("Tệp XLSX vượt giới hạn giải nén.")
            from openpyxl import load_workbook
            workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=False)
            sheet = workbook.active
            values = []
            for row in sheet.iter_rows():
                nonempty = [cell for cell in row if cell.value is not None]
                if not nonempty:
                    continue
                if len(nonempty) != 1 or nonempty[0].column != 1:
                    raise ValueError("XLSX chỉ được có một cột chứa mỗi mã.")
                cell = nonempty[0]
                if cell.data_type == "f" or not isinstance(cell.value, str):
                    raise ValueError("Mỗi ô mã trong XLSX phải là văn bản tĩnh, không phải công thức.")
                value = cell.value.strip()
                if value.casefold() in ("license", "code", "key", "mã", "mã hàng") and not values:
                    continue
                if value:
                    values.append(value)
                if len(values) > 500:
                    raise ValueError("Mỗi lần nhập tối đa 500 mã.")
            workbook.close()
        except ValueError:
            raise
        except (OSError, KeyError, zipfile.BadZipFile, Exception) as error:
            raise ValueError("Không thể đọc tệp XLSX hợp lệ.") from error
        if not values:
            raise ValueError("Tệp không có mã để nhập.")
        return values

    def import_xlsx(self, product, content, *, expires_at=None, cost_vnd=0):
        values = self._parse_xlsx_values(content)
        return self.add(product, "\n".join(values), source="XLSX", expires_at=expires_at, cost_vnd=cost_vnd)

    def preview_import(self, product, source, content):
        """Validate a TXT/CSV/XLSX file and return only counts and masked samples."""
        if source == "CSV":
            values = self._parse_csv_values(content)
        elif source == "XLSX":
            values = self._parse_xlsx_values(content)
        elif source == "TXT":
            if not isinstance(content, bytes) or not 1 <= len(content) <= 200_000:
                raise ValueError("Tệp TXT phải có kích thước từ 1 đến 200 KB.")
            try:
                values = content.decode("utf-8-sig").splitlines()
            except UnicodeError:
                raise ValueError("Tệp TXT cần mã hóa UTF-8 hợp lệ.") from None
            values = [value.strip() for value in values if value.strip()]
            if not values or len(values) > 500 or any(len(value) > 500 for value in values):
                raise ValueError("Nhập từ 1 đến 500 mã; mỗi mã tối đa 500 ký tự.")
        elif source == "TEXT":
            if not isinstance(content, str) or not content.strip() or len(content) > 200_000:
                raise ValueError("Nhập tối đa 200 KB mã số, mỗi mã trên một dòng.")
            values = [value.strip() for value in content.splitlines() if value.strip()]
            if not values or len(values) > 500 or any(len(value) > 500 for value in values):
                raise ValueError("Nhập từ 1 đến 500 mã; mỗi mã tối đa 500 ký tự.")
        else:
            raise ValueError("Định dạng nhập không hỗ trợ.")
        fingerprints = [self._fingerprint(value) for value in values]
        if len(values) > 500 or len(set(fingerprints)) != len(fingerprints):
            raise ValueError("Lô nhập có mã trùng hoặc vượt quá 500 mã.")
        with closing(self.shop.connect()) as db:
            mapped = db.execute("SELECT 1 FROM internal_inventory_products WHERE product=?", (product,)).fetchone()
            if mapped is None:
                raise ValueError("Hãy gán sản phẩm vào kho mã trước khi nhập.")
            existing = {row[0] for row in db.execute(
                "SELECT fingerprint FROM internal_inventory_items WHERE fingerprint IN (" +
                ",".join("?" for _ in fingerprints) + ")", fingerprints,
            )} if fingerprints else set()
        duplicates = len(existing)
        sample = [f"{value[0]}{'•' * min(max(len(value) - 2, 1), 16)}{value[-1]}" if len(value) > 2
                  else "•" * len(value) for value in values[:5]]
        return {"count": len(values), "duplicate_count": duplicates, "ready": duplicates == 0, "sample": sample}

    def summary(self, product):
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            self._expire_due(db)
            row = db.execute(
                "SELECT p.name, SUM(i.state='AVAILABLE') AS available, "
                "SUM(i.state='RESERVED') AS reserved, SUM(i.state='DELIVERED') AS sold, "
                "SUM(i.state='EXPIRED') AS expired, SUM(i.state='QUARANTINED') AS quarantined, "
                "SUM(i.state='DEFECTIVE') AS defective, SUM(i.state='DELIVERED') AS delivered "
                "FROM internal_inventory_products m "
                "JOIN products p ON p.id=m.product LEFT JOIN internal_inventory_items i "
                "ON i.product=m.product WHERE m.product=? GROUP BY p.id",
                (product,),
            ).fetchone()
            if not row:
                return None
            result = {key: (0 if row[key] is None else row[key]) for key in row.keys()}
            result["low_stock"] = result["available"] <= 3
            return result

    def admin_items(self, limit=500):
        if type(limit) is not int or not 1 <= limit <= 5000:
            raise ValueError("Giới hạn xem kho không hợp lệ.")
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            self._expire_due(db)
            return db.execute(
                "SELECT i.id,i.product,p.name,i.batch_id,i.state,i.expires_at,b.cost_vnd,b.received_at "
                "FROM internal_inventory_items i JOIN products p ON p.id=i.product "
                "LEFT JOIN internal_inventory_batches b ON b.id=i.batch_id "
                "ORDER BY i.id DESC LIMIT ?", (limit,),
            ).fetchall()

    def quarantine_items(self, product, item_ids, reason, *, state="QUARANTINED"):
        """Mark available MOCK items unusable; this function never reads the codes."""
        if (type(product) is not int or product <= 0 or not isinstance(item_ids, (list, tuple))
                or not 1 <= len(item_ids) <= 500 or any(type(item) is not int or item <= 0 for item in item_ids)
                or len(set(item_ids)) != len(item_ids) or not isinstance(reason, str)
                or not 1 <= len(reason.strip()) <= 200 or state not in ("QUARANTINED", "DEFECTIVE")):
            raise ValueError("Điều chỉnh tồn kho không hợp lệ; cần ghi lý do.")
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            changed = db.execute(
                f"UPDATE internal_inventory_items SET state=? WHERE product=? AND state='AVAILABLE' "
                f"AND id IN ({','.join('?' for _ in item_ids)})", (state, product, *item_ids),
            ).rowcount
            if changed != len(item_ids):
                raise ValueError("Có mã không còn khả dụng; không thay đổi tồn kho.")
            available = db.execute(
                "SELECT COUNT(*) FROM internal_inventory_items WHERE product=? AND state='AVAILABLE'", (product,),
            ).fetchone()[0]
            db.execute("UPDATE products SET stock=? WHERE id=?", (available, product))
            db.execute("INSERT INTO internal_inventory_audit(product,action,quantity,reason) VALUES (?,'REVOKE',?,?)",
                       (product, len(item_ids), f"{state}: {reason.strip()}"))
            return changed

    def batch_report(self, limit=500):
        """Aggregate export only. Ciphertext and delivery values are never selected."""
        if type(limit) is not int or not 1 <= limit <= 5000:
            raise ValueError("Giới hạn báo cáo kho không hợp lệ.")
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            self._expire_due(db)
            return db.execute(
                "SELECT b.id,b.product,p.name,b.source,b.item_count,b.cost_vnd,b.received_at,b.expires_at,"
                "SUM(i.state='AVAILABLE') AS available,SUM(i.state='RESERVED') AS reserved,"
                "SUM(i.state='DELIVERED') AS delivered,SUM(i.state='DEFECTIVE') AS defective,"
                "SUM(i.state='QUARANTINED') AS quarantined,SUM(i.state='EXPIRED') AS expired "
                "FROM internal_inventory_batches b JOIN products p ON p.id=b.product "
                "LEFT JOIN internal_inventory_items i ON i.batch_id=b.id "
                "GROUP BY b.id ORDER BY b.id DESC LIMIT ?", (limit,),
            ).fetchall()

    def expire_items(self, product, item_ids, reason):
        if (type(product) is not int or product <= 0 or not isinstance(item_ids, (list, tuple))
                or not 1 <= len(item_ids) <= 500 or any(type(item) is not int or item <= 0 for item in item_ids)
                or len(set(item_ids)) != len(item_ids) or not isinstance(reason, str)
                or not 1 <= len(reason.strip()) <= 200):
            raise ValueError("Điều chỉnh tồn kho không hợp lệ; cần ghi lý do.")
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            changed = db.execute(
                f"UPDATE internal_inventory_items SET state='EXPIRED' WHERE product=? "
                f"AND state='AVAILABLE' AND id IN ({','.join('?' for _ in item_ids)})",
                (product, *item_ids),
            ).rowcount
            if changed != len(item_ids):
                raise ValueError("Có mã không còn khả dụng; không thay đổi tồn kho.")
            available = db.execute(
                "SELECT COUNT(*) FROM internal_inventory_items WHERE product=? AND state='AVAILABLE'",
                (product,),
            ).fetchone()[0]
            db.execute("UPDATE products SET stock=? WHERE id=?", (available, product))
            db.execute(
                "INSERT INTO internal_inventory_audit(product,action,quantity,reason) "
                "VALUES (?,'EXPIRE',?,?)", (product, len(item_ids), reason.strip()),
            )
            return changed

    def reserve(self, db, order, product, quantity):
        """Reserve exactly one key per paid MOCK quantity inside caller's txn."""
        self._expire_due(db)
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
            "AND (expires_at IS NULL OR expires_at>?) "
            "ORDER BY expires_at IS NULL,expires_at,id LIMIT ?",
            (product, datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"), quantity),
        ).fetchall()
        if len(items) != quantity:
            raise ValueError("Kho mã không đủ; cần đối soát đơn giả lập.")
        encrypted = db.execute(
            "SELECT id,ciphertext FROM internal_inventory_items WHERE product=? AND state='AVAILABLE' "
            "AND (expires_at IS NULL OR expires_at>?) "
            "ORDER BY expires_at IS NULL,expires_at,id LIMIT ?",
            (product, datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"), quantity),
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
            "SELECT i.id,i.ciphertext,COALESCE(b.cost_vnd,0) AS cost_vnd "
            "FROM internal_inventory_items i LEFT JOIN internal_inventory_batches b ON b.id=i.batch_id "
            "WHERE i.product=? AND i.order_id=? AND i.state='RESERVED' "
            "ORDER BY i.expires_at IS NULL,i.expires_at,i.id LIMIT ?", (product, order, quantity),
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
        inventory_cost = sum(item["cost_vnd"] for item in items)
        if inventory_cost:
            self.shop.financial_ledger.record_in(db, self.shop.financial_ledger.event_values(
                idempotency_key=f"internal-inventory-cost:{order}", event_type="SUPPLIER_EXPENSE",
                amount=-inventory_cost, currency="VND", source="MOCK_INTERNAL_INVENTORY",
                order_id=order, reference=order, actor=0,
                evidence="MOCK local inventory batch cost recorded on one-time delivery.",
            ))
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
