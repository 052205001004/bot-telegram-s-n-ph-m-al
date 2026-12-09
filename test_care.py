import tempfile
import unittest
from pathlib import Path

from care import CustomerCare, customer_reply
from shop import Shop


class CustomerCareTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.shop = Shop(Path(directory.name) / "test.sqlite")
        self.shop.seed()
        self.care = CustomerCare(self.shop)

    def test_account_and_support(self):
        self.assertEqual(self.care.register(1), self.care.register(1))
        self.assertIn("#1", customer_reply(self.care, 1, ["/support", "Cần", "giúp"]))
        self.assertEqual(len(self.care.list(1)), 1)
        self.assertEqual(self.care.list(2), [])
        with self.assertRaises(ValueError):
            self.care.create(1, " ")

    def test_warranty_requires_delivered_owned_order(self):
        order, _ = self.shop.checkout(1, 1, 1)
        with self.assertRaises(ValueError):
            self.care.create(1, "Lỗi", order)
        self.shop.pay_mock(1, order)
        with self.assertRaises(ValueError):
            self.care.create(2, "Lỗi", order)
        first = self.care.create(1, "Lỗi", order)
        self.assertEqual(first, self.care.create(1, "Lỗi", order))
        self.assertEqual(len(self.care.list(1)), 1)
