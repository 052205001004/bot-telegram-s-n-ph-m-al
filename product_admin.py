"""Local mock catalog management and audit records."""
from contextlib import closing

from schema import migrate


class ProductAdmin:
    def __init__(self, shop):
        self.shop = shop
        migrate(shop.path, "product_admin", ((
            """CREATE TABLE product_changes (
                id INTEGER PRIMARY KEY,
                product INTEGER NOT NULL REFERENCES products(id),
                operation TEXT NOT NULL CHECK(operation IN ('create','update')),
                cost INTEGER NOT NULL,
                stock INTEGER NOT NULL,
                changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
        ),))

    def save(self, ident, name, cost, stock):
        name = name.strip()
        if (not 1 <= len(name) <= 120 or not 0 <= cost <= 10**12
                or not 0 <= stock <= 1000000 or not 0 <= ident < 2**63):
            raise ValueError("Thông tin sản phẩm không hợp lệ.")
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if ident:
                tables = {row[0] for row in db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'")}
                if "internal_inventory_products" in tables:
                    mapped = db.execute(
                        "SELECT 1 FROM internal_inventory_products WHERE product=?", (ident,),
                    ).fetchone()
                    if mapped and stock != db.execute(
                            "SELECT COUNT(*) FROM internal_inventory_items "
                            "WHERE product=? AND state='AVAILABLE'", (ident,),
                    ).fetchone()[0]:
                        raise ValueError("Tồn kho được quản lý từ kho mã nội bộ.")
                updated = db.execute(
                    "UPDATE products SET name=?,cost=?,stock=? WHERE id=?",
                    (name, cost, stock, ident),
                )
                if updated.rowcount != 1:
                    return None
                operation = "update"
            else:
                ident = db.execute(
                    "INSERT INTO products(name,cost,stock) VALUES (?,?,?)", (name, cost, stock)
                ).lastrowid
                operation = "create"
            db.execute("INSERT INTO product_changes(product,operation,cost,stock) VALUES (?,?,?,?)",
                       (ident, operation, cost, stock))
            return ident
