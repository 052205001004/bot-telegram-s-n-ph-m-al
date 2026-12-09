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

    def test_competing_orders(self):
        first, _ = self.shop.checkout(10, 1, 20)
        second, _ = self.shop.checkout(11, 1, 20)
        self.shop.pay_mock(10, first)
        with self.assertRaises(ValueError):
            self.shop.pay_mock(11, second)
        self.assertEqual(self.shop.catalog()[0]["stock"], 0)
        self.assertIsNone(self.shop.orders(11)[0]["delivery"])
