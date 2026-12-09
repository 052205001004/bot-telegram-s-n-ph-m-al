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

    def test_stars_warranty_requires_delivery_and_correct_owner(self):
        from stars import Stars

        order, _ = self.shop.checkout(1, 1, 1)
        stars = Stars(self.shop, bytes(32))
        invoice = stars.invoice(1, order, 20)
        payment = dict(id="test", invoice_payload=invoice["payload"], currency="XTR",
                       total_amount=20, telegram_payment_charge_id="test-charge")
        self.assertTrue(stars.precheckout(1, payment))
        stars.paid(1, payment)
        with self.assertRaises(ValueError):
            self.care.create(1, "Chưa giao", order)
        stars.prepare_delivery(order, "fixture")
        self.assertTrue(stars.deliver_one(lambda *args, **kwargs: None))
        with self.assertRaises(ValueError):
            self.care.create(2, "Không phải chủ đơn", order)
        self.assertIsNotNone(self.care.create(1, "Đã giao", order))
