"""Quote immutable supplier SKU and Stars price before creating a checkout."""
from contextlib import closing
from time import time
from uuid import uuid4

from schema import migrate
from pricing import Pricing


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

    def quote(self, owner, catalog_id, quantity):
        if type(quantity) is not int or not 1 <= quantity <= 99:
            raise ValueError("Số lượng phải từ 1 đến 99.")
        fetched, products = self.catalog.read()
        now = self.clock()
        selected = next((p for p in products if p["id"] == catalog_id), None)
        if fetched is None or not 0 <= now - fetched < 60:
            raise ValueError("Danh mục đã cũ. Hãy tải lại trước khi đặt hàng.")
        if (selected is None or selected["kind"] != "account"
                or selected["stock"] is None or selected["stock"] < quantity):
            raise ValueError("Sản phẩm không đủ hàng hoặc chưa hỗ trợ mua tự động.")
        order = uuid4().hex
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            total = self.pricing.resolve(
                selected["cost"], selected["sku"], selected["kind"], db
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
            db.execute("INSERT INTO orders VALUES (?,?,?,?,?,NULL)",
                       (order, owner, product, quantity, total))
            db.execute("INSERT INTO supplier_quotes VALUES (?,?,?,?)",
                       (order, catalog_id, selected["cost"], now + 300))
        invoice = self.stars.invoice(owner, order, amount)
        self.fulfillment.bind(owner, order, selected["sku"])
        return invoice

    def precheckout(self, owner, query):
        now = self.clock()
        with closing(self.shop.connect()) as db:
            match = db.execute("""
                SELECT q.cost AS quoted_cost, q.expires, p.cost, p.stock, p.active, p.kind,
                       o.qty, o.total, p.sku, c.fetched_at
                FROM stars_invoices i JOIN orders o ON o.id=i.order_id
                JOIN supplier_quotes q ON q.order_id=o.id
                JOIN supplier_jobs j ON j.order_id=o.id
                JOIN canboso_products p ON p.id=q.catalog_id AND p.sku=j.sku
                CROSS JOIN canboso_snapshot c
                WHERE i.payload=? AND o.owner=?
            """, (query.get("invoice_payload"), owner)).fetchone()
            expected = (self.pricing.resolve(match["cost"], match["sku"], match["kind"], db)
                        * match["qty"]) if match else None
        if (match is None or now >= match["expires"] or not 0 <= now - match["fetched_at"] < 60
                or not match["active"] or match["kind"] != "account"
                or match["stock"] is None or match["stock"] < match["qty"]
                or match["cost"] != match["quoted_cost"] or match["total"] != expected):
            return False
        return self.stars.precheckout(owner, query)
