import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from order_costs import OrderCostSnapshots
from shop import Shop


class OrderCostSnapshotTests(unittest.TestCase):
    def test_snapshots_new_order_cost_and_does_not_guess_legacy_cost(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "shop.sqlite")
            shop.seed()
            with closing(shop.connect()) as db, db:
                db.execute("DROP TRIGGER order_cost_capture")
                db.execute("DROP TABLE order_cost_snapshots")
                db.execute("DELETE FROM schema_versions WHERE component='order_cost_snapshots'")
            old_order, _ = shop.checkout(7, 1, 2)

            OrderCostSnapshots(shop)
            with closing(shop.connect()) as db:
                self.assertIsNone(db.execute(
                    "SELECT 1 FROM order_cost_snapshots WHERE order_id=?", (old_order,)
                ).fetchone())

            product = shop.catalog()[0]
            new_order, _ = shop.checkout(7, 1, 3)
            with closing(shop.connect()) as db, db:
                snapshot = db.execute(
                    "SELECT * FROM order_cost_snapshots WHERE order_id=?", (new_order,)
                ).fetchone()
                self.assertEqual(snapshot["unit_cost"], product["cost"])
                self.assertEqual(snapshot["quantity"], 3)
                self.assertEqual(snapshot["total_cost"], product["cost"] * 3)
                db.execute("UPDATE products SET cost=cost+1000 WHERE id=1")
                self.assertEqual(db.execute(
                    "SELECT total_cost FROM order_cost_snapshots WHERE order_id=?", (new_order,)
                ).fetchone()[0], product["cost"] * 3)

    def test_trigger_captures_supplier_quote_product_cost(self):
        from catalog_snapshot import CatalogSnapshot
        from fulfillment import Fulfillment
        from stars import Stars
        from supplier import SupplierProduct
        from supplier_checkout import SupplierCheckout

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "supplier.sqlite")
            OrderCostSnapshots(shop)
            catalog = CatalogSnapshot(shop)
            catalog.store([SupplierProduct("sku", "Fixture", 159000, 5, "account")], 100)
            stars = Stars(shop, bytes(32))
            checkout = SupplierCheckout(shop, catalog, stars, Fulfillment(stars), 1000,
                                        clock=lambda: 100)
            checkout.balance.record_manual(1_000_000, "VND", 17, "fresh test balance")
            invoice = checkout.quote(17, 1, 2)
            with closing(shop.connect()) as db:
                snapshot = db.execute(
                    "SELECT unit_cost,quantity,total_cost FROM order_cost_snapshots "
                    "WHERE order_id=(SELECT order_id FROM stars_invoices WHERE payload=?)",
                    (invoice["payload"],),
                ).fetchone()
            self.assertEqual(tuple(snapshot), (159000, 2, 318000))


if __name__ == "__main__":
    unittest.main()
