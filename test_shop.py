import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from shop import Shop, price


class ShopTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.shop = Shop(Path(folder.name) / "shop.sqlite")
        self.shop.seed()

    def test_pricing(self):
        self.assertEqual(price(159000), 180000)
        self.assertEqual(price(1100), 7000)

    def test_payment_and_ownership(self):
        order, total = self.shop.checkout(10, 1, 2)
        self.assertEqual(total, 360000)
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
