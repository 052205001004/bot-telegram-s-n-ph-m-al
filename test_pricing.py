from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest

from pricing import Pricing
from pricing import retail
from shop import Shop


class PricingTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / "pricing.sqlite"
        self.shop = Shop(self.path)
        self.pricing = self.shop.pricing

    def test_default_markup_is_exactly_thirteen_percent_with_integer_rounding_only(self):
        self.assertEqual(retail(100_000), 113_000)
        self.assertEqual(retail(1), 2)
        self.assertEqual(retail(159_000), 179_670)

    def test_category_rule_is_between_sku_and_kind_precedence(self):
        self.pricing.set_rule(1, "shop", "*", 100)
        self.pricing.set_rule(1, "kind", "account", 200)
        self.pricing.set_rule(1, "category", 7, 300)

        self.assertEqual(
            self.pricing.resolve(1_000_000, "sku-1", "account", category_id=7),
            1_030_000,
        )

        self.pricing.set_rule(1, "sku", "sku-1", 400)
        self.assertEqual(
            self.pricing.resolve(1_000_000, "sku-1", "account", category_id=7),
            1_040_000,
        )
        self.assertEqual(self.pricing.resolve(1_000_000, "sku-2", "account", category_id=7),
                         1_030_000)
        self.assertEqual(self.pricing.resolve(1_000_000, "sku-2", "account", category_id=8),
                         1_020_000)

    def test_category_rule_is_available_through_an_existing_transaction(self):
        self.pricing.set_rule(2, "category", "007", 2500)
        with closing(self.shop.connect()) as db:
            db.execute("BEGIN")
            amount = self.pricing.resolve(100_000, "sku", "account", db, category_id=7)
            self.assertEqual(amount, 125_000)
            db.rollback()

        self.assertEqual(self.pricing.resolve(100_000, "sku", "account", category_id=7), 125_000)

    def test_fixed_amount_and_fixed_retail_strategies(self):
        self.pricing.set_strategy(2, "kind", "account", "amount", 21_000)
        self.assertEqual(self.pricing.resolve(159_000, "sku", "account"), 180_000)
        self.pricing.set_strategy(2, "sku", "sku", "fixed", 170_000)
        self.assertEqual(self.pricing.resolve(159_000, "sku", "account"), 170_000)
        self.assertEqual(self.pricing.resolve(159_000, "other", "account"), 180_000)

    def test_pricing_strategy_migration_preserves_percent_rules_and_audit(self):
        self.pricing.set_rule(4, "kind", "account", 1300)
        self.assertEqual(self.pricing.resolve(100_000, "sku", "account"), 113_000)
        with closing(self.shop.connect()) as db:
            rule = db.execute("SELECT mode,value FROM pricing_rules WHERE scope='kind'").fetchone()
            history = db.execute("SELECT mode,value FROM pricing_changes ORDER BY id DESC LIMIT 1").fetchone()
        self.assertEqual(tuple(rule), ("percent", 1300))
        self.assertEqual(tuple(history), ("percent", 1300))

    def test_invalid_pricing_strategies_are_rejected(self):
        for mode, value in (("unknown", 1), ("percent", -1), ("percent", 100001),
                            ("amount", -1), ("fixed", 10**12 + 1), ("amount", True)):
            with self.subTest(mode=mode, value=value), self.assertRaises(ValueError):
                self.pricing.set_strategy(1, "shop", "*", mode, value)

    def test_invalid_category_scope_and_lookup_id_are_rejected(self):
        for target in ("", "0", "-1", "1.0", " 1", "1 ", "x" * 20, 0, True):
            with self.subTest(target=target), self.assertRaises(ValueError):
                self.pricing.set_rule(1, "category", target, 1000)

        for category_id in (0, -1, "7", True, 2**63):
            with self.subTest(category_id=category_id), self.assertRaises(ValueError):
                self.pricing.resolve(100_000, "sku", "account", category_id=category_id)

    def test_v1_rules_and_history_survive_schema_upgrade(self):
        self._replace_pricing_schema_with_v1()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT INTO pricing_rules VALUES ('kind','account',2200,41)")
            db.execute("INSERT INTO pricing_changes(scope,target,basis_points,actor) VALUES ('kind','account',2200,41)")

        upgraded = Pricing(self.shop)
        with closing(self.shop.connect()) as db:
            rule = db.execute(
                "SELECT scope,target,basis_points,actor FROM pricing_rules"
            ).fetchone()
            self.assertEqual(tuple(rule), ("kind", "account", 2200, 41))
            change = db.execute(
                "SELECT scope,target,basis_points,actor FROM pricing_changes"
            ).fetchone()
            self.assertEqual(tuple(change), ("kind", "account", 2200, 41))
            self.assertEqual(db.execute(
                "SELECT version FROM schema_versions WHERE component='pricing'"
            ).fetchone()[0], 3)

        upgraded.set_rule(41, "category", 12, 3500)
        self.assertEqual(upgraded.resolve(100_000, "sku", "account", category_id=12), 135_000)

    def test_failed_v1_upgrade_rolls_back_without_losing_existing_rules(self):
        self._replace_pricing_schema_with_v1()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TABLE pricing_rules_legacy_v1 (sentinel TEXT)")
            db.execute("INSERT INTO pricing_rules VALUES ('kind','account',2200,41)")

        with self.assertRaises(sqlite3.OperationalError):
            Pricing(self.shop)

        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute(
                "SELECT scope,target,basis_points,actor FROM pricing_rules"
            ).fetchone(), ("kind", "account", 2200, 41))
            self.assertEqual(db.execute(
                "SELECT version FROM schema_versions WHERE component='pricing'"
            ).fetchone()[0], 1)
            self.assertIsNotNone(db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='pricing_rules_legacy_v1'"
            ).fetchone())

    def _replace_pricing_schema_with_v1(self):
        with closing(self.shop.connect()) as db, db:
            db.execute("DROP TABLE pricing_rules")
            db.execute("DROP TABLE pricing_changes")
            db.execute("""CREATE TABLE pricing_rules (
                scope TEXT NOT NULL CHECK(scope IN ('shop','kind','sku')),
                target TEXT NOT NULL,
                basis_points INTEGER NOT NULL CHECK(basis_points BETWEEN 0 AND 100000),
                actor INTEGER NOT NULL,
                PRIMARY KEY(scope,target)
            )""")
            db.execute("""CREATE TABLE pricing_changes (
                id INTEGER PRIMARY KEY, scope TEXT NOT NULL, target TEXT NOT NULL,
                basis_points INTEGER NOT NULL, actor INTEGER NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""")
            db.execute("UPDATE schema_versions SET version=1 WHERE component='pricing'")


if __name__ == "__main__":
    unittest.main()
