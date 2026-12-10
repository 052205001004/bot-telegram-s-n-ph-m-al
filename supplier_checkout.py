"""Quote immutable supplier SKU and Stars price before creating a checkout."""
from contextlib import closing
from time import time
from uuid import uuid4

from schema import migrate
from pricing import Pricing
from supplier_balance import SupplierBalanceBook
from supplier import automatic_purchase_supported


class SupplierCheckout:
    def __init__(self, shop, catalog, stars, fulfillment, vnd_per_star, clock=time):
        if type(vnd_per_star) is not int or vnd_per_star <= 0:
            raise ValueError("Cần tỷ lệ VND/Stars dương.")
        self.shop = shop
        self.catalog = catalog
        self.stars = stars
        self.fulfillment = fulfillment
        self.vnd_per_star = vnd_per_star
        self.clock = clock
        self.pricing = Pricing(shop)
        self.balance = SupplierBalanceBook(shop, clock=clock)
        migrate(shop.path, "supplier_checkout", ((
            """CREATE TABLE supplier_quotes (
                order_id TEXT PRIMARY KEY REFERENCES orders(id),
                catalog_id INTEGER NOT NULL REFERENCES canboso_products(id),
                cost INTEGER NOT NULL,
                expires REAL NOT NULL
            )""",
            """CREATE TABLE supplier_product_links (
                catalog_id INTEGER PRIMARY KEY REFERENCES canboso_products(id),
                product_id INTEGER NOT NULL UNIQUE REFERENCES products(id)
            )""",
        ),))

    def purchase_guard(self, job):
        """Revalidate the paid quote against the latest supplier snapshot before purchase."""
        now = self.clock()
        with closing(self.shop.connect()) as db:
            row = db.execute("""
                SELECT q.cost AS quoted_cost,q.expires,o.total,o.qty,c.cost,c.stock,c.kind,c.active,
                       c.promotions_json,c.purchase_requirements_json,s.fetched_at,a.category_id
                FROM supplier_quotes q JOIN orders o ON o.id=q.order_id
                JOIN supplier_jobs j ON j.order_id=q.order_id
                JOIN canboso_products c ON c.id=q.catalog_id AND c.sku=j.sku
                LEFT JOIN canboso_snapshot s ON s.singleton=1
                LEFT JOIN product_category_assignments a
                  ON a.catalog='CANBOSO' AND a.product_key=c.sku
                WHERE q.order_id=? AND j.sku=?
            """, (job["order_id"], job["sku"])).fetchone()
        if (row is None or row["expires"] is None or now >= row["expires"]
                or row["fetched_at"] is None or not 0 <= now - row["fetched_at"] < 60
                or not row["active"] or row["kind"] != "account"
                or not automatic_purchase_supported(
                    row["kind"], row["promotions_json"], row["purchase_requirements_json"],
                )
                or type(row["stock"]) is not int or row["stock"] < job["qty"]
                or row["cost"] != row["quoted_cost"]
                or row["quoted_cost"] != job["quoted_cost"]):
            return False
        current_total = self.pricing.resolve(
            row["cost"], job["sku"], row["kind"], category_id=row["category_id"],
        ) * job["qty"]
        return current_total == row["total"]

    def _intent(self, db, owner, idempotency_key):
        return db.execute(
            "SELECT i.order_id,i.product,i.qty,o.total,q.catalog_id,q.cost AS quoted_cost,"
            "c.sku,c.cost,c.stock,c.active,c.kind,c.promotions_json,"
            "c.purchase_requirements_json,"
            "j.sku AS bound_sku,si.amount AS invoice_amount,q.expires,cs.fetched_at,"
            "a.category_id "
            "FROM checkout_intents i "
            "JOIN orders o ON o.id=i.order_id "
            "LEFT JOIN supplier_quotes q ON q.order_id=o.id "
            "LEFT JOIN canboso_products c ON c.id=q.catalog_id "
            "LEFT JOIN product_category_assignments a "
            "ON a.catalog='CANBOSO' AND a.product_key=c.sku "
            "LEFT JOIN canboso_snapshot cs ON cs.singleton=1 "
            "LEFT JOIN supplier_jobs j ON j.order_id=o.id "
            "LEFT JOIN stars_invoices si ON si.order_id=o.id "
            "WHERE i.owner=? AND i.intent_key=?",
            (owner, idempotency_key),
        ).fetchone()

    def resume_intent(self, owner, catalog_id, quantity, idempotency_key):
        if idempotency_key is None:
            return None
        if (not isinstance(idempotency_key, str) or not idempotency_key.strip()
                or len(idempotency_key) > 200 or any(ord(character) < 32 for character in idempotency_key)):
            raise ValueError("Khóa yêu cầu không hợp lệ.")
        with closing(self.shop.connect()) as db:
            row = self._intent(db, owner, idempotency_key)
        if row is None:
            return None
        if (row["catalog_id"] != catalog_id or row["qty"] != quantity or not row["sku"]):
            raise ValueError("Khóa yêu cầu đã dùng cho đơn hàng khác.")
        now = self.clock()
        if (row["expires"] is None or now >= row["expires"] or row["fetched_at"] is None
                or not 0 <= now - row["fetched_at"] < 60):
            raise ValueError("Báo giá đã hết hạn. Hãy mở lại danh mục để tạo hóa đơn mới.")
        current_total = (self.pricing.resolve(
                             row["cost"], row["sku"], row["kind"],
                             category_id=row["category_id"],
                         )
                         * quantity) if row["cost"] is not None else None
        if (not row["active"] or not automatic_purchase_supported(
                    row["kind"], row["promotions_json"],
                    row["purchase_requirements_json"],
                )
                or row["stock"] is None
                or row["stock"] < quantity or row["cost"] != row["quoted_cost"]
                or current_total != row["total"]):
            raise ValueError("Danh mục hoặc giá đã thay đổi. Hãy mở lại danh mục để tạo hóa đơn mới.")
        amount = row["invoice_amount"]
        if amount is None:
            amount = (row["total"] + self.vnd_per_star - 1) // self.vnd_per_star
        invoice = self.stars.invoice(owner, row["order_id"], amount)
        self.fulfillment.bind(owner, row["order_id"], row["bound_sku"] or row["sku"])
        return invoice

    def quote(self, owner, catalog_id, quantity, *, idempotency_key=None):
        if type(quantity) is not int or not 1 <= quantity <= 99:
            raise ValueError("Số lượng phải từ 1 đến 99.")
        existing_invoice = self.resume_intent(owner, catalog_id, quantity, idempotency_key)
        if existing_invoice is not None:
            return existing_invoice
        fetched, products = self.catalog.read()
        now = self.clock()
        selected = next((p for p in products if p["id"] == catalog_id), None)
        if fetched is None or not 0 <= now - fetched < 60:
            raise ValueError("Danh mục đã cũ. Hãy tải lại trước khi đặt hàng.")
        if (selected is None or not automatic_purchase_supported(
                    selected["kind"], selected["promotions_json"],
                    selected["purchase_requirements_json"],
                )
                or selected["stock"] is None or selected["stock"] < quantity):
            raise ValueError("Sản phẩm không đủ hàng hoặc chưa hỗ trợ mua tự động.")
        balance = self.balance.assess(selected["cost"] * quantity, "VND")
        if balance.status != "SUFFICIENT":
            message = ("Số dư nhà cung cấp đã xác nhận không đủ để đặt hàng."
                       if balance.status == "INSUFFICIENT" else
                       "Chưa có số dư nhà cung cấp mới để xác minh checkout.")
            raise ValueError(message)
        order = uuid4().hex
        existing = None
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if idempotency_key is not None:
                existing = self._intent(db, owner, idempotency_key)
                if existing is not None and (
                        existing["catalog_id"] != catalog_id or existing["qty"] != quantity
                        or not existing["sku"]):
                    raise ValueError("Khóa yêu cầu đã dùng cho đơn hàng khác.")
                if existing is not None:
                    order = existing["order_id"]
                    total = existing["total"]
                    amount = existing["invoice_amount"]
                    if amount is None:
                        amount = (total + self.vnd_per_star - 1) // self.vnd_per_star
            if existing is None:
                category = db.execute(
                    "SELECT category_id FROM product_category_assignments "
                    "WHERE catalog='CANBOSO' AND product_key=?", (selected["sku"],),
                ).fetchone()
                total = self.pricing.resolve(
                    selected["cost"], selected["sku"], selected["kind"], db,
                    category_id=category["category_id"] if category else None,
                ) * quantity
                amount = (total + self.vnd_per_star - 1) // self.vnd_per_star
                link = db.execute(
                    "SELECT product_id FROM supplier_product_links WHERE catalog_id=?", (catalog_id,)
                ).fetchone()
                if link:
                    product = link["product_id"]
                    db.execute("UPDATE products SET name=?,cost=?,stock=? WHERE id=?",
                               (selected["name"], selected["cost"], selected["stock"], product))
                else:
                    product = db.execute(
                        "INSERT INTO products(name,cost,stock) VALUES (?,?,?)",
                        (selected["name"], selected["cost"], selected["stock"]),
                    ).lastrowid
                    db.execute("INSERT INTO supplier_product_links VALUES (?,?)", (catalog_id, product))
                db.execute("INSERT INTO orders(id,owner,product,qty,total,delivery,created_at) "
                           "VALUES (?,?,?,?,?,NULL,CURRENT_TIMESTAMP)",
                           (order, owner, product, quantity, total))
                db.execute("INSERT INTO supplier_quotes VALUES (?,?,?,?)",
                           (order, catalog_id, selected["cost"], now + 300))
                if idempotency_key is not None:
                    db.execute(
                        "INSERT INTO checkout_intents(owner,intent_key,product,qty,order_id) "
                        "VALUES (?,?,?,?,?)", (owner, idempotency_key, product, quantity, order),
                    )
        invoice = self.stars.invoice(owner, order, amount)
        self.fulfillment.bind(owner, order, (existing["bound_sku"] or existing["sku"])
                              if existing is not None else selected["sku"])
        return invoice

    def precheckout(self, owner, query):
        now = self.clock()
        with closing(self.shop.connect()) as db:
            match = db.execute("""
                SELECT q.cost AS quoted_cost, q.expires, p.cost, p.stock, p.active, p.kind,
                       p.promotions_json, p.purchase_requirements_json,
                       o.qty, o.total, p.sku, c.fetched_at, a.category_id
                FROM stars_invoices i JOIN orders o ON o.id=i.order_id
                JOIN supplier_quotes q ON q.order_id=o.id
                JOIN supplier_jobs j ON j.order_id=o.id
                JOIN canboso_products p ON p.id=q.catalog_id AND p.sku=j.sku
                LEFT JOIN product_category_assignments a
                  ON a.catalog='CANBOSO' AND a.product_key=p.sku
                CROSS JOIN canboso_snapshot c
                WHERE i.payload=? AND o.owner=?
            """, (query.get("invoice_payload"), owner)).fetchone()
            expected = (self.pricing.resolve(
                            match["cost"], match["sku"], match["kind"], db,
                            category_id=match["category_id"],
                        )
                        * match["qty"]) if match else None
        if (match is None or now >= match["expires"] or not 0 <= now - match["fetched_at"] < 60
                or not match["active"] or match["kind"] != "account"
                or not automatic_purchase_supported(
                    match["kind"], match["promotions_json"],
                    match["purchase_requirements_json"],
                )
                or match["stock"] is None or match["stock"] < match["qty"]
                or match["cost"] != match["quoted_cost"] or match["total"] != expected):
            return False
        if self.balance.assess(match["quoted_cost"] * match["qty"], "VND").status != "SUFFICIENT":
            return False
        return self.stars.precheckout(owner, query)
