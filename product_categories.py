"""BWD-owned categories mapped to local products or stable supplier SKUs.

Supplier catalog rows are never edited. Category mappings use a namespace and
product key without a foreign key to supplier snapshots, so a temporarily
missing product does not erase the operator's categorization.
"""
from contextlib import closing
import sqlite3

from schema import migrate


_CATALOGS = {"mock": "MOCK", "canboso": "CANBOSO"}
_MAX_CATEGORY_NAME = 80
_MAX_PRODUCT_KEY = 128
_MAX_SQLITE_INTEGER = 2**63 - 1


class ProductCategories:
    def __init__(self, shop):
        self.shop = shop
        migrate(shop.path, "product_categories", ((
            """CREATE TABLE product_categories (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL CHECK(length(name) BETWEEN 1 AND 80),
                normalized_name TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            """CREATE TABLE product_category_assignments (
                catalog TEXT NOT NULL CHECK(catalog IN ('MOCK','CANBOSO')),
                product_key TEXT NOT NULL CHECK(length(product_key) BETWEEN 1 AND 128),
                category_id INTEGER NOT NULL REFERENCES product_categories(id) ON DELETE CASCADE,
                assigned_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY(catalog,product_key)
            )""",
            "CREATE INDEX product_category_assignments_category ON product_category_assignments(category_id,catalog,product_key)",
        ), (
            """CREATE TABLE product_category_sequence (
                singleton INTEGER PRIMARY KEY CHECK(singleton=1),
                last_id INTEGER NOT NULL CHECK(last_id BETWEEN 0 AND 9223372036854775807)
            )""",
            """INSERT INTO product_category_sequence(singleton,last_id)
                SELECT 1,MAX(0,COALESCE(MAX(id),0)) FROM product_categories""",
        )))

    @staticmethod
    def _name(name):
        if not isinstance(name, str) or "\x00" in name:
            raise ValueError("Tên nhóm sản phẩm không hợp lệ.")
        name = " ".join(name.split())
        if not 1 <= len(name) <= _MAX_CATEGORY_NAME:
            raise ValueError("Tên nhóm phải có từ 1 đến 80 ký tự.")
        return name, name.casefold()

    @staticmethod
    def _catalog(catalog):
        if not isinstance(catalog, str) or catalog.casefold() not in _CATALOGS:
            raise ValueError("Danh mục sản phẩm không hợp lệ.")
        return _CATALOGS[catalog.casefold()]

    @staticmethod
    def _product_key(catalog, product_key):
        if catalog == "MOCK":
            if type(product_key) is int:
                product_key = str(product_key)
            if (not isinstance(product_key, str) or not product_key.isascii()
                    or not product_key.isdigit() or len(product_key) > 19
                    or not 0 < int(product_key) < 2**63):
                raise ValueError("Mã sản phẩm giả lập phải là ID dương hợp lệ.")
            return str(int(product_key))
        if (not isinstance(product_key, str) or not product_key
                or product_key != product_key.strip() or len(product_key) > _MAX_PRODUCT_KEY
                or "\x00" in product_key):
            raise ValueError("SKU CanBoSo không hợp lệ.")
        return product_key

    @staticmethod
    def _category_id(category_id):
        if type(category_id) is not int or not 1 <= category_id < 2**63:
            raise ValueError("Mã nhóm sản phẩm không hợp lệ.")
        return category_id

    def create(self, name):
        name, normalized = self._name(name)
        try:
            with closing(self.shop.connect()) as db, db:
                db.execute("BEGIN IMMEDIATE")
                last_id = db.execute(
                    "SELECT last_id FROM product_category_sequence WHERE singleton=1"
                ).fetchone()[0]
                if last_id >= _MAX_SQLITE_INTEGER:
                    raise ValueError("Đã hết mã nhóm sản phẩm có thể cấp phát.")
                category_id = last_id + 1
                db.execute(
                    "UPDATE product_category_sequence SET last_id=? WHERE singleton=1",
                    (category_id,),
                )
                return db.execute(
                    "INSERT INTO product_categories(id,name,normalized_name) VALUES (?,?,?)",
                    (category_id, name, normalized),
                ).lastrowid
        except sqlite3.IntegrityError as error:
            raise ValueError("Tên nhóm sản phẩm đã tồn tại.") from error

    def rename(self, category_id, name):
        category_id = self._category_id(category_id)
        name, normalized = self._name(name)
        try:
            with closing(self.shop.connect()) as db, db:
                result = db.execute(
                    "UPDATE product_categories SET name=?,normalized_name=? WHERE id=?",
                    (name, normalized, category_id),
                )
                return result.rowcount == 1
        except sqlite3.IntegrityError as error:
            raise ValueError("Tên nhóm sản phẩm đã tồn tại.") from error

    def delete(self, category_id):
        category_id = self._category_id(category_id)
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            exists = db.execute(
                "SELECT 1 FROM product_categories WHERE id=?", (category_id,)
            ).fetchone()
            if exists is None:
                return False
            # Pricing rules are keyed by category ID rather than a foreign key.
            # Remove the active rule in the same transaction; sequence IDs are
            # never reused, but cleanup also keeps the active rule set accurate.
            db.execute(
                "DELETE FROM pricing_rules WHERE scope='category' AND target=?",
                (str(category_id),),
            )
            return db.execute(
                "DELETE FROM product_categories WHERE id=?", (category_id,)
            ).rowcount == 1

    def exists(self, category_id):
        category_id = self._category_id(category_id)
        with closing(self.shop.connect()) as db:
            return db.execute(
                "SELECT 1 FROM product_categories WHERE id=?", (category_id,)
            ).fetchone() is not None

    def assign(self, catalog, product_key, category_id):
        catalog = self._catalog(catalog)
        product_key = self._product_key(catalog, product_key)
        category_id = self._category_id(category_id)
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM product_categories WHERE id=?", (category_id,)).fetchone() is None:
                raise ValueError("Không tìm thấy nhóm sản phẩm.")
            db.execute("""
                INSERT INTO product_category_assignments(catalog,product_key,category_id)
                VALUES (?,?,?)
                ON CONFLICT(catalog,product_key) DO UPDATE SET
                    category_id=excluded.category_id,assigned_at=CURRENT_TIMESTAMP
            """, (catalog, product_key, category_id))
        return True

    def unassign(self, catalog, product_key):
        catalog = self._catalog(catalog)
        product_key = self._product_key(catalog, product_key)
        with closing(self.shop.connect()) as db, db:
            return db.execute(
                "DELETE FROM product_category_assignments WHERE catalog=? AND product_key=?",
                (catalog, product_key),
            ).rowcount == 1

    def for_product(self, catalog, product_key):
        catalog = self._catalog(catalog)
        product_key = self._product_key(catalog, product_key)
        with closing(self.shop.connect()) as db:
            row = db.execute("""
                SELECT c.id,c.name FROM product_category_assignments a
                JOIN product_categories c ON c.id=a.category_id
                WHERE a.catalog=? AND a.product_key=?
            """, (catalog, product_key)).fetchone()
        return dict(row) if row else None

    def categories(self, catalog=None):
        with closing(self.shop.connect()) as db:
            if catalog is None:
                query = """
                    SELECT c.id,c.name,c.created_at,COUNT(a.product_key) AS product_count
                    FROM product_categories c LEFT JOIN product_category_assignments a
                        ON a.category_id=c.id
                    GROUP BY c.id ORDER BY c.normalized_name,c.id
                """
                params = ()
            else:
                catalog = self._catalog(catalog)
                tables = {row[0] for row in db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'")}
                if catalog == "MOCK":
                    query = """
                        SELECT c.id,c.name,c.created_at,COUNT(p.id) AS product_count
                        FROM product_categories c
                        LEFT JOIN product_category_assignments a
                            ON a.category_id=c.id AND a.catalog='MOCK'
                        LEFT JOIN products p ON p.id=CAST(a.product_key AS INTEGER)
                        GROUP BY c.id ORDER BY c.normalized_name,c.id
                    """
                    params = ()
                elif "canboso_products" in tables:
                    query = """
                        SELECT c.id,c.name,c.created_at,COUNT(p.id) AS product_count
                        FROM product_categories c
                        LEFT JOIN product_category_assignments a
                            ON a.category_id=c.id AND a.catalog='CANBOSO'
                        LEFT JOIN canboso_products p
                            ON p.sku=a.product_key AND p.active=1
                        GROUP BY c.id ORDER BY c.normalized_name,c.id
                    """
                    params = ()
                else:
                    query = """
                        SELECT c.id,c.name,c.created_at,0 AS product_count
                        FROM product_categories c ORDER BY c.normalized_name,c.id
                    """
                    params = ()
            return [dict(row) for row in db.execute(query, params)]

    def products_page(self, catalog, category_id, page=1, *, page_size=20, query=""):
        catalog = self._catalog(catalog)
        category_id = self._category_id(category_id)
        if (type(page) is not int or not 1 <= page <= 10**9
                or type(page_size) is not int or not 1 <= page_size <= 100):
            raise ValueError("Trang danh mục không hợp lệ.")
        if not isinstance(query, str) or "\x00" in query or len(query) > 80:
            raise ValueError("Từ khóa danh mục không hợp lệ.")
        query = " ".join(query.split())
        pattern = "%" + query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"

        with closing(self.shop.connect()) as db:
            if db.execute(
                    "SELECT 1 FROM product_categories WHERE id=?", (category_id,)
            ).fetchone() is None:
                raise ValueError("Không tìm thấy nhóm sản phẩm.")
            tables = {row[0] for row in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            if catalog == "MOCK":
                where = ("a.catalog='MOCK' AND a.category_id=? AND "
                         "(p.name LIKE ? ESCAPE char(92) OR CAST(p.id AS TEXT) LIKE ?)")
                params = (category_id, pattern, pattern)
                count = db.execute(
                    "SELECT COUNT(*) FROM products p JOIN product_category_assignments a "
                    f"ON a.product_key=CAST(p.id AS TEXT) WHERE {where}", params,
                ).fetchone()[0]
                row_sql = """
                    SELECT p.id AS id,CAST(p.id AS TEXT) AS product_key,p.name,p.cost,p.stock,
                           NULL AS kind,a.category_id
                    FROM products p JOIN product_category_assignments a
                        ON a.product_key=CAST(p.id AS TEXT)
                """
                order = "p.name COLLATE NOCASE,p.id"
            elif "canboso_products" in tables:
                where = ("a.catalog='CANBOSO' AND a.category_id=? AND p.active=1 AND "
                         "(p.name LIKE ? ESCAPE char(92) OR p.sku LIKE ? ESCAPE char(92))")
                params = (category_id, pattern, pattern)
                count = db.execute(
                    "SELECT COUNT(*) FROM canboso_products p JOIN product_category_assignments a "
                    f"ON a.product_key=p.sku WHERE {where}", params,
                ).fetchone()[0]
                row_sql = """
                    SELECT p.id AS id,p.sku AS product_key,p.name,p.cost,p.stock,p.kind,
                           p.promotions_json,p.purchase_requirements_json,a.category_id
                    FROM canboso_products p JOIN product_category_assignments a
                        ON a.product_key=p.sku
                """
                order = "p.name COLLATE NOCASE,p.id,p.sku"
            else:
                count = 0
                row_sql = None
                order = None
            pages = max(1, (count + page_size - 1) // page_size)
            page = min(page, pages)
            if row_sql is None:
                rows = []
            else:
                rows = [dict(row) for row in db.execute(
                    row_sql + f" WHERE {where} ORDER BY {order} LIMIT ? OFFSET ?",
                    (*params, page_size, (page - 1) * page_size),
                )]
        return {"items": rows, "total": count, "page": page, "pages": pages}

    def products(self, category_id):
        category_id = self._category_id(category_id)
        with closing(self.shop.connect()) as db:
            return [dict(row) for row in db.execute("""
                SELECT catalog,product_key,assigned_at FROM product_category_assignments
                WHERE category_id=? ORDER BY catalog,product_key
            """, (category_id,))]
