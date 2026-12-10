"""SQLite snapshot of the supplier catalog, keyed by stable supplier SKU."""
from contextlib import closing
from time import time

from bot_locale import tr
from catalog_ui import render_category_page
from schema import migrate
from pricing import Pricing
from product_categories import ProductCategories
from supplier import CatalogError, automatic_purchase_supported, render_catalog
from supplier_health import SupplierHealth


class CatalogSnapshot:
    def __init__(self, shop):
        self.shop = shop
        self.pricing = Pricing(shop)
        self.health = SupplierHealth(shop)
        if getattr(shop, "categories", None) is None:
            shop.categories = ProductCategories(shop)
        self.categories = shop.categories
        migrate(shop.path, "canboso_catalog", ((
            """CREATE TABLE canboso_products (
                id INTEGER PRIMARY KEY,
                sku TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                cost INTEGER NOT NULL CHECK(cost >= 0),
                stock INTEGER CHECK(stock >= 0),
                kind TEXT,
                active INTEGER NOT NULL CHECK(active IN (0, 1))
            )""",
            """CREATE TABLE canboso_snapshot (
                singleton INTEGER PRIMARY KEY CHECK(singleton=1),
                fetched_at REAL NOT NULL
            )""",
        ), (
            "ALTER TABLE canboso_products ADD COLUMN promotions_json TEXT NOT NULL DEFAULT 'null'",
            "ALTER TABLE canboso_products ADD COLUMN purchase_requirements_json TEXT NOT NULL DEFAULT 'null'",
        )))

    def store(self, products, fetched_at):
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            current = db.execute("SELECT fetched_at FROM canboso_snapshot").fetchone()
            if current and current[0] > fetched_at:
                return
            db.execute("UPDATE canboso_products SET active=0")
            db.executemany("""
                INSERT INTO canboso_products(
                    sku, name, cost, stock, kind, active, promotions_json,
                    purchase_requirements_json
                ) VALUES (?, ?, ?, ?, ?, 1, ?, ?)
                ON CONFLICT(sku) DO UPDATE SET name=excluded.name, cost=excluded.cost,
                    stock=excluded.stock, kind=excluded.kind, active=1,
                    promotions_json=excluded.promotions_json,
                    purchase_requirements_json=excluded.purchase_requirements_json
            """, ((p.sku, p.name, p.cost, p.stock, p.kind,
                   p.promotions_json, p.purchase_requirements_json) for p in products))
            db.execute("""
                INSERT INTO canboso_snapshot VALUES (1, ?)
                ON CONFLICT(singleton) DO UPDATE SET fetched_at=excluded.fetched_at
            """, (fetched_at,))

    def refresh(self, fetch, *, clock=time):
        attempted_at = clock()
        try:
            products = fetch()
            self.store(products, attempted_at)
        except Exception as error:
            self.health.record_failure(attempted_at, error)
            raise
        self.health.record_success(attempted_at)
        return len(products)

    def read(self, category_id=None):
        if category_id is not None and (
                type(category_id) is not int or not 1 <= category_id < 2**63):
            raise ValueError("Mã nhóm sản phẩm không hợp lệ.")
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN")
            row = db.execute("SELECT fetched_at FROM canboso_snapshot").fetchone()
            if category_id is None:
                items = db.execute("""
                    SELECT p.id,p.sku,p.name,p.cost,p.stock,p.kind,p.promotions_json,
                           p.purchase_requirements_json,a.category_id
                    FROM canboso_products p LEFT JOIN product_category_assignments a
                      ON a.catalog='CANBOSO' AND a.product_key=p.sku
                    WHERE p.active=1 ORDER BY p.id
                """).fetchall()
            else:
                items = db.execute("""
                    SELECT p.id,p.sku,p.name,p.cost,p.stock,p.kind,p.promotions_json,
                           p.purchase_requirements_json,a.category_id
                    FROM canboso_products p JOIN product_category_assignments a
                      ON a.catalog='CANBOSO' AND a.product_key=p.sku
                    WHERE p.active=1 AND a.category_id=? ORDER BY p.id
                """, (category_id,)).fetchall()
            return (row[0] if row else None), items

    def fetched_at(self):
        with closing(self.shop.connect()) as db:
            row = db.execute("SELECT fetched_at FROM canboso_snapshot WHERE singleton=1").fetchone()
        return row[0] if row else None

    def category_products_page(self, category_id, page=1, query="", *, checkout=False,
                               locale="vi", clock=time):
        if not self.categories.exists(category_id):
            raise ValueError("Nhóm sản phẩm không tồn tại. Xem /categories.")
        category = next((row for row in self.categories.categories()
                         if row["id"] == category_id), None)
        if category is None:
            raise ValueError("Nhóm sản phẩm không tồn tại. Xem /categories.")
        fetched_at = self.fetched_at()
        if fetched_at is None:
            raise CatalogError("Danh mục đang cập nhật.")
        now = clock()
        stale = not 0 <= now - fetched_at < 15
        result = self.categories.products_page(
            "CANBOSO", category_id, page, page_size=8, query=query,
        )
        rows = result["items"] if page <= result["pages"] else []
        products = []
        for row in rows:
            product = dict(row)
            product["price"] = self.pricing.resolve(
                product["cost"], product["product_key"], product["kind"],
                category_id=product["category_id"],
            )
            product["automatic_purchase_supported"] = automatic_purchase_supported(
                product["kind"], product["promotions_json"],
                product["purchase_requirements_json"],
            )
            products.append(product)
        answer = render_category_page(
            category, products, page, result["pages"],
            checkout=checkout and not stale, locale=locale,
        )
        if stale:
            answer = tr(locale, "Đang xem dữ liệu cũ do CanBoSo chưa phản hồi.\n",
                         "Showing an older catalog because CanBoSo has not responded.\n") + answer
        return answer, products

    def show(self, fetch, price, page, query, clock=time, *, checkout=False, kind=None,
             category_id=None, locale="vi"):
        fetched_at, items = self.read(category_id)
        now = clock()
        stale = False
        if fetch is None:
            if fetched_at is None:
                raise CatalogError("Danh mục đang cập nhật.")
            stale = not 0 <= now - fetched_at < 15
        elif fetched_at is None or not 0 <= now - fetched_at < 60:
            try:
                self.refresh(fetch, clock=lambda: now)
            except CatalogError:
                if fetched_at is None:
                    raise
                stale = True
            _, items = self.read(category_id)
        products = [(f"{row['id']}. {row['name']}" ,
                     self.pricing.resolve(
                         row["cost"], row["sku"], row["kind"], category_id=row["category_id"]
                     ), row["stock"], automatic_purchase_supported(
                         row["kind"], row["promotions_json"],
                         row["purchase_requirements_json"],
                     ), row["kind"], row["purchase_requirements_json"])
                    for row in items if kind is None or row["kind"] == kind]
        action = None
        if checkout and not stale:
            action = tr(locale, "Account: /buy <mã> <số lượng>. Slot: /buy <mã> 1 <email> [tháng].",
                        "Accounts: /buy <ID> <quantity>. Slots: /buy <ID> 1 <email> [months].")
        result = render_catalog(products, lambda retail: retail, page, query, locale=locale, action=action)
        if stale:
            result = tr(locale, "Đang xem dữ liệu cũ do CanBoSo chưa phản hồi.\n",
                        "Showing an older catalog because CanBoSo has not responded.\n") + result
        return result
