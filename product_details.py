"""Optional, locally maintained customer-facing details for catalog products.

Supplier data is deliberately not used to populate these fields: the currently
verified catalog contract does not provide a description, duration, or warranty
policy.
"""
from contextlib import closing

from schema import migrate


_CATALOGS = {"mock": "MOCK", "canboso": "CANBOSO"}
_LIMITS = {"description": 500, "duration": 120, "warranty_policy": 500}


class ProductDetails:
    def __init__(self, shop):
        self.shop = shop
        migrate(shop.path, "product_details", ((
            """CREATE TABLE product_details (
                catalog TEXT NOT NULL CHECK(catalog IN ('MOCK','CANBOSO')),
                product_key TEXT NOT NULL CHECK(length(product_key) BETWEEN 1 AND 128),
                description TEXT NOT NULL DEFAULT '',
                duration TEXT NOT NULL DEFAULT '',
                warranty_policy TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY(catalog, product_key)
            )""",
        ), (
            """CREATE TABLE product_details_audit (
                id INTEGER PRIMARY KEY,
                catalog TEXT NOT NULL CHECK(catalog IN ('MOCK','CANBOSO')),
                product_key TEXT NOT NULL,
                description_length INTEGER NOT NULL,
                duration_length INTEGER NOT NULL,
                warranty_policy_length INTEGER NOT NULL,
                changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
        ),))

    @staticmethod
    def _catalog(catalog):
        if not isinstance(catalog, str) or catalog.casefold() not in _CATALOGS:
            raise ValueError("Danh mục sản phẩm không hợp lệ.")
        return _CATALOGS[catalog.casefold()]

    @staticmethod
    def _product_key(product):
        if type(product) is int:
            product = str(product)
        if (not isinstance(product, str) or not product or product != product.strip()
                or len(product) > 128 or "\x00" in product):
            raise ValueError("Mã sản phẩm không hợp lệ.")
        return product

    @staticmethod
    def _value(name, value):
        if not isinstance(value, str):
            raise ValueError(f"{name} phải là văn bản.")
        value = value.strip()
        if "\x00" in value or len(value) > _LIMITS[name]:
            raise ValueError(f"{name} vượt giới hạn độ dài.")
        return value

    def get(self, catalog, product):
        catalog = self._catalog(catalog)
        product = self._product_key(product)
        with closing(self.shop.connect()) as db:
            row = db.execute(
                "SELECT description,duration,warranty_policy,updated_at "
                "FROM product_details WHERE catalog=? AND product_key=?",
                (catalog, product),
            ).fetchone()
        if row is None:
            return None
        return dict(row)

    def set(self, catalog, product, description, duration, warranty_policy):
        catalog = self._catalog(catalog)
        product = self._product_key(product)
        values = (
            self._value("description", description),
            self._value("duration", duration),
            self._value("warranty_policy", warranty_policy),
        )
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""
                INSERT INTO product_details
                    (catalog,product_key,description,duration,warranty_policy)
                VALUES (?,?,?,?,?)
                ON CONFLICT(catalog,product_key) DO UPDATE SET
                    description=excluded.description,
                    duration=excluded.duration,
                    warranty_policy=excluded.warranty_policy,
                    updated_at=CURRENT_TIMESTAMP
            """, (catalog, product, *values))
            db.execute("""
                INSERT INTO product_details_audit
                    (catalog,product_key,description_length,duration_length,warranty_policy_length)
                VALUES (?,?,?,?,?)
            """, (catalog, product, *(len(value) for value in values)))
        return self.get(catalog, product)
