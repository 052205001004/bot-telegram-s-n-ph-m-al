import os
import json
import sqlite3
from contextlib import closing
from decimal import Decimal
from math import ceil
from uuid import uuid4

from schema import migrate, statements
from bot_locale import CustomerLanguages, main_keyboard, tr
from order_export import history_footer, order_detail
from order_costs import OrderCostSnapshots
from pricing import Pricing
from product_categories import ProductCategories
from catalog_ui import render_category_page
from financial_ledger import FinancialLedger


def price(cost: int) -> int:
    return ceil(max(Decimal(cost) * Decimal("1.13"), cost + 5000) / 1000) * 1000


class Shop:
    def __init__(self, path):
        self.path = path
        migrate(path, "shop", (tuple(statements("""
                CREATE TABLE IF NOT EXISTS products (
                    id INTEGER PRIMARY KEY, name TEXT NOT NULL,
                    cost INTEGER NOT NULL CHECK(cost >= 0),
                    stock INTEGER NOT NULL CHECK(stock >= 0)
                );
                CREATE TABLE IF NOT EXISTS orders (
                    id TEXT PRIMARY KEY, owner INTEGER NOT NULL,
                    product INTEGER NOT NULL REFERENCES products(id),
                    qty INTEGER NOT NULL CHECK(qty BETWEEN 1 AND 99),
                    total INTEGER NOT NULL CHECK(total >= 0),
                    delivery TEXT
                );
                CREATE TABLE IF NOT EXISTS mock_payments (
                    order_id TEXT PRIMARY KEY REFERENCES orders(id),
                    amount INTEGER NOT NULL,
                    confirmed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
            """)), (
            """CREATE TABLE checkout_intents (
                owner INTEGER NOT NULL,
                intent_key TEXT NOT NULL CHECK(length(intent_key) BETWEEN 1 AND 200),
                product INTEGER NOT NULL REFERENCES products(id),
                qty INTEGER NOT NULL CHECK(qty BETWEEN 1 AND 99),
                order_id TEXT NOT NULL UNIQUE REFERENCES orders(id),
                PRIMARY KEY(owner, intent_key)
            )""",
        ), (
            """CREATE TABLE mock_delivery_reviews (
                order_id TEXT PRIMARY KEY REFERENCES orders(id),
                reason TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            """CREATE TABLE mock_delivery_review_log (
                id INTEGER PRIMARY KEY,
                order_id TEXT NOT NULL REFERENCES orders(id),
                decision TEXT NOT NULL CHECK(decision='retry'),
                evidence TEXT NOT NULL,
                reviewed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
        ), ("ALTER TABLE orders ADD COLUMN created_at TEXT",), (
            """CREATE TABLE order_groups (
                id TEXT PRIMARY KEY, owner INTEGER NOT NULL,
                intent_key TEXT NOT NULL CHECK(length(intent_key) BETWEEN 1 AND 200),
                total INTEGER NOT NULL CHECK(total >= 0),
                state TEXT NOT NULL DEFAULT 'PAYMENT_PENDING' CHECK(state IN
                    ('PAYMENT_PENDING','PARTIAL','PAID','COMPLETE','NEEDS_REVIEW')),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(owner,intent_key)
            )""",
            """CREATE TABLE order_group_items (
                group_id TEXT NOT NULL REFERENCES order_groups(id),
                position INTEGER NOT NULL CHECK(position BETWEEN 0 AND 9),
                order_id TEXT NOT NULL UNIQUE REFERENCES orders(id),
                product INTEGER NOT NULL REFERENCES products(id),
                qty INTEGER NOT NULL CHECK(qty BETWEEN 1 AND 99),
                total INTEGER NOT NULL CHECK(total >= 0),
                PRIMARY KEY(group_id,position), UNIQUE(group_id,product)
            )""",
            "CREATE INDEX order_group_items_order_idx ON order_group_items(order_id)",
        )))
        self.financial_ledger = FinancialLedger(self)
        self.pricing = Pricing(self)
        self.categories = ProductCategories(self)
        self.languages = CustomerLanguages(self)
        self.order_costs = OrderCostSnapshots(self)
        self.internal_inventory = None
        self.warranty_attachments = None

    def configure_warranty_attachments(self, key):
        from warranty_attachments import WarrantyAttachments

        self.warranty_attachments = WarrantyAttachments(self, key)
        return self.warranty_attachments

    def configure_internal_inventory(self, key):
        if os.getenv("SHOP_MODE", "MOCK") != "MOCK":
            raise ValueError("Kho mã nội bộ chỉ khả dụng trong chế độ MOCK.")
        from internal_inventory import InternalInventory

        self.internal_inventory = InternalInventory(self, key)
        return self.internal_inventory

    def mock_price(self, item, db=None):
        if db is None:
            with closing(self.connect()) as connection:
                return self.mock_price(item, connection)
        keys = item.keys() if hasattr(item, "keys") else ()
        if "category_id" in keys:
            category_id = item["category_id"]
        else:
            assigned = db.execute(
                "SELECT category_id FROM product_category_assignments "
                "WHERE catalog='MOCK' AND product_key=?", (str(item["id"]),),
            ).fetchone()
            category_id = assigned["category_id"] if assigned else None
        return self.pricing.resolve(
            item["cost"], f"mock:{item['id']}", None, db, category_id=category_id,
        )

    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        return db

    def seed(self):
        with closing(self.connect()) as db, db:
            db.execute(
                "INSERT OR IGNORE INTO products VALUES (1, 'Gói số thử nghiệm', 159000, 20)"
            )

    def catalog(self, category_id=None, *, include_category=False):
        with closing(self.connect()) as db:
            if category_id is not None:
                if type(category_id) is not int or not 0 < category_id < 2**63:
                    raise ValueError("Mã nhóm sản phẩm không hợp lệ.")
                return db.execute("""
                    SELECT p.*,a.category_id FROM products p
                    JOIN product_category_assignments a
                      ON a.catalog='MOCK' AND a.product_key=CAST(p.id AS TEXT)
                    WHERE a.category_id=? ORDER BY p.id
                """, (category_id,)).fetchall()
            if include_category:
                return db.execute("""
                    SELECT p.*,a.category_id FROM products p
                    LEFT JOIN product_category_assignments a
                      ON a.catalog='MOCK' AND a.product_key=CAST(p.id AS TEXT)
                    ORDER BY p.id
                """).fetchall()
            return db.execute("SELECT * FROM products ORDER BY id").fetchall()

    def category_products_page(self, category_id, page=1, query="", *, checkout=True, locale="vi"):
        if not self.categories.exists(category_id):
            raise ValueError("Nhóm sản phẩm không tồn tại. Xem /categories.")
        category = next((row for row in self.categories.categories()
                         if row["id"] == category_id), None)
        if category is None:
            raise ValueError("Nhóm sản phẩm không tồn tại. Xem /categories.")
        result = self.categories.products_page(
            "MOCK", category_id, page, page_size=8, query=query,
        )
        rows = result["items"] if page <= result["pages"] else []
        products = []
        for row in rows:
            product = dict(row)
            product["price"] = self.pricing.resolve(
                product["cost"], f"mock:{product['id']}", None,
                category_id=product["category_id"],
            )
            products.append(product)
        answer = render_category_page(
            category, products, page, result["pages"], checkout=checkout, locale=locale,
        )
        return answer, products

    def checkout(self, owner, product, qty, *, idempotency_key=None):
        if type(qty) is not int or not 1 <= qty <= 99:
            raise ValueError("Số lượng phải từ 1 đến 99.")
        if idempotency_key is not None and (
                not isinstance(idempotency_key, str) or not idempotency_key.strip()
                or len(idempotency_key) > 200 or any(ord(character) < 32 for character in idempotency_key)):
            raise ValueError("Khóa yêu cầu không hợp lệ.")
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if idempotency_key is not None:
                prior = db.execute(
                    "SELECT i.order_id,i.product,i.qty,o.total FROM checkout_intents i "
                    "JOIN orders o ON o.id=i.order_id WHERE i.owner=? AND i.intent_key=?",
                    (owner, idempotency_key),
                ).fetchone()
                if prior is not None:
                    if prior["product"] != product or prior["qty"] != qty:
                        raise ValueError("Khóa yêu cầu đã dùng cho đơn hàng khác.")
                    return prior["order_id"], prior["total"]
            item = db.execute("SELECT * FROM products WHERE id=?", (product,)).fetchone()
            if item is None or item["stock"] < qty:
                raise ValueError("Sản phẩm không đủ hàng.")
            order = uuid4().hex
            amount = qty * self.mock_price(item, db)
            db.execute(
                "INSERT INTO orders(id,owner,product,qty,total,delivery,created_at) "
                "VALUES (?, ?, ?, ?, ?, NULL, CURRENT_TIMESTAMP)",
                (order, owner, product, qty, amount)
            )
            if idempotency_key is not None:
                db.execute(
                    "INSERT INTO checkout_intents(owner,intent_key,product,qty,order_id) "
                    "VALUES (?,?,?,?,?)", (owner, idempotency_key, product, qty, order),
                )
            return order, amount

    def checkout_group(self, owner, items, *, idempotency_key, expected_prices=None):
        """Create a durable multi-SKU group while preserving child order identity."""
        if (not isinstance(items, (list, tuple)) or not 2 <= len(items) <= 10
                or not isinstance(idempotency_key, str) or not idempotency_key.strip()
                or len(idempotency_key) > 200
                or any(ord(character) < 32 for character in idempotency_key)):
            raise ValueError("Giỏ hàng hoặc khóa yêu cầu không hợp lệ.")
        normalized = []
        seen = set()
        for entry in items:
            if (not isinstance(entry, (list, tuple)) or len(entry) != 2
                    or type(entry[0]) is not int or not 0 < entry[0] < 2**63
                    or type(entry[1]) is not int or not 1 <= entry[1] <= 99
                    or entry[0] in seen):
                raise ValueError("Mặt hàng hoặc số lượng trong giỏ không hợp lệ.")
            seen.add(entry[0])
            normalized.append((entry[0], entry[1]))
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            prior = db.execute(
                "SELECT id,total FROM order_groups WHERE owner=? AND intent_key=?",
                (owner, idempotency_key),
            ).fetchone()
            if prior:
                saved = [(row["product"], row["qty"]) for row in db.execute(
                    "SELECT product,qty FROM order_group_items WHERE group_id=? ORDER BY position",
                    (prior["id"],),
                )]
                if saved != normalized:
                    raise ValueError("Khóa yêu cầu đã dùng cho một nhóm đơn khác.")
                return prior["id"], prior["total"]

            snapshots = []
            group_total = 0
            if expected_prices is not None and (
                    not isinstance(expected_prices, dict) or set(expected_prices) != seen
                    or any(type(value) is not int or value < 0 for value in expected_prices.values())):
                raise ValueError("Bảng giá xác nhận không hợp lệ.")
            for product, quantity in normalized:
                item = db.execute("SELECT * FROM products WHERE id=?", (product,)).fetchone()
                if item is None or item["stock"] < quantity:
                    raise ValueError("Sản phẩm không đủ hàng; chưa tạo đơn nào trong nhóm.")
                unit_price = self.mock_price(item, db)
                if expected_prices is not None and expected_prices[product] != unit_price:
                    raise ValueError("Giá đã thay đổi; hãy mở lại giỏ hàng để xác nhận lại.")
                line_total = unit_price * quantity
                snapshots.append((product, quantity, line_total))
                group_total += line_total

            group_id = uuid4().hex
            db.execute("INSERT INTO order_groups(id,owner,intent_key,total) VALUES (?,?,?,?)",
                       (group_id, owner, idempotency_key, group_total))
            for position, (product, quantity, line_total) in enumerate(snapshots):
                order = uuid4().hex
                db.execute(
                    "INSERT INTO orders(id,owner,product,qty,total,delivery,created_at) "
                    "VALUES (?,?,?,?,?,NULL,CURRENT_TIMESTAMP)",
                    (order, owner, product, quantity, line_total),
                )
                db.execute(
                    "INSERT INTO order_group_items(group_id,position,order_id,product,qty,total) "
                    "VALUES (?,?,?,?,?,?)",
                    (group_id, position, order, product, quantity, line_total),
                )
            return group_id, group_total

    def order_group(self, owner, group_id):
        with closing(self.connect()) as db:
            group = db.execute(
                "SELECT id,owner,total,state,created_at FROM order_groups WHERE id=? AND owner=?",
                (group_id, owner),
            ).fetchone()
            if group is None:
                return None
            items = db.execute(
                "SELECT g.order_id,g.product,g.qty,g.total,o.delivery,m.amount AS mock_paid "
                "FROM order_group_items g JOIN orders o ON o.id=g.order_id "
                "LEFT JOIN mock_payments m ON m.order_id=o.id "
                "WHERE g.group_id=? ORDER BY g.position", (group_id,),
            ).fetchall()
            return {"group": group, "items": items}

    def confirm_mock_group(self, owner, group_id, amount=None):
        """Atomically validate and pay every child; no partial mock stock deduction."""
        if self.internal_inventory is not None:
            self.internal_inventory.expire_due()
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            group = db.execute("SELECT * FROM order_groups WHERE id=? AND owner=?",
                               (group_id, owner)).fetchone()
            if group is None:
                raise ValueError("Không tìm thấy nhóm đơn hàng.")
            rows = db.execute(
                "SELECT g.*,o.delivery,o.total AS saved_total,p.stock,p.cost,p.id AS current_product "
                "FROM order_group_items g JOIN orders o ON o.id=g.order_id "
                "JOIN products p ON p.id=g.product WHERE g.group_id=? ORDER BY g.position",
                (group_id,),
            ).fetchall()
            if len(rows) < 2:
                raise ValueError("Nhóm đơn không có đủ mặt hàng.")
            tables = {item[0] for item in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            if ("stars_invoices" in tables and db.execute(
                    "SELECT 1 FROM order_group_items g JOIN stars_invoices i ON i.order_id=g.order_id "
                    "WHERE g.group_id=? LIMIT 1", (group_id,),
            ).fetchone()):
                raise ValueError("Nhóm đã dùng hóa đơn Stars; không thể xác nhận bằng thanh toán giả lập.")
            if amount is not None and (type(amount) is not int or amount != group["total"]):
                raise ValueError("Số tiền xác nhận không đúng.")
            paid = db.execute(
                "SELECT COUNT(*) FROM order_group_items g JOIN mock_payments m ON m.order_id=g.order_id "
                "WHERE g.group_id=?", (group_id,),
            ).fetchone()[0]
            if paid == len(rows):
                return
            if paid:
                raise ValueError("Nhóm đơn đang thanh toán từng phần; cần đối soát trước khi tiếp tục.")
            for row in rows:
                if row["delivery"]:
                    raise ValueError("Nhóm đơn đã có giao hàng nhưng thiếu thanh toán; cần đối soát.")
                item = db.execute("SELECT * FROM products WHERE id=?", (row["product"],)).fetchone()
                current_total = self.mock_price(item, db) * row["qty"] if item else None
                if (item is None or item["stock"] < row["qty"] or current_total != row["total"]
                        or row["saved_total"] != row["total"]):
                    raise ValueError("Giá hoặc tồn kho đã thay đổi; chưa thanh toán mặt hàng nào.")

            for row in rows:
                if ("internal_inventory_products" in tables and db.execute(
                        "SELECT 1 FROM internal_inventory_products WHERE product=?", (row["product"],)
                ).fetchone()):
                    if self.internal_inventory is None:
                        raise ValueError("Cần INTERNAL_INVENTORY_KEY trước khi xác nhận nhóm kho mã.")
                    self.internal_inventory.reserve(db, row["order_id"], row["product"], row["qty"])
            for row in rows:
                changed = db.execute(
                    "UPDATE products SET stock=stock-? WHERE id=? AND stock>=?",
                    (row["qty"], row["product"], row["qty"]),
                )
                if changed.rowcount != 1:
                    raise ValueError("Tồn kho đã thay đổi; nhóm đơn chưa được xác nhận.")
                db.execute("INSERT INTO mock_payments(order_id,amount) VALUES (?,?)",
                           (row["order_id"], row["total"]))
                self.financial_ledger.record_in(db, self.financial_ledger.event_values(
                    idempotency_key=f"mock-sale:{row['order_id']}", event_type="SALE",
                    amount=row["total"], currency="VND", source="MOCK_PAYMENT",
                    order_id=row["order_id"], reference=row["order_id"],
                ))
            db.execute("UPDATE order_groups SET state='PAID' WHERE id=?", (group_id,))

    def refresh_order_group(self, db, order_id):
        group = db.execute(
            "SELECT group_id FROM order_group_items WHERE order_id=?", (order_id,),
        ).fetchone()
        if group is None:
            return
        group_id = group["group_id"]
        tables = {row[0] for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        has_stars = "stars_invoices" in tables and "stars_jobs" in tables
        invoice_join = "LEFT JOIN stars_invoices i ON i.order_id=o.id" if has_stars else ""
        job_join = "LEFT JOIN stars_jobs j ON j.order_id=o.id" if has_stars else ""
        star_paid = "i.charge_id IS NOT NULL" if has_stars else "0"
        star_sent = "j.state='SENT'" if has_stars else "0"
        star_review = "j.state='NEEDS_REVIEW'" if has_stars else "0"
        counts = db.execute(
            "SELECT COUNT(*) AS total,"
            f"SUM(CASE WHEN m.order_id IS NOT NULL OR {star_paid} THEN 1 ELSE 0 END) AS paid,"
            f"SUM(CASE WHEN o.delivery IS NOT NULL OR {star_sent} THEN 1 ELSE 0 END) AS delivered,"
            f"SUM(CASE WHEN mr.order_id IS NOT NULL OR {star_review} THEN 1 ELSE 0 END) AS review "
            "FROM order_group_items g JOIN orders o ON o.id=g.order_id "
            "LEFT JOIN mock_payments m ON m.order_id=o.id "
            "LEFT JOIN mock_delivery_reviews mr ON mr.order_id=o.id "
            f"{invoice_join} {job_join} WHERE g.group_id=?", (group_id,),
        ).fetchone()
        if counts["review"]:
            state = "NEEDS_REVIEW"
        elif counts["total"] and counts["delivered"] == counts["total"]:
            state = "COMPLETE"
        elif counts["total"] and counts["paid"] == counts["total"]:
            state = "PAID"
        elif counts["paid"]:
            state = "PARTIAL"
        else:
            state = "PAYMENT_PENDING"
        db.execute("UPDATE order_groups SET state=? WHERE id=?", (state, group_id))

    def group_order_ids(self, owner, group_id):
        with closing(self.connect()) as db:
            return [row[0] for row in db.execute(
                "SELECT g.order_id FROM order_group_items g JOIN order_groups o ON o.id=g.group_id "
                "WHERE g.group_id=? AND o.owner=? ORDER BY g.position", (group_id, owner),
            )]

    def pay_mock_group(self, owner, group_id, amount=None):
        self.confirm_mock_group(owner, group_id, amount)
        deliveries = []
        for order in self.group_order_ids(owner, group_id):
            deliveries.append((order, self.fulfill_mock(order)))
        return deliveries

    def confirm_mock(self, owner, order, amount=None):
        if self.internal_inventory is not None:
            self.internal_inventory.expire_due()
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT * FROM orders WHERE id=? AND owner=?", (order, owner)
            ).fetchone()
            if row is None:
                raise ValueError("Không tìm thấy đơn hàng.")
            if db.execute("SELECT 1 FROM order_group_items WHERE order_id=?", (order,)).fetchone():
                raise ValueError("Đơn thuộc nhóm; hãy xác nhận thanh toán toàn nhóm bằng /pay_group.")
            if amount is not None and (type(amount) is not int or amount != row["total"]):
                raise ValueError("Số tiền xác nhận không đúng.")
            if row["delivery"] or db.execute(
                "SELECT 1 FROM mock_payments WHERE order_id=?", (order,)
            ).fetchone():
                return
            tables = {item[0] for item in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            if "internal_inventory_products" in tables and db.execute(
                    "SELECT 1 FROM internal_inventory_products WHERE product=?", (row["product"],),
            ).fetchone():
                if self.internal_inventory is None:
                    raise ValueError("Cần INTERNAL_INVENTORY_KEY trước khi xác nhận sản phẩm kho mã.")
                self.internal_inventory.reserve(db, order, row["product"], row["qty"])
            updated = db.execute(
                "UPDATE products SET stock=stock-? WHERE id=? AND stock>=?",
                (row["qty"], row["product"], row["qty"])
            )
            if updated.rowcount != 1:
                raise ValueError("Sản phẩm đã hết hàng.")
            db.execute(
                "INSERT INTO mock_payments(order_id, amount) VALUES (?, ?)",
                (order, row["total"])
            )
            self.financial_ledger.record_in(db, self.financial_ledger.event_values(
                idempotency_key=f"mock-sale:{order}", event_type="SALE",
                amount=row["total"], currency="VND", source="MOCK_PAYMENT",
                order_id=order, reference=order,
            ))

    def fulfill_mock(self, order=None):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if order is None:
                job = db.execute(
                    "SELECT o.id FROM mock_payments p JOIN orders o ON o.id=p.order_id "
                    "WHERE o.delivery IS NULL AND NOT EXISTS "
                    "(SELECT 1 FROM mock_delivery_reviews r WHERE r.order_id=o.id) "
                    "ORDER BY p.rowid LIMIT 1"
                ).fetchone()
                if job is None:
                    return None
                order = job["id"]
            row = db.execute(
                "SELECT o.delivery,o.product,o.qty,p.order_id AS payment FROM orders o "
                "LEFT JOIN mock_payments p ON p.order_id=o.id WHERE o.id=?", (order,)
            ).fetchone()
            if row is None:
                return None
            if row["delivery"]:
                if row["delivery"] == "INTERNAL_INVENTORY":
                    if self.internal_inventory is None:
                        return None
                    try:
                        delivery = self.internal_inventory.delivery_for_order(order)
                        self.refresh_order_group(db, order)
                        return delivery
                    except ValueError:
                        return None
                return row["delivery"]
            if row["payment"] is None:
                return None
            if db.execute(
                    "SELECT 1 FROM mock_delivery_reviews WHERE order_id=?", (order,),
            ).fetchone():
                return None
            if self.internal_inventory is not None:
                try:
                    internal_delivery = self.internal_inventory.allocate(
                        db, order, row["product"], row["qty"],
                    )
                except ValueError as error:
                    db.execute(
                        "INSERT OR IGNORE INTO mock_delivery_reviews(order_id,reason) VALUES (?,?)",
                        (order, str(error)[:200]),
                    )
                    self.refresh_order_group(db, order)
                    return None
                if internal_delivery is not None:
                    self.refresh_order_group(db, order)
                    return internal_delivery
            else:
                tables = {item[0] for item in db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'")}
                if "internal_inventory_products" in tables and db.execute(
                        "SELECT 1 FROM internal_inventory_products WHERE product=?",
                        (row["product"],),
                ).fetchone():
                    db.execute(
                        "INSERT OR IGNORE INTO mock_delivery_reviews(order_id,reason) VALUES (?,?)",
                        (order, "Cần INTERNAL_INVENTORY_KEY để giao sản phẩm kho mã."),
                    )
                    self.refresh_order_group(db, order)
                    return None
            delivery = "Mã mô phỏng LHB-" + uuid4().hex.upper()
            db.execute("UPDATE orders SET delivery=? WHERE id=?", (delivery, order))
            self.refresh_order_group(db, order)
            return delivery

    def retry_mock_delivery(self, order, evidence):
        if (not isinstance(order, str) or not order or len(order) > 128
                or not isinstance(evidence, str) or not 1 <= len(evidence.strip()) <= 200):
            raise ValueError("Mã đơn hoặc ghi chú đối soát không hợp lệ.")
        if self.internal_inventory is None:
            raise ValueError("Cần INTERNAL_INVENTORY_KEY trước khi thử lại.")
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT o.product,o.qty,p.stock FROM orders o JOIN products p ON p.id=o.product "
                "JOIN mock_payments m ON m.order_id=o.id "
                "JOIN mock_delivery_reviews r ON r.order_id=o.id WHERE o.id=? AND o.delivery IS NULL",
                (order,),
            ).fetchone()
            if row is None:
                return False
            mapped = db.execute(
                "SELECT 1 FROM internal_inventory_products WHERE product=?", (row["product"],),
            ).fetchone()
            already_reserved = db.execute(
                "SELECT COUNT(*) FROM internal_inventory_items WHERE product=? AND order_id=? "
                "AND state='RESERVED'", (row["product"], order),
            ).fetchone()[0]
            available = db.execute(
                "SELECT COUNT(*) FROM internal_inventory_items WHERE product=? AND state='AVAILABLE'",
                (row["product"],),
            ).fetchone()[0]
            if mapped is None or (already_reserved != row["qty"] and available < row["qty"]):
                raise ValueError("Kho mã vẫn chưa đủ số lượng cho đơn này.")
            if already_reserved != row["qty"]:
                changed = db.execute(
                    "UPDATE products SET stock=stock-? WHERE id=? AND stock>=?",
                    (row["qty"], row["product"], row["qty"]),
                )
                if changed.rowcount != 1:
                    raise ValueError("Tồn kho sản phẩm chưa đủ để đưa lại vào hàng đợi.")
                self.internal_inventory.reserve(db, order, row["product"], row["qty"])
            db.execute("DELETE FROM mock_delivery_reviews WHERE order_id=?", (order,))
            db.execute(
                "INSERT INTO mock_delivery_review_log(order_id,decision,evidence) VALUES (?,'retry',?)",
                (order, evidence.strip()),
            )
            return True

    def pay_mock(self, owner, order):
        self.confirm_mock(owner, order)
        return self.fulfill_mock(order)

    def orders(self, owner, page=1):
        if not 1 <= page <= 1000000:
            raise ValueError("Trang lịch sử không hợp lệ.")
        with closing(self.connect()) as db:
            return db.execute(
                "SELECT id, total, delivery FROM orders WHERE owner=? ORDER BY rowid DESC LIMIT 10 OFFSET ?",
                (owner, (page - 1) * 10)
            ).fetchall()


def parse_live_buy_command(args, products):
    """Parse only the documented email/duration supplier purchase command shape."""
    if not isinstance(args, list) or not args or args[0] != "/buy" or len(args) < 3:
        raise ValueError("Dùng /buy <mã> <số lượng> [email] [thời hạn].")
    try:
        product_id, quantity = int(args[1]), int(args[2])
    except (TypeError, ValueError):
        raise ValueError("Mã sản phẩm hoặc số lượng không hợp lệ.") from None
    if not 1 <= quantity <= 99:
        raise ValueError("Số lượng phải từ 1 đến 99.")
    product = next((row for row in products if row["id"] == product_id), None)
    if product is None:
        raise ValueError("Không tìm thấy sản phẩm trong danh mục hiện tại.")
    kind, sku = product["kind"], product["sku"]
    inputs = None
    if kind in ("slot", "upgrade_account"):
        # Command tokens include /buy, product ID, quantity and email. A slot
        # with a fixed supplier duration takes no fifth token; the special slot
        # takes the month value as a fifth token.
        expected_length = 5 if sku == "slot_chatgpt_business" and kind == "slot" else 4
        if len(args) != expected_length:
            raise ValueError("Cần đúng email và thời hạn được danh mục cho phép.")
        inputs = {"customer_email": args[3]}
        if expected_length == 5:
            try:
                inputs["slot_months"] = int(args[4])
            except (TypeError, ValueError):
                raise ValueError("Thời hạn slot không hợp lệ.") from None
    elif kind == "account":
        if len(args) != 3:
            raise ValueError("Sản phẩm này không nhận thông tin người mua.")
    else:
        raise ValueError("Loại sản phẩm chưa hỗ trợ mua tự động.")
    from supplier_checkout import validate_purchase_inputs
    normalized = validate_purchase_inputs(
        sku, kind, product["purchase_requirements_json"], quantity, inputs,
    )
    return product_id, quantity, normalized


def main():
    import json
    from urllib.request import Request, urlopen

    from restock import Restock, handle_restock_callback, restock_reply
    from care import CustomerCare, customer_reply
    from supplier import CatalogError, fetch_products, automatic_purchase_supported
    from catalog_snapshot import CatalogSnapshot
    from background import background
    from telegram_admin import TelegramAdmin
    from cart import Cart, ProductView
    from product_details import ProductDetails
    from wallet import wallet_reply
    from order_export import export_orders, export_xlsx_orders, telegram_document
    from catalog_ui import category_keyboard, catalog_request, category_help
    from supplier import render_catalog
    from bot_locale import command_args, customer_error, customer_invoice, language_reply, main_keyboard
    from telegram_ui import TelegramUI, cart_screen, catalog_keyboard, product_screen
    from warranty_telegram import download_telegram_file, ingest_warranty_message
    from support_contact import SupportContact
    from refund_approval import RefundApprovals
    from terms import Terms
    from terms_ui import accept_terms_callback, terms_prompt

    mode = os.getenv("SHOP_MODE", "MOCK")
    if mode not in ("MOCK", "LIVE_READ_ONLY", "STARS_TEST", "LIVE_PURCHASE"):
        raise SystemExit("SHOP_MODE chưa được hỗ trợ.")
    live_sales = mode == "LIVE_PURCHASE"
    if live_sales and os.getenv("BWD_ENABLE_LIVE_PURCHASE") != "1":
        raise SystemExit("LIVE_PURCHASE chưa được mở bán.")
    supplier_key = os.getenv("CANBOSO_API_KEY")
    if (mode == "LIVE_READ_ONLY" or live_sales) and not supplier_key:
        raise SystemExit("Cần đặt CANBOSO_API_KEY để đọc danh mục thật.")
    testing_stars = mode == "STARS_TEST"
    token = os.environ.get("TELEGRAM_TEST_BOT_TOKEN" if testing_stars else "BOT_TOKEN")
    if not token:
        raise SystemExit("Cần đặt token Telegram cho chế độ đã chọn.")
    db_path = os.getenv("STARS_TEST_DB", "stars-test.sqlite") if testing_stars else os.getenv(
        "SHOP_DB", "shop.sqlite"
    )
    if live_sales:
        db_path = os.getenv("LIVE_SHOP_DB", "shop-live.sqlite")
    shop = Shop(db_path)
    terms = Terms(shop)
    if mode == "MOCK" and os.getenv("INTERNAL_INVENTORY_KEY"):
        try:
            shop.configure_internal_inventory(bytes.fromhex(os.environ["INTERNAL_INVENTORY_KEY"]))
        except ValueError:
            raise SystemExit("INTERNAL_INVENTORY_KEY cần là 64 ký tự hex.") from None
    attachment_key = os.getenv("WARRANTY_ATTACHMENT_KEY")
    if attachment_key:
        try:
            shop.configure_warranty_attachments(bytes.fromhex(attachment_key))
        except ValueError:
            raise SystemExit("WARRANTY_ATTACHMENT_KEY cần là 64 ký tự hex.") from None
    if not live_sales:
        shop.seed()
    care = CustomerCare(shop)
    support_contact = SupportContact(shop)
    try:
        admin_ids = {int(v) for v in os.getenv("ADMIN_IDS", "").split(",") if v.strip()}
    except ValueError:
        raise SystemExit("ADMIN_IDS cần chứa các ID số phân cách bằng dấu phẩy.") from None
    if testing_stars:
        try:
            admin_ids.update(int(value) for value in
                             os.getenv("STARS_TEST_ADMIN_IDS", "").split(",") if value.strip())
        except ValueError:
            raise SystemExit("STARS_TEST_ADMIN_IDS cần chứa các ID số phân cách bằng dấu phẩy.") from None
    if support_contact.owner_id is not None:
        admin_ids.add(support_contact.owner_id)
    admin = TelegramAdmin(shop, admin_ids, mock=mode == "MOCK")
    live_catalog = CatalogSnapshot(shop) if mode == "LIVE_READ_ONLY" or live_sales else None
    product_details = ProductDetails(shop)
    restock = Restock(shop) if mode == "MOCK" else None
    if live_catalog is not None:
        from supplier_restock import SupplierRestock

        restock = SupplierRestock(shop, checkout=live_sales)
    sandbox = None
    if testing_stars:
        from stars_sandbox import StarsSandbox

        try:
            key = bytes.fromhex(os.environ.get("STARS_TEST_DELIVERY_KEY", ""))
            if len(key) != 32:
                raise ValueError
            sandbox = StarsSandbox(
                shop, key, int(os.getenv("STARS_TEST_UNIT_PRICE", "10")), admin_ids,
            )
        except ValueError:
            raise SystemExit("Cấu hình khóa hoặc giá Stars STARS_TEST không hợp lệ.") from None

    if live_sales:
        from live_commerce import LiveCommerce
        from purchase import CanBoSoPurchase, lookup_order

        try:
            key = bytes.fromhex(os.environ.get("LIVE_DELIVERY_KEY", ""))
            if len(key) != 32:
                raise ValueError
            sandbox = LiveCommerce(
                shop, live_catalog, lambda: fetch_products(supplier_key),
                CanBoSoPurchase(supplier_key, enabled=True).buy,
                key, int(os.environ.get("LIVE_VND_PER_STAR", "")),
                admin_ids=admin_ids,
                terms=terms,
                lookup=lambda code: lookup_order(supplier_key, code),
            )
        except ValueError:
            raise SystemExit("Cấu hình khóa giao hàng hoặc tỷ lệ Stars live không hợp lệ.") from None

    balance_alert = None
    if live_sales and support_contact.owner_id is not None:
        from supplier_balance_alert import SupplierBalanceAlert

        balance_alert = SupplierBalanceAlert(shop, sandbox.checkout.balance, support_contact.owner_id)

    test_path = "/test" if testing_stars else ""

    def call(method, **payload):
        if method == "sendDocument":
            filename = payload.pop("filename", "bwd-orders.csv")
            mime_type = payload.pop("file_mime_type", "text/csv; charset=utf-8")
            data_to_send, content_type = telegram_document(
                payload["chat_id"], payload["document"], filename, mime_type,
            )
        else:
            data_to_send, content_type = json.dumps(payload).encode(), "application/json"
        request = Request(
            "https://api.telegram.org/bot" + token + test_path + "/" + method,
            data=data_to_send,
            headers={"Content-Type": content_type}
        )
        try:
            timeout = 5 if method in ("answerPreCheckoutQuery", "answerCallbackQuery") else 40
            with urlopen(request, timeout=timeout) as response:
                data = json.load(response)
        except OSError:
            raise OSError("Không thể gọi Telegram Bot API.") from None
        if not data.get("ok"):
            raise OSError("Telegram Bot API từ chối yêu cầu.")
        return data["result"]

    def product_view(product_id):
        if live_catalog:
            _, rows = live_catalog.read()
            for row in rows:
                if row["id"] == product_id:
                    metadata = product_details.get("CANBOSO", row["sku"]) or {}
                    checkout_command = ""
                    if row["kind"] in ("slot", "upgrade_account") and automatic_purchase_supported(
                            row["kind"], row["promotions_json"], row["purchase_requirements_json"]):
                        checkout_command = f"/buy {row['id']} 1 <email>"
                        if row["sku"] == "slot_chatgpt_business":
                            try:
                                months = json.loads(row["purchase_requirements_json"]).get(
                                    "allowedMonths", [],
                                )
                            except (TypeError, ValueError, AttributeError):
                                months = []
                            if months:
                                checkout_command += f" <tháng: {'|'.join(map(str, months))}>"
                            else:
                                checkout_command = ""
                    return ProductView(
                        row["name"], shop.pricing.resolve(
                            row["cost"], row["sku"], row["kind"],
                            category_id=row["category_id"],
                        ),
                        row["stock"], row["kind"] == "account", metadata.get("description", ""),
                        metadata.get("duration", ""), metadata.get("warranty_policy", ""),
                        checkout_command,
                    )
        else:
            for row in shop.catalog():
                if row["id"] == product_id:
                    metadata = product_details.get("MOCK", row["id"]) or {}
                    return ProductView(row["name"], shop.mock_price(row), row["stock"], True,
                                       metadata.get("description", ""), metadata.get("duration", ""),
                                       metadata.get("warranty_policy", ""))
        return None

    cart = Cart(shop, "canboso" if live_catalog else mode, product_view)
    telegram_ui = TelegramUI(shop, cart)
    if sandbox:
        migrate(shop.path, "telegram_updates", ((
            "CREATE TABLE IF NOT EXISTS rejected_test_updates (id INTEGER PRIMARY KEY)",
        ),))
    offset = 0
    allowed = ["message", "pre_checkout_query"] if sandbox else ["message"]
    allowed.append("callback_query")
    push_setting = "LIVE_RESTOCK_PUSH" if live_catalog is not None else "MOCK_RESTOCK_PUSH"
    restock_notify = restock.deliver_one if restock and os.getenv(push_setting) == "1" else None
    def notify(send):
        if balance_alert:
            balance_alert.deliver_one(send)
        care.deliver_warranty_notification(send)
        if restock_notify:
            restock_notify(send)
    def refresh_catalog():
        from time import time

        live_catalog.refresh(lambda: fetch_products(supplier_key), clock=time)

    with background(sandbox, call, refresh=refresh_catalog if live_catalog else None, notify=notify):
        while True:
            for update in call("getUpdates", offset=offset, timeout=2 if sandbox else 25,
                               allowed_updates=allowed):
                offset = update["update_id"] + 1
                callback = update.get("callback_query")
                if callback is not None:
                    data = callback.get("data", "")
                    if isinstance(data, str) and data.startswith("restock_buy:"):
                        handle_restock_callback(callback, restock, shop, sandbox, mode, call)
                    elif isinstance(data, str) and data.startswith("terms:accept:"):
                        user_id = callback.get("from", {}).get("id")
                        accepted = accept_terms_callback(terms, callback)
                        locale = shop.languages.get(user_id) if type(user_id) is int else None
                        answer = tr(locale, "Đã ghi nhận chấp thuận Terms hiện tại.",
                                    "Acceptance of the current Terms was recorded.") if accepted else tr(
                                        locale,
                                        "Phiên bản Terms đã đổi hoặc chưa được cấu hình. Hãy mở lại /terms.",
                                        "The Terms changed or are not configured. Open /terms again.",
                                    )
                        call("answerCallbackQuery", callback_query_id=callback.get("id", ""),
                             text=answer, show_alert=not accepted)
                        if accepted:
                            call("sendMessage", chat_id=user_id, text=tr(
                                locale, "Đã chấp thuận. Bạn có thể tiếp tục mua hàng.",
                                "Accepted. You can continue shopping.",
                            ))
                    elif isinstance(data, str) and data.startswith("support:"):
                        handle_support_callback(callback, shop, support_contact, call, mode=mode,
                                                notifications=restock is not None)
                    else:
                        telegram_ui.handle_callback(callback, sandbox, mode, call)
                    continue
                if sandbox:
                    try:
                        if sandbox.handle(update, call):
                            continue
                    except ValueError:
                        # Persist the invalid event for review without logging payment identifiers.
                        with closing(shop.connect()) as db, db:
                            db.execute(
                                "INSERT OR IGNORE INTO rejected_test_updates VALUES (?)",
                                (update["update_id"],),
                            )
                        continue
                message = update.get("message", {})
                chat = message.get("chat", {})
                owner = message.get("from", {}).get("id")
                if chat.get("type") != "private" or type(owner) is not int or chat.get("id") != owner:
                    continue
                care.register(owner, message.get("from", {}).get("username"))
                attachment_reply = ingest_warranty_message(
                    shop.warranty_attachments, owner, message,
                    lookup_file=lambda file_id: call("getFile", file_id=file_id),
                    download_file=lambda file_path: download_telegram_file(token, file_path),
                )
                if attachment_reply is not None:
                    call("sendMessage", chat_id=owner, text=attachment_reply)
                    continue
                args = command_args(message.get("text", ""))
                if not args:
                    continue
                locale = shop.languages.get(owner)
                has_notifications = restock is not None
                reply_markup = main_keyboard(locale, notifications=has_notifications)
                selection = language_reply(shop.languages, owner, args, locale,
                                           notifications=has_notifications)
                if selection is not None:
                    answer, menu = selection
                    call("sendMessage", chat_id=owner, text=answer, reply_markup=menu)
                    continue
                if args[0] == "/terms":
                    prompt = terms_prompt(terms, locale)
                    call("sendMessage", chat_id=owner, text=prompt["text"],
                         reply_markup=prompt["reply_markup"] or reply_markup)
                    continue
                if args[0] in ("/support", "/paysupport"):
                    panel, markup = support_contact.customer_panel(
                        locale, orders_callback="support:orders",
                        warranty_callback="support:warranty", back_callback="support:back",
                    )
                    if len(args) > 1:
                        ticket_id = care.create(owner, " ".join(args[1:]))
                        panel = tr(locale, f"Phiếu hỗ trợ #{ticket_id} đã được mở.\n\n",
                                   f"Support ticket #{ticket_id} is open.\n\n") + panel
                    call("sendMessage", chat_id=owner, text=panel, reply_markup={"inline_keyboard": markup})
                    continue
                if args[0] == "/refund_request":
                    if len(args) < 3 or len(args[1]) > 100:
                        answer = tr(locale, "Dùng /refund_request <mã đơn> <mô tả lỗi>.",
                                    "Use /refund_request <order ID> <issue description>.")
                    else:
                        message_id = message.get("message_id")
                        request_key = (f"customer-refund:{owner}:{message_id}" if type(message_id) is int
                                       else "customer-refund:" + uuid4().hex)
                        try:
                            request = RefundApprovals(shop).request(
                                owner, args[1], " ".join(args[2:]), idempotency_key=request_key,
                            )
                        except ValueError as error:
                            answer = customer_error(error, locale)
                        else:
                            answer = tr(locale,
                                        f"Đã gửi yêu cầu xem xét hoàn tiền #{request['id']}. Quản trị viên sẽ kiểm tra đơn; chưa có khoản hoàn nào được thực hiện.",
                                        f"Refund review request #{request['id']} was submitted. An administrator will review the order; no refund has been issued.")
                            owner_id = support_contact.owner_id
                            if owner_id is not None:
                                call("sendMessage", chat_id=owner_id,
                                     text=f"Refund request #{request['id']} · order {request['order_id']} · customer {owner} · {request['reason']}")
                    call("sendMessage", chat_id=owner, text=answer, reply_markup=reply_markup)
                    continue
                try:
                    if args and args[0] == "/orders_export":
                        from order_export import export_filters
                        tokens = args[1:]
                        format_name = tokens.pop(0) if tokens and tokens[0] in ("csv", "xlsx") else "csv"
                        values = {}
                        for token in tokens:
                            key, separator, value = token.partition("=")
                            if not separator or key not in ("from", "to", "status", "product") or key in values:
                                raise ValueError("Dùng /orders_export [csv|xlsx] [from=YYYY-MM-DD] [to=YYYY-MM-DD] [status=STATUS] [product=ID].")
                            values[key] = value
                        filters = export_filters(
                            date_from=values.get("from", ""), date_to=values.get("to", ""),
                            status=values.get("status", ""), product_id=values.get("product", ""),
                        )
                        if format_name == "xlsx":
                            document = export_xlsx_orders(shop, owner, mode, locale, filters=filters)
                            filename = "bwd-orders.xlsx"
                            mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                        else:
                            document = export_orders(shop, owner, mode, locale, filters=filters)
                            filename, mime = "bwd-orders.csv", "text/csv; charset=utf-8"
                        call("sendDocument", chat_id=owner, document=document,
                             filename=filename, file_mime_type=mime)
                        continue
                    elif args and args[0] == "/product":
                        answer = cart.reply(owner, args, checkout=mode != "LIVE_READ_ONLY", locale=locale)
                        if len(args) == 2:
                            try:
                                product = int(args[1])
                                _, product_markup = product_screen(
                                    cart, owner, product, checkout=mode != "LIVE_READ_ONLY",
                                    mode=mode, locale=locale,
                                )
                                if product_markup:
                                    reply_markup = product_markup
                            except ValueError:
                                pass
                    elif args == ["/cart"]:
                        answer, cart_markup = cart_screen(
                            cart, owner, checkout=mode != "LIVE_READ_ONLY", mode=mode, locale=locale,
                        )
                        if cart_markup:
                            reply_markup = cart_markup
                    elif args[0] == "/order":
                        if len(args) == 2:
                            answer = order_detail(shop, owner, args[1], mode, locale)
                        else:
                            answer = tr(locale, "Dùng /order <mã đơn>.", "Use /order <order ID>.")
                    elif len(args) == 2 and args[0] == "/confirm_cart":
                        if mode == "LIVE_READ_ONLY":
                            answer = tr(locale, "Giao dịch đang khóa.", "Purchases are disabled.")
                        else:
                            product = int(args[1])
                            quantity = cart.quantity(owner, product)
                            if sandbox:
                                invoice = sandbox.create_invoice(owner, product, quantity)
                                call("sendInvoice", **customer_invoice(invoice, locale))
                                continue
                            answer = mock_reply(shop, owner, ["/buy", str(product), str(quantity)], mode, locale)
                    elif args and args[0] in admin.commands:
                        answer = admin.reply(owner, args, locale=locale,
                                             refunds=sandbox.refunds if sandbox else None,
                                             payment_call=call, notify_customer=lambda customer, text:
                                             call("sendMessage", chat_id=customer, text=text))
                    elif mode == "LIVE_PURCHASE" and args and args[0] == "/buy":
                        if sandbox is None or not isinstance(message.get("message_id"), int):
                            answer = tr(locale, "Không thể xác định yêu cầu đặt hàng.",
                                        "Unable to identify this order request.")
                        else:
                            _, current_products = live_catalog.read()
                            product_id, quantity, purchase_inputs = parse_live_buy_command(
                                args, current_products or [],
                            )
                            invoice = sandbox.create_invoice(
                                owner, product_id, quantity,
                                idempotency_key=f"telegram-buy:{owner}:{message['message_id']}",
                                purchase_inputs=purchase_inputs,
                            )
                            call("sendInvoice", **customer_invoice(invoice, locale))
                            continue
                    elif mode == "LIVE_READ_ONLY" and args and args[0] in ("/buy", "/pay"):
                        answer = tr(locale, "Giao dịch đang khóa. Bạn có thể xem danh mục.",
                                    "Purchases are disabled. You can browse the catalog.")
                    elif args == ["/categories"]:
                        catalog_name = "CANBOSO" if live_catalog is not None else "MOCK"
                        answer = category_help(locale, shop.categories.categories(catalog_name))
                    elif (navigation := catalog_request(args)) is not None:
                        page, query, kind = navigation
                        category_id = int(kind[4:]) if kind and kind.startswith("bwd-") else None
                        if live_catalog is not None:
                            if category_id is not None:
                                answer, catalog_rows = live_catalog.category_products_page(
                                    category_id, page, query, checkout=live_sales, locale=locale,
                                )
                                reply_markup = category_keyboard(catalog_rows) or reply_markup
                            else:
                                answer = live_catalog.show(None, price, page, query,
                                                           checkout=live_sales, kind=kind, locale=locale)
                                catalog_rows = [row for row in live_catalog.read()[1]
                                                if kind is None or row["kind"] == kind]
                        else:
                            if category_id is not None:
                                answer, catalog_rows = shop.category_products_page(
                                    category_id, page, query, checkout=True, locale=locale,
                                )
                                reply_markup = category_keyboard(catalog_rows) or reply_markup
                            else:
                                catalog_rows = [row for row in shop.catalog(include_category=True)
                                                if kind in (None, "account")]
                                products = [(f"{row['id']}. {row['name']}", shop.mock_price(row), row["stock"])
                                            for row in catalog_rows]
                                answer = render_catalog(
                                    products, lambda value: value, page, query, locale=locale, action=tr(
                                        locale, "Xem /product <mã> hoặc đặt /buy <mã> <số lượng>.",
                                        "Use /product <ID> to view or /buy <ID> <quantity> to order.",
                                    ),
                                )
                        if category_id is None:
                            answer += tr(locale, "\nXem nhóm bằng /categories.", "\nBrowse categories with /categories.")
                            reply_markup = catalog_keyboard(catalog_rows, page, query, locale=locale) or reply_markup
                    else:
                        if args == ["/start"]:
                            care.register(owner)
                        answer = wallet_reply(shop, owner, args, mode, locale=locale)
                        if answer is None:
                            answer = cart.reply(owner, args, checkout=mode != "LIVE_READ_ONLY", locale=locale)
                        if answer is None:
                            answer = customer_reply(care, owner, args, locale=locale)
                        if answer is None and restock is not None:
                            answer = restock_reply(restock, owner, args, locale=locale)
                        if answer is None:
                            answer = mock_reply(shop, owner, args, mode, locale)
                except (ValueError, CatalogError) as error:
                    answer = str(error) if args[0] in admin.commands else customer_error(error, locale)
                call(
                    "sendMessage", chat_id=owner, text=answer,
                    reply_markup=reply_markup,
                    protect_content=args[0] in ("/api_key", "/api_key_rotate"),
                )


def handle_support_callback(query, shop, support_contact, call, *, mode="MOCK", notifications=False):
    """Serve only recognized support callbacks from the owner's private chat."""
    callback_id = query.get("id")
    sender = query.get("from") or {}
    owner = sender.get("id")
    message = query.get("message") or {}
    chat = message.get("chat") or {}
    if not isinstance(callback_id, str) or type(owner) is not int:
        return
    if chat.get("type") != "private" or chat.get("id") != owner:
        call("answerCallbackQuery", callback_query_id=callback_id,
             text="This menu is available in a private chat.", show_alert=True)
        return
    action = query.get("data", "").partition(":")[2]
    locale = shop.languages.get(owner)
    currency = tr(locale, "đ", "VND")
    if action == "orders":
        rows = shop.orders(owner, 1)
        answer = "\n".join(
            f"{row['id']} · {row['total']:,} {currency} · " +
            (tr(locale, "Đã giao thử", "Test delivery complete") if row["delivery"]
             else tr(locale, "Chờ xác nhận", "Awaiting confirmation")) for row in rows
        ) or tr(locale, "Bạn chưa có đơn hàng.", "You have no orders yet.")
        answer += "\n/order <ID> · /orders"
    elif action == "warranty":
        with closing(shop.connect()) as db:
            rows = db.execute("SELECT id FROM orders WHERE owner=? AND delivery IS NOT NULL "
                              "ORDER BY rowid DESC LIMIT 5", (owner,)).fetchall()
        answer = tr(locale, "Yêu cầu bảo hành cần gắn với đơn đã giao. Chọn mã bên dưới rồi gửi "
                    "/warranty <mã đơn> <mô tả lỗi>.",
                    "Warranty requests must refer to a delivered order. Choose an order ID below, then send "
                    "/warranty <order ID> <issue description>.")
        if rows:
            answer += "\n" + "\n".join(str(row["id"]) for row in rows)
        answer += "\n/refund_request <order ID> <issue description>"
    elif action == "back":
        answer = tr(locale, "Menu chính.", "Main menu.")
    else:
        call("answerCallbackQuery", callback_query_id=callback_id, text="Unknown action.")
        return
    call("answerCallbackQuery", callback_query_id=callback_id)
    call("sendMessage", chat_id=owner, text=answer,
         reply_markup=main_keyboard(locale, notifications=notifications))


def mock_reply(shop, owner, args, mode, locale="vi", *, idempotency_key=None):
    match args:
        case ["/catalog"] | ["Danh", "mục"]:
            stock = tr(locale, "còn", "in stock")
            answer = "\n".join(
                f'{p["id"]}. {p["name"]} · {shop.mock_price(p):,} đ · {stock} {p["stock"]}'
                for p in shop.catalog()
            ) + tr(locale, "\nĐặt thử bằng /buy <mã> <số lượng>", "\nOrder with /buy <ID> <quantity>.")
        case ["/buy", product, qty]:
            order, total = shop.checkout(
                owner, int(product), int(qty), idempotency_key=idempotency_key,
            )
            answer = tr(locale, f"Đơn thử {total:,} đ\nXác nhận giả lập bằng /pay {order}",
                        f"Test order {total:,} VND\nConfirm the simulated payment with /pay {order}")
        case ["/pay", order]:
            answer = shop.pay_mock(owner, order)
            if answer is None:
                answer = tr(locale, "Đơn đang chờ đối soát kho mã. Hãy liên hệ hỗ trợ.",
                            "This order is waiting for inventory review. Please contact support.")
            elif locale == "en" and answer.startswith("Mã mô phỏng "):
                answer = "Test code " + answer.removeprefix("Mã mô phỏng ")
        case ["/pay_group", group_id]:
            if mode == "STARS_TEST":
                raise ValueError("Nhóm Stars phải được thanh toán bằng từng hóa đơn XTR.")
            deliveries = shop.pay_mock_group(owner, group_id)
            state = shop.order_group(owner, group_id)
            if state is None:
                raise ValueError("Không tìm thấy nhóm đơn hàng.")
            currency = tr(locale, "đ", "VND")
            lines = [tr(locale, f"Nhóm đơn {group_id} · trạng thái {state['group']['state']}",
                        f"Order group {group_id} · status {state['group']['state']}")]
            for order, delivery in deliveries:
                lines.append(f"{order} · " + (tr(locale, "Đã giao thử", "Test delivery complete")
                                                if delivery else tr(locale, "Chờ đối soát kho", "Awaiting stock review")))
            answer = "\n".join(lines)
        case ["/order_group", group_id]:
            state = shop.order_group(owner, group_id)
            if state is None:
                raise ValueError("Không tìm thấy nhóm đơn hàng.")
            lines = [f"{group_id} · {state['group']['total']:,} {tr(locale, 'đ', 'VND')} · {state['group']['state']}"]
            lines.extend(f"{item['order_id']} · #{item['product']} × {item['qty']} · {item['total']:,} "
                         f"{tr(locale, 'đ', 'VND')}" for item in state["items"])
            answer = "\n".join(lines)
        case ["/orders", *_] | ["Đơn", "của", "tôi"]:
            if args[0] == "/orders" and len(args) > 2:
                raise ValueError("Dùng /orders <trang>.")
            page = int(args[1]) if args[0] == "/orders" and len(args) == 2 else 1
            currency = tr(locale, "đ", "VND")
            orders = shop.orders(owner, page)
            answer = "\n".join(
                f'{o["id"]} · {o["total"]:,} {currency} · ' +
                (tr(locale, "Đã giao thử", "Test delivery complete") if o["delivery"]
                 else tr(locale, "Chờ xác nhận", "Awaiting confirmation"))
                for o in orders
            ) or tr(locale, "Không có đơn hàng ở trang này.", "There are no orders on this page.")
            answer += "\n" + history_footer(
                shop, owner, page, locale, checkout=mode != "LIVE_READ_ONLY", has_orders=bool(orders),
            )
        case _:
            labels = {
                "LIVE_READ_ONLY": ("Chế độ chỉ xem", "Read-only mode"),
                "STARS_TEST": ("Thử nghiệm Stars", "Stars test shop"),
                "MOCK": ("Cửa hàng thử nghiệm", "Test shop"),
            }
            heading = tr(locale, *labels[mode]) if mode in labels else ""
            from brand import shop_heading, slogan
            shop_name = shop_heading(locale, heading)
            answer = f"{shop_name}\n{slogan(locale)}\n" + tr(
                locale, "Chọn Danh mục để bắt đầu.", "Choose Catalog to get started.",
            )
    return answer


if __name__ == "__main__":
    main()
