"""Database-backed markup rules for CanBoSo catalog items."""
from contextlib import closing

from schema import migrate


def retail(cost, basis_points=1300):
    if (type(cost) is not int or cost < 0 or type(basis_points) is not int
            or not 0 <= basis_points <= 100000):
        raise ValueError("Invalid price inputs.")
    return (cost * (10000 + basis_points) + 9999) // 10000


class Pricing:
    def __init__(self, shop):
        self.shop = shop
        migrate(shop.path, "pricing", ((
            """CREATE TABLE pricing_rules (
                scope TEXT NOT NULL CHECK(scope IN ('shop','kind','sku')),
                target TEXT NOT NULL,
                basis_points INTEGER NOT NULL CHECK(basis_points BETWEEN 0 AND 100000),
                actor INTEGER NOT NULL,
                PRIMARY KEY(scope, target)
            )""",
            """CREATE TABLE pricing_changes (
                id INTEGER PRIMARY KEY, scope TEXT NOT NULL, target TEXT NOT NULL,
                basis_points INTEGER NOT NULL, actor INTEGER NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
        ), (
            "ALTER TABLE pricing_rules RENAME TO pricing_rules_legacy_v1",
            """CREATE TABLE pricing_rules (
                scope TEXT NOT NULL CHECK(scope IN ('shop','kind','category','sku')),
                target TEXT NOT NULL,
                basis_points INTEGER NOT NULL CHECK(basis_points BETWEEN 0 AND 100000),
                actor INTEGER NOT NULL,
                PRIMARY KEY(scope, target)
            )""",
            """INSERT INTO pricing_rules(scope,target,basis_points,actor)
                SELECT scope,target,basis_points,actor FROM pricing_rules_legacy_v1""",
            "DROP TABLE pricing_rules_legacy_v1",
        )))

    def set_rule(self, actor, scope, target, basis_points):
        if scope == "category":
            if type(target) is int:
                target = str(target)
            if (not isinstance(target, str) or not target.isascii() or not target.isdigit()
                    or not 1 <= len(target) <= 19 or not 0 < int(target) < 2**63):
                raise ValueError("Quy tắc giá không hợp lệ.")
            target = str(int(target))
        if (scope not in ("shop", "kind", "category", "sku")
                or not isinstance(target, str) or not 1 <= len(target) <= 128
                or (scope == "shop" and target != "*")
                or (scope == "kind" and target not in ("account", "slot", "upgrade_account"))
                or type(basis_points) is not int or not 0 <= basis_points <= 100000):
            raise ValueError("Quy tắc giá không hợp lệ.")
        with closing(self.shop.connect()) as db, db:
            db.execute("""
                INSERT INTO pricing_rules VALUES (?,?,?,?)
                ON CONFLICT(scope,target) DO UPDATE SET basis_points=excluded.basis_points,
                    actor=excluded.actor
            """, (scope, target, basis_points, actor))
            db.execute("INSERT INTO pricing_changes(scope,target,basis_points,actor) VALUES (?,?,?,?)",
                       (scope, target, basis_points, actor))

    def resolve(self, cost, sku, kind, db=None, *, category_id=None):
        if category_id is not None and (
                type(category_id) is not int or not 0 < category_id < 2**63):
            raise ValueError("Mã nhóm sản phẩm không hợp lệ.")
        if db is None:
            with closing(self.shop.connect()) as conn:
                return self.resolve(cost, sku, kind, conn, category_id=category_id)
        row = db.execute("""
            SELECT basis_points FROM pricing_rules
            WHERE (scope='sku' AND target=?) OR (scope='kind' AND target=?)
               OR (scope='category' AND target=?) OR (scope='shop' AND target='*')
            ORDER BY CASE scope WHEN 'sku' THEN 0 WHEN 'category' THEN 1
                WHEN 'kind' THEN 2 ELSE 3 END LIMIT 1
        """, (sku, kind, str(category_id) if category_id is not None else None)).fetchone()
        return retail(cost, row["basis_points"] if row else 1300)
