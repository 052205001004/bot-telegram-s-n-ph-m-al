import os
import tempfile
import unittest
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from shop import Shop, price
from pricing import retail


class ShopTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.shop = Shop(Path(folder.name) / "shop.sqlite")
        self.shop.seed()

    def add_products(self):
        with closing(self.shop.connect()) as db, db:
            db.executemany("INSERT INTO products(id,name,cost,stock) VALUES (?,?,?,?)", [
                (2, "Second fixture", 50000, 5),
                (3, "Third fixture", 25000, 4),
            ])

    def test_pricing(self):
        self.assertEqual(price(159000), 180000)
        self.assertEqual(price(1100), 7000)

    def test_mock_category_markup_applies_to_display_and_checkout_then_unassigns_cleanly(self):
        category = self.shop.categories.create("AI packages")
        self.shop.categories.assign("MOCK", 1, category)
        self.shop.pricing.set_rule(7, "shop", "*", 1500)
        self.shop.pricing.set_rule(7, "category", category, 2500)

        expected = retail(159000, 2500)
        self.assertEqual(self.shop.mock_price(self.shop.catalog()[0]), expected)
        order, total = self.shop.checkout(10, 1, 2)
        self.assertEqual(total, expected * 2)
        self.assertEqual(self.shop.orders(10)[0]["id"], order)

        self.shop.categories.unassign("MOCK", 1)
        self.assertEqual(self.shop.mock_price(self.shop.catalog()[0]), retail(159000, 1500))

    def test_empty_mock_category_page_is_rendered(self):
        category = self.shop.categories.create("Empty category")

        answer, products = self.shop.category_products_page(category, locale="en")

        self.assertEqual(products, [])
        self.assertIn("Empty category", answer)
        self.assertIn("No products found.", answer)

    def test_payment_and_ownership(self):
        order, total = self.shop.checkout(10, 1, 2)
        self.assertEqual(total, 359340)
        with self.assertRaises(ValueError):
            self.shop.pay_mock(11, order)
        with ThreadPoolExecutor(2) as pool:
            a, b = pool.map(lambda _: self.shop.pay_mock(10, order), range(2))
        self.assertEqual(a, b)
        self.assertEqual(self.shop.catalog()[0]["stock"], 18)
        self.assertEqual(self.shop.orders(11), [])

    def test_checkout_idempotency_reuses_owner_scoped_order_and_rejects_mismatch(self):
        first = self.shop.checkout(7, 1, 2, idempotency_key="restock:message:product")
        replay = self.shop.checkout(7, 1, 2, idempotency_key="restock:message:product")

        self.assertEqual(replay, first)
        self.assertEqual(len(self.shop.orders(7)), 1)
        self.assertNotEqual(
            self.shop.checkout(8, 1, 2, idempotency_key="restock:message:product")[0], first[0]
        )
        with self.assertRaisesRegex(ValueError, "đơn hàng khác"):
            self.shop.checkout(7, 1, 1, idempotency_key="restock:message:product")

    def test_group_checkout_is_idempotent_owner_scoped_and_delivers_each_child_once(self):
        self.add_products()
        items = [(1, 2), (2, 1), (3, 2)]
        first = self.shop.checkout_group(7, items, idempotency_key="cart:message:group")
        replay = self.shop.checkout_group(7, items, idempotency_key="cart:message:group")
        self.assertEqual(first, replay)
        group_id, total = first
        self.assertEqual(self.shop.order_group(8, group_id), None)
        group = self.shop.order_group(7, group_id)
        self.assertEqual(group["group"]["total"], total)
        self.assertEqual([(row["product"], row["qty"]) for row in group["items"]], items)
        orders = self.shop.group_order_ids(7, group_id)
        self.assertEqual(len(orders), 3)
        self.assertEqual(len(set(orders)), 3)

        deliveries = self.shop.pay_mock_group(7, group_id, total)
        replay_deliveries = self.shop.pay_mock_group(7, group_id, total)
        self.assertEqual([order for order, _ in deliveries], orders)
        self.assertTrue(all(delivery for _, delivery in deliveries))
        self.assertEqual(deliveries, replay_deliveries)
        self.assertEqual([row["stock"] for row in self.shop.catalog()], [18, 4, 2])
        self.assertEqual(self.shop.order_group(7, group_id)["group"]["state"], "COMPLETE")

    def test_group_mixed_stock_failure_does_not_create_or_partially_charge(self):
        self.add_products()
        with self.assertRaisesRegex(ValueError, "chưa tạo đơn nào"):
            self.shop.checkout_group(7, [(1, 2), (2, 6)], idempotency_key="cart:low-stock")
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM orders WHERE owner=7").fetchone()[0], 0)

        group_id, total = self.shop.checkout_group(
            7, [(1, 2), (2, 1)], idempotency_key="cart:race-stock",
        )
        with closing(self.shop.connect()) as db, db:
            db.execute("UPDATE products SET stock=0 WHERE id=2")
        with self.assertRaisesRegex(ValueError, "chưa thanh toán"):
            self.shop.confirm_mock_group(7, group_id, total)
        self.assertEqual([row["stock"] for row in self.shop.catalog()][:2], [20, 0])
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM mock_payments").fetchone()[0], 0)

    def test_group_idempotency_key_cannot_be_reused_for_a_different_snapshot(self):
        self.add_products()
        self.shop.checkout_group(7, [(1, 1), (2, 1)], idempotency_key="same-group-key")
        with self.assertRaisesRegex(ValueError, "nhóm đơn khác"):
            self.shop.checkout_group(7, [(1, 2), (2, 1)], idempotency_key="same-group-key")

    def test_group_checkout_rejects_price_change_from_displayed_snapshot(self):
        self.add_products()
        with self.assertRaisesRegex(ValueError, "Giá đã thay đổi"):
            self.shop.checkout_group(
                7, [(1, 1), (2, 1)], idempotency_key="price-snapshot",
                expected_prices={1: 1, 2: self.shop.mock_price(self.shop.catalog()[1])},
            )
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM order_groups").fetchone()[0], 0)

    def test_group_child_cannot_be_paid_individually_before_atomic_group_confirmation(self):
        self.add_products()
        group_id, total = self.shop.checkout_group(
            7, [(1, 1), (2, 1)], idempotency_key="group-child-payment",
        )
        first_child = self.shop.group_order_ids(7, group_id)[0]
        before = [row["stock"] for row in self.shop.catalog()]
        with self.assertRaisesRegex(ValueError, "toàn nhóm"):
            self.shop.confirm_mock(7, first_child)
        self.assertEqual([row["stock"] for row in self.shop.catalog()], before)
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM mock_payments").fetchone()[0], 0)
        self.shop.confirm_mock_group(7, group_id, total)
        self.assertEqual(self.shop.order_group(7, group_id)["group"]["state"], "PAID")

    def test_group_checkout_replays_and_mock_payment_is_atomic(self):
        with closing(self.shop.connect()) as db, db:
            db.execute("INSERT INTO products VALUES (2, 'Second test item', 50000, 10)")
        before = {row["id"]: row["stock"] for row in self.shop.catalog()}
        items = [(1, 2), (2, 3)]
        group_id, total = self.shop.checkout_group(55, items, idempotency_key="cart:55:abc")
        self.assertEqual(self.shop.checkout_group(55, items, idempotency_key="cart:55:abc"),
                         (group_id, total))
        self.assertIsNone(self.shop.order_group(56, group_id))
        child_orders = self.shop.group_order_ids(55, group_id)
        self.assertEqual(len(child_orders), 2)
        self.assertEqual(len(set(child_orders)), 2)
        with self.assertRaisesRegex(ValueError, "Số tiền"):
            self.shop.confirm_mock_group(55, group_id, total + 1)
        self.assertEqual({row["id"]: row["stock"] for row in self.shop.catalog()}, before)
        self.shop.confirm_mock_group(55, group_id, total)
        self.shop.confirm_mock_group(55, group_id, total)
        group = self.shop.order_group(55, group_id)
        self.assertEqual(group["group"]["state"], "PAID")
        self.assertEqual([row["mock_paid"] for row in group["items"]],
                         [row["total"] for row in group["items"]])
        after = {row["id"]: row["stock"] for row in self.shop.catalog()}
        self.assertEqual(after[1], before[1] - 2)
        self.assertEqual(after[2], before[2] - 3)

    def test_group_checkout_stock_failure_creates_no_partial_children(self):
        with closing(self.shop.connect()) as db, db:
            db.execute("INSERT INTO products VALUES (2, 'Out of stock item', 50000, 0)")
            db.execute("UPDATE products SET stock=0 WHERE id=2")
        before_orders = self.shop.orders(55)
        with self.assertRaisesRegex(ValueError, "chưa tạo đơn nào"):
            self.shop.checkout_group(55, [(1, 1), (2, 1)], idempotency_key="cart:55:stock")
        self.assertEqual(self.shop.orders(55), before_orders)
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM order_groups WHERE owner=55").fetchone()[0], 0)

    def test_competing_orders(self):
        first, _ = self.shop.checkout(10, 1, 20)
        second, _ = self.shop.checkout(11, 1, 20)
        self.shop.pay_mock(10, first)
        with self.assertRaises(ValueError):
            self.shop.pay_mock(11, second)
        self.assertEqual(self.shop.catalog()[0]["stock"], 0)
        self.assertIsNone(self.shop.orders(11)[0]["delivery"])

    def test_mock_payment_survives_worker_restart(self):
        order, total = self.shop.checkout(1, 1, 2)
        with self.assertRaises(ValueError):
            self.shop.confirm_mock(1, order, total + 1)
        self.assertIsNone(self.shop.fulfill_mock(order))
        self.shop.confirm_mock(1, order, total)
        self.shop.confirm_mock(1, order, total)
        self.assertEqual(self.shop.catalog()[0]["stock"], 18)
        worker = Shop(self.shop.path)
        first = worker.fulfill_mock()
        self.assertIsNotNone(first)
        self.assertEqual(worker.fulfill_mock(order), first)
        self.assertIsNone(worker.fulfill_mock())
        self.assertEqual(worker.catalog()[0]["stock"], 18)

    def test_order_history_paginates_by_owner(self):
        orders = [self.shop.checkout(10, 1, 1)[0] for _ in range(12)]
        self.shop.checkout(20, 1, 1)
        self.assertEqual([row["id"] for row in self.shop.orders(10, 1)], orders[:1:-1])
        self.assertEqual([row["id"] for row in self.shop.orders(10, 2)], orders[1::-1])
        with self.assertRaises(ValueError):
            self.shop.orders(10, 0)

    def test_live_read_only_background_refresh_records_catalog_health(self):
        from contextlib import contextmanager
        from catalog_snapshot import CatalogSnapshot
        from shop import main
        from supplier import SupplierProduct
        from supplier_health import SupplierHealth

        path = Path(self.shop.path).with_name("live-read-only.sqlite")

        class StopBackground(Exception):
            pass

        @contextmanager
        def stop_after_catalog_refresh(commerce, call, *, refresh=False, notify=None):
            refresh()
            raise StopBackground
            yield

        with patch.dict(os.environ, {
            "SHOP_MODE": "LIVE_READ_ONLY", "BOT_TOKEN": "fixture-token",
            "CANBOSO_API_KEY": "fixture-key", "SHOP_DB": str(path),
        }, clear=True), patch("supplier.fetch_products", return_value=[
            SupplierProduct("fixture-sku", "Fixture product", 10000, 4, "account"),
        ]), patch("background.background", stop_after_catalog_refresh):
            with self.assertRaises(StopBackground):
                main()

        live_shop = Shop(path)
        self.assertEqual(CatalogSnapshot(live_shop).read()[1][0]["sku"], "fixture-sku")
        self.assertEqual(SupplierHealth(live_shop).snapshot(
            CatalogSnapshot(live_shop).read()[0] + 1,
        )["status"], "FRESH")
