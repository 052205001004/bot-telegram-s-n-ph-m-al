"""Database-backed markup rules for CanBoSo catalog items."""
from contextlib import closing

from schema import migrate


def retail(cost, basis_points=1300):
    raw = max((cost * (10000 + basis_points) + 9999) // 10000, cost + 5000)
    return ((raw + 999) // 1000) * 1000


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
        ),))

    def set_rule(self, actor, scope, target, basis_points):
        if (scope not in ("shop", "kind", "sku") or not 1 <= len(target) <= 128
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

    def resolve(self, cost, sku, kind, db=None):
        if db is None:
            with closing(self.shop.connect()) as conn:
                return self.resolve(cost, sku, kind, conn)
        row = db.execute("""
            SELECT basis_points FROM pricing_rules
            WHERE (scope='sku' AND target=?) OR (scope='kind' AND target=?)
               OR (scope='shop' AND target='*')
            ORDER BY CASE scope WHEN 'sku' THEN 0 WHEN 'kind' THEN 1 ELSE 2 END LIMIT 1
        """, (sku, kind)).fetchone()
        return retail(cost, row["basis_points"] if row else 1300)
