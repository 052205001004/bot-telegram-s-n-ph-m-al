"""SQLite snapshot of the supplier catalog, keyed by stable supplier SKU."""
from contextlib import closing
from time import time

from bot_locale import tr
from schema import migrate
from pricing import Pricing
from supplier import CatalogError, render_catalog


class CatalogSnapshot:
    def __init__(self, shop):
        self.shop = shop
        self.pricing = Pricing(shop)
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
        ),))

    def store(self, products, fetched_at):
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            current = db.execute("SELECT fetched_at FROM canboso_snapshot").fetchone()
            if current and current[0] > fetched_at:
                return
            db.execute("UPDATE canboso_products SET active=0")
            db.executemany("""
                INSERT INTO canboso_products(sku, name, cost, stock, kind, active)
                VALUES (?, ?, ?, ?, ?, 1)
                ON CONFLICT(sku) DO UPDATE SET name=excluded.name, cost=excluded.cost,
                    stock=excluded.stock, kind=excluded.kind, active=1
            """, ((p.sku, p.name, p.cost, p.stock, p.kind) for p in products))
            db.execute("""
                INSERT INTO canboso_snapshot VALUES (1, ?)
                ON CONFLICT(singleton) DO UPDATE SET fetched_at=excluded.fetched_at
            """, (fetched_at,))

    def read(self):
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN")
            row = db.execute("SELECT fetched_at FROM canboso_snapshot").fetchone()
            items = db.execute(
                "SELECT id,sku,name,cost,stock,kind FROM canboso_products WHERE active=1 ORDER BY id"
            ).fetchall()
            return (row[0] if row else None), items

    def show(self, fetch, price, page, query, clock=time, *, checkout=False, kind=None, locale="vi"):
        fetched_at, items = self.read()
        now = clock()
        stale = False
        if fetch is None:
            if fetched_at is None:
                raise CatalogError("Danh mục đang cập nhật.")
            stale = not 0 <= now - fetched_at < 15
        elif fetched_at is None or not 0 <= now - fetched_at < 60:
            try:
                self.store(fetch(), now)
            except CatalogError:
                if fetched_at is None:
                    raise
                stale = True
            _, items = self.read()
        products = [(f"{row['id']}. {row['name']}" ,
                     self.pricing.resolve(row["cost"], row["sku"], row["kind"]), row["stock"])
                    for row in items if kind is None or row["kind"] == kind]
        action = None
        if checkout and not stale:
            action = tr(locale, "Đặt bằng /buy <mã> <số lượng>.", "Order with /buy <ID> <quantity>.")
        result = render_catalog(products, lambda retail: retail, page, query, locale=locale, action=action)
        if stale:
            result = tr(locale, "Đang xem dữ liệu cũ do CanBoSo chưa phản hồi.\n",
                        "Showing an older catalog because CanBoSo has not responded.\n") + result
        return result
