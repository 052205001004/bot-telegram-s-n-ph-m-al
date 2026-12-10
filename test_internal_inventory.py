import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

from product_admin import ProductAdmin
from shop import Shop


class InternalInventoryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.shop = Shop(Path(folder.name) / "shop.sqlite")
        self.shop.seed()
        self.inventory = self.shop.configure_internal_inventory(bytes(range(32)))
        self.product = ProductAdmin(self.shop).save(0, "Mock account keys", 10000, 0)
        self.inventory.enable(self.product)

    def test_import_encrypts_and_delivery_is_one_time_across_retries(self):
        self.assertEqual(self.inventory.add(self.product, "alpha:secret\nbeta:secret"), 2)
        order, _ = self.shop.checkout(31, self.product, 2)
        self.shop.confirm_mock(31, order)
        first = self.shop.fulfill_mock(order)
        second = self.shop.fulfill_mock(order)

        self.assertEqual(first, "Mã sản phẩm:\nalpha:secret\nbeta:secret")
        self.assertEqual(second, first)
        self.assertEqual(self.inventory.summary(self.product)["available"], 0)
        with closing(self.shop.connect()) as db:
            items = db.execute("SELECT ciphertext,state FROM internal_inventory_items").fetchall()
            delivery = db.execute(
                "SELECT ciphertext FROM internal_inventory_deliveries WHERE order_id=?", (order,)
            ).fetchone()[0]
            saved_delivery = db.execute("SELECT delivery FROM orders WHERE id=?", (order,)).fetchone()[0]
        self.assertTrue(all("alpha:secret".encode() not in bytes(row["ciphertext"])
                            and "beta:secret".encode() not in bytes(row["ciphertext"])
                            for row in items))
        self.assertNotIn("alpha:secret".encode(), bytes(delivery))
        self.assertEqual(saved_delivery, "INTERNAL_INVENTORY")
        self.assertEqual({row["state"] for row in items}, {"DELIVERED"})
        restarted_without_key = Shop(self.shop.path)
        self.assertIsNone(restarted_without_key.fulfill_mock(order))

    def test_concurrent_delivery_replays_return_same_order_result(self):
        self.inventory.add(self.product, "unique-license")
        order, _ = self.shop.checkout(32, self.product, 1)
        self.shop.confirm_mock(32, order)
        with ThreadPoolExecutor(4) as pool:
            deliveries = list(pool.map(lambda _: self.shop.fulfill_mock(order), range(4)))
        self.assertEqual(set(deliveries), {"Mã sản phẩm:\nunique-license"})
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute(
                "SELECT COUNT(*) FROM internal_inventory_items WHERE order_id=?", (order,)
            ).fetchone()[0], 1)

    def test_duplicate_import_and_unmapped_stock_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "trùng"):
            self.inventory.add(self.product, "same\nsame")
        self.inventory.add(self.product, "same")
        with self.assertRaisesRegex(ValueError, "đã có"):
            self.inventory.add(self.product, "same")
        with self.assertRaisesRegex(ValueError, "tồn kho bằng 0"):
            self.inventory.enable(1)

    def test_insufficient_inventory_does_not_partially_allocate(self):
        self.inventory.add(self.product, "only-one")
        order, _ = self.shop.checkout(34, self.product, 1)
        self.shop.confirm_mock(34, order)
        # Exercise a legacy/corrupt order mismatch without allowing a partial claim.
        with closing(self.shop.connect()) as db, db:
            db.execute("UPDATE orders SET qty=2 WHERE id=?", (order,))
        self.assertIsNone(self.shop.fulfill_mock(order))
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute(
                "SELECT COUNT(*) FROM internal_inventory_items WHERE state='RESERVED' AND order_id=?",
                (order,),
            ).fetchone()[0], 1)
            self.assertTrue(db.execute(
                "SELECT 1 FROM mock_delivery_reviews WHERE order_id=?", (order,),
            ).fetchone())

    def test_missing_or_wrong_key_never_falls_back_to_synthetic_delivery(self):
        self.inventory.add(self.product, "private-license")
        pending_order, _ = self.shop.checkout(35, self.product, 1)
        without_key = Shop(self.shop.path)
        with self.assertRaisesRegex(ValueError, "INTERNAL_INVENTORY_KEY"):
            without_key.confirm_mock(35, pending_order)
        with closing(self.shop.connect()) as db:
            self.assertIsNone(db.execute(
                "SELECT 1 FROM mock_payments WHERE order_id=?", (pending_order,),
            ).fetchone())
            self.assertEqual(db.execute(
                "SELECT stock FROM products WHERE id=?", (self.product,),
            ).fetchone()[0], 1)
        order, _ = self.shop.checkout(36, self.product, 1)
        self.shop.confirm_mock(36, order)
        wrong_key_before_delivery = Shop(self.shop.path)
        wrong_key_before_delivery.configure_internal_inventory(b"x" * 32)
        self.assertIsNone(wrong_key_before_delivery.fulfill_mock(order))
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute(
                "SELECT state FROM internal_inventory_items WHERE product=?", (self.product,),
            ).fetchone()[0], "RESERVED")
        self.assertTrue(self.shop.retry_mock_delivery(order, "Correct key restored"))
        self.assertEqual(self.shop.fulfill_mock(order), "Mã sản phẩm:\nprivate-license")
        restarted_without_key = Shop(self.shop.path)
        self.assertIsNone(restarted_without_key.fulfill_mock(order))

        wrong_key = Shop(self.shop.path)
        wrong_key.configure_internal_inventory(b"x" * 32)
        self.assertIsNone(wrong_key.fulfill_mock(order))

    def test_wrong_key_quarantines_order_and_worker_continues_with_next_order(self):
        self.inventory.add(self.product, "protected-license")
        bad_order, _ = self.shop.checkout(37, self.product, 1)
        self.shop.confirm_mock(37, bad_order)
        good_order, _ = self.shop.checkout(38, 1, 1)
        self.shop.confirm_mock(38, good_order)
        bad_worker = Shop(self.shop.path)
        bad_worker.configure_internal_inventory(b"z" * 32)

        self.assertIsNone(bad_worker.fulfill_mock())
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute(
                "SELECT COUNT(*) FROM mock_delivery_reviews WHERE order_id=?", (bad_order,),
            ).fetchone()[0], 1)
        next_delivery = bad_worker.fulfill_mock()
        self.assertTrue(next_delivery.startswith("Mã mô phỏng BWD-"))
        self.assertEqual(self.shop.orders(38)[0]["id"], good_order)
        from shop import mock_reply
        self.assertIn("đối soát", mock_reply(bad_worker, 37, ["/pay", bad_order], "MOCK"))

    def test_oversized_rendered_delivery_is_rejected_before_mock_payment(self):
        codes = "\n".join(f"{'x' * 490}-{index}" for index in range(8))
        self.inventory.add(self.product, codes)
        order, _ = self.shop.checkout(39, self.product, 8)
        with self.assertRaisesRegex(ValueError, "giới hạn"):
            self.shop.confirm_mock(39, order)
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute(
                "SELECT COUNT(*) FROM internal_inventory_items WHERE state='AVAILABLE'"
            ).fetchone()[0], 8)
            self.assertEqual(db.execute(
                "SELECT COUNT(*) FROM internal_inventory_items WHERE order_id=?", (order,),
            ).fetchone()[0], 0)
            self.assertIsNone(db.execute(
                "SELECT 1 FROM mock_payments WHERE order_id=?", (order,),
            ).fetchone())

    def test_utf16_delivery_limit_handles_non_bmp_characters(self):
        codes = "\n".join(f"{'😀' * 250}-{index}" for index in range(8))
        self.inventory.add(self.product, codes)
        order, _ = self.shop.checkout(43, self.product, 8)
        with self.assertRaisesRegex(ValueError, "giới hạn"):
            self.shop.confirm_mock(43, order)
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute(
                "SELECT COUNT(*) FROM internal_inventory_items WHERE state='AVAILABLE'"
            ).fetchone()[0], 8)

    def test_review_retry_requires_complete_available_stock_and_requeues_atomically(self):
        self.inventory.add(self.product, "reviewed-license")
        order, _ = self.shop.checkout(40, self.product, 1)
        self.shop.confirm_mock(40, order)
        wrong = Shop(self.shop.path)
        wrong.configure_internal_inventory(b"w" * 32)
        self.assertIsNone(wrong.fulfill_mock(order))
        self.assertTrue(self.shop.retry_mock_delivery(order, "Corrected key loaded"))
        self.assertEqual(self.shop.fulfill_mock(order), "Mã sản phẩm:\nreviewed-license")


if __name__ == "__main__":
    unittest.main()
